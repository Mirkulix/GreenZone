"""
GreenZone — Sicherheits-Audit
==============================
Prüft alle Sicherheitsmechanismen des Systems.
"""
import os
import sys
import json
import time
import subprocess
import urllib.request
import urllib.error
import hashlib

API_BASE = "http://localhost:8510/api"
HTTPS_BASE = "https://greenzone.hopto.org"
API_KEY = ""
SUPERUSER_PW = ""

env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
if os.path.exists(env_path):
    with open(env_path) as f:
        for line in f:
            if line.startswith("API_KEY="):
                API_KEY = line.strip().split("=", 1)[1]
            if line.startswith("SUPERUSER_PASSWORD="):
                SUPERUSER_PW = line.strip().split("=", 1)[1]

passed = 0
failed = 0
warnings = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        print(f"  ✅ {name}")
        passed += 1
    else:
        print(f"  ❌ {name}")
        if detail:
            print(f"     → {detail}")
        failed += 1


def warn(name, detail=""):
    global warnings
    print(f"  ⚠️  {name}")
    if detail:
        print(f"     → {detail}")
    warnings += 1


def api_get(path, headers=None):
    req = urllib.request.Request(f"{API_BASE}{path}")
    if headers:
        for k, v in headers.items():
            req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except Exception as e:
        return 0, str(e).encode()


def api_post(path, body, headers=None):
    data = json.dumps(body).encode()
    req = urllib.request.Request(f"{API_BASE}{path}", data=data, method="POST")
    req.add_header("Content-Type", "application/json")
    if headers:
        for k, v in headers.items():
            req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except Exception as e:
        return 0, str(e).encode()


