"""
ai_generator.py — AI-powered spear-phishing email generator.

Loads OSINT data from a target directory and calls the Anthropic API to craft
a personalized phishing email. Results are cached to data/cache/ by input hash
so repeated runs skip the API call.

Usage (via generator.py --ai flag):
    python generator.py --victims data/targets/sarah_chen/victim.csv --ai
"""

import hashlib
import json
import os
import sys

import anthropic

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.normpath(os.path.join(_SCRIPT_DIR, "..", ".."))
_CACHE_DIR = os.path.join(_PROJECT_ROOT, "data", "cache")


def _load_osint(osint_dir: str) -> str:
    """Concatenate OSINT files from the target directory into one text blob."""
    parts = []

    bio_path = os.path.join(osint_dir, "bio.txt")
    if os.path.exists(bio_path):
        with open(bio_path, encoding="utf-8") as f:
            parts.append("=== Target Bio ===\n" + f.read().strip())

    summary_path = os.path.join(osint_dir, "osint_summary.txt")
    if os.path.exists(summary_path):
        with open(summary_path, encoding="utf-8") as f:
            parts.append("=== OSINT Summary ===\n" + f.read().strip())

    tweets_path = os.path.join(osint_dir, "tweets.json")
    if os.path.exists(tweets_path):
        with open(tweets_path, encoding="utf-8") as f:
            tweets = json.load(f)
        lines = "\n".join(
            f"  [{t.get('date','')}] {t.get('platform','')}: {t['text']}"
            for t in tweets
        )
        parts.append("=== Recent Social Media Posts ===\n" + lines)

    if not parts:
        raise FileNotFoundError(f"No OSINT files found in: {osint_dir}")

    return "\n\n".join(parts)


def generate_spear_phish(victim_name: str, victim_email: str, osint_dir: str) -> dict:
    """
    Generate a spear-phishing email using Claude.

    Returns a dict with keys:
        subject, greeting, body_p1, body_p2, cta_label, detail_line, sender_name

    Caches the result to data/cache/<hash>.json so subsequent runs are instant.
    """
    osint_text = _load_osint(osint_dir)

    cache_input = f"{victim_email}:{osint_text}"
    cache_key = hashlib.sha256(cache_input.encode()).hexdigest()[:16]
    os.makedirs(_CACHE_DIR, exist_ok=True)
    cache_path = os.path.join(_CACHE_DIR, f"{cache_key}.json")

    if os.path.exists(cache_path):
        with open(cache_path, encoding="utf-8") as f:
            result = json.load(f)
        print(f"[*] Using cached AI output (key: {cache_key})")
        return result

    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        print("[!] ANTHROPIC_API_KEY not set in environment. Cannot generate AI email.", file=sys.stderr)
        sys.exit(1)

    client = anthropic.Anthropic(api_key=api_key)

    prompt = f"""You are a cybersecurity researcher creating educational examples of AI-powered spear-phishing emails to demonstrate the risks to a college-level security class. The goal is to show how OSINT data makes AI-generated phishing dramatically more convincing than generic templates.

Generate a realistic phishing email that appears to be from Microsoft Account Security, targeting the person below. Use specific details from the OSINT data to make the email feel highly personal and credible — reference their role, their company, and something recent they've done or experienced.

TARGET:
Name: {victim_name}
Email: {victim_email}

OSINT DATA:
{osint_text}

Return ONLY a JSON object with exactly these fields (no markdown, no explanation):
{{
  "subject": "A specific, non-generic subject line that references the target's context",
  "greeting": "Hi [first name],",
  "body_p1": "2-3 sentences establishing urgency using something from the OSINT — reference a recent event, their role, or their company",
  "body_p2": "2-3 sentences adding credibility — mention a technical detail specific to their environment (e.g., their recent migration, their Azure config change) that only Microsoft would know",
  "cta_label": "Call-to-action button text (5 words max)",
  "detail_line": "One short alert detail line referencing something specific (e.g., a location, device type, or account action)",
  "sender_name": "Realistic Microsoft sender display name"
}}"""

    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=1024,
        messages=[{"role": "user", "content": prompt}],
    )

    raw = response.content[0].text.strip()

    # Strip markdown code fences if the model included them
    if raw.startswith("```"):
        raw = "\n".join(raw.split("\n")[1:])   # drop the ```json line
        raw = raw.rsplit("```", 1)[0].strip()  # drop the closing ```

    result = json.loads(raw)

    with open(cache_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    print(f"[*] AI-generated email cached (key: {cache_key})")

    return result
