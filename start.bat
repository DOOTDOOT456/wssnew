@echo off
echo Installing dependencies...
pip install -r requirements.txt
echo.

echo Checking port 8765 and clearing it if stuck...
for /f "tokens=5" %%a in ('netstat -aon ^| findstr :8765') do (
    taskkill /f /pid %%a 2>nul >nul
)

cloudflared tunnel --url http://localhost:8765 --output json --logfile tunnel.log --loglevel info

:: Starts your python server in the current window
python server.py

pause
