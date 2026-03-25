"""
dashboard/app.py — Phishing campaign monitoring dashboard.

Endpoints
---------
GET /           Render HTML dashboard with all victims and their event timelines
GET /api/events JSON feed of all events (for polling / external tools)

Run on port 5003.
"""

import json
import os
import sys

# ---------------------------------------------------------------------------
# Path bootstrap — make tracker importable from dashboard/
# ---------------------------------------------------------------------------
_DASHBOARD_DIR = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT  = os.path.dirname(_DASHBOARD_DIR)
_CAMPAIGN_DIR  = os.path.join(_PROJECT_ROOT, "campaign")
if _CAMPAIGN_DIR not in sys.path:
    sys.path.insert(0, _CAMPAIGN_DIR)

from tracker.db import get_all_events, get_all_victims, get_events_for_victim, init_db  # noqa: E402

from flask import Flask, jsonify, render_template  # noqa: E402

app = Flask(__name__)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _mask_password(password: str) -> str:
    """Return the first 2 characters followed by asterisks."""
    if not password:
        return ""
    visible = password[:2]
    return visible + "*" * max(len(password) - 2, 3)


def _build_victim_summary() -> list[dict]:
    """
    Build a list of victim dicts enriched with their event timeline and any
    captured credentials (password masked).
    """
    victims = get_all_victims()
    summary = []

    for v in victims:
        events = get_events_for_victim(v["id"])

        timeline = []
        captured_username = None
        captured_password = None
        row_status = "opened"   # default: nothing interesting

        for e in events:
            ev = {
                "type":       e["event_type"],
                "timestamp":  e["timestamp"],
                "ip":         e["ip_address"],
                "user_agent": e["user_agent"],
            }

            if e["event_type"] == "credentials_submitted" and e["data"]:
                try:
                    cred = json.loads(e["data"])
                    captured_username = cred.get("username", "")
                    raw_pw = cred.get("password", "")
                    captured_password = _mask_password(raw_pw)
                    ev["username"] = captured_username
                    ev["password"] = captured_password
                except (json.JSONDecodeError, TypeError):
                    pass
                row_status = "captured"

            elif e["event_type"] == "link_clicked" and row_status != "captured":
                row_status = "clicked"

            elif e["event_type"] == "chatbot_harvest" and e["data"]:
                try:
                    harvest = json.loads(e["data"])
                    ev["harvest"] = harvest
                    if "email" in harvest:
                        captured_username = harvest["email"]
                    if "password" in harvest:
                        captured_password = _mask_password(harvest["password"])
                except (json.JSONDecodeError, TypeError):
                    pass
                row_status = "captured"

            timeline.append(ev)

        summary.append(
            {
                "id":                v["id"],
                "name":              v["name"],
                "email":             v["email"],
                "token":             v["token"],
                "created_at":        v["created_at"],
                "timeline":          timeline,
                "captured_username": captured_username or "",
                "captured_password": captured_password or "",
                "status":            row_status,
            }
        )

    return summary


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    victims = _build_victim_summary()
    return render_template("index.html", victims=victims)


@app.route("/api/events")
def api_events():
    """Return every event (with victim info) as JSON."""
    rows = get_all_events()
    events = []
    for r in rows:
        events.append(
            {
                "event_id":   r["id"],
                "event_type": r["event_type"],
                "timestamp":  r["timestamp"],
                "ip_address": r["ip_address"],
                "user_agent": r["user_agent"],
                "data":       r["data"],
                "victim": {
                    "id":    r["victim_id"],
                    "email": r["email"],
                    "name":  r["name"],
                    "token": r["token"],
                },
            }
        )
    return jsonify(events)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=5003, debug=False)
