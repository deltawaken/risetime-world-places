#!/bin/sh
# Creates .venv with the pinned requirements (idempotent). No AI, no network except pip.
set -e
cd "$(dirname "$0")"
[ -x .venv/bin/python ] || python3 -m venv .venv
.venv/bin/python -m pip install -q --disable-pip-version-check -r requirements.txt
