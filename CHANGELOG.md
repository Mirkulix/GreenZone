# Gartenpflege System — Changelog

## v2.0.0 — Produktiv-Release (19.03.2026)

### Neue Projektstruktur
- Komplettes Projekt umgezogen von `DatawareHouse/` nach `Gartenpflege/`
- Saubere Ordnerstruktur: `backend/`, `dashboard/`, `frontend/`, `data/`, `uploads/`, `scripts/`
- Alte Dateien archiviert in `archive/`
- `requirements.txt` mit allen Python-Abhängigkeiten
- `.env` Konfigurationsdatei

### Multi-User-Fähigkeit (SQLite WAL-Modus)
- **WAL (Write-Ahead Logging)** aktiviert für gleichzeitige Zugriffe
- **Connection Pooling** mit bis zu 20 gleichzeitigen Verbindungen
- `busy_timeout=30000ms` — Schreibvorgänge warten statt abzubrechen
- `synchronous=NORMAL` — optimale Balance zwischen Sicherheit und Geschwindigkeit
- **Getestet mit 100 gleichzeitigen Usern** — 0 Fehler

### Backup-System
- **Hot-Backup** — Backups im laufenden Betrieb (SQLite Online Backup API)
- **ZIP-Komprimierung** — Datenbank + Fotos in einer Datei
- **Integritätsprüfung** — SHA256-Checksumme + PRAGMA integrity_check
- **Automatische Rotation** — max. 30 Backups, ältere werden gelöscht
- **Wiederherstellen** — mit automatischem Sicherheitsbackup vor Restore
- **Metadaten** — Tabellen-Counts, Zeitstempel, Notizen pro Backup
- Streamlit Tab "Backup" mit Erstellen, Verwalten, Prüfen, DB-Status
- API-Endpunkte: `POST /api/backup/create`, `GET /api/backup/list`, `GET /api/backup/verify/{file}`, `POST /api/backup/restore/{file}`, `DELETE /api/backup/{file}`, `GET /api/backup/db-stats`

### Mail-System (komplett)
- **10 SMTP-Provider** vorkonfiguriert: Microsoft 365, Gmail, GMX, WEB.DE, IONOS, Strato, Mailtrap, Brevo, SMTP2GO, Mailjet
- **Mailtrap Sandbox** zum Testen — Mails werden nicht versendet
- **Vorlagen-System** mit 12 Platzhaltern ({empfaenger_name}, {belegenheit}, {arbeiten_liste}, etc.)
- **Editierbare Mail-Vorschau** — Betreff und Text vor dem Versenden anpassen
- **CC/BCC** Unterstützung mit Standard-Werten
- **Foto-Anhänge** aus der Liegenschaft
- **Mitarbeiter-Profile** mit individuellen Signaturen
- **Mail-Historie** mit Status, Filter und Suche
- **SMTP-Status-Anzeige** in der Mobile App (Sandbox/Live/Fehlt)
- **Manuelle E-Mail-Eingabe** — nicht nur Kontakte aus DB, auch freie Eingabe

### Mobile App (React)
- **Kundenbenachrichtigung** direkt aus der Liegenschafts-Ansicht
- **5 Arbeitstypen** als Checkboxen: Gehölzschnitt, Heckenschnitt, Rasenmähen, Laub, Krauten
- **Kontakt-Dropdown** oder manuelle E-Mail-Eingabe
- Mail-Vorschau editierbar vor dem Versenden
- Erweiterte Optionen: CC, BCC, Foto-Anhänge
- Zuordnung über **Kunde + Liegenschaft** (nicht Mitarbeiter)

### Streamlit Dashboard
- 6 Tabs: Übersicht, Statistik, Arbeitsprotokolle, Datenbank, Mail-Verwaltung, **Backup**
- Fotos gruppiert nach Liegenschaft
- Mail-Verwaltung mit 5 Sub-Tabs: SMTP, Vorlagen, Mitarbeiter, Historie, Test-Mail

### Datenbank-Bereinigung
- `1x ausmähen` (ID 311) → umbenannt zu `BGFG Standort (Kostenstelle 402130108)`
- `Pflegebezirk 3` (ID 359) → umbenannt zu `dhu Pflegebezirk 3`

### Start-Scripts
- `scripts/start_system.bat` — startet Backend + Dashboard + Frontend mit einem Klick
- `scripts/stop_system.bat` — stoppt alle Dienste sauber

---

## Systemübersicht

| Komponente | Port | Technologie |
|-----------|------|-------------|
| Backend API | 8510 | FastAPI + SQLite WAL |
| Dashboard | 8501 | Streamlit |
| Mobile App | 5175 | React + Vite + Tailwind |

| Kennzahl | Wert |
|----------|------|
| Kunden | 52 |
| Liegenschaften | 400 |
| Leistungen | 3.663 |
| Kontakte | 59 |
| API-Endpunkte | 38 |
| Max. gleichzeitige User | 100+ getestet |
| DB-Größe | 0,46 MB |

---

## Projektstruktur

```
Gartenpflege/
├── backend/
│   ├── main.py              # FastAPI Backend (38 Endpoints)
│   ├── database.py           # Connection Pool + WAL-Modus
│   ├── backup.py             # Backup-System
│   └── __init__.py
├── dashboard/
│   └── app.py                # Streamlit Dashboard (6 Tabs)
├── frontend/
│   ├── src/components/       # React Komponenten
│   ├── package.json
│   └── vite.config.js
├── data/
│   └── Master.db             # SQLite Datenbank (WAL-Modus)
├── uploads/fotos/            # Foto-Speicher
├── backups/                  # Automatische Backups
├── scripts/
│   ├── start_system.bat      # System starten
│   └── stop_system.bat       # System stoppen
├── tests/                    # Test-Suite
├── requirements.txt
├── .env
└── CHANGELOG.md
```
