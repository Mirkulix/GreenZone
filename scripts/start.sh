#!/bin/bash
# ═══════════════════════════════════════════════════════════════════
#  HOHENBERG PFLEGEMANAGER (GreenZone) - Linux Start/Stop Script
# ═══════════════════════════════════════════════════════════════════

set -e

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PIDFILE="$ROOT/scripts/.greenzone.pids"
LOGDIR="$ROOT/logs"

# Ports
PORT_BACKEND=8510
PORT_DASHBOARD=5174
PORT_MOBILE=5173
PORT_SORTIERER=5175

# Farben
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m'

# ─── Hilfsfunktionen ────────────────────────────────────────────────

banner() {
    echo ""
    echo -e "${CYAN}  ╔═══════════════════════════════════════════════╗${NC}"
    echo -e "${CYAN}  ║     HOHENBERG PFLEGEMANAGER - GreenZone       ║${NC}"
    echo -e "${CYAN}  ╚═══════════════════════════════════════════════╝${NC}"
    echo ""
}

log_ok()   { echo -e "  ${GREEN}[OK]${NC} $1"; }
log_fail() { echo -e "  ${RED}[!!]${NC} $1"; }
log_info() { echo -e "  ${YELLOW}[..]${NC} $1"; }

kill_port() {
    local port=$1
    local pid
    pid=$(lsof -ti :"$port" 2>/dev/null || true)
    if [ -n "$pid" ]; then
        kill $pid 2>/dev/null || true
        sleep 1
        kill -9 $pid 2>/dev/null || true
    fi
}

check_service() {
    local name=$1
    local url=$2
    local max_tries=$3
    local try=0

    while [ $try -lt $max_tries ]; do
        if curl -s --max-time 2 "$url" > /dev/null 2>&1; then
            log_ok "$name"
            return 0
        fi
        try=$((try + 1))
        sleep 1
    done
    log_fail "$name"
    return 1
}

# ─── START ───────────────────────────────────────────────────────────

do_start() {
    banner
    echo -e "  ${CYAN}Starte alle Dienste...${NC}"
    echo ""

    mkdir -p "$LOGDIR"

    # .env pruefen
    if [ ! -f "$ROOT/.env" ]; then
        log_fail ".env Datei fehlt! Bitte anlegen: $ROOT/.env"
        exit 1
    fi

    # Alte Prozesse stoppen falls noch aktiv
    do_stop_quiet

    # 1. Backend (FastAPI)
    log_info "Backend starten (Port $PORT_BACKEND)..."
    cd "$ROOT"
    python3 -m uvicorn backend.main:app \
        --host 127.0.0.1 --port $PORT_BACKEND \
        > "$LOGDIR/backend.log" 2>&1 &
    echo $! >> "$PIDFILE"

    # Warten bis Backend bereit ist
    check_service "Backend API          :$PORT_BACKEND" "http://localhost:$PORT_BACKEND/api/healthcheck" 10

    # 2. React Dashboard (Production Build)
    log_info "React Dashboard starten (Port $PORT_DASHBOARD)..."
    cd "$ROOT/dashboard-react"
    # Build falls dist/ nicht existiert oder älter als src/
    if [ ! -d "dist" ] || [ "$(find src -newer dist/index.html 2>/dev/null | head -1)" ]; then
        npx vite build > /dev/null 2>&1
    fi
    npx vite preview --host 0.0.0.0 --port $PORT_DASHBOARD \
        > "$LOGDIR/dashboard.log" 2>&1 &
    echo $! >> "$PIDFILE"

    # 3. Mobile Frontend (Production Build)
    log_info "Mobile Frontend starten (Port $PORT_MOBILE)..."
    cd "$ROOT/frontend"
    if [ ! -d "dist" ] || [ "$(find src -newer dist/index.html 2>/dev/null | head -1)" ]; then
        npx vite build > /dev/null 2>&1
    fi
    npx vite preview --host 0.0.0.0 --port $PORT_MOBILE \
        > "$LOGDIR/mobile.log" 2>&1 &
    echo $! >> "$PIDFILE"

    # 4. Sortierer (Production Build)
    log_info "Sortierer starten (Port $PORT_SORTIERER)..."
    cd "$ROOT/sortierer"
    if [ -d "src" ]; then
        if [ ! -d "dist" ] || [ "$(find src -newer dist/index.html 2>/dev/null | head -1)" ]; then
            npx vite build > /dev/null 2>&1
        fi
        npx vite preview --host 0.0.0.0 --port $PORT_SORTIERER \
            > "$LOGDIR/sortierer.log" 2>&1 &
        echo $! >> "$PIDFILE"
    fi

    # Health-Checks
    echo ""
    echo -e "  ${CYAN}── Health-Checks ──────────────────────────────${NC}"
    echo ""

    check_service "React Dashboard      :$PORT_DASHBOARD" "http://localhost:$PORT_DASHBOARD" 15
    check_service "Mobile Frontend      :$PORT_MOBILE" "http://localhost:$PORT_MOBILE" 15
    check_service "Sortierer            :$PORT_SORTIERER" "http://localhost:$PORT_SORTIERER" 15

    echo ""
    echo -e "${GREEN}  ╔═══════════════════════════════════════════════╗${NC}"
    echo -e "${GREEN}  ║           Alle Systeme gestartet!             ║${NC}"
    echo -e "${GREEN}  ╠═══════════════════════════════════════════════╣${NC}"
    echo -e "${GREEN}  ║  Backend API:      http://localhost:$PORT_BACKEND    ║${NC}"
    echo -e "${GREEN}  ║  Dashboard:        http://localhost:$PORT_DASHBOARD    ║${NC}"
    echo -e "${GREEN}  ║  Mobile App:       http://localhost:$PORT_MOBILE    ║${NC}"
    echo -e "${GREEN}  ║  API Docs:         http://localhost:$PORT_BACKEND/docs ║${NC}"
    echo -e "${GREEN}  ╚═══════════════════════════════════════════════╝${NC}"
    echo ""
    echo "  Logs: $LOGDIR/"
    echo "  PIDs: $PIDFILE"
    echo ""
}

