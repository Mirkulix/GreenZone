from fastapi import FastAPI, HTTPException, UploadFile, File, Form, Body, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.middleware.base import BaseHTTPMiddleware
import sqlite3
import os
import uuid
import shutil
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
import json
import msal
import base64
from contextlib import contextmanager

# ─── Security: Allowed upload extensions and max size ─────────────────────────
ALLOWED_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp', '.tiff'}
MAX_UPLOAD_SIZE = 20 * 1024 * 1024  # 20 MB

# ─── API-Key aus .env laden ──────────────────────────────────────────────────
_env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
API_KEY = None
if os.path.exists(_env_path):
    with open(_env_path, 'r') as f:
        for line in f:
            line = line.strip()
            if line.startswith("API_KEY=") and not line.startswith("#"):
                API_KEY = line.split("=", 1)[1].strip()

# Endpoints die KEINEN API-Key brauchen (Healthcheck, Docs, Static Files)
PUBLIC_PATHS = {"/api/healthcheck", "/docs", "/openapi.json", "/redoc"}
PUBLIC_PREFIXES = ("/uploads/",)

app = FastAPI(title="Hohenberg Pflegemanager API")


# ─── API-Key Middleware ──────────────────────────────────────────────────────
class ApiKeyMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        # Kein Key konfiguriert = kein Schutz (Entwicklungsmodus)
        if not API_KEY:
            return await call_next(request)

        path = request.url.path

        # Öffentliche Endpoints durchlassen
        if path in PUBLIC_PATHS:
            return await call_next(request)
        for prefix in PUBLIC_PREFIXES:
            if path.startswith(prefix):
                return await call_next(request)

        # OPTIONS (CORS Preflight) immer durchlassen
        if request.method == "OPTIONS":
            return await call_next(request)

        # API-Key prüfen
        key = request.headers.get("X-API-Key", "")
        if key != API_KEY:
            return JSONResponse(
                status_code=401,
                content={"detail": "Ungültiger oder fehlender API-Key"},
                headers={"WWW-Authenticate": "ApiKey"}
            )

        return await call_next(request)


# CORS muss VOR ApiKey-Middleware registriert werden (Starlette Middleware-Reihenfolge)
# CORS: Nur erlaubte Origins (Streamlit, React Dashboard, Mobile App)
CORS_ORIGINS = [
    "http://localhost:8501",    # Streamlit Dashboard
    "http://localhost:5175",    # React Mobile App
    "http://localhost:5176",    # React Dashboard
    "http://127.0.0.1:8501",
    "http://127.0.0.1:5175",
    "http://127.0.0.1:5176",
]

app.add_middleware(ApiKeyMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── Database Configuration (WAL mode for multi-user) ─────────────────────────
DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "Master.db")
UPLOAD_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "uploads", "fotos")
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)

def get_db_connection():
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=30000")
    conn.execute("PRAGMA synchronous=NORMAL")
    return conn


@contextmanager
def get_db():
    """Context manager for safe DB connections - auto-commit/rollback/close."""
    conn = get_db_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _safe_filename(filename: str) -> str:
    """Sanitize filename to prevent path traversal."""
    # Strip any directory components
    name = os.path.basename(filename)
    if not name or name.startswith('.') or '..' in name:
        raise HTTPException(status_code=400, detail="Ungueltiger Dateiname")
    return name


def _validate_upload(file: UploadFile):
    """Validate upload file extension."""
    ext = os.path.splitext(file.filename or '')[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Dateityp '{ext}' nicht erlaubt. Erlaubt: {', '.join(ALLOWED_EXTENSIONS)}"
        )
    return ext


def _get_smtp_connection(host: str, port: int, tls: bool = True):
    """Create SMTP connection - uses SMTP_SSL for port 465, SMTP+STARTTLS otherwise."""
    if port == 465:
        return smtplib.SMTP_SSL(host, port, timeout=15)
    else:
        server = smtplib.SMTP(host, port, timeout=15)
        server.ehlo()
        if tls:
            server.starttls()
            server.ehlo()
        return server


class WorkLog(BaseModel):
    liegenschaft_id: int
    task_ids: list[int]
    mitarbeiter: str = "Unbekannt"
    general_note: str = ""


@app.get("/api/customers")
def get_customers():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, name FROM kunden ORDER BY name")
    rows = cursor.fetchall()
    conn.close()
    return [{"id": row["id"], "name": row["name"]} for row in rows]


@app.get("/api/properties/{customer_id}")
def get_properties(customer_id: int):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, belegenheit, stadtteil, latitude, longitude
        FROM liegenschaften
        WHERE kunden_id = ?
        ORDER BY belegenheit
    """, (customer_id,))
    rows = cursor.fetchall()
    conn.close()
    return [{
        "id": row["id"],
        "name": row["belegenheit"] or "Unbekannt",
        "district": row["stadtteil"] or "Unbekannt",
        "lat": row["latitude"],
        "lng": row["longitude"]
    } for row in rows]


@app.get("/api/map_properties")
def get_map_properties():
    """Get all properties with coordinates for the map view."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT lg.id, lg.belegenheit, lg.stadtteil, lg.latitude, lg.longitude,
               k.name as kunde_name,
               COUNT(l.id) as task_count
        FROM liegenschaften lg
        JOIN kunden k ON k.id = lg.kunden_id
        LEFT JOIN leistungen l ON l.liegenschaft_id = lg.id
        WHERE lg.latitude IS NOT NULL AND lg.longitude IS NOT NULL
        GROUP BY lg.id
        ORDER BY k.name, lg.belegenheit
    """)
    rows = cursor.fetchall()
    conn.close()
    return [{
        "id": row["id"],
        "name": row["belegenheit"] or "Unbekannt",
        "district": row["stadtteil"] or "",
        "lat": row["latitude"],
        "lng": row["longitude"],
        "kunde": row["kunde_name"],
        "task_count": row["task_count"]
    } for row in rows]


@app.get("/api/tasks/{property_id}")
def get_tasks(property_id: int):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT
            l.id,
            l.kategorie,
            l.aufgabe,
            l.soll_frequenz,
            l.anmerkung,
            COALESCE(ap.done_count, 0) as done_count
        FROM leistungen l
        LEFT JOIN (
            SELECT leistung_id, COUNT(*) as done_count
            FROM arbeitsprotokolle
            WHERE strftime('%Y', datum) = strftime('%Y', 'now')
            GROUP BY leistung_id
        ) ap ON ap.leistung_id = l.id
        WHERE l.liegenschaft_id = ?
        ORDER BY l.kategorie, l.aufgabe
    """, (property_id,))
    rows = cursor.fetchall()
    conn.close()
    return [{
        "id": row["id"],
        "kategorie": row["kategorie"] or "Sonstige",
        "title": row["aufgabe"],
        "soll_frequenz": row["soll_frequenz"] or "",
        "anmerkung": row["anmerkung"] or "",
        "done_count": row["done_count"]
    } for row in rows]


@app.post("/api/log_work")
def log_work(log: WorkLog):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        for t_id in log.task_ids:
            cursor.execute("""
                INSERT INTO arbeitsprotokolle
                    (liegenschaft_id, leistung_id, mitarbeiter, datum, notiz, status)
                VALUES (?, ?, ?, ?, ?, 'erledigt')
            """, (log.liegenschaft_id, t_id, log.mitarbeiter, now, log.general_note))
        conn.commit()
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        conn.close()
    return {"status": "success", "message": f"{len(log.task_ids)} Arbeiten protokolliert."}


