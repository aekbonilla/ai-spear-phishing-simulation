#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"

PYTHONPATH=campaign venv/bin/python3 campaign/email_generator/generator.py \
  --victims data/targets/ilya_rozanov/victim.csv \
  --output data/samples/generic_email.html

PYTHONPATH=campaign venv/bin/python3 campaign/email_generator/generator.py \
  --victims data/targets/ilya_rozanov/victim.csv \
  --ai-json data/targets/ilya_rozanov/ai_content.json \
  --output data/samples/ai_email.html

echo "Done — both sample files regenerated."
