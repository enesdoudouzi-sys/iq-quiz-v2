from fastapi import FastAPI, HTTPException, Depends, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from pydantic import BaseModel, field_validator
from sqlalchemy.orm import Session
import os, random, uuid, time, re, hmac

from fragen import ALLE_FRAGEN, IQ_TABELLE, PREISSTUFEN, SICHERHEITSSTUFEN, IQ_BEZEICHNUNG, get_random_fragen, get_daily_fragen
from database import get_db, create_tables, Highscore, DailyScore, Kontakt, Ereignis
from session_store import SessionStore
import observability as obs
from fastapi.responses import Response
from datetime import date as dt_date, datetime, timedelta

import ipaddress as _ip
# Offizielle Cloudflare-Adressbereiche (https://www.cloudflare.com/ips/)
_CF_NETZE = [_ip.ip_network(n) for n in (
    "173.245.48.0/20", "103.21.244.0/22", "103.22.200.0/22", "103.31.4.0/22",
    "141.101.64.0/18", "108.162.192.0/18", "190.93.240.0/20", "188.114.96.0/20",
    "197.234.240.0/22", "198.41.128.0/17", "162.158.0.0/15", "104.16.0.0/13",
    "104.24.0.0/14", "172.64.0.0/13", "131.0.72.0/22", "2400:cb00::/32",
    "2606:4700::/32", "2803:f800::/32", "2405:b500::/32", "2405:8100::/32",
    "2a06:98c0::/29", "2c0f:f248::/32")]

def _liegt_in_netzen(adr, netze) -> bool:
    try:
        a = _ip.ip_address(adr)
        return any(a.version == n.version and a in n for n in netze)
    except ValueError:
        return False

def _vertrauenswuerdige_proxy_netze():
    netze = []
    konfiguriert = os.environ.get("TRUSTED_PROXY_IPS", "")
    for eintrag in konfiguriert.split(","):
        eintrag = eintrag.strip()
        if eintrag:
            try:
                netze.append(_ip.ip_network(eintrag, strict=False))
            except ValueError as exc:
                raise ValueError(f"Ungueltiger Eintrag in TRUSTED_PROXY_IPS: {eintrag}") from exc
    return tuple(netze)

_TRUSTED_PROXY_NETZE = _vertrauenswuerdige_proxy_netze()

def client_ip(request: Request) -> str:
    # Forwarded-Header sind nur vertrauenswuerdig, wenn die direkte Gegenstelle
    # ein konfigurierter Proxy ist. Unbekannte oder fehlerhafte IPs fallen auf
    # die Socket-Gegenstelle zurueck.
    peer = request.client.host if request.client else get_remote_address(request)
    if not _liegt_in_netzen(peer, _TRUSTED_PROXY_NETZE):
        return peer

    cf = request.headers.get("cf-connecting-ip", "").strip()
    if cf and _liegt_in_netzen(peer, _CF_NETZE):
        try:
            return str(_ip.ip_address(cf))
        except ValueError:
            pass

    fwd = request.headers.get("x-forwarded-for", "")
    teile = fwd.split(",") if fwd.strip() else []
    if any(not wert.strip() for wert in teile):
        return peer
    try:
        weitergeleitet = [_ip.ip_address(wert.strip()) for wert in teile]
    except ValueError:
        return peer

    letzter_hop = weitergeleitet[-1] if weitergeleitet else peer
    if cf and (
        _liegt_in_netzen(letzter_hop, _CF_NETZE)
    ):
        try:
            return str(_ip.ip_address(cf))
        except ValueError:
            pass

    # X-Forwarded-For wird von rechts gelesen: vertrauenswuerdige Proxies
    # ueberspringen, die erste nicht vertrauenswuerdige Adresse ist der Client.
    client = _ip.ip_address(peer)
    for adresse in reversed(weitergeleitet):
        client = adresse
        if not _liegt_in_netzen(adresse, _TRUSTED_PROXY_NETZE):
            break
    return str(client)

