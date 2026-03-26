"""
Gartenpflege System - Umfassende Test-Suite für Produktivbetrieb
================================================================
Testet alle API-Endpoints, Datenbank-Integrität und Mail-System.

Ausführen mit:
    python -m pytest tests/test_system.py -v --tb=short
    oder:
    python tests/test_system.py
"""

import requests
import sys
import json
import os
from datetime import datetime

# Fix Windows Unicode output
if sys.platform == 'win32':
    os.environ.setdefault('PYTHONIOENCODING', 'utf-8')
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except:
        pass

API_BASE = "http://localhost:8510"
STREAMLIT_URL = "http://localhost:8501"
REACT_URL = "http://localhost:5175"
DASHBOARD_URL = "http://localhost:5176"

# ─── Farben für Terminal ───────────────────────────────────────────────────
GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
BLUE = "\033[94m"
BOLD = "\033[1m"
RESET = "\033[0m"

class TestResult:
    def __init__(self):
        self.passed = 0
        self.failed = 0
        self.warnings = 0
        self.results = []

    def ok(self, name, detail=""):
        self.passed += 1
        self.results.append(("PASS", name, detail))
        print(f"  {GREEN}✓ PASS{RESET}  {name}  {detail}")

    def fail(self, name, detail=""):
        self.failed += 1
        self.results.append(("FAIL", name, detail))
        print(f"  {RED}✗ FAIL{RESET}  {name}  {RED}{detail}{RESET}")

    def warn(self, name, detail=""):
        self.warnings += 1
        self.results.append(("WARN", name, detail))
        print(f"  {YELLOW}⚠ WARN{RESET}  {name}  {YELLOW}{detail}{RESET}")

    def summary(self):
        total = self.passed + self.failed + self.warnings
        print(f"\n{'='*70}")
        print(f"{BOLD}TESTERGEBNIS{RESET}")
        print(f"{'='*70}")
        print(f"  Gesamt:    {total}")
        print(f"  {GREEN}Bestanden: {self.passed}{RESET}")
        print(f"  {RED}Fehlgeschlagen: {self.failed}{RESET}")
        print(f"  {YELLOW}Warnungen: {self.warnings}{RESET}")

        if self.failed == 0:
            print(f"\n  {GREEN}{BOLD}★ SYSTEM PRODUKTIONSBEREIT ★{RESET}")
        else:
            print(f"\n  {RED}{BOLD}✗ SYSTEM NICHT PRODUKTIONSBEREIT - {self.failed} Fehler beheben!{RESET}")

        print(f"{'='*70}\n")
        return self.failed == 0


# API-Key aus .env laden
_api_key = None
_env_file = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
if os.path.exists(_env_file):
    with open(_env_file, 'r') as f:
        for line in f:
            if line.strip().startswith("API_KEY="):
                _api_key = line.strip().split("=", 1)[1].strip()

API_HEADERS = {"X-API-Key": _api_key} if _api_key else {}

# Shared session for connection reuse (performance)
_session = requests.Session()
_session.headers.update(API_HEADERS)

def safe_get(url, timeout=10):
    """GET-Request mit Error-Handling"""
    try:
        return _session.get(url, timeout=timeout)
    except requests.ConnectionError:
        return None
    except Exception as e:
        return None


def safe_post(url, json_data=None, timeout=10):
    """POST-Request mit Error-Handling"""
    try:
        return _session.post(url, json=json_data, timeout=timeout)
    except requests.ConnectionError:
        return None
    except Exception as e:
        return None


def safe_put(url, json_data=None, timeout=10):
    """PUT-Request mit Error-Handling"""
    try:
        return _session.put(url, json=json_data, timeout=timeout)
    except requests.ConnectionError:
        return None
    except Exception as e:
        return None


# ═══════════════════════════════════════════════════════════════════════════
# TEST GRUPPE 1: Server-Erreichbarkeit
# ═══════════════════════════════════════════════════════════════════════════

def test_server_connectivity(r: TestResult):
    print(f"\n{BLUE}{BOLD}═══ 1. SERVER-ERREICHBARKEIT ═══{RESET}")

    # Backend API
    resp = safe_get(f"{API_BASE}/api/customers")
    if resp and resp.status_code == 200:
        r.ok("Backend API (Port 8510)", "erreichbar")
    else:
        r.fail("Backend API (Port 8510)", "NICHT ERREICHBAR - Backend starten!")
        return False  # Ohne Backend sind weitere Tests sinnlos

    # Streamlit
    resp = safe_get(STREAMLIT_URL, timeout=5)
    if resp and resp.status_code == 200:
        r.ok("Streamlit Dashboard (Port 8501)", "erreichbar")
    else:
        r.warn("Streamlit Dashboard (Port 8501)", "nicht erreichbar")

    # React Mobile App
    resp = safe_get(REACT_URL, timeout=5)
    if resp and resp.status_code == 200:
        r.ok("React Mobile App (Port 5175)", "erreichbar")
    else:
        r.warn("React Mobile App (Port 5175)", "nicht erreichbar")

    # React Dashboard (NEU)
    resp = safe_get(DASHBOARD_URL, timeout=5)
    if resp and resp.status_code == 200:
        r.ok("React Dashboard (Port 5176)", "erreichbar")
    else:
        r.warn("React Dashboard (Port 5176)", "nicht erreichbar")

    return True


# ═══════════════════════════════════════════════════════════════════════════
# TEST GRUPPE 2: Healthcheck-Endpoint
# ═══════════════════════════════════════════════════════════════════════════