@app.get("/api/history/{property_id}")
def get_history(property_id: int, limit: int = 20):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT ap.datum, ap.mitarbeiter, l.aufgabe, ap.notiz
        FROM arbeitsprotokolle ap
        JOIN leistungen l ON l.id = ap.leistung_id
        WHERE ap.liegenschaft_id = ?
        ORDER BY ap.datum DESC
        LIMIT ?
    """, (property_id, limit))
    rows = cursor.fetchall()
    conn.close()
    return [{
        "datum": row["datum"],
        "mitarbeiter": row["mitarbeiter"],
        "aufgabe": row["aufgabe"],
        "notiz": row["notiz"]
    } for row in rows]


@app.get("/api/history_all")
def get_history_all(limit: int = 100):
    """Get all work logs across all properties, grouped by date."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT
            ap.id,
            ap.datum,
            ap.mitarbeiter,
            ap.notiz,
            ap.status,
            l.aufgabe,
            l.kategorie,
            lg.belegenheit,
            lg.stadtteil,
            k.name as kunde_name
        FROM arbeitsprotokolle ap
        JOIN leistungen l ON l.id = ap.leistung_id
        JOIN liegenschaften lg ON lg.id = ap.liegenschaft_id
        JOIN kunden k ON k.id = lg.kunden_id
        ORDER BY ap.datum DESC
        LIMIT ?
    """, (limit,))
    rows = cursor.fetchall()
    conn.close()
    return [{
        "id": row["id"],
        "datum": row["datum"],
        "mitarbeiter": row["mitarbeiter"],
        "notiz": row["notiz"],
        "status": row["status"],
        "aufgabe": row["aufgabe"],
        "kategorie": row["kategorie"],
        "belegenheit": row["belegenheit"],
        "stadtteil": row["stadtteil"],
        "kunde": row["kunde_name"]
    } for row in rows]


@app.get("/api/stats")
def get_stats():
    """Get summary statistics for the dashboard."""
    conn = get_db_connection()
    cursor = conn.cursor()

    # Total work done this year
    cursor.execute("""
        SELECT COUNT(*) as total
        FROM arbeitsprotokolle
        WHERE strftime('%Y', datum) = strftime('%Y', 'now')
    """)
    total_year = cursor.fetchone()["total"]

    # Work done today
    cursor.execute("""
        SELECT COUNT(*) as total
        FROM arbeitsprotokolle
        WHERE date(datum) = date('now')
    """)
    total_today = cursor.fetchone()["total"]

    # Work per customer this year
    cursor.execute("""
        SELECT k.name, COUNT(*) as count
        FROM arbeitsprotokolle ap
        JOIN liegenschaften lg ON lg.id = ap.liegenschaft_id
        JOIN kunden k ON k.id = lg.kunden_id
        WHERE strftime('%Y', ap.datum) = strftime('%Y', 'now')
        GROUP BY k.name
        ORDER BY count DESC
    """)
    per_customer = [{"kunde": row["name"], "count": row["count"]} for row in cursor.fetchall()]

    # Work per worker this year
    cursor.execute("""
        SELECT mitarbeiter, COUNT(*) as count
        FROM arbeitsprotokolle
        WHERE strftime('%Y', datum) = strftime('%Y', 'now')
        GROUP BY mitarbeiter
        ORDER BY count DESC
    """)
    per_worker = [{"mitarbeiter": row["mitarbeiter"], "count": row["count"]} for row in cursor.fetchall()]

    # Dashboard-Statistiken: Zähler
    cursor.execute("SELECT COUNT(*) as c FROM kunden")
    total_kunden = cursor.fetchone()["c"]
    cursor.execute("SELECT COUNT(*) as c FROM liegenschaften")
    total_liegenschaften = cursor.fetchone()["c"]
    cursor.execute("SELECT COUNT(*) as c FROM leistungen")
    total_leistungen = cursor.fetchone()["c"]
    cursor.execute("SELECT COUNT(DISTINCT kategorie) as c FROM leistungen")
    total_kategorien = cursor.fetchone()["c"]

    # Liegenschaften pro Kunde
    cursor.execute("""
        SELECT k.name as kunde, COUNT(*) as count
        FROM liegenschaften lg JOIN kunden k ON k.id = lg.kunden_id
        GROUP BY k.name ORDER BY count DESC
    """)
    liegenschaften_pro_kunde = [{"kunde": r["kunde"], "count": r["count"]} for r in cursor.fetchall()]

    # Leistungen pro Quelle
    cursor.execute("""
        SELECT quelle, COUNT(*) as count FROM leistungen
        WHERE quelle IS NOT NULL GROUP BY quelle ORDER BY count DESC
    """)
    leistungen_pro_quelle = [{"quelle": r["quelle"], "count": r["count"]} for r in cursor.fetchall()]

    # Top Kategorien
    cursor.execute("""
        SELECT kategorie, COUNT(*) as count FROM leistungen
        GROUP BY kategorie ORDER BY count DESC LIMIT 20
    """)
    top_kategorien = [{"kategorie": r["kategorie"], "count": r["count"]} for r in cursor.fetchall()]

    conn.close()
    return {
        "total_year": total_year,
        "total_today": total_today,
        "per_customer": per_customer,
        "per_worker": per_worker,
        "total_kunden": total_kunden,
        "total_liegenschaften": total_liegenschaften,
        "total_leistungen": total_leistungen,
        "total_kategorien": total_kategorien,
        "liegenschaften_pro_kunde": liegenschaften_pro_kunde,
        "leistungen_pro_quelle": leistungen_pro_quelle,
        "top_kategorien": top_kategorien
    }


@app.post("/api/upload_photo")
async def upload_photo(
    request: Request,
    file: UploadFile = File(...)
):
    """Upload a photo for a property. Returns photo ID and URL."""
    form = await request.form()
    liegenschaft_id = form.get("liegenschaft_id") or request.query_params.get("liegenschaft_id") or request.query_params.get("property_id")
    if liegenschaft_id is None:
        raise HTTPException(status_code=422, detail="liegenschaft_id fehlt")
    try:
        liegenschaft_id = int(liegenschaft_id)
    except (TypeError, ValueError):
        raise HTTPException(status_code=422, detail="liegenschaft_id ungueltig")

    mitarbeiter = form.get("mitarbeiter") or request.query_params.get("mitarbeiter") or ""
    beschreibung = form.get("beschreibung") or request.query_params.get("beschreibung") or ""

    ext = _validate_upload(file)
    unique_name = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}{ext}"
    file_path = os.path.join(UPLOAD_DIR, unique_name)

    # Read with size limit
    content = await file.read()
    if len(content) > MAX_UPLOAD_SIZE:
        raise HTTPException(status_code=413, detail=f"Datei zu gross (max {MAX_UPLOAD_SIZE // 1024 // 1024} MB)")

    with open(file_path, "wb") as buffer:
        buffer.write(content)

    with get_db() as conn:
        cursor = conn.cursor()
        now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        cursor.execute("""
            INSERT INTO fotos (liegenschaft_id, dateiname, dateipfad, beschreibung, datum, mitarbeiter)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (liegenschaft_id, file.filename, unique_name, beschreibung, now, mitarbeiter))
        foto_id = cursor.lastrowid

    return {
        "id": foto_id,
        "filename": unique_name,
        "url": f"/uploads/fotos/{unique_name}",
        "original_name": file.filename
    }


@app.post("/api/upload_photos_batch")
async def upload_photos_batch(
    files: list[UploadFile] = File(...),
    liegenschaft_id: int = Form(...),
    mitarbeiter: str = Form(""),
    beschreibung: str = Form("")
):
    """Upload multiple photos at once."""
    results = []
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    with get_db() as conn:
        cursor = conn.cursor()
        for file in files:
            ext = _validate_upload(file)
            unique_name = f"{now[:10].replace('-','')}_{uuid.uuid4().hex[:8]}{ext}"
            file_path = os.path.join(UPLOAD_DIR, unique_name)

            content = await file.read()
            if len(content) > MAX_UPLOAD_SIZE:
                raise HTTPException(status_code=413, detail=f"Datei '{file.filename}' zu gross")

            with open(file_path, "wb") as buffer:
                buffer.write(content)

            cursor.execute("""
                INSERT INTO fotos (liegenschaft_id, dateiname, dateipfad, beschreibung, datum, mitarbeiter)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (liegenschaft_id, file.filename, unique_name, beschreibung, now, mitarbeiter))
            results.append({
                "id": cursor.lastrowid,
                "filename": unique_name,
                "url": f"/uploads/fotos/{unique_name}",
                "original_name": file.filename
            })

    return {"uploaded": len(results), "photos": results}


class LinkPhotosRequest(BaseModel):
    photo_ids: list[int]
    protokoll_id: int


@app.post("/api/link_photos_to_protokoll")
def link_photos_to_protokoll(data: LinkPhotosRequest):
    """Link uploaded photos to a protokoll entry after work is logged."""
    if not data.photo_ids:
        return {"status": "skipped"}

    with get_db() as conn:
        cursor = conn.cursor()
        for pid in data.photo_ids:
            cursor.execute("UPDATE fotos SET protokoll_id = ? WHERE id = ?", (data.protokoll_id, pid))
    return {"status": "linked", "count": len(data.photo_ids)}


@app.get("/api/photos/{liegenschaft_id}")
def get_photos(liegenschaft_id: int):
    """Get all photos for a property."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, dateiname, dateipfad, beschreibung, datum, mitarbeiter, protokoll_id
        FROM fotos
        WHERE liegenschaft_id = ?
        ORDER BY datum DESC
    """, (liegenschaft_id,))
    rows = cursor.fetchall()
    conn.close()
    return [{
        "id": row["id"],
        "filename": row["dateiname"],
        "url": f"/uploads/fotos/{row['dateipfad']}",
        "beschreibung": row["beschreibung"],
        "datum": row["datum"],
        "mitarbeiter": row["mitarbeiter"],
        "protokoll_id": row["protokoll_id"]
    } for row in rows]


# ══════════════════════════════════════════════════════
# ── Mail-Verwaltung: Config, Vorlagen, Versand ──
# ══════════════════════════════════════════════════════

import urllib.parse


def _get_smtp_config():
    """Laedt SMTP-Konfiguration aus der Datenbank."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM mail_config WHERE id = 1")
    row = cursor.fetchone()
    conn.close()
    if row:
        return dict(row)
    return {
        "smtp_host": "smtp.gmail.com", "smtp_port": 587,
        "smtp_user": "", "smtp_pass": "", "smtp_from": "",
        "smtp_tls": 1, "absender_name": "Gartenpflege-Team",
        "signatur": "Mit freundlichen Gruessen"
    }


