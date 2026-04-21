"""
GreenZone Belastungstest
========================
Testet das System unter Last OHNE es zu beschädigen.
Läuft gegen den laufenden Server (localhost).
"""
import time
import json
import threading
import statistics
import urllib.request
import urllib.error
import sys
import os

API_BASE = "http://localhost:8510/api"
API_KEY = ""

# API-Key aus .env laden
env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
if os.path.exists(env_path):
    with open(env_path) as f:
        for line in f:
            if line.startswith("API_KEY="):
                API_KEY = line.strip().split("=", 1)[1]


def api_get(path, token=None):
    """GET Request mit Zeitmessung."""
    url = f"{API_BASE}{path}"
    req = urllib.request.Request(url)
    req.add_header("X-API-Key", API_KEY)
    if token:
        req.add_header("Authorization", f"Bearer {token}")

    start = time.time()
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = resp.read()
            duration = time.time() - start
            return {"status": resp.status, "duration": duration, "size": len(data), "error": None}
    except urllib.error.HTTPError as e:
        duration = time.time() - start
        return {"status": e.code, "duration": duration, "size": 0, "error": str(e)}
    except Exception as e:
        duration = time.time() - start
        return {"status": 0, "duration": duration, "size": 0, "error": str(e)}


def api_post(path, body, token=None):
    """POST Request mit Zeitmessung."""
    url = f"{API_BASE}{path}"
    data = json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, method="POST")
    req.add_header("X-API-Key", API_KEY)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")

    start = time.time()
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            result = resp.read()
            duration = time.time() - start
            return {"status": resp.status, "duration": duration, "size": len(result), "error": None}
    except urllib.error.HTTPError as e:
        duration = time.time() - start
        return {"status": e.code, "duration": duration, "size": 0, "error": str(e)}
    except Exception as e:
        duration = time.time() - start
        return {"status": 0, "duration": duration, "size": 0, "error": str(e)}


def get_jwt():
    """Login und JWT Token holen."""
    env_pw = ""
    if os.path.exists(env_path):
        with open(env_path) as f:
            for line in f:
                if line.startswith("SUPERUSER_PASSWORD="):
                    env_pw = line.strip().split("=", 1)[1]

    result = api_post("/auth/login", {"username": "admin", "password": env_pw})
    if result["status"] == 200:
        return None  # Kann Token nicht aus raw bytes parsen
    return None


class LoadTestResult:
    def __init__(self, name):
        self.name = name
        self.results = []
        self.lock = threading.Lock()

    def add(self, result):
        with self.lock:
            self.results.append(result)

    def summary(self):
        if not self.results:
            return f"  {self.name}: Keine Ergebnisse"

        durations = [r["duration"] for r in self.results]
        errors = [r for r in self.results if r["status"] != 200]

        return (
            f"  {self.name}:\n"
            f"    Requests:  {len(self.results)}\n"
            f"    Fehler:    {len(errors)} ({len(errors)/len(self.results)*100:.1f}%)\n"
            f"    Avg:       {statistics.mean(durations)*1000:.0f}ms\n"
            f"    Median:    {statistics.median(durations)*1000:.0f}ms\n"
            f"    P95:       {sorted(durations)[int(len(durations)*0.95)]*1000:.0f}ms\n"
            f"    Max:       {max(durations)*1000:.0f}ms\n"
            f"    Min:       {min(durations)*1000:.0f}ms"
        )


def run_concurrent(func, n_threads, n_requests_per_thread, result_collector):
    """Führt func parallel aus."""
    def worker():
        for _ in range(n_requests_per_thread):
            r = func()
            result_collector.add(r)

    threads = []
    for _ in range(n_threads):
        t = threading.Thread(target=worker)
        threads.append(t)
        t.start()

    for t in threads:
        t.join(timeout=60)


