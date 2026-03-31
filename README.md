# Hohenberg Pflegemanager

**Digitales Management-System für Garten- und Landschaftspflege**

Ein vollständiges Full-Stack-System zur Verwaltung von Kunden, Liegenschaften, Arbeitsprotokollen, Foto-Dokumentation und E-Mail-Benachrichtigungen — optimiert für den mobilen Einsatz durch Pflegeteams im Außendienst.

---

## Systemarchitektur

```
┌─────────────────────────────────────────────────────────────────────┐
│                     HOHENBERG PFLEGEMANAGER                        │
├─────────────┬──────────────┬──────────────┬────────────────────────┤
│  Mobile App │  Dashboard   │  Dashboard   │      Backend API       │
│  (React)    │  (Streamlit) │  (React)     │      (FastAPI)         │
│  Port 5175  │  Port 8501   │  Port 5176   │      Port 8510         │
├─────────────┴──────────────┴──────────────┤                        │
│           ← API-Key (X-API-Key) →         │   SQLite WAL-Modus     │
│           ← CORS restricted →             │   Multi-User-fähig     │
└───────────────────────────────────────────┴────────────────────────┘
```

| Komponente | Port | Technologie | Beschreibung |
|---|---|---|---|
| **Backend API** | 8510 | FastAPI + Uvicorn | REST-API mit 38+ Endpoints |
| **Mobile App** | 5175 | React + Vite + Tailwind | Aufgabenerfassung für Außendienst |
| **Streamlit Dashboard** | 8501 | Streamlit + Plotly + Folium | Verwaltungs-Dashboard |
| **React Dashboard** | 5176 | React + Vite + Recharts | Modernes Management-Dashboard |

---

## Projektstruktur

```
Gartenpflege/
├── backend/
│   ├── main.py                 # FastAPI Backend (38+ Endpoints, API-Key Middleware)
│   ├── database.py             # Connection Pool + WAL-Modus
│   ├── backup.py               # Hot-Backup System (ZIP + SHA256)
│   └── __init__.py
│
├── frontend/                   # Mobile App (React)
│   ├── src/
│   │   ├── App.jsx             # Hauptkomponente mit Navigation
│   │   ├── main.jsx            # Entry Point + globaler API-Key Fetch-Wrapper
│   │   ├── config.js           # API_BASE, API_KEY, apiFetch()
│   │   ├── index.css           # Tailwind CSS
│   │   └── components/
│   │       ├── Header.jsx          # App-Header mit Mitarbeiter-Name
│   │       ├── TasksPage.jsx       # Aufgaben-Erfassung (Hauptseite)
│   │       ├── TaskCard.jsx        # Einzelne Aufgaben-Karte
│   │       ├── CategorySection.jsx # Aufgaben-Kategorie
│   │       ├── HistoryPage.jsx     # Arbeitshistorie
│   │       ├── MapPage.jsx         # Liegenschaften-Karte (Leaflet)
│   │       ├── PhotoCapture.jsx    # Foto-Aufnahme & Upload
│   │       ├── MailNotify.jsx      # E-Mail-Benachrichtigung
│   │       └── MailAdmin.jsx       # Mail-Verwaltung
│   ├── package.json
│   └── vite.config.js
│
├── dashboard-react/            # Management-Dashboard (React)
│   ├── src/
│   │   ├── App.jsx             # Dashboard mit Tab-Navigation
│   │   ├── main.jsx            # Entry Point + API-Key Fetch-Wrapper
│   │   └── tabs/
│   │       ├── TabUebersicht.jsx   # Kunden & Liegenschaften
│   │       ├── TabStatistik.jsx    # Charts & Karten-Statistiken
│   │       ├── TabProtokolle.jsx   # Arbeitsprotokolle-Verwaltung
│   │       ├── TabDatenbank.jsx    # Raw-Table DB-Editor
│   │       ├── TabMail.jsx         # Mail-System Verwaltung
│   │       └── TabBackup.jsx       # Backup & Restore
│   ├── package.json
│   └── vite.config.js
│
├── dashboard/                  # Streamlit Dashboard
│   ├── app.py                  # Dashboard-App (6 Tabs)
│   └── assets/                 # Statische Assets
│
├── data/
│   └── Master.db               # SQLite Datenbank (WAL-Modus)
│
├── uploads/fotos/              # Foto-Speicher
├── backups/                    # Automatische Backups (ZIP)
│
├── scripts/
│   ├── start_system.bat        # 1-Klick System-Start (alle 4 Services)
│   ├── stop_system.bat         # System sauber stoppen
│   └── geocode_missing.py      # Koordinaten für Liegenschaften (Nominatim)
│
├── tests/                      # Test-Suite (119 Tests)
│   ├── test_system.py          # Produktions-Prüfung (15 Gruppen, 116+ Tests)
│   ├── test_api_backup.py      # Backup-System Tests
│   ├── test_api_raw_table.py   # DB-Editor Tests
│   ├── test_api_customers.py   # Kunden-API Tests
│   ├── test_api_tasks.py       # Aufgaben-API Tests
│   ├── test_api_photos.py      # Foto-API Tests
│   ├── test_api_mail.py        # Mail-System Tests
│   ├── test_security.py        # Sicherheits-Tests
│   ├── test_database.py        # Datenbank-Tests
│   ├── test_integration.py     # Integrations-Tests
│   ├── test_production_db.py   # Produktions-DB Prüfung
│   ├── load_test.py            # Lasttests (100+ User)
│   └── conftest.py             # Pytest Konfiguration
│
├── migration/                  # Migrations-Scripts
├── archive/                    # Archivierte alte Dateien
│
├── .env                        # Konfiguration (Ports, API-Key)
├── requirements.txt            # Python-Abhängigkeiten
├── START.bat                   # Schnellstart
├── STOP.bat                    # Schnellstopp
├── CHANGELOG.md                # Änderungsprotokoll
└── README.md                   # Diese Datei
```

