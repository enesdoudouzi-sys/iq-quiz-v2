"""Automatische Tests für den Quiz-Server.

Ausführen (im Ordner backend):  python -m pytest -q
"""
import collections
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("ADMIN_TOKEN", "test-token")


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # eigene SQLite-Datei pro Test
    for mod in ("main", "database"):
        sys.modules.pop(mod, None)
    from fastapi.testclient import TestClient
    import main
    main.limiter.enabled = False
    return TestClient(main.app), main


def richtig(main, sid, level):
    return next(f for f in main.sessions[sid]["fragen"] if f["level"] == level)["richtig"]


def falsch(main, sid, level):
    return next(k for k in "ABCD" if k != richtig(main, sid, level))


def neues_spiel(c, name="Tester"):
    return c.post("/api/start", json={"name": name}).json()["session_id"]


# ── Fragen ────────────────────────────────────────────────────────────────
def test_fragen_ohne_duplikate_und_vollstaendig():
    import fragen as F
    texte = [f["frage"].strip().lower() for f in F.ALLE_FRAGEN]
    assert len(texte) == len(set(texte))
    for f in F.ALLE_FRAGEN:
        assert set(f["antworten"]) == {"A", "B", "C", "D"}
        assert f["richtig"] in "ABCD"
        assert len(set(f["antworten"].values())) == 4
        assert f.get("erklaerung")
        assert f["schwierigkeit"] in (1, 2, 3)


def test_antworten_gleichmaessig_verteilt():
    import fragen as F
    zaehler = collections.Counter()
    for _ in range(300):
        zaehler.update(f["richtig"] for f in F.get_random_fragen(15))
    gesamt = sum(zaehler.values())
    for k in "ABCD":
        assert 0.20 < zaehler[k] / gesamt < 0.30


def test_schwierigkeit_steigt():
    import fragen as F
    stufen = [f["schwierigkeit"] for f in F.get_random_fragen(15)]
    assert stufen == [1] * 5 + [2] * 5 + [3] * 5


def test_tages_challenge_fuer_alle_gleich():
    import fragen as F
    a, b = F.get_daily_fragen("2026-01-01"), F.get_daily_fragen("2026-01-01")
    assert [(f["frage"], f["richtig"]) for f in a] == [(f["frage"], f["richtig"]) for f in b]


# ── Spielablauf ───────────────────────────────────────────────────────────
def test_frage_verraet_keine_loesung(client):
    c, _ = client
    sid = neues_spiel(c)
    assert "richtig" not in c.get(f"/api/frage/{sid}/1").json()


def test_level_reihenfolge_wird_erzwungen(client):
    c, main = client
    sid = neues_spiel(c)
    r = c.post("/api/antwort", json={"session_id": sid, "level": 2, "antwort": "A"})
    assert r.status_code == 400


def test_doppel_chance_und_ueberspringen(client):
    c, main = client
    sid = neues_spiel(c)
    assert c.post("/api/joker", json={"session_id": sid, "level": 1, "typ": "doppel"}).status_code == 200
    r = c.post("/api/antwort", json={"session_id": sid, "level": 1, "antwort": falsch(main, sid, 1)}).json()
    assert r == {"richtig": False, "zweiter_versuch": True}
    assert c.post("/api/antwort", json={"session_id": sid, "level": 1, "antwort": richtig(main, sid, 1)}).json()["richtig"]
    assert c.post("/api/joker", json={"session_id": sid, "level": 2, "typ": "skip"}).json() == {"typ": "skip"}
    assert c.post("/api/antwort", json={"session_id": sid, "level": 3, "antwort": richtig(main, sid, 3)}).json()["richtig"]
    assert c.post("/api/joker", json={"session_id": sid, "level": 4, "typ": "skip"}).status_code == 400


# ── Bestenliste ───────────────────────────────────────────────────────────
def test_highscore_nur_mit_echtem_spiel(client):
    c, _ = client
    r = c.post("/api/highscores", json={"name": "Hacker", "iq": 200, "level": 15})
    assert r.status_code == 400


