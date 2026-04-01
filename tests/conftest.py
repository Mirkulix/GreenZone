"""
Test-Konfiguration für GreenZone.
Erstellt eine isolierte Test-Datenbank — die Produktions-DB wird NICHT berührt.
"""
import os
import sys
import sqlite3
import pytest
import tempfile
import shutil

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Tests die direkt gegen Produktion laufen separat
collect_ignore = ["test_system.py", "test_production_db.py", "load_test.py"]


@pytest.fixture(scope="session")
def test_db_path():
    """Temporäre Test-Datenbank mit vollständigem Schema und Testdaten."""
    tmp_dir = tempfile.mkdtemp(prefix="greenzone_test_")
    db_path = os.path.join(tmp_dir, "Test_Master.db")

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    cursor.executescript("""
        CREATE TABLE kunden (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            kurzname TEXT,
            kategorie TEXT,
            quelle TEXT
        );
        CREATE TABLE liegenschaften (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            kunden_id INTEGER NOT NULL,
            belegenheit TEXT,
            ve_block_we TEXT,
            kostenstelle TEXT,
            stadtteil TEXT,
            latitude REAL,
            longitude REAL,
            gemarkung TEXT,
            flurstueck TEXT,
            quelle TEXT,
            quelle_sheet TEXT,
            FOREIGN KEY (kunden_id) REFERENCES kunden(id)
        );
        CREATE TABLE leistungen (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            liegenschaft_id INTEGER,
            kategorie TEXT,
            aufgabe TEXT NOT NULL,
            soll_frequenz TEXT,
            code TEXT,
            anmerkung TEXT,
            quelle TEXT,
            FOREIGN KEY (liegenschaft_id) REFERENCES liegenschaften(id)
        );
        CREATE TABLE arbeitsprotokolle (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            liegenschaft_id INTEGER NOT NULL,
            leistung_id INTEGER,
            mitarbeiter TEXT,
            datum TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            notiz TEXT,
            status TEXT DEFAULT 'erledigt',
            FOREIGN KEY (liegenschaft_id) REFERENCES liegenschaften(id)
        );
        CREATE TABLE kontakte (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            kunden_id INTEGER NOT NULL,
            name TEXT,
            telefon TEXT,
            email TEXT,
            rolle TEXT,
            notiz TEXT,
            liegenschaft_id INTEGER
        );
        CREATE TABLE fotos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            protokoll_id INTEGER,
            liegenschaft_id INTEGER,
            dateiname TEXT NOT NULL,
            dateipfad TEXT NOT NULL,
            beschreibung TEXT DEFAULT '',
            datum TEXT NOT NULL,
            mitarbeiter TEXT DEFAULT ''
        );
        CREATE TABLE mail_config (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            smtp_host TEXT, smtp_port INTEGER, smtp_user TEXT, smtp_pass TEXT,
            smtp_from TEXT, smtp_tls INTEGER DEFAULT 1, absender_name TEXT DEFAULT '',
            signatur TEXT DEFAULT '', default_cc TEXT, default_bcc TEXT,
            html_enabled INTEGER DEFAULT 0, firmenname TEXT, firmen_telefon TEXT,
            firmen_website TEXT, updated_at TEXT
        );
        CREATE TABLE mail_vorlagen (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT, betreff TEXT, text_body TEXT, kategorie TEXT DEFAULT 'Allgemein',
            ist_standard INTEGER DEFAULT 0, html_body TEXT, created_at TEXT, updated_at TEXT,
            beschreibung TEXT
        );
        CREATE TABLE mail_historie (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            datum TEXT, absender TEXT, empfaenger TEXT, cc TEXT, bcc TEXT,
            betreff TEXT, text_body TEXT, vorlage_name TEXT, kunde_name TEXT,
            belegenheit TEXT, mitarbeiter TEXT, arbeiten TEXT, status TEXT,
            anhaenge TEXT, liegenschaft_id INTEGER
        );
        CREATE TABLE mitarbeiter_profile (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE, email TEXT DEFAULT '', telefon TEXT DEFAULT '',
            signatur TEXT DEFAULT '', ist_aktiv INTEGER DEFAULT 1,
            created_at TEXT, updated_at TEXT
        );
        CREATE TABLE mail_oauth (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            provider TEXT DEFAULT 'microsoft', client_id TEXT, tenant_id TEXT DEFAULT 'common',
            access_token TEXT, refresh_token TEXT, token_expiry TEXT,
            user_email TEXT, user_name TEXT, scopes TEXT, updated_at TEXT,
            client_secret TEXT, client_secret_id TEXT
        );
        CREATE TABLE mobile_tokens (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            token TEXT UNIQUE NOT NULL, mitarbeiter_id INTEGER NOT NULL,
            mitarbeiter_name TEXT NOT NULL, created_at TEXT NOT NULL,
            is_active INTEGER DEFAULT 1, token_type TEXT DEFAULT 'mobile',
            last_used TEXT
        );
        CREATE TABLE dashboard_users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL,
            display_name TEXT DEFAULT '', totp_secret TEXT,
            is_active INTEGER DEFAULT 1, created_at TEXT NOT NULL, last_login TEXT
        );
        CREATE TABLE map_annotations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            liegenschaft_id INTEGER NOT NULL, geojson TEXT NOT NULL,
            label TEXT DEFAULT '', annotation_type TEXT NOT NULL,
            style_json TEXT DEFAULT '{}',
            created_at TEXT DEFAULT (datetime('now')),
            updated_at TEXT DEFAULT (datetime('now')),
            FOREIGN KEY (liegenschaft_id) REFERENCES liegenschaften(id) ON DELETE CASCADE
        );
        CREATE TABLE audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT DEFAULT (datetime('now')),
            user TEXT NOT NULL, action TEXT NOT NULL, target TEXT NOT NULL,
            target_id TEXT, details TEXT DEFAULT '', ip TEXT DEFAULT ''
        );
    """)

    # Testdaten
    cursor.executescript("""
        INSERT INTO kunden (id, name, kurzname) VALUES (1, 'Kaifu', 'Kaifu');
        INSERT INTO kunden (id, name, kurzname) VALUES (2, 'Altoba', 'Altoba');

        INSERT INTO liegenschaften (id, kunden_id, belegenheit, stadtteil, latitude, longitude)
        VALUES (1, 1, 'Musterstr. 10', 'Eimsbuettel', 53.574, 9.968);
        INSERT INTO liegenschaften (id, kunden_id, belegenheit, stadtteil, latitude, longitude)
        VALUES (2, 1, 'Testweg 5', 'Altona', 53.551, 9.935);
        INSERT INTO liegenschaften (id, kunden_id, belegenheit, stadtteil)
        VALUES (3, 2, 'Beispielplatz 1', 'Wandsbek');

        INSERT INTO leistungen (id, liegenschaft_id, kategorie, aufgabe, soll_frequenz)
        VALUES (1, 1, 'Rasenpflege', 'Rasenmaehen', '14-taegig');
        INSERT INTO leistungen (id, liegenschaft_id, kategorie, aufgabe, soll_frequenz)
        VALUES (2, 1, 'Heckenpflege', 'Heckenschnitt', '2x jaehrlich');
        INSERT INTO leistungen (id, liegenschaft_id, kategorie, aufgabe, soll_frequenz)
        VALUES (3, 2, 'Rasenpflege', 'Rasenmaehen', 'woechentlich');

        INSERT INTO arbeitsprotokolle (liegenschaft_id, leistung_id, mitarbeiter, datum, status)
        VALUES (1, 1, 'Aleksandar', '2026-03-10 09:00:00', 'erledigt');
        INSERT INTO arbeitsprotokolle (liegenschaft_id, leistung_id, mitarbeiter, datum, status)
        VALUES (1, 2, 'Max', '2026-03-10 10:00:00', 'erledigt');

        INSERT INTO kontakte (kunden_id, liegenschaft_id, name, email, rolle)
        VALUES (1, 1, 'Herr Mueller', 'mueller@test.de', 'Hausmeister');
        INSERT INTO kontakte (kunden_id, name, email, rolle)
        VALUES (1, 'Frau Schmidt', 'schmidt@test.de', 'Verwaltung');

        INSERT INTO mail_config (id, smtp_host, smtp_port, smtp_user, smtp_from, smtp_tls)
        VALUES (1, 'smtp.test.de', 587, 'user@test.de', 'noreply@test.de', 1);

        INSERT INTO mail_vorlagen (id, name, betreff, text_body, ist_standard)
        VALUES (1, 'Standard', 'Arbeiten {belegenheit}', 'Hallo {empfaenger_name}', 1);

        INSERT INTO mitarbeiter_profile (name, email, ist_aktiv) VALUES ('Aleksandar', 'a@test.de', 1);
        INSERT INTO mitarbeiter_profile (name, email, ist_aktiv) VALUES ('Max', 'm@test.de', 1);
    """)

    # Admin-User mit bcrypt Hash für 'testpass123'
    import bcrypt
    pw_hash = bcrypt.hashpw(b'testpass123', bcrypt.gensalt()).decode()
    cursor.execute(
        "INSERT INTO dashboard_users (username, password_hash, display_name, is_active, created_at) VALUES (?, ?, ?, 1, '2026-01-01')",
        ('admin', pw_hash, 'Test-Admin')
    )

    cursor.execute(
        "INSERT INTO mobile_tokens (token, mitarbeiter_id, mitarbeiter_name, created_at, token_type) VALUES ('test-token-123', 1, 'Aleksandar', '2026-01-01', 'mobile')"
    )

    conn.commit()
    conn.close()
    yield db_path
    shutil.rmtree(tmp_dir, ignore_errors=True)


