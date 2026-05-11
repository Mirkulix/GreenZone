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
from datetime import datetime, timedelta
import json
import msal
import base64
import secrets
import hashlib
import bcrypt
import jwt
import pyotp
from cryptography.fernet import Fernet
from contextlib import contextmanager
import urllib.request
import urllib.parse
import urllib.error
import time
import threading
import logging
import html as html_module
from collections import deque

# ─── Monitoring: Request-Log & Metriken ───────────────────────────────────────
_monitor_lock = threading.Lock()
_request_log = deque(maxlen=500)        # letzte 500 Requests
_error_log = deque(maxlen=200)          # letzte 200 Fehler
_start_time = time.time()
_request_counts = {"total": 0, "errors": 0, "by_method": {}, "by_status": {}, "by_path": {}}

from logging.handlers import RotatingFileHandler

logger = logging.getLogger("greenzone")
logger.setLevel(logging.INFO)
_log_format = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")

# Console-Handler (stdout)
_console_handler = logging.StreamHandler()
_console_handler.setFormatter(_log_format)
logger.addHandler(_console_handler)

# File-Handler mit Rotation (max 5 MB, 5 Dateien behalten)
_log_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "logs")
os.makedirs(_log_dir, exist_ok=True)
_file_handler = RotatingFileHandler(
    os.path.join(_log_dir, "greenzone.log"),
    maxBytes=5 * 1024 * 1024,  # 5 MB
    backupCount=5,
    encoding="utf-8"
)
_file_handler.setFormatter(_log_format)
logger.addHandler(_file_handler)

# ─── Security: Allowed upload extensions and max size ─────────────────────────
ALLOWED_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp', '.tiff'}
MAX_UPLOAD_SIZE = 20 * 1024 * 1024  # 20 MB

# Magic bytes for image validation
_IMAGE_MAGIC = {
    '.jpg':  [b'\xff\xd8\xff'],
    '.jpeg': [b'\xff\xd8\xff'],
    '.png':  [b'\x89PNG\r\n\x1a\n'],
    '.gif':  [b'GIF87a', b'GIF89a'],
    '.webp': [b'RIFF'],
    '.bmp':  [b'BM'],
    '.tiff': [b'II\x2a\x00', b'MM\x00\x2a'],
}

import re
_SAFE_IDENTIFIER_RE = re.compile(r'^[a-zA-Z_][a-zA-Z0-9_]*$')


def _validate_sql_identifier(name: str, context: str = "Bezeichner") -> str:
    """Validiert dass ein SQL-Bezeichner (Tabelle/Spalte) sicher ist."""
    if not name or not _SAFE_IDENTIFIER_RE.match(name) or len(name) > 64:
        raise HTTPException(status_code=400, detail=f"Ungültiger {context}: {name!r}")
    return name


def _validate_table_name(table: str, allowed: set) -> str:
    """Validiert Tabellennamen gegen eine Whitelist."""
    if table not in allowed:
        raise HTTPException(status_code=400, detail=f"Tabelle '{table}' nicht erlaubt")
    _validate_sql_identifier(table, "Tabellenname")
    return table


def _validate_column_names(columns: list, valid_cols: set) -> list:
    """Validiert Spaltennamen gegen gültige DB-Spalten."""
    for col in columns:
        _validate_sql_identifier(col, "Spaltenname")
        if col not in valid_cols:
            raise HTTPException(status_code=400, detail=f"Ungültige Spalte: {col}")
    return columns

# ─── Konfiguration aus .env laden ────────────────────────────────────────────
_env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
_env_vars = {}
if os.path.exists(_env_path):
    with open(_env_path, 'r') as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, val = line.split("=", 1)
                _env_vars[key.strip()] = val.strip()

API_KEY = _env_vars.get("API_KEY")
JWT_SECRET = _env_vars.get("JWT_SECRET")
SUPERUSER_USERNAME = _env_vars.get("SUPERUSER_USERNAME", "admin")
_superuser_pw = _env_vars.get("SUPERUSER_PASSWORD")
ALLOWED_ORIGINS_ENV = _env_vars.get("ALLOWED_ORIGINS", "")

if not API_KEY:
    raise RuntimeError("FEHLER: API_KEY nicht in .env konfiguriert! Server kann nicht starten.")
if not JWT_SECRET:
    raise RuntimeError("FEHLER: JWT_SECRET nicht in .env konfiguriert! Server kann nicht starten.")
if not _superuser_pw:
    raise RuntimeError("FEHLER: SUPERUSER_PASSWORD nicht in .env konfiguriert! Server kann nicht starten.")

SUPERUSER_PASSWORD_BCRYPT = bcrypt.hashpw(_superuser_pw.encode(), bcrypt.gensalt()).decode()
del _superuser_pw  # Passwort sofort aus dem Speicher entfernen
JWT_ALGORITHM = "HS256"
JWT_EXPIRY_HOURS = 4  # Reduziert von 24h auf 4h für bessere Sicherheit


def _hash_password(password: str) -> str:
    """Passwort mit bcrypt hashen."""
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def _verify_password(password: str, hashed: str) -> bool:
    """Passwort gegen bcrypt-Hash prüfen. Unterstützt auch alte SHA256-Hashes für Migration."""
    if hashed.startswith("$2b$") or hashed.startswith("$2a$"):
        return bcrypt.checkpw(password.encode(), hashed.encode())
    # Fallback: alter SHA256-Hash (Migration)
    return hashlib.sha256(password.encode()).hexdigest() == hashed

# ─── Token-Verschlüsselung (Fernet) ──────────────────────────────────────────
_ENCRYPT_KEY = _env_vars.get("ENCRYPT_KEY", "")
if not _ENCRYPT_KEY:
    # Beim ersten Start automatisch generieren und in .env speichern
    _ENCRYPT_KEY = Fernet.generate_key().decode()
    with open(_env_path, 'a') as f:
        f.write(f"\n# Verschlüsselungsschlüssel für OAuth-Tokens\nENCRYPT_KEY={_ENCRYPT_KEY}\n")
    logger.info("ENCRYPT_KEY generiert und in .env gespeichert")

_fernet = Fernet(_ENCRYPT_KEY.encode() if isinstance(_ENCRYPT_KEY, str) else _ENCRYPT_KEY)


def _encrypt(plaintext: str) -> str:
    """Verschlüsselt einen String mit Fernet (AES-128-CBC)."""
    if not plaintext:
        return ""
    return _fernet.encrypt(plaintext.encode()).decode()


def _decrypt(ciphertext: str) -> str:
    """Entschlüsselt einen Fernet-verschlüsselten String."""
    if not ciphertext:
        return ""
    try:
        return _fernet.decrypt(ciphertext.encode()).decode()
    except Exception:
        # Fallback: wenn der Wert noch nicht verschlüsselt ist (Migration)
        return ciphertext


# ─── Rate-Limiting ──────────────────────────────────────────────────────────
_rate_limit_lock = threading.Lock()
_login_attempts = {}  # IP -> [(timestamp, ...)]
RATE_LIMIT_WINDOW = 300   # 5 Minuten
RATE_LIMIT_MAX = 10       # max 10 Login-Versuche pro Fenster

# Globales API-Rate-Limiting
_global_rate_lock = threading.Lock()
_global_requests = {}  # IP -> [timestamps]
GLOBAL_RATE_WINDOW = 60    # 1 Minute
GLOBAL_RATE_MAX = 200      # max 200 Requests pro Minute pro IP
# Spezielle Limits für ressourcenintensive Endpoints
_STRICT_RATE_PATHS = {"/api/send_mail", "/api/backup/create", "/api/backup/restore"}
STRICT_RATE_MAX = 10       # max 10 pro Minute für diese Endpoints


def _check_global_rate_limit(client_ip: str, path: str) -> bool:
    """Globales Rate-Limiting. Gibt True zurück wenn blockiert."""
    now = time.time()
    max_req = STRICT_RATE_MAX if path in _STRICT_RATE_PATHS else GLOBAL_RATE_MAX
    key = f"{client_ip}:{path}" if path in _STRICT_RATE_PATHS else client_ip
    with _global_rate_lock:
        timestamps = _global_requests.get(key, [])
        timestamps = [t for t in timestamps if now - t < GLOBAL_RATE_WINDOW]
        _global_requests[key] = timestamps
        if len(timestamps) >= max_req:
            return True
        timestamps.append(now)
        _global_requests[key] = timestamps
        return False

# Endpoints die KEINEN API-Key brauchen (Healthcheck, Docs, Static Files)
PUBLIC_PATHS = {"/api/healthcheck", "/docs", "/openapi.json", "/redoc", "/api/auth/login", "/api/auth/token-login", "/api/auth/2fa/status"}
PUBLIC_PREFIXES = ("/uploads/",)

app = FastAPI(title="Hohenberg Pflegemanager API")


# ─── Rate-Limiting Hilfsfunktion ─────────────────────────────────────────────
def _check_rate_limit(client_ip: str) -> bool:
    """Prüft ob eine IP zu viele Login-Versuche hat. Gibt True zurück wenn blockiert."""
    now = time.time()
    with _rate_limit_lock:
        attempts = _login_attempts.get(client_ip, [])
        # Alte Einträge entfernen
        attempts = [t for t in attempts if now - t < RATE_LIMIT_WINDOW]
        _login_attempts[client_ip] = attempts
        if len(attempts) >= RATE_LIMIT_MAX:
            return True
        return False

def _record_login_attempt(client_ip: str):
    """Zeichnet einen Login-Versuch auf."""
    with _rate_limit_lock:
        if client_ip not in _login_attempts:
            _login_attempts[client_ip] = []
        _login_attempts[client_ip].append(time.time())

# ─── Account-Lockout (DB-basiert) ─────────────────────────────────────────────
ACCOUNT_LOCKOUT_THRESHOLD = 5    # Nach 5 Fehlversuchen sperren
ACCOUNT_LOCKOUT_DURATION = 900   # 15 Minuten Sperre


def _check_account_lockout(username: str) -> bool:
    """Prüft ob ein Account gesperrt ist (DB-basiert, überlebt Neustarts)."""
    try:
        with get_db() as conn:
            row = conn.execute("SELECT fail_count, locked_until FROM account_lockout WHERE username = ?", (username,)).fetchone()
            if not row:
                return False
            locked_until = row["locked_until"]
            if locked_until:
                locked_ts = datetime.fromisoformat(locked_until).timestamp()
                if time.time() < locked_ts:
                    return True
                # Lockout abgelaufen — zurücksetzen
                conn.execute("UPDATE account_lockout SET fail_count = 0, locked_until = '' WHERE username = ?", (username,))
            return False
    except Exception:
        return False


def _record_failed_login(username: str):
    """Zeichnet einen fehlgeschlagenen Login auf und sperrt ggf. den Account (DB-basiert)."""
    try:
        with get_db() as conn:
            row = conn.execute("SELECT fail_count FROM account_lockout WHERE username = ?", (username,)).fetchone()
            if row:
                new_count = row["fail_count"] + 1
                if new_count >= ACCOUNT_LOCKOUT_THRESHOLD:
                    locked_until = datetime.fromtimestamp(time.time() + ACCOUNT_LOCKOUT_DURATION).isoformat()
                    conn.execute("UPDATE account_lockout SET fail_count = ?, locked_until = ? WHERE username = ?",
                                 (new_count, locked_until, username))
                    logger.warning(f"Account '{username}' für {ACCOUNT_LOCKOUT_DURATION}s gesperrt nach {ACCOUNT_LOCKOUT_THRESHOLD} Fehlversuchen")
                else:
                    conn.execute("UPDATE account_lockout SET fail_count = ? WHERE username = ?", (new_count, username))
            else:
                conn.execute("INSERT INTO account_lockout (username, fail_count, locked_until) VALUES (?, 1, '')", (username,))
    except Exception as e:
        logger.error(f"Account-Lockout DB-Fehler: {e}")


def _reset_failed_logins(username: str):
    """Setzt den Fehlversuch-Zähler nach erfolgreichem Login zurück (DB-basiert)."""
    try:
        with get_db() as conn:
            conn.execute("DELETE FROM account_lockout WHERE username = ?", (username,))
    except Exception:
        pass


# ─── API-Key Middleware ──────────────────────────────────────────────────────
class ApiKeyMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):

        path = request.url.path

        # OPTIONS (CORS Preflight) immer durchlassen
        if request.method == "OPTIONS":
            return await call_next(request)

        # Globales Rate-Limiting für ALLE Endpoints (auch öffentliche)
        client_ip = request.headers.get("X-Real-IP", request.client.host if request.client else "unknown")
        if path.startswith("/api/") and _check_global_rate_limit(client_ip, path):
            logger.warning(f"Global rate-limit erreicht für {client_ip} auf {path}")
            return JSONResponse(
                status_code=429,
                content={"detail": "Zu viele Anfragen. Bitte warten Sie einen Moment."}
            )

        # Öffentliche Endpoints durchlassen (nach Rate-Limiting!)
        if path in PUBLIC_PATHS:
            return await call_next(request)
        for prefix in PUBLIC_PREFIXES:
            if path.startswith(prefix):
                return await call_next(request)

        # API-Key prüfen — alternativ reicht ein gültiger Auth-Token
        key = request.headers.get("X-API-Key", "")
        has_mobile_token = bool(request.headers.get("X-Mobile-Token", ""))
        has_jwt = request.headers.get("Authorization", "").startswith("Bearer ")

        if key != API_KEY and not has_mobile_token and not has_jwt:
            return JSONResponse(
                status_code=401,
                content={"detail": "Authentifizierung erforderlich"},
                headers={"WWW-Authenticate": "ApiKey"}
            )

        return await call_next(request)


# ─── Monitoring Middleware ────────────────────────────────────────────────────
class MonitoringMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        start = time.time()
        client_ip = request.headers.get("X-Real-IP", request.client.host if request.client else "unknown")
        method = request.method
        path = request.url.path

        try:
            response = await call_next(request)
            status = response.status_code
        except Exception as exc:
            status = 500
            duration_ms = round((time.time() - start) * 1000, 1)
            entry = {
                "ts": datetime.now().isoformat(),
                "method": method, "path": path, "status": status,
                "duration_ms": duration_ms, "ip": client_ip,
                "error": str(exc)
            }
            with _monitor_lock:
                _error_log.append(entry)
                _request_counts["total"] += 1
                _request_counts["errors"] += 1
            raise

        duration_ms = round((time.time() - start) * 1000, 1)
        entry = {
            "ts": datetime.now().isoformat(),
            "method": method, "path": path, "status": status,
            "duration_ms": duration_ms, "ip": client_ip
        }

        # Monitoring-Requests nicht ins eigene Monitoring aufnehmen (sonst Endlosschleife)
        if not path.startswith("/api/monitoring/"):
            with _monitor_lock:
                _request_log.append(entry)
                _request_counts["total"] += 1
                _request_counts["by_method"][method] = _request_counts["by_method"].get(method, 0) + 1
                _request_counts["by_status"][str(status)] = _request_counts["by_status"].get(str(status), 0) + 1
                # Pfad-Statistik (nur /api/ Pfade, max 100 verschiedene)
                if path.startswith("/api/") and len(_request_counts["by_path"]) < 100:
                    _request_counts["by_path"][path] = _request_counts["by_path"].get(path, 0) + 1
                elif path in _request_counts["by_path"]:
                    _request_counts["by_path"][path] += 1
                if status >= 400:
                    _request_counts["errors"] += 1
                    entry_err = {**entry}
                    _error_log.append(entry_err)

        if status >= 400:
            logger.warning(f"{method} {path} → {status} ({duration_ms}ms) [{client_ip}]")
        elif duration_ms > 1000:
            logger.info(f"{method} {path} → {status} ({duration_ms}ms) SLOW [{client_ip}]")

        return response


