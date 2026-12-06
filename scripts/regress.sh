#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ -z "${VIRTUAL_ENV:-}" && -d .venv/bin ]]; then export PATH="$PWD/.venv/bin:$PATH"; fi
python3 -c 'import sys; sys.exit("Use Python 3.12 and install model/advanced/requirements.txt before running regress.sh") if sys.version_info[:2] != (3, 12) else None'
python3 -c 'from model import satellite; from model.advanced import publish'
python3 scripts/check_receipts.py
python3 scripts/cache_blocks.py --offline
python3 -m pytest -q -n auto --dist loadfile tests/
git diff --exit-code HEAD -- twin/public/data/baseline/
python3 scripts/check_ledger.py --all
cd twin
npm run build
# Includes the baseline specs and any phase-two specs present.
npx playwright test
