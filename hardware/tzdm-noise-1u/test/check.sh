#!/usr/bin/env bash
# Checks that need KiCad 10.0.9; PYTHON must import pcbnew, numpy and trimesh.
set -euo pipefail
cd "$(dirname "$0")/.."
"${PYTHON:-/usr/bin/python3}" test/check_board.py
"${PYTHON:-/usr/bin/python3}" test/check_ground.py