# ─── Security-Headers Middleware ────────────────────────────────────────────
class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=(self)"
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self'; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com https://cdn.jsdelivr.net; "
            "img-src 'self' data: blob: https://*.tile.openstreetmap.org https://unpkg.com; "
            "font-src 'self' https://fonts.gstatic.com https://cdn.jsdelivr.net; "
            "connect-src 'self' https://*.tile.openstreetmap.org; "
            "frame-ancestors 'none'"
        )
        return response

# CORS muss VOR ApiKey-Middleware registriert werden (Starlette Middleware-Reihenfolge)
# CORS: Origins aus .env laden, Fallback auf localhost für Entwicklung
CORS_ORIGINS = [o.strip() for o in ALLOWED_ORIGINS_ENV.split(",") if o.strip()] if ALLOWED_ORIGINS_ENV else [
    "http://localhost:5173",
    "http://localhost:5174",
]

app.add_middleware(MonitoringMiddleware)
app.add_middleware(ApiKeyMiddleware)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "X-API-Key", "X-Mobile-Token"],
)


# ─── CSRF-Schutz: Origin-Validierung für state-ändernde Requests ────────────
class CsrfMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if request.method in ("POST", "PUT", "DELETE"):
            origin = request.headers.get("Origin", "")
            referer = request.headers.get("Referer", "")
            # Origin oder Referer muss von einer erlaubten Domain kommen
            if origin:
                if not any(origin == allowed for allowed in CORS_ORIGINS):
                    logger.warning(f"CSRF-Block: Origin '{origin}' nicht erlaubt")
                    return JSONResponse(status_code=403, content={"detail": "Origin nicht erlaubt"})
            elif referer:
                if not any(referer.startswith(allowed) for allowed in CORS_ORIGINS):
                    logger.warning(f"CSRF-Block: Referer '{referer}' nicht erlaubt")
                    return JSONResponse(status_code=403, content={"detail": "Referer nicht erlaubt"})
            # Kein Origin/Referer: Erlauben (Server-zu-Server, curl, mobile Apps)
        return await call_next(request)


app.add_middleware(CsrfMiddleware)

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


def _validate_upload(file: UploadFile, content: bytes = None):
    """Validate upload file extension and optionally magic bytes."""
    ext = os.path.splitext(file.filename or '')[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Dateityp '{ext}' nicht erlaubt. Erlaubt: {', '.join(ALLOWED_EXTENSIONS)}"
        )
    # Magic-Bytes prüfen wenn Content vorhanden
    if content and ext in _IMAGE_MAGIC:
        valid = False
        for magic in _IMAGE_MAGIC[ext]:
            if content[:len(magic)] == magic:
                valid = True
                break
        if not valid:
            raise HTTPException(
                status_code=400,
                detail=f"Dateiinhalt stimmt nicht mit Dateityp '{ext}' überein"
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


# ─── mobile_tokens Tabelle anlegen ────────────────────────────────────────────
with get_db() as _conn:
    _conn.execute("""
        CREATE TABLE IF NOT EXISTS mobile_tokens (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            token TEXT UNIQUE NOT NULL,
            mitarbeiter_id INTEGER NOT NULL,
            mitarbeiter_name TEXT NOT NULL,
            created_at TEXT NOT NULL,
            is_active INTEGER DEFAULT 1,
            token_type TEXT DEFAULT 'mobile'
        )
    """)
    # Migration: Spalte token_type hinzufügen falls sie fehlt
    cols = [r[1] for r in _conn.execute("PRAGMA table_info(mobile_tokens)").fetchall()]
    if "token_type" not in cols:
        _conn.execute("ALTER TABLE mobile_tokens ADD COLUMN token_type TEXT DEFAULT 'mobile'")
    if "last_used" not in cols:
        _conn.execute("ALTER TABLE mobile_tokens ADD COLUMN last_used TEXT")

    # Dashboard-Benutzer Tabelle
    _conn.execute("""
        CREATE TABLE IF NOT EXISTS dashboard_users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            display_name TEXT DEFAULT '',
            totp_secret TEXT,
            is_active INTEGER DEFAULT 1,
            created_at TEXT NOT NULL,
            last_login TEXT
        )
    """)
    # Initialen Admin-User aus .env anlegen falls noch keiner existiert
    _existing = _conn.execute("SELECT COUNT(*) FROM dashboard_users").fetchone()[0]
    if _existing == 0:
        _conn.execute(
            "INSERT INTO dashboard_users (username, password_hash, display_name, is_active, created_at) VALUES (?, ?, ?, 1, ?)",
            (SUPERUSER_USERNAME, SUPERUSER_PASSWORD_BCRYPT, "Administrator", datetime.now().isoformat())
        )

    # Map-Annotationen Tabelle
    _conn.execute("""
        CREATE TABLE IF NOT EXISTS map_annotations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            liegenschaft_id INTEGER NOT NULL,
            geojson TEXT NOT NULL,
            label TEXT DEFAULT '',
            annotation_type TEXT NOT NULL,
            style_json TEXT DEFAULT '{}',
            created_at TEXT DEFAULT (datetime('now')),
            updated_at TEXT DEFAULT (datetime('now')),
            FOREIGN KEY (liegenschaft_id) REFERENCES liegenschaften(id) ON DELETE CASCADE
        )
    """)
    _conn.execute("CREATE INDEX IF NOT EXISTS idx_map_annotations_lieg ON map_annotations(liegenschaft_id)")

    # Audit-Log Tabelle
    _conn.execute("""
        CREATE TABLE IF NOT EXISTS audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT DEFAULT (datetime('now')),
            user TEXT NOT NULL,
            action TEXT NOT NULL,
            target TEXT NOT NULL,
            target_id TEXT,
            details TEXT DEFAULT '',
            ip TEXT DEFAULT ''
        )
    """)
    _conn.execute("CREATE INDEX IF NOT EXISTS idx_audit_ts ON audit_log(timestamp)")

    _conn.execute("""
        CREATE TABLE IF NOT EXISTS account_lockout (
            username TEXT PRIMARY KEY,
            fail_count INTEGER DEFAULT 0,
            locked_until TEXT DEFAULT ''
        )
    """)


def _audit_log(user: str, action: str, target: str, target_id=None, details="", ip=""):
    """Schreibt einen Eintrag ins Audit-Log."""
    try:
        with get_db() as conn:
            conn.execute(
                "INSERT INTO audit_log (user, action, target, target_id, details, ip) VALUES (?, ?, ?, ?, ?, ?)",
                (user, action, target, str(target_id) if target_id else "", details[:500], ip)
            )
    except Exception:
        pass  # Audit-Log darf nie den Hauptprozess blockieren


def _audit_from_request(request: Request, action: str, target: str, target_id=None, details=""):
    """Audit-Log mit User aus JWT und IP aus Request."""
    try:
        payload = verify_dashboard_jwt(request)
        user = payload.get("sub", "unknown")
    except Exception:
        user = "unknown"
    ip = request.headers.get("X-Real-IP", request.client.host if request.client else "")
    _audit_log(user, action, target, target_id, details, ip)


# ─── Mobile Token Helper ─────────────────────────────────────────────────────
def verify_mobile_token(request: Request) -> dict:
    """Prüft den X-Mobile-Token Header gegen die mobile_tokens-Tabelle.
    Erlaubt alternativ auch Dashboard-JWT (Bearer Token) für Dashboard-Zugriff."""
    # Zuerst: Dashboard-JWT akzeptieren (Dashboard greift auch auf diese Endpoints zu)
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        try:
            payload = jwt.decode(auth[7:], JWT_SECRET, algorithms=[JWT_ALGORITHM])
            return {"source": "dashboard", "username": payload["sub"]}
        except (jwt.ExpiredSignatureError, jwt.InvalidTokenError):
            pass  # Fallthrough zu Mobile-Token-Prüfung

    # Mobile-Token prüfen
    token = request.headers.get("X-Mobile-Token", "")
    if not token:
        raise HTTPException(status_code=401, detail="Authentifizierung erforderlich (Mobile-Token oder JWT)")

    with get_db() as conn:
        row = conn.execute(
            "SELECT mitarbeiter_id, mitarbeiter_name, token_type FROM mobile_tokens WHERE token = ? AND is_active = 1",
            (token,)
        ).fetchone()
    if not row:
        raise HTTPException(status_code=401, detail="Ungültiger oder deaktivierter Mobile-Token")

    # last_used aktualisieren
    try:
        with get_db() as conn:
            conn.execute("UPDATE mobile_tokens SET last_used = ? WHERE token = ?", (datetime.now().isoformat(), token))
    except Exception:
        pass

    return {"source": "mobile", "mitarbeiter_name": row["mitarbeiter_name"], "mitarbeiter_id": row["mitarbeiter_id"]}


# ─── Passwort-Validierung ────────────────────────────────────────────────────
def _validate_password_strength(password: str):
    """Prüft Passwort auf Mindestanforderungen: 12+ Zeichen, Groß-/Kleinbuchstaben, Zahl, Sonderzeichen."""
    if len(password) < 12:
        raise HTTPException(status_code=400, detail="Passwort muss mindestens 12 Zeichen haben.")
    if not any(c.isupper() for c in password):
        raise HTTPException(status_code=400, detail="Passwort muss mindestens einen Großbuchstaben enthalten.")
    if not any(c.islower() for c in password):
        raise HTTPException(status_code=400, detail="Passwort muss mindestens einen Kleinbuchstaben enthalten.")
    if not any(c.isdigit() for c in password):
        raise HTTPException(status_code=400, detail="Passwort muss mindestens eine Zahl enthalten.")
    if not any(not c.isalnum() for c in password):
        raise HTTPException(status_code=400, detail="Passwort muss mindestens ein Sonderzeichen enthalten.")


# ─── JWT Helper ──────────────────────────────────────────────────────────────
def verify_dashboard_jwt(request: Request) -> dict:
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Nicht autorisiert")
    token = auth[7:]
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token abgelaufen")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Ungültiges Token")


# ─── Auth Endpoints (Multi-User + 2FA) ──────────────────────────────────────
def _get_dashboard_user(username):
    """Holt einen Dashboard-User aus der DB."""
    with get_db() as conn:
        row = conn.execute("SELECT * FROM dashboard_users WHERE username = ? AND is_active = 1", (username,)).fetchone()
        return dict(row) if row else None


class LoginRequest(BaseModel):
    username: str
    password: str
    totp_code: str = ""


@app.post("/api/auth/login")
def auth_login(body: LoginRequest, request: Request):
    client_ip = request.headers.get("X-Real-IP", request.client.host if request.client else "unknown")

    if _check_rate_limit(client_ip):
        logger.warning(f"Rate-Limit erreicht für {client_ip}")
        raise HTTPException(status_code=429, detail="Zu viele Login-Versuche. Bitte warten Sie 5 Minuten.")

    _record_login_attempt(client_ip)

    # Account-Lockout prüfen
    if _check_account_lockout(body.username):
        logger.warning(f"Login-Versuch für gesperrten Account '{body.username}' von {client_ip}")
        raise HTTPException(status_code=423, detail="Account vorübergehend gesperrt. Bitte warten Sie 15 Minuten.")

    # User in DB suchen
    user = _get_dashboard_user(body.username)
    if not user:
        _record_failed_login(body.username)
        logger.warning(f"Fehlgeschlagener Login für unbekannten User '{body.username}' von {client_ip}")
        raise HTTPException(status_code=401, detail="Ungültige Anmeldedaten")

    if not _verify_password(body.password, user["password_hash"]):
        _record_failed_login(body.username)
        logger.warning(f"Fehlgeschlagener Login für User '{body.username}' von {client_ip}")
        raise HTTPException(status_code=401, detail="Ungültige Anmeldedaten")

    # Alten SHA256-Hash automatisch auf bcrypt migrieren
    if not user["password_hash"].startswith("$2b$"):
        new_hash = _hash_password(body.password)
        with get_db() as conn:
            conn.execute("UPDATE dashboard_users SET password_hash = ? WHERE id = ?", (new_hash, user["id"]))
        logger.info(f"Passwort-Hash für '{body.username}' auf bcrypt migriert")

    # 2FA prüfen wenn für diesen User aktiviert
    if user.get("totp_secret"):
        if not body.totp_code:
            return {"requires_2fa": True, "message": "2FA-Code erforderlich"}
        totp = pyotp.TOTP(user["totp_secret"])
        if not totp.verify(body.totp_code, valid_window=1):
            _record_failed_login(body.username)
            logger.warning(f"Fehlgeschlagener 2FA-Code für '{body.username}' von {client_ip}")
            raise HTTPException(status_code=401, detail="Ungültiger 2FA-Code")

    # Erfolgreicher Login: Fehlversuch-Zähler zurücksetzen
    _reset_failed_logins(body.username)

    # Last login aktualisieren
    with get_db() as conn:
        conn.execute("UPDATE dashboard_users SET last_login = ? WHERE id = ?",
                      (datetime.now().isoformat(), user["id"]))

    payload = {
        "sub": user["username"],
        "user_id": user["id"],
        "role": "superuser",
        "exp": datetime.utcnow() + timedelta(hours=JWT_EXPIRY_HOURS),
    }
    token = jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)
    logger.info(f"Erfolgreicher Login für '{user['username']}' von {client_ip}")
    _audit_log(user["username"], "login", "dashboard", ip=client_ip)
    return {"token": token, "username": user["username"], "display_name": user.get("display_name", "")}


@app.get("/api/auth/2fa/status")
def get_2fa_status(username: str = "", request: Request = None):
    """Gibt zurück ob 2FA für einen User aktiviert ist.
    Gibt bei unbekannten Usern ebenfalls enabled=False zurück,
    um User-Enumeration zu verhindern."""
    if not username:
        return {"enabled": False}
    # Rate-Limiting auf diesen Endpoint (verhindert Brute-Force User-Enumeration)
    if request:
        client_ip = request.headers.get("X-Real-IP", request.client.host if request.client else "unknown")
        if _check_global_rate_limit(client_ip, "/api/auth/2fa/status", max_req=20):
            raise HTTPException(status_code=429, detail="Zu viele Anfragen")
    user = _get_dashboard_user(username)
    # Immer gleiche Antwortzeit — verhindert Timing-basierte User-Enumeration
    return {"enabled": bool(user and user.get("totp_secret"))}


@app.post("/api/auth/2fa/setup")
def setup_2fa(request: Request):
    """Generiert ein neues TOTP-Secret für den eingeloggten User."""
    payload = verify_dashboard_jwt(request)
    username = payload["sub"]
    user = _get_dashboard_user(username)
    if not user:
        raise HTTPException(status_code=404, detail="User nicht gefunden")
    if user.get("totp_secret"):
        raise HTTPException(status_code=400, detail="2FA ist bereits aktiviert. Bitte zuerst deaktivieren.")

    secret = pyotp.random_base32()
    totp = pyotp.TOTP(secret)
    display = user.get("display_name") or username
    provisioning_uri = totp.provisioning_uri(name=f"{display} ({username})", issuer_name="GreenZone Dashboard")

    return {
        "secret": secret,
        "provisioning_uri": provisioning_uri,
        "message": "Scannen Sie den QR-Code mit Ihrer Authenticator-App."
    }


class Verify2FARequest(BaseModel):
    secret: str
    code: str


@app.post("/api/auth/2fa/verify-setup")
def verify_2fa_setup(body: Verify2FARequest, request: Request):
    """Bestätigt 2FA-Setup mit Code aus Authenticator-App."""
    payload = verify_dashboard_jwt(request)
    username = payload["sub"]

    totp = pyotp.TOTP(body.secret)
    if not totp.verify(body.code, valid_window=1):
        raise HTTPException(status_code=400, detail="Ungültiger Code. Bitte erneut versuchen.")

    with get_db() as conn:
        conn.execute("UPDATE dashboard_users SET totp_secret = ? WHERE username = ?", (body.secret, username))
    return {"status": "enabled", "message": "2FA wurde erfolgreich aktiviert!"}


