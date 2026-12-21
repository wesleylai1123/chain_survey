#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
  python3 -m venv --system-site-packages .venv
fi
if ! .venv/bin/python -c 'import numpy,pandas,scipy,plotly,yaml,jsonschema,rfc3339_validator' 2>/dev/null; then
  .venv/bin/python -m pip install -r requirements-platform.txt
fi
exec .venv/bin/python app/main.py "$@"