@pytest.fixture
def test_client(test_db_path, tmp_path):
    """FastAPI TestClient mit isolierter Test-DB."""
    import backend.main as app_module

    orig_db = app_module.DB_PATH
    orig_upload = app_module.UPLOAD_DIR
    orig_key = app_module.API_KEY

    app_module.DB_PATH = test_db_path
    upload_dir = str(tmp_path / "uploads" / "fotos")
    os.makedirs(upload_dir, exist_ok=True)
    app_module.UPLOAD_DIR = upload_dir
    app_module.API_KEY = "test-api-key"
    # Rate-Limiting für Tests deaktivieren
    app_module.RATE_LIMIT_MAX = 9999

    from fastapi.testclient import TestClient
    client = TestClient(app_module.app)
    client.headers["X-API-Key"] = "test-api-key"

    yield client

    app_module.DB_PATH = orig_db
    app_module.UPLOAD_DIR = orig_upload
    app_module.API_KEY = orig_key


@pytest.fixture
def auth_client(test_client):
    """TestClient mit JWT-Token (eingeloggt als admin)."""
    resp = test_client.post("/api/auth/login", json={"username": "admin", "password": "testpass123"})
    token = resp.json()["token"]
    test_client.headers["Authorization"] = f"Bearer {token}"
    yield test_client
    del test_client.headers["Authorization"]


@pytest.fixture
def db_conn(test_db_path):
    """Direkte DB-Verbindung für Verifikation."""
    conn = sqlite3.connect(test_db_path)
    conn.row_factory = sqlite3.Row
    yield conn
    conn.close()