# ─── STOP ────────────────────────────────────────────────────────────

do_stop_quiet() {
    # Gespeicherte PIDs beenden
    if [ -f "$PIDFILE" ]; then
        while read -r pid; do
            kill "$pid" 2>/dev/null || true
        done < "$PIDFILE"
        rm -f "$PIDFILE"
    fi

    # Ports freigeben falls noch belegt
    kill_port $PORT_BACKEND
    kill_port $PORT_DASHBOARD
    kill_port $PORT_MOBILE
    kill_port $PORT_SORTIERER
}

do_stop() {
    banner
    echo -e "  ${YELLOW}Stoppe alle Dienste...${NC}"
    echo ""

    do_stop_quiet

    log_ok "Backend          (Port $PORT_BACKEND) gestoppt"
    log_ok "Dashboard        (Port $PORT_DASHBOARD) gestoppt"
    log_ok "Mobile Frontend  (Port $PORT_MOBILE) gestoppt"

    echo ""
    echo -e "${GREEN}  ╔═══════════════════════════════════════════════╗${NC}"
    echo -e "${GREEN}  ║         Alle Dienste gestoppt.                ║${NC}"
    echo -e "${GREEN}  ╚═══════════════════════════════════════════════╝${NC}"
    echo ""
}

# ─── RESTART ─────────────────────────────────────────────────────────

do_restart() {
    do_stop
    sleep 2
    do_start
}

# ─── STATUS ──────────────────────────────────────────────────────────

do_status() {
    banner
    echo -e "  ${CYAN}── System-Status ─────────────────────────────${NC}"
    echo ""

    if curl -s --max-time 2 "http://localhost:$PORT_BACKEND/api/healthcheck" > /dev/null 2>&1; then
        log_ok "Backend API          :$PORT_BACKEND"
    else
        log_fail "Backend API          :$PORT_BACKEND"
    fi

    if curl -s --max-time 2 "http://localhost:$PORT_DASHBOARD" > /dev/null 2>&1; then
        log_ok "React Dashboard      :$PORT_DASHBOARD"
    else
        log_fail "React Dashboard      :$PORT_DASHBOARD"
    fi

    if curl -s --max-time 2 "http://localhost:$PORT_MOBILE" > /dev/null 2>&1; then
        log_ok "Mobile Frontend      :$PORT_MOBILE"
    else
        log_fail "Mobile Frontend      :$PORT_MOBILE"
    fi

    echo ""

    # DB-Statistiken wenn Backend laeuft
    if curl -s --max-time 2 "http://localhost:$PORT_BACKEND/api/healthcheck" > /dev/null 2>&1; then
        echo -e "  ${CYAN}── Datenbank ─────────────────────────────────${NC}"
        echo ""
        curl -s "http://localhost:$PORT_BACKEND/api/healthcheck" | python3 -c "
import sys, json
d = json.load(sys.stdin)
stats = d.get('checks', {}).get('data_stats', {}).get('counts', {})
for k, v in stats.items():
    print(f'     {k:<25} {v}')
" 2>/dev/null || true
        echo ""
    fi
}

# ─── LOGS ────────────────────────────────────────────────────────────

do_logs() {
    local service="${2:-backend}"
    local logfile="$LOGDIR/$service.log"

    if [ ! -f "$logfile" ]; then
        echo "Log-Datei nicht gefunden: $logfile"
        echo "Verfuegbar: backend, dashboard, mobile"
        exit 1
    fi

    echo -e "${CYAN}  Logs: $service ($logfile)${NC}"
    echo "  (Ctrl+C zum Beenden)"
    echo ""
    tail -f "$logfile"
}

# ─── HAUPTPROGRAMM ──────────────────────────────────────────────────

case "${1:-}" in
    start)   do_start   ;;
    stop)    do_stop    ;;
    restart) do_restart ;;
    status)  do_status  ;;
    logs)    do_logs "$@" ;;
    *)
        echo ""
        echo "  Verwendung: $0 {start|stop|restart|status|logs [service]}"
        echo ""
        echo "  Befehle:"
        echo "    start     Alle Dienste starten"
        echo "    stop      Alle Dienste stoppen"
        echo "    restart   Alle Dienste neu starten"
        echo "    status    Status aller Dienste anzeigen"
        echo "    logs      Logs anzeigen (backend|dashboard|mobile)"
        echo ""
        echo "  Beispiele:"
        echo "    $0 start"
        echo "    $0 logs backend"
        echo "    $0 logs dashboard"
        echo ""
        exit 1
        ;;
esac
