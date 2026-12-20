#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python3 -m venv .venv 2>/dev/null || true; source .venv/bin/activate
python -m pip install -q -r requirements.txt
case "${1:-demo}" in live) python -m src.main --config config.yaml;; demo) python tools/make_demo_data.py;; esac
python tools/build_site.py
echo "Serving at http://localhost:8000"; python -m http.server 8000 --directory site
