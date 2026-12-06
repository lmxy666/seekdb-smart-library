#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

environment="${LIBRARY_VENV:-$HOME/seekdb-labs/library/.venv}"
if [[ ! -x "$environment/bin/python" ]]; then
    printf '缺少图书馆虚拟环境，请先运行 bash setup.sh。\n' >&2
    exit 1
fi
exec "$environment/bin/python" -u app.py "$@"