class Disable2FARequest(BaseModel):
    code: str


@app.post("/api/auth/2fa/disable")
def disable_2fa(body: Disable2FARequest, request: Request):
    """Deaktiviert 2FA für den eingeloggten User."""
    payload = verify_dashboard_jwt(request)
    username = payload["sub"]
    user = _get_dashboard_user(username)

    if not user or not user.get("totp_secret"):
        raise HTTPException(status_code=400, detail="2FA ist nicht aktiviert.")

    totp = pyotp.TOTP(user["totp_secret"])
    if not totp.verify(body.code, valid_window=1):
        raise HTTPException(status_code=401, detail="Ungültiger 2FA-Code.")

    with get_db() as conn:
        conn.execute("UPDATE dashboard_users SET totp_secret = NULL WHERE username = ?", (username,))
    return {"status": "disabled", "message": "2FA wurde deaktiviert."}


# ─── Dashboard-User Verwaltung (nur für eingeloggte User) ────────────────────
class CreateUserRequest(BaseModel):
    username: str
    password: str
    display_name: str = ""


@app.get("/api/auth/users")
def list_dashboard_users(request: Request):
    """Listet alle Dashboard-Benutzer auf."""
    verify_dashboard_jwt(request)
    with get_db() as conn:
        rows = conn.execute(
            "SELECT id, username, display_name, is_active, created_at, last_login, "
            "CASE WHEN totp_secret IS NOT NULL THEN 1 ELSE 0 END as has_2fa "
            "FROM dashboard_users ORDER BY id"
        ).fetchall()
    return {"users": [dict(r) for r in rows]}


@app.post("/api/auth/users")
def create_dashboard_user(body: CreateUserRequest, request: Request):
    """Erstellt einen neuen Dashboard-Benutzer."""
    verify_dashboard_jwt(request)

    if len(body.username) < 3:
        raise HTTPException(status_code=400, detail="Benutzername muss mindestens 3 Zeichen haben.")
    _validate_password_strength(body.password)

    pw_hash = _hash_password(body.password)
    try:
        with get_db() as conn:
            conn.execute(
                "INSERT INTO dashboard_users (username, password_hash, display_name, is_active, created_at) VALUES (?, ?, ?, 1, ?)",
                (body.username, pw_hash, body.display_name or body.username, datetime.now().isoformat())
            )
    except Exception:
        raise HTTPException(status_code=400, detail="Benutzername existiert bereits.")

    _audit_from_request(request, "user_created", "dashboard_users", body.username, f"Name: {body.display_name}")
    return {"status": "created", "message": f"Benutzer '{body.username}' wurde erstellt."}


class UpdateUserRequest(BaseModel):
    display_name: str = ""
    password: str = ""
    is_active: bool = True


@app.put("/api/auth/users/{user_id}")
def update_dashboard_user(user_id: int, body: UpdateUserRequest, request: Request):
    """Aktualisiert einen Dashboard-Benutzer."""
    verify_dashboard_jwt(request)

    with get_db() as conn:
        user = conn.execute("SELECT * FROM dashboard_users WHERE id = ?", (user_id,)).fetchone()
        if not user:
            raise HTTPException(status_code=404, detail="Benutzer nicht gefunden.")

        if body.display_name:
            conn.execute("UPDATE dashboard_users SET display_name = ? WHERE id = ?", (body.display_name, user_id))
        if body.password:
            _validate_password_strength(body.password)
            pw_hash = _hash_password(body.password)
            conn.execute("UPDATE dashboard_users SET password_hash = ? WHERE id = ?", (pw_hash, user_id))
        conn.execute("UPDATE dashboard_users SET is_active = ? WHERE id = ?", (1 if body.is_active else 0, user_id))

    return {"status": "updated", "message": "Benutzer wurde aktualisiert."}


@app.delete("/api/auth/users/{user_id}")
def delete_dashboard_user(user_id: int, request: Request):
    """Löscht einen Dashboard-Benutzer (nicht den letzten aktiven)."""
    payload = verify_dashboard_jwt(request)

    with get_db() as conn:
        user = conn.execute("SELECT username FROM dashboard_users WHERE id = ?", (user_id,)).fetchone()
        if not user:
            raise HTTPException(status_code=404, detail="Benutzer nicht gefunden.")

        active_count = conn.execute("SELECT COUNT(*) FROM dashboard_users WHERE is_active = 1").fetchone()[0]
        if active_count <= 1:
            raise HTTPException(status_code=400, detail="Der letzte aktive Benutzer kann nicht gelöscht werden.")

        if user["username"] == payload["sub"]:
            raise HTTPException(status_code=400, detail="Sie können sich nicht selbst löschen.")

        conn.execute("DELETE FROM dashboard_users WHERE id = ?", (user_id,))

    _audit_from_request(request, "user_deleted", "dashboard_users", user["username"])
    return {"status": "deleted", "message": f"Benutzer '{user['username']}' wurde gelöscht."}


@app.post("/api/auth/users/{user_id}/reset-2fa")
def reset_user_2fa(user_id: int, request: Request):
    """Setzt die 2FA eines Users zurück (Admin-Funktion)."""
    verify_dashboard_jwt(request)
    with get_db() as conn:
        user = conn.execute("SELECT username FROM dashboard_users WHERE id = ?", (user_id,)).fetchone()
        if not user:
            raise HTTPException(status_code=404, detail="Benutzer nicht gefunden.")
        conn.execute("UPDATE dashboard_users SET totp_secret = NULL WHERE id = ?", (user_id,))
    _audit_from_request(request, "2fa_reset", "dashboard_users", user["username"])
    return {"status": "reset", "message": f"2FA für '{user['username']}' wurde zurückgesetzt."}


@app.get("/api/audit_log")
def get_audit_log(request: Request, limit: int = 100):
    """Audit-Log abrufen."""
    verify_dashboard_jwt(request)
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (min(limit, 500),)).fetchall()
    return {"count": len(rows), "entries": [dict(r) for r in rows]}


@app.get("/api/auth/verify")
def auth_verify(request: Request):
    payload = verify_dashboard_jwt(request)
    return {"valid": True, "username": payload["sub"]}


@app.get("/api/auth/validate-token")
def auth_validate_token(token: str):
    with get_db() as conn:
        row = conn.execute(
            "SELECT mitarbeiter_id, mitarbeiter_name, token_type FROM mobile_tokens WHERE token = ? AND is_active = 1",
            (token,)
        ).fetchone()
    if not row:
        return {"valid": False}
    # Track last_used
    try:
        with get_db() as conn:
            conn.execute("UPDATE mobile_tokens SET last_used = ? WHERE token = ?", (datetime.now().isoformat(), token))
    except Exception:
        pass
    return {"valid": True, "mitarbeiter_name": row["mitarbeiter_name"], "mitarbeiter_id": row["mitarbeiter_id"], "token_type": row["token_type"] or "mobile"}


@app.post("/api/auth/token-login")
def auth_token_login(token: str, request: Request):
    """Dashboard-Login via persistentem Token (QR-Code)."""
    client_ip = request.headers.get("X-Real-IP", request.client.host if request.client else "unknown")
    if _check_rate_limit(client_ip):
        raise HTTPException(status_code=429, detail="Zu viele Login-Versuche. Bitte warten.")
    _record_login_attempt(client_ip)

    with get_db() as conn:
        row = conn.execute(
            "SELECT id, mitarbeiter_name, token_type FROM mobile_tokens WHERE token = ? AND is_active = 1 AND token_type = 'dashboard'",
            (token,)
        ).fetchone()
    if not row:
        logger.warning(f"Fehlgeschlagener Token-Login von {client_ip}")
        raise HTTPException(status_code=401, detail="Ungültiger oder abgelaufener Token")
    payload = {
        "sub": SUPERUSER_USERNAME,
        "role": "superuser",
        "exp": datetime.utcnow() + timedelta(hours=JWT_EXPIRY_HOURS),
    }
    jwt_token = jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)
    _audit_log(SUPERUSER_USERNAME, "token_login", "dashboard", ip=client_ip)
    return {"token": jwt_token, "username": SUPERUSER_USERNAME}

# Abwärtskompatibilität: GET weiterhin unterstützen
@app.get("/api/auth/token-login")
def auth_token_login_get(token: str, request: Request):
    """Legacy GET-Support für Token-Login."""
    return auth_token_login(token, request)


# ─── QR-Code / Token Endpoints ──────────────────────────────────────────────
class QRGenerateRequest(BaseModel):
    mitarbeiter_id: int = 0
    token_type: str = "mobile"


@app.post("/api/qr/generate")
def qr_generate(body: QRGenerateRequest, request: Request):
    verify_dashboard_jwt(request)
    token = secrets.token_urlsafe(32)
    if body.token_type == "dashboard":
        name = "Superuser (Dashboard)"
        with get_db() as conn:
            conn.execute(
                "INSERT INTO mobile_tokens (token, mitarbeiter_id, mitarbeiter_name, created_at, token_type) VALUES (?, ?, ?, ?, ?)",
                (token, 0, name, datetime.now().isoformat(), "dashboard")
            )
        _base_url = _env_vars.get("BASE_URL", "https://greenzone.hopto.org")
        url = f"{_base_url}/dashboard/?token={token}"
        return {"token": token, "mitarbeiter_name": name, "url": url, "token_type": "dashboard"}
    else:
        with get_db() as conn:
            ma = conn.execute("SELECT id, name FROM mitarbeiter_profile WHERE id = ?", (body.mitarbeiter_id,)).fetchone()
            if not ma:
                raise HTTPException(status_code=404, detail="Mitarbeiter nicht gefunden")
            conn.execute(
                "INSERT INTO mobile_tokens (token, mitarbeiter_id, mitarbeiter_name, created_at, token_type) VALUES (?, ?, ?, ?, ?)",
                (token, ma["id"], ma["name"], datetime.now().isoformat(), "mobile")
            )
        _base_url = _env_vars.get("BASE_URL", "https://greenzone.hopto.org")
        url = f"{_base_url}/mobile/?token={token}"
        return {"token": token, "mitarbeiter_name": ma["name"], "url": url, "token_type": "mobile"}


@app.get("/api/qr/list")
def qr_list(request: Request):
    verify_dashboard_jwt(request)
    with get_db() as conn:
        rows = conn.execute("SELECT id, token, mitarbeiter_id, mitarbeiter_name, created_at, is_active, token_type FROM mobile_tokens ORDER BY created_at DESC").fetchall()
    return [dict(r) for r in rows]


class QRUpdateRequest(BaseModel):
    mitarbeiter_name: str


@app.put("/api/qr/{token_id}")
def qr_update(token_id: int, body: QRUpdateRequest, request: Request):
    verify_dashboard_jwt(request)
    name = body.mitarbeiter_name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Name darf nicht leer sein")
    with get_db() as conn:
        conn.execute("UPDATE mobile_tokens SET mitarbeiter_name = ? WHERE id = ?", (name, token_id))
    return {"status": "updated"}


@app.delete("/api/qr/{token_id}")
def qr_revoke(token_id: int, request: Request):
    verify_dashboard_jwt(request)
    with get_db() as conn:
        conn.execute("UPDATE mobile_tokens SET is_active = 0 WHERE id = ?", (token_id,))
    return {"status": "revoked"}


# ─── Pydantic Models ────────────────────────────────────────────────────────
class WorkLog(BaseModel):
    liegenschaft_id: int
    task_ids: list[int]
    mitarbeiter: str = "Unbekannt"
    general_note: str = ""


@app.get("/api/customers")
def get_customers(request: Request):
    verify_mobile_token(request)
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, name FROM kunden ORDER BY name")
    rows = cursor.fetchall()
    conn.close()
    return [{"id": row["id"], "name": row["name"]} for row in rows]


@app.get("/api/properties/{customer_id}")
def get_properties(customer_id: int, request: Request):
    verify_mobile_token(request)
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
def get_map_properties(request: Request):
    """Get all properties with coordinates for the map view."""
    verify_mobile_token(request)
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
def get_tasks(property_id: int, request: Request):
    verify_mobile_token(request)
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
def log_work(log: WorkLog, request: Request):
    verify_mobile_token(request)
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
        logger.error(f"Interner Fehler: {e}")
        raise HTTPException(status_code=500, detail="Interner Serverfehler")
    finally:
        conn.close()
    return {"status": "success", "message": f"{len(log.task_ids)} Arbeiten protokolliert."}


@app.get("/api/history/{property_id}")
def get_history(property_id: int, request: Request, limit: int = 20):
    verify_mobile_token(request)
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
def get_history_all(request: Request, limit: int = 100):
    """Get all work logs across all properties, grouped by date."""
    verify_mobile_token(request)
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
def get_stats(request: Request):
    """Get summary statistics for the dashboard."""
    verify_mobile_token(request)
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