---

## Features

### Kunden- & Liegenschafts-Verwaltung
- 52 Kunden mit 400 Liegenschaften und 3.663 Leistungen
- Hierarchische Struktur: Kunde → Liegenschaften → Aufgaben
- Interaktive Karte mit Leaflet (Koordinaten via OpenStreetMap Geocoding)
- Kontaktverwaltung pro Kunde (59 Kontakte)

### Arbeitsprotokoll-Erfassung (Mobile App)
- Mitarbeiter wählt Kunde → Liegenschaft → erledigte Aufgaben
- Freitext-Notizen und Foto-Dokumentation
- Erfolgs-Animation nach Protokoll-Erstellung
- Offline-fähige Mitarbeiter-Name Speicherung (localStorage)
- 3-Tab-Navigation: Aufgaben | Karte | Verlauf

### Foto-System
- Foto-Upload (Einzel & Batch) mit Vorschau
- Unterstützte Formate: JPG, PNG, GIF, WebP, BMP, TIFF
- Max. 20 MB pro Datei
- Automatische Zuordnung zu Liegenschaft und Protokoll
- Sicherheitsvalidierung (keine .exe, .php, .bat etc.)

### Mail-System
- **10 SMTP-Provider** vorkonfiguriert:
  - Microsoft 365, Gmail, GMX, WEB.DE, IONOS, Strato
  - Mailtrap (Sandbox), Brevo, SMTP2GO, Mailjet
- **Vorlagen-System** mit 12 Platzhaltern:
  - `{empfaenger_name}`, `{belegenheit}`, `{arbeiten_liste}`, `{datum}`, `{mitarbeiter}` u.v.m.
- Editierbare Mail-Vorschau vor dem Versenden
- CC/BCC-Unterstützung mit Standard-Werten
- Foto-Anhänge direkt aus der Liegenschaft
- Mitarbeiter-Profile mit individuellen Signaturen
- Mail-Historie mit Status-Tracking und Suche
- Microsoft OAuth 2.0 (Device Code Flow) Unterstützung

### Backup-System
- **Hot-Backup** im laufenden Betrieb (SQLite Online Backup API)
- ZIP-Komprimierung (Datenbank + Fotos)
- SHA256-Checksumme + PRAGMA integrity_check
- Automatische Rotation (max. 30 Backups)
- Wiederherstellen mit Sicherheitsbackup vor Restore
- DB-Statistiken (Größe, Tabellen-Counts, WAL-Status)

### Datenbank-Editor (Raw-Table API)
- Direkter Lese-/Schreibzugriff auf alle 11 Tabellen
- Whitelist-Schutz (kein Zugriff auf System-Tabellen)
- SQL-Injection-Schutz
- Zeilen bearbeiten (PUT) und löschen (DELETE)

### Statistiken & Reporting
- Jahres- und Tagesübersicht der Arbeitsprotokolle
- Auswertung pro Kunde und pro Mitarbeiter
- Interaktive Charts (Recharts / Plotly)
- Karten-Visualisierung der Liegenschaften (Folium / Leaflet)

---

## Sicherheit