limiter = Limiter(key_func=client_ip)
app = FastAPI(title="IQ Quiz API", docs_url=None, redoc_url=None)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:8000",
        "http://127.0.0.1:8000",
        "http://localhost:5173",  # React-Frontend: npm run dev
        "http://localhost:4173",  # React-Frontend: npm run preview
        "https://enesdoudouzi-sys.github.io",
        "https://iq-quiz-v2.onrender.com",
        "https://localhost",  # Android-App (Capacitor, androidScheme https)
        "https://html-classic.itch.zone",  # itch.io (Spiel laeuft dort im iframe)
    ],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

FRONTEND = os.path.join(os.path.dirname(__file__), "..", "frontend")
if os.path.exists(FRONTEND):
    app.mount("/static", StaticFiles(directory=FRONTEND), name="static")

create_tables()

SESSION_TTL = 3 * 3600  # 3 Stunden
# Laufende Spiele liegen in der Datenbank (überleben Neustarts/Deploys),
# mit Zwischenspeicher im Arbeitsspeicher. Siehe session_store.py.
sessions = SessionStore(SESSION_TTL)

obs.logging_einrichten(os.environ.get("LOG_LEVEL", "INFO"))

@app.middleware("http")
async def sessions_speichern(request: Request, call_next):
    start = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        obs.log.exception("unbehandelter Fehler", extra={"felder": {"route": obs.route_von(request)}})
        obs.anfrage_erfassen(request, 500, start)
        raise
    if request.url.path.startswith("/api/"):
        sessions.flush()
    if request.url.path != "/metrics":
        obs.anfrage_erfassen(request, response.status_code, start)
    return response

@app.get("/metrics", include_in_schema=False)
def metrics(request: Request):
    # Prometheus-Metriken. Öffentlich nur, wenn METRICS_OFFEN=true (z. B. in Kubernetes,
    # wo der Dienst nur intern erreichbar ist); sonst Header "Authorization: Bearer <ADMIN_TOKEN>".
    if os.environ.get("METRICS_OFFEN", "").lower() != "true":
        token = os.environ.get("ADMIN_TOKEN", "")
        if not token or not hmac.compare_digest(request.headers.get("Authorization", ""), f"Bearer {token}"):
            raise HTTPException(status_code=403, detail="Kein Zugriff")
    obs.SESSIONS_IM_SPEICHER.set(len(sessions))
    inhalt, typ = obs.metriken_text()
    return Response(content=inhalt, media_type=typ)

def _sprach_label(sprache: str) -> str:
    # feste Werte für Metrik-Labels (beliebige Eingaben würden unendlich viele Reihen erzeugen)
    return sprache if sprache in ("de", "en", "tr") else "andere"

def cleanup_sessions():
    # gelegentlich reicht: abgelaufene Spiele löschen, Speicher begrenzen
    if random.random() < 0.05:
        sessions.aufraeumen()

# Namen in der öffentlichen Bestenliste: nur druckbare Zeichen, Länge 1-20,
# einfacher Filter gegen Beleidigungen (Google-Play-Richtlinie für Nutzerinhalte).
_BLOCKED = ["nazi","hitler","fick","fuck","hure","nutte","fotze","wichser","arschloch","schlampe","bitch","cunt","nigger","nigga","neger","kanake","schwuchtel","faggot","retard","porn","sex","penis","vagina","orospu","siktir","amk","piç","kahpe","yarrak","göt"]
def clean_name(v: str) -> str:
    v = re.sub(r"[\x00-\x1f\x7f<>]", "", (v or "")).strip()[:20]
    if not v:
        raise ValueError('Name fehlt')
    norm = re.sub(r"[^a-zäöüßçğış]", "", v.lower().replace("0","o").replace("1","i").replace("3","e").replace("4","a").replace("5","s").replace("@","a").replace("$","s"))
    if any(b in norm for b in _BLOCKED):
        raise ValueError('Name nicht erlaubt')
    return v

class StartRequest(BaseModel):
    name: str
    kategorie: str = "alle"
    schwierigkeit: str = "alle"
    sprache: str = "de"
    @field_validator('name')
    @classmethod
    def name_valid(cls, v):
        v = v.strip()
        if len(v) < 1 or len(v) > 20:
            raise ValueError('Name muss 1-20 Zeichen lang sein')
        return clean_name(v)