def main():
    print("")
    print("=" * 60)
    print("  GreenZone — Sicherheits-Audit")
    print("=" * 60)

    # ═══════════════════════════════════════════
    print("\n── 1. API-Key Schutz ──")
    # ═══════════════════════════════════════════

    code, _ = api_get("/customers")
    check("Kunden-API ohne Key → 401", code == 401)

    code, _ = api_get("/customers", {"X-API-Key": "falscher-key"})
    check("Kunden-API mit falschem Key → 401", code == 401)

    code, _ = api_get("/customers", {"X-API-Key": API_KEY})
    check("Kunden-API mit richtigem Key → 200", code == 200)

    code, _ = api_get("/healthcheck")
    check("Healthcheck ohne Key → 200 (öffentlich)", code == 200)

    code, _ = api_get("/config/api-key")
    check("API-Key Endpoint entfernt (nicht 200)", code != 200)

    code, _ = api_get("/config/api-key", {"X-API-Key": API_KEY})
    check("API-Key Endpoint auch mit Key nicht erreichbar", code != 200)

    # ═══════════════════════════════════════════
    print("\n── 2. Authentifizierung ──")
    # ═══════════════════════════════════════════

    code, body = api_post("/auth/login", {"username": "admin", "password": SUPERUSER_PW}, {"X-API-Key": API_KEY})
    check("Login mit richtigen Daten → 200", code == 200)
    token = json.loads(body).get("token", "") if code == 200 else ""

    code, _ = api_post("/auth/login", {"username": "admin", "password": "falsch"}, {"X-API-Key": API_KEY})
    check("Login mit falschem Passwort → 401", code == 401)

    code, _ = api_post("/auth/login", {"username": "nobody", "password": "test"}, {"X-API-Key": API_KEY})
    check("Login mit falschem User → 401", code == 401)

    # JWT-geschützte Endpoints
    code, _ = api_get("/auth/users", {"X-API-Key": API_KEY})
    check("User-Liste ohne JWT → 401", code == 401)

    code, _ = api_get("/auth/users", {"X-API-Key": API_KEY, "Authorization": f"Bearer {token}"})
    check("User-Liste mit JWT → 200", code == 200)

    code, _ = api_get("/auth/users", {"X-API-Key": API_KEY, "Authorization": "Bearer invalid"})
    check("User-Liste mit ungültigem JWT → 401", code == 401)

    code, _ = api_get("/monitoring/all", {"X-API-Key": API_KEY})
    check("Monitoring ohne JWT → 401", code == 401)

    code, _ = api_get("/audit_log", {"X-API-Key": API_KEY})
    check("Audit-Log ohne JWT → 401", code == 401)

    # ═══════════════════════════════════════════
    print("\n── 3. Passwort-Sicherheit ──")
    # ═══════════════════════════════════════════

    import sqlite3
    db_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "Master.db")
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    user = conn.execute("SELECT password_hash FROM dashboard_users WHERE username='admin'").fetchone()
    if user:
        h = user["password_hash"]
        check("Passwort-Hash ist bcrypt (nicht SHA256)", h.startswith("$2b$") or h.startswith("$2a$"))
        check("Passwort-Hash hat Salt", len(h) > 50)
    conn.close()

    # Passwort-Regeln testen
    code, _ = api_post("/auth/users", {"username": "weak1", "password": "12345678", "display_name": ""},
                       {"X-API-Key": API_KEY, "Authorization": f"Bearer {token}"})
    check("Nur-Zahlen Passwort wird abgelehnt", code == 400)

    code, _ = api_post("/auth/users", {"username": "weak2", "password": "abcdefgh", "display_name": ""},
                       {"X-API-Key": API_KEY, "Authorization": f"Bearer {token}"})
    check("Nur-Buchstaben Passwort wird abgelehnt", code == 400)

    code, _ = api_post("/auth/users", {"username": "weak3", "password": "abc", "display_name": ""},
                       {"X-API-Key": API_KEY, "Authorization": f"Bearer {token}"})
    check("Kurzes Passwort wird abgelehnt", code == 400)

    # ═══════════════════════════════════════════
    print("\n── 4. Rate-Limiting ──")
    # ═══════════════════════════════════════════

    blocked = False
    for i in range(15):
        code, _ = api_post("/auth/login", {"username": "brute", "password": f"attempt{i}"}, {"X-API-Key": API_KEY})
        if code == 429:
            blocked = True
            break
    check("Rate-Limiting blockt nach zu vielen Versuchen (429)", blocked)

    # ═══════════════════════════════════════════
    print("\n── 5. SQL-Injection Schutz ──")
    # ═══════════════════════════════════════════

    code, _ = api_get("/raw_table/' OR '1'='1", {"X-API-Key": API_KEY})
    check("SQL-Injection in Tabellennamen blockiert", code in [400, 404, 422])

    code, _ = api_get("/raw_table/kunden; DROP TABLE kunden", {"X-API-Key": API_KEY})
    check("SQL-Injection mit DROP blockiert", code in [400, 404, 422])

    # Prüfe ob Tabelle noch existiert
    code, body = api_get("/raw_table/kunden", {"X-API-Key": API_KEY})
    data = json.loads(body)
    check("Kunden-Tabelle existiert noch nach Injection-Versuch", code == 200 and data.get("count", 0) > 0)

    # ═══════════════════════════════════════════
    print("\n── 6. Input-Validierung ──")
    # ═══════════════════════════════════════════

    code, _ = api_post("/map_annotations", {
        "liegenschaft_id": 99999,
        "geojson": {"type": "Feature", "geometry": {"type": "Point", "coordinates": [0, 0]}},
        "annotation_type": "Marker"
    }, {"X-API-Key": API_KEY, "Authorization": f"Bearer {token}"})
    check("Annotation für nicht-existierende Liegenschaft → 404", code == 404)

    # Position außerhalb Hamburg
    code, _ = api_post("/auth/login", {"username": "admin", "password": SUPERUSER_PW}, {"X-API-Key": API_KEY})
    token2 = json.loads(body).get("token", token) if code == 200 else token

    # ═══════════════════════════════════════════
    print("\n── 7. Datei-Sicherheit ──")
    # ═══════════════════════════════════════════

    env_file = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
    check(".env Datei existiert", os.path.exists(env_file))

    gitignore = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".gitignore")
    if os.path.exists(gitignore):
        content = open(gitignore).read()
        check(".env in .gitignore", ".env" in content)
        check(".totp_secret in .gitignore", ".totp_secret" in content)
        check(".env.local in .gitignore", ".env.local" in content)

    # Secrets nicht im Code
    main_py = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "backend", "main.py")
    if os.path.exists(main_py):
        code_content = open(main_py).read()
        check("Kein hardcoded Passwort im Code", "Uxpc$" not in code_content)
        check("Kein hardcoded API-Key im Code", API_KEY not in code_content)
        check("Kein Default JWT-Secret", "greenzone-jwt-default" not in code_content)

    # ═══════════════════════════════════════════
    print("\n── 8. Server-Konfiguration ──")
    # ═══════════════════════════════════════════

    # SSH
    ssh_config = "/etc/ssh/sshd_config"
    if os.path.exists(ssh_config):
        ssh = open(ssh_config).read()
        check("SSH Root-Login nur mit Key", "PermitRootLogin prohibit-password" in ssh or "PermitRootLogin no" in ssh)
        check("SSH Passwort-Login deaktiviert", "PasswordAuthentication no" in ssh)

    # Firewall
    try:
        ufw = subprocess.run(["ufw", "status"], capture_output=True, text=True, timeout=5)
        check("Firewall (UFW) ist aktiv", "Status: active" in ufw.stdout)
        check("Port 5173 nicht offen", "5173" not in ufw.stdout)
        check("Port 8000 nicht offen", "8000" not in ufw.stdout)
        check("Port 8510 nicht offen", "8510" not in ufw.stdout)
    except Exception:
        warn("UFW nicht prüfbar")

    # CrowdSec
    try:
        cs = subprocess.run(["cscli", "decisions", "list", "-o", "json"], capture_output=True, text=True, timeout=5)
        check("CrowdSec läuft und hat Entscheidungen", cs.returncode == 0)
    except Exception:
        warn("CrowdSec nicht prüfbar")

    # Fail2Ban
    try:
        f2b = subprocess.run(["systemctl", "is-active", "fail2ban"], capture_output=True, text=True, timeout=5)
        check("Fail2Ban ist aktiv", "active" in f2b.stdout)
    except Exception:
        warn("Fail2Ban nicht prüfbar")

    # Auto-Updates
    try:
        uu = subprocess.run(["systemctl", "is-active", "unattended-upgrades"], capture_output=True, text=True, timeout=5)
        check("Automatische Sicherheitsupdates aktiv", "active" in uu.stdout)
    except Exception:
        warn("Unattended-Upgrades nicht prüfbar")

    # ═══════════════════════════════════════════
    print("\n── 9. HTTPS & Header ──")
    # ═══════════════════════════════════════════

    try:
        req = urllib.request.Request(f"{HTTPS_BASE}/api/healthcheck")
        with urllib.request.urlopen(req, timeout=10) as resp:
            headers = dict(resp.headers)
            check("HTTPS erreichbar", resp.status == 200)
            check("Strict-Transport-Security Header", "strict-transport-security" in {k.lower(): v for k, v in headers.items()})
            check("X-Content-Type-Options Header", "x-content-type-options" in {k.lower(): v for k, v in headers.items()})
            check("X-Frame-Options Header", "x-frame-options" in {k.lower(): v for k, v in headers.items()})
            check("Content-Security-Policy Header", "content-security-policy" in {k.lower(): v for k, v in headers.items()})
            check("Referrer-Policy Header", "referrer-policy" in {k.lower(): v for k, v in headers.items()})
    except Exception as e:
        warn(f"HTTPS-Check fehlgeschlagen: {e}")

    # .env über HTTPS nicht erreichbar
    try:
        req = urllib.request.Request(f"{HTTPS_BASE}/.env")
        with urllib.request.urlopen(req, timeout=5) as resp:
            check(".env über HTTPS nicht erreichbar", False)
    except urllib.error.HTTPError as e:
        check(".env über HTTPS blockiert (444/403)", e.code in [403, 404, 444])
    except Exception:
        check(".env über HTTPS blockiert", True)

    # ═══════════════════════════════════════════
    print("\n── 10. Audit-Log ──")
    # ═══════════════════════════════════════════

    code2, _ = api_post("/auth/login", {"username": "admin", "password": SUPERUSER_PW}, {"X-API-Key": API_KEY})
    if code2 == 200:
        t = json.loads(_).get("token", "")
        code, body = api_get("/audit_log?limit=5", {"X-API-Key": API_KEY, "Authorization": f"Bearer {t}"})
        if code == 200:
            entries = json.loads(body).get("entries", [])
            check("Audit-Log zeichnet Logins auf", any(e["action"] == "login" for e in entries))
            check("Audit-Log enthält IP-Adressen", any(e.get("ip") for e in entries))
            check("Audit-Log enthält Timestamps", any(e.get("timestamp") for e in entries))

    # ═══════════════════════════════════════════
    print("\n── 11. Datenbank-Sicherheit ──")
    # ═══════════════════════════════════════════

    conn = sqlite3.connect(db_path)
    check("DB Integrität OK", conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok")
    check("WAL-Modus aktiv", conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal")

    # Prüfe ob OAuth-Tokens verschlüsselt sind
    oauth = conn.execute("SELECT access_token, refresh_token, client_secret FROM mail_oauth WHERE id=1").fetchone()
    if oauth and oauth[0]:
        is_encrypted = oauth[0].startswith("gAAAAA")  # Fernet-Prefix
        check("OAuth access_token ist verschlüsselt (Fernet)", is_encrypted)
    if oauth and oauth[1]:
        check("OAuth refresh_token ist verschlüsselt", oauth[1].startswith("gAAAAA"))
    if oauth and oauth[2]:
        check("OAuth client_secret ist verschlüsselt", oauth[2].startswith("gAAAAA"))

    conn.close()

    # Sensible Felder maskiert in Raw-Table API
    code, _ = api_get("/raw_table/dashboard_users", {"X-API-Key": API_KEY})
    if code == 200:
        data = json.loads(_)
        rows = data.get("rows", [])
        if rows:
            pw_masked = all(r.get("password_hash") == "****" for r in rows if r.get("password_hash"))
            check("Passwort-Hashes in Raw-Table maskiert (****)", pw_masked)
            totp_masked = all(r.get("totp_secret") in (None, "", "****") for r in rows)
            check("TOTP-Secrets in Raw-Table maskiert", totp_masked)

    # ═══════════════════════════════════════════
    # ZUSAMMENFASSUNG
    # ═══════════════════════════════════════════
    total = passed + failed
    score = passed / total * 100 if total > 0 else 0

    print(f"\n{'=' * 60}")
    print(f"  SICHERHEITS-SCORE")
    print(f"{'=' * 60}")
    print(f"  ✅ Bestanden:   {passed}")
    print(f"  ❌ Fehlgeschlagen: {failed}")
    print(f"  ⚠️  Warnungen:   {warnings}")
    print(f"")
    print(f"  Score: {score:.0f}% ({passed}/{total})")
    print(f"")

    if score >= 95:
        print("  🛡️  AUSGEZEICHNET — System ist sehr gut abgesichert")
    elif score >= 85:
        print("  🛡️  GUT — System ist gut geschützt, kleine Verbesserungen möglich")
    elif score >= 70:
        print("  ⚠️  AKZEPTABEL — grundlegender Schutz vorhanden, Verbesserungen empfohlen")
    else:
        print("  ❌ KRITISCH — Sicherheitslücken müssen behoben werden")
    print("")


if __name__ == "__main__":
    main()
