#!/usr/bin/env bash
# Regenerate examples/briefing-example.md from the committed synthetic
# fixtures. Fully deterministic and offline: fixed --stamp, no network.
# CI runs this and fails if committed artifacts drift from engine output.
set -euo pipefail
cd "$(dirname "$0")/.."

python3 desk.py briefing \
  --offline examples/fixtures \
  --topic "electric vehicles" \
  --window daily \
  --stamp 20261202T120000Z \
  --data-dir examples/.work \
  --out examples/briefing-example.md \
  > /dev/null

rm -rf examples/.work
echo "regenerated examples/briefing-example.md"