def test_highscore_wert_kommt_vom_server(client):
    c, main = client
    sid = neues_spiel(c)
    for lvl in range(1, 4):
        c.post("/api/antwort", json={"session_id": sid, "level": lvl, "antwort": richtig(main, sid, lvl)})
    c.post("/api/antwort", json={"session_id": sid, "level": 4, "antwort": falsch(main, sid, 4)})
    for lvl in range(5, 16):  # Weiterspielen erhöht das Ergebnis nicht mehr
        c.post("/api/antwort", json={"session_id": sid, "level": lvl, "antwort": richtig(main, sid, lvl)})
    assert c.post("/api/highscores", json={"name": "Enes", "iq": 200, "level": 15, "session_id": sid}).json() == {"ok": True}
    eintrag = c.get("/api/highscores").json()[0]
    assert eintrag["iq"] < 200 and eintrag["level"] == 3
    # nur einmal pro Spiel
    assert c.post("/api/highscores", json={"name": "Enes", "iq": 1, "level": 1, "session_id": sid}).status_code == 400


@pytest.mark.parametrize("name", ["F1ck dich", "   "])
def test_ungueltige_namen_werden_abgelehnt(client, name):
    c, _ = client
    assert c.post("/api/start", json={"name": name}).status_code == 422


def test_html_im_namen_wird_entfernt(client):
    c, main = client
    sid = neues_spiel(c, "<b>Enes</b>")
    assert "<" not in main.sessions[sid]["name"] and ">" not in main.sessions[sid]["name"]


def test_wochen_bestenliste(client):
    c, main = client
    import database
    from datetime import datetime, timedelta
    for name in ("Alt", "Neu"):
        sid = neues_spiel(c, name)
        c.post("/api/antwort", json={"session_id": sid, "level": 1, "antwort": richtig(main, sid, 1)})
        c.post("/api/highscores", json={"name": name, "iq": 0, "level": 0, "session_id": sid})
    db = database.SessionLocal()
    db.query(database.Highscore).filter_by(name="Alt").update({"datum": datetime.now() - timedelta(days=10)})
    db.commit()
    assert {e["name"] for e in c.get("/api/highscores").json()} == {"Alt", "Neu"}
    assert [e["name"] for e in c.get("/api/highscores?zeitraum=woche").json()] == ["Neu"]


# ── Betreiber-Endpunkte ───────────────────────────────────────────────────
def test_statistik_und_kontakt_nur_mit_token(client):
    c, _ = client
    assert c.post("/api/log", json={"typ": "fehler", "info": "Test"}).json() == {"ok": True}
    assert c.post("/api/log", json={"typ": "unbekannt"}).status_code == 422
    assert c.get("/api/statistik").status_code == 403
    stat = c.get("/api/statistik", headers={"X-Admin-Token": "test-token"}).json()
    assert stat["fehler"] == 1
    assert c.post("/api/kontakt", json={"name": "A", "email": "a@b.de", "nachricht": "Hallo Welt"}).json() == {"ok": True}
    assert c.get("/api/kontakt").status_code == 403
    assert len(c.get("/api/kontakt", headers={"X-Admin-Token": "test-token"}).json()) == 1


def test_uebersetzungen_vollstaendig():
    import fragen as F
    ids = {F.frage_id(f) for f in F.ALLE_FRAGEN}
    for lang in ("en", "tr"):
        tr = F._UEBERSETZUNGEN[lang]
        assert ids <= set(tr), f"{lang}: {len(ids - set(tr))} fehlen"
        for v in tr.values():
            assert len(v["antworten"]) == 4 and len(set(v["antworten"])) == 4


def test_start_englisch(client):
    c, main = client
    for sprache, verboten in (("en", "Welche"), ("tr", "Welche")):
        sid = c.post("/api/start", json={"name": "Tester", "sprache": sprache}).json()["session_id"]
        texte = " ".join(f["frage"] for f in main.sessions[sid]["fragen"])
        assert verboten not in texte and "Wie viele" not in texte