@app.get("/api/controlling")
def get_controlling(
    request: Request,
    von: str = "", bis: str = "",
    kunde_id: int = 0, mitarbeiter: str = "", kategorie: str = ""
):
    """Controlling-Auswertung mit Filtern."""
    verify_mobile_token(request)
    with get_db() as conn:
        # Basis-Query: Arbeitsprotokolle mit Joins
        where_clauses = []
        params = []

        if von:
            where_clauses.append("a.datum >= ?")
            params.append(von)
        if bis:
            where_clauses.append("a.datum <= ?")
            params.append(bis + " 23:59:59")
        if kunde_id:
            where_clauses.append("l.kunden_id = ?")
            params.append(kunde_id)
        if mitarbeiter:
            where_clauses.append("a.mitarbeiter = ?")
            params.append(mitarbeiter)
        if kategorie:
            where_clauses.append("le.kategorie = ?")
            params.append(kategorie)

        where_sql = (" WHERE " + " AND ".join(where_clauses)) if where_clauses else ""

        # Erledigte Aufgaben im Zeitraum
        rows = conn.execute(f"""
            SELECT a.id, a.datum, a.mitarbeiter, a.notiz, a.status,
                   le.aufgabe, le.kategorie, le.soll_frequenz,
                   l.belegenheit, l.stadtteil, l.kunden_id, l.id as lid,
                   k.name as kunde
            FROM arbeitsprotokolle a
            LEFT JOIN leistungen le ON a.leistung_id = le.id
            LEFT JOIN liegenschaften l ON a.liegenschaft_id = l.id
            LEFT JOIN kunden k ON l.kunden_id = k.id
            {where_sql}
            ORDER BY a.datum DESC
        """, params).fetchall()

        erledigte = [dict(r) for r in rows]

        # KPI: Pro Kunde
        pro_kunde = {}
        for r in erledigte:
            k = r.get("kunde") or "Unbekannt"
            pro_kunde[k] = pro_kunde.get(k, 0) + 1
        pro_kunde_list = sorted([{"kunde": k, "count": v} for k, v in pro_kunde.items()], key=lambda x: -x["count"])

        # KPI: Pro Mitarbeiter
        pro_ma = {}
        for r in erledigte:
            m = r.get("mitarbeiter") or "Unbekannt"
            pro_ma[m] = pro_ma.get(m, 0) + 1
        pro_ma_list = sorted([{"mitarbeiter": k, "count": v} for k, v in pro_ma.items()], key=lambda x: -x["count"])

        # KPI: Pro Kategorie
        pro_kat = {}
        for r in erledigte:
            k = r.get("kategorie") or "Sonstiges"
            pro_kat[k] = pro_kat.get(k, 0) + 1
        pro_kat_list = sorted([{"kategorie": k, "count": v} for k, v in pro_kat.items()], key=lambda x: -x["count"])

        # KPI: Pro Tag (Zeitverlauf)
        pro_tag = {}
        for r in erledigte:
            tag = (r.get("datum") or "")[:10]
            if tag:
                pro_tag[tag] = pro_tag.get(tag, 0) + 1
        pro_tag_list = sorted([{"datum": k, "count": v} for k, v in pro_tag.items()], key=lambda x: x["datum"])

        # KPI: Besuchte Liegenschaften
        besuchte_ids = set(r.get("lid") for r in erledigte if r.get("lid"))

        # Gesamtzahl Liegenschaften (mit Filter)
        if kunde_id:
            total_lieg = conn.execute("SELECT COUNT(*) FROM liegenschaften WHERE kunden_id = ?", (kunde_id,)).fetchone()[0]
        else:
            total_lieg = conn.execute("SELECT COUNT(*) FROM liegenschaften").fetchone()[0]

        # Geplante Leistungen (Soll)
        soll_where = []
        soll_params = []
        if kunde_id:
            soll_where.append("l.kunden_id = ?")
            soll_params.append(kunde_id)
        if kategorie:
            soll_where.append("le.kategorie = ?")
            soll_params.append(kategorie)
        soll_sql = (" WHERE " + " AND ".join(soll_where)) if soll_where else ""
        total_soll = conn.execute(f"""
            SELECT COUNT(*) FROM leistungen le
            JOIN liegenschaften l ON le.liegenschaft_id = l.id
            {soll_sql}
        """, soll_params).fetchone()[0]

        # Nicht besuchte Liegenschaften (Top 20)
        nicht_besucht_where = []
        nicht_besucht_params = []
        if kunde_id:
            nicht_besucht_where.append("l.kunden_id = ?")
            nicht_besucht_params.append(kunde_id)

        nb_sql = (" AND " + " AND ".join(nicht_besucht_where)) if nicht_besucht_where else ""

        nicht_besucht = conn.execute(f"""
            SELECT l.id, l.belegenheit, l.stadtteil, k.name as kunde,
                   (SELECT COUNT(*) FROM leistungen le2 WHERE le2.liegenschaft_id = l.id) as soll_aufgaben,
                   (SELECT MAX(a2.datum) FROM arbeitsprotokolle a2 WHERE a2.liegenschaft_id = l.id) as letzter_besuch
            FROM liegenschaften l
            JOIN kunden k ON l.kunden_id = k.id
            WHERE l.id NOT IN (
                SELECT DISTINCT a3.liegenschaft_id FROM arbeitsprotokolle a3
                {(" WHERE " + " AND ".join(where_clauses[:2])) if von or bis else ""}
            ) {nb_sql}
            ORDER BY soll_aufgaben DESC
            LIMIT 30
        """, (params[:2] if von or bis else []) + nicht_besucht_params).fetchall()

        # Verfügbare Filter-Optionen
        alle_mitarbeiter = [r[0] for r in conn.execute(
            "SELECT DISTINCT mitarbeiter FROM arbeitsprotokolle WHERE mitarbeiter IS NOT NULL AND mitarbeiter != '' ORDER BY mitarbeiter"
        ).fetchall()]
        alle_kategorien = [r[0] for r in conn.execute(
            "SELECT DISTINCT kategorie FROM leistungen WHERE kategorie IS NOT NULL AND kategorie != '' ORDER BY kategorie"
        ).fetchall()]
        alle_kunden = [dict(r) for r in conn.execute(
            "SELECT id, name FROM kunden ORDER BY name"
        ).fetchall()]

    return {
        "kpis": {
            "erledigte_aufgaben": len(erledigte),
            "soll_aufgaben": total_soll,
            "erfuellungsquote": round(len(erledigte) / max(total_soll, 1) * 100, 1),
            "besuchte_liegenschaften": len(besuchte_ids),
            "total_liegenschaften": total_lieg,
            "besuchsquote": round(len(besuchte_ids) / max(total_lieg, 1) * 100, 1),
            "aktive_mitarbeiter": len(pro_ma),
        },
        "pro_kunde": pro_kunde_list,
        "pro_mitarbeiter": pro_ma_list,
        "pro_kategorie": pro_kat_list,
        "zeitverlauf": pro_tag_list,
        "nicht_besucht": [dict(r) for r in nicht_besucht],
        "details": erledigte[:200],
        "filter_optionen": {
            "mitarbeiter": alle_mitarbeiter,
            "kategorien": alle_kategorien,
            "kunden": alle_kunden,
        }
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

    # Read with size limit
    content = await file.read()
    if len(content) > MAX_UPLOAD_SIZE:
        raise HTTPException(status_code=413, detail=f"Datei zu gross (max {MAX_UPLOAD_SIZE // 1024 // 1024} MB)")

    ext = _validate_upload(file, content)
    unique_name = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}{ext}"
    file_path = os.path.join(UPLOAD_DIR, unique_name)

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
            content = await file.read()
            if len(content) > MAX_UPLOAD_SIZE:
                raise HTTPException(status_code=413, detail=f"Datei '{file.filename}' zu gross")

            ext = _validate_upload(file, content)
            unique_name = f"{now[:10].replace('-','')}_{uuid.uuid4().hex[:8]}{ext}"
            file_path = os.path.join(UPLOAD_DIR, unique_name)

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
    """Laedt SMTP-Konfiguration aus der Datenbank. Entschlüsselt smtp_pass automatisch."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM mail_config WHERE id = 1")
    row = cursor.fetchone()
    conn.close()
    if row:
        cfg = dict(row)
        # SMTP-Passwort entschlüsseln (Fernet oder Klartext-Fallback)
        if cfg.get("smtp_pass"):
            cfg["smtp_pass"] = _decrypt(cfg["smtp_pass"])
        return cfg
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
            client_secret TEXT,
            access_token TEXT,
            refresh_token TEXT,
            token_expiry TEXT,
            user_email TEXT,
            user_name TEXT,
            scopes TEXT,
            updated_at TEXT
        )
    """)
    # Migration: fehlende Spalten hinzufügen
    cols = [r[1] for r in cursor.execute("PRAGMA table_info(mail_oauth)").fetchall()]
    if "client_secret" not in cols:
        cursor.execute("ALTER TABLE mail_oauth ADD COLUMN client_secret TEXT")
    if "client_secret_id" not in cols:
        cursor.execute("ALTER TABLE mail_oauth ADD COLUMN client_secret_id TEXT")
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
    "https://graph.microsoft.com/Mail.Send",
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
          _encrypt(result.get("access_token", "")),
          _encrypt(result.get("refresh_token", "")),
          expiry, user_email, user_name,
          json.dumps(MS_SCOPES), now))
    conn.commit()
    conn.close()


def _get_fresh_access_token():
    """Gibt einen gueltigen Access-Token zurueck, refresht wenn noetig."""
    oauth = _get_oauth_config()
    if not oauth or not oauth.get("refresh_token"):
        return None, "Kein OAuth-Token vorhanden"

    # Tokens entschlüsseln
    access_token = _decrypt(oauth.get("access_token", ""))
    refresh_token = _decrypt(oauth.get("refresh_token", ""))

    # Pruefen ob Token noch gueltig
    from datetime import datetime as dt
    try:
        expiry = dt.strptime(oauth["token_expiry"], '%Y-%m-%d %H:%M:%S')
        if dt.now() < expiry:
            return access_token, None
    except Exception:
        pass

    # Token refreshen mit MSAL
    client_id = oauth.get("client_id") or MS_DEFAULT_CLIENT_ID
    tenant_id = oauth.get("tenant_id") or "common"
    client_secret = _decrypt(oauth.get("client_secret", ""))
    authority = MS_AUTHORITY.format(tenant=tenant_id)

    if client_secret:
        app_msal = msal.ConfidentialClientApplication(client_id, client_credential=client_secret, authority=authority)
    else:
        app_msal = msal.PublicClientApplication(client_id, authority=authority)
    result = app_msal.acquire_token_by_refresh_token(
        refresh_token,
        scopes=MS_SCOPES[:1]
    )

    if "access_token" in result:
        _save_oauth_tokens(
            oauth["provider"], client_id, tenant_id, result,
            oauth.get("user_email", ""), oauth.get("user_name", "")
        )
        return result["access_token"], None
    else:
        return None, result.get("error_description", "Token-Refresh fehlgeschlagen")


class OAuthConfigRequest(BaseModel):
    client_id: str
    tenant_id: str
    client_secret_id: str = ""
    client_secret: str = ""
    user_email: str = ""


@app.post("/api/mail/oauth/config")
def save_oauth_config(body: OAuthConfigRequest):
    """Speichert OAuth-App-Credentials (Anwendungs-ID, Verzeichnis-ID, Geheimnis)."""
    conn = get_db_connection()
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    conn.execute("""
        INSERT INTO mail_oauth (id, provider, client_id, tenant_id, client_secret_id, client_secret, user_email, updated_at)
        VALUES (1, 'microsoft', ?, ?, ?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            client_id=excluded.client_id, tenant_id=excluded.tenant_id,
            client_secret_id=excluded.client_secret_id, client_secret=excluded.client_secret,
            user_email=excluded.user_email, updated_at=excluded.updated_at
    """, (body.client_id, body.tenant_id, body.client_secret_id, _encrypt(body.client_secret), body.user_email, now))
    conn.commit()
    conn.close()

    # SMTP-Config automatisch auf Office 365 setzen
    conn2 = get_db_connection()
    conn2.execute("""
        UPDATE mail_config SET smtp_host='smtp.office365.com', smtp_port=587, smtp_tls=1
        WHERE id = 1
    """)
    if body.user_email:
        conn2.execute("UPDATE mail_config SET smtp_user=?, smtp_from=? WHERE id=1", (body.user_email, body.user_email))
    conn2.commit()
    conn2.close()

    return {"status": "saved", "message": "OAuth-Konfiguration gespeichert. Starten Sie jetzt die Anmeldung."}


@app.get("/api/mail/oauth/config")
def get_oauth_config_api():
    """Gibt die OAuth-Konfiguration zurueck (ohne Tokens/Secrets)."""
    oauth = _get_oauth_config()
    if not oauth:
        return {"configured": False}
    return {
        "configured": bool(oauth.get("client_id")),
        "client_id": oauth.get("client_id", ""),
        "tenant_id": oauth.get("tenant_id", ""),
        "client_secret_id": oauth.get("client_secret_id", ""),
        "has_secret": bool(oauth.get("client_secret")),
        "user_email": oauth.get("user_email", ""),
    }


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
            "message": "Nicht verbunden",
            "configured": bool(oauth.get("client_id")) if oauth else False,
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
        "configured": True,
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

    # Gespeicherte OAuth-Config laden falls vorhanden
    oauth_cfg = _get_oauth_config()
    cid = client_id or (oauth_cfg.get("client_id") if oauth_cfg else "") or MS_DEFAULT_CLIENT_ID
    tid = tenant_id if tenant_id != "common" else (oauth_cfg.get("tenant_id") if oauth_cfg else "") or "common"
    secret = _decrypt((oauth_cfg.get("client_secret") if oauth_cfg else "") or "")
    authority = MS_AUTHORITY.format(tenant=tid)

    try:
        # Device Code Flow braucht immer PublicClientApplication
        # Secret wird separat beim Token-Abruf mitgegeben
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
            "tenant_id": tid,
            "client_secret": secret,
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
        logger.error(f"OAuth-Fehler: {e}")
        raise HTTPException(status_code=500, detail="OAuth-Authentifizierung fehlgeschlagen")


@app.post("/api/mail/oauth/microsoft/poll/{flow_id}")
def poll_microsoft_oauth(flow_id: str):
    """Pollt den Status des Device Code Flows."""
    global _device_code_flows

    if flow_id not in _device_code_flows:
        raise HTTPException(status_code=404, detail="Flow nicht gefunden oder abgelaufen")

    flow_data = _device_code_flows[flow_id]
    flow = flow_data["flow"]
    client_secret = flow_data.get("client_secret", "")
    cid = flow_data["client_id"]
    tid = flow_data["tenant_id"]

    logger.info(f"OAuth poll: flow_id={flow_id}, has_secret={bool(client_secret)}, secret_len={len(client_secret)}, cid={cid[:8]}, tid={tid[:8]}")

    try:
        if client_secret:
            # Mit Client Secret: Token manuell über Microsoft Token-Endpoint holen
            token_url = f"https://login.microsoftonline.com/{tid}/oauth2/v2.0/token"
            post_data = urllib.parse.urlencode({
                "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
                "client_id": cid,
                "client_secret": client_secret,
                "device_code": flow["device_code"],
            }).encode()
            token_req = urllib.request.Request(token_url, data=post_data, method="POST")
            token_req.add_header("Content-Type", "application/x-www-form-urlencoded")
            try:
                with urllib.request.urlopen(token_req, timeout=10) as resp:
                    result = json.loads(resp.read())
            except urllib.error.HTTPError as e:
                error_body = json.loads(e.read())
                if error_body.get("error") == "authorization_pending":
                    return {"status": "pending", "message": "Warte auf Anmeldung im Browser..."}
                elif error_body.get("error") == "expired_token":
                    del _device_code_flows[flow_id]
                    return {"status": "expired", "message": "Anmeldung abgelaufen. Bitte erneut starten."}
                else:
                    return {"status": "error", "message": error_body.get("error_description", str(e))}
        else:
            # Ohne Secret: PublicClientApplication
            app_msal = flow_data["app"]
            result = app_msal.acquire_token_by_device_flow(flow, exit_condition=lambda flow: True)
    except Exception as e:
        logger.error(f"OAuth poll error: {type(e).__name__}: {e}")
        return {"status": "error", "message": f"OAuth-Fehler: {str(e)}"}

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


