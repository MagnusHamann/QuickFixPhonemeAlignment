#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")"
if [ ! -x ./.venv/bin/python ]; then
    ./agent-bootstrap.sh --yes
fi
exec ./.venv/bin/python ./main.py