class AntwortRequest(BaseModel):
    session_id: str
    level: int
    antwort: str
    @field_validator('antwort')
    @classmethod
    def antwort_valid(cls, v):
        if v.upper() not in ['A','B','C','D','X']:
            raise ValueError('Ungueltige Antwort')
        return v.upper()
    @field_validator('level')
    @classmethod
    def level_valid(cls, v):
        if v < 1 or v > 50:
            raise ValueError('Ungueltiges Level')
        return v

class EreignisRequest(BaseModel):
    typ: str
    info: str = ""
    @field_validator('typ')
    @classmethod
    def typ_valid(cls, v):
        if v not in ('start', 'ende', 'fehler'):
            raise ValueError('Ungueltiger Typ')
        return v
    @field_validator('info')
    @classmethod
    def info_valid(cls, v):
        return re.sub(r"[\x00-\x1f\x7f]", " ", v or "")[:500]

class KontaktRequest(BaseModel):
    name: str
    email: str
    nachricht: str
    website: str = ""  # Honeypot, muss leer bleiben
    @field_validator('name')
    @classmethod
    def name_valid(cls, v):
        v = v.strip()
        if len(v) < 1 or len(v) > 100:
            raise ValueError('Name muss 1-100 Zeichen lang sein')
        return v
    @field_validator('email')
    @classmethod
    def email_valid(cls, v):
        v = v.strip()
        if len(v) > 200 or not re.match(r'^[^@\s]+@[^@\s]+\.[^@\s]+$', v):
            raise ValueError('Ungueltige E-Mail-Adresse')
        return v
    @field_validator('nachricht')
    @classmethod
    def nachricht_valid(cls, v):
        v = v.strip()
        if len(v) < 5 or len(v) > 3000:
            raise ValueError('Nachricht muss 5-3000 Zeichen lang sein')
        return v

class JokerRequest(BaseModel):
    session_id: str
    level: int
    typ: str
    gesperrte: list = []
    @field_validator('typ')
    @classmethod
    def typ_valid(cls, v):
        if v not in ['5050','telefon','publikum','skip','doppel']:
            raise ValueError('Ungueltiger Joker')
        return v

class HighscoreRequest(BaseModel):
    name: str
    iq: int
    level: int
    session_id: str = ""
    @field_validator('name')
    @classmethod
    def name_valid(cls, v):
        return clean_name(v)
    @field_validator('iq')
    @classmethod
    def iq_valid(cls, v):
        if v < 0 or v > 200:
            raise ValueError('Ungueltiger IQ')
        return v

class DailySubmitRequest(BaseModel):
    name: str
    iq: int
    level: int
    session_id: str = ""
    @field_validator('name')
    @classmethod
    def name_valid(cls, v):
        return clean_name(v)
    @field_validator('iq')
    @classmethod
    def iq_valid(cls, v):
        if v < 0 or v > 200:
            raise ValueError('Ungueltiger IQ')
        return v

def iq_bezeichnung(iq: int) -> str:
    for bereich, bez in IQ_BEZEICHNUNG.items():
        if iq in bereich:
            return bez
    return "Ausnahmetalent"

def get_session(session_id: str):
    if not session_id or session_id not in sessions:
        raise HTTPException(404, "Session nicht gefunden")
    return sessions[session_id]

@app.get("/")
def root():
    index = os.path.join(FRONTEND, "index.html")
    if os.path.exists(index):
        return FileResponse(index)
    return {"status": "IQ Quiz API"}

@app.get("/health")
def health():
    return {"status": "ok", "sessions": len(sessions)}

@app.post("/api/start")
@limiter.limit("10/minute")
def start_game(request: Request, req: StartRequest):
    cleanup_sessions()
    session_id = str(uuid.uuid4())
    fragen = get_random_fragen(15, req.kategorie, req.schwierigkeit, req.sprache)
    sessions[session_id] = {
        "name":            req.name,
        "fragen":          fragen,
        "joker":           {"5050": True, "telefon": True, "publikum": True, "skip": True, "doppel": True},
        "sicher_level":    0,
        "aktuelles_level": 1,
        "erstellt":        time.time(),
        "final_iq":        85,
        "final_level":     0,
    }
    obs.SPIELE.labels("normal", _sprach_label(req.sprache)).inc()
    return {"session_id": session_id, "total": len(fragen)}