@app.post("/api/mail/oauth/microsoft/login")
def microsoft_oauth_direct_login(request: Request, email: str = "", password: str = ""):
    """Direkter OAuth-Login mit E-Mail + Passwort (ROPC Flow) - braucht keinen Browser."""
    verify_dashboard_jwt(request)

    oauth_cfg = _get_oauth_config()
    if not oauth_cfg or not oauth_cfg.get("client_id"):
        raise HTTPException(status_code=400, detail="OAuth nicht konfiguriert. Bitte zuerst Client-ID und Secret speichern.")

    cid = oauth_cfg["client_id"]
    tid = oauth_cfg.get("tenant_id") or "common"
    secret = _decrypt(oauth_cfg.get("client_secret") or "")
    user_email = email or oauth_cfg.get("user_email", "")

    if not user_email or not password:
        raise HTTPException(status_code=400, detail="E-Mail und Passwort erforderlich.")

    authority = MS_AUTHORITY.format(tenant=tid)

    if secret:
        app_msal = msal.ConfidentialClientApplication(cid, client_credential=secret, authority=authority)
    else:
        app_msal = msal.PublicClientApplication(cid, authority=authority)

    result = app_msal.acquire_token_by_username_password(
        username=user_email,
        password=password,
        scopes=MS_SCOPES[:1]
    )

    if "access_token" in result:
        user_name = ""
        if "id_token_claims" in result:
            claims = result["id_token_claims"]
            user_name = claims.get("name", "")

        _save_oauth_tokens("microsoft", cid, tid, result, user_email, user_name)

        # SMTP-Config automatisch setzen
        conn = get_db_connection()
        now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        conn.execute("""
            INSERT INTO mail_config (id, smtp_host, smtp_port, smtp_tls, smtp_user, smtp_from, updated_at)
            VALUES (1, 'smtp.office365.com', 587, 1, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                smtp_host='smtp.office365.com', smtp_port=587, smtp_tls=1,
                smtp_user=excluded.smtp_user, smtp_from=excluded.smtp_from,
                updated_at=excluded.updated_at
        """, (user_email, user_email, now))
        conn.commit()
        conn.close()

        return {
            "status": "success",
            "message": f"Erfolgreich angemeldet als {user_name} ({user_email})",
            "user_email": user_email,
            "user_name": user_name
        }
    else:
        error_desc = result.get("error_description", "Unbekannter Fehler")
        logger.error(f"OAuth-Anmeldung fehlgeschlagen: {error_desc}")
        raise HTTPException(status_code=401, detail="OAuth-Anmeldung fehlgeschlagen")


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
def get_mail_config(request: Request):
    """Laedt die aktuelle SMTP-Konfiguration."""
    verify_dashboard_jwt(request)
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
def update_mail_config(cfg: SmtpConfigUpdate, request: Request):
    """Speichert SMTP-Konfiguration in der Datenbank."""
    verify_dashboard_jwt(request)
    conn = get_db_connection()
    cursor = conn.cursor()
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    # Wenn Passwort leer, altes beibehalten
    if not cfg.smtp_pass:
        cursor.execute("SELECT smtp_pass FROM mail_config WHERE id = 1")
        row = cursor.fetchone()
        old_pass = row["smtp_pass"] if row else ""
        cfg.smtp_pass = _decrypt(old_pass) if old_pass else ""

    # SMTP-Passwort verschlüsselt speichern
    encrypted_pass = _encrypt(cfg.smtp_pass) if cfg.smtp_pass else ""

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
    """, (cfg.smtp_host, cfg.smtp_port, cfg.smtp_user, encrypted_pass,
          cfg.smtp_from, cfg.smtp_tls, cfg.absender_name, cfg.signatur,
          cfg.default_cc, cfg.default_bcc, cfg.firmenname, cfg.firmen_telefon,
          cfg.firmen_website, now))
    conn.commit()
    conn.close()
    return {"status": "saved", "message": "SMTP-Konfiguration gespeichert."}


@app.post("/api/mail/test")
def test_mail_connection(request: Request):
    """Testet die SMTP-Verbindung (mit OAuth2 oder Passwort)."""
    verify_dashboard_jwt(request)
    cfg = _get_smtp_config()
    oauth = _get_oauth_config()
    use_oauth = oauth and oauth.get("access_token") and oauth.get("provider") == "microsoft"

    if use_oauth:
        try:
            access_token, err = _get_fresh_access_token()
            if not access_token:
                return {"status": "error", "message": f"OAuth-Token ungueltig: {err}"}

            # Test ueber Microsoft Graph API (HTTPS statt SMTP)
            graph_url = "https://graph.microsoft.com/v1.0/me"
            graph_req = urllib.request.Request(graph_url)
            graph_req.add_header("Authorization", f"Bearer {access_token}")
            with urllib.request.urlopen(graph_req, timeout=10) as resp:
                user_info = json.loads(resp.read())
            user_display = user_info.get("mail") or user_info.get("userPrincipalName") or "unbekannt"
            return {"status": "success", "message": f"Graph API Verbindung erfolgreich! Angemeldet als {user_display} (Mail wird ueber Microsoft Graph gesendet)"}
        except urllib.error.HTTPError as e:
            logger.error(f"Graph API Test Fehler ({e.code}): {e.read().decode()[:300]}")
            return {"status": "error", "message": f"Graph API Fehler (HTTP {e.code}). Bitte OAuth-Konfiguration prüfen."}
        except Exception as e:
            logger.error(f"Graph API Verbindungsfehler: {e}")
            return {"status": "error", "message": "Graph API Verbindung fehlgeschlagen"}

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
def get_vorlagen(request: Request):
    """Alle Mail-Vorlagen laden."""
    verify_dashboard_jwt(request)
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM mail_vorlagen ORDER BY ist_standard DESC, name")
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


@app.get("/api/mail/vorlagen/{vorlage_id}")
def get_vorlage(vorlage_id: int, request: Request):
    """Eine einzelne Vorlage laden."""
    verify_dashboard_jwt(request)
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM mail_vorlagen WHERE id = ?", (vorlage_id,))
    row = cursor.fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Vorlage nicht gefunden")
    return dict(row)


@app.post("/api/mail/vorlagen")
def create_vorlage(v: MailVorlage, request: Request):
    """Neue Vorlage erstellen."""
    verify_dashboard_jwt(request)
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
def update_vorlage(vorlage_id: int, v: MailVorlage, request: Request):
    """Vorlage aktualisieren."""
    verify_dashboard_jwt(request)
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
def delete_vorlage(vorlage_id: int, request: Request):
    """Vorlage loeschen."""
    verify_dashboard_jwt(request)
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


@app.get("/api/contacts_full/{kunde_id}")
def get_contacts_full(kunde_id: int, liegenschaft_id: int = 0):
    """Alle Kontakte eines Kunden (mit ID, Telefon, Notiz) — optional gefiltert nach Liegenschaft."""
    with get_db() as conn:
        if liegenschaft_id:
            rows = conn.execute("""
                SELECT * FROM kontakte
                WHERE kunden_id = ? AND (liegenschaft_id = ? OR liegenschaft_id IS NULL)
                ORDER BY name
            """, (kunde_id, liegenschaft_id)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM kontakte WHERE kunden_id = ? ORDER BY name", (kunde_id,)).fetchall()
    return [dict(r) for r in rows]


class KontaktCreate(BaseModel):
    kunden_id: int
    liegenschaft_id: int = None
    name: str
    email: str = ""
    telefon: str = ""
    rolle: str = ""
    notiz: str = ""


@app.post("/api/contacts")
def create_contact(body: KontaktCreate, request: Request):
    """Neuen Kontakt anlegen."""
    verify_dashboard_jwt(request)
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO kontakte (kunden_id, liegenschaft_id, name, email, telefon, rolle, notiz) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (body.kunden_id, body.liegenschaft_id, body.name, body.email, body.telefon, body.rolle, body.notiz)
        )
        new_id = cursor.lastrowid
    return {"ok": True, "id": new_id}


class KontaktUpdate(BaseModel):
    name: str = None
    email: str = None
    telefon: str = None
    rolle: str = None
    notiz: str = None
    liegenschaft_id: int = None


@app.put("/api/contacts/{kontakt_id}")
def update_contact(kontakt_id: int, body: KontaktUpdate, request: Request):
    """Kontakt aktualisieren."""
    verify_dashboard_jwt(request)
    with get_db() as conn:
        existing = conn.execute("SELECT id FROM kontakte WHERE id = ?", (kontakt_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Kontakt nicht gefunden")
        _KONTAKT_FIELDS = {"name", "email", "telefon", "rolle", "notiz", "liegenschaft_id"}
        updates = []
        params = []
        for field in ["name", "email", "telefon", "rolle", "notiz", "liegenschaft_id"]:
            val = getattr(body, field, None)
            if val is not None and field in _KONTAKT_FIELDS:
                _validate_sql_identifier(field, "Spaltenname")
                updates.append(f"{field} = ?")
                params.append(val)
        if updates:
            params.append(kontakt_id)
            conn.execute(f"UPDATE kontakte SET {', '.join(updates)} WHERE id = ?", params)
    return {"ok": True, "updated": kontakt_id}


@app.delete("/api/contacts/{kontakt_id}")
def delete_contact(kontakt_id: int, request: Request):
    """Kontakt löschen."""
    verify_dashboard_jwt(request)
    with get_db() as conn:
        existing = conn.execute("SELECT id FROM kontakte WHERE id = ?", (kontakt_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Kontakt nicht gefunden")
        conn.execute("DELETE FROM kontakte WHERE id = ?", (kontakt_id,))
    return {"ok": True, "deleted": kontakt_id}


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
def create_mitarbeiter(m: MitarbeiterProfile, request: Request):
    verify_dashboard_jwt(request)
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
def update_mitarbeiter(mid: int, m: MitarbeiterProfile, request: Request):
    verify_dashboard_jwt(request)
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
def delete_mitarbeiter(mid: int, request: Request):
    verify_dashboard_jwt(request)
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM mitarbeiter_profile WHERE id = ?", (mid,))
    conn.commit()
    conn.close()
    return {"status": "deleted"}


# ── Mail-Historie ──

@app.get("/api/mail/historie")
def get_mail_historie(request: Request, limit: int = 100):
    verify_dashboard_jwt(request)
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT * FROM mail_historie ORDER BY datum DESC LIMIT ?
    """, (limit,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


@app.get("/api/mail/historie/{mail_id}")
def get_mail_detail(mail_id: int, request: Request):
    verify_dashboard_jwt(request)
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


def _validate_email(email: str) -> bool:
    """Einfache E-Mail-Validierung."""
    import re as _re
    return bool(_re.match(r'^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$', email))


@app.post("/api/send_mail")
def send_mail(req: MailRequest):
    """Send notification email with CC/BCC, attachments, worker signature, and history logging."""
    from email.mime.base import MIMEBase
    from email import encoders

    # E-Mail-Adresse validieren
    if not _validate_email(req.empfaenger_email):
        raise HTTPException(status_code=400, detail="Ungültige Empfänger-E-Mail-Adresse")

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
        # Header-Injection verhindern (keine Zeilenumbrüche im Betreff)
        subject = req.custom_betreff.replace('\n', ' ').replace('\r', ' ').strip()
    else:
        subject = subject_tpl
        for key, val in placeholders.items():
            subject = subject.replace(key, val)
        subject = subject.replace('\n', ' ').replace('\r', ' ').strip()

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
        # Microsoft Graph API - Mail senden ueber HTTPS (kein SMTP noetig)
        try:
            access_token, err = _get_fresh_access_token()
            if not access_token:
                raise Exception(f"OAuth-Token ungueltig: {err}")

            # Graph API Mail-Objekt aufbauen
            graph_mail = {
                "message": {
                    "subject": subject,
                    "body": {
                        "contentType": "Text",
                        "content": body
                    },
                    "from": {
                        "emailAddress": {"address": sender}
                    },
                    "toRecipients": [
                        {"emailAddress": {"address": req.empfaenger_email}}
                    ],
                },
                "saveToSentItems": True
            }

            # CC
            if cc_list:
                graph_mail["message"]["ccRecipients"] = [
                    {"emailAddress": {"address": e}} for e in cc_list
                ]
            # BCC
            if bcc_list:
                graph_mail["message"]["bccRecipients"] = [
                    {"emailAddress": {"address": e}} for e in bcc_list
                ]
            # Reply-To
            if worker_email:
                graph_mail["message"]["replyTo"] = [
                    {"emailAddress": {"address": worker_email}}
                ]

            # Anhaenge als Base64
            if anhang_namen:
                graph_mail["message"]["attachments"] = []
                conn_foto = get_db_connection()
                cursor_foto = conn_foto.cursor()
                for foto_id in (req.anhang_foto_ids or []):
                    cursor_foto.execute("SELECT dateiname, dateipfad FROM fotos WHERE id = ?", (foto_id,))
                    foto = cursor_foto.fetchone()
                    if foto:
                        foto_path = os.path.join(UPLOAD_DIR, foto["dateipfad"])
                        if os.path.exists(foto_path):
                            with open(foto_path, "rb") as f:
                                content_bytes = base64.b64encode(f.read()).decode()
                            graph_mail["message"]["attachments"].append({
                                "@odata.type": "#microsoft.graph.fileAttachment",
                                "name": foto["dateiname"],
                                "contentType": "application/octet-stream",
                                "contentBytes": content_bytes
                            })
                conn_foto.close()

            # Graph API Call
            graph_url = "https://graph.microsoft.com/v1.0/me/sendMail"
            graph_data = json.dumps(graph_mail).encode("utf-8")
            graph_req = urllib.request.Request(graph_url, data=graph_data, method="POST")
            graph_req.add_header("Authorization", f"Bearer {access_token}")
            graph_req.add_header("Content-Type", "application/json")

            with urllib.request.urlopen(graph_req, timeout=30) as resp:
                pass  # 202 Accepted = erfolgreich

            _save_mail_historie(now, sender, req, subject, body, cc_list, bcc_list,
                               vorlage_name, anhang_namen, "gesendet (Graph API)")

            return {"status": "sent", "message": f"Mail an {req.empfaenger_email} versendet (Microsoft Graph)."}
        except urllib.error.HTTPError as e:
            error_body = e.read().decode()
            try:
                error_detail = json.loads(error_body).get("error", {}).get("message", error_body)
            except Exception:
                error_detail = error_body
            _save_mail_historie(now, sender, req, subject, body, cc_list, bcc_list,
                               vorlage_name, anhang_namen, f"fehler (Graph): {error_detail[:200]}")
            logger.error(f"Graph API Fehler: {error_detail}")
            raise HTTPException(status_code=500, detail="Fehler beim Senden über Graph API")
        except Exception as e:
            _save_mail_historie(now, sender, req, subject, body, cc_list, bcc_list,
                               vorlage_name, anhang_namen, f"fehler (Graph): {str(e)}")
            logger.error(f"Graph API Fehler: {e}")
            raise HTTPException(status_code=500, detail="E-Mail-Versand über Graph API fehlgeschlagen")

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
            logger.error(f"SMTP-Fehler: {e}")
            raise HTTPException(status_code=500, detail="E-Mail-Versand fehlgeschlagen. Bitte SMTP-Konfiguration prüfen.")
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
        _STATS_TABLES = {"kunden", "liegenschaften", "leistungen", "arbeitsprotokolle", "fotos", "kontakte", "mail_vorlagen", "mitarbeiter_profile", "mail_historie"}
        for table in _STATS_TABLES:
            try:
                _validate_sql_identifier(table, "Tabellenname")
                cursor.execute(f"SELECT COUNT(*) as cnt FROM {table}")
                stats[table] = cursor.fetchone()["cnt"]
            except Exception:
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
def api_backup_list(request: Request):
    """Alle vorhandenen Backups auflisten."""
    verify_dashboard_jwt(request)
    return list_backups()


@app.post("/api/backup/create")
def api_backup_create(request: Request, include_photos: bool = True, note: str = ""):
    """Neues Backup erstellen (Hot-Backup, waehrend System laeuft)."""
    verify_dashboard_jwt(request)
    try:
        result = create_backup(include_photos=include_photos, note=note)
        cleanup_old_backups(max_keep=30)
        _audit_from_request(request, "backup_create", "backup", details=note)
        return {"status": "success", "backup": result}
    except Exception as e:
        logger.error(f"Backup fehlgeschlagen: {e}")
        raise HTTPException(status_code=500, detail="Backup fehlgeschlagen")


@app.post("/api/backup/restore/{filename}")
def api_backup_restore(filename: str, request: Request):
    """Backup wiederherstellen. ACHTUNG: Ueberschreibt aktuelle Daten!"""
    verify_dashboard_jwt(request)
    safe_name = _safe_filename(filename)
    try:
        result = restore_backup(safe_name)
        _audit_from_request(request, "backup_restore", "backup", details=safe_name)
        return {"status": "success", "restore": result}
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Backup nicht gefunden")
    except Exception as e:
        logger.error(f"Restore fehlgeschlagen: {e}")
        raise HTTPException(status_code=500, detail="Restore fehlgeschlagen")


@app.get("/api/backup/verify/{filename}")
def api_backup_verify(filename: str, request: Request):
    """Backup-Integritaet pruefen ohne wiederherzustellen."""
    verify_dashboard_jwt(request)
    safe_name = _safe_filename(filename)
    try:
        result = verify_backup(safe_name)
        return result
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Backup nicht gefunden")


@app.delete("/api/backup/{filename}")
def api_backup_delete(filename: str, request: Request):
    """Ein einzelnes Backup loeschen."""
    verify_dashboard_jwt(request)
    safe_name = _safe_filename(filename)
    backup_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "backups")
    filepath = os.path.realpath(os.path.join(backup_dir, safe_name))
    if not filepath.startswith(os.path.realpath(backup_dir)):
        raise HTTPException(status_code=400, detail="Ungueltiger Pfad")
    if not os.path.exists(filepath):
        raise HTTPException(status_code=404, detail="Backup nicht gefunden")
    os.remove(filepath)
    _audit_from_request(request, "backup_delete", "backup", details=safe_name)
    return {"status": "deleted", "filename": safe_name}