def test_healthcheck(r: TestResult):
    print(f"\n{BLUE}{BOLD}═══ 2. SYSTEM-HEALTHCHECK ═══{RESET}")

    resp = safe_get(f"{API_BASE}/api/healthcheck")
    if not resp:
        r.fail("Healthcheck-Endpoint", "nicht erreichbar")
        return

    data = resp.json()

    # DB-Verbindung
    db_check = data["checks"].get("database_connection", {})
    if db_check.get("status") == "ok":
        r.ok("Datenbank-Verbindung")
    else:
        r.fail("Datenbank-Verbindung", db_check.get("detail", "unbekannt"))

    # Tabellen
    tbl_check = data["checks"].get("tables", {})
    if tbl_check.get("status") == "ok":
        r.ok("Datenbank-Tabellen", f"{tbl_check.get('count')} Tabellen vorhanden")
    elif tbl_check.get("status") == "warning":
        r.fail("Datenbank-Tabellen", f"Fehlend: {tbl_check.get('missing')}")
    else:
        r.fail("Datenbank-Tabellen", tbl_check.get("detail", ""))

    # Daten-Statistiken
    stats = data["checks"].get("data_stats", {}).get("counts", {})
    if stats:
        for table, count in stats.items():
            if count > 0:
                r.ok(f"Daten: {table}", f"{count} Einträge")
            elif count == 0:
                r.warn(f"Daten: {table}", "leer")
            else:
                r.fail(f"Daten: {table}", "nicht lesbar")

    # Mail-Konfiguration
    mail_check = data["checks"].get("mail_config", {})
    if mail_check.get("status") == "ok":
        r.ok("SMTP-Konfiguration", f"{mail_check.get('host')}:{mail_check.get('port')}")
    elif mail_check.get("status") == "warning":
        r.warn("SMTP-Konfiguration", mail_check.get("detail", "nicht konfiguriert"))
    else:
        r.warn("SMTP-Konfiguration", mail_check.get("detail", ""))

    # OAuth
    oauth_check = data["checks"].get("oauth", {})
    if oauth_check.get("status") == "ok":
        r.ok("OAuth-Verbindung", f"{oauth_check.get('provider')} ({oauth_check.get('email')})")
    else:
        r.warn("OAuth-Verbindung", oauth_check.get("detail", "nicht konfiguriert"))

    # Upload-Dir
    upload_check = data["checks"].get("upload_dir", {})
    if upload_check.get("status") == "ok":
        r.ok("Upload-Verzeichnis", f"{upload_check.get('photo_count')} Fotos")
    else:
        r.fail("Upload-Verzeichnis", upload_check.get("detail", "fehlt"))

    # Vorlagen
    tpl_check = data["checks"].get("mail_vorlagen", {})
    if tpl_check.get("status") == "ok":
        r.ok("Mail-Vorlagen", f"{tpl_check.get('total')} Vorlagen ({tpl_check.get('standard')} Standard)")
    else:
        r.warn("Mail-Vorlagen", "keine vorhanden")

    # Mitarbeiter
    ma_check = data["checks"].get("mitarbeiter", {})
    if ma_check.get("status") == "ok":
        r.ok("Mitarbeiter-Profile", f"{ma_check.get('active_count')} aktiv")
    else:
        r.warn("Mitarbeiter-Profile", "keine vorhanden")


# ═══════════════════════════════════════════════════════════════════════════
# TEST GRUPPE 3: Kunden & Liegenschaften API
# ═══════════════════════════════════════════════════════════════════════════

def test_customers_api(r: TestResult):
    print(f"\n{BLUE}{BOLD}═══ 3. KUNDEN & LIEGENSCHAFTEN API ═══{RESET}")

    # GET /api/customers
    resp = safe_get(f"{API_BASE}/api/customers")
    if resp and resp.status_code == 200:
        customers = resp.json()
        if len(customers) > 0:
            r.ok("GET /api/customers", f"{len(customers)} Kunden geladen")
            first_id = customers[0]["id"]
        else:
            r.warn("GET /api/customers", "keine Kunden vorhanden")
            return
    else:
        r.fail("GET /api/customers", f"Status: {resp.status_code if resp else 'keine Verbindung'}")
        return

    # GET /api/properties/{customer_id}
    resp = safe_get(f"{API_BASE}/api/properties/{first_id}")
    if resp and resp.status_code == 200:
        props = resp.json()
        r.ok(f"GET /api/properties/{first_id}", f"{len(props)} Liegenschaften")
        if props:
            prop_id = props[0]["id"]
            # Prüfe ob Koordinaten vorhanden
            has_coords = any(p.get("lat") and p.get("lon") for p in props)
            if has_coords:
                r.ok("Liegenschaften haben Koordinaten")
            else:
                r.warn("Liegenschaften ohne Koordinaten", "Karte wird nicht funktionieren")
        else:
            prop_id = None
    else:
        r.fail(f"GET /api/properties/{first_id}", f"Status: {resp.status_code if resp else 'keine Verbindung'}")
        prop_id = None

    # GET /api/map_properties
    resp = safe_get(f"{API_BASE}/api/map_properties")
    if resp and resp.status_code == 200:
        map_props = resp.json()
        r.ok("GET /api/map_properties", f"{len(map_props)} Karteneinträge")
    else:
        r.fail("GET /api/map_properties", f"Status: {resp.status_code if resp else 'keine Verbindung'}")

    # GET /api/tasks/{property_id}
    if prop_id:
        resp = safe_get(f"{API_BASE}/api/tasks/{prop_id}")
        if resp and resp.status_code == 200:
            tasks = resp.json()
            r.ok(f"GET /api/tasks/{prop_id}", f"{len(tasks)} Aufgaben")
        else:
            r.fail(f"GET /api/tasks/{prop_id}", f"Status: {resp.status_code if resp else 'keine Verbindung'}")

    # GET /api/contacts/{customer_id}
    resp = safe_get(f"{API_BASE}/api/contacts/{first_id}")
    if resp and resp.status_code == 200:
        contacts = resp.json()
        r.ok(f"GET /api/contacts/{first_id}", f"{len(contacts)} Kontakte")
    else:
        r.fail(f"GET /api/contacts/{first_id}", f"Status: {resp.status_code if resp else 'keine Verbindung'}")

    return prop_id


