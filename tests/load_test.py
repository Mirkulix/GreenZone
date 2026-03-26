"""
Belastungstest -- Gartenpflege System
Testet: Backend-API, Datenbank, Frontend gleichzeitig
"""
import time
import json
import sqlite3
import threading
import statistics
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.request import urlopen, Request
from urllib.error import URLError

BACKEND = "http://localhost:8510"
FRONTEND = "http://localhost:5175"
DASHBOARD = "http://localhost:8501"
DB_PATH = "C:/Users/a.b/Desktop/Coding/Gartenpflege/data/Master.db"

# Farben fuer Terminal
GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
BOLD = "\033[1m"
RESET = "\033[0m"


def api_get(path):
    """GET-Request an Backend-API."""
    start = time.perf_counter()
    try:
        req = Request(f"{BACKEND}{path}")
        with urlopen(req, timeout=15) as resp:
            data = resp.read()
            duration = time.perf_counter() - start
            return {"ok": True, "ms": round(duration * 1000, 1), "status": resp.status, "size": len(data)}
    except Exception as e:
        duration = time.perf_counter() - start
        return {"ok": False, "ms": round(duration * 1000, 1), "error": str(e)}


def api_post(path, body):
    """POST-Request an Backend-API."""
    start = time.perf_counter()
    try:
        req = Request(f"{BACKEND}{path}", data=json.dumps(body).encode(), method="POST")
        req.add_header("Content-Type", "application/json")
        with urlopen(req, timeout=15) as resp:
            data = resp.read()
            duration = time.perf_counter() - start
            return {"ok": True, "ms": round(duration * 1000, 1), "status": resp.status}
    except Exception as e:
        duration = time.perf_counter() - start
        return {"ok": False, "ms": round(duration * 1000, 1), "error": str(e)}


def http_get(url):
    """Einfacher GET-Request."""
    start = time.perf_counter()
    try:
        with urlopen(url, timeout=15) as resp:
            data = resp.read()
            duration = time.perf_counter() - start
            return {"ok": True, "ms": round(duration * 1000, 1), "size": len(data)}
    except Exception as e:
        duration = time.perf_counter() - start
        return {"ok": False, "ms": round(duration * 1000, 1), "error": str(e)}


def db_direct_query():
    """Direkter DB-Zugriff (simuliert Dashboard-Queries)."""
    start = time.perf_counter()
    try:
        conn = sqlite3.connect(DB_PATH, timeout=30)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=30000")
        c = conn.cursor()
        # Mehrere typische Queries
        c.execute("SELECT COUNT(*) FROM kunden")
        c.execute("SELECT COUNT(*) FROM liegenschaften")
        c.execute("SELECT COUNT(*) FROM leistungen")
        c.execute("""SELECT k.name, COUNT(l.id) FROM kunden k
                     LEFT JOIN liegenschaften l ON k.id = l.kunden_id
                     GROUP BY k.id ORDER BY k.name""")
        c.fetchall()
        c.execute("""SELECT l.belegenheit, le.kategorie, le.aufgabe
                     FROM leistungen le
                     JOIN liegenschaften l ON le.liegenschaft_id = l.id
                     LIMIT 100""")
        c.fetchall()
        conn.close()
        duration = time.perf_counter() - start
        return {"ok": True, "ms": round(duration * 1000, 1)}
    except Exception as e:
        duration = time.perf_counter() - start
        return {"ok": False, "ms": round(duration * 1000, 1), "error": str(e)}


def db_write_query():
    """DB-Schreibzugriff (INSERT + DELETE)."""
    start = time.perf_counter()
    try:
        conn = sqlite3.connect(DB_PATH, timeout=30)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=30000")
        # Temporaeren Eintrag schreiben und gleich loeschen
        c = conn.cursor()
        c.execute("INSERT INTO arbeitsprotokolle (leistung_id, liegenschaft_id, datum, mitarbeiter, status) VALUES (1, 1, '2099-01-01', 'LOADTEST', 'test')")
        row_id = c.lastrowid
        conn.commit()
        c.execute("DELETE FROM arbeitsprotokolle WHERE id = ?", (row_id,))
        conn.commit()
        conn.close()
        duration = time.perf_counter() - start
        return {"ok": True, "ms": round(duration * 1000, 1)}
    except Exception as e:
        duration = time.perf_counter() - start
        return {"ok": False, "ms": round(duration * 1000, 1), "error": str(e)}