@app.get("/api/backup/db-stats")
def api_db_stats(request: Request):
    """Aktuelle Datenbank-Statistiken abrufen."""
    verify_dashboard_jwt(request)
    return get_db_stats()


# ════════════════════════════════════════════════════════════════════════════════
# RAW TABLE API (für Dashboard Datenbank-Editor)
# ════════════════════════════════════════════════════════════════════════════════

ALLOWED_TABLES = {
    "kunden", "liegenschaften", "leistungen", "kontakte",
    "arbeitsprotokolle", "fotos", "mail_config", "mail_vorlagen",
    "mail_historie", "mitarbeiter_profile", "mail_oauth", "map_annotations"
}
# audit_log bewusst NICHT in ALLOWED_TABLES — darf nicht über Raw-API editiert werden

# Tabellen die nur gelesen werden dürfen (kein UPDATE/DELETE über Raw-API)
_READ_ONLY_RAW_TABLES = {"audit_log"}

# Felder die in der Raw-Table API nicht angezeigt werden dürfen
_SENSITIVE_FIELDS = {"password_hash", "totp_secret", "access_token", "refresh_token", "client_secret", "smtp_pass"}

@app.get("/api/raw_table/{table}")
def get_raw_table(table: str, request: Request):
    verify_dashboard_jwt(request)
    _validate_table_name(table, ALLOWED_TABLES)
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(f"PRAGMA table_info({table})")
        columns = [{"name": row["name"], "type": row["type"], "notnull": row["notnull"], "pk": row["pk"]} for row in cursor.fetchall()]
        cursor.execute(f"SELECT * FROM {table} ORDER BY id DESC LIMIT 500")
        rows = []
        for row in cursor.fetchall():
            d = dict(row)
            # Sensible Felder maskieren
            for field in _SENSITIVE_FIELDS:
                if field in d and d[field]:
                    d[field] = "****"
            rows.append(d)
    return {"table": table, "columns": columns, "rows": rows, "count": len(rows)}

@app.get("/api/db/schema")
def get_db_schema(request: Request):
    """Gibt das komplette Datenbankschema zurück."""
    verify_dashboard_jwt(request)
    with get_db() as conn:
        tables = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name").fetchall()
        schema = {}
        for t in tables:
            name = t["name"]
            _validate_sql_identifier(name, "Tabellenname")
            cols = conn.execute(f"PRAGMA table_info({name})").fetchall()
            count = conn.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]
            indexes = conn.execute(f"PRAGMA index_list({name})").fetchall()
            schema[name] = {
                "columns": [{"name": c["name"], "type": c["type"], "notnull": bool(c["notnull"]), "pk": bool(c["pk"]), "default": c["dflt_value"]} for c in cols],
                "row_count": count,
                "indexes": [{"name": idx["name"], "unique": bool(idx["unique"])} for idx in indexes],
            }
    return {"db_path": DB_PATH, "db_size_kb": round(os.path.getsize(DB_PATH) / 1024, 1), "tables": schema}


@app.put("/api/raw_table/{table}/{row_id}")
def update_raw_row(table: str, row_id: int, request: Request, data: dict = Body(...)):
    verify_dashboard_jwt(request)
    _validate_table_name(table, ALLOWED_TABLES)
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(f"PRAGMA table_info({table})")
        valid_cols = {row["name"] for row in cursor.fetchall()}
        updates = {k: v for k, v in data.items() if k in valid_cols and k != "id"}
        if not updates:
            raise HTTPException(status_code=400, detail="Keine gültigen Felder zum Aktualisieren")
        _validate_column_names(list(updates.keys()), valid_cols)
        set_clause = ", ".join(f"{col} = ?" for col in updates.keys())
        values = list(updates.values()) + [row_id]
        cursor.execute(f"UPDATE {table} SET {set_clause} WHERE id = ?", values)
        conn.commit()

        # Verifikation: Daten direkt aus DB zurücklesen (nicht aus Cache)
        cursor.execute(f"SELECT * FROM {table} WHERE id = ?", (row_id,))
        verified_row = cursor.fetchone()
        if not verified_row:
            return {"ok": False, "error": "Zeile nach Update nicht mehr gefunden"}

        verified = dict(verified_row)
        mismatches = []
        for col, expected_val in updates.items():
            actual_val = str(verified.get(col, ""))
            if str(expected_val) != actual_val:
                mismatches.append({"field": col, "expected": str(expected_val), "actual": actual_val})

    _audit_from_request(request, "db_update", table, row_id, f"Felder: {', '.join(updates.keys())}")

    return {
        "ok": True,
        "updated": row_id,
        "verified": len(mismatches) == 0,
        "mismatches": mismatches,
        "db_path": DB_PATH,
        "storage": "SQLite WAL (persistent)",
    }

@app.delete("/api/raw_table/{table}/{row_id}")
def delete_raw_row(table: str, row_id: int, request: Request):
    verify_dashboard_jwt(request)
    _validate_table_name(table, ALLOWED_TABLES)
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(f"DELETE FROM {table} WHERE id = ?", (row_id,))
        conn.commit()
    return {"ok": True, "deleted": row_id}


# ─── SORTIERUNGSTOOL (DataMasterSort) ─────────────────────────────────────────
SORT_DB_PATH = os.path.join(os.path.dirname(DB_PATH), "DataMasterSort.db")