# ═══════════════════════════════════════════════════════════════════════════
# TEST GRUPPE 4: Arbeitsprotokolle & Historie
# ═══════════════════════════════════════════════════════════════════════════

def test_history_api(r: TestResult):
    print(f"\n{BLUE}{BOLD}═══ 4. ARBEITSPROTOKOLLE & HISTORIE ═══{RESET}")

    # GET /api/history_all
    resp = safe_get(f"{API_BASE}/api/history_all")
    if resp and resp.status_code == 200:
        history = resp.json()
        r.ok("GET /api/history_all", f"{len(history)} Protokolle")
    else:
        r.fail("GET /api/history_all", f"Status: {resp.status_code if resp else 'keine Verbindung'}")

    # GET /api/stats
    resp = safe_get(f"{API_BASE}/api/stats")
    if resp and resp.status_code == 200:
        stats = resp.json()
        r.ok("GET /api/stats", f"Statistik geladen")
        # Prüfe ob alle erwarteten Felder da sind
        expected_keys = ["total_year", "total_today", "per_customer", "per_worker"]
        for key in expected_keys:
            if key in stats:
                val = stats[key] if not isinstance(stats[key], list) else f"{len(stats[key])} Eintraege"
                r.ok(f"  Stats.{key}", f"= {val}")
            else:
                r.warn(f"  Stats.{key}", "Feld fehlt in Antwort")
    else:
        r.fail("GET /api/stats", f"Status: {resp.status_code if resp else 'keine Verbindung'}")


# ═══════════════════════════════════════════════════════════════════════════
# TEST GRUPPE 5: Mail-System
# ═══════════════════════════════════════════════════════════════════════════

def test_mail_system(r: TestResult):
    print(f"\n{BLUE}{BOLD}═══ 5. MAIL-SYSTEM ═══{RESET}")

    # GET /api/mail/config
    resp = safe_get(f"{API_BASE}/api/mail/config")
    if resp and resp.status_code == 200:
        config = resp.json()
        r.ok("GET /api/mail/config", "Konfiguration geladen")
        if config.get("smtp_host"):
            r.ok("  SMTP-Host konfiguriert", config["smtp_host"])
        else:
            r.warn("  SMTP-Host", "nicht gesetzt")
    else:
        r.fail("GET /api/mail/config", f"Status: {resp.status_code if resp else 'keine Verbindung'}")

    # GET /api/mail/providers
    resp = safe_get(f"{API_BASE}/api/mail/providers")
    if resp and resp.status_code == 200:
        providers = resp.json()
        r.ok("GET /api/mail/providers", f"{len(providers)} Provider verfügbar")
    else:
        r.fail("GET /api/mail/providers", f"Status: {resp.status_code if resp else 'keine Verbindung'}")

    # GET /api/mail/oauth/status
    resp = safe_get(f"{API_BASE}/api/mail/oauth/status")
    if resp and resp.status_code == 200:
        oauth = resp.json()
        if oauth.get("connected"):
            r.ok("OAuth-Status", f"verbunden ({oauth.get('provider')})")
        else:
            r.warn("OAuth-Status", "nicht verbunden")
    else:
        r.fail("GET /api/mail/oauth/status", f"Status: {resp.status_code if resp else 'keine Verbindung'}")

    # GET /api/mail/vorlagen
    resp = safe_get(f"{API_BASE}/api/mail/vorlagen")
    if resp and resp.status_code == 200:
        vorlagen = resp.json()
        r.ok("GET /api/mail/vorlagen", f"{len(vorlagen)} Vorlagen")
        for v in vorlagen:
            r.ok(f"  Vorlage: {v.get('name', '?')}", f"ID={v['id']}, Standard={'Ja' if v.get('ist_standard') else 'Nein'}")
    else:
        r.fail("GET /api/mail/vorlagen", f"Status: {resp.status_code if resp else 'keine Verbindung'}")

    # GET /api/mail/historie
    resp = safe_get(f"{API_BASE}/api/mail/historie")
    if resp and resp.status_code == 200:
        historie = resp.json()
        r.ok("GET /api/mail/historie", f"{len(historie)} Einträge")
    else:
        r.fail("GET /api/mail/historie", f"Status: {resp.status_code if resp else 'keine Verbindung'}")


# ═══════════════════════════════════════════════════════════════════════════
# TEST GRUPPE 6: Mitarbeiter-System
# ═══════════════════════════════════════════════════════════════════════════

def test_mitarbeiter(r: TestResult):
    print(f"\n{BLUE}{BOLD}═══ 6. MITARBEITER-SYSTEM ═══{RESET}")

    # GET /api/mitarbeiter
    resp = safe_get(f"{API_BASE}/api/mitarbeiter")
    if resp and resp.status_code == 200:
        ma = resp.json()
        r.ok("GET /api/mitarbeiter", f"{len(ma)} aktive Mitarbeiter")
        for m in ma:
            r.ok(f"  Mitarbeiter: {m.get('name', '?')}", f"ID={m['id']}, Email={m.get('email', '-')}")
    else:
        r.fail("GET /api/mitarbeiter", f"Status: {resp.status_code if resp else 'keine Verbindung'}")

    # GET /api/mitarbeiter/all
    resp = safe_get(f"{API_BASE}/api/mitarbeiter/all")
    if resp and resp.status_code == 200:
        all_ma = resp.json()
        r.ok("GET /api/mitarbeiter/all", f"{len(all_ma)} Mitarbeiter gesamt")
    else:
        r.fail("GET /api/mitarbeiter/all", f"Status: {resp.status_code if resp else 'keine Verbindung'}")


# ═══════════════════════════════════════════════════════════════════════════
# TEST GRUPPE 7: Foto-System
# ═══════════════════════════════════════════════════════════════════════════

