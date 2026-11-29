#!/usr/bin/env sh
set -eu
SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
cd "$SCRIPT_DIR"
echo "Starting EdgeTrafficSim Web Control Portal in Sandbox Demo Mode..."
echo "Open http://127.0.0.1:8000/login and click 'One-Click Sandbox Demo Sign-In'."
exec python3 edgetrafficsim.py web --demo --port 8000
