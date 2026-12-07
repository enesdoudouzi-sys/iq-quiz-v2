<div align="center">

# 🧠 IQ Quiz

**Full-Stack-Quiz-App mit 567 Fragen in 17 Kategorien, Fragen auf Deutsch, Englisch und Türkisch sowie einer Oberfläche in 7 Sprachen.**
*(Unterhaltung, kein wissenschaftlicher IQ-Test.)*

[![Live](https://img.shields.io/badge/Live-Spielen-2563eb?style=for-the-badge&logo=github)](https://enesdoudouzi-sys.github.io/iq-quiz-v2)
&nbsp;
![Python](https://img.shields.io/badge/Python-FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![Android](https://img.shields.io/badge/Android-Capacitor-3DDC84?style=for-the-badge&logo=android&logoColor=white)
![React](https://img.shields.io/badge/React-TypeScript-3178C6?style=for-the-badge&logo=react&logoColor=white)

### 👉 [**Jetzt spielen**](https://enesdoudouzi-sys.github.io/iq-quiz-v2) · [**Android-App**](https://enesdoudouzi-sys.github.io/iq-quiz-v2/download.html)

</div>

![IQ Quiz Vorschau](screenshots/start.png)

---

## 📖 Was die App macht

- **567 Fragen** in 17 Kategorien, Fragen auf **Deutsch, Englisch und Türkisch**; die klassische Oberfläche unterstützt **7 Sprachen**
- Pro Runde **15 Fragen**, die immer schwerer werden, mit Timer
- **6 Joker**, z. B. 50:50, Telefon, Publikum, Überspringen und Doppelte Chance
- **IQ-Auswertung** am Ende
- **Bestenliste:** gesamt und wöchentlich
- **Tagesquiz:** Alle Spieler bekommen am selben Tag dieselben Fragen.
- **Plattformen:** Website, Android-App auf Basis von Capacitor und itch.io. Eine Veröffentlichung bei Google Play ist geplant.

## 🏗️ Architektur

```
Handy-App / Website / itch.io   →   Server (REST-API)   →   Datenbank
 HTML, CSS, JavaScript             Python + FastAPI         PostgreSQL via `DATABASE_URL`
 Capacitor (Android)               gehostet auf Render      SQLite ohne `DATABASE_URL`
```

`backend/database.py` verwendet `DATABASE_URL`, wenn die Variable gesetzt ist. Ohne sie wird `sqlite:///./iqquiz.db` verwendet. PostgreSQL eignet sich für eine dauerhafte Bereitstellung; die lokale SQLite-Datei auf einem flüchtigen Hosting-Dateisystem (z. B. im kostenlosen Render-Tarif) ist nicht dauerhaft.

### Der Weg einer Antwort (der wichtigste Ablauf)
1. Der Spieler tippt auf „B“. `app.js` schickt eine **HTTP-POST-Anfrage** an `/api/antwort`.
2. Der Server (`backend/main.py`) prüft, ob die Antwort richtig ist, und schickt **JSON** zurück, z. B. `{"richtig": true, "iq": 110}`.
3. `app.js` liest das JSON und färbt den Knopf grün oder rot.

## 📁 Projektstruktur

```
iq-quiz-v2/
├── index.html, style.css      → Website: Inhalt (HTML) und Design (CSS)
├── app.js                     → Website: Logik (JavaScript, Spielablauf)
├── i18n.js                    → Oberflächentexte in 7 Sprachen
├── datenschutz.html …         → Rechtliche Seiten
├── www/                       → Android-App-Inhalt, automatisch erzeugt (npm run build:www)
├── scripts/build-www.mjs      → erzeugt www/ aus den Website-Dateien
├── android/                   → Android-Projekt (Capacitor), daraus entsteht das AAB
├── backend/                   → Server (Python)
│   ├── main.py                → API-Endpunkte (/api/start, /api/antwort, /api/joker …)
│   ├── daten/fragen.json      → alle 567 Fragen (hier neue Fragen eintragen)
│   ├── fragen.py              → Fragen laden, Mischen, Schwierigkeit, Übersetzung
│   ├── session_store.py       → laufende Spiele in der Datenbank
│   ├── observability.py       → JSON-Logs und Prometheus-Metriken
│   ├── database.py            → Datenbank-Tabellen (SQLAlchemy)
│   ├── uebersetzungen/        → en.json, tr.json
│   └── tests/                 → Automatische Tests (pytest)
├── deploy/helm/iq-quiz/       → Helm-Chart für Kubernetes (siehe deploy/README.md)
└── web-react/                 → React-Vorschau unter /react/; die klassische App bleibt bis zur Funktionsparität auf der Hauptseite
```

## 🛠️ Tech-Stack

| Bereich | Technik |
|---|---|
| Frontend | HTML5 · CSS3 · JavaScript · Service Worker (offline) |
| Frontend (neu) | React · TypeScript · Tailwind CSS · Vite · Vitest |
| Mobile | Capacitor (Android-App; AAB-Build; Google-Play-Veröffentlichung geplant) |
| Backend | Python · FastAPI · Pydantic · slowapi |
| Datenbank | PostgreSQL über `DATABASE_URL` · SQLite-Fallback · SQLAlchemy |
| Deployment | Render-API-Endpunkt in der Client-Konfiguration · GitHub-Pages- und itch.io-Workflows |
| DevOps | Docker (non-root, Health-Check) · docker-compose mit PostgreSQL · Helm-Chart für Kubernetes · CI-Pipeline (GitHub Actions) mit Image-Upload nach ghcr.io |
| Observability | Strukturierte JSON-Logs (ohne IP-Adressen) · Prometheus-Metriken unter `/metrics` |
| Qualität | pytest · Vitest · Git-Branches und Pull Requests |
| KI | Entwickelt mit Claude Code (Agentic Coding) |

## Tests und CI

Die Test- und Build-Schritte sind in `.github/workflows/tests.yml` definiert:

- Backend-Tests mit `pytest`, JavaScript-Syntaxprüfung und Prüfung, ob `www/` aktuell ist
- React-Tests mit Vitest und TypeScript-/Vite-Build
- Docker-Build mit Health-Check sowie Helm-Lint und Manifest-Render

Nach einem erfolgreichen Push auf `main` veröffentlicht der Workflow das Backend-Image in der GitHub Container Registry.

Das sind konfigurierte Prüfungen, keine Aussage über das Ergebnis des letzten Workflow-Laufs. Den aktuellen Status zeigt der Actions-Tab des Repositorys. Für das klassische JavaScript gibt es eine Syntaxprüfung; für Python ist kein separater Linter konfiguriert.

## Bekannte Grenzen

- Ohne `DATABASE_URL` nutzt das Backend eine lokale SQLite-Datei. Dauerhafte Bestenlisten und Spielstände setzen eine persistente Datenbank voraus.
- Tabellen werden beim Start mit SQLAlchemy `create_all` angelegt. Eine versionierte Datenbankmigration ist im Repository nicht eingerichtet.
- Das React-Frontend ist eine Vorschau unter `/react/`; die klassische Website bleibt bis zur Funktionsparität die Hauptoberfläche. React unterstützt derzeit drei Oberflächensprachen.
- Die Android-App basiert auf Capacitor. Die Veröffentlichung bei Google Play ist geplant; ein veröffentlichter Play-Store-Status wird hier nicht behauptet.

## 💡 Wichtige technische Entscheidungen

**Die richtige Antwort bleibt auf dem Server**
Alles im Browser kann der Nutzer lesen. Deshalb schickt der Server nur Frage und Antwortmöglichkeiten. Ob eine Antwort richtig ist und welcher IQ herauskommt, berechnet nur der Server.

**Highscores werden serverseitig geprüft**
Jedes Spiel bekommt eine Session-ID. Ein Ergebnis lässt sich nur mit einer gültigen Session und einmal pro Spiel eintragen. Punktzahl und Anzeigename kommen aus der Session, nicht aus der Anfrage. Tagesquiz-Ergebnisse können nur in die Tages-Bestenliste und normale Ergebnisse nur in die Gesamt-Bestenliste eingetragen werden. Nach der ersten falschen Antwort wird die Punktzahl eingefroren.

**Rate-Limit**
`slowapi` zählt die Anfragen pro Client-IP, z. B. höchstens 10 Spielstarts pro Minute. Weitergeleitete Header werden nur ausgewertet, wenn die direkte Gegenstelle in einem explizit konfigurierten Trusted-Proxy-CIDR liegt. Es sind keine Provider-CIDRs vorkonfiguriert; insbesondere werden Cloudflare-Netze nicht automatisch als vertrauenswürdig behandelt. Die tatsächlichen CIDRs des direkten Proxy-Hops müssen als kommaseparierte Liste in `TRUSTED_PROXY_IPS` eingetragen werden. Die `X-Forwarded-For`-Kette wird von rechts nach links ausgewertet; `CF-Connecting-IP` wird nur bei einer bereits vertrauenswürdigen Proxy-Verbindung und einem nachgewiesenen Cloudflare-Hop verwendet. Ist `TRUSTED_PROXY_IPS` leer oder fehlt, werden Forwarded-Header ignoriert und die direkte Gegenstelle verwendet. Provider-CIDRs aus der Hosting-Konfiguration übernehmen; keine beliebigen oder pauschal breiten Netze eintragen.

Im Helm-Chart lässt sich dieselbe Einstellung über `trustedProxyIps` setzen; der Standardwert ist leer, da die konkreten Provider-CIDRs deploymentabhängig sind und hier nicht vorgegeben werden. Hinter einem Reverse Proxy ohne passende CIDR-Konfiguration kann die Rate-Limitierung alle Anfragen unter der Proxy-Adresse zusammenfassen; vor dem Produktiveinsatz daher den direkten Proxy-Hop des Hosters verifizieren und konfigurieren.

**Faire Fragen**
Die Antworten werden zufällig gemischt, die Schwierigkeit steigt im Lauf der Runde. Das Tagesquiz nutzt einen Seed aus dem Datum: Alle bekommen dieselben Fragen, ohne dass etwas gespeichert werden muss.

**Übersetzungen**
Jede Frage hat eine feste ID, einen SHA-1-Hash des Fragetexts. Die Übersetzung wird über diese ID eingesetzt, bevor die Antworten gemischt werden. So bleibt die richtige Antwort in jeder Sprache korrekt.

## 🔒 Sicherheit

| Maßnahme | Umsetzung |
|---|---|
| SQL-Injection | SQLAlchemy übergibt Werte als Parameter, nie als zusammengebauten SQL-Text |
| Eingaben | Pydantic-Validatoren prüfen Länge und Zeichen; Namensfilter gegen Beleidigungen |
| Admin-Endpunkte | `X-Admin-Token`, Vergleich mit `hmac.compare_digest` (Schutz vor Timing-Angriffen) |
| CORS | Nur die eigenen Domains dürfen die API aufrufen |
| Spam | Honeypot-Feld im Kontaktformular |
| Laufende Spiele | In der Datenbank gespeichert (überleben Neustarts und Deploys), laufen nach 3 Stunden ab |
| Fehler-Statistik | Anonym; Einträge werden nach 90 Tagen gelöscht |

## 🚀 Lokal starten

**Backend:**
```bash
git clone https://github.com/enesdoudouzi-sys/iq-quiz-v2.git
cd iq-quiz-v2/backend
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
python3 -m uvicorn main:app --reload      # http://localhost:8000
python3 -m pytest                         # Tests ausführen
```

**Mit Docker (Backend + PostgreSQL):**
```bash
docker compose up --build        # API: http://localhost:8000/health
docker compose down              # stoppen (Daten bleiben im Volume)
```

**Neues React-Frontend:**
```bash
cd web-react
npm install
npm run dev        # Entwicklungsserver
npm test           # Tests ausführen
npm run build      # fertige Dateien in dist/
```

**Android-App bauen:**
```bash
npm run cap:sync          # erzeugt www/ aus den Website-Dateien und kopiert es ins Android-Projekt
cd android && ./gradlew bundleRelease
```
`www/` wird **nicht von Hand bearbeitet**: Änderungen immer in `index.html`, `app.js` usw. im Hauptordner machen.
Blöcke, die nur auf die Website gehören, stehen in `index.html` zwischen `<!-- nur-web -->` und `<!-- /nur-web -->`.

## 📚 Lernplan (Weg zum KI-Softwareentwickler)

| Woche | Thema | Woran gelernt wird | Aufgabe |
|---|---|---|---|
| 1 | JavaScript-Logik: Variablen, `if`, Schleifen, Funktionen, Arrays | `web-react/src/quizLogik.ts` | `SEKUNDEN_PRO_FRAGE` von 30 auf 20 ändern und die Tests laufen lassen |
| 2 | HTTP: GET/POST, JSON, Statuscodes 200/400/404/429 | `web-react/src/api/client.ts` | Browser-Entwicklertools (F12 → Netzwerk), eine Runde spielen, jede Anfrage ansehen |
| 3 | Git: `status`, `add`, `commit`, `push`, `branch`, Pull Requests | dieses Repository | Eine kleine Änderung komplett allein machen |
| 4+ | React, TypeScript, Supabase (Login), Docker, Node.js/Express, n8n | `web-react/` und neue Teile | Eins nach dem anderen |

**Regeln:**
- Ein Thema pro Sitzung.
- Ich mache den ersten Versuch selbst, die KI hilft und erklärt.
- Wichtige Dinge vor neuen Technologien.

## 🗺️ Roadmap

- [x] Website, Capacitor-Android-Build und Deployment-Workflows für GitHub Pages und itch.io eingerichtet
- [x] 567 Fragen in 3 Sprachen, Tests, Sicherheit
- [ ] Veröffentlichung der Android-App bei Google Play
- [ ] Dauerhafte Datenbank (Neon/Postgres) aktivieren
- [ ] Neues Frontend in React + TypeScript live schalten
- [ ] Spieler-Login mit Supabase
- [x] Docker + docker-compose (Backend + PostgreSQL)
- [x] Helm-Chart für Kubernetes, JSON-Logs, Prometheus-Metriken
- [ ] Cloudflare, n8n-Automatisierung
- [x] GitHub-Actions-Workflows für Tests, Builds und Deployments eingerichtet

---

<div align="center">

Entwickelt von **Enes Doudouzi** · DevOps-Bootcamp evoila 2024 (Linux, Docker, Kubernetes, GitLab CI, ArgoCD) · [@enesdoudouzi-sys](https://github.com/enesdoudouzi-sys)

</div>
