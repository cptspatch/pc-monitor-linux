#!/usr/bin/env bash
# Start the PC monitor. Extra args go to server.py (e.g. --host 0.0.0.0 for LAN access).
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
  python3 -m venv --system-site-packages .venv && .venv/bin/pip install -q nvidia-ml-py segno==1.6.6
fi
exec .venv/bin/python server.py "$@"
