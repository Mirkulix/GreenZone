"""
Geocoding-Script für Liegenschaften ohne Koordinaten
=====================================================
Nutzt OpenStreetMap Nominatim API (kostenlos, max 1 Request/Sekunde)
"""
import sqlite3
import requests
import json
import time
import re
import sys
import os
import warnings

warnings.filterwarnings('ignore')  # Suppress SSL warnings

# Fix Windows Unicode
if sys.platform == 'win32':
    os.environ.setdefault('PYTHONIOENCODING', 'utf-8')
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except:
        pass

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "Master.db")
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"

# Keywords die keine echte Adresse sind
SKIP_KEYWORDS = [
    'Pflegebezirk', 'Spielplatzwartung', 'einzelne RG', 'BGFG Standort',
    'Kostenstelle', '3/5 HH', 'Garagenhof Kr', 'Verwaltung',
    'Othmarschenpark', 'ASBV', 'Puhst', 'Innenbegr', 'Zusätzl',
    'wässern', 'Garagendächer', 'Kreisel Jesdal'
]

# Farben
GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
BLUE = "\033[94m"
BOLD = "\033[1m"
RESET = "\033[0m"


def clean_address(belegenheit):
    """Extrahiert die Hauptadresse aus dem Belegenheit-Text."""
    if not belegenheit:
        return None

    addr = belegenheit.strip()

    # Entferne Klammer-Zusätze wie (Hüth), (Kirche) etc.
    addr = re.sub(r'\s*\([^)]*\)\s*', ' ', addr).strip()

    # Entferne Zusätze wie "Dach", "Tiefgarage", "Schottergang", "Parkplatz", "WEG"
    addr = re.sub(r'\bDach\b', '', addr).strip()
    addr = re.sub(r'\bTiefgarage\b', '', addr).strip()
    addr = re.sub(r'\bSchottergang\b', '', addr).strip()
    addr = re.sub(r'\bParkplatz\b', '', addr).strip()
    addr = re.sub(r'^WEG\s+', '', addr).strip()
    addr = re.sub(r'\bGaragenhof\b.*', '', addr).strip()
    addr = re.sub(r'\s*Ecke\s+.*', '', addr).strip()

    # Bei "/" nimm nur den ersten Teil
    if '/' in addr:
        addr = addr.split('/')[0].strip()

    # Nimm nur den ersten Teil vor Komma
    if ',' in addr:
        addr = addr.split(',')[0].strip()

    # Entferne Hausnummer-Aufzählungen: "6a+b" → "6", "6a-c" → "6"
    addr = re.sub(r'(\d+)\s*[a-z]?\s*\+\s*[a-z]', r'\1', addr)
    addr = re.sub(r'(\d+)\s*[a-z]\s*-\s*[a-z]', r'\1', addr)

    # Hausnummernbereiche: "36-38c" → "36"
    addr = re.sub(r'(\d+)\s*-\s*\d+[a-z]?', r'\1', addr)

    # Entferne trailing Whitespace
    addr = addr.strip()
    # Entferne trailing "-"
    addr = addr.rstrip(' -')

    return addr if addr and len(addr) > 2 else None


def geocode(address, stadtteil="Hamburg"):
    """Geocodiert eine Adresse über Nominatim."""
    queries = []

    # Versuche Straße + Hausnummer zu trennen
    street_match = re.match(r'^(.+?)\s+(\d+\S*)$', address)
    street_name = street_match.group(1) if street_match else address
    house_num = street_match.group(2) if street_match else None

    # Strategie 1: Freitext mit Stadtteil
    if stadtteil and stadtteil != "Unbekannt":
        queries.append(f"{address}, {stadtteil}, Hamburg")

    # Strategie 2: Freitext ohne Stadtteil
    queries.append(f"{address}, Hamburg")

    # Strategie 3: Nur Straßenname ohne Hausnummer
    if house_num:
        if stadtteil and stadtteil != "Unbekannt":
            queries.append(f"{street_name}, {stadtteil}, Hamburg")
        queries.append(f"{street_name}, Hamburg")

    headers = {'User-Agent': 'HohenbergPflegemanager/1.0 (geocoding@hohenberg.de)'}

    for query in queries:
        try:
            resp = requests.get(NOMINATIM_URL, params={
                'q': query, 'format': 'json', 'limit': 1, 'countrycodes': 'de'
            }, headers=headers, verify=False, timeout=10)

            data = resp.json()
            if data:
                lat = float(data[0]['lat'])
                lon = float(data[0]['lon'])
                # Plausibilitätscheck: Norddeutschland / Hamburg Raum
                if 53.2 < lat < 53.8 and 9.4 < lon < 10.6:
                    return lat, lon, query
        except Exception:
            pass

        time.sleep(1.1)  # Nominatim Rate Limit: 1 req/sec

    return None, None, None


def main():
    print(f"\n{'='*70}")
    print(f"{BOLD}  HOHENBERG PFLEGEMANAGER - GEOCODING{RESET}")
    print(f"{'='*70}\n")

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    # Alle ohne Koordinaten
    cur.execute('''SELECT id, belegenheit, stadtteil FROM liegenschaften
                   WHERE latitude IS NULL OR longitude IS NULL OR latitude = 0 OR longitude = 0''')
    rows = [dict(r) for r in cur.fetchall()]

    print(f"  {len(rows)} Liegenschaften ohne Koordinaten gefunden\n")

    updated = 0
    skipped = 0
    failed = 0

    for i, row in enumerate(rows):
        addr = row['belegenheit'] or ''
        stadtteil = row['stadtteil'] or 'Unbekannt'

        # Skip wenn keine echte Adresse
        skip = False
        for kw in SKIP_KEYWORDS:
            if kw.lower() in addr.lower():
                skip = True
                break

        if skip or (stadtteil == 'Unbekannt' and not any(c.isdigit() for c in addr)):
            print(f"  {YELLOW}SKIP{RESET}  ID={row['id']:4d} | {addr[:50]:50s} | keine echte Adresse")
            skipped += 1
            continue

        # Adresse bereinigen
        clean = clean_address(addr)
        if not clean:
            print(f"  {YELLOW}SKIP{RESET}  ID={row['id']:4d} | {addr[:50]:50s} | Adresse nicht parsbar")
            skipped += 1
            continue

        # Geocoding
        print(f"  {BLUE}...{RESET}   ID={row['id']:4d} | {clean[:40]:40s} | {stadtteil}", end="", flush=True)
        lat, lon, query = geocode(clean, stadtteil)

        if lat and lon:
            cur.execute("UPDATE liegenschaften SET latitude = ?, longitude = ? WHERE id = ?",
                       (lat, lon, row['id']))
            conn.commit()
            updated += 1
            print(f"\r  {GREEN}OK{RESET}    ID={row['id']:4d} | {clean[:40]:40s} | {stadtteil:15s} | {lat:.5f}, {lon:.5f}")
        else:
            failed += 1
            print(f"\r  {RED}FAIL{RESET}  ID={row['id']:4d} | {clean[:40]:40s} | {stadtteil:15s} | nicht gefunden")

        time.sleep(1.1)  # Rate limit

    conn.close()

    print(f"\n{'='*70}")
    print(f"{BOLD}  ERGEBNIS{RESET}")
    print(f"{'='*70}")
    print(f"  {GREEN}Aktualisiert: {updated}{RESET}")
    print(f"  {YELLOW}Übersprungen:  {skipped}{RESET}")
    print(f"  {RED}Fehlgeschlagen: {failed}{RESET}")
    print(f"{'='*70}\n")

    return updated


if __name__ == "__main__":
    main()