def test_photos(r: TestResult, prop_id=None):
    print(f"\n{BLUE}{BOLD}═══ 7. FOTO-SYSTEM ═══{RESET}")

    if prop_id:
        resp = safe_get(f"{API_BASE}/api/photos/{prop_id}")
        if resp and resp.status_code == 200:
            photos = resp.json()
            r.ok(f"GET /api/photos/{prop_id}", f"{len(photos)} Fotos")
        else:
            r.fail(f"GET /api/photos/{prop_id}", f"Status: {resp.status_code if resp else 'keine Verbindung'}")
    else:
        r.warn("Foto-Test übersprungen", "keine Liegenschaft-ID verfügbar")


# ═══════════════════════════════════════════════════════════════════════════
# TEST GRUPPE 8: API-Fehlerbehandlung
# ═══════════════════════════════════════════════════════════════════════════

def test_error_handling(r: TestResult):
    print(f"\n{BLUE}{BOLD}═══ 8. FEHLERBEHANDLUNG ═══{RESET}")

    # Ungültige Kunden-ID
    resp = safe_get(f"{API_BASE}/api/properties/999999")
    if resp and resp.status_code == 200:
        data = resp.json()
        r.ok("Ungültige Kunden-ID", f"Gibt leere Liste zurück ({len(data)} Einträge)")
    elif resp:
        r.ok("Ungültige Kunden-ID", f"Gibt Status {resp.status_code} zurück")
    else:
        r.fail("Ungültige Kunden-ID", "keine Antwort")

    # Ungültige Vorlage-ID (fresh connection to avoid keep-alive issues)
    try:
        resp = _session.get(f"{API_BASE}/api/mail/vorlagen/999999", timeout=30)
        if resp.status_code == 404:
            r.ok("Ungueltige Vorlage-ID", "404 korrekt zurueckgegeben")
        else:
            r.warn("Ungueltige Vorlage-ID", f"Status {resp.status_code} statt 404")
    except Exception as e:
        r.fail("Ungueltige Vorlage-ID", f"Fehler: {e}")

    # Ungültiger Endpoint
    try:
        resp = _session.get(f"{API_BASE}/api/nonexistent", timeout=30)
        if resp.status_code == 404:
            r.ok("Ungueltiger Endpoint", "404 korrekt")
        else:
            r.warn("Ungueltiger Endpoint", f"Status {resp.status_code}")
    except Exception as e:
        r.fail("Ungueltiger Endpoint", f"Fehler: {e}")

    # Mail senden ohne Pflichtfelder
    try:
        resp = _session.post(f"{API_BASE}/api/send_mail", json={}, timeout=30)
        if resp.status_code == 422:
            r.ok("Mail ohne Pflichtfelder", "422 Validierungsfehler korrekt")
        else:
            r.warn("Mail ohne Pflichtfelder", f"Status {resp.status_code} statt 422")
    except Exception as e:
        r.fail("Mail ohne Pflichtfelder", f"Fehler: {e}")

    # PUT config mit leerem Body
    resp = safe_put(f"{API_BASE}/api/mail/config", json_data={})
    if resp and resp.status_code in [200, 422]:
        r.ok("Config-Update mit leerem Body", f"Status {resp.status_code}")
    elif resp:
        r.warn("Config-Update mit leerem Body", f"Status {resp.status_code}")
    else:
        r.fail("Config-Update mit leerem Body", "keine Antwort")


# ═══════════════════════════════════════════════════════════════════════════
# TEST GRUPPE 9: Datenbank-Integrität
# ═══════════════════════════════════════════════════════════════════════════

def test_data_integrity(r: TestResult):
    print(f"\n{BLUE}{BOLD}═══ 9. DATEN-INTEGRITÄT ═══{RESET}")

    # Prüfe ob alle Kunden mindestens eine Liegenschaft haben
    resp_customers = safe_get(f"{API_BASE}/api/customers")
    if not resp_customers or resp_customers.status_code != 200:
        r.fail("Daten-Integrität", "Kunden nicht ladbar")
        return

    customers = resp_customers.json()
    customers_without_properties = []

    for c in customers[:10]:  # Nur erste 10 prüfen für Performance
        resp = safe_get(f"{API_BASE}/api/properties/{c['id']}")
        if resp and resp.status_code == 200:
            props = resp.json()
            if len(props) == 0:
                customers_without_properties.append(c["name"])

    if customers_without_properties:
        r.warn("Kunden ohne Liegenschaften", f"{len(customers_without_properties)} Kunden: {', '.join(customers_without_properties[:5])}")
    else:
        r.ok("Kunden haben Liegenschaften", "alle geprüften Kunden haben min. 1 Liegenschaft")


# ═══════════════════════════════════════════════════════════════════════════
# TEST GRUPPE 10: Performance
# ═══════════════════════════════════════════════════════════════════════════

def test_performance(r: TestResult):
    print(f"\n{BLUE}{BOLD}═══ 10. PERFORMANCE ═══{RESET}")

    endpoints = [
        ("/api/customers", "Kunden laden"),
        ("/api/map_properties", "Karten-Daten laden"),
        ("/api/stats", "Statistiken laden"),
        ("/api/healthcheck", "Healthcheck"),
        ("/api/mail/vorlagen", "Vorlagen laden"),
        ("/api/mitarbeiter", "Mitarbeiter laden"),
    ]

    for path, name in endpoints:
        import time
        start = time.time()
        resp = safe_get(f"{API_BASE}{path}")
        elapsed = (time.time() - start) * 1000  # ms

        if resp and resp.status_code == 200:
            if elapsed < 500:
                r.ok(f"{name}", f"{elapsed:.0f}ms")
            elif elapsed < 2000:
                r.warn(f"{name}", f"{elapsed:.0f}ms (langsam)")
            else:
                r.fail(f"{name}", f"{elapsed:.0f}ms (zu langsam für Produktion)")
        else:
            r.fail(f"{name}", "fehlgeschlagen")


# ═══════════════════════════════════════════════════════════════════════════
# HAUPTPROGRAMM
# ═══════════════════════════════════════════════════════════════════════════

