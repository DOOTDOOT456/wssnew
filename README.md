# Desktop Viewer

View and control your Windows desktop from any browser, anywhere.

## How It Works

- **GitHub Pages** hosts the web viewer (the `index.html` file)
- **Your Windows machine** runs a Python server that captures the screen and streams it
- **A tunnel** (Microsoft DevTunnels) exposes the server to the internet

## Setup (Your Windows Machine)

1. Install Python 3.9+ from [python.org](https://python.org) (check "Add to PATH")

2. RIGHT CLICK THE FOLDER AND CLICK OPEN CMD PROMPT

3. Install dependencies:
   ```
   pip install -r requirements.txt
   ```

4. Start the server:
   ```
   python server.py
   ```
   It will listen on `wss://0.0.0.0:8765`

5. Expose it to the internet. 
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
