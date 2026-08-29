#!/usr/bin/env bash
# =============================================================================
# start.sh — Launch all phishing-lab services
#
# Services started:
#   5001  campaign/fake_login/app.py   (fake Microsoft 365 login page)
#   5002  chatbot/web/app.py           (social-engineering chatbot)
#   5003  dashboard/app.py            (campaign monitoring dashboard)
#
# Logs are written to data/logs/ for each service.
# Run this script from the phishing-lab/ root directory.
# =============================================================================

set -euo pipefail

# ---------------------------------------------------------------------------
# Resolve the script's own directory so it works from any CWD
# ---------------------------------------------------------------------------
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# ---------------------------------------------------------------------------
# Colours
# ---------------------------------------------------------------------------
RED='\033[0;31m'
GRN='\033[0;32m'
YLW='\033[1;33m'
BLU='\033[0;34m'
CYN='\033[0;36m'
BLD='\033[1m'
RST='\033[0m'

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
info()    { echo -e "${BLU}[*]${RST} $*"; }
success() { echo -e "${GRN}[+]${RST} $*"; }
warn()    { echo -e "${YLW}[!]${RST} $*"; }
error()   { echo -e "${RED}[-]${RST} $*"; }

# ---------------------------------------------------------------------------
# Check Python availability — prefer venv if present
# ---------------------------------------------------------------------------
if [[ -x "$SCRIPT_DIR/venv/bin/python3" ]]; then
    PYTHON="$SCRIPT_DIR/venv/bin/python3"
else
    PYTHON=$(command -v python3 || command -v python || true)
fi
if [[ -z "$PYTHON" ]]; then
    error "Python 3 not found. Install Python 3 and try again."
    exit 1
fi
info "Using Python: $PYTHON ($($PYTHON --version 2>&1))"

# ---------------------------------------------------------------------------
# Create log directory
# ---------------------------------------------------------------------------
LOG_DIR="$SCRIPT_DIR/data/logs"
mkdir -p "$LOG_DIR"

# ---------------------------------------------------------------------------
# Initialise the database (import db.py directly)
# ---------------------------------------------------------------------------
info "Initialising SQLite database..."
$PYTHON - <<'PYEOF'
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(".")), "campaign"))
# The script is run from SCRIPT_DIR so '.' IS SCRIPT_DIR
import sys, os
_campaign = os.path.join(os.getcwd(), "campaign")
sys.path.insert(0, _campaign)
from tracker.db import init_db
init_db()
print("  Database ready.")
PYEOF

# ---------------------------------------------------------------------------
# Kill any processes that might already be using our ports
# ---------------------------------------------------------------------------
for PORT in 5001 5002 5003; do
    PID=$(lsof -ti tcp:"$PORT" 2>/dev/null || true)
    if [[ -n "$PID" ]]; then
        warn "Port $PORT already in use (PID $PID) — killing..."
        kill "$PID" 2>/dev/null || true
        sleep 0.5
    fi
done

# ---------------------------------------------------------------------------
# Start services in background
# ---------------------------------------------------------------------------
start_service() {
    local name="$1"
    local script="$2"
    local port="$3"
    local log="$LOG_DIR/${name}.log"

    info "Starting ${BLD}${name}${RST} on port ${YLW}${port}${RST}..."

    PYTHONPATH="$SCRIPT_DIR/campaign" \
        $PYTHON "$SCRIPT_DIR/$script" \
        > "$log" 2>&1 &

    local pid=$!
    echo "$pid" > "$LOG_DIR/${name}.pid"

    # Give the process a moment to fail fast (import errors, port conflicts)
    sleep 0.8
    if ! kill -0 "$pid" 2>/dev/null; then
        error "${name} failed to start. Check log: $log"
        return 1
    fi

    success "${name} started (PID ${pid}) — log: ${log}"
}

start_service "fake_login"  "campaign/fake_login/app.py"  5001
start_service "chatbot"     "chatbot/web/app.py"           5002
start_service "dashboard"   "dashboard/app.py"             5003

# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------
echo ""
echo -e "${BLD}${GRN}====================================================${RST}"
echo -e "${BLD}  Phishing Lab — All services running${RST}"
echo -e "${BLD}${GRN}====================================================${RST}"
echo ""
echo -e "  ${CYN}Fake Login Page${RST}   →  http://127.0.0.1:5001"
echo -e "  ${CYN}Chatbot${RST}           →  http://127.0.0.1:5002"
echo -e "  ${CYN}Dashboard${RST}         →  http://127.0.0.1:5003"
echo ""
echo -e "  Logs: ${YLW}${LOG_DIR}/${RST}"
echo ""
echo -e "  Press ${BLD}Ctrl+C${RST} to stop all services."
echo ""

# ---------------------------------------------------------------------------
# Trap Ctrl+C — kill all children cleanly
# ---------------------------------------------------------------------------
cleanup() {
    echo ""
    warn "Shutting down services..."
    for pidfile in "$LOG_DIR"/*.pid; do
        [[ -f "$pidfile" ]] || continue
        pid=$(cat "$pidfile")
        if kill -0 "$pid" 2>/dev/null; then
            kill "$pid" 2>/dev/null || true
            info "Stopped PID $pid"
        fi
        rm -f "$pidfile"
    done
    success "All services stopped."
}

trap cleanup INT TERM

# ---------------------------------------------------------------------------
# Wait — keep the script alive so Ctrl+C works
# ---------------------------------------------------------------------------
wait