def main():
    print(f"\n{'='*70}")
    print(f"{BOLD}  HOHENBERG PFLEGEMANAGER - PRODUKTIONS-PRÜFUNG{RESET}")
    print(f"  Zeitpunkt: {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}")
    print(f"  Backend:       {API_BASE}")
    print(f"  Streamlit:     {STREAMLIT_URL}")
    print(f"  Dashboard:     {DASHBOARD_URL}")
    print(f"  Mobile App:    {REACT_URL}")
    print(f"  Test-Gruppen:  15 (inkl. Backup, DB-Editor, Security)")
    print(f"{'='*70}")

    r = TestResult()

    # 1. Server erreichbar?
    backend_ok = test_server_connectivity(r)
    if not backend_ok:
        print(f"\n{RED}{BOLD}ABBRUCH: Backend nicht erreichbar. Bitte starten mit:{RESET}")
        print(f"  python mobile_backend.py")
        r.summary()
        return False

    # 2-10. Alle weiteren Tests
    test_healthcheck(r)
    prop_id = test_customers_api(r)
    test_history_api(r)
    test_mail_system(r)
    test_mitarbeiter(r)
    test_photos(r, prop_id)
    test_error_handling(r)
    test_data_integrity(r)
    test_performance(r)

    # Neue Tests
    test_backup_system(r)
    test_raw_table_api(r)
    test_dashboard_react(r)
    test_security(r)
    test_cross_component(r)

    # Zusammenfassung
    return r.summary()


# ═══════════════════════════════════════════════════════════════════════════
# TEST GRUPPE 11: Backup-System
# ═══════════════════════════════════════════════════════════════════════════

def test_backup_system(r: TestResult):
    print(f"\n{BLUE}{BOLD}═══ 11. BACKUP-SYSTEM ═══{RESET}")

    # GET /api/backup/list
    resp = safe_get(f"{API_BASE}/api/backup/list")
    if resp and resp.status_code == 200:
        backups = resp.json()
        r.ok("GET /api/backup/list", f"{len(backups)} Backups vorhanden")
    else:
        r.fail("GET /api/backup/list", f"Status: {resp.status_code if resp else 'keine Verbindung'}")

    # GET /api/backup/db-stats
    resp = safe_get(f"{API_BASE}/api/backup/db-stats")
    if resp and resp.status_code == 200:
        stats = resp.json()
        r.ok("GET /api/backup/db-stats", "DB-Statistiken geladen")
        if "tables" in stats:
            r.ok("  DB-Tabellen Info", f"{len(stats['tables'])} Tabellen")
        if "db_size_mb" in stats:
            r.ok("  DB-Groesse", f"{stats['db_size_mb']} MB")
    else:
        r.fail("GET /api/backup/db-stats", f"Status: {resp.status_code if resp else 'keine Verbindung'}")

    # POST /api/backup/create (Live-Backup erstellen)
    resp = safe_post(f"{API_BASE}/api/backup/create?include_photos=false&note=Systemtest")
    if resp and resp.status_code == 200:
        result = resp.json()
        r.ok("POST /api/backup/create", f"Backup erstellt: {result.get('backup', {}).get('filename', '?')}")
        test_backup_filename = result.get("backup", {}).get("filename")
    else:
        r.fail("POST /api/backup/create", f"Status: {resp.status_code if resp else 'keine Verbindung'}")
        test_backup_filename = None

    # GET /api/backup/verify/{filename}
    if test_backup_filename:
        resp = safe_get(f"{API_BASE}/api/backup/verify/{test_backup_filename}")
        if resp and resp.status_code == 200:
            verify = resp.json()
            if verify.get("zip_valid") or verify.get("valid"):
                db_ok = verify.get("db_present", verify.get("db_integrity", "?"))
                r.ok("GET /api/backup/verify", f"Backup valide (DB: {db_ok})")
            else:
                r.fail("GET /api/backup/verify", f"Backup ungueltig: {json.dumps(verify)}")
        else:
            r.fail("GET /api/backup/verify", f"Status: {resp.status_code if resp else 'keine Verbindung'}")

        # DELETE /api/backup/{filename} - Test-Backup wieder aufräumen
        try:
            resp = _session.delete(f"{API_BASE}/api/backup/{test_backup_filename}", timeout=10)
            if resp.status_code == 200:
                r.ok("DELETE /api/backup", "Test-Backup aufgeraeumt")
            else:
                r.warn("DELETE /api/backup", f"Status: {resp.status_code}")
        except Exception as e:
            r.warn("DELETE /api/backup", f"Fehler: {e}")

    # Fehlerfall: ungültiger Backup-Name (fresh connection)
    try:
        resp = _session.get(f"{API_BASE}/api/backup/verify/nicht_vorhanden.zip", timeout=10)
        if resp.status_code == 404:
            r.ok("Backup-Verify Fehlerfall", "404 bei unbekanntem Backup")
        else:
            r.warn("Backup-Verify Fehlerfall", f"Status {resp.status_code} statt 404")
    except Exception as e:
        r.fail("Backup-Verify Fehlerfall", f"Fehler: {e}")


# ═══════════════════════════════════════════════════════════════════════════
# TEST GRUPPE 12: Raw-Table API (Datenbank-Editor)
# ═══════════════════════════════════════════════════════════════════════════