@app.get("/api/frage/{session_id}/{level}")
@limiter.limit("60/minute")
def get_frage(request: Request, session_id: str, level: int):
    session = get_session(session_id)
    fragen = session["fragen"]
    frage = next((f for f in fragen if f["level"] == level), None)
    if not frage:
        raise HTTPException(404, "Frage nicht gefunden")
    return {
        "level":          frage["level"],
        "frage":          frage["frage"],
        "antworten":      frage["antworten"],
        "kategorie":      frage["kategorie"],
        "schwierigkeit":  frage.get("schwierigkeit", 1),
        "preis":          PREISSTUFEN.get(level, "1.000.000 EUR"),
        "sicher":         level in SICHERHEITSSTUFEN,
        "seq":            frage.get("seq"),
    }

@app.post("/api/antwort")
@limiter.limit("60/minute")
def pruefe_antwort(request: Request, req: AntwortRequest):
    session = get_session(req.session_id)
    if req.level != session.get("aktuelles_level", 1):
        raise HTTPException(400, "Ungueltige Level-Reihenfolge")
    fragen = session["fragen"]
    frage = next((f for f in fragen if f["level"] == req.level), None)
    if not frage:
        raise HTTPException(404, "Frage nicht gefunden")
    richtig = req.antwort == frage["richtig"]
    obs.ANTWORTEN.labels(str(richtig).lower()).inc()
    if not richtig and session.get("doppel_level") == req.level:
        # Doppel-Chance: zweiter Versuch, Level bleibt, Lösung wird nicht verraten
        session.pop("doppel_level", None)
        return {"richtig": False, "zweiter_versuch": True}
    session.pop("doppel_level", None)
    if richtig and req.level in SICHERHEITSSTUFEN:
        session["sicher_level"] = req.level
    session["aktuelles_level"] = req.level + 1
    sicher = session["sicher_level"]
    iq_level = req.level if richtig else sicher
    iq = IQ_TABELLE.get(iq_level, 85)
    # Fortschritt für die Highscore-Prüfung: nach der ersten falschen Antwort
    # wird das Ergebnis eingefroren (Lern-/Time-Attack-Modus spielen weiter,
    # dürfen den Bestenlisten-Wert aber nicht mehr erhöhen)
    if not session.get("eingefroren"):
        session["final_iq"] = iq
        session["final_level"] = req.level if richtig else req.level - 1
        if not richtig:
            session["eingefroren"] = True
    return {
        "richtig":               richtig,
        "richtige_antwort":      frage["richtig"],
        "richtige_antwort_text": frage["antworten"][frage["richtig"]],
        "erklaerung":            frage.get("erklaerung", ""),
        "iq":                    iq,
        "iq_text":               iq_bezeichnung(iq),
        "sicher_level":          sicher,
    }

@app.post("/api/joker")
@limiter.limit("20/minute")
def joker(request: Request, req: JokerRequest):
    session = get_session(req.session_id)
    if not session["joker"].get(req.typ):
        raise HTTPException(400, "Joker bereits verwendet")
    fragen = session["fragen"]
    frage = next((f for f in fragen if f["level"] == req.level), None)
    if not frage:
        raise HTTPException(404, "Frage nicht gefunden")
    richtig = frage["richtig"]
    if req.typ in ("skip", "doppel") and req.level != session.get("aktuelles_level", 1):
        raise HTTPException(400, "Ungueltige Level-Reihenfolge")
    session["joker"][req.typ] = False
    obs.JOKER.labels(req.typ).inc()
    if req.typ == "skip":
        # Frage überspringen: weiter zum nächsten Level, IQ bleibt unverändert
        session["aktuelles_level"] = req.level + 1
        return {"typ": "skip"}
    if req.typ == "doppel":
        session["doppel_level"] = req.level
        return {"typ": "doppel"}
    if req.typ == "5050":
        falsche = [k for k in ["A","B","C","D"] if k != richtig and k not in req.gesperrte]
        entfernen = random.sample(falsche, min(2, len(falsche)))
        return {"typ": "5050", "entfernte": entfernen}
    elif req.typ == "telefon":
        if random.random() < 0.80:
            tipp = richtig
            text = random.choice(["Ich bin mir sicher:", "Ohne Zweifel:", "Ich glaube es ist"])
        else:
            falsche = [k for k in ["A","B","C","D"] if k != richtig]
            tipp = random.choice(falsche)
            text = "Bin nicht sicher, aber..."
        return {"typ": "telefon", "tipp": tipp, "text": text}
    elif req.typ == "publikum":
        verfuegbar = [k for k in ["A","B","C","D"] if k not in req.gesperrte]
        stimmen = {k: random.randint(45,70) if k==richtig else random.randint(5,20) for k in verfuegbar}
        total = sum(stimmen.values())
        stimmen = {k: round(v/total*100) for k,v in stimmen.items()}
        return {"typ": "publikum", "stimmen": stimmen}

