# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Running the lab

```bash
# Install dependencies (run once)
pip install -r requirements.txt

# Start all three services (ports 5001, 5002, 5003)
bash start.sh

# Generate/preview phishing emails (no emails sent)
python campaign/email_generator/generator.py --victims campaign/email_generator/victims_sample.csv

# Send emails via SMTP (requires .env configured)
python campaign/email_generator/generator.py --victims campaign/email_generator/victims_sample.csv --send
```

## Service ports

| Port | Service | Entry point |
|------|---------|-------------|
| 5001 | Fake login page | `campaign/fake_login/app.py` |
| 5002 | Phishing chatbot | `chatbot/web/app.py` |
| 5003 | Dashboard | `dashboard/app.py` |

Logs and PID files are written to `data/logs/` by `start.sh`.

## Architecture

All three Flask services share a single SQLite database at `data/phishing.db`. The database layer lives in `campaign/tracker/db.py` and is the only file that knows the DB path — resolved relative to `db.py`'s own location so it works regardless of CWD.

**Data flow:**
1. `email_generator/generator.py` reads a victim CSV, calls `add_victim()` to register targets and get unique hex tokens, then renders Jinja2 email templates with per-victim tracking URLs.
2. When a victim clicks the link, `fake_login/app.py` receives `GET /track/<token>` (logs `link_clicked`), then serves the fake login page at `/login/<token>`.
3. On form submit (`POST /login/<token>`), credentials are JSON-serialized and logged as a `credentials_submitted` event, then the victim is redirected to `microsoft.com`.
4. Email opens are tracked via a 1x1 transparent PNG served at `/pixel/<token>.png` (hard-coded PNG bytes — no Pillow needed).
5. The chatbot (`chatbot/bot/engine.py`) runs a 5-stage stateful conversation stored in a session dict (per socket). On completion it calls `add_victim()` + `log_event()` to write a `chatbot_harvest` event with email, password, and OTP.
6. The dashboard (`dashboard/app.py`) reads all victims and events via `get_all_victims()` / `get_all_events()` and renders them; `/api/events` returns JSON.

**`sys.path` bootstrap pattern:** Every app file manually inserts the `campaign/` directory into `sys.path` so `from tracker.db import ...` works without installing packages. This is done at module load time before any local imports.

**`add_victim()` is idempotent** — re-running the generator with the same CSV reuses existing tokens rather than creating duplicates.

Valid `event_type` values: `email_opened`, `link_clicked`, `credentials_submitted`, `chatbot_harvest`.

## SMTP configuration (`.env` at project root)

```
SMTP_HOST=
SMTP_PORT=587
SMTP_USER=
SMTP_PASS=
FROM_EMAIL=
PHISHING_DOMAIN=http://127.0.0.1:5001
```

`PHISHING_DOMAIN` is the base URL embedded in generated emails. Set this to the address victims will reach the fake login server at (e.g., your VM's IP or controlled test domain).
