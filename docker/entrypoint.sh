#!/bin/bash
set -e

echo ""
echo "  ╔═══════════════════════════════════════════════╗"
echo "  ║     HOHENBERG PFLEGEMANAGER - GreenZone       ║"
echo "  ║              Docker Container                 ║"
echo "  ╚═══════════════════════════════════════════════╝"
echo ""

# Verzeichnisse sicherstellen
mkdir -p /app/data /app/uploads/fotos /app/backups /app/logs

# .env prüfen
if [ ! -f /app/.env ]; then
    echo "[!!] FEHLER: /app/.env nicht gefunden!"
    echo "     Bitte .env als Volume mounten oder in /app/.env bereitstellen."
    echo ""
    echo "     Beispiel:"
    echo "       docker run -v /pfad/zur/.env:/app/.env greenzone"
    echo ""
    exit 1
fi

echo "[1/3] Backend starten..."
cd /app
python3 -m uvicorn backend.main:app \
    --host 127.0.0.1 --port 8510 \
    > /app/logs/backend.log 2>&1 &

# Warten bis Backend bereit
for i in $(seq 1 15); do
    if curl -sf http://127.0.0.1:8510/api/healthcheck > /dev/null 2>&1; then
        echo "  [OK] Backend API :8510"
        break
    fi
    sleep 1
done

echo "[2/3] Nginx starten..."
nginx
echo "  [OK] Nginx :80"

echo ""
echo "  ╔═══════════════════════════════════════════════╗"
echo "  ║           Container gestartet!                ║"
echo "  ╠═══════════════════════════════════════════════╣"
echo "  ║  Dashboard:  http://localhost/dashboard/      ║"
echo "  ║  Mobile App: http://localhost/mobile/         ║"
echo "  ║  API:        http://localhost/api/healthcheck ║"
echo "  ╚═══════════════════════════════════════════════╝"
echo ""

# Backend im Vordergrund halten (damit Container nicht stoppt)
tail -f /app/logs/backend.log