# ── OAuth2-Tabelle erstellen ──
def _init_oauth_table():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS mail_oauth (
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
        )
    """)
    conn.commit()
    conn.close()

_init_oauth_table()


# ── Provider-Presets ──
MAIL_PROVIDERS = {
    "microsoft365": {
        "name": "Microsoft 365 / Outlook",
        "smtp_host": "smtp.office365.com",
        "smtp_port": 587,
        "smtp_tls": 1,
        "auth_type": "oauth2",
        "oauth_scopes": ["https://outlook.office365.com/SMTP.Send"],
        "description": "Fuer Outlook.com, Hotmail, Live.de und Microsoft 365 Business",
        "icon": "microsoft",
        "default_client_id": "YOUR_APP_CLIENT_ID"
    },
    "gmail": {
        "name": "Gmail / Google Workspace",
        "smtp_host": "smtp.gmail.com",
        "smtp_port": 587,
        "smtp_tls": 1,
        "auth_type": "password",
        "description": "App-Passwort erforderlich (Google Konto > Sicherheit > App-Passwoerter)",
        "icon": "google"
    },
    "gmx": {
        "name": "GMX",
        "smtp_host": "mail.gmx.net",
        "smtp_port": 587,
        "smtp_tls": 1,
        "auth_type": "password",
        "description": "E-Mail-Adresse und Passwort vom GMX-Konto",
        "icon": "mail"
    },
    "webde": {
        "name": "WEB.DE",
        "smtp_host": "smtp.web.de",
        "smtp_port": 587,
        "smtp_tls": 1,
        "auth_type": "password",
        "description": "E-Mail-Adresse und Passwort vom WEB.DE-Konto",
        "icon": "mail"
    },
    "ionos": {
        "name": "IONOS / 1&1",
        "smtp_host": "smtp.ionos.de",
        "smtp_port": 587,
        "smtp_tls": 1,
        "auth_type": "password",
        "description": "E-Mail-Adresse und Passwort vom IONOS-Konto",
        "icon": "mail"
    },
    "strato": {
        "name": "Strato",
        "smtp_host": "smtp.strato.de",
        "smtp_port": 465,
        "smtp_tls": 1,
        "auth_type": "password",
        "description": "E-Mail-Adresse und Passwort vom Strato-Konto",
        "icon": "mail"
    },
    "mailtrap": {
        "name": "Mailtrap (Test-Sandbox)",
        "smtp_host": "sandbox.smtp.mailtrap.io",
        "smtp_port": 2525,
        "smtp_tls": 1,
        "auth_type": "password",
        "description": "Kostenloser Test-Service: Mails werden NICHT zugestellt, sondern in der Mailtrap-Inbox angezeigt. Ideal zum Testen!",
        "icon": "test",
        "is_test": True
    },
    "brevo": {
        "name": "Brevo (ehem. Sendinblue)",
        "smtp_host": "smtp-relay.brevo.com",
        "smtp_port": 587,
        "smtp_tls": 1,
        "auth_type": "password",
        "description": "9.000 Mails/Monat kostenlos. API-Key als Passwort verwenden.",
        "icon": "mail"
    },
    "smtp2go": {
        "name": "SMTP2GO",
        "smtp_host": "mail.smtp2go.com",
        "smtp_port": 2525,
        "smtp_tls": 1,
        "auth_type": "password",
        "description": "1.000 Mails/Monat kostenlos. 96% Zustellrate - Top-Score!",
        "icon": "mail"
    },
    "mailjet": {
        "name": "Mailjet",
        "smtp_host": "in-v3.mailjet.com",
        "smtp_port": 587,
        "smtp_tls": 1,
        "auth_type": "password",
        "description": "6.000 Mails/Monat kostenlos (200/Tag). API-Key als User, Secret als Passwort.",
        "icon": "mail"
    }
}


@app.get("/api/mail/providers")
def get_mail_providers():
    """Gibt alle verfuegbaren Mail-Provider-Presets zurueck."""
    return MAIL_PROVIDERS


@app.post("/api/mail/provider/{provider_key}")
def apply_provider_preset(provider_key: str):
    """Wendet ein Provider-Preset auf die SMTP-Konfiguration an."""
    if provider_key not in MAIL_PROVIDERS:
        raise HTTPException(status_code=404, detail="Provider nicht gefunden")
    provider = MAIL_PROVIDERS[provider_key]
    conn = get_db_connection()
    cursor = conn.cursor()
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    # Bestehende Config laden (um user/pass/signatur etc. zu behalten)
    cursor.execute("SELECT * FROM mail_config WHERE id = 1")
    existing = cursor.fetchone()

    smtp_user = existing["smtp_user"] if existing else ""
    smtp_pass = existing["smtp_pass"] if existing else ""
    smtp_from = existing["smtp_from"] if existing else ""
    absender_name = existing["absender_name"] if existing else "Gartenpflege-Team"
    signatur = existing["signatur"] if existing else "Mit freundlichen Gruessen"
    default_cc = existing["default_cc"] if existing else ""
    default_bcc = existing["default_bcc"] if existing else ""
    firmenname = existing["firmenname"] if existing else ""
    firmen_telefon = existing["firmen_telefon"] if existing else ""
    firmen_website = existing["firmen_website"] if existing else ""

    cursor.execute("""
        INSERT INTO mail_config (id, smtp_host, smtp_port, smtp_user, smtp_pass, smtp_from,
                                 smtp_tls, absender_name, signatur, default_cc, default_bcc,
                                 firmenname, firmen_telefon, firmen_website, updated_at)
        VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            smtp_host=excluded.smtp_host, smtp_port=excluded.smtp_port,
            smtp_tls=excluded.smtp_tls, updated_at=excluded.updated_at
    """, (provider["smtp_host"], provider["smtp_port"], smtp_user, smtp_pass,
          smtp_from, provider["smtp_tls"], absender_name, signatur,
          default_cc, default_bcc, firmenname, firmen_telefon, firmen_website, now))
    conn.commit()
    conn.close()
    return {"status": "saved", "message": f"Provider '{provider['name']}' angewendet. SMTP-Server: {provider['smtp_host']}:{provider['smtp_port']}"}


# ── Microsoft OAuth2 (Device Code Flow) ──

# Microsoft's public client ID for device code flow (multi-tenant)
MS_DEFAULT_CLIENT_ID = "d3590ed6-52b3-4102-aeff-aad2292ab01c"  # Microsoft Office public client
MS_AUTHORITY = "https://login.microsoftonline.com/{tenant}"
MS_SCOPES = [
    "https://outlook.office365.com/SMTP.Send",
    "offline_access",
    "openid",
    "profile",
    "email"
]

# Globaler Cache fuer laufende Device-Code-Flows
_device_code_flows = {}


def _get_oauth_config():
    """Laedt OAuth-Konfiguration aus der DB."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM mail_oauth WHERE id = 1")
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


def _save_oauth_tokens(provider, client_id, tenant_id, result, user_email="", user_name=""):
    """Speichert OAuth-Tokens in der DB."""
    conn = get_db_connection()
    cursor = conn.cursor()
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    # Token-Expiry berechnen
    import time
    expiry = datetime.fromtimestamp(
        time.time() + result.get("expires_in", 3600)
    ).strftime('%Y-%m-%d %H:%M:%S')

    cursor.execute("""
        INSERT INTO mail_oauth (id, provider, client_id, tenant_id,
                                access_token, refresh_token, token_expiry,
                                user_email, user_name, scopes, updated_at)
        VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            provider=excluded.provider, client_id=excluded.client_id,
            tenant_id=excluded.tenant_id, access_token=excluded.access_token,
            refresh_token=excluded.refresh_token, token_expiry=excluded.token_expiry,
            user_email=excluded.user_email, user_name=excluded.user_name,
            scopes=excluded.scopes, updated_at=excluded.updated_at
    """, (provider, client_id, tenant_id,
          result.get("access_token", ""),
          result.get("refresh_token", ""),
          expiry, user_email, user_name,
          json.dumps(MS_SCOPES), now))
    conn.commit()
    conn.close()


