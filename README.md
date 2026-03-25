# Phishing Lab — ITCS-3325-003 Final Project

## Overview

This is an educational phishing simulation lab built for the Advanced Penetration Testing course (ITCS-3325-003). The lab demonstrates real-world social engineering and credential harvesting techniques in a controlled environment. All tools are intended strictly for use in isolated lab networks against test accounts you own.

The lab consists of three independent Flask applications:

| Service | Port | Description |
|---------|------|-------------|
| Fake Login | 5001 | Microsoft 365-style credential capture page |
| Chatbot | 5002 | Social-engineering chatbot impersonating IT support |
| Dashboard | 5003 | Real-time campaign monitoring dashboard |

All captured data is stored in a shared SQLite database at `data/phishing.db`.

---

## Directory Structure

```
phishing-lab/
├── campaign/
│   ├── email_generator/
│   │   ├── generator.py          # Email generation + sending script
│   │   ├── victims_sample.csv    # Sample target list
│   │   └── templates/
│   │       └── email_template.html
│   ├── fake_login/
│   │   ├── app.py                # Flask credential-capture server (port 5001)
│   │   └── templates/
│   │       └── login.html        # Microsoft 365-style login page
│   └── tracker/
│       └── db.py                 # SQLite database layer (shared by all apps)
├── chatbot/
│   ├── bot/
│   │   └── engine.py             # Stateful conversation engine
│   └── web/
│       ├── app.py                # Flask-SocketIO chat server (port 5002)
│       └── templates/
│           └── chat.html         # Chat interface
├── dashboard/
│   ├── app.py                    # Monitoring dashboard (port 5003)
│   └── templates/
│       └── index.html            # Dashboard UI
├── data/                         # Auto-created: phishing.db, logs/
├── requirements.txt
├── start.sh                      # Launch all services
└── README.md
```

---

## Setup

### 1. Install dependencies

It is recommended to use a virtual environment:

```bash
cd phishing-lab/
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. (Optional) Create a .env file

Copy the example below and place it in the `phishing-lab/` root if you plan to send real emails:

```
PHISHING_DOMAIN=http://YOUR_IP:5001
SMTP_HOST=smtp.example.com
SMTP_PORT=587
SMTP_USER=you@example.com
SMTP_PASS=yourpassword
FROM_EMAIL=security-alert@example.com
```

If `.env` is not present the tools fall back to safe defaults (localhost, preview-only mode).

---

## Running the Lab

### Start all services at once

```bash
bash start.sh
```

This will:
1. Initialise the SQLite database
2. Start all three Flask apps in the background
3. Print the URL for each service
4. Forward Ctrl+C to cleanly stop everything

### Start services individually

```bash
# Terminal 1 — fake login page
cd campaign/fake_login && python app.py

# Terminal 2 — chatbot
cd chatbot/web && python app.py

# Terminal 3 — dashboard
cd dashboard && python app.py
```

---

## Adding Victims

Edit or replace `campaign/email_generator/victims_sample.csv`:

```csv
name,email
Alice Test,alice@testlab.local
Bob Sample,bob@testlab.local
```

Run the generator to register them in the database and preview emails:

```bash
cd campaign/email_generator
python generator.py --victims victims_sample.csv
```

---

## Sending Phishing Emails

Requires SMTP credentials in `.env`:

```bash
cd campaign/email_generator
python generator.py --victims victims_sample.csv --send
```

Each email contains:
- A personalised greeting using the victim's name
- A call-to-action button linking to `/track/<token>` on the fake login server
- An invisible 1x1 tracking pixel at `/pixel/<token>.png` to detect opens

---

## Service URLs

| Service | URL | Purpose |
|---------|-----|---------|
| Fake Login | `http://127.0.0.1:5001` | Landing page / login capture |
| Tracking pixel | `http://127.0.0.1:5001/pixel/<token>.png` | Email-open detection |
| Click tracker | `http://127.0.0.1:5001/track/<token>` | Link-click detection + redirect |
| Chatbot | `http://127.0.0.1:5002` | Social engineering chat |
| Dashboard | `http://127.0.0.1:5003` | Live campaign monitoring |
| Events API | `http://127.0.0.1:5003/api/events` | JSON feed of all events |

---

## Lab Objectives

1. Understand the anatomy of a spear-phishing campaign (target profiling, email crafting, credential capture).
2. Observe how tracking pixels and unique tokens allow attackers to correlate victim actions across email, web, and chat channels.
3. Analyse why Microsoft 365-style pretexting is effective and what defensive controls (MFA, anti-phishing filters, user training) mitigate it.
4. Use the dashboard to measure campaign effectiveness metrics: open rate, click rate, credential submission rate.
5. Discuss the legal and ethical boundaries of phishing simulations in professional penetration testing engagements.

---

## Ethical & Legal Notice

This lab is for **educational use only** in isolated, authorised lab environments. Running phishing campaigns against real users or production systems without explicit written authorisation is illegal under the Computer Fraud and Abuse Act (CFAA) and equivalent laws in other jurisdictions. Always obtain proper authorisation before conducting any security assessment.