| Schutzmaßnahme | Details |
|---|---|
| **API-Key** | Alle API-Requests benötigen `X-API-Key` Header |
| **CORS** | Eingeschränkt auf `localhost:8501`, `:5175`, `:5176` |
| **Path-Traversal** | Schutz bei Foto-Uploads und Backup-Zugriff |
| **Upload-Validierung** | Nur Bildformate, max. 20 MB, keine ausführbaren Dateien |
| **SQL-Injection** | Parametrisierte Queries + Whitelist für Tabellennamen |
| **SMTP-Passwort** | Maskiert in API-Responses (`****`) |
| **Öffentliche Endpoints** | Nur `/api/healthcheck`, `/docs`, `/openapi.json` |

### API-Key Konfiguration

Der API-Key wird in der `.env` Datei definiert und automatisch von allen Frontends mitgesendet:

```env
API_KEY=<dein-sicherer-api-key>
```

Die Frontends laden den API-Key automatisch vom Backend-Endpoint `/api/config/api-key` — kein hardcoded Key mehr im Frontend-Code.

---

## Installation & Setup

### Voraussetzungen

- **Python 3.10+** (Anaconda oder Standard)
- **Node.js 18+** mit npm
- **Windows 10/11**

### 1. Python-Abhängigkeiten installieren

```bash
pip install -r requirements.txt
```

**Enthaltene Pakete:**

| Paket | Zweck |
|---|---|
| `fastapi` | Backend REST-API |
| `uvicorn[standard]` | ASGI Server |
| `pydantic` | Datenvalidierung |
| `python-multipart` | Datei-Uploads |
| `msal` | Microsoft OAuth |
| `streamlit` | Dashboard |
| `pandas` | Datenverarbeitung |
| `plotly` | Interaktive Charts |
| `folium` / `streamlit-folium` | Karten |
| `requests` | HTTP Client |
| `pytest` / `httpx` | Testing |

### 2. Frontend-Abhängigkeiten installieren

```bash
# Mobile App
cd frontend
npm install

# React Dashboard
cd ../dashboard-react
npm install
```

### 3. Umgebungsvariablen (.env)

```env
# Gartenpflege System Configuration
DB_PATH=data/Master.db
UPLOAD_DIR=uploads/fotos
BACKEND_PORT=8510
DASHBOARD_PORT=8501
FRONTEND_PORT=5175
DASHBOARD_REACT_PORT=5176

# API-Key Schutz (Header: X-API-Key)
API_KEY=<dein-sicherer-api-key>

# JWT Secret für Token-Signierung
JWT_SECRET=<dein-jwt-secret>

# Superuser-Zugangsdaten
SUPERUSER_USERNAME=admin
SUPERUSER_PASSWORD=<dein-sicheres-passwort>

# Erlaubte CORS-Origins (kommagetrennt)
ALLOWED_ORIGINS=http://localhost:5173,http://localhost:5174,http://greenzone.hopto.org
```

---

## System starten & stoppen

### 1-Klick Start (empfohlen)

```bash
scripts\start_system.bat
```

Startet automatisch alle 4 Services mit Health-Check und Status-Anzeige.

### 1-Klick Stopp

```bash
scripts\stop_system.bat
```

### Manueller Start (einzelne Services)

```bash
# Backend API
cd Gartenpflege
python -m uvicorn backend.main:app --host 0.0.0.0 --port 8510 --reload

# Streamlit Dashboard
streamlit run dashboard/app.py --server.port 8501

# Mobile App (React)
cd frontend
npm run dev

# React Dashboard
cd dashboard-react
npm run dev
```

### Erreichbarkeit nach dem Start

| Service | URL |
|---|---|
| Backend API | http://localhost:8510 |
| API Dokumentation | http://localhost:8510/docs |
| Streamlit Dashboard | http://localhost:8501 |
| Mobile App | http://localhost:5175 |
| React Dashboard | http://localhost:5176 |

---

## API-Referenz

### Kunden & Liegenschaften

| Methode | Endpoint | Beschreibung |
|---|---|---|
| `GET` | `/api/customers` | Alle Kunden abrufen |
| `GET` | `/api/properties/{customer_id}` | Liegenschaften eines Kunden |
| `GET` | `/api/map_properties` | Alle Liegenschaften mit Koordinaten |
| `GET` | `/api/tasks/{property_id}` | Aufgaben einer Liegenschaft |
| `GET` | `/api/contacts/{kunde_id}` | Kontakte eines Kunden |

### Arbeitsprotokolle

| Methode | Endpoint | Beschreibung |
|---|---|---|
| `POST` | `/api/log_work` | Arbeitsprotokoll erstellen |
| `GET` | `/api/history/{property_id}` | Historie einer Liegenschaft |
| `GET` | `/api/history_all` | Alle Protokolle |
| `GET` | `/api/stats` | Statistiken (Jahr, Tag, pro Kunde/Mitarbeiter) |

