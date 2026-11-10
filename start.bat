@echo off
echo Installing dependencies...
pip install -r requirements.txt
echo.

echo Checking port 8765 and clearing it if stuck...
for /f "tokens=5" %%a in ('netstat -aon ^| findstr :8765') do (
    taskkill /f /pid %%a 2>nul
)

echo Starting DevTunnel (PowerShell) and Desktop Viewer Server...
:: Navigates to the current folder and forces PowerShell to run the local file via .\
start powershell -NoExit -Command "Set-Location '%~dp0'; .\devtunnel.exe host -p 8765 --protocol https --allow-anonymous"

:: Starts your python server in the current window
python server.py

pause
