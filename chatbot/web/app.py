"""
chatbot/web/app.py — Flask-SocketIO chat server.

Endpoints
---------
GET /       Serve the chat interface HTML page

SocketIO events (server → client)
----------------------------------
connect     — start new session, emit greeting message
message     — user sends a message; bot replies via 'response' event

SocketIO events (client → server)
-----------------------------------
message     — { "text": "<user input>" }

Run on port 5002.
"""

import os
import sys
import uuid

# ---------------------------------------------------------------------------
# Path bootstrap: chatbot/web/app.py  →  project_root/chatbot/bot
# ---------------------------------------------------------------------------
_WEB_DIR      = os.path.dirname(os.path.abspath(__file__))
_CHATBOT_DIR  = os.path.dirname(_WEB_DIR)
_BOT_DIR      = os.path.join(_CHATBOT_DIR, "bot")

if _BOT_DIR not in sys.path:
    sys.path.insert(0, _BOT_DIR)

from engine import get_greeting, new_session, process_message  # noqa: E402

from flask import Flask, render_template  # noqa: E402
from flask_socketio import SocketIO, emit  # noqa: E402

app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "phishing-lab-secret-key-change-me")

# Use threading async_mode (no eventlet/gevent required)
socketio = SocketIO(app, async_mode="threading", cors_allowed_origins="*")

# In-memory session store: { socket_id: session_dict }
_sessions: dict[str, dict] = {}


# ---------------------------------------------------------------------------
# HTTP routes
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    return render_template("chat.html")


# ---------------------------------------------------------------------------
# SocketIO events
# ---------------------------------------------------------------------------

@socketio.on("connect")
def on_connect():
    """Create a new session for this socket and send the greeting."""
    from flask_socketio import request as sio_request  # type: ignore
    sid = sio_request.sid
    session = new_session(session_id=sid)
    _sessions[sid] = session

    greeting = get_greeting(session)
    emit("response", {"text": greeting, "complete": False})


@socketio.on("disconnect")
def on_disconnect():
    """Clean up the session dict when the socket closes."""
    from flask_socketio import request as sio_request  # type: ignore
    sid = sio_request.sid
    _sessions.pop(sid, None)


@socketio.on("message")
def on_message(data):
    """
    Handle an incoming user message.

    Expected payload: { "text": "<user input>" }
    Emits:            { "text": "<bot reply>", "complete": <bool> }
    """
    from flask_socketio import request as sio_request  # type: ignore
    sid = sio_request.sid

    user_text = ""
    if isinstance(data, dict):
        user_text = str(data.get("text", "")).strip()
    elif isinstance(data, str):
        user_text = data.strip()

    if not user_text:
        return

    session = _sessions.get(sid)
    if session is None:
        # Session lost (e.g. server restart) — create a fresh one
        session = new_session(session_id=sid)
        _sessions[sid] = session
        greeting = get_greeting(session)
        emit("response", {"text": greeting, "complete": False})
        return

    # Echo the user message back so the UI can render it (optional helper)
    emit("user_echo", {"text": user_text})

    bot_reply, complete = process_message(session, user_text)
    emit("response", {"text": bot_reply, "complete": complete})


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    socketio.run(app, host="0.0.0.0", port=5002, debug=False, allow_unsafe_werkzeug=True)
