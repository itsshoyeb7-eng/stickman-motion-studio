@echo off
cd /d "%~dp0"
echo Starting Stickman Motion Studio on http://127.0.0.1:8765 ...
start "" http://127.0.0.1:8765
python studio_app.py
pause
