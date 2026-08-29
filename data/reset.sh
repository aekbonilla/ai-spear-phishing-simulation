#!/usr/bin/env bash
# reset.sh — Wipe all lab state between recording sessions.
# Run from the phishing-lab/ root directory or the data/ directory.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

echo "[*] Stopping any running lab services..."
pkill -f "fake_login/app.py"  2>/dev/null && echo "    stopped fake_login"  || true
pkill -f "chatbot/web/app.py" 2>/dev/null && echo "    stopped chatbot"     || true
pkill -f "dashboard/app.py"   2>/dev/null && echo "    stopped dashboard"   || true
sleep 1

echo "[*] Removing database..."
rm -f "$PROJECT_ROOT/data/phishing.db"
rm -f "$PROJECT_ROOT/data/phishing.db-shm"
rm -f "$PROJECT_ROOT/data/phishing.db-wal"

echo "[*] Clearing logs and PIDs..."
rm -f "$PROJECT_ROOT/data/logs/"*.log
rm -f "$PROJECT_ROOT/data/logs/"*.pid

echo ""
echo "[+] Reset complete. Start fresh with:"
echo "    bash $PROJECT_ROOT/start.sh"
echo ""
echo "    Then re-register Ilya as a victim:"
echo "    PYTHONPATH=campaign venv/bin/python3 campaign/email_generator/generator.py \\"
echo "      --victims data/targets/ilya_rozanov/victim.csv \\"
echo "      --ai-json data/targets/ilya_rozanov/ai_content.json \\"
echo "      --output data/samples/ai_email.html"