@app.post("/api/daily/start")
@limiter.limit("5/minute")
def start_daily(request: Request, req: StartRequest):
    cleanup_sessions()
    today = dt_date.today().isoformat()
    session_id = str(uuid.uuid4())
    fragen = get_daily_fragen(today, 15, req.sprache)
    sessions[session_id] = {
        "name":            req.name,
        "fragen":          fragen,
        "joker":           {"5050": True, "telefon": True, "publikum": True, "skip": True, "doppel": True},
        "sicher_level":    0,
        "aktuelles_level": 1,
        "erstellt":        time.time(),
        "daily":           True,
        "datum":           today,
        "daily_submitted": False,
        "final_iq":        85,
        "final_level":     0,
    }
    obs.SPIELE.labels("daily", _sprach_label(req.sprache)).inc()
    return {"session_id": session_id, "total": 15, "datum": today}

@app.get("/api/daily/highscores")
@limiter.limit("30/minute")
def get_daily_highscores(request: Request, db: Session = Depends(get_db)):
    today = dt_date.today().isoformat()
    scores = db.query(DailyScore).filter(DailyScore.datum == today).order_by(DailyScore.iq.desc()).limit(10).all()
    return [{"name": s.name, "iq": s.iq, "level": s.level} for s in scores]

@app.post("/api/daily/submit")
@limiter.limit("3/minute")
def submit_daily(request: Request, req: DailySubmitRequest, db: Session = Depends(get_db)):
    today = dt_date.today().isoformat()
    # Doppeleinreichung über Session verhindern
    session = sessions.get(req.session_id) if req.session_id else None
    if not session:
        raise HTTPException(400, "Ungueltige oder abgelaufene Spiel-Session")
    if not session.get("daily"):
        raise HTTPException(400, "Eine Tagesquiz-Session ist erforderlich")
    if session.get("daily_submitted"):
        raise HTTPException(400, "Bereits heute eingereicht")
    # IQ aus der Session statt dem Client-Wert vertrauen
    verified_iq = session.get("final_iq", 85)
    verified_level = session.get("final_level", 0)
    score = DailyScore(datum=today, name=session["name"], iq=verified_iq, level=verified_level, erstellt=time.time())
    db.add(score)
    db.commit()
    session["daily_submitted"] = True
    return {"ok": True}

@app.get("/api/offline")
@limiter.limit("10/minute")
def get_offline_fragen(request: Request, sprache: str = "de"):
    fragen = get_random_fragen(15, sprache=sprache)
    return [{"level": f["level"], "frage": f["frage"], "antworten": f["antworten"],
             "richtig": f["richtig"], "kategorie": f["kategorie"],
             "schwierigkeit": f.get("schwierigkeit", 1),
             "seq": f.get("seq"), "erklaerung": f.get("erklaerung", "")} for f in fragen]

@app.get("/api/highscores")
@limiter.limit("30/minute")
def get_highscores(request: Request, zeitraum: str = "alle", db: Session = Depends(get_db)):
    q = db.query(Highscore)
    if zeitraum == "woche":
        # Wochen-Bestenliste: nur die letzten 7 Tage, damit auch neue Spieler oben landen
        q = q.filter(Highscore.datum >= datetime.now() - timedelta(days=7))
    scores = q.order_by(Highscore.iq.desc(), Highscore.datum.asc()).limit(10).all()
    return [{"name": s.name, "iq": s.iq, "level": s.level} for s in scores]

