@echo off
setlocal
cd /d "%~dp0"
echo Starting EdgeTrafficSim Web Control Portal in Sandbox Demo Mode...
echo Open http://127.0.0.1:8000/login and click "One-Click Sandbox Demo Sign-In".
python -X utf8 edgetrafficsim.py web --demo --port 8000
