"""
Shared test fixtures for the Gartenpflege system.
Creates an isolated test database with all required tables and sample data.
"""
import os
import sys
import sqlite3
import pytest
import tempfile
import shutil

# Add parent dir to path so we can import mobile_backend
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

collect_ignore = ["test_system.py"]


@pytest.fixture(scope="session")
def test_db_path():
    """Create a temporary test database with full schema and sample data."""
    tmp_dir = tempfile.mkdtemp(prefix="gartenpflege_test_")
    db_path = os.path.join(tmp_dir, "Test_Master.db")

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # ── Schema ──
    cursor.executescript("""
        CREATE TABLE kunden (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL
        );

        CREATE TABLE liegenschaften (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            kunden_id INTEGER,
            belegenheit TEXT,
            stadtteil TEXT,
            latitude REAL,
            longitude REAL,
            FOREIGN KEY (kunden_id) REFERENCES kunden(id)
        );

        CREATE TABLE leistungen (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            liegenschaft_id INTEGER,
            kategorie TEXT,
            aufgabe TEXT,
            soll_frequenz TEXT,
            anmerkung TEXT,
            quelle TEXT,
            FOREIGN KEY (liegenschaft_id) REFERENCES liegenschaften(id)
        );

        CREATE TABLE arbeitsprotokolle (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            liegenschaft_id INTEGER,
            leistung_id INTEGER,
            mitarbeiter TEXT,
            datum TEXT,
            notiz TEXT,
            status TEXT DEFAULT 'erledigt',
            FOREIGN KEY (liegenschaft_id) REFERENCES liegenschaften(id),
            FOREIGN KEY (leistung_id) REFERENCES leistungen(id)
        );

        CREATE TABLE kontakte (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            kunden_id INTEGER,
            liegenschaft_id INTEGER,
            name TEXT,
            email TEXT,
            rolle TEXT,
            FOREIGN KEY (kunden_id) REFERENCES kunden(id)
        );

        CREATE TABLE fotos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            liegenschaft_id INTEGER,
            dateiname TEXT,
            dateipfad TEXT,
            beschreibung TEXT,
            datum TEXT,
            mitarbeiter TEXT,
            protokoll_id INTEGER,
            FOREIGN KEY (liegenschaft_id) REFERENCES liegenschaften(id)
        );

        CREATE TABLE mail_config (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            smtp_host TEXT,
            smtp_port INTEGER,
            smtp_user TEXT,
            smtp_pass TEXT,
            smtp_from TEXT,
            smtp_tls INTEGER DEFAULT 1,
            absender_name TEXT DEFAULT 'Gartenpflege-Team',
            signatur TEXT DEFAULT 'Mit freundlichen Gruessen',
            default_cc TEXT,
            default_bcc TEXT,
            html_enabled INTEGER DEFAULT 0,
            firmenname TEXT,
            firmen_telefon TEXT,
            firmen_website TEXT,
            updated_at TEXT
        );

        CREATE TABLE mail_vorlagen (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            betreff TEXT,
            text_body TEXT,
            kategorie TEXT DEFAULT 'Allgemein',
            ist_standard INTEGER DEFAULT 0,
            html_body TEXT,
            created_at TEXT,
            updated_at TEXT
        );

        CREATE TABLE mail_historie (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            datum TEXT,
            absender TEXT,
            empfaenger TEXT,
            cc TEXT,
            bcc TEXT,
            betreff TEXT,
            text_body TEXT,
            vorlage_name TEXT,
            kunde_name TEXT,
            belegenheit TEXT,
            mitarbeiter TEXT,
            arbeiten TEXT,
            status TEXT,
            anhaenge TEXT,
            liegenschaft_id INTEGER
        );

        CREATE TABLE mitarbeiter_profile (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE,
            email TEXT,
            telefon TEXT,
            signatur TEXT,
            ist_aktiv INTEGER DEFAULT 1,
            created_at TEXT,
            updated_at TEXT
        );

        CREATE TABLE mail_oauth (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            provider TEXT DEFAULT 'microsoft',
            client_id TEXT,
            tenant_id TEXT DEFAULT 'common',
            access_token TEXT,
            refresh_token TEXT,
            token_expiry TEXT,
            user_email TEXT,
            user_name TEXT,
            scopes TEXT,
            updated_at TEXT
        );
    """)

    # ── Sample Data ──
    cursor.executescript("""
        INSERT INTO kunden (id, name) VALUES (1, 'Kaifu');
        INSERT INTO kunden (id, name) VALUES (2, 'Altoba');
        INSERT INTO kunden (id, name) VALUES (3, 'DHU');

        INSERT INTO liegenschaften (id, kunden_id, belegenheit, stadtteil, latitude, longitude)
        VALUES (1, 1, 'Musterstrasse 10', 'Eimsbuettel', 53.574, 9.968);
        INSERT INTO liegenschaften (id, kunden_id, belegenheit, stadtteil, latitude, longitude)
        VALUES (2, 1, 'Testweg 5', 'Altona', 53.551, 9.935);
        INSERT INTO liegenschaften (id, kunden_id, belegenheit, stadtteil, latitude, longitude)
        VALUES (3, 2, 'Beispielplatz 1', 'Wandsbek', 53.583, 10.087);
        INSERT INTO liegenschaften (id, kunden_id, belegenheit, stadtteil)
        VALUES (4, 3, 'Ohne Koordinaten', 'Harburg');

        INSERT INTO leistungen (id, liegenschaft_id, kategorie, aufgabe, soll_frequenz, anmerkung)
        VALUES (1, 1, 'Rasenpflege', 'Rasenmaehen', '14-taegig', NULL);
        INSERT INTO leistungen (id, liegenschaft_id, kategorie, aufgabe, soll_frequenz, anmerkung)
        VALUES (2, 1, 'Heckenpflege', 'Heckenschnitt', '2x jaehrlich', 'Formschnitt');
        INSERT INTO leistungen (id, liegenschaft_id, kategorie, aufgabe, soll_frequenz, anmerkung)
        VALUES (3, 2, 'Gehoelzpflege', 'Baumschnitt', '1x jaehrlich', NULL);
        INSERT INTO leistungen (id, liegenschaft_id, kategorie, aufgabe, soll_frequenz, anmerkung)
        VALUES (4, 3, 'Rasenpflege', 'Rasenmaehen', 'woechentlich', NULL);

        INSERT INTO arbeitsprotokolle (liegenschaft_id, leistung_id, mitarbeiter, datum, notiz, status)
        VALUES (1, 1, 'Aleksandar', '2026-03-10 09:00:00', 'Testnotiz', 'erledigt');
        INSERT INTO arbeitsprotokolle (liegenschaft_id, leistung_id, mitarbeiter, datum, notiz, status)
        VALUES (1, 2, 'Max', '2026-03-10 10:00:00', '', 'erledigt');

        INSERT INTO kontakte (kunden_id, liegenschaft_id, name, email, rolle)
        VALUES (1, 1, 'Herr Mueller', 'mueller@test.de', 'Hausmeister');
        INSERT INTO kontakte (kunden_id, liegenschaft_id, name, email, rolle)
        VALUES (1, NULL, 'Frau Schmidt', 'schmidt@test.de', 'Verwaltung');
        INSERT INTO kontakte (kunden_id, liegenschaft_id, name, email, rolle)
        VALUES (2, 3, 'Herr Meier', 'meier@test.de', 'Ansprechpartner');

        INSERT INTO mail_config (id, smtp_host, smtp_port, smtp_user, smtp_pass, smtp_from,
                                  smtp_tls, absender_name, signatur, default_cc, default_bcc,
                                  firmenname, firmen_telefon, firmen_website)
        VALUES (1, 'smtp.test.de', 587, 'user@test.de', 'testpass', 'noreply@test.de',
                1, 'Test-Team', 'Mit freundlichen Gruessen', 'cc@test.de', '', 'TestFirma', '040-12345', 'www.test.de');

        INSERT INTO mail_vorlagen (id, name, betreff, text_body, kategorie, ist_standard, created_at, updated_at)
        VALUES (1, 'Arbeitsankuendigung', 'Arbeiten an {belegenheit}',
                'Sehr geehrte/r {empfaenger_name},\n\nwir fuehren heute Arbeiten durch:\n\n{arbeiten_liste}\n\n{signatur}\n{mitarbeiter}',
                'Ankuendigung', 1, '2026-01-01', '2026-01-01');

        INSERT INTO mail_vorlagen (id, name, betreff, text_body, kategorie, ist_standard)
        VALUES (2, 'Fertigmeldung', 'Arbeiten abgeschlossen - {belegenheit}',
                'Sehr geehrte/r {empfaenger_name},\n\ndie Arbeiten sind abgeschlossen.\n\n{signatur}',
                'Abschluss', 0);

        INSERT INTO mitarbeiter_profile (id, name, email, telefon, signatur, ist_aktiv)
        VALUES (1, 'Aleksandar', 'aleks@test.de', '0170-1234', 'Viele Gruesse\nAleksandar', 1);
        INSERT INTO mitarbeiter_profile (id, name, email, telefon, signatur, ist_aktiv)
        VALUES (2, 'Max', 'max@test.de', '0170-5678', 'Beste Gruesse\nMax', 1);
        INSERT INTO mitarbeiter_profile (id, name, email, telefon, signatur, ist_aktiv, created_at)
        VALUES (3, 'Inaktiv', '', '', '', 0, '2026-01-01');
    """)

    conn.commit()
    conn.close()

    yield db_path

    # Cleanup
    shutil.rmtree(tmp_dir, ignore_errors=True)


@pytest.fixture
def test_client(test_db_path, tmp_path):
    """Create a FastAPI test client with the test database."""
    import mobile_backend

    # Monkey-patch DB_PATH and UPLOAD_DIR
    original_db = mobile_backend.DB_PATH
    original_upload = mobile_backend.UPLOAD_DIR
    original_api_key = getattr(mobile_backend, "API_KEY", None)

    mobile_backend.DB_PATH = test_db_path
    upload_dir = str(tmp_path / "uploads" / "fotos")
    os.makedirs(upload_dir, exist_ok=True)
    mobile_backend.UPLOAD_DIR = upload_dir
    mobile_backend.API_KEY = None

    from fastapi.testclient import TestClient
    client = TestClient(mobile_backend.app)

    yield client

    # Restore
    mobile_backend.DB_PATH = original_db
    mobile_backend.UPLOAD_DIR = original_upload
    mobile_backend.API_KEY = original_api_key


@pytest.fixture
def db_conn(test_db_path):
    """Direct database connection for verification."""
    conn = sqlite3.connect(test_db_path)
    conn.row_factory = sqlite3.Row
    yield conn
    conn.close()