def test_ip_nicht_faelschbar(client):
    c, main = client
    from types import SimpleNamespace
    class R:
        headers = {"x-forwarded-for": "1.2.3.4, 9.9.9.9", "cf-connecting-ip": "5.5.5.5"}
        client = SimpleNamespace(host="198.51.100.10")
    assert main.client_ip(R()) == "198.51.100.10"


@pytest.mark.parametrize("konfiguriert", [None, ""])
def test_proxy_netze_muessen_explizit_konfiguriert_sein(client, monkeypatch, konfiguriert):
    c, main = client
    from ipaddress import ip_network
    from types import SimpleNamespace
    if konfiguriert is None:
        monkeypatch.delenv("TRUSTED_PROXY_IPS", raising=False)
    else:
        monkeypatch.setenv("TRUSTED_PROXY_IPS", konfiguriert)
    monkeypatch.setattr(main, "_TRUSTED_PROXY_NETZE", main._vertrauenswuerdige_proxy_netze())
    assert main._TRUSTED_PROXY_NETZE == ()

    class R:
        headers = {"x-forwarded-for": "203.0.113.7", "cf-connecting-ip": "203.0.113.8"}
        client = SimpleNamespace(host="104.16.1.10")

    assert main.client_ip(R()) == "104.16.1.10"

    monkeypatch.setenv("TRUSTED_PROXY_IPS", "192.0.2.0/24")
    assert main._vertrauenswuerdige_proxy_netze() == (ip_network("192.0.2.0/24"),)


def test_ungueltige_proxy_cidr_wird_nicht_ignoriert(client, monkeypatch):
    c, main = client
    monkeypatch.setenv("TRUSTED_PROXY_IPS", "keine-cidr")
    with pytest.raises(ValueError, match="Ungueltiger Eintrag in TRUSTED_PROXY_IPS"):
        main._vertrauenswuerdige_proxy_netze()


def test_ip_hinter_vertrauenswuerdigem_proxy(client, monkeypatch):
    c, main = client
    from ipaddress import ip_network
    from types import SimpleNamespace
    monkeypatch.setattr(main, "_TRUSTED_PROXY_NETZE", (
        ip_network("192.0.2.0/24"),
    ))
    class R:
        def __init__(self, host, headers):
            self.client = SimpleNamespace(host=host)
            self.headers = headers
    # Ein vertrauenswuerdiger Proxy haengt seine vorgelagerte Adresse an die Kette.
    assert main.client_ip(R(
        "192.0.2.10",
        {"x-forwarded-for": "5.5.5.5, 104.16.1.1", "cf-connecting-ip": "5.5.5.5"},
    )) == "5.5.5.5"
    # Vom Client gesetzte linke XFF-Werte werden beim Rechts-nach-links-Lesen ignoriert.
    assert main.client_ip(R(
        "192.0.2.10",
        {"x-forwarded-for": "6.6.6.6, 203.0.113.7, 192.0.2.11"},
    )) == "203.0.113.7"
    assert main.client_ip(R(
        "192.0.2.10",
        {"x-forwarded-for": "203.0.113.7,,192.0.2.11"},
    )) == "192.0.2.10"


def test_cf_connecting_ip_gilt_bei_malformed_xff_vom_trusted_cloudflare_peer(client, monkeypatch):
    c, main = client
    from types import SimpleNamespace
    monkeypatch.setattr(main, "_TRUSTED_PROXY_NETZE", tuple(main._CF_NETZE))

    class R:
        headers = {
            "x-forwarded-for": "203.0.113.7,,192.0.2.11",
            "cf-connecting-ip": "198.51.100.25",
        }
        client = SimpleNamespace(host="104.16.1.10")

    assert main.client_ip(R()) == "198.51.100.25"


def test_rate_limit_ignoriert_gefaelschte_forwarded_header(client):
    c, main = client
    main.limiter.enabled = True
    try:
        for i in range(10):
            r = c.post(
                "/api/start",
                headers={"X-Forwarded-For": f"198.51.100.{i + 1}"},
                json={"name": "Tester"},
            )
            assert r.status_code == 200
        r = c.post(
            "/api/start",
            headers={"X-Forwarded-For": "203.0.113.99"},
            json={"name": "Tester"},
        )
        assert r.status_code == 429
    finally:
        main.limiter.enabled = False