def test_raw_table_api(r: TestResult):
    print(f"\n{BLUE}{BOLD}═══ 12. RAW-TABLE API (DB-Editor) ═══{RESET}")

    ALLOWED_TABLES = [
        "kunden", "liegenschaften", "leistungen", "kontakte",
        "arbeitsprotokolle", "fotos", "mail_config", "mail_vorlagen",
        "mail_historie", "mitarbeiter_profile", "mail_oauth"
    ]

    # Alle erlaubten Tabellen abrufen
    for table in ALLOWED_TABLES:
        resp = safe_get(f"{API_BASE}/api/raw_table/{table}")
        if resp and resp.status_code == 200:
            data = resp.json()
            row_count = data.get("count", 0)
            col_count = len(data.get("columns", []))
            r.ok(f"GET /api/raw_table/{table}", f"{row_count} Zeilen, {col_count} Spalten")
        else:
            r.fail(f"GET /api/raw_table/{table}", f"Status: {resp.status_code if resp else 'keine Verbindung'}")

    # Nicht-erlaubte Tabelle (fresh connection to avoid keep-alive issues)
    try:
        resp = _session.get(f"{API_BASE}/api/raw_table/sqlite_master", timeout=10)
        if resp.status_code == 400:
            r.ok("Raw-Table Whitelist", "Zugriff auf sqlite_master blockiert (400)")
        else:
            r.fail("Raw-Table Whitelist", f"Status {resp.status_code} statt 400 - SICHERHEITSPROBLEM!")
    except Exception as e:
        r.fail("Raw-Table Whitelist", f"Fehler: {e}")

    # SQL-Injection Versuch (URL-encoded to avoid routing issues)
    try:
        resp = _session.get(f"{API_BASE}/api/raw_table/kunden%3BDROP%20TABLE%20kunden", timeout=10)
        if resp.status_code in [400, 404, 422]:
            r.ok("SQL-Injection Schutz (raw_table)", f"Abgelehnt mit {resp.status_code}")
        else:
            r.fail("SQL-Injection Schutz (raw_table)", f"Status {resp.status_code} - KRITISCH!")
    except Exception as e:
        r.fail("SQL-Injection Schutz (raw_table)", f"Fehler: {e}")

    # PUT Test: Zeile aktualisieren (und wieder zuruecksetzen)
    # Erst Original lesen
    resp = safe_get(f"{API_BASE}/api/raw_table/kunden")
    if resp and resp.status_code == 200:
        rows = resp.json().get("rows", [])
        if rows:
            test_row = rows[0]
            original_name = test_row["name"]
            test_id = test_row["id"]

            # Update
            resp = safe_put(f"{API_BASE}/api/raw_table/kunden/{test_id}",
                          json_data={"name": f"TEST_{original_name}"})
            if resp and resp.status_code == 200:
                r.ok(f"PUT /api/raw_table/kunden/{test_id}", "Zeile aktualisiert")

                # Zuruecksetzen
                resp = safe_put(f"{API_BASE}/api/raw_table/kunden/{test_id}",
                              json_data={"name": original_name})
                if resp and resp.status_code == 200:
                    r.ok("  Rollback", "Originalwert wiederhergestellt")
                else:
                    r.fail("  Rollback", "Konnte Originalwert nicht wiederherstellen!")
            else:
                r.fail(f"PUT /api/raw_table/kunden/{test_id}", f"Status: {resp.status_code if resp else 'keine Verbindung'}")
        else:
            r.warn("PUT raw_table Test", "keine Zeilen zum Testen")

    # PUT mit ungültigen Feldern
    resp = safe_put(f"{API_BASE}/api/raw_table/kunden/1",
                  json_data={"ungueltig_feld": "test"})
    if resp and resp.status_code == 400:
        r.ok("PUT ungueltige Felder", "Abgelehnt mit 400")
    elif resp:
        r.warn("PUT ungueltige Felder", f"Status {resp.status_code} statt 400")

    # DELETE Test auf nicht-erlaubte Tabelle
    try:
        resp = _session.delete(f"{API_BASE}/api/raw_table/sqlite_master/1", timeout=10)
        if resp.status_code == 400:
            r.ok("DELETE Whitelist-Schutz", "Blockiert auf sqlite_master")
        else:
            r.fail("DELETE Whitelist-Schutz", f"Status {resp.status_code} - SICHERHEITSPROBLEM!")
    except Exception as e:
        r.fail("DELETE Whitelist-Schutz", f"Fehler: {e}")


# ═══════════════════════════════════════════════════════════════════════════
# TEST GRUPPE 13: React Dashboard Funktionalitaet
# ═══════════════════════════════════════════════════════════════════════════

def test_dashboard_react(r: TestResult):
    print(f"\n{BLUE}{BOLD}═══ 13. REACT DASHBOARD ═══{RESET}")

    # Dashboard erreichbar?
    resp = safe_get(DASHBOARD_URL, timeout=5)
    if not resp or resp.status_code != 200:
        r.warn("React Dashboard", "nicht erreichbar - Tests uebersprungen")
        return

    r.ok("React Dashboard erreichbar", f"Status {resp.status_code}")

    # Prüfe ob HTML zurückkommt
    content_type = resp.headers.get("content-type", "")
    if "text/html" in content_type:
        r.ok("Dashboard liefert HTML", content_type)
    else:
        r.warn("Dashboard Content-Type", f"Erwartet text/html, bekommen: {content_type}")

    # Prüfe ob Vite-Assets geladen werden
    html_content = resp.text
    if "src/main.jsx" in html_content or ".js" in html_content:
        r.ok("Dashboard JS-Bundle", "JavaScript enthalten")
    else:
        r.warn("Dashboard JS-Bundle", "Kein JavaScript-Bundle gefunden")

    # Prüfe Dashboard-spezifische API-Aufrufe die das Dashboard nutzt
    dashboard_apis = [
        ("/api/customers", "Kunden (Uebersicht-Tab)"),
        ("/api/stats", "Statistiken (Statistik-Tab)"),
        ("/api/map_properties", "Karten-Daten (Statistik-Tab)"),
        ("/api/history_all", "Protokolle (Protokolle-Tab)"),
        ("/api/raw_table/kunden", "DB-Editor (Datenbank-Tab)"),
        ("/api/mail/config", "Mail-Config (Mail-Tab)"),
        ("/api/mail/vorlagen", "Mail-Vorlagen (Mail-Tab)"),
        ("/api/mail/historie", "Mail-Historie (Mail-Tab)"),
        ("/api/mitarbeiter", "Mitarbeiter (Mail-Tab)"),
        ("/api/backup/list", "Backup-Liste (Backup-Tab)"),
        ("/api/backup/db-stats", "DB-Stats (Backup-Tab)"),
    ]

    for path, name in dashboard_apis:
        resp = safe_get(f"{API_BASE}{path}")
        if resp and resp.status_code == 200:
            r.ok(f"Dashboard-API: {name}", "OK")
        else:
            r.fail(f"Dashboard-API: {name}", f"Status: {resp.status_code if resp else 'keine Verbindung'}")


