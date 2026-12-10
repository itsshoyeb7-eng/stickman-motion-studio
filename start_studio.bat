@echo off
cd /d "%~dp0"
echo Starting Stickman Motion Studio on http://127.0.0.1:8765 ...
start "Stickman Motion Studio Server" /min python studio_app.py
powershell -NoProfile -Command "for($i=0;$i -lt 60;$i++){ try { $r=Invoke-WebRequest -UseBasicParsing http://127.0.0.1:8765 -TimeoutSec 2; if($r.StatusCode -eq 200){ break } } catch { Start-Sleep -Milliseconds 500 } }"
start "" http://127.0.0.1:8765
echo Studio is running. Keep this window open. Press any key to stop the server.
pause >nul
taskkill /FI "WINDOWTITLE eq Stickman Motion Studio Server*" /T /F >nul 2>&1