@app.post("/api/highscores")
@limiter.limit("5/minute")
def post_highscore(request: Request, req: HighscoreRequest, db: Session = Depends(get_db)):
    # IQ aus Session validieren wenn session_id mitgeschickt wird
    # Nur Ergebnisse aus einem echten Spiel auf diesem Server zählen (kein freies Eintragen)
    session = sessions.get(req.session_id) if req.session_id else None
    if not session:
        raise HTTPException(400, "Ungueltige oder abgelaufene Spiel-Session")
    if session.get("daily"):
        raise HTTPException(400, "Tagesquiz-Ergebnisse gehören in die Tages-Bestenliste")
    if session.get("hs_submitted"):
        raise HTTPException(400, "Bereits gespeichert")
    verified_iq = session.get("final_iq", 85)
    verified_level = session.get("final_level", 0)
    score = Highscore(name=session["name"], iq=verified_iq, level=verified_level)
    db.add(score)
    db.commit()
    session["hs_submitted"] = True
    return {"ok": True}

@app.post("/api/kontakt")
@limiter.limit("3/minute")
def kontakt(request: Request, req: KontaktRequest, db: Session = Depends(get_db)):
    if req.website:
        return {"ok": True}  # Bot: still verwerfen
    db.add(Kontakt(name=req.name, email=req.email, nachricht=req.nachricht))
    db.commit()
    return {"ok": True}

@app.get("/api/kontakt")
@limiter.limit("10/minute")
def kontakt_liste(request: Request, db: Session = Depends(get_db)):
    # Nur fuer den Betreiber: Header "X-Admin-Token" = Umgebungsvariable ADMIN_TOKEN (auf Render setzen)
    token = os.environ.get("ADMIN_TOKEN", "")
    if not token or not hmac.compare_digest(request.headers.get("X-Admin-Token", ""), token):
        raise HTTPException(status_code=403, detail="Kein Zugriff")
    rows = db.query(Kontakt).order_by(Kontakt.erstellt.desc()).limit(100).all()
    return [{"id": k.id, "name": k.name, "email": k.email, "nachricht": k.nachricht,
             "erstellt": k.erstellt.isoformat()} for k in rows]

@app.post("/api/log")
@limiter.limit("30/minute")
def log_ereignis(request: Request, req: EreignisRequest, db: Session = Depends(get_db)):
    db.add(Ereignis(typ=req.typ, info=req.info))
    if random.random() < 0.02:
        # Gelegentlich aufräumen: Einträge älter als 90 Tage löschen (siehe Datenschutzerklärung)
        db.query(Ereignis).filter(Ereignis.datum < datetime.now() - timedelta(days=90)).delete()
    db.commit()
    return {"ok": True}

@app.get("/api/statistik")
@limiter.limit("10/minute")
def statistik(request: Request, tage: int = 7, db: Session = Depends(get_db)):
    # Nur für den Betreiber (Header X-Admin-Token = ADMIN_TOKEN)
    token = os.environ.get("ADMIN_TOKEN", "")
    if not token or not hmac.compare_digest(request.headers.get("X-Admin-Token", ""), token):
        raise HTTPException(status_code=403, detail="Kein Zugriff")
    seit = datetime.now() - timedelta(days=max(1, min(tage, 90)))
    q = db.query(Ereignis).filter(Ereignis.datum >= seit)
    zaehler = {t: q.filter(Ereignis.typ == t).count() for t in ("start", "ende", "fehler")}
    fehler = q.filter(Ereignis.typ == "fehler").order_by(Ereignis.datum.desc()).limit(30).all()
    return {
        "zeitraum_tage": tage,
        "spiele_gestartet": zaehler["start"],
        "spiele_beendet": zaehler["ende"],
        "fehler": zaehler["fehler"],
        "letzte_fehler": [{"datum": f.datum.isoformat(), "info": f.info} for f in fehler],
    }