def _get_fresh_access_token():
    """Gibt einen gueltigen Access-Token zurueck, refresht wenn noetig."""
    oauth = _get_oauth_config()
    if not oauth or not oauth.get("refresh_token"):
        return None, "Kein OAuth-Token vorhanden"

    # Pruefen ob Token noch gueltig
    from datetime import datetime as dt
    try:
        expiry = dt.strptime(oauth["token_expiry"], '%Y-%m-%d %H:%M:%S')
        if dt.now() < expiry:
            return oauth["access_token"], None
    except Exception:
        pass

    # Token refreshen mit MSAL
    client_id = oauth.get("client_id") or MS_DEFAULT_CLIENT_ID
    tenant_id = oauth.get("tenant_id") or "common"
    authority = MS_AUTHORITY.format(tenant=tenant_id)

    app_msal = msal.PublicClientApplication(client_id, authority=authority)
    result = app_msal.acquire_token_by_refresh_token(
        oauth["refresh_token"],
        scopes=MS_SCOPES[:1]  # nur SMTP.Send
    )

    if "access_token" in result:
        _save_oauth_tokens(
            oauth["provider"], client_id, tenant_id, result,
            oauth.get("user_email", ""), oauth.get("user_name", "")
        )
        return result["access_token"], None
    else:
        return None, result.get("error_description", "Token-Refresh fehlgeschlagen")


@app.get("/api/mail/oauth/status")
def get_oauth_status():
    """Gibt den aktuellen OAuth-Status zurueck."""
    oauth = _get_oauth_config()
    if not oauth or not oauth.get("access_token"):
        return {
            "connected": False,
            "provider": None,
            "user_email": None,
            "user_name": None,
            "message": "Nicht verbunden"
        }

    # Pruefen ob Token noch gueltig/refreshbar
    from datetime import datetime as dt
    try:
        expiry = dt.strptime(oauth["token_expiry"], '%Y-%m-%d %H:%M:%S')
        is_expired = dt.now() >= expiry
    except Exception:
        is_expired = True

    return {
        "connected": True,
        "provider": oauth.get("provider", "microsoft"),
        "user_email": oauth.get("user_email", ""),
        "user_name": oauth.get("user_name", ""),
        "token_expiry": oauth.get("token_expiry", ""),
        "is_expired": is_expired,
        "has_refresh_token": bool(oauth.get("refresh_token")),
        "message": "Verbunden" if not is_expired else "Token abgelaufen (wird automatisch erneuert)"
    }


@app.post("/api/mail/oauth/microsoft/start")
def start_microsoft_oauth(tenant_id: str = "common", client_id: str = ""):
    """Startet den Microsoft OAuth2 Device Code Flow."""
    global _device_code_flows

    cid = client_id or MS_DEFAULT_CLIENT_ID
    authority = MS_AUTHORITY.format(tenant=tenant_id)

    try:
        app_msal = msal.PublicClientApplication(cid, authority=authority)
        flow = app_msal.initiate_device_flow(scopes=MS_SCOPES[:1])

        if "user_code" not in flow:
            raise HTTPException(status_code=500,
                detail=f"Device Flow konnte nicht gestartet werden: {flow.get('error_description', 'Unbekannt')}")

        # Flow im Cache speichern
        flow_id = str(uuid.uuid4())[:8]
        _device_code_flows[flow_id] = {
            "flow": flow,
            "app": app_msal,
            "client_id": cid,
            "tenant_id": tenant_id,
            "started": datetime.now().isoformat()
        }

        # verification_uri_complete hat den Code schon in der URL
        verify_url = flow.get("verification_uri_complete",
                              f"{flow['verification_uri']}?otc={flow['user_code']}")

        return {
            "flow_id": flow_id,
            "user_code": flow["user_code"],
            "verification_uri": flow["verification_uri"],
            "verification_uri_complete": verify_url,
            "message": flow["message"],
            "expires_in": flow.get("expires_in", 900)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"OAuth-Fehler: {str(e)}")


@app.post("/api/mail/oauth/microsoft/poll/{flow_id}")
def poll_microsoft_oauth(flow_id: str):
    """Pollt den Status des Device Code Flows."""
    global _device_code_flows

    if flow_id not in _device_code_flows:
        raise HTTPException(status_code=404, detail="Flow nicht gefunden oder abgelaufen")

    flow_data = _device_code_flows[flow_id]
    app_msal = flow_data["app"]
    flow = flow_data["flow"]

    try:
        result = app_msal.acquire_token_by_device_flow(flow, exit_condition=lambda flow: True)
    except Exception as e:
        return {"status": "pending", "message": "Warte auf Anmeldung im Browser..."}

    if "access_token" in result:
        # Erfolgreich! User-Info extrahieren
        # ID-Token decodieren fuer Name/Email
        user_email = ""
        user_name = ""

        if "id_token_claims" in result:
            claims = result["id_token_claims"]
            user_email = claims.get("preferred_username", claims.get("email", ""))
            user_name = claims.get("name", "")
        elif "id_token" in result:
            try:
                payload = result["id_token"].split(".")[1]
                payload += "=" * (4 - len(payload) % 4)
                claims = json.loads(base64.b64decode(payload))
                user_email = claims.get("preferred_username", claims.get("email", ""))
                user_name = claims.get("name", "")
            except Exception:
                pass

        # Tokens speichern
        _save_oauth_tokens(
            "microsoft",
            flow_data["client_id"],
            flow_data["tenant_id"],
            result,
            user_email,
            user_name
        )

        # SMTP-Config automatisch auf Microsoft setzen
        conn = get_db_connection()
        cursor = conn.cursor()
        now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        cursor.execute("""
            INSERT INTO mail_config (id, smtp_host, smtp_port, smtp_tls, smtp_user, smtp_from, updated_at)
            VALUES (1, 'smtp.office365.com', 587, 1, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                smtp_host='smtp.office365.com', smtp_port=587, smtp_tls=1,
                smtp_user=excluded.smtp_user, smtp_from=excluded.smtp_from,
                updated_at=excluded.updated_at
        """, (user_email, user_email, now))
        conn.commit()
        conn.close()

        # Flow aus Cache entfernen
        del _device_code_flows[flow_id]

        return {
            "status": "success",
            "message": f"Erfolgreich angemeldet als {user_name} ({user_email})",
            "user_email": user_email,
            "user_name": user_name
        }
    elif "error" in result:
        if result.get("error") == "authorization_pending":
            return {"status": "pending", "message": "Warte auf Anmeldung im Browser..."}
        elif result.get("error") == "expired_token":
            del _device_code_flows[flow_id]
            return {"status": "expired", "message": "Anmeldung abgelaufen. Bitte erneut starten."}
        else:
            return {"status": "error", "message": result.get("error_description", "Unbekannter Fehler")}
    else:
        return {"status": "pending", "message": "Warte auf Anmeldung im Browser..."}


