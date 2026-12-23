#!/usr/bin/env bash
# Checks that need only Python: fit of the committed files, and the width study.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 test/check_fit.py
python3 cad/width_study.py
