@echo off
setlocal

echo Installing dependencies...
pip install -r requirements.txt
echo.

echo Checking port 8765 and clearing it if stuck...
for /f "tokens=5" %%a in ('netstat -aon ^| findstr :8765') do (
    taskkill /f /pid %%a 2>nul >nul
)

echo Starting cloudflared tunnel on http://localhost:8765...
cloudflared tunnel --url http://localhost:8765 --output json --logfile tunnel.log --loglevel info

:: Starts your python server in the current window
python server.py

:: Extract the tunnel quick URL from cloudflared's JSON output
if exist "tunnel.log" (
    python -c ^
        "import json,re; " ^
        "text=open('tunnel.log').read(); " ^
        "m=re.search(r'https://[a-z0-9-]+\.trycloudflare\.com', text); " ^
        "if m: print(m.group(0))" ^
        "2>nul || echo Could not extract tunnel URL"
)

endlocal
pause
