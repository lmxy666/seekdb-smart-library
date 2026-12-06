#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

environment="${LIBRARY_VENV:-$HOME/seekdb-labs/library/.venv}"
if [[ ! -x "$environment/bin/python" ]]; then
    python3 -m venv "$environment"
fi
python="$environment/bin/python"
"$python" -m pip install --upgrade pip
"$python" -m pip install --index-url https://download.pytorch.org/whl/cpu "torch==2.14.0+cpu"
"$python" -m pip install -r requirements.txt
"$python" -m pip check
"$python" prepare_model.py
"$python" app.py --init-only