def _get_sort_db():
    """Verbindung zur Sortierungs-Kopie."""
    conn = sqlite3.connect(SORT_DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def _build_tree(conn):
    """Baut den kompletten Baum: Kunden → Liegenschaften → Leistungen + Kontakte."""
    kunden = [dict(r) for r in conn.execute("SELECT * FROM kunden ORDER BY name").fetchall()]
    liegenschaften = [dict(r) for r in conn.execute("SELECT * FROM liegenschaften ORDER BY belegenheit").fetchall()]
    leistungen = [dict(r) for r in conn.execute("SELECT * FROM leistungen ORDER BY kategorie, aufgabe").fetchall()]
    kontakte = [dict(r) for r in conn.execute("SELECT * FROM kontakte ORDER BY name").fetchall()]

    for k in kunden:
        k["liegenschaften"] = []
        k["kontakte"] = [c for c in kontakte if c["kunden_id"] == k["id"] and not c.get("liegenschaft_id")]
        k["_count_lieg"] = 0

    lieg_map = {}
    for l in liegenschaften:
        l["leistungen"] = [le for le in leistungen if le["liegenschaft_id"] == l["id"]]
        l["kontakte"] = [c for c in kontakte if c.get("liegenschaft_id") == l["id"]]
        l["_count_leist"] = len(l["leistungen"])
        lieg_map[l["id"]] = l

    for l in liegenschaften:
        for k in kunden:
            if l["kunden_id"] == k["id"]:
                k["liegenschaften"].append(l)
                k["_count_lieg"] += 1
                break

    return kunden


def _check_integrity(conn):
    """Prüft die Integrität der Sortierungs-DB."""
    checks = []

    # Alle Liegenschaften haben gültigen kunden_id
    orphan_lieg = conn.execute("""
        SELECT l.id, l.belegenheit FROM liegenschaften l
        LEFT JOIN kunden k ON l.kunden_id = k.id WHERE k.id IS NULL
    """).fetchall()
    checks.append({"name": "Liegenschaften ohne Kunde", "ok": len(orphan_lieg) == 0, "count": len(orphan_lieg),
                    "details": [dict(r) for r in orphan_lieg]})

    # Alle Leistungen haben gültige liegenschaft_id
    orphan_leist = conn.execute("""
        SELECT le.id, le.aufgabe FROM leistungen le
        LEFT JOIN liegenschaften l ON le.liegenschaft_id = l.id WHERE l.id IS NULL
    """).fetchall()
    checks.append({"name": "Leistungen ohne Liegenschaft", "ok": len(orphan_leist) == 0, "count": len(orphan_leist),
                    "details": [dict(r) for r in orphan_leist]})

    # Alle Kontakte haben gültigen kunden_id
    orphan_kont = conn.execute("""
        SELECT c.id, c.name FROM kontakte c
        LEFT JOIN kunden k ON c.kunden_id = k.id WHERE k.id IS NULL
    """).fetchall()
    checks.append({"name": "Kontakte ohne Kunde", "ok": len(orphan_kont) == 0, "count": len(orphan_kont),
                    "details": [dict(r) for r in orphan_kont]})

    # Datensatz-Zählung
    counts = {
        "kunden": conn.execute("SELECT COUNT(*) FROM kunden").fetchone()[0],
        "liegenschaften": conn.execute("SELECT COUNT(*) FROM liegenschaften").fetchone()[0],
        "leistungen": conn.execute("SELECT COUNT(*) FROM leistungen").fetchone()[0],
        "kontakte": conn.execute("SELECT COUNT(*) FROM kontakte").fetchone()[0],
    }

    all_ok = all(c["ok"] for c in checks)
    return {"ok": all_ok, "checks": checks, "counts": counts}


class SortMoveRequest(BaseModel):
    type: str  # liegenschaft, leistung, kontakt
    id: int
    new_parent_id: int


@app.post("/api/sort/init")
def sort_init(request: Request):
    """Erstellt eine Kopie der DB und gibt den Baum zurück."""
    verify_dashboard_jwt(request)
    # SQLite Backup API
    src = sqlite3.connect(DB_PATH)
    if os.path.exists(SORT_DB_PATH):
        os.remove(SORT_DB_PATH)
    dst = sqlite3.connect(SORT_DB_PATH)
    src.backup(dst)
    src.close()
    dst.close()

    conn = _get_sort_db()
    tree = _build_tree(conn)
    check = _check_integrity(conn)
    conn.close()

    _audit_from_request(request, "sort_init", "DataMasterSort", details="Kopie erstellt")
    return {"tree": tree, "check": check, "status": "initialized"}


@app.get("/api/sort/tree")
def sort_tree(request: Request):
    """Liest den Baum aus der Sortierungs-DB."""
    verify_dashboard_jwt(request)
    if not os.path.exists(SORT_DB_PATH):
        raise HTTPException(status_code=404, detail="Sortierungs-DB nicht initialisiert. Bitte zuerst 'Initialisieren' klicken.")
    conn = _get_sort_db()
    tree = _build_tree(conn)
    check = _check_integrity(conn)
    conn.close()
    return {"tree": tree, "check": check}


@app.put("/api/sort/move")
def sort_move(body: SortMoveRequest, request: Request):
    """Verschiebt ein Element in der Sortierungs-DB."""
    verify_dashboard_jwt(request)
    if not os.path.exists(SORT_DB_PATH):
        raise HTTPException(status_code=404, detail="Sortierungs-DB nicht initialisiert.")

    conn = _get_sort_db()
    try:
        if body.type == "liegenschaft":
            # Prüfe ob Ziel-Kunde existiert
            target = conn.execute("SELECT id, name FROM kunden WHERE id = ?", (body.new_parent_id,)).fetchone()
            if not target:
                raise HTTPException(status_code=400, detail=f"Ziel-Kunde {body.new_parent_id} nicht gefunden")
            old = conn.execute("SELECT kunden_id, belegenheit FROM liegenschaften WHERE id = ?", (body.id,)).fetchone()
            if not old:
                raise HTTPException(status_code=404, detail=f"Liegenschaft {body.id} nicht gefunden")
            conn.execute("UPDATE liegenschaften SET kunden_id = ? WHERE id = ?", (body.new_parent_id, body.id))
            detail = f"Liegenschaft '{old['belegenheit']}' → Kunde '{target['name']}'"

        elif body.type == "leistung":
            target = conn.execute("SELECT id, belegenheit FROM liegenschaften WHERE id = ?", (body.new_parent_id,)).fetchone()
            if not target:
                raise HTTPException(status_code=400, detail=f"Ziel-Liegenschaft {body.new_parent_id} nicht gefunden")
            old = conn.execute("SELECT liegenschaft_id, aufgabe FROM leistungen WHERE id = ?", (body.id,)).fetchone()
            if not old:
                raise HTTPException(status_code=404, detail=f"Leistung {body.id} nicht gefunden")
            conn.execute("UPDATE leistungen SET liegenschaft_id = ? WHERE id = ?", (body.new_parent_id, body.id))
            detail = f"Leistung '{old['aufgabe']}' → Liegenschaft '{target['belegenheit']}'"

        elif body.type == "kontakt":
            # Kontakt kann zu Kunde oder Liegenschaft verschoben werden
            # Prüfe ob new_parent_id ein Kunde ist
            kunde = conn.execute("SELECT id, name FROM kunden WHERE id = ?", (body.new_parent_id,)).fetchone()
            if kunde:
                conn.execute("UPDATE kontakte SET kunden_id = ?, liegenschaft_id = NULL WHERE id = ?", (body.new_parent_id, body.id))
                detail = f"Kontakt → Kunde '{kunde['name']}'"
            else:
                # Vielleicht eine Liegenschaft
                lieg = conn.execute("SELECT id, belegenheit, kunden_id FROM liegenschaften WHERE id = ?", (body.new_parent_id,)).fetchone()
                if not lieg:
                    raise HTTPException(status_code=400, detail=f"Ziel {body.new_parent_id} nicht gefunden")
                conn.execute("UPDATE kontakte SET kunden_id = ?, liegenschaft_id = ? WHERE id = ?",
                             (lieg["kunden_id"], body.new_parent_id, body.id))
                detail = f"Kontakt → Liegenschaft '{lieg['belegenheit']}'"
        else:
            raise HTTPException(status_code=400, detail=f"Unbekannter Typ: {body.type}")

        conn.commit()
        check = _check_integrity(conn)
        conn.close()

        _audit_from_request(request, "sort_move", "DataMasterSort", body.id, detail)
        return {"ok": True, "detail": detail, "check": check}

    except HTTPException:
        conn.close()
        raise
    except Exception as e:
        conn.close()
        logger.error(f"Interner Fehler: {e}")
        raise HTTPException(status_code=500, detail="Interner Serverfehler")


@app.get("/api/sort/check")
def sort_check(request: Request):
    """Integritäts-Check der Sortierungs-DB."""
    verify_dashboard_jwt(request)
    if not os.path.exists(SORT_DB_PATH):
        raise HTTPException(status_code=404, detail="Sortierungs-DB nicht initialisiert.")
    conn = _get_sort_db()
    check = _check_integrity(conn)
    conn.close()
    return check


@app.get("/api/sort/diff")
def sort_diff(request: Request):
    """Zeigt Unterschiede zwischen Original und Kopie."""
    verify_dashboard_jwt(request)
    if not os.path.exists(SORT_DB_PATH):
        raise HTTPException(status_code=404, detail="Sortierungs-DB nicht initialisiert.")

    orig = sqlite3.connect(DB_PATH)
    orig.row_factory = sqlite3.Row
    copy = _get_sort_db()

    diffs = []

    # Liegenschaften: kunden_id geändert?
    for row in copy.execute("SELECT id, kunden_id, belegenheit FROM liegenschaften").fetchall():
        orig_row = orig.execute("SELECT kunden_id FROM liegenschaften WHERE id = ?", (row["id"],)).fetchone()
        if orig_row and orig_row["kunden_id"] != row["kunden_id"]:
            old_kunde = orig.execute("SELECT name FROM kunden WHERE id = ?", (orig_row["kunden_id"],)).fetchone()
            new_kunde = copy.execute("SELECT name FROM kunden WHERE id = ?", (row["kunden_id"],)).fetchone()
            diffs.append({
                "type": "liegenschaft", "id": row["id"], "name": row["belegenheit"],
                "field": "kunden_id",
                "old_value": old_kunde["name"] if old_kunde else str(orig_row["kunden_id"]),
                "new_value": new_kunde["name"] if new_kunde else str(row["kunden_id"]),
            })

    # Leistungen: liegenschaft_id geändert?
    for row in copy.execute("SELECT id, liegenschaft_id, aufgabe FROM leistungen").fetchall():
        orig_row = orig.execute("SELECT liegenschaft_id FROM leistungen WHERE id = ?", (row["id"],)).fetchone()
        if orig_row and orig_row["liegenschaft_id"] != row["liegenschaft_id"]:
            old_lieg = orig.execute("SELECT belegenheit FROM liegenschaften WHERE id = ?", (orig_row["liegenschaft_id"],)).fetchone()
            new_lieg = copy.execute("SELECT belegenheit FROM liegenschaften WHERE id = ?", (row["liegenschaft_id"],)).fetchone()
            diffs.append({
                "type": "leistung", "id": row["id"], "name": row["aufgabe"],
                "field": "liegenschaft_id",
                "old_value": old_lieg["belegenheit"] if old_lieg else str(orig_row["liegenschaft_id"]),
                "new_value": new_lieg["belegenheit"] if new_lieg else str(row["liegenschaft_id"]),
            })

    # Kontakte: kunden_id oder liegenschaft_id geändert?
    for row in copy.execute("SELECT id, kunden_id, liegenschaft_id, name FROM kontakte").fetchall():
        orig_row = orig.execute("SELECT kunden_id, liegenschaft_id FROM kontakte WHERE id = ?", (row["id"],)).fetchone()
        if orig_row and (orig_row["kunden_id"] != row["kunden_id"] or orig_row["liegenschaft_id"] != row["liegenschaft_id"]):
            diffs.append({
                "type": "kontakt", "id": row["id"], "name": row["name"],
                "field": "zuordnung",
                "old_value": f"Kunde {orig_row['kunden_id']}, Lieg {orig_row['liegenschaft_id']}",
                "new_value": f"Kunde {row['kunden_id']}, Lieg {row['liegenschaft_id']}",
            })

    orig.close()
    copy.close()
    return {"count": len(diffs), "diffs": diffs}


@app.post("/api/sort/apply")
def sort_apply(request: Request):
    """Übernimmt die Sortierungs-DB in die Original-DB."""
    verify_dashboard_jwt(request)
    if not os.path.exists(SORT_DB_PATH):
        raise HTTPException(status_code=404, detail="Sortierungs-DB nicht initialisiert.")

    # Erst Diff prüfen
    copy = _get_sort_db()
    check = _check_integrity(copy)
    if not check["ok"]:
        copy.close()
        raise HTTPException(status_code=400, detail="Integritätsprüfung fehlgeschlagen. Bitte Fehler beheben.")

    # Backup der Original-DB erstellen
    from backend.backup import create_backup
    try:
        create_backup(DB_PATH, note="Vor Sortierungs-Übernahme")
    except Exception:
        pass  # Backup-Fehler sollte nicht blockieren

    # Alle Änderungen übernehmen (Zuordnungen + Feld-Inhalte)
    orig = sqlite3.connect(DB_PATH)
    orig.row_factory = sqlite3.Row

    changes = 0

    # Hilfsfunktion: Vergleiche alle Felder einer Tabelle
    _SYNC_TABLES = {"kunden", "liegenschaften", "leistungen", "kontakte"}
    def sync_table(table):
        nonlocal changes
        if table not in _SYNC_TABLES:
            return
        _validate_sql_identifier(table, "Tabellenname")
        copy_rows = copy.execute(f"SELECT * FROM {table}").fetchall()
        for crow in copy_rows:
            orow = orig.execute(f"SELECT * FROM {table} WHERE id = ?", (crow["id"],)).fetchone()
            if not orow:
                continue
            updates = {}
            # Spalten gegen DB validieren
            valid_cols_sync = {r[1] for r in orig.execute(f"PRAGMA table_info({table})").fetchall()}
            for key in crow.keys():
                if key == "id":
                    continue
                if key not in valid_cols_sync:
                    continue
                if str(crow[key] or '') != str(orow[key] or ''):
                    updates[key] = crow[key]
            if updates:
                for col in updates.keys():
                    _validate_sql_identifier(col, "Spaltenname")
                set_clause = ", ".join(f"{col} = ?" for col in updates.keys())
                orig.execute(f"UPDATE {table} SET {set_clause} WHERE id = ?", list(updates.values()) + [crow["id"]])
                changes += 1

    sync_table("kunden")
    sync_table("liegenschaften")
    sync_table("leistungen")
    sync_table("kontakte")

    orig.commit()
    orig.close()
    copy.close()

    _audit_from_request(request, "sort_apply", "DataMasterSort", details=f"{changes} Änderungen übernommen")
    return {"ok": True, "changes": changes, "message": f"{changes} Zuordnungen in die Original-DB übernommen."}


class SortEditRequest(BaseModel):
    type: str  # kunde, liegenschaft, leistung, kontakt
    id: int
    fields: dict


@app.put("/api/sort/edit")
def sort_edit(body: SortEditRequest, request: Request):
    """Bearbeitet ein Element in der Sortierungs-DB."""
    verify_dashboard_jwt(request)
    if not os.path.exists(SORT_DB_PATH):
        raise HTTPException(status_code=404, detail="Sortierungs-DB nicht initialisiert.")

    table_map = {"kunde": "kunden", "liegenschaft": "liegenschaften", "leistung": "leistungen", "kontakt": "kontakte"}
    table = table_map.get(body.type)
    if not table:
        raise HTTPException(status_code=400, detail=f"Unbekannter Typ: {body.type}")

    _validate_sql_identifier(table, "Tabellenname")
    conn = _get_sort_db()
    try:
        # Gültige Spalten prüfen
        valid_cols = {r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
        updates = {k: v for k, v in body.fields.items() if k in valid_cols and k != "id"}
        if not updates:
            raise HTTPException(status_code=400, detail="Keine gültigen Felder")
        _validate_column_names(list(updates.keys()), valid_cols)

        set_clause = ", ".join(f"{col} = ?" for col in updates.keys())
        values = list(updates.values()) + [body.id]
        conn.execute(f"UPDATE {table} SET {set_clause} WHERE id = ?", values)
        conn.commit()

        # Aktualisierte Zeile zurücklesen
        row = conn.execute(f"SELECT * FROM {table} WHERE id = ?", (body.id,)).fetchone()
        conn.close()

        _audit_from_request(request, "sort_edit", table, body.id, f"Felder: {', '.join(updates.keys())}")
        return {"ok": True, "updated": body.id, "row": dict(row) if row else None}
    except HTTPException:
        conn.close()
        raise
    except Exception as e:
        conn.close()
        logger.error(f"Interner Fehler: {e}")
        raise HTTPException(status_code=500, detail="Interner Serverfehler")


class SortCreateRequest(BaseModel):
    type: str  # kunde, liegenschaft, leistung, kontakt
    parent_id: int = 0
    fields: dict = {}


@app.post("/api/sort/create")
def sort_create(body: SortCreateRequest, request: Request):
    """Erstellt ein neues Element in der Sortierungs-DB."""
    verify_dashboard_jwt(request)
    if not os.path.exists(SORT_DB_PATH):
        raise HTTPException(status_code=404, detail="Sortierungs-DB nicht initialisiert.")

    conn = _get_sort_db()
    try:
        if body.type == "kunde":
            name = body.fields.get("name", "Neuer Kunde")
            conn.execute("INSERT INTO kunden (name) VALUES (?)", (name,))
        elif body.type == "liegenschaft":
            if not body.parent_id:
                raise HTTPException(status_code=400, detail="parent_id (kunden_id) erforderlich")
            bel = body.fields.get("belegenheit", "Neue Liegenschaft")
            conn.execute("INSERT INTO liegenschaften (kunden_id, belegenheit) VALUES (?, ?)", (body.parent_id, bel))
        elif body.type == "leistung":
            if not body.parent_id:
                raise HTTPException(status_code=400, detail="parent_id (liegenschaft_id) erforderlich")
            aufgabe = body.fields.get("aufgabe", "Neue Aufgabe")
            kategorie = body.fields.get("kategorie", "")
            conn.execute("INSERT INTO leistungen (liegenschaft_id, aufgabe, kategorie) VALUES (?, ?, ?)", (body.parent_id, aufgabe, kategorie))
        elif body.type == "kontakt":
            if not body.parent_id:
                raise HTTPException(status_code=400, detail="parent_id (kunden_id) erforderlich")
            name = body.fields.get("name", "Neuer Kontakt")
            conn.execute("INSERT INTO kontakte (kunden_id, name) VALUES (?, ?)", (body.parent_id, name))
        else:
            raise HTTPException(status_code=400, detail=f"Unbekannter Typ: {body.type}")

        conn.commit()
        new_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
        check = _check_integrity(conn)
        conn.close()

        _audit_from_request(request, "sort_create", body.type, new_id)
        return {"ok": True, "id": new_id, "check": check}
    except HTTPException:
        conn.close()
        raise
    except Exception as e:
        conn.close()
        logger.error(f"Interner Fehler: {e}")
        raise HTTPException(status_code=500, detail="Interner Serverfehler")


class SortBulkEditRequest(BaseModel):
    kategorie: str
    aufgabe: str
    kunden_id: int
    fields: dict  # z.B. {"aufgabe": "Neuer Name", "soll_frequenz": "2x jährlich"}


@app.put("/api/sort/bulk-edit")
def sort_bulk_edit(body: SortBulkEditRequest, request: Request):
    """Ändert alle Leistungen mit gleicher Aufgabe+Kategorie eines Kunden gleichzeitig (Master-Edit)."""
    verify_dashboard_jwt(request)
    if not os.path.exists(SORT_DB_PATH):
        raise HTTPException(status_code=404, detail="Sortierungs-DB nicht initialisiert.")

    conn = _get_sort_db()
    try:
        # Alle Leistungen dieses Kunden mit dieser Aufgabe+Kategorie finden
        rows = conn.execute("""
            SELECT le.id FROM leistungen le
            JOIN liegenschaften l ON le.liegenschaft_id = l.id
            WHERE l.kunden_id = ? AND le.aufgabe = ? AND le.kategorie = ?
        """, (body.kunden_id, body.aufgabe, body.kategorie)).fetchall()

        if not rows:
            conn.close()
            raise HTTPException(status_code=404, detail="Keine passenden Leistungen gefunden")

        ids = [r["id"] for r in rows]

        # Gültige Spalten prüfen
        valid_cols = {r[1] for r in conn.execute("PRAGMA table_info(leistungen)").fetchall()}
        updates = {k: v for k, v in body.fields.items() if k in valid_cols and k not in ("id", "liegenschaft_id")}
        if not updates:
            conn.close()
            raise HTTPException(status_code=400, detail="Keine gültigen Felder")
        _validate_column_names(list(updates.keys()), valid_cols)

        set_clause = ", ".join(f"{col} = ?" for col in updates.keys())
        for lid in ids:
            conn.execute(f"UPDATE leistungen SET {set_clause} WHERE id = ?", list(updates.values()) + [lid])

        conn.commit()
        check = _check_integrity(conn)
        conn.close()

        detail = f"Master-Edit: '{body.aufgabe}' ({body.kategorie}) — {len(ids)} Einträge geändert, Felder: {', '.join(updates.keys())}"
        _audit_from_request(request, "sort_bulk_edit", "leistungen", None, detail)
        return {"ok": True, "count": len(ids), "detail": detail, "check": check}
    except HTTPException:
        conn.close()
        raise
    except Exception as e:
        conn.close()
        logger.error(f"Interner Fehler: {e}")
        raise HTTPException(status_code=500, detail="Interner Serverfehler")


@app.delete("/api/sort/delete")
def sort_delete(request: Request, type: str = "", id: int = 0):
    """Löscht ein Element in der Sortierungs-DB."""
    verify_dashboard_jwt(request)
    if not os.path.exists(SORT_DB_PATH):
        raise HTTPException(status_code=404, detail="Sortierungs-DB nicht initialisiert.")

    table_map = {"kunde": "kunden", "liegenschaft": "liegenschaften", "leistung": "leistungen", "kontakt": "kontakte"}
    table = table_map.get(type)
    if not table:
        raise HTTPException(status_code=400, detail=f"Unbekannter Typ: {type}")
    _validate_sql_identifier(table, "Tabellenname")

    conn = _get_sort_db()
    try:
        row = conn.execute(f"SELECT * FROM {table} WHERE id = ?", (id,)).fetchone()
        if not row:
            conn.close()
            raise HTTPException(status_code=404, detail=f"{type} #{id} nicht gefunden")

        name = dict(row).get("name") or dict(row).get("belegenheit") or dict(row).get("aufgabe") or str(id)

        # Abhängige Datensätze prüfen
        warning = ""
        if type == "kunde":
            lieg_count = conn.execute("SELECT COUNT(*) FROM liegenschaften WHERE kunden_id = ?", (id,)).fetchone()[0]
            if lieg_count > 0:
                conn.close()
                raise HTTPException(status_code=400, detail=f"Kunde hat noch {lieg_count} Liegenschaften. Bitte zuerst verschieben oder löschen.")
        elif type == "liegenschaft":
            leist_count = conn.execute("SELECT COUNT(*) FROM leistungen WHERE liegenschaft_id = ?", (id,)).fetchone()[0]
            if leist_count > 0:
                # Leistungen mit-löschen
                conn.execute("DELETE FROM leistungen WHERE liegenschaft_id = ?", (id,))
                warning = f" ({leist_count} Leistungen mit-gelöscht)"
            # Kontakte der Liegenschaft auf Kunden-Ebene verschieben
            conn.execute("UPDATE kontakte SET liegenschaft_id = NULL WHERE liegenschaft_id = ?", (id,))

        conn.execute(f"DELETE FROM {table} WHERE id = ?", (id,))
        conn.commit()

        check = _check_integrity(conn)
        conn.close()

        _audit_from_request(request, "sort_delete", table, id, f"Gelöscht: {name}")
        return {"ok": True, "deleted": id, "name": name, "warning": warning, "check": check}
    except HTTPException:
        conn.close()
        raise
    except Exception as e:
        conn.close()
        logger.error(f"Interner Fehler: {e}")
        raise HTTPException(status_code=500, detail="Interner Serverfehler")


@app.get("/api/sort/history")
def sort_history(request: Request):
    """Änderungshistorie der Sortierungs-DB (aus Audit-Log)."""
    verify_dashboard_jwt(request)
    with get_db() as conn:
        rows = conn.execute("""
            SELECT * FROM audit_log WHERE target = 'DataMasterSort' OR target IN ('kunden','liegenschaften','leistungen','kontakte')
            AND action LIKE 'sort_%'
            ORDER BY id DESC LIMIT 100
        """).fetchall()
    return {"entries": [dict(r) for r in rows]}


@app.post("/api/sort/reset")
def sort_reset(request: Request):
    """Verwirft die Sortierungs-DB und erstellt eine neue Kopie."""
    verify_dashboard_jwt(request)
    if os.path.exists(SORT_DB_PATH):
        os.remove(SORT_DB_PATH)
    return sort_init(request)


# ─── MAP ANNOTATIONS ENDPOINTS ────────────────────────────────────────────────

class MapAnnotationCreate(BaseModel):
    liegenschaft_id: int
    geojson: dict
    label: str = ""
    annotation_type: str
    style_json: dict = {}

class MapAnnotationUpdate(BaseModel):
    geojson: dict = None
    label: str = None
    style_json: dict = None

class MapPositionUpdate(BaseModel):
    latitude: float
    longitude: float


@app.get("/api/map_annotations/{liegenschaft_id}")
def get_map_annotations(liegenschaft_id: int):
    """Alle Annotationen für eine Liegenschaft (API-Key geschützt, kein JWT nötig)."""
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM map_annotations WHERE liegenschaft_id = ? ORDER BY id", (liegenschaft_id,)
        ).fetchall()
    result = []
    for r in rows:
        d = dict(r)
        try:
            d["geojson"] = json.loads(d["geojson"])
        except Exception:
            pass
        try:
            d["style_json"] = json.loads(d["style_json"])
        except Exception:
            d["style_json"] = {}
        result.append(d)
    return result


@app.get("/api/map_annotations_bulk")
def get_map_annotations_bulk(kunden_id: int = 0):
    """Alle Annotationen (optional gefiltert nach Kunde). API-Key geschützt."""
    with get_db() as conn:
        if kunden_id:
            rows = conn.execute("""
                SELECT ma.* FROM map_annotations ma
                JOIN liegenschaften l ON ma.liegenschaft_id = l.id
                WHERE l.kunden_id = ? ORDER BY ma.id
            """, (kunden_id,)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM map_annotations ORDER BY id").fetchall()
    result = []
    for r in rows:
        d = dict(r)
        try:
            d["geojson"] = json.loads(d["geojson"])
        except Exception:
            pass
        try:
            d["style_json"] = json.loads(d["style_json"])
        except Exception:
            d["style_json"] = {}
        result.append(d)
    return result


@app.post("/api/map_annotations")
def create_map_annotation(body: MapAnnotationCreate, request: Request):
    """Neue Annotation erstellen."""
    verify_dashboard_jwt(request)
    with get_db() as conn:
        # Prüfe ob Liegenschaft existiert
        exists = conn.execute("SELECT id FROM liegenschaften WHERE id = ?", (body.liegenschaft_id,)).fetchone()
        if not exists:
            raise HTTPException(status_code=404, detail="Liegenschaft nicht gefunden")
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO map_annotations (liegenschaft_id, geojson, label, annotation_type, style_json) VALUES (?, ?, ?, ?, ?)",
            (body.liegenschaft_id, json.dumps(body.geojson), body.label, body.annotation_type, json.dumps(body.style_json))
        )
        new_id = cursor.lastrowid
    return {"ok": True, "id": new_id}


@app.put("/api/map_annotations/{annotation_id}")
def update_map_annotation(annotation_id: int, body: MapAnnotationUpdate, request: Request):
    """Annotation bearbeiten (Geometrie, Stil, Label)."""
    verify_dashboard_jwt(request)
    with get_db() as conn:
        existing = conn.execute("SELECT id FROM map_annotations WHERE id = ?", (annotation_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Annotation nicht gefunden")
        updates = []
        params = []
        if body.geojson is not None:
            updates.append("geojson = ?")
            params.append(json.dumps(body.geojson))
        if body.label is not None:
            updates.append("label = ?")
            params.append(body.label)
        if body.style_json is not None:
            updates.append("style_json = ?")
            params.append(json.dumps(body.style_json))
        if updates:
            updates.append("updated_at = datetime('now')")
            params.append(annotation_id)
            conn.execute(f"UPDATE map_annotations SET {', '.join(updates)} WHERE id = ?", params)
    return {"ok": True, "updated": annotation_id}


@app.delete("/api/map_annotations/{annotation_id}")
def delete_map_annotation(annotation_id: int, request: Request):
    """Annotation löschen."""
    verify_dashboard_jwt(request)
    with get_db() as conn:
        existing = conn.execute("SELECT id, geojson, label, annotation_type, style_json, liegenschaft_id FROM map_annotations WHERE id = ?", (annotation_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Annotation nicht gefunden")
        deleted_data = dict(existing)
        conn.execute("DELETE FROM map_annotations WHERE id = ?", (annotation_id,))
    try:
        deleted_data["geojson"] = json.loads(deleted_data["geojson"])
        deleted_data["style_json"] = json.loads(deleted_data["style_json"])
    except Exception:
        pass
    return {"ok": True, "deleted": annotation_id, "data": deleted_data}


@app.put("/api/map_property_position/{liegenschaft_id}")
def update_map_property_position(liegenschaft_id: int, body: MapPositionUpdate, request: Request):
    """Liegenschaft-Position (Marker) aktualisieren."""
    verify_dashboard_jwt(request)
    # Plausibilitätsprüfung Hamburg-Region
    if not (53.3 <= body.latitude <= 53.8 and 9.5 <= body.longitude <= 10.5):
        raise HTTPException(status_code=400, detail="Koordinaten liegen außerhalb des erwarteten Bereichs (Hamburg)")
    with get_db() as conn:
        existing = conn.execute("SELECT id, latitude, longitude FROM liegenschaften WHERE id = ?", (liegenschaft_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Liegenschaft nicht gefunden")
        old_lat, old_lng = existing["latitude"], existing["longitude"]
        conn.execute("UPDATE liegenschaften SET latitude = ?, longitude = ? WHERE id = ?",
                     (body.latitude, body.longitude, liegenschaft_id))
    _audit_from_request(request, "position_moved", "liegenschaften", liegenschaft_id,
        f"Von ({old_lat},{old_lng}) nach ({body.latitude},{body.longitude})")
    return {"ok": True, "updated": liegenschaft_id,
            "old": {"latitude": old_lat, "longitude": old_lng},
            "new": {"latitude": body.latitude, "longitude": body.longitude}}


# ─── MONITORING ENDPOINTS (JWT-geschützt) ─────────────────────────────────────

@app.get("/api/monitoring/all")
def monitoring_all(request: Request):
    """Alle Monitoring-Daten in einem einzigen Call (statt 7 einzelne)."""
    verify_dashboard_jwt(request)
    return {
        "overview": _get_overview_data(),
        "services": _get_services_data(),
        "requests": _get_requests_data(50),
        "errors": _get_errors_data(50),
        "top_endpoints": _get_top_endpoints_data(),
        "active_tokens": _get_active_tokens_data(),
        "nginx": _get_nginx_data(),
    }


def _get_overview_data():
    uptime_sec = time.time() - _start_time
    days, rem = divmod(int(uptime_sec), 86400)
    hours, rem = divmod(rem, 3600)
    minutes, secs = divmod(rem, 60)
    disk = shutil.disk_usage("/")
    mem_info = {}
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                parts = line.split()
                if parts[0] in ("MemTotal:", "MemAvailable:", "MemFree:"):
                    mem_info[parts[0].rstrip(":")] = int(parts[1]) * 1024
    except Exception:
        pass
    cpu_load = [0, 0, 0]
    try:
        with open("/proc/loadavg") as f:
            parts = f.read().split()
            cpu_load = [float(parts[0]), float(parts[1]), float(parts[2])]
    except Exception:
        pass
    with _monitor_lock:
        counts = {**_request_counts, "by_method": dict(_request_counts["by_method"]),
                  "by_status": dict(_request_counts["by_status"])}
    return {
        "uptime": f"{days}d {hours}h {minutes}m {secs}s",
        "uptime_seconds": int(uptime_sec),
        "started_at": datetime.fromtimestamp(_start_time).isoformat(),
        "requests": counts,
        "system": {
            "cpu_load_1m": cpu_load[0], "cpu_load_5m": cpu_load[1], "cpu_load_15m": cpu_load[2],
            "memory_total_mb": round(mem_info.get("MemTotal", 0) / 1048576, 1),
            "memory_available_mb": round(mem_info.get("MemAvailable", 0) / 1048576, 1),
            "memory_used_percent": round(
                (1 - mem_info.get("MemAvailable", 0) / max(mem_info.get("MemTotal", 1), 1)) * 100, 1
            ) if mem_info.get("MemTotal") else 0,
            "disk_total_gb": round(disk.total / (1024**3), 1),
            "disk_used_gb": round(disk.used / (1024**3), 1),
            "disk_free_gb": round(disk.free / (1024**3), 1),
            "disk_used_percent": round(disk.used / max(disk.total, 1) * 100, 1),
        }
    }

def _get_requests_data(limit=100):
    limit = min(limit, 500)
    with _monitor_lock:
        entries = list(_request_log)[-limit:]
    entries.reverse()
    return {"count": len(entries), "requests": entries}

def _get_errors_data(limit=100):
    limit = min(limit, 200)
    with _monitor_lock:
        entries = list(_error_log)[-limit:]
    entries.reverse()
    return {"count": len(entries), "errors": entries}

def _get_top_endpoints_data():
    with _monitor_lock:
        by_path = dict(_request_counts["by_path"])
    sorted_paths = sorted(by_path.items(), key=lambda x: x[1], reverse=True)[:30]
    return {"endpoints": [{"path": p, "count": c} for p, c in sorted_paths]}

def _get_active_tokens_data():
    with get_db() as conn:
        tokens = conn.execute("""
            SELECT id, mitarbeiter_name, token_type, is_active, created_at, last_used
            FROM mobile_tokens ORDER BY last_used DESC NULLS LAST, created_at DESC
        """).fetchall()
    return {
        "total": len(tokens),
        "active": sum(1 for t in tokens if t["is_active"]),
        "tokens": [dict(t) for t in tokens]
    }

def _get_nginx_data():
    import subprocess
    result = {"running": False, "connections": None, "config_test": None}
    try:
        proc = subprocess.run(["pgrep", "-c", "nginx"], capture_output=True, text=True, timeout=5)
        result["running"] = proc.returncode == 0
        result["worker_count"] = int(proc.stdout.strip()) if proc.returncode == 0 else 0
    except Exception:
        pass
    try:
        proc = subprocess.run(["nginx", "-t"], capture_output=True, text=True, timeout=5)
        result["config_test"] = "ok" if proc.returncode == 0 else proc.stderr.strip()
    except Exception:
        pass
    try:
        proc = subprocess.run(["ss", "-tlnp"], capture_output=True, text=True, timeout=5)
        nginx_ports = [line.strip() for line in proc.stdout.splitlines() if "nginx" in line]
        result["listening_ports"] = nginx_ports
    except Exception:
        pass
    return result

def _get_services_data():
    import subprocess
    services = [
        {"name": "Backend API", "port": 8510, "url": "http://127.0.0.1:8510/api/healthcheck"},
        {"name": "Mobile App", "port": 5173, "url": "http://127.0.0.1:5173"},
        {"name": "React Dashboard", "port": 5174, "url": "http://127.0.0.1:5174"},
    ]
    for svc in services:
        try:
            import urllib.request
            req = urllib.request.Request(svc["url"], method="GET")
            with urllib.request.urlopen(req, timeout=3) as resp:
                svc["status"] = "online"
                svc["http_status"] = resp.status
        except Exception as e:
            svc["status"] = "offline"
            svc["http_status"] = None
            svc["error"] = str(e)[:100]
        del svc["url"]
    try:
        proc = subprocess.run(["pgrep", "-c", "nginx"], capture_output=True, text=True, timeout=5)
        services.append({"name": "Nginx", "port": 443,
            "status": "online" if proc.returncode == 0 else "offline", "http_status": None})
    except Exception:
        services.append({"name": "Nginx", "port": 443, "status": "unknown", "http_status": None})
    return {"services": services}


@app.get("/api/monitoring/security")
def monitoring_security(request: Request):
    """CrowdSec Sicherheitsdaten: Angriffe, Sperren, Herkunftsländer."""
    verify_dashboard_jwt(request)
    import subprocess

    result = {"alerts": [], "decisions": [], "stats_by_country": {}, "stats_by_reason": {}, "total_alerts": 0, "active_bans": 0}

    # Aktive Sperren
    try:
        proc = subprocess.run(
            ["cscli", "decisions", "list", "-o", "json"],
            capture_output=True, text=True, timeout=10
        )
        if proc.returncode == 0 and proc.stdout.strip():
            decisions = json.loads(proc.stdout)
            if decisions:
                result["decisions"] = [{
                    "id": d.get("id"),
                    "ip": d.get("value"),
                    "reason": d.get("scenario"),
                    "action": d.get("type"),
                    "country": d.get("origin", {}).get("country", "") if isinstance(d.get("origin"), dict) else "",
                    "duration": d.get("duration"),
                    "created_at": d.get("created_at", ""),
                } for d in (decisions if isinstance(decisions, list) else [])]
                result["active_bans"] = len(result["decisions"])
    except Exception:
        pass

    # Alerts (letzte Angriffe) — cscli alerts list als text parsen
    try:
        proc = subprocess.run(
            ["cscli", "alerts", "list", "--limit", "50", "-o", "json"],
            capture_output=True, text=True, timeout=10
        )
        if proc.returncode == 0 and proc.stdout.strip():
            alerts = json.loads(proc.stdout)
            if alerts and isinstance(alerts, list):
                for a in alerts:
                    country = ""
                    as_info = ""
                    ip = ""
                    if a.get("source"):
                        country = a["source"].get("cn", "")
                        as_info = a["source"].get("as_name", "")
                        ip = a["source"].get("ip") or a["source"].get("value", "")
                    alert_entry = {
                        "id": a.get("id"),
                        "ip": ip,
                        "reason": a.get("scenario", ""),
                        "country": country,
                        "as_info": as_info,
                        "events_count": a.get("events_count", 0),
                        "created_at": a.get("created_at", ""),
                        "has_decision": bool(a.get("decisions")),
                    }
                    result["alerts"].append(alert_entry)

                    # Statistik nach Land
                    if country:
                        result["stats_by_country"][country] = result["stats_by_country"].get(country, 0) + 1
                    # Statistik nach Angriffstyp
                    reason_short = (a.get("scenario") or "").replace("crowdsecurity/", "")
                    if reason_short:
                        result["stats_by_reason"][reason_short] = result["stats_by_reason"].get(reason_short, 0) + 1

                result["total_alerts"] = len(alerts)
    except Exception:
        pass

    # Sortierte Listen
    result["top_countries"] = sorted(
        [{"country": k, "count": v} for k, v in result["stats_by_country"].items()],
        key=lambda x: -x["count"]
    )
    result["top_reasons"] = sorted(
        [{"reason": k, "count": v} for k, v in result["stats_by_reason"].items()],
        key=lambda x: -x["count"]
    )

    return result


@app.get("/api/monitoring/overview")
def monitoring_overview(request: Request):
    verify_dashboard_jwt(request)
    return _get_overview_data()

@app.get("/api/monitoring/requests")
def monitoring_requests(request: Request, limit: int = 100):
    verify_dashboard_jwt(request)
    return _get_requests_data(limit)

@app.get("/api/monitoring/errors")
def monitoring_errors(request: Request, limit: int = 100):
    verify_dashboard_jwt(request)
    return _get_errors_data(limit)

@app.get("/api/monitoring/top-endpoints")
def monitoring_top_endpoints(request: Request):
    verify_dashboard_jwt(request)
    return _get_top_endpoints_data()

@app.get("/api/monitoring/active-tokens")
def monitoring_active_tokens(request: Request):
    verify_dashboard_jwt(request)
    return _get_active_tokens_data()

@app.get("/api/monitoring/nginx")
def monitoring_nginx(request: Request):
    verify_dashboard_jwt(request)
    return _get_nginx_data()

@app.get("/api/monitoring/services")
def monitoring_services(request: Request):
    verify_dashboard_jwt(request)
    return _get_services_data()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host="0.0.0.0", port=8510)
