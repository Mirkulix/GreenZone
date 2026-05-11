"""
Gartenpflege Backup System
===========================
Automatische und manuelle Backups der SQLite-Datenbank + Fotos.

Features:
- Hot-Backup (waehrend das System laeuft, dank SQLite WAL)
- Automatische Rotation (max. Anzahl Backups konfigurierbar)
- Komprimierung (ZIP)
- Backup-Verifizierung (Integritaetscheck)
- API-Endpunkte fuer manuelles Backup + Restore
- Backup-Historie mit Metadaten
"""

import sqlite3
import os
import shutil
import zipfile
import json
import hashlib
from datetime import datetime, timedelta
from pathlib import Path
from cryptography.fernet import Fernet

# Konfiguration
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(PROJECT_ROOT, "data", "Master.db")
UPLOAD_DIR = os.path.join(PROJECT_ROOT, "uploads", "fotos")
BACKUP_DIR = os.path.join(PROJECT_ROOT, "backups")
BACKUP_LOG = os.path.join(BACKUP_DIR, "backup_log.json")

# Defaults
MAX_BACKUPS = 30          # Maximale Anzahl Backups behalten
INCLUDE_PHOTOS = True     # Fotos mit sichern

# Verschlüsselungskey aus .env laden
_env_path = os.path.join(PROJECT_ROOT, ".env")
_ENCRYPT_KEY = None
if os.path.exists(_env_path):
    with open(_env_path, 'r') as f:
        for line in f:
            line = line.strip()
            if line.startswith("ENCRYPT_KEY="):
                _ENCRYPT_KEY = line.split("=", 1)[1].strip()
                break


def ensure_backup_dir():
    """Erstellt das Backup-Verzeichnis falls noetig."""
    os.makedirs(BACKUP_DIR, exist_ok=True)