### Fotos

| Methode | Endpoint | Beschreibung |
|---|---|---|
| `POST` | `/api/upload_photo` | Einzelnes Foto hochladen |
| `POST` | `/api/upload_photos_batch` | Mehrere Fotos hochladen |
| `POST` | `/api/link_photos_to_protokoll` | Fotos einem Protokoll zuordnen |
| `GET` | `/api/photos/{liegenschaft_id}` | Fotos einer Liegenschaft |

### Mail-System

| Methode | Endpoint | Beschreibung |
|---|---|---|
| `GET` | `/api/mail/config` | SMTP-Konfiguration abrufen |
| `PUT` | `/api/mail/config` | SMTP-Konfiguration ändern |
| `GET` | `/api/mail/providers` | Verfügbare SMTP-Provider |
| `POST` | `/api/mail/provider/{key}` | Provider aktivieren |
| `POST` | `/api/mail/test` | Test-Mail senden |
| `POST` | `/api/send_mail` | E-Mail senden |
| `GET` | `/api/mail/vorlagen` | Mail-Vorlagen abrufen |
| `POST` | `/api/mail/vorlagen` | Vorlage erstellen |
| `PUT` | `/api/mail/vorlagen/{id}` | Vorlage bearbeiten |
| `DELETE` | `/api/mail/vorlagen/{id}` | Vorlage löschen |
| `GET` | `/api/mail/historie` | Mail-Historie |

### Mitarbeiter

| Methode | Endpoint | Beschreibung |
|---|---|---|
| `GET` | `/api/mitarbeiter` | Aktive Mitarbeiter |
| `GET` | `/api/mitarbeiter/all` | Alle Mitarbeiter (inkl. inaktive) |
| `POST` | `/api/mitarbeiter` | Mitarbeiter anlegen |
| `PUT` | `/api/mitarbeiter/{id}` | Mitarbeiter bearbeiten |
| `DELETE` | `/api/mitarbeiter/{id}` | Mitarbeiter deaktivieren |

### Backup

| Methode | Endpoint | Beschreibung |
|---|---|---|
| `GET` | `/api/backup/list` | Backup-Liste |
| `POST` | `/api/backup/create` | Neues Backup erstellen |
| `GET` | `/api/backup/verify/{file}` | Backup verifizieren (SHA256) |
| `POST` | `/api/backup/restore/{file}` | Backup wiederherstellen |
| `DELETE` | `/api/backup/{file}` | Backup löschen |
| `GET` | `/api/backup/db-stats` | Datenbank-Statistiken |

### Datenbank-Editor

| Methode | Endpoint | Beschreibung |
|---|---|---|
| `GET` | `/api/raw_table/{table}` | Tabelleninhalt lesen |
| `PUT` | `/api/raw_table/{table}/{id}` | Zeile bearbeiten |
| `DELETE` | `/api/raw_table/{table}/{id}` | Zeile löschen |

### System

| Methode | Endpoint | Beschreibung |
|---|---|---|
| `GET` | `/api/healthcheck` | System-Status (öffentlich, kein API-Key nötig) |

---

## Datenbank

### Schema (11 Tabellen)

```
┌──────────────┐     ┌─────────────────┐     ┌──────────────┐
│   kunden     │────→│ liegenschaften  │────→│  leistungen  │
│ (52 Einträge)│     │ (400 Einträge)  │     │(3663 Einträge│
└──────────────┘     └─────────────────┘     └──────────────┘
       │                     │
       │                     ├──→ arbeitsprotokolle (16)
       │                     ├──→ fotos (8)
       │                     └──→ mail_historie (6)
       │
       └──→ kontakte (59)

┌──────────────────┐  ┌──────────────────┐  ┌──────────────┐
│  mail_config (1) │  │ mail_vorlagen (4)│  │ mail_oauth   │
└──────────────────┘  └──────────────────┘  └──────────────┘
                      ┌──────────────────────┐
                      │ mitarbeiter_profile(3)│
                      └──────────────────────┘
```

### Performance-Indexes

15 Datenbank-Indexes für optimale Abfragegeschwindigkeit:

| Index | Tabelle | Spalte(n) |
|---|---|---|
| `idx_arbeitsprotokolle_datum` | arbeitsprotokolle | datum |
| `idx_arbeitsprotokolle_mitarbeiter` | arbeitsprotokolle | mitarbeiter |
| `idx_fotos_datum` | fotos | datum |
| `idx_fotos_liegenschaft` | fotos | liegenschaft_id |
| `idx_fotos_protokoll` | fotos | protokoll_id |
| `idx_kontakte_liegenschaft` | kontakte | liegenschaft_id |
| `idx_kontakte_email` | kontakte | email |
| `idx_mitarbeiter_name` | mitarbeiter_profile | name |
| `idx_mitarbeiter_aktiv` | mitarbeiter_profile | aktiv |
| `idx_mail_historie_datum` | mail_historie | gesendet_am |
| `idx_mail_historie_liegenschaft` | mail_historie | liegenschaft_id |

