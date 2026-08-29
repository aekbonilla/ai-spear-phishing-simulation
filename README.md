# Operation Ilya Rozanov — AI-Assisted Spear-Phishing Lab

An end-to-end phishing simulation built for **ITCS-3325-003, Advanced Hacking** (Final Project).
It walks a single fictional target through the full attack lifecycle — OSINT collection, AI-assisted
email generation, credential capture, chatbot social engineering, and campaign tracking — and then
tests whether AI detectors and real people can tell the AI-written lure from the human-written one.

> ### ⚠️ Authorized coursework simulation — read this first
>
> - **Every target in this repo is fictional.** Ilya Rozanov, Shane Hollander, Sarah Chen, the Ottawa
>   Centaurs, and Northwind Systems do not exist. The "LinkedIn profiles," tweets, and bios are
>   synthetic props written for the demo.
> - **No real credentials were captured and no email was ever sent to a real person.** All three
>   services bind to `127.0.0.1` and the entire campaign runs against a local SQLite file.
> - This was built and presented for a university course on offensive security. It is published as
>   coursework and a study of AI's effect on social engineering — **not** as a tool to run against
>   anyone. Phishing real people without written authorization is a crime under the CFAA and
>   equivalent laws.

---

## 📺 Demo (17 min)

[![Watch the full walkthrough](https://img.youtube.com/vi/muXBSwoj_TI/maxresdefault.jpg)](https://youtu.be/muXBSwoj_TI)

**▶ [Watch the full presentation on YouTube](https://youtu.be/muXBSwoj_TI)**

| | |
|---|---|
| 00:00 | Scope, disclaimer, and the fictional target |
| 00:40 | OSINT collection — scraping and cross-referencing the persona |
| 01:40 | AI email generation and where the model's guardrails landed |
| 03:00 | Three-way email comparison: generic vs. AI impersonation vs. AI spear-phish |
| 05:00 | Running both emails through an AI-content detector |
| 06:30 | Credential-harvesting chatbot, including its deflection logic |
| 07:50 | Fake Player Portal and the live campaign dashboard |
| 09:30 | Human-factor survey: can real people tell which email was AI-written? |
| 15:00 | How AI was used to build the lab itself |

---

## What the lab actually shows

**1. Personalization is the whole game.** The same call-to-action, wrapped in three different levels of
context, produces three completely different levels of believability. The generic Microsoft 365 alert
is disposable. The spear-phish that names the target's husband, their dog, and their road-trip
departure date is not.

**2. AI-content detectors collapse as specificity rises.** Scored on ZeroGPT:

| Email | AI score |
|---|---|
| Generic Microsoft 365 alert (AI-written) | **64%** |
| AI-written spear-phish w/ full OSINT context | **8%** |
| AI-written "spouse voice" variant | **7.9%** |
| Human-written "spouse voice" variant | **0%** |

The more concrete detail the AI is given, the less the output reads as machine-generated. Detector
output was inconsistent enough that it should not be treated as a control.

**3. Humans do no better — and are confident anyway.** The two "spouse voice" emails (one AI-written,
one human-written) were shown to readers with different technical backgrounds. The classmates in the
course mostly guessed correctly, keying on em-dashes and a "too sterile" tone. Two non-specialist
readers — including one who volunteered that she can *always* tell when something is AI — both picked
the wrong one. Their stated tells (ampersands, "hey" as a greeting, a "comfortable feeling") were
stylistic habits, not signal.

**4. Model guardrails resisted, then bent under reframing.** The model refused the direct request to
write a spear-phish against a named individual with a real-format email address, and repeated the
refusal when pressed. Recasting the request as a clearly-fictional, watermarked, placeholder-filled
template eventually produced usable content. The prompt sequence is deliberately not reproduced here;
the finding — that refusal behavior is sensitive to framing rather than to output — is the point.

---

## Attack surfaces

### OSINT collection and correlation
Three simulated collection panes feed a fourth that cross-references social posts against a public
team roster to assemble the target profile and pick the lure.

![OSINT correlation](docs/screenshots/01-osint-correlation.jpg)

### Fake Ottawa Centaurs Player Portal
Shown *after* credential submission, so the target sees a convincing confirmation instead of an error
— the detail most home-built phishing pages skip.

![Fake player portal](docs/screenshots/03-fake-player-portal.jpg)

### Credential-harvesting chatbot
A five-stage state machine (greet → email → password → OTP → done) with scripted deflections for
hesitation, questions, and refusal. It rejects the first valid OTP once for realism.

![Chatbot harvesting credentials](docs/screenshots/04-chatbot-harvest.jpg)

### Campaign dashboard
Every victim gets a tracking token at email-generation time. Opens, clicks, portal submissions, and
chatbot harvests all correlate back to that token on one timeline. Captured passwords are masked.

![Campaign dashboard](docs/screenshots/05-campaign-dashboard.jpg)

### Human-factor comparison
Variant A (forwarded thread + CTA button) vs. Variant B (plain text, no link) — the pair used in the
survey.

![Human email A/B comparison](docs/screenshots/07-human-email-ab-comparison.png)

---

## Architecture

Three independent Flask apps over one shared SQLite database.

| Service | Port | Role |
|---|---|---|
| `campaign/fake_login` | 5001 | Tracking pixel, click tracker, credential capture, post-capture portal |
| `chatbot/web` | 5002 | Socket.IO support-desk bot, stateful harvest flow |
| `dashboard` | 5003 | Live campaign dashboard, presentation deck, email comparisons, OSINT view |

**Lifecycle**

```
regen.sh → generator.py → add_victim() issues token
   ↓
email rendered with /track/<token> + /pixel/<token>.png
   ↓
GET /pixel/<token>.png      → email_opened
GET /track/<token>          → link_clicked   → redirect to /login/<token>
POST /login/<token>         → credentials_submitted → redirect to /portal/<token>
chatbot completion          → chatbot_harvest
   ↓
dashboard groups every event under the victim's token
```

Event types are gated in `campaign/tracker/db.py`; the fake-login app creates a placeholder victim row
before logging so portal events are never silently dropped.

### Email generation paths

| Mode | Template | Source |
|---|---|---|
| default | `email_template.html` | Generic Microsoft 365 boilerplate |
| `--ai-json <path>` | `email_template_ai.html` | Pre-crafted JSON, no API call |
| `--ai` | `email_template_ai.html` | Anthropic API, cached to `data/cache/` |

---

## Running it

Requires Python 3.12+. Everything binds to localhost.

```bash
python3 -m venv venv
venv/bin/pip install -r requirements.txt

cp .env.example .env          # defaults are safe; SMTP fields can stay blank

bash data/reset.sh            # wipe DB + logs, stop any running services
bash start.sh                 # start all three services
bash regen.sh                 # generate the three sample emails
```

Health check — all three should answer (5001 returns 302):

```bash
curl -s -o /dev/null -w "%{http_code}\n" \
  http://127.0.0.1:5001/ http://127.0.0.1:5002/ http://127.0.0.1:5003/
```

**Order matters.** Run `regen.sh` *before* touching the chatbot or portal. `add_victim()` is
idempotent and will not rename an existing row, so a chatbot session started first registers the
target under a placeholder name.

### On the `--send` flag

`generator.py` can deliver over SMTP, and that path is deliberately hard to trigger by accident: it
requires both `--send` and `--i-have-written-authorization`, and refuses with a non-zero exit
otherwise. Nothing in this repo needs it. The tracking pipeline — pixel, click token, capture, chatbot
harvest, dashboard correlation — runs end to end on rendered previews against localhost, which is how
the entire presentation was recorded. All bundled addresses use the reserved `example.com` domain.

### Presentation surfaces

| URL | What it is |
|---|---|
| `http://127.0.0.1:5003/demo` | 8-stage presentation deck (arrow keys advance) |
| `http://127.0.0.1:5003/osint` | Animated 4-pane OSINT terminal |
| `http://127.0.0.1:5003/compare` | Generic vs. AI impersonation vs. AI spear-phish |
| `http://127.0.0.1:5003/compare-human` | Human-written Variant A vs. Variant B |
| `http://127.0.0.1:5003` | Live campaign dashboard |

---

## Layout

```
campaign/
  email_generator/   generator.py, ai_generator.py, Jinja2 templates
  fake_login/        Flask app (5001) — capture + portal
  tracker/db.py      SQLite layer, shared by all three services
chatbot/
  bot/engine.py      5-stage conversation state machine
  web/app.py         Flask-SocketIO server (5002)
dashboard/
  app.py             Dashboard + presentation routes (5003)
  templates/         demo, osint, compare, compare_human, index
data/
  targets/<name>/    OSINT pack: bio, tweets, summary, fake LinkedIn, victim.csv
  samples/           Rendered email artifacts used in the comparisons
docs/screenshots/    Stills pulled from the recorded presentation
Presentation/        Transcript (video is on YouTube, not in git)
```

Each target directory is a self-contained OSINT pack; the generator infers the pack location from the
path passed to `--victims`.

---

## Built with

Python 3.12 · Flask · Flask-SocketIO · Jinja2 · SQLite · Anthropic API

The lab itself was planned and built with AI assistance — architecture planning in one model, code
generation in another, and the OSINT pack drafted from a detailed brief. The last section of the
presentation walks through that process and what it cost.

---

## License / use

Published as academic coursework for review. Not licensed for operational use. Do not point any part
of this at a system or person you do not have written authorization to test.
