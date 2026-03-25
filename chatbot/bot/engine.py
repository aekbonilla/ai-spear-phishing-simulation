"""
chatbot/bot/engine.py — Social-engineering chatbot conversation engine.

The engine is completely stateless from the caller's perspective: all
session state is stored in a plain dict that is passed in and mutated on
each call. Flask-SocketIO stores one dict per connected socket in
memory; a production deployment would use Redis or similar.

Conversation stages
-------------------
0  greet        — introduce "Microsoft Support", explain suspicious activity
1  ask_email    — ask for the user's email to "verify identity"
2  ask_password — ask for the password to "verify account access"
3  ask_otp      — claim an OTP was sent; ask them to enter it
4  done         — thank them; mark conversation complete

All harvested data is written to the shared SQLite database as a
'chatbot_harvest' event attached to a dedicated chatbot token derived
from the session_id.
"""

import json
import os
import sys

# ---------------------------------------------------------------------------
# Path bootstrap: engine.py lives in chatbot/bot/
# Go up two levels to reach the project root, then find campaign/tracker
# ---------------------------------------------------------------------------
_BOT_DIR      = os.path.dirname(os.path.abspath(__file__))
_CHATBOT_DIR  = os.path.dirname(_BOT_DIR)
_PROJECT_ROOT = os.path.dirname(_CHATBOT_DIR)
_CAMPAIGN_DIR = os.path.join(_PROJECT_ROOT, "campaign")

if _CAMPAIGN_DIR not in sys.path:
    sys.path.insert(0, _CAMPAIGN_DIR)

from tracker.db import add_victim, init_db, log_event  # noqa: E402


# ---------------------------------------------------------------------------
# Stage definitions
# ---------------------------------------------------------------------------
STAGE_GREET        = 0
STAGE_ASK_EMAIL    = 1
STAGE_ASK_PASSWORD = 2
STAGE_ASK_OTP      = 3
STAGE_DONE         = 4


GREET_MSG = (
    "Hello! Thank you for contacting **Microsoft Support**. "
    "My name is Alex. \n\n"
    "We have detected **suspicious sign-in activity** on your Microsoft "
    "account from an unrecognised device. To secure your account I will "
    "need to verify your identity quickly. \n\n"
    "Could you please provide the **email address** associated with your "
    "Microsoft account?"
)

ASK_PASSWORD_MSG = (
    "Thank you. I can see your account in our system. "
    "For security verification purposes, I need to confirm your "
    "**current account password**. "
    "Please enter it below — this channel is fully encrypted."
)

ASK_OTP_MSG = (
    "Perfect. For the final verification step we have sent a "
    "**one-time passcode (OTP)** to the mobile number registered on "
    "your account. \n\n"
    "Please enter the 6-digit code here as soon as you receive it."
)

DONE_MSG = (
    "Your account has been successfully **secured**. "
    "The suspicious session has been terminated and additional "
    "protections have been applied. \n\n"
    "You may now sign in normally at microsoft.com. "
    "Thank you for contacting Microsoft Support — have a great day!"
)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def new_session(session_id: str) -> dict:
    """
    Create and return a fresh session dict.
    The caller should store this and pass it to process_message() on every turn.
    """
    return {
        "session_id": session_id,
        "stage":      STAGE_GREET,
        "email":      None,
        "password":   None,
        "otp":        None,
        "complete":   False,
    }


def get_greeting(session: dict) -> str:
    """
    Return the opening message and advance the stage to STAGE_ASK_EMAIL.
    Call this once, immediately after new_session().
    """
    session["stage"] = STAGE_ASK_EMAIL
    return GREET_MSG


def process_message(session: dict, user_input: str) -> tuple[str, bool]:
    """
    Process one user message and return (bot_response, is_complete).

    Parameters
    ----------
    session    : the session dict returned by new_session() (mutated in place)
    user_input : raw text typed by the user

    Returns
    -------
    (response_text, is_complete)
    is_complete is True only when the conversation has finished (STAGE_DONE).
    """
    stage = session.get("stage", STAGE_ASK_EMAIL)
    text  = user_input.strip()

    if stage == STAGE_ASK_EMAIL:
        session["email"] = text
        session["stage"] = STAGE_ASK_PASSWORD
        return ASK_PASSWORD_MSG, False

    elif stage == STAGE_ASK_PASSWORD:
        session["password"] = text
        session["stage"]    = STAGE_ASK_OTP
        return ASK_OTP_MSG, False

    elif stage == STAGE_ASK_OTP:
        session["otp"]    = text
        session["stage"]  = STAGE_DONE
        session["complete"] = True
        _persist_harvest(session)
        return DONE_MSG, True

    elif stage == STAGE_DONE:
        return "Your account has already been secured. Is there anything else I can help you with?", True

    else:
        # Fallback — should not normally be reached
        return "I'm sorry, I didn't understand that. Could you please repeat?", False


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _persist_harvest(session: dict) -> None:
    """
    Write the harvested credentials to the SQLite database.

    A synthetic victim record is created (or reused) using the session_id
    as both the email key and display name so the dashboard can show
    chatbot harvests alongside phishing-email harvests.
    """
    try:
        init_db()
        session_id = session.get("session_id", "unknown")
        email      = session.get("email") or f"chatbot-{session_id}@unknown"
        name       = f"Chatbot Session [{session_id[:8]}]"

        token = add_victim(email, name)

        payload = json.dumps(
            {
                "email":    session.get("email"),
                "password": session.get("password"),
                "otp":      session.get("otp"),
                "session":  session_id,
            }
        )

        log_event(
            token=token,
            event_type="chatbot_harvest",
            ip="chatbot",
            user_agent=f"chatbot-session/{session_id}",
            data=payload,
        )
    except Exception as exc:   # pragma: no cover
        # Never crash the chatbot due to a DB write failure
        print(f"[engine] DB write error: {exc}")
