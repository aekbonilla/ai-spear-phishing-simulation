"""
generator.py — Phishing email generator.

Usage
-----
    # Preview generic email (print to stdout):
    python generator.py --victims victims_sample.csv

    # Preview AI spear-phishing email (uses OSINT from target dir):
    python generator.py --victims data/targets/sarah_chen/victim.csv --ai

    # Save rendered HTML to a file (useful for comparison demos):
    python generator.py --victims data/targets/sarah_chen/victim.csv --output data/samples/generic_email.html
    python generator.py --victims data/targets/sarah_chen/victim.csv --ai --output data/samples/ai_email.html

    # Send via SMTP:
    python generator.py --victims victims_sample.csv --send --i-have-written-authorization

Environment variables (required when --send is used)
-----------------------------------------------------
    SMTP_HOST        SMTP server hostname
    SMTP_PORT        SMTP server port (default 587)
    SMTP_USER        SMTP authentication username
    SMTP_PASS        SMTP authentication password
    FROM_EMAIL       Sender address shown in the From header
    PHISHING_DOMAIN  Base URL of the fake_login server
                     e.g. http://192.168.1.10:5001

    ANTHROPIC_API_KEY  Required when --ai is used
"""

import argparse
import csv
import json
import os
import smtplib
import sys
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from dotenv import load_dotenv
from jinja2 import Environment, FileSystemLoader

# ---------------------------------------------------------------------------
# Path bootstrap — add campaign/ to sys.path so tracker.db is importable
# ---------------------------------------------------------------------------
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_CAMPAIGN_DIR = os.path.dirname(_SCRIPT_DIR)
if _CAMPAIGN_DIR not in sys.path:
    sys.path.insert(0, _CAMPAIGN_DIR)

from tracker.db import add_victim, init_db  # noqa: E402

# ---------------------------------------------------------------------------
# Load .env from the project root (two levels up from here)
# ---------------------------------------------------------------------------
_PROJECT_ROOT = os.path.dirname(_CAMPAIGN_DIR)
load_dotenv(os.path.join(_PROJECT_ROOT, ".env"))

# ---------------------------------------------------------------------------
# Jinja2 template environment
# ---------------------------------------------------------------------------
_TEMPLATE_DIR = os.path.join(_SCRIPT_DIR, "templates")
_jinja_env = Environment(
    loader=FileSystemLoader(_TEMPLATE_DIR),
    autoescape=False,   # HTML email — we control all variables
)