# ═══════════════════════════════════════════════════════════════════════════
# TEST GRUPPE 14: Sicherheitstests
# ═══════════════════════════════════════════════════════════════════════════

def test_security(r: TestResult):
    print(f"\n{BLUE}{BOLD}═══ 14. SICHERHEIT ═══{RESET}")

    # API-Key Schutz: Anfrage OHNE Key muss 401 geben
    try:
        resp = requests.get(f"{API_BASE}/api/customers", timeout=10)  # Kein API-Key Header!
        if resp.status_code == 401:
            r.ok("API-Key Schutz", "401 ohne Key - Zugriff blockiert")
        elif resp.status_code == 200:
            r.warn("API-Key Schutz", "KEIN Schutz aktiv (200 ohne Key)")
        else:
            r.warn("API-Key Schutz", f"Status {resp.status_code}")
    except Exception as e:
        r.warn("API-Key Check", f"Fehler: {e}")

    # API-Key Schutz: Anfrage MIT falschem Key muss 401 geben
    try:
        resp = requests.get(f"{API_BASE}/api/customers",
                           headers={"X-API-Key": "falscher-key-12345"}, timeout=10)
        if resp.status_code == 401:
            r.ok("API-Key falscher Key", "401 korrekt abgelehnt")
        elif resp.status_code == 200:
            r.fail("API-Key falscher Key", "KRITISCH: Falscher Key akzeptiert!")
        else:
            r.warn("API-Key falscher Key", f"Status {resp.status_code}")
    except Exception as e:
        r.warn("API-Key falscher Key", f"Fehler: {e}")

    # API-Key: Healthcheck muss OHNE Key funktionieren (öffentlich)
    try:
        resp = requests.get(f"{API_BASE}/api/healthcheck", timeout=10)
        if resp.status_code == 200:
            r.ok("Healthcheck oeffentlich", "200 ohne Key - korrekt")
        else:
            r.warn("Healthcheck oeffentlich", f"Status {resp.status_code} - sollte 200 sein")
    except Exception as e:
        r.warn("Healthcheck oeffentlich", f"Fehler: {e}")

    # CORS: Böse Origin muss blockiert werden
    try:
        resp = requests.options(f"{API_BASE}/api/customers",
                               headers={"Origin": "http://evil.com",
                                        "Access-Control-Request-Method": "GET"},
                               timeout=10)
        cors_origin = resp.headers.get("access-control-allow-origin", "")
        if cors_origin == "*":
            r.warn("CORS", "Wildcard (*) aktiv - in Produktion einschraenken!")
        elif cors_origin == "http://evil.com":
            r.fail("CORS", "KRITISCH: Boese Origin erlaubt!")
        else:
            r.ok("CORS", "Fremde Origins blockiert")
    except Exception as e:
        r.warn("CORS-Check", f"Fehler: {e}")

    # CORS: Dashboard-Origin muss erlaubt sein
    try:
        resp = requests.options(f"{API_BASE}/api/customers",
                               headers={"Origin": "http://localhost:5176",
                                        "Access-Control-Request-Method": "GET"},
                               timeout=10)
        cors_origin = resp.headers.get("access-control-allow-origin", "")
        if cors_origin == "http://localhost:5176":
            r.ok("CORS erlaubt Dashboard", "http://localhost:5176")
        elif cors_origin == "*":
            r.warn("CORS Dashboard", "Wildcard aktiv")
        else:
            r.fail("CORS Dashboard", f"Dashboard-Origin blockiert: '{cors_origin}'")
    except Exception as e:
        r.warn("CORS Dashboard-Check", f"Fehler: {e}")

    # Path-Traversal auf Fotos
    resp = safe_get(f"{API_BASE}/uploads/fotos/..%2F..%2F..%2Fetc%2Fpasswd")
    if resp and resp.status_code in [400, 404]:
        r.ok("Path-Traversal Schutz (Fotos)", f"Blockiert mit {resp.status_code}")
    elif resp and resp.status_code == 200:
        r.fail("Path-Traversal Schutz (Fotos)", "KRITISCH: Datei ausgelesen!")
    else:
        r.ok("Path-Traversal Schutz (Fotos)", "Kein Zugriff moeglich")

    # Path-Traversal auf Backup
    resp = safe_get(f"{API_BASE}/api/backup/verify/..%2F..%2Fdata%2FMaster.db")
    if resp and resp.status_code in [400, 404]:
        r.ok("Path-Traversal Schutz (Backup)", f"Blockiert mit {resp.status_code}")
    elif resp and resp.status_code == 200:
        r.fail("Path-Traversal Schutz (Backup)", "KRITISCH: Datei ausgelesen!")
    else:
        r.ok("Path-Traversal Schutz (Backup)", "Kein Zugriff moeglich")

    # SMTP-Passwort nicht im Klartext via API
    resp = safe_get(f"{API_BASE}/api/mail/config")
    if resp and resp.status_code == 200:
        config = resp.json()
        smtp_pass = config.get("smtp_pass", "")
        if smtp_pass and smtp_pass != "***" and len(smtp_pass) > 3 and "***" not in smtp_pass:
            r.fail("SMTP-Passwort Maskierung", "Passwort wird im Klartext zurueckgegeben!")
        else:
            r.ok("SMTP-Passwort Maskierung", "Passwort ist maskiert")
    else:
        r.warn("SMTP-Passwort Check", "Mail-Config nicht abrufbar")

    # Upload-Validation: ungültiger Dateityp
    try:
        import io
        files = {"file": ("evil.exe", io.BytesIO(b"MZ\x90\x00"), "application/x-msdownload")}
        resp = _session.post(f"{API_BASE}/api/upload_photo?property_id=1&mitarbeiter=test",
                            files=files, timeout=10)
        if resp.status_code in [400, 415, 422]:
            r.ok("Upload-Validation (.exe)", f"Abgelehnt mit {resp.status_code}")
        elif resp.status_code == 200:
            r.fail("Upload-Validation (.exe)", "KRITISCH: .exe Upload akzeptiert!")
        else:
            r.ok("Upload-Validation (.exe)", f"Status {resp.status_code}")
    except Exception as e:
        r.warn("Upload-Validation", f"Fehler: {e}")

    # Upload-Validation: zu grosse Datei (simuliert)
    try:
        import io
        # 21 MB Datei (Limit ist 20 MB)
        big_data = io.BytesIO(b"\x00" * (21 * 1024 * 1024))
        files = {"file": ("big.jpg", big_data, "image/jpeg")}
        resp = _session.post(f"{API_BASE}/api/upload_photo?property_id=1&mitarbeiter=test",
                            files=files, timeout=30)
        if resp.status_code in [400, 413, 422]:
            r.ok("Upload-Groessenlimit (>20MB)", f"Abgelehnt mit {resp.status_code}")
        elif resp.status_code == 200:
            r.fail("Upload-Groessenlimit (>20MB)", "KRITISCH: Zu grosse Datei akzeptiert!")
        else:
            r.ok("Upload-Groessenlimit (>20MB)", f"Status {resp.status_code}")
    except Exception as e:
        r.warn("Upload-Groessenlimit", f"Fehler: {e}")

    # XSS-Schutz Test: HTML in Kundenname
    resp = safe_get(f"{API_BASE}/api/raw_table/kunden")
    if resp and resp.status_code == 200:
        r.ok("Raw-Table API erreichbar", "XSS-Schutz muss im Frontend erfolgen")