@app.post("/api/mail/oauth/disconnect")
def disconnect_oauth():
    """Entfernt die OAuth-Verbindung."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM mail_oauth WHERE id = 1")
    conn.commit()
    conn.close()
    return {"status": "disconnected", "message": "OAuth-Verbindung getrennt."}


@app.post("/api/mail/oauth/refresh")
def refresh_oauth_token():
    """Manuell den OAuth-Token refreshen."""
    token, error = _get_fresh_access_token()
    if token:
        return {"status": "success", "message": "Token erfolgreich erneuert."}
    else:
        return {"status": "error", "message": error or "Token konnte nicht erneuert werden."}


# ── SMTP-Konfiguration ──

class SmtpConfigUpdate(BaseModel):
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_pass: str = ""
    smtp_from: str = ""
    smtp_tls: int = 1
    absender_name: str = "Gartenpflege-Team"
    signatur: str = "Mit freundlichen Gruessen"
    default_cc: str = ""
    default_bcc: str = ""
    firmenname: str = ""
    firmen_telefon: str = ""
    firmen_website: str = ""


@app.get("/api/mail/config")
def get_mail_config():
    """Laedt die aktuelle SMTP-Konfiguration."""
    cfg = _get_smtp_config()
    # Passwort maskiert zurueckgeben
    if cfg.get("smtp_pass"):
        cfg["smtp_pass_masked"] = "*" * len(cfg["smtp_pass"])
        cfg["smtp_pass_set"] = True
    else:
        cfg["smtp_pass_masked"] = ""
        cfg["smtp_pass_set"] = False
    cfg.pop("smtp_pass", None)
    return cfg


@app.put("/api/mail/config")
def update_mail_config(cfg: SmtpConfigUpdate):
    """Speichert SMTP-Konfiguration in der Datenbank."""
    conn = get_db_connection()
    cursor = conn.cursor()
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    # Wenn Passwort leer, altes beibehalten
    if not cfg.smtp_pass:
        cursor.execute("SELECT smtp_pass FROM mail_config WHERE id = 1")
        row = cursor.fetchone()
        old_pass = row["smtp_pass"] if row else ""
        cfg.smtp_pass = old_pass

    cursor.execute("""
        INSERT INTO mail_config (id, smtp_host, smtp_port, smtp_user, smtp_pass, smtp_from,
                                 smtp_tls, absender_name, signatur, default_cc, default_bcc,
                                 firmenname, firmen_telefon, firmen_website, updated_at)
        VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            smtp_host=excluded.smtp_host, smtp_port=excluded.smtp_port,
            smtp_user=excluded.smtp_user, smtp_pass=excluded.smtp_pass,
            smtp_from=excluded.smtp_from, smtp_tls=excluded.smtp_tls,
            absender_name=excluded.absender_name, signatur=excluded.signatur,
            default_cc=excluded.default_cc, default_bcc=excluded.default_bcc,
            firmenname=excluded.firmenname, firmen_telefon=excluded.firmen_telefon,
            firmen_website=excluded.firmen_website, updated_at=excluded.updated_at
    """, (cfg.smtp_host, cfg.smtp_port, cfg.smtp_user, cfg.smtp_pass,
          cfg.smtp_from, cfg.smtp_tls, cfg.absender_name, cfg.signatur,
          cfg.default_cc, cfg.default_bcc, cfg.firmenname, cfg.firmen_telefon,
          cfg.firmen_website, now))
    conn.commit()
    conn.close()
    return {"status": "saved", "message": "SMTP-Konfiguration gespeichert."}


@app.post("/api/mail/test")
def test_mail_connection():
    """Testet die SMTP-Verbindung (mit OAuth2 oder Passwort)."""
    cfg = _get_smtp_config()
    oauth = _get_oauth_config()
    use_oauth = oauth and oauth.get("access_token") and oauth.get("provider") == "microsoft"

    if use_oauth:
        try:
            access_token, err = _get_fresh_access_token()
            if not access_token:
                return {"status": "error", "message": f"OAuth-Token ungueltig: {err}"}

            oauth_user = oauth.get("user_email") or cfg.get("smtp_user", "")
            auth_string = f"user={oauth_user}\x01auth=Bearer {access_token}\x01\x01"
            auth_bytes = base64.b64encode(auth_string.encode()).decode()

            with smtplib.SMTP(cfg["smtp_host"], cfg["smtp_port"], timeout=10) as server:
                server.ehlo()
                if cfg.get("smtp_tls"):
                    server.starttls()
                    server.ehlo()
                code, resp = server.docmd("AUTH", f"XOAUTH2 {auth_bytes}")
                if code == 235:
                    return {"status": "success", "message": f"OAuth2-Verbindung erfolgreich! Angemeldet als {oauth_user}"}
                else:
                    return {"status": "error", "message": f"Auth fehlgeschlagen: {code} {resp.decode()}"}
        except Exception as e:
            return {"status": "error", "message": f"OAuth2-Verbindungsfehler: {str(e)}"}

    elif cfg.get("smtp_user") and cfg.get("smtp_pass"):
        try:
            with _get_smtp_connection(cfg["smtp_host"], cfg["smtp_port"], cfg.get("smtp_tls", True)) as server:
                server.login(cfg["smtp_user"], cfg["smtp_pass"])
            return {"status": "success", "message": f"Verbindung erfolgreich! Angemeldet als {cfg['smtp_user']}"}
        except smtplib.SMTPAuthenticationError as e:
            error_code = e.smtp_code
            error_msg = str(e.smtp_error, 'utf-8', errors='replace') if isinstance(e.smtp_error, bytes) else str(e.smtp_error)

            # Microsoft-spezifische Fehlercodes erkennen
            if "5.7.139" in error_msg or "SmtpClientAuthentication" in error_msg:
                return {
                    "status": "error",
                    "error_type": "smtp_auth_disabled",
                    "message": f"SMTP AUTH ist fuer dieses Postfach deaktiviert. "
                               f"Ein Microsoft 365 Admin muss SMTP AUTH fuer dein Konto aktivieren.",
                    "detail": error_msg,
                    "help_steps": [
                        "Microsoft 365 Admin Center oeffnen: https://admin.microsoft.com",
                        "Benutzer > Aktive Benutzer > Dein Konto waehlen",
                        "Reiter 'E-Mail' > 'E-Mail-Apps verwalten'",
                        "Haken bei 'Authentifiziertes SMTP' setzen",
                        "Speichern und 2 Minuten warten",
                        "Dann hier erneut testen"
                    ]
                }
            elif "5.7.3" in error_msg or "authentication unsuccessful" in error_msg.lower():
                return {
                    "status": "error",
                    "error_type": "auth_failed",
                    "message": "Authentifizierung fehlgeschlagen. Falsches Passwort oder MFA aktiv.",
                    "detail": error_msg,
                    "help_steps": [
                        "Passwort pruefen",
                        "Falls MFA aktiv: App-Passwort erstellen unter https://mysignins.microsoft.com/security-info",
                        "Alternativ OAuth2-Anmeldung verwenden (ohne Passwort)"
                    ]
                }
            elif "5.7.57" in error_msg or "basic authentication" in error_msg.lower():
                return {
                    "status": "error",
                    "error_type": "basic_auth_disabled",
                    "message": "Basic Authentication ist in deiner Organisation deaktiviert (Security Defaults).",
                    "detail": error_msg,
                    "help_steps": [
                        "Option 1: Security Defaults deaktivieren (Admin noetig)",
                        "Option 2: OAuth2-Anmeldung verwenden (empfohlen, kein Admin noetig)"
                    ]
                }
            else:
                return {
                    "status": "error",
                    "error_type": "auth_error",
                    "message": f"Authentifizierung fehlgeschlagen ({error_code}): {error_msg}",
                    "detail": error_msg
                }
        except smtplib.SMTPConnectError as e:
            return {"status": "error", "error_type": "connect_error",
                    "message": f"Verbindung zu {cfg['smtp_host']}:{cfg['smtp_port']} fehlgeschlagen: {str(e)}"}
        except smtplib.SMTPException as e:
            return {"status": "error", "error_type": "smtp_error", "message": f"SMTP-Fehler: {str(e)}"}
        except Exception as e:
            return {"status": "error", "error_type": "unknown", "message": f"Verbindungsfehler: {str(e)}"}
    else:
        return {"status": "error", "message": "Keine Authentifizierung konfiguriert (weder OAuth2 noch Passwort)."}


# ── Mail-Vorlagen CRUD ──

class MailVorlage(BaseModel):
    name: str
    betreff: str
    text_body: str
    kategorie: str = "Allgemein"
    ist_standard: int = 0


@app.get("/api/mail/vorlagen")
def get_vorlagen():
    """Alle Mail-Vorlagen laden."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM mail_vorlagen ORDER BY ist_standard DESC, name")
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


@app.get("/api/mail/vorlagen/{vorlage_id}")
def get_vorlage(vorlage_id: int):
    """Eine einzelne Vorlage laden."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM mail_vorlagen WHERE id = ?", (vorlage_id,))
    row = cursor.fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Vorlage nicht gefunden")
    return dict(row)


@app.post("/api/mail/vorlagen")
def create_vorlage(v: MailVorlage):
    """Neue Vorlage erstellen."""
    conn = get_db_connection()
    cursor = conn.cursor()
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    cursor.execute("""
        INSERT INTO mail_vorlagen (name, betreff, text_body, kategorie, ist_standard, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (v.name, v.betreff, v.text_body, v.kategorie, v.ist_standard, now, now))
    new_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return {"status": "created", "id": new_id, "message": f"Vorlage '{v.name}' erstellt."}