def test_spiel_ueberlebt_neustart(client):
    c, main = client
    sid = neues_spiel(c)
    r = c.post("/api/antwort", json={"session_id": sid, "level": 1, "antwort": richtig(main, sid, 1)})
    assert r.json()["richtig"] is True
    # Neustart simulieren: Arbeitsspeicher leeren, nur die Datenbank bleibt
    main.sessions._cache.clear()
    # Spiel läuft mit Level 2 weiter, der Fortschritt ist erhalten
    assert c.get(f"/api/frage/{sid}/2").status_code == 200
    r = c.post("/api/antwort", json={"session_id": sid, "level": 2, "antwort": richtig(main, sid, 2)})
    assert r.status_code == 200 and r.json()["richtig"] is True


def test_abgelaufene_session_wird_abgelehnt(client):
    c, main = client
    sid = neues_spiel(c)
    main.sessions._cache.clear()
    main.sessions.ttl = -1  # alles gilt als abgelaufen
    assert c.get(f"/api/frage/{sid}/1").status_code == 404


def test_fragen_json_format():
    """Jede Frage in daten/fragen.json muss vollständig und gültig sein."""
    import fragen as F
    pflicht = {"kategorie", "schwierigkeit", "frage", "antworten", "richtig", "erklaerung"}
    for i, f in enumerate(F.ALLE_FRAGEN):
        fehlt = pflicht - set(f)
        assert not fehlt, f"Frage {i} ({f.get('frage', '?')[:40]}): fehlt {fehlt}"
        assert f["schwierigkeit"] in (1, 2, 3), f"Frage {i}: schwierigkeit muss 1, 2 oder 3 sein"
        assert len(set(f["antworten"].values())) == 4, f"Frage {i}: Antworten nicht eindeutig"
        assert f["frage"].strip() and f["erklaerung"].strip(), f"Frage {i}: leerer Text"


def test_metrics_nur_mit_token(client, monkeypatch):
    c, main = client
    monkeypatch.delenv("METRICS_OFFEN", raising=False)
    monkeypatch.setenv("ADMIN_TOKEN", "geheim")
    assert c.get("/metrics").status_code == 403
    assert c.get("/metrics", headers={"Authorization": "Bearer falsch"}).status_code == 403
    assert c.get("/metrics", headers={"Authorization": "Bearer geheim"}).status_code == 200


def test_metrics_zaehlen_spiele_und_antworten(client, monkeypatch):
    c, main = client
    monkeypatch.setenv("METRICS_OFFEN", "true")
    sid = neues_spiel(c)
    c.post("/api/antwort", json={"session_id": sid, "level": 1, "antwort": richtig(main, sid, 1)})
    text = c.get("/metrics").text
    assert 'iqquiz_spiele_gestartet_total{modus="normal",sprache="de"}' in text
    assert 'iqquiz_antworten_total{richtig="true"}' in text
    # Routen-Vorlage statt echter Session-ID im Label
    assert 'route="/api/frage/{session_id}/{level}"' in text or 'route="/api/start"' in text
    assert sid not in text


def test_logs_sind_json_ohne_ip_und_session(client, caplog):
    import json as _json, logging
    import observability as obs
    c, main = client
    sid = neues_spiel(c)
    with caplog.at_level(logging.INFO, logger="iqquiz"):
        c.get(f"/api/frage/{sid}/1", headers={"X-Forwarded-For": "203.0.113.7"})
    fmt = obs.JsonFormatter()
    zeilen = [fmt.format(r) for r in caplog.records if r.name == "iqquiz"]
    eintraege = [_json.loads(z) for z in zeilen]          # jede Zeile ist gültiges JSON
    assert any(e.get("route") == "/api/frage/{session_id}/{level}" and e.get("status") == 200
               for e in eintraege)
    alles = "\n".join(zeilen)
    assert "203.0.113.7" not in alles and sid not in alles  # keine IP, keine Session-ID