def _load_victims(csv_path: str) -> list[dict]:
    """Read a CSV with columns 'name' and 'email', return list of dicts."""
    victims = []
    with open(csv_path, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            name = row.get("name", "").strip()
            email = row.get("email", "").strip()
            if name and email:
                victims.append({"name": name, "email": email})
    return victims


def _render_email(victim_name: str, tracking_url: str, pixel_url: str) -> str:
    """Render the generic Jinja2 email template and return the HTML string."""
    template = _jinja_env.get_template("email_template.html")
    return template.render(
        victim_name=victim_name,
        tracking_url=tracking_url,
        pixel_url=pixel_url,
    )


def _render_ai_email(
    victim_name: str,
    victim_email: str,
    tracking_url: str,
    pixel_url: str,
    ai: dict,
) -> str:
    """Render the AI spear-phishing template with generated content."""
    template = _jinja_env.get_template("email_template_ai.html")
    return template.render(
        victim_name=victim_name,
        victim_email=victim_email,
        tracking_url=tracking_url,
        pixel_url=pixel_url,
        ai=ai,
    )


def _send_email(
    to_address: str,
    subject: str,
    html_body: str,
    smtp_host: str,
    smtp_port: int,
    smtp_user: str,
    smtp_pass: str,
    from_address: str,
) -> None:
    """Send a single HTML email via SMTP with STARTTLS."""
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = from_address
    msg["To"] = to_address
    msg.attach(MIMEText(html_body, "html", "utf-8"))

    with smtplib.SMTP(smtp_host, smtp_port, timeout=30) as server:
        server.ehlo()
        server.starttls()
        server.login(smtp_user, smtp_pass)
        server.sendmail(from_address, [to_address], msg.as_string())


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate (and optionally send) phishing emails."
    )
    parser.add_argument(
        "--victims",
        required=True,
        metavar="CSV",
        help="Path to victim CSV file (columns: name, email)",
    )
    parser.add_argument(
        "--ai",
        action="store_true",
        default=False,
        help="Use AI to generate a spear-phishing email (requires ANTHROPIC_API_KEY)",
    )
    parser.add_argument(
        "--ai-json",
        metavar="PATH",
        default=None,
        dest="ai_json",
        help=(
            "Path to a JSON file with pre-generated AI content "
            "(subject, greeting, body_p1, body_p2, cta_label, detail_line, sender_name). "
            "Use this if you generated the content in claude.ai instead of via the API."
        ),
    )
    parser.add_argument(
        "--output",
        metavar="PATH",
        default=None,
        help="Save rendered HTML to this file instead of printing to stdout",
    )
    parser.add_argument(
        "--send",
        action="store_true",
        default=False,
        help=(
            "Actually deliver the emails over SMTP. Requires SMTP_* env vars AND "
            "--i-have-written-authorization."
        ),
    )
    parser.add_argument(
        "--i-have-written-authorization",
        action="store_true",
        default=False,
        help=(
            "Affirms you hold written authorization from the owner of every address in "
            "the victim CSV. Required alongside --send. Without it the script renders "
            "previews only and delivers nothing."
        ),
    )
    args = parser.parse_args()

    phishing_domain = os.getenv("PHISHING_DOMAIN", "http://127.0.0.1:5001").rstrip("/")

    if args.send and not args.i_have_written_authorization:
        print(
            "\n[!] REFUSING TO SEND.\n"
            "    --send delivers real email to every address in the victim CSV.\n"
            "    This lab is coursework: the bundled targets are fictional and the\n"
            "    services bind to localhost. Sending phishing email to anyone who has\n"
            "    not authorized it in writing is a crime under the CFAA and equivalent\n"
            "    laws in other jurisdictions.\n\n"
            "    If you hold written authorization for every recipient, re-run with:\n"
            "        --send --i-have-written-authorization\n\n"
            "    Otherwise drop --send: previews render to stdout or --output, and the\n"
            "    tracking pipeline works end to end without delivering anything.\n",
            file=sys.stderr,
        )
        sys.exit(2)

    if args.send:
        smtp_host = os.environ["SMTP_HOST"]
        smtp_port = int(os.getenv("SMTP_PORT", "587"))
        smtp_user = os.environ["SMTP_USER"]
        smtp_pass = os.environ["SMTP_PASS"]
        from_email = os.environ["FROM_EMAIL"]
    else:
        smtp_host = smtp_port = smtp_user = smtp_pass = from_email = None

    init_db()
    victims = _load_victims(args.victims)

    if not victims:
        print("[!] No valid victims found in CSV. Exiting.")
        sys.exit(1)

    print(f"[*] Loaded {len(victims)} victim(s) from '{args.victims}'")
    print(f"[*] Phishing domain: {phishing_domain}")
    mode_label = "AI spear-phish (API)" if args.ai else ("AI spear-phish (JSON)" if args.ai_json else "generic template")
    print(f"[*] Mode: {mode_label} / {'SEND' if args.send else 'preview'}")
    print("-" * 70)

    # Load pre-generated AI JSON if provided
    preloaded_ai = None
    if args.ai_json:
        with open(args.ai_json, encoding="utf-8") as f:
            preloaded_ai = json.load(f)

    # Infer OSINT directory from the victims CSV location (for --ai flag)
    osint_dir = os.path.dirname(os.path.abspath(args.victims))

    for victim in victims:
        name = victim["name"]
        email = victim["email"]

        token = add_victim(email, name)
        tracking_url = f"{phishing_domain}/track/{token}"
        pixel_url    = f"{phishing_domain}/pixel/{token}.png"

        if preloaded_ai:
            ai_content = preloaded_ai
            subject = ai_content["subject"]
            html_body = _render_ai_email(name, email, tracking_url, pixel_url, ai_content)
        elif args.ai:
            from ai_generator import generate_spear_phish  # noqa: E402
            ai_content = generate_spear_phish(name, email, osint_dir)
            subject = ai_content["subject"]
            html_body = _render_ai_email(name, email, tracking_url, pixel_url, ai_content)
        else:
            subject = "Action Required: Unusual sign-in activity detected"
            html_body = _render_email(
                victim_name=name,
                tracking_url=tracking_url,
                pixel_url=pixel_url,
            )

        if args.send:
            try:
                _send_email(
                    to_address=email,
                    subject=subject,
                    html_body=html_body,
                    smtp_host=smtp_host,
                    smtp_port=smtp_port,
                    smtp_user=smtp_user,
                    smtp_pass=smtp_pass,
                    from_address=from_email,
                )
                print(f"[+] Sent  → {email}  (token: {token})")
            except Exception as exc:
                print(f"[-] FAILED → {email}: {exc}")
        else:
            print(f"\n{'='*70}")
            print(f"TO:      {email}")
            print(f"NAME:    {name}")
            print(f"TOKEN:   {token}")
            print(f"TRACK:   {tracking_url}")
            print(f"PIXEL:   {pixel_url}")
            print(f"SUBJECT: {subject}")
            print(f"{'='*70}")

            if args.output:
                out_path = os.path.abspath(args.output)
                os.makedirs(os.path.dirname(out_path), exist_ok=True)
                with open(out_path, "w", encoding="utf-8") as f:
                    f.write(html_body)
                print(f"[+] HTML saved to: {out_path}")
            else:
                print(html_body)

    print("\n[*] Done.")


if __name__ == "__main__":
    main()