def simulate_user(user_id):
    """Simuliert einen kompletten User-Workflow."""
    results = []

    # 1. Frontend laden
    r = http_get(FRONTEND)
    results.append(("Frontend laden", r))

    # 2. Kundenliste laden
    r = api_get("/api/customers")
    results.append(("Kundenliste", r))

    # 3. Liegenschaften fuer Kunde 8 (BGFG)
    r = api_get("/api/properties/8")
    results.append(("Liegenschaften", r))

    # 4. Leistungen fuer Liegenschaft
    r = api_get("/api/tasks/311")
    results.append(("Leistungen", r))

    # 5. Kontakte laden
    r = api_get("/api/contacts/8")
    results.append(("Kontakte", r))

    # 6. Fotos laden
    r = api_get("/api/photos/311")
    results.append(("Fotos", r))

    # 7. SMTP Config laden
    r = api_get("/api/mail/config")
    results.append(("Mail-Config", r))

    # 8. Vorlagen laden
    r = api_get("/api/mail/vorlagen")
    results.append(("Vorlagen", r))

    # 9. DB direkter Lesezugriff (wie Streamlit)
    r = db_direct_query()
    results.append(("DB-Lesen", r))

    # 10. DB Schreibzugriff
    r = db_write_query()
    results.append(("DB-Schreiben", r))

    return user_id, results