def main():
    print("")
    print("=" * 60)
    print("  GreenZone Belastungstest")
    print("=" * 60)
    print("")

    # Prüfe ob Server erreichbar
    check = api_get("/healthcheck")
    if check["status"] != 200:
        print(f"[!!] Server nicht erreichbar: {check['error']}")
        sys.exit(1)
    print(f"[OK] Server erreichbar ({check['duration']*1000:.0f}ms)")
    print("")

    # ═══════════════════════════════════════════
    # Test 1: Healthcheck unter Last
    # ═══════════════════════════════════════════
    print("── Test 1: Healthcheck (10 Threads x 20 Requests) ──")
    r1 = LoadTestResult("Healthcheck")
    start = time.time()
    run_concurrent(lambda: api_get("/healthcheck"), 10, 20, r1)
    print(f"  Dauer: {time.time()-start:.1f}s")
    print(r1.summary())
    print("")

    # ═══════════════════════════════════════════
    # Test 2: Kunden-API unter Last
    # ═══════════════════════════════════════════
    print("── Test 2: Kunden-API (10 Threads x 10 Requests) ──")
    r2 = LoadTestResult("GET /customers")
    start = time.time()
    run_concurrent(lambda: api_get("/customers"), 10, 10, r2)
    print(f"  Dauer: {time.time()-start:.1f}s")
    print(r2.summary())
    print("")

    # ═══════════════════════════════════════════
    # Test 3: Map Properties (großer Response)
    # ═══════════════════════════════════════════
    print("── Test 3: Map Properties (5 Threads x 10 Requests) ──")
    r3 = LoadTestResult("GET /map_properties")
    start = time.time()
    run_concurrent(lambda: api_get("/map_properties"), 5, 10, r3)
    print(f"  Dauer: {time.time()-start:.1f}s")
    print(r3.summary())
    print("")

    # ═══════════════════════════════════════════
    # Test 4: Stats (DB-Aggregation)
    # ═══════════════════════════════════════════
    print("── Test 4: Stats / Aggregation (5 Threads x 10 Requests) ──")
    r4 = LoadTestResult("GET /stats")
    start = time.time()
    run_concurrent(lambda: api_get("/stats"), 5, 10, r4)
    print(f"  Dauer: {time.time()-start:.1f}s")
    print(r4.summary())
    print("")

    # ═══════════════════════════════════════════
    # Test 5: Controlling (komplexe Query)
    # ═══════════════════════════════════════════
    print("── Test 5: Controlling (5 Threads x 5 Requests) ──")
    r5 = LoadTestResult("GET /controlling")
    start = time.time()
    run_concurrent(lambda: api_get("/controlling"), 5, 5, r5)
    print(f"  Dauer: {time.time()-start:.1f}s")
    print(r5.summary())
    print("")

    # ═══════════════════════════════════════════
    # Test 6: Gemischte Last (realistisch)
    # ═══════════════════════════════════════════
    print("── Test 6: Gemischte Last (20 Threads, je 10 Requests) ──")
    endpoints = [
        "/healthcheck", "/customers", "/map_properties", "/stats",
        "/properties/1", "/tasks/1", "/history/1", "/controlling",
        "/map_annotations/1", "/map_annotations_bulk",
    ]
    r6 = LoadTestResult("Gemischt")
    import random
    start = time.time()
    run_concurrent(lambda: api_get(random.choice(endpoints)), 20, 10, r6)
    print(f"  Dauer: {time.time()-start:.1f}s")
    print(r6.summary())
    print("")

    # ═══════════════════════════════════════════
    # Test 7: Concurrent Logins
    # ═══════════════════════════════════════════
    print("── Test 7: Login-Endpunkt (5 Threads x 5 Requests) ──")
    r7 = LoadTestResult("POST /auth/login")
    env_pw = ""
    if os.path.exists(env_path):
        with open(env_path) as f:
            for line in f:
                if line.startswith("SUPERUSER_PASSWORD="):
                    env_pw = line.strip().split("=", 1)[1]
    start = time.time()
    run_concurrent(lambda: api_post("/auth/login", {"username": "admin", "password": env_pw}), 5, 5, r7)
    print(f"  Dauer: {time.time()-start:.1f}s")
    print(r7.summary())
    print("")

    # ═══════════════════════════════════════════
    # Test 8: DB Lese-Last (Raw Table)
    # ═══════════════════════════════════════════
    print("── Test 8: Raw Table Lesen (5 Threads x 10 Requests) ──")
    tables = ["/raw_table/kunden", "/raw_table/liegenschaften", "/raw_table/leistungen"]
    r8 = LoadTestResult("GET /raw_table/*")
    start = time.time()
    run_concurrent(lambda: api_get(random.choice(tables)), 5, 10, r8)
    print(f"  Dauer: {time.time()-start:.1f}s")
    print(r8.summary())
    print("")

    # ═══════════════════════════════════════════
    # Zusammenfassung
    # ═══════════════════════════════════════════
    all_results = []
    for r in [r1, r2, r3, r4, r5, r6, r7, r8]:
        all_results.extend(r.results)

    total = len(all_results)
    errors = len([r for r in all_results if r["status"] != 200])
    durations = [r["duration"] for r in all_results]

    print("=" * 60)
    print("  ZUSAMMENFASSUNG")
    print("=" * 60)
    print(f"  Gesamt-Requests:    {total}")
    print(f"  Fehler:             {errors} ({errors/total*100:.1f}%)")
    print(f"  Durchschnitt:       {statistics.mean(durations)*1000:.0f}ms")
    print(f"  Median:             {statistics.median(durations)*1000:.0f}ms")
    print(f"  P95:                {sorted(durations)[int(len(durations)*0.95)]*1000:.0f}ms")
    print(f"  P99:                {sorted(durations)[int(len(durations)*0.99)]*1000:.0f}ms")
    print(f"  Maximum:            {max(durations)*1000:.0f}ms")
    print(f"  Requests/Sekunde:   {total/sum(durations):.0f}")
    print("")

    # Bewertung
    error_rate = errors / total * 100
    avg_ms = statistics.mean(durations) * 1000
    p95_ms = sorted(durations)[int(len(durations) * 0.95)] * 1000

    print("  BEWERTUNG:")
    if error_rate == 0 and avg_ms < 200 and p95_ms < 500:
        print("  ✅ AUSGEZEICHNET — System ist stabil und schnell")
    elif error_rate < 1 and avg_ms < 500 and p95_ms < 1000:
        print("  ✅ GUT — System ist stabil unter Last")
    elif error_rate < 5 and avg_ms < 1000:
        print("  ⚠️  AKZEPTABEL — System funktioniert, aber langsamer unter Last")
    else:
        print("  ❌ PROBLEMATISCH — System hat Probleme unter Last")
    print("")

    # System-Status nach dem Test
    print("  System nach Belastungstest:")
    import subprocess
    load = open("/proc/loadavg").read().split()[:3]
    print(f"    CPU Load: {' '.join(load)}")
    mem = subprocess.run(["free", "-m"], capture_output=True, text=True)
    for line in mem.stdout.split("\n"):
        if "Mem:" in line:
            parts = line.split()
            print(f"    RAM: {parts[2]}MB / {parts[1]}MB ({int(parts[2])/int(parts[1])*100:.1f}%)")

    # Healthcheck nach dem Test
    final = api_get("/healthcheck")
    print(f"    Healthcheck: {'OK' if final['status'] == 200 else 'FEHLER'} ({final['duration']*1000:.0f}ms)")
    print("")


if __name__ == "__main__":
    main()
