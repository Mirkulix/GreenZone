"""
GreenZone — Wie viele gleichzeitige Benutzer hält das System aus?
=================================================================
Simuliert echte Benutzer-Szenarien:
- Dashboard öffnen (Kunden laden, Stats laden)
- Liegenschaft anschauen (Properties, Tasks, Kontakte)
- Karte öffnen (Map Properties, Annotationen)
- Controlling aufrufen
"""
import time
import json
import threading
import statistics
import urllib.request
import urllib.error
import os

API_BASE = "http://localhost:8510/api"
API_KEY = ""

env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
if os.path.exists(env_path):
    with open(env_path) as f:
        for line in f:
            if line.startswith("API_KEY="):
                API_KEY = line.strip().split("=", 1)[1]


def api_get(path):
    req = urllib.request.Request(f"{API_BASE}{path}")
    req.add_header("X-API-Key", API_KEY)
    start = time.time()
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            resp.read()
            return {"ok": True, "ms": (time.time() - start) * 1000}
    except Exception as e:
        return {"ok": False, "ms": (time.time() - start) * 1000, "error": str(e)[:80]}


def simulate_user(user_id, results):
    """Simuliert einen echten Benutzer der das Dashboard verwendet."""
    user_results = []

    # 1. Dashboard öffnen — Kunden + Stats laden
    user_results.append(("customers", api_get("/customers")))
    user_results.append(("stats", api_get("/stats")))
    user_results.append(("history_all", api_get("/history_all")))

    # 2. Liegenschaft anschauen
    user_results.append(("properties", api_get("/properties/1")))
    user_results.append(("tasks", api_get("/tasks/1")))
    user_results.append(("contacts", api_get("/contacts_full/1")))

    # 3. Karte öffnen
    user_results.append(("map_props", api_get("/map_properties")))
    user_results.append(("annotations", api_get("/map_annotations/1")))
    user_results.append(("annotations_bulk", api_get("/map_annotations_bulk")))

    # 4. Controlling
    user_results.append(("controlling", api_get("/controlling")))

    # 5. Andere Liegenschaft
    user_results.append(("properties_2", api_get("/properties/2")))
    user_results.append(("tasks_2", api_get("/tasks/2")))

    with results["lock"]:
        results["users"].append({
            "user_id": user_id,
            "requests": user_results,
            "total_ms": sum(r[1]["ms"] for r in user_results),
            "errors": sum(1 for r in user_results if not r[1]["ok"]),
        })


def run_test(n_users, label):
    """Startet n_users gleichzeitige Benutzer."""
    results = {"users": [], "lock": threading.Lock()}
    threads = []

    start = time.time()
    for i in range(n_users):
        t = threading.Thread(target=simulate_user, args=(i, results))
        threads.append(t)
        t.start()

    for t in threads:
        t.join(timeout=60)

    wall_time = time.time() - start

    # Auswertung
    total_requests = sum(len(u["requests"]) for u in results["users"])
    total_errors = sum(u["errors"] for u in results["users"])
    all_ms = []
    for u in results["users"]:
        for name, r in u["requests"]:
            all_ms.append(r["ms"])

    user_times = [u["total_ms"] for u in results["users"]]

    print(f"\n{'─' * 55}")
    print(f"  {label}: {n_users} gleichzeitige Benutzer")
    print(f"{'─' * 55}")
    print(f"  Requests gesamt:      {total_requests}")
    print(f"  Fehler:               {total_errors} ({total_errors/total_requests*100:.1f}%)")
    print(f"  Wall-Time:            {wall_time:.1f}s")
    print(f"  Requests/Sekunde:     {total_requests/wall_time:.0f}")
    print(f"")
    print(f"  Response-Zeiten (einzelne Requests):")
    print(f"    Durchschnitt:       {statistics.mean(all_ms):.0f}ms")
    print(f"    Median:             {statistics.median(all_ms):.0f}ms")
    print(f"    P95:                {sorted(all_ms)[int(len(all_ms)*0.95)]:.0f}ms")
    print(f"    Maximum:            {max(all_ms):.0f}ms")
    print(f"")
    print(f"  Benutzer-Erlebnis (alle 12 Requests pro User):")
    print(f"    Schnellster User:   {min(user_times):.0f}ms")
    print(f"    Langsamster User:   {max(user_times):.0f}ms")
    print(f"    Durchschnitt:       {statistics.mean(user_times):.0f}ms")

    return {
        "users": n_users,
        "requests": total_requests,
        "errors": total_errors,
        "error_rate": total_errors / total_requests * 100,
        "rps": total_requests / wall_time,
        "avg_ms": statistics.mean(all_ms),
        "p95_ms": sorted(all_ms)[int(len(all_ms) * 0.95)],
        "max_ms": max(all_ms),
        "wall_time": wall_time,
    }


def main():
    print("")
    print("=" * 55)
    print("  GreenZone — Benutzer-Kapazitätstest")
    print("=" * 55)

    # Prüfe Server
    check = api_get("/healthcheck")
    if not check["ok"]:
        print(f"[!!] Server nicht erreichbar")
        return
    print(f"[OK] Server bereit ({check['ms']:.0f}ms)")

    # Stufenweise steigern
    results = []
    for n in [1, 5, 10, 25, 50, 75, 100]:
        r = run_test(n, f"Stufe {len(results)+1}")
        results.append(r)

        # Wenn Fehlerrate > 10% — abbrechen
        if r["error_rate"] > 10:
            print(f"\n  ⚠️  Fehlerrate > 10% bei {n} Usern — Test beendet")
            break

        # Kurze Pause zwischen Stufen
        time.sleep(1)

    # Zusammenfassung
    print(f"\n{'=' * 55}")
    print(f"  KAPAZITÄTS-ÜBERSICHT")
    print(f"{'=' * 55}")
    print(f"  {'Users':>6} │ {'Req/s':>6} │ {'Avg':>7} │ {'P95':>7} │ {'Max':>7} │ {'Fehler':>7}")
    print(f"  {'─'*6}─┼─{'─'*6}─┼─{'─'*7}─┼─{'─'*7}─┼─{'─'*7}─┼─{'─'*7}")
    for r in results:
        print(f"  {r['users']:>6} │ {r['rps']:>6.0f} │ {r['avg_ms']:>5.0f}ms │ {r['p95_ms']:>5.0f}ms │ {r['max_ms']:>5.0f}ms │ {r['error_rate']:>5.1f}%")

    # Maximale Kapazität bestimmen
    stable = [r for r in results if r["error_rate"] < 5]
    if stable:
        max_users = stable[-1]["users"]
        max_rps = max(r["rps"] for r in stable)
        print(f"\n  ╔═══════════════════════════════════════════════╗")
        print(f"  ║  Max. stabile Benutzer:  {max_users:>4}                ║")
        print(f"  ║  Max. Requests/Sekunde:  {max_rps:>4.0f}                ║")
        print(f"  ╚═══════════════════════════════════════════════╝")
    print("")

    # System-Status
    load = open("/proc/loadavg").read().split()[:3]
    print(f"  System nach Test: CPU {' '.join(load)}")
    final = api_get("/healthcheck")
    print(f"  Healthcheck: {'OK' if final['ok'] else 'FEHLER'} ({final['ms']:.0f}ms)")
    print("")


if __name__ == "__main__":
    main()
