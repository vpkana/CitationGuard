#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")"
[ -x .venv/bin/python ] || python3 -m venv .venv
.venv/bin/python -c 'import fitz' >/dev/null 2>&1 || .venv/bin/python -m pip install -r requirements.txt
exec .venv/bin/python server.py
