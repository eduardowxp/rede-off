#!/usr/bin/env bash
set -eu
python="${XDG_DATA_HOME:-$HOME/.local/share}/radio-pirata/venv/bin/python"
if [[ ! -x "$python" ]]; then python=python3; fi
exec "$python" "$(dirname "$0")/app.py" "$@"
