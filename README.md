# Desktop Viewer

View and control your Windows desktop from any browser, anywhere.

## How It Works

- **GitHub Pages** hosts the web viewer (the `index.html` file)
- **Your Windows machine** runs a Python server that captures the screen and streams it
- **A tunnel** (Microsoft DevTunnels) exposes the server to the internet

## Setup (Your Windows Machine)

1. Download the installer(Download Windows installer (64-bit))

Go to https://www.python.org/downloads/
Under the “Download” section, click the Windows dropdown and choose the latest Python 3.9+ installer (the site also shows specific versions like Python 3.12/3.13).
Alternatively, go directly to https://www.python.org/downloads/windows/ for the installer list.
Run the installer (Download Windows installer (64-bit))

Double-click the downloaded .exe file (it may need to be run as Administrator: right-click → Run as administrator).
On the first screen, check the box “Add Python 3.x to PATH” before clicking Install Now. This is the critical step — it registers Python in the Windows registry and adds python and pip to your system PATH.
Verify the installation

Open Command Prompt or PowerShell and run:
python --version
pip --version
Confirm you see Python 3.9 or newer.
If you forget to check “Add to PATH”

You can either reinstall with the box checked, or add Python’s Scripts and Tools folders to your user environment variables manually. The installer also offers “Add Python to PATH” as a optional feature during installation, and you can edit %PATH% later via System Properties → Advanced → Environment Variables.
Why check “Add to PATH”?

It lets you run python and pip from any command line, anywhere, without typing the full installation directory path.
It also allows tools to find Python automatically.

1. use these command to check your install
   ```
   python --version
   pip --version
   ```

3. RIGHT CLICK THE FOLDER AND CLICK OPEN CMD PROMPT

4. Install dependencies:
   ```
   pip install -r requirements.txt
   ```

5. Start the server:
   ```
   python server.py
   ```
   It will listen on `wss://0.0.0.0:8765`

6. Expose it to the internet. 
Start.bat does this automatically but you can do it if you want by opening
```
start powershell -NoExit -Command "Set-Location '%~dp0'; .\devtunnel.exe host -p 8765 --protocol https --allow-anonymous"
```
6. when started the tunnel will say
   ```
   https://<tunnel_id>.usw2.devtunnels.ms:8765/
   ```
7. DO NOT USE
8. https://<tunnel_id>.usw2.devtunnels.ms:8765/
9. PLEASE USE
10.wss://<tunnel_id>.usw2.devtunnels.ms:8765/
   

## Deploy the Viewer (GitHub Pages)

1. Create a new GitHub repository (e.g. `desktop-viewer`)
2. Go to **Settings > Pages > Source** and select `main` branch, root `/`
3. Your viewer is live at `https://YOUR_USERNAME.github.io/YOUR_REPO/`

## Use It

1. Open the GitHub Pages URL in your browser
2. Enter the WebSocket URL from your tunnel:
   - Devtunnel: `wss://<tunnel_id>.usw2.devtunnels.ms:8765/`
3. Click **Connect**
4. You'll see your live desktop! You can click, type, scroll, and move the mouse.

## Configuration

Edit `server.py` at the top:

| Setting | Default | Description |
|---------|---------|-------------|
| `FPS`    | 15 | Frame rate for screen capture |
| `JPEG_QUALITY` | 60 | Quality (1-95, lower = faster) |
| `MONITOR` | 1 | Which monitor to capture (1 = primary) |
| `PORT` | 8765 | WebSocket port |

## Notes

- The viewer works in any modern browser (Chrome, Firefox, Edge, Safari)
- Lower `JPEG_QUALITY` for better performance on slow connections
- `pyautogui` input works best when the target window is in focus on the Windows machine
- For higher fidelity, increase `FPS` and `JPEG_QUALITY` (requires more bandwidth)