@app.put("/api/mail/vorlagen/{vorlage_id}")
def update_vorlage(vorlage_id: int, v: MailVorlage):
    """Vorlage aktualisieren."""
    conn = get_db_connection()
    cursor = conn.cursor()
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    # Wenn neue Vorlage als Standard, alte Standards zuruecksetzen
    if v.ist_standard:
        cursor.execute("UPDATE mail_vorlagen SET ist_standard = 0 WHERE id != ?", (vorlage_id,))

    cursor.execute("""
        UPDATE mail_vorlagen
        SET name=?, betreff=?, text_body=?, kategorie=?, ist_standard=?, updated_at=?
        WHERE id=?
    """, (v.name, v.betreff, v.text_body, v.kategorie, v.ist_standard, now, vorlage_id))
    conn.commit()
    conn.close()
    return {"status": "updated", "message": f"Vorlage '{v.name}' aktualisiert."}


@app.delete("/api/mail/vorlagen/{vorlage_id}")
def delete_vorlage(vorlage_id: int):
    """Vorlage loeschen."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM mail_vorlagen WHERE id = ?", (vorlage_id,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Vorlage nicht gefunden")
    cursor.execute("DELETE FROM mail_vorlagen WHERE id = ?", (vorlage_id,))
    conn.commit()
    conn.close()
    return {"status": "deleted", "message": f"Vorlage '{row['name']}' geloescht."}


# ── Kontakte ──

@app.get("/api/contacts/{kunde_id}")
def get_contacts(kunde_id: int, liegenschaft_id: int = None):
    """Get contacts with email for a customer, optionally filtered by liegenschaft."""
    conn = get_db_connection()
    cursor = conn.cursor()
    if liegenschaft_id:
        cursor.execute("""
            SELECT DISTINCT name, email, rolle
            FROM kontakte
            WHERE (kunden_id = ? AND (liegenschaft_id = ? OR liegenschaft_id IS NULL))
              AND email IS NOT NULL AND email != ''
            ORDER BY name
        """, (kunde_id, liegenschaft_id))
    else:
        cursor.execute("""
            SELECT DISTINCT name, email, rolle
            FROM kontakte
            WHERE kunden_id = ? AND email IS NOT NULL AND email != ''
            ORDER BY name
        """, (kunde_id,))
    rows = cursor.fetchall()
    conn.close()
    return [{"name": row["name"], "email": row["email"], "rolle": row["rolle"]} for row in rows]


# ── Mitarbeiter-Profile ──

class MitarbeiterProfile(BaseModel):
    name: str
    email: str = ""
    telefon: str = ""
    signatur: str = ""
    ist_aktiv: int = 1


@app.get("/api/mitarbeiter")
def get_mitarbeiter():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM mitarbeiter_profile WHERE ist_aktiv = 1 ORDER BY name")
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


@app.get("/api/mitarbeiter/all")
def get_all_mitarbeiter():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM mitarbeiter_profile ORDER BY name")
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


@app.post("/api/mitarbeiter")
def create_mitarbeiter(m: MitarbeiterProfile):
    conn = get_db_connection()
    cursor = conn.cursor()
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    try:
        cursor.execute("""
            INSERT INTO mitarbeiter_profile (name, email, telefon, signatur, ist_aktiv, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (m.name, m.email, m.telefon, m.signatur, m.ist_aktiv, now, now))
        conn.commit()
        return {"status": "created", "id": cursor.lastrowid}
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=400, detail=f"Mitarbeiter '{m.name}' existiert bereits.")
    finally:
        conn.close()


@app.put("/api/mitarbeiter/{mid}")
def update_mitarbeiter(mid: int, m: MitarbeiterProfile):
    conn = get_db_connection()
    cursor = conn.cursor()
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    cursor.execute("""
        UPDATE mitarbeiter_profile
        SET name=?, email=?, telefon=?, signatur=?, ist_aktiv=?, updated_at=?
        WHERE id=?
    """, (m.name, m.email, m.telefon, m.signatur, m.ist_aktiv, now, mid))
    conn.commit()
    conn.close()
    return {"status": "updated"}


@app.delete("/api/mitarbeiter/{mid}")
def delete_mitarbeiter(mid: int):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM mitarbeiter_profile WHERE id = ?", (mid,))
    conn.commit()
    conn.close()
    return {"status": "deleted"}


# ── Mail-Historie ──

