#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ -d .venv/bin ]]; then export PATH="$PWD/.venv/bin:$PATH"; fi
python3 scripts/check_receipts.py
python3 scripts/cache_blocks.py --offline
pytest -q -n auto --dist loadfile tests/
git diff --exit-code HEAD -- twin/public/data/baseline/
if [[ -f scripts/check_ledger.py ]]; then python3 scripts/check_ledger.py --all; fi
cd twin
npm run build
# Includes the baseline specs and any phase-two specs present.
npx playwright test