def run_load_test(num_users):
    """Fuehrt den Belastungstest mit N gleichzeitigen Usern durch."""
    print(f"\n{BOLD}{CYAN}{'='*70}{RESET}")
    print(f"{BOLD}{CYAN}  BELASTUNGSTEST -- {num_users} gleichzeitige User{RESET}")
    print(f"{BOLD}{CYAN}{'='*70}{RESET}\n")

    all_results = {}
    errors = 0
    total_ops = 0

    start_time = time.perf_counter()

    with ThreadPoolExecutor(max_workers=num_users) as pool:
        futures = {pool.submit(simulate_user, i+1): i+1 for i in range(num_users)}
        for future in as_completed(futures):
            user_id, results = future.result()
            for op_name, result in results:
                total_ops += 1
                if op_name not in all_results:
                    all_results[op_name] = {"ok": 0, "fail": 0, "times": []}
                if result["ok"]:
                    all_results[op_name]["ok"] += 1
                    all_results[op_name]["times"].append(result["ms"])
                else:
                    all_results[op_name]["fail"] += 1
                    errors += 1

    total_time = time.perf_counter() - start_time

    # Ergebnisse anzeigen
    print(f"{'Operation':<20} {'OK':>5} {'Fail':>5} {'Avg ms':>8} {'P50':>8} {'P95':>8} {'Max':>8}")
    print(f"{'-'*70}")

    for op_name in ["Frontend laden", "Kundenliste", "Liegenschaften", "Leistungen",
                     "Kontakte", "Fotos", "Mail-Config", "Vorlagen", "DB-Lesen", "DB-Schreiben"]:
        if op_name not in all_results:
            continue
        r = all_results[op_name]
        times = sorted(r["times"]) if r["times"] else [0]
        avg = statistics.mean(times)
        p50 = times[len(times)//2]
        p95 = times[int(len(times)*0.95)]
        mx = max(times)
        status = GREEN + "OK" + RESET if r["fail"] == 0 else RED + f'{r["fail"]} FAIL' + RESET
        color = GREEN if avg < 200 else YELLOW if avg < 1000 else RED
        print(f"  {op_name:<18} {r['ok']:>5} {r['fail']:>5} {color}{avg:>7.1f}{RESET} {p50:>7.1f} {p95:>7.1f} {mx:>7.1f}")

    # Zusammenfassung
    total_ok = sum(r["ok"] for r in all_results.values())
    total_fail = sum(r["fail"] for r in all_results.values())
    all_times = []
    for r in all_results.values():
        all_times.extend(r["times"])

    print(f"\n{BOLD}{'='*70}{RESET}")
    print(f"  {BOLD}User:{RESET}           {num_users} gleichzeitig")
    print(f"  {BOLD}Operationen:{RESET}     {total_ops} total ({total_ok} OK, {total_fail} Fehler)")
    print(f"  {BOLD}Fehlerrate:{RESET}      {total_fail/total_ops*100:.1f}%")
    print(f"  {BOLD}Gesamtzeit:{RESET}      {total_time:.1f}s")
    print(f"  {BOLD}Durchsatz:{RESET}       {total_ops/total_time:.0f} ops/sec")
    if all_times:
        print(f"  {BOLD}Avg Antwortzeit:{RESET} {statistics.mean(all_times):.1f}ms")
        print(f"  {BOLD}P95 Antwortzeit:{RESET} {sorted(all_times)[int(len(all_times)*0.95)]:.1f}ms")

    if total_fail == 0:
        print(f"\n  {GREEN}{BOLD}ERGEBNIS: BESTANDEN -- 0 Fehler bei {num_users} Usern{RESET}")
    else:
        print(f"\n  {RED}{BOLD}ERGEBNIS: {total_fail} FEHLER bei {num_users} Usern{RESET}")

    return total_fail == 0


# ═══════════════════════════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    print(f"\n{BOLD}{CYAN}{'='*58}{RESET}")
    print(f"{BOLD}{CYAN}  GARTENPFLEGE -- SYSTEM-BELASTUNGSTEST{RESET}")
    print(f"{BOLD}{CYAN}  Backend + Datenbank + Frontend{RESET}")
    print(f"{BOLD}{CYAN}{'='*58}{RESET}")

    # Vorcheck: Sind alle Services erreichbar?
    print(f"\n{BOLD}Vorcheck:{RESET}")
    checks = [
        ("Backend API", f"{BACKEND}/api/customers"),
        ("Frontend", FRONTEND),
    ]
    all_ok = True
    for name, url in checks:
        try:
            with urlopen(url, timeout=5) as r:
                print(f"  {GREEN}[OK]{RESET} {name} erreichbar (Port {url.split(':')[-1].split('/')[0]})")
        except Exception as e:
            print(f"  {RED}[FAIL]{RESET} {name} NICHT erreichbar: {e}")
            all_ok = False

    # DB Check
    try:
        conn = sqlite3.connect(DB_PATH, timeout=5)
        conn.execute("SELECT COUNT(*) FROM kunden")
        conn.close()
        print(f"  {GREEN}[OK]{RESET} Datenbank erreichbar")
    except Exception as e:
        print(f"  {RED}[FAIL]{RESET} Datenbank NICHT erreichbar: {e}")
        all_ok = False

    if not all_ok:
        print(f"\n{RED}Abbruch: Nicht alle Services erreichbar.{RESET}")
        exit(1)

    # Stufentest: 10 → 20 → 50 → 100 → 200 User
    test_levels = [10, 20, 50, 100, 200]
    max_passed = 0

    for level in test_levels:
        passed = run_load_test(level)
        if passed:
            max_passed = level
        else:
            print(f"\n{YELLOW}Abbruch bei {level} Usern -- Fehler aufgetreten.{RESET}")
            break

    # Endergebnis
    print(f"\n{BOLD}{CYAN}{'='*70}{RESET}")
    print(f"{BOLD}{CYAN}  ENDERGEBNIS{RESET}")
    print(f"{BOLD}{CYAN}{'='*70}{RESET}")
    print(f"\n  {BOLD}Maximale gleichzeitige User ohne Fehler: {GREEN}{max_passed}{RESET}")
    print(f"  {BOLD}10 Operationen pro User (API + DB + Frontend){RESET}")
    print(f"  {BOLD}= {max_passed * 10} gleichzeitige Operationen fehlerfrei{RESET}\n")