def get_db_stats():
    """Liefert Statistiken zur aktuellen Datenbank."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    stats = {}
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")
    tables = [row[0] for row in cursor.fetchall()]

    for table in tables:
        cursor.execute(f"SELECT COUNT(*) FROM [{table}]")
        stats[table] = cursor.fetchone()[0]

    # DB Groesse
    stats["_db_size_bytes"] = os.path.getsize(DB_PATH)
    stats["_db_size_mb"] = round(stats["_db_size_bytes"] / 1024 / 1024, 2)

    # Foto-Anzahl auf Festplatte
    if os.path.exists(UPLOAD_DIR):
        foto_files = [f for f in os.listdir(UPLOAD_DIR) if not f.startswith('.')]
        stats["_foto_files"] = len(foto_files)
        stats["_foto_size_mb"] = round(sum(
            os.path.getsize(os.path.join(UPLOAD_DIR, f))
            for f in foto_files
        ) / 1024 / 1024, 2)
    else:
        stats["_foto_files"] = 0
        stats["_foto_size_mb"] = 0

    conn.close()
    stats["tables"] = {table: stats[table] for table in tables}
    stats["db_size_mb"] = stats["_db_size_mb"]
    stats["db_size_bytes"] = stats["_db_size_bytes"]
    return stats


def file_checksum(filepath):
    """Berechnet SHA256-Checksumme einer Datei."""
    sha256 = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            sha256.update(chunk)
    return sha256.hexdigest()


def create_backup(include_photos=True, note=""):
    """Erstellt ein vollstaendiges Backup (DB + optional Fotos).

    Returns:
        dict mit Backup-Infos (pfad, groesse, checksumme, stats)
    """
    ensure_backup_dir()

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_name = f"gartenpflege_backup_{timestamp}"
    zip_path = os.path.join(BACKUP_DIR, f"{backup_name}.zip")

    # Hot-Backup der SQLite DB (WAL-safe)
    temp_db = os.path.join(BACKUP_DIR, f"_temp_{timestamp}.db")

    try:
        # SQLite Online Backup API - sicher waehrend laufendem Betrieb
        source = sqlite3.connect(DB_PATH)
        dest = sqlite3.connect(temp_db)
        source.backup(dest)
        dest.close()
        source.close()

        # Integritaetscheck auf Backup
        check_conn = sqlite3.connect(temp_db)
        result = check_conn.execute("PRAGMA integrity_check").fetchone()[0]
        check_conn.close()

        if result != "ok":
            raise Exception(f"Integritaetscheck fehlgeschlagen: {result}")

        # ZIP erstellen
        with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
            # Datenbank
            zf.write(temp_db, "Master.db")

            # Fotos
            foto_count = 0
            if include_photos and os.path.exists(UPLOAD_DIR):
                for foto in os.listdir(UPLOAD_DIR):
                    if foto.startswith('.'):
                        continue
                    foto_path = os.path.join(UPLOAD_DIR, foto)
                    if os.path.isfile(foto_path):
                        zf.write(foto_path, f"fotos/{foto}")
                        foto_count += 1

            # Metadaten
            stats = get_db_stats()
            meta = {
                "backup_name": backup_name,
                "timestamp": datetime.now().isoformat(),
                "note": note,
                "include_photos": include_photos,
                "foto_count": foto_count,
                "db_stats": {k: v for k, v in stats.items() if not k.startswith("_foto")},
                "db_size_mb": stats["_db_size_mb"],
                "system_version": "1.0.0"
            }
            zf.writestr("backup_meta.json", json.dumps(meta, indent=2, ensure_ascii=False))

        # Backup verschlüsseln wenn ENCRYPT_KEY vorhanden
        encrypted = False
        if _ENCRYPT_KEY:
            fernet = Fernet(_ENCRYPT_KEY.encode())
            with open(zip_path, 'rb') as f:
                zip_data = f.read()
            encrypted_data = fernet.encrypt(zip_data)
            enc_path = zip_path + ".enc"
            with open(enc_path, 'wb') as f:
                f.write(encrypted_data)
            os.remove(zip_path)
            os.rename(enc_path, zip_path)
            encrypted = True

        # Checksumme
        checksum = file_checksum(zip_path)
        zip_size = os.path.getsize(zip_path)

        # Backup-Log aktualisieren
        log_entry = {
            "filename": f"{backup_name}.zip",
            "timestamp": datetime.now().isoformat(),
            "size_bytes": zip_size,
            "size_mb": round(zip_size / 1024 / 1024, 2),
            "checksum_sha256": checksum,
            "include_photos": include_photos,
            "foto_count": foto_count,
            "note": note,
            "db_stats": stats,
            "integrity": "ok",
            "encrypted": encrypted
        }
        _append_log(log_entry)

        return log_entry

    finally:
        # Temp-DB aufraumen
        if os.path.exists(temp_db):
            os.remove(temp_db)


def restore_backup(backup_filename):
    """Stellt ein Backup wieder her.

    ACHTUNG: Ueberschreibt die aktuelle Datenbank und Fotos!

    Args:
        backup_filename: Name der ZIP-Datei im Backup-Verzeichnis

    Returns:
        dict mit Restore-Infos
    """
    zip_path = os.path.join(BACKUP_DIR, backup_filename)

    if not os.path.exists(zip_path):
        raise FileNotFoundError(f"Backup nicht gefunden: {backup_filename}")

    # Sicherheits-Backup vor Restore
    safety_backup = create_backup(include_photos=True, note="Auto-Backup vor Restore")

    temp_dir = os.path.join(BACKUP_DIR, "_restore_temp")
    os.makedirs(temp_dir, exist_ok=True)

    try:
        # Entschlüsseln wenn nötig
        actual_zip = zip_path
        if _ENCRYPT_KEY:
            try:
                fernet = Fernet(_ENCRYPT_KEY.encode())
                with open(zip_path, 'rb') as f:
                    data = f.read()
                decrypted = fernet.decrypt(data)
                actual_zip = os.path.join(temp_dir, "decrypted.zip")
                with open(actual_zip, 'wb') as f:
                    f.write(decrypted)
            except Exception:
                # Nicht verschlüsselt oder anderer Key — versuche direkt als ZIP
                actual_zip = zip_path

        # ZIP entpacken
        with zipfile.ZipFile(actual_zip, 'r') as zf:
            zf.extractall(temp_dir)

        # Integritaet pruefen
        restored_db = os.path.join(temp_dir, "Master.db")
        if not os.path.exists(restored_db):
            raise FileNotFoundError("Master.db nicht im Backup gefunden")

        check_conn = sqlite3.connect(restored_db)
        result = check_conn.execute("PRAGMA integrity_check").fetchone()[0]
        check_conn.close()

        if result != "ok":
            raise Exception(f"Backup-Integritaet fehlgeschlagen: {result}")

        # Datenbank ersetzen
        shutil.copy2(restored_db, DB_PATH)

        # WAL-Modus erneut aktivieren
        conn = sqlite3.connect(DB_PATH)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.execute("PRAGMA busy_timeout=30000")
        conn.commit()
        conn.close()

        # Fotos wiederherstellen
        fotos_dir = os.path.join(temp_dir, "fotos")
        restored_photos = 0
        if os.path.exists(fotos_dir):
            os.makedirs(UPLOAD_DIR, exist_ok=True)
            for foto in os.listdir(fotos_dir):
                src = os.path.join(fotos_dir, foto)
                dst = os.path.join(UPLOAD_DIR, foto)
                shutil.copy2(src, dst)
                restored_photos += 1

        # Metadaten lesen
        meta_path = os.path.join(temp_dir, "backup_meta.json")
        meta = {}
        if os.path.exists(meta_path):
            with open(meta_path, 'r', encoding='utf-8') as f:
                meta = json.load(f)

        return {
            "status": "restored",
            "backup_file": backup_filename,
            "safety_backup": safety_backup["filename"],
            "restored_photos": restored_photos,
            "backup_meta": meta,
            "db_integrity": "ok"
        }

    finally:
        # Temp aufraumen
        if os.path.exists(temp_dir):
            shutil.rmtree(temp_dir)


def list_backups():
    """Listet alle vorhandenen Backups auf."""
    ensure_backup_dir()
    backups = []

    for f in sorted(os.listdir(BACKUP_DIR), reverse=True):
        if f.endswith('.zip') and f.startswith('gartenpflege_backup_'):
            filepath = os.path.join(BACKUP_DIR, f)
            size = os.path.getsize(filepath)

            # Metadaten aus ZIP lesen
            meta = {}
            try:
                with zipfile.ZipFile(filepath, 'r') as zf:
                    if "backup_meta.json" in zf.namelist():
                        meta = json.loads(zf.read("backup_meta.json"))
            except Exception:
                pass

            backups.append({
                "filename": f,
                "size_bytes": size,
                "size_mb": round(size / 1024 / 1024, 2),
                "timestamp": meta.get("timestamp", ""),
                "note": meta.get("note", ""),
                "include_photos": meta.get("include_photos", False),
                "foto_count": meta.get("foto_count", 0),
                "db_stats": meta.get("db_stats", {})
            })

    return backups


def cleanup_old_backups(max_keep=None):
    """Loescht alte Backups, behaelt die neuesten max_keep."""
    if max_keep is None:
        max_keep = MAX_BACKUPS

    backups = list_backups()
    deleted = []

    if len(backups) > max_keep:
        to_delete = backups[max_keep:]
        for b in to_delete:
            filepath = os.path.join(BACKUP_DIR, b["filename"])
            os.remove(filepath)
            deleted.append(b["filename"])

    return {"kept": min(len(backups), max_keep), "deleted": deleted}


def _append_log(entry):
    """Fuegt einen Eintrag zum Backup-Log hinzu."""
    log = []
    if os.path.exists(BACKUP_LOG):
        try:
            with open(BACKUP_LOG, 'r', encoding='utf-8') as f:
                log = json.load(f)
        except Exception:
            log = []

    log.insert(0, entry)
    # Log auf 100 Eintraege begrenzen
    log = log[:100]

    with open(BACKUP_LOG, 'w', encoding='utf-8') as f:
        json.dump(log, f, indent=2, ensure_ascii=False)


def verify_backup(backup_filename):
    """Prueft die Integritaet eines Backups ohne es wiederherzustellen."""
    zip_path = os.path.join(BACKUP_DIR, backup_filename)

    if not os.path.exists(zip_path):
        raise FileNotFoundError(f"Backup nicht gefunden: {backup_filename}")

    result = {
        "filename": backup_filename,
        "zip_valid": False,
        "db_present": False,
        "db_integrity": "unknown",
        "meta_present": False,
        "foto_count": 0,
        "checksum": ""
    }

    try:
        # ZIP pruefen
        with zipfile.ZipFile(zip_path, 'r') as zf:
            bad = zf.testzip()
            result["zip_valid"] = bad is None

            names = zf.namelist()
            result["db_present"] = "Master.db" in names
            result["meta_present"] = "backup_meta.json" in names
            result["foto_count"] = len([n for n in names if n.startswith("fotos/")])

        # DB Integritaet
        if result["db_present"]:
            temp_dir = os.path.join(BACKUP_DIR, "_verify_temp")
            os.makedirs(temp_dir, exist_ok=True)
            try:
                with zipfile.ZipFile(zip_path, 'r') as zf:
                    zf.extract("Master.db", temp_dir)
                temp_db = os.path.join(temp_dir, "Master.db")
                conn = sqlite3.connect(temp_db)
                check = conn.execute("PRAGMA integrity_check").fetchone()[0]
                conn.close()
                result["db_integrity"] = check
            finally:
                shutil.rmtree(temp_dir, ignore_errors=True)

        result["checksum"] = file_checksum(zip_path)

    except Exception as e:
        result["error"] = str(e)

    return result