@app.get("/api/mail/historie")
def get_mail_historie(limit: int = 100):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT * FROM mail_historie ORDER BY datum DESC LIMIT ?
    """, (limit,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


@app.get("/api/mail/historie/{mail_id}")
def get_mail_detail(mail_id: int):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM mail_historie WHERE id = ?", (mail_id,))
    row = cursor.fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Mail nicht gefunden")
    return dict(row)


# ── Mail senden (mit Vorlagen-Support, CC/BCC, Anhaenge, Historie) ──

class MailRequest(BaseModel):
    kunde_name: str
    belegenheit: str
    stadtteil: str = ""
    empfaenger_email: str
    empfaenger_name: str = ""
    arbeiten: list[str]
    mitarbeiter: str = ""
    vorlage_id: int = None
    cc: str = ""
    bcc: str = ""
    anhang_foto_ids: list[int] = []
    liegenschaft_id: int = None
    custom_betreff: str = None
    custom_body: str = None


@app.post("/api/send_mail")
def send_mail(req: MailRequest):
    """Send notification email with CC/BCC, attachments, worker signature, and history logging."""
    from email.mime.base import MIMEBase
    from email import encoders

    cfg = _get_smtp_config()
    arbeiten_list = "\n".join(f"  - {a}" for a in req.arbeiten)

    ort = req.belegenheit
    if req.stadtteil:
        ort += f", {req.stadtteil}"

    # Mitarbeiter-Signatur laden (falls vorhanden)
    worker_signatur = ""
    worker_email = ""
    if req.mitarbeiter:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM mitarbeiter_profile WHERE name = ?", (req.mitarbeiter,))
        worker = cursor.fetchone()
        conn.close()
        if worker:
            worker_signatur = worker["signatur"] or ""
            worker_email = worker["email"] or ""

    # Firmen-Info fuer Signatur
    firmen_info = ""
    if cfg.get("firmenname"):
        firmen_info = cfg["firmenname"]
        if cfg.get("firmen_telefon"):
            firmen_info += f"\nTel.: {cfg['firmen_telefon']}"
        if cfg.get("firmen_website"):
            firmen_info += f"\nWeb: {cfg['firmen_website']}"

    # Platzhalter-Mapping
    signatur_text = worker_signatur or cfg.get("signatur", "Mit freundlichen Gruessen")
    if firmen_info:
        signatur_text += f"\n\n{firmen_info}"

    placeholders = {
        "{empfaenger_name}": req.empfaenger_name or req.kunde_name,
        "{kunde_name}": req.kunde_name,
        "{belegenheit}": req.belegenheit,
        "{adresse}": ort,
        "{stadtteil}": req.stadtteil or "",
        "{arbeiten_liste}": arbeiten_list,
        "{mitarbeiter}": req.mitarbeiter or cfg.get("absender_name", "Ihr Gartenpflege-Team"),
        "{signatur}": signatur_text,
        "{datum}": datetime.now().strftime('%d.%m.%Y'),
        "{firmenname}": cfg.get("firmenname", ""),
        "{firmen_telefon}": cfg.get("firmen_telefon", ""),
        "{firmen_website}": cfg.get("firmen_website", ""),
    }

    # Vorlage laden
    vorlage_name = ""
    if req.vorlage_id:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM mail_vorlagen WHERE id = ?", (req.vorlage_id,))
        vorlage = cursor.fetchone()
        conn.close()
        if not vorlage:
            raise HTTPException(status_code=404, detail="Vorlage nicht gefunden")
        subject_tpl = vorlage["betreff"]
        body_tpl = vorlage["text_body"]
        vorlage_name = vorlage["name"]
    else:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM mail_vorlagen WHERE ist_standard = 1 LIMIT 1")
        vorlage = cursor.fetchone()
        conn.close()
        if vorlage:
            subject_tpl = vorlage["betreff"]
            body_tpl = vorlage["text_body"]
            vorlage_name = vorlage["name"]
        else:
            subject_tpl = "Arbeitsankuendigung - {belegenheit}"
            body_tpl = (
                "Sehr geehrte/r {empfaenger_name},\n\n"
                "wir sind heute bei Ihnen,\n\n  {adresse}\n\n"
                "und erbringen heute folgende Arbeiten fuer Sie in der Anlage:\n\n"
                "{arbeiten_liste}\n\n"
                "Bei Rueckfragen stehen wir Ihnen gerne zur Verfuegung.\n\n"
                "{signatur}\n{mitarbeiter}"
            )

    # Custom-Texte vom User haben Vorrang
    if req.custom_betreff:
        subject = req.custom_betreff
    else:
        subject = subject_tpl
        for key, val in placeholders.items():
            subject = subject.replace(key, val)

    if req.custom_body:
        body = req.custom_body
    else:
        body = body_tpl
        for key, val in placeholders.items():
            body = body.replace(key, val)

    # E-Mail zusammenbauen
    msg = MIMEMultipart()
    sender = cfg.get("smtp_from") or cfg.get("smtp_user") or "gartenpflege@firma.de"
    absender_name_val = cfg.get("absender_name", "")
    if absender_name_val:
        msg["From"] = f"{absender_name_val} <{sender}>"
    else:
        msg["From"] = sender
    msg["To"] = req.empfaenger_email
    msg["Subject"] = subject

    # CC/BCC (Request-Werte + Default aus Config)
    cc_list = []
    if req.cc:
        cc_list.extend([e.strip() for e in req.cc.split(",") if e.strip()])
    if cfg.get("default_cc"):
        cc_list.extend([e.strip() for e in cfg["default_cc"].split(",") if e.strip()])
    cc_list = list(set(cc_list))  # Duplikate entfernen

    bcc_list = []
    if req.bcc:
        bcc_list.extend([e.strip() for e in req.bcc.split(",") if e.strip()])
    if cfg.get("default_bcc"):
        bcc_list.extend([e.strip() for e in cfg["default_bcc"].split(",") if e.strip()])
    bcc_list = list(set(bcc_list))

    if cc_list:
        msg["Cc"] = ", ".join(cc_list)

    # Reply-To: Mitarbeiter-Email wenn vorhanden
    if worker_email:
        msg["Reply-To"] = worker_email

    msg.attach(MIMEText(body, "plain", "utf-8"))

    # Anhaenge: Fotos aus der DB
    anhang_namen = []
    if req.anhang_foto_ids:
        conn = get_db_connection()
        cursor = conn.cursor()
        for foto_id in req.anhang_foto_ids:
            cursor.execute("SELECT dateiname, dateipfad FROM fotos WHERE id = ?", (foto_id,))
            foto = cursor.fetchone()
            if foto:
                foto_path = os.path.join(UPLOAD_DIR, foto["dateipfad"])
                if os.path.exists(foto_path):
                    with open(foto_path, "rb") as f:
                        part = MIMEBase("application", "octet-stream")
                        part.set_payload(f.read())
                    encoders.encode_base64(part)
                    part.add_header("Content-Disposition", f"attachment; filename={foto['dateiname']}")
                    msg.attach(part)
                    anhang_namen.append(foto["dateiname"])
        conn.close()

    # Alle Empfaenger zusammen
    all_recipients = [req.empfaenger_email] + cc_list + bcc_list
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    # SMTP versenden oder Vorschau
    smtp_user = cfg.get("smtp_user", "")
    smtp_pass = cfg.get("smtp_pass", "")

    # Pruefen ob OAuth2 verfuegbar ist
    oauth = _get_oauth_config()
    use_oauth = oauth and oauth.get("access_token") and oauth.get("provider") == "microsoft"

    if use_oauth:
        # Microsoft OAuth2 XOAUTH2 Authentifizierung
        try:
            access_token, err = _get_fresh_access_token()
            if not access_token:
                raise Exception(f"OAuth-Token ungueltig: {err}")

            oauth_user = oauth.get("user_email") or smtp_user
            # XOAUTH2 auth string: base64("user=<email>\x01auth=Bearer <token>\x01\x01")
            auth_string = f"user={oauth_user}\x01auth=Bearer {access_token}\x01\x01"
            auth_bytes = base64.b64encode(auth_string.encode()).decode()

            with smtplib.SMTP(cfg["smtp_host"], cfg["smtp_port"], timeout=15) as server:
                server.ehlo()
                if cfg.get("smtp_tls"):
                    server.starttls()
                    server.ehlo()
                server.docmd("AUTH", f"XOAUTH2 {auth_bytes}")
                server.sendmail(sender, all_recipients, msg.as_string())

            _save_mail_historie(now, sender, req, subject, body, cc_list, bcc_list,
                               vorlage_name, anhang_namen, "gesendet (OAuth2)")

            return {"status": "sent", "message": f"Mail an {req.empfaenger_email} versendet (OAuth2)."}
        except Exception as e:
            _save_mail_historie(now, sender, req, subject, body, cc_list, bcc_list,
                               vorlage_name, anhang_namen, f"fehler (OAuth2): {str(e)}")
            raise HTTPException(status_code=500, detail=f"OAuth2 SMTP-Fehler: {str(e)}")

    elif smtp_user and smtp_pass:
        # Klassische Passwort-Authentifizierung
        try:
            with _get_smtp_connection(cfg["smtp_host"], cfg["smtp_port"], cfg.get("smtp_tls", True)) as server:
                server.login(smtp_user, smtp_pass)
                server.sendmail(sender, all_recipients, msg.as_string())

            # In Historie speichern
            _save_mail_historie(now, sender, req, subject, body, cc_list, bcc_list,
                               vorlage_name, anhang_namen, "gesendet")

            return {"status": "sent", "message": f"Mail an {req.empfaenger_email} versendet."}
        except Exception as e:
            _save_mail_historie(now, sender, req, subject, body, cc_list, bcc_list,
                               vorlage_name, anhang_namen, f"fehler: {str(e)}")
            raise HTTPException(status_code=500, detail=f"SMTP-Fehler: {str(e)}")
    else:
        mailto = (
            f"mailto:{req.empfaenger_email}"
            f"?subject={urllib.parse.quote(subject)}"
            f"&body={urllib.parse.quote(body)}"
        )
        if cc_list:
            mailto += f"&cc={urllib.parse.quote(','.join(cc_list))}"

        # In Historie als Vorschau speichern
        _save_mail_historie(now, sender, req, subject, body, cc_list, bcc_list,
                           vorlage_name, anhang_namen, "vorschau")

        return {
            "status": "preview",
            "message": "SMTP nicht konfiguriert. Mail-Vorschau erstellt.",
            "mailto": mailto,
            "email_body": body,
            "to": req.empfaenger_email,
            "cc": ", ".join(cc_list) if cc_list else "",
            "bcc": ", ".join(bcc_list) if bcc_list else "",
            "subject": subject,
            "anhaenge": anhang_namen
        }


def _save_mail_historie(datum, absender, req, subject, body, cc_list, bcc_list,
                        vorlage_name, anhang_namen, status):
    """Speichert eine gesendete Mail in der Historie."""
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO mail_historie
                    (datum, absender, empfaenger, cc, bcc, betreff, text_body,
                     vorlage_name, kunde_name, belegenheit, mitarbeiter,
                     arbeiten, status, anhaenge, liegenschaft_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (datum, absender, req.empfaenger_email,
                  ", ".join(cc_list), ", ".join(bcc_list),
                  subject, body, vorlage_name, req.kunde_name,
                  req.belegenheit, req.mitarbeiter,
                  ", ".join(req.arbeiten), status,
                  ", ".join(anhang_namen),
                  req.liegenschaft_id))
    except Exception:
        pass  # Historie-Fehler soll Mail-Versand nicht blockieren


# ─── HEALTHCHECK & SYSTEM-PRÜFUNG ─────────────────────────────────────────
from fastapi.responses import FileResponse, JSONResponse

@app.get("/api/healthcheck")
def healthcheck():
    """Umfassende Systemprüfung für Produktivbetrieb"""
    results = {
        "status": "ok",
        "timestamp": datetime.now().isoformat(),
        "checks": {}
    }
    all_ok = True

    # 1. Datenbank-Verbindung
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT 1")
        results["checks"]["database_connection"] = {"status": "ok"}
    except Exception as e:
        results["checks"]["database_connection"] = {"status": "error", "detail": str(e)}
        all_ok = False

    # 2. Alle erforderlichen Tabellen prüfen
    required_tables = [
        "kunden", "liegenschaften", "leistungen", "kontakte",
        "arbeitsprotokolle", "fotos", "mail_config", "mail_vorlagen",
        "mail_historie", "mitarbeiter_profile", "mail_oauth"
    ]
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        existing = {row["name"] for row in cursor.fetchall()}
        conn.close()
        missing = [t for t in required_tables if t not in existing]
        if missing:
            results["checks"]["tables"] = {"status": "warning", "missing": missing}
            all_ok = False
        else:
            results["checks"]["tables"] = {"status": "ok", "count": len(required_tables)}
    except Exception as e:
        results["checks"]["tables"] = {"status": "error", "detail": str(e)}
        all_ok = False

    # 3. Daten-Statistiken
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        stats = {}
        for table in ["kunden", "liegenschaften", "leistungen", "arbeitsprotokolle", "fotos", "kontakte", "mail_vorlagen", "mitarbeiter_profile", "mail_historie"]:
            try:
                cursor.execute(f"SELECT COUNT(*) as cnt FROM {table}")
                stats[table] = cursor.fetchone()["cnt"]
            except:
                stats[table] = -1
        conn.close()
        results["checks"]["data_stats"] = {"status": "ok", "counts": stats}
    except Exception as e:
        results["checks"]["data_stats"] = {"status": "error", "detail": str(e)}

    # 4. Mail-Konfiguration
    try:
        config = _get_smtp_config()
        if config and config.get("smtp_host"):
            results["checks"]["mail_config"] = {
                "status": "ok",
                "host": config["smtp_host"],
                "port": config.get("smtp_port"),
                "tls": bool(config.get("smtp_tls")),
                "has_password": bool(config.get("smtp_pass"))
            }
        else:
            results["checks"]["mail_config"] = {"status": "warning", "detail": "Kein SMTP-Server konfiguriert"}
    except Exception as e:
        results["checks"]["mail_config"] = {"status": "error", "detail": str(e)}

    # 5. OAuth-Status
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM mail_oauth WHERE id = 1")
        row = cursor.fetchone()
        conn.close()
        if row and row["access_token"]:
            results["checks"]["oauth"] = {"status": "ok", "provider": row["provider"], "email": row["email"]}
        else:
            results["checks"]["oauth"] = {"status": "info", "detail": "Kein OAuth konfiguriert"}
    except:
        results["checks"]["oauth"] = {"status": "info", "detail": "OAuth-Tabelle nicht verfügbar"}

    # 6. Upload-Verzeichnis
    if os.path.isdir(UPLOAD_DIR):
        photo_count = len([f for f in os.listdir(UPLOAD_DIR) if os.path.isfile(os.path.join(UPLOAD_DIR, f))])
        results["checks"]["upload_dir"] = {"status": "ok", "path": UPLOAD_DIR, "photo_count": photo_count}
    else:
        results["checks"]["upload_dir"] = {"status": "error", "detail": f"Upload-Verzeichnis fehlt: {UPLOAD_DIR}"}
        all_ok = False

    # 7. Vorlagen vorhanden
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) as cnt FROM mail_vorlagen")
        cnt = cursor.fetchone()["cnt"]
        cursor.execute("SELECT COUNT(*) as cnt FROM mail_vorlagen WHERE ist_standard = 1")
        std = cursor.fetchone()["cnt"]
        conn.close()
        results["checks"]["mail_vorlagen"] = {"status": "ok" if cnt > 0 else "warning", "total": cnt, "standard": std}
    except:
        results["checks"]["mail_vorlagen"] = {"status": "error", "detail": "Vorlagen-Tabelle nicht lesbar"}

    # 8. Mitarbeiter vorhanden
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) as cnt FROM mitarbeiter_profile WHERE ist_aktiv = 1")
        cnt = cursor.fetchone()["cnt"]
        conn.close()
        results["checks"]["mitarbeiter"] = {"status": "ok" if cnt > 0 else "warning", "active_count": cnt}
    except:
        results["checks"]["mitarbeiter"] = {"status": "error", "detail": "Mitarbeiter-Tabelle nicht lesbar"}

    # Gesamtstatus
    results["status"] = "ok" if all_ok else "degraded"
    results["production_ready"] = all_ok

    status_code = 200 if all_ok else 503
    return JSONResponse(content=results, status_code=status_code)


# Serve uploaded files - must be AFTER all API routes

@app.get("/uploads/fotos/{filename}")
def serve_photo(filename: str):
    safe_name = _safe_filename(filename)
    file_path = os.path.realpath(os.path.join(UPLOAD_DIR, safe_name))
    if not file_path.startswith(os.path.realpath(UPLOAD_DIR)):
        raise HTTPException(status_code=400, detail="Ungueltiger Pfad")
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="Foto nicht gefunden")
    return FileResponse(file_path)


# ════════════════════════════════════════════════════════════════════════════════
# BACKUP SYSTEM
# ════════════════════════════════════════════════════════════════════════════════

import sys
_project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from backend.backup import (
    create_backup, restore_backup, list_backups,
    cleanup_old_backups, verify_backup, get_db_stats
)


@app.get("/api/backup/list")
def api_backup_list():
    """Alle vorhandenen Backups auflisten."""
    return list_backups()


@app.post("/api/backup/create")
def api_backup_create(include_photos: bool = True, note: str = ""):
    """Neues Backup erstellen (Hot-Backup, waehrend System laeuft)."""
    try:
        result = create_backup(include_photos=include_photos, note=note)
        # Alte Backups aufraumen
        cleanup_old_backups(max_keep=30)
        return {"status": "success", "backup": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Backup fehlgeschlagen: {str(e)}")


@app.post("/api/backup/restore/{filename}")
def api_backup_restore(filename: str):
    """Backup wiederherstellen. ACHTUNG: Ueberschreibt aktuelle Daten!"""
    safe_name = _safe_filename(filename)
    try:
        result = restore_backup(safe_name)
        return {"status": "success", "restore": result}
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Restore fehlgeschlagen: {str(e)}")


@app.get("/api/backup/verify/{filename}")
def api_backup_verify(filename: str):
    """Backup-Integritaet pruefen ohne wiederherzustellen."""
    safe_name = _safe_filename(filename)
    try:
        result = verify_backup(safe_name)
        return result
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.delete("/api/backup/{filename}")
def api_backup_delete(filename: str):
    """Ein einzelnes Backup loeschen."""
    safe_name = _safe_filename(filename)
    backup_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "backups")
    filepath = os.path.realpath(os.path.join(backup_dir, safe_name))
    if not filepath.startswith(os.path.realpath(backup_dir)):
        raise HTTPException(status_code=400, detail="Ungueltiger Pfad")
    if not os.path.exists(filepath):
        raise HTTPException(status_code=404, detail="Backup nicht gefunden")
    os.remove(filepath)
    return {"status": "deleted", "filename": safe_name}


@app.get("/api/backup/db-stats")
def api_db_stats():
    """Aktuelle Datenbank-Statistiken abrufen."""
    return get_db_stats()


# ════════════════════════════════════════════════════════════════════════════════
# RAW TABLE API (für Dashboard Datenbank-Editor)
# ════════════════════════════════════════════════════════════════════════════════

ALLOWED_TABLES = {
    "kunden", "liegenschaften", "leistungen", "kontakte",
    "arbeitsprotokolle", "fotos", "mail_config", "mail_vorlagen",
    "mail_historie", "mitarbeiter_profile", "mail_oauth"
}

@app.get("/api/raw_table/{table}")
def get_raw_table(table: str):
    if table not in ALLOWED_TABLES:
        raise HTTPException(status_code=400, detail=f"Tabelle '{table}' nicht erlaubt")
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(f"PRAGMA table_info({table})")
        columns = [{"name": row["name"], "type": row["type"], "notnull": row["notnull"], "pk": row["pk"]} for row in cursor.fetchall()]
        cursor.execute(f"SELECT * FROM {table} ORDER BY id DESC LIMIT 500")
        rows = [dict(row) for row in cursor.fetchall()]
    return {"table": table, "columns": columns, "rows": rows, "count": len(rows)}

@app.put("/api/raw_table/{table}/{row_id}")
def update_raw_row(table: str, row_id: int, data: dict = Body(...)):
    if table not in ALLOWED_TABLES:
        raise HTTPException(status_code=400, detail=f"Tabelle '{table}' nicht erlaubt")
    with get_db() as conn:
        cursor = conn.cursor()
        # Get valid columns
        cursor.execute(f"PRAGMA table_info({table})")
        valid_cols = {row["name"] for row in cursor.fetchall()}
        # Filter to valid columns only, exclude id
        updates = {k: v for k, v in data.items() if k in valid_cols and k != "id"}
        if not updates:
            raise HTTPException(status_code=400, detail="Keine gültigen Felder zum Aktualisieren")
        set_clause = ", ".join(f"{col} = ?" for col in updates.keys())
        values = list(updates.values()) + [row_id]
        cursor.execute(f"UPDATE {table} SET {set_clause} WHERE id = ?", values)
        conn.commit()
    return {"ok": True, "updated": row_id}

@app.delete("/api/raw_table/{table}/{row_id}")
def delete_raw_row(table: str, row_id: int):
    if table not in ALLOWED_TABLES:
        raise HTTPException(status_code=400, detail=f"Tabelle '{table}' nicht erlaubt")
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(f"DELETE FROM {table} WHERE id = ?", (row_id,))
        conn.commit()
    return {"ok": True, "deleted": row_id}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host="0.0.0.0", port=8510)