### WAL-Modus (Multi-User)

SQLite läuft im **Write-Ahead Logging** Modus für gleichzeitige Zugriffe:

- Bis zu 20 gleichzeitige Verbindungen
- `busy_timeout=30.000ms` — Schreibvorgänge warten statt abzubrechen
- `synchronous=NORMAL` — Balance zwischen Sicherheit und Geschwindigkeit
- **Getestet mit 100 gleichzeitigen Usern** — 0 Fehler

---

## Tests

### Produktions-Prüfung ausführen

```bash
python tests/test_system.py
```

### 15 Testgruppen (119 Tests)

| # | Testgruppe | Tests | Prüft |
|---|---|---|---|
| 1 | Server-Erreichbarkeit | 4 | Alle 4 Services online |
| 2 | System-Healthcheck | 16 | DB, Tabellen, Daten, SMTP, Uploads |
| 3 | Kunden & Liegenschaften | 6 | API-Endpoints, Karteninteg. |
| 4 | Arbeitsprotokolle | 6 | Historie, Statistiken |
| 5 | Mail-System | 10 | SMTP, Vorlagen, Historie |
| 6 | Mitarbeiter | 5 | Profile, aktiv/inaktiv |
| 7 | Foto-System | 1 | Upload & Zuordnung |
| 8 | Fehlerbehandlung | 5 | 404, 422, Validierung |
| 9 | Daten-Integrität | 1 | FK-Beziehungen |
| 10 | Performance | 6 | Response-Zeiten < 500ms |
| 11 | Backup-System | 6 | Create, Verify, Delete |
| 12 | Raw-Table API | 16 | DB-Editor, SQL-Injection |
| 13 | React Dashboard | 14 | Alle Tabs & API-Anbindung |
| 14 | Sicherheit | 11 | API-Key, CORS, Traversal, Upload |
| 15 | Cross-Component | 12 | End-to-End Integration |

### Einzelne Test-Suiten (pytest)

```bash
# Alle pytest Tests
pytest tests/ -v

# Einzelne Suiten
pytest tests/test_api_backup.py -v       # 12 Backup-Tests
pytest tests/test_api_raw_table.py -v    # 25 DB-Editor-Tests
pytest tests/test_security.py -v         # 15 Sicherheits-Tests
pytest tests/test_api_customers.py -v    # Kunden-API
pytest tests/test_api_mail.py -v         # Mail-System
pytest tests/test_database.py -v         # Datenbank-Integrität
pytest tests/test_integration.py -v      # Integration
```

### Lasttest

```bash
python tests/load_test.py
```

Simuliert 100 gleichzeitige Benutzer mit parallelen API-Requests.

---

## Kennzahlen

| Kennzahl | Wert |
|---|---|
| Kunden | 52 |
| Liegenschaften | 400 |
| Leistungen (Aufgaben) | 3.663 |
| Kontakte | 59 |
| Arbeitsprotokolle | 16 |
| Fotos | 8 |
| Mail-Vorlagen | 4 |
| Mitarbeiter | 3 |
| API-Endpunkte | 38+ |
| Tests | 119 (116 Pass, 3 Warn) |
| DB-Größe | ~0,5 MB |
| Max. gleichzeitige User | 100+ getestet |
| Durchschnittliche API-Antwortzeit | < 15ms |

---

## Technologie-Stack

| Schicht | Technologie | Version |
|---|---|---|
| **Backend** | Python + FastAPI | 3.10+ / 0.115+ |
| **Server** | Uvicorn (ASGI) | 0.34+ |
| **Datenbank** | SQLite (WAL-Modus) | 3.x |
| **Frontend Mobile** | React + Vite + Tailwind CSS | 18.x / 5.x / 4.x |
| **Frontend Dashboard** | React + Vite + Recharts + Leaflet | 19.x / 8.x |
| **Dashboard Alt** | Streamlit + Plotly + Folium | 1.39+ |
| **Karten** | Leaflet / Folium + OpenStreetMap | 1.9+ |
| **OAuth** | MSAL (Microsoft) | 1.28+ |
| **Testing** | pytest + httpx + requests | 8.0+ |

---

## Lizenz

Internes Projekt — Hohenberg Hausverwaltung
