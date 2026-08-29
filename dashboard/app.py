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

from flask import Flask, jsonify, render_template, send_from_directory  # noqa: E402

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


@app.route("/demo")
def demo():
    osint_dir = os.path.join(_PROJECT_ROOT, "data", "targets", "ilya_rozanov")

    tweets = []
    tweets_path = os.path.join(osint_dir, "tweets.json")
    if os.path.exists(tweets_path):
        with open(tweets_path, encoding="utf-8") as f:
            tweets = json.load(f)

    bio = ""
    bio_path = os.path.join(osint_dir, "bio.txt")
    if os.path.exists(bio_path):
        with open(bio_path, encoding="utf-8") as f:
            bio = f.read()

    ai_subject = None
    ai_json_path = os.path.join(osint_dir, "ai_content.json")
    if os.path.exists(ai_json_path):
        with open(ai_json_path, encoding="utf-8") as f:
            ai_data = json.load(f)
            ai_subject = ai_data.get("subject")

    return render_template(
        "demo.html",
        tweets=tweets,
        bio=bio,
        ai_subject=ai_subject,
        generic_subject="Your Microsoft 365 password expires in 3 days — action required",
    )


@app.route("/compare")
def compare():
    osint_dir = os.path.join(_PROJECT_ROOT, "data", "targets", "ilya_rozanov")
    ai_subject = None
    ai_json_path = os.path.join(osint_dir, "ai_content.json")
    if os.path.exists(ai_json_path):
        with open(ai_json_path, encoding="utf-8") as f:
            ai_subject = json.load(f).get("subject")
    return render_template(
        "compare.html",
        ai_subject=ai_subject,
        generic_subject="Your Microsoft 365 password expires in 3 days — action required",
        human_subject="Fwd: Anya's carrier form — can you handle yours before Tuesday?",
    )


@app.route("/compare-human")
def compare_human():
    return render_template(
        "compare_human.html",
        subject_1="Fwd: Anya's carrier form — can you handle yours before Tuesday?",
        subject_2="Fwd: Pet travel documentation - action required before departure.",
    )


@app.route("/osint")
def osint():
    osint_dir = os.path.join(_PROJECT_ROOT, "data", "targets", "ilya_rozanov")

    tweets = []
    tweets_path = os.path.join(osint_dir, "tweets.json")
    if os.path.exists(tweets_path):
        with open(tweets_path, encoding="utf-8") as f:
            tweets = json.load(f)

    bio = ""
    bio_path = os.path.join(osint_dir, "bio.txt")
    if os.path.exists(bio_path):
        with open(bio_path, encoding="utf-8") as f:
            bio = f.read()

    return render_template("osint.html", tweets=tweets, bio=bio)


@app.route("/sample/<name>")
def sample(name):
    if name not in ("generic_email.html", "ai_email.html", "human_email.html", "human_email2.html"):
        return "Not found", 404
    samples_dir = os.path.join(_PROJECT_ROOT, "data", "samples")
    return send_from_directory(samples_dir, name)


@app.route("/data/targets/ilya_rozanov/linkedin.html")
def linkedin():
    target_dir = os.path.join(_PROJECT_ROOT, "data", "targets", "ilya_rozanov")
    return send_from_directory(target_dir, "linkedin.html")


@app.route("/api/ilya_token")
def api_ilya_token():
    """Return Ilya's tracking token if he exists in the DB, else null."""
    for v in get_all_victims():
        if "ilya.r.h" in v["email"]:
            return jsonify({"token": v["token"]})
    return jsonify({"token": None})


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