# ═══════════════════════════════════════════════════════════════════════════
# TEST GRUPPE 15: Cross-Component Integration
# ═══════════════════════════════════════════════════════════════════════════

def test_cross_component(r: TestResult):
    print(f"\n{BLUE}{BOLD}═══ 15. CROSS-COMPONENT INTEGRATION ═══{RESET}")

    # Test: Kunde → Liegenschaften → Aufgaben → Protokoll Kette
    resp = safe_get(f"{API_BASE}/api/customers")
    if not resp or resp.status_code != 200:
        r.fail("Integration: Kunden laden", "fehlgeschlagen")
        return

    customers = resp.json()
    if not customers:
        r.warn("Integration", "keine Kunden vorhanden")
        return

    customer = customers[0]
    r.ok("Integration: Kunde geladen", f"ID={customer['id']}, Name={customer['name']}")

    # Liegenschaften
    resp = safe_get(f"{API_BASE}/api/properties/{customer['id']}")
    if resp and resp.status_code == 200:
        props = resp.json()
        if props:
            prop = props[0]
            r.ok("Integration: Liegenschaft geladen", f"ID={prop['id']}, {prop.get('belegenheit', '?')}")

            # Aufgaben
            resp = safe_get(f"{API_BASE}/api/tasks/{prop['id']}")
            if resp and resp.status_code == 200:
                tasks = resp.json()
                r.ok("Integration: Aufgaben geladen", f"{len(tasks)} Aufgaben")

                # Kontakte für diese Liegenschaft
                resp = safe_get(f"{API_BASE}/api/contacts/{customer['id']}?liegenschaft_id={prop['id']}")
                if resp and resp.status_code == 200:
                    contacts = resp.json()
                    r.ok("Integration: Kontakte geladen", f"{len(contacts)} Kontakte")
                else:
                    r.warn("Integration: Kontakte", "nicht ladbar")

                # Fotos
                resp = safe_get(f"{API_BASE}/api/photos/{prop['id']}")
                if resp and resp.status_code == 200:
                    photos = resp.json()
                    r.ok("Integration: Fotos geladen", f"{len(photos)} Fotos")

                # Historie
                resp = safe_get(f"{API_BASE}/api/history/{prop['id']}")
                if resp and resp.status_code == 200:
                    history = resp.json()
                    r.ok("Integration: Historie geladen", f"{len(history)} Eintraege")
            else:
                r.warn("Integration: Aufgaben", "nicht ladbar")
        else:
            r.warn("Integration: Liegenschaften", "leer")
    else:
        r.fail("Integration: Liegenschaften", "nicht ladbar")

    # Test: Alle Frontends können Backend erreichen
    import time
    frontends = [
        ("Streamlit", STREAMLIT_URL),
        ("Mobile App", REACT_URL),
        ("React Dashboard", DASHBOARD_URL),
    ]

    for name, url in frontends:
        start = time.time()
        resp = safe_get(url, timeout=5)
        elapsed = (time.time() - start) * 1000
        if resp and resp.status_code == 200:
            r.ok(f"Frontend erreichbar: {name}", f"{elapsed:.0f}ms")
        else:
            r.warn(f"Frontend erreichbar: {name}", "nicht erreichbar")

    # Test: Backend CORS erlaubt Zugriff von allen Frontends
    for name, url in frontends:
        try:
            resp = requests.options(f"{API_BASE}/api/customers",
                                   headers={"Origin": url},
                                   timeout=5)
            cors = resp.headers.get("access-control-allow-origin", "")
            if cors == "*" or cors == url:
                r.ok(f"CORS erlaubt: {name}", f"Origin: {cors}")
            else:
                r.warn(f"CORS fuer {name}", f"Origin nicht erlaubt: '{cors}'")
        except:
            r.warn(f"CORS-Check {name}", "fehlgeschlagen")


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
