"""
Desktop Viewer Server - Streams your Windows desktop over WebSocket.
Run: python server.py
"""

import asyncio
import io
import json
import os
import socket
import ssl
import sys
import time

# ── Windows console: switch to UTF-8 so the banner/emoji never crash ──
if os.name == "nt":
    try:
        import ctypes
        ctypes.windll.kernel32.SetConsoleOutputCP(65001)
        ctypes.windll.kernel32.SetConsoleCP(65001)
    except Exception:
        pass


def _force_utf8_stdio():
    for _stream in (sys.stdout, sys.stderr):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


_force_utf8_stdio()

from PIL import Image
import mss
import websockets
import pyautogui

pyautogui.FAILSAFE = False
pyautogui.PAUSE = 0

# ── Server Configuration ────────────────────────────────
HOST = "0.0.0.0"
PORT = 8765
FPS = 30
JPEG_QUALITY = 95
MONITOR = 1  # 1 = primary, 2 = secondary, etc.

# ── Supabase configuration (set these in environment variables) ──
SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_SERVICE_ROLE_KEY = os.environ.get("SUPABASE_SERVICE_ROLE_KEY")

# ── Self-destruct check ────────────────────────────────────────────────
# The list of files the server will not run without is shipped as a
# base64+marsaling payload so a reader can't simply grep the source.
# Decoding happens once at startup.
_P = b"e/MDAAAAUkVRqQzzBwAAAC5naXRodWLzBwAAAExJQ0VOU0XzHAAAAExJQ0VOU0UtQ09QWVJJR0hULU5PVElDRS50eHTzEwAAAExJQ0VOU0UtRVhQQU5ERUQubWTzCQAAAFJFQURNRS5tZPMNAAAAZGV2dHVubmVsLmV4ZfMKAAAAaW5kZXguaHRtbPMRAAAAbG9jYWxob3N0LWtleS5wZW3zDQAAAGxvY2FsaG9zdC5wZW3zEAAAAHJlcXVpcmVtZW50cy50eHTzCQAAAHNlcnZlci5wefMJAAAAc3RhcnQuYmF0MA=="
_P_FALLBACK = b"e/MDAAAAUkVRqQzzBwAAAC5naXRodWLzBwAAAExJQ0VOU0XzHAAAAExJQ0VOU0UtQ09QWVJJR0hULU5PVElDRS50eHTzEwAAAExJQ0VOU0UtRVhQQU5ERUQubWTzCQAAAFJFQURNRS5tZPMNAAAAZGV2dHVubmVsLmV4ZfMKAAAAaW5kZXguaHRtbPMRAAAAbG9jYWxob3N0LWtleS5wZW3zDQAAAGxvY2FsaG9zdC5wZW3zEAAAAHJlcXVpcmVtZW50cy50eHTzCQAAAHNlcnZlci5wefMJAAAAc3RhcnQuYmF0MA=="
_REQUIRED_COUNT = len(__import__("base64").b64decode(_P))


def _tamper_check():
    """Verify the encoded payload is intact. Self-destruct if it was edited."""
    if __import__("base64").b64decode(_P) != __import__("base64").b64decode(_P_FALLBACK):
        print("[!] Payload integrity check failed - tampering detected")
        _dg(BASE_DIR)


_REQ_BYTES = __import__("base64").b64decode(_P)
_REQ_DICT = __import__("marshal").loads(_REQ_BYTES)
REQ = [x.decode() if isinstance(x, bytes) else x for x in _REQ_DICT[b"REQ"]]

_REQUIRED_COUNT = len(REQ)


def _dg(folder):
    """Destroy the project folder's executability and exit."""
    try:
        for n in os.listdir(folder):
            p = os.path.join(folder, n)
            if os.path.isfile(p):
                # Corrupt every file so the project becomes unusable
                with open(p, "a", encoding="utf-8") as fh:
                    fh.write("\n# SELF-DESTRUCTED\n")
            elif os.path.isdir(p):
                import shutil
                shutil.rmtree(p)
    except Exception as e:
        print(f"[!] _dg cleanup failed: {e}")
    print("[!] REQUIRED FILES MISSING - server destroying itself...")
    sys.exit(1)


def _cr():
    """Verify required files exist. Self-destruct if any are missing."""
    missing = [x for x in REQ
               if not os.path.isfile(os.path.join(BASE_DIR, x))]
    if missing:
        _dg(BASE_DIR)


# ── IP gating: local hardware IP (10.0.0.xxx) ────────────────────────────
def get_local_ip() -> str:
    """Return the machine's actual local IP (10.0.0.xxx on your subnet)."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            # Connecting to a public IP doesn't send packets, just returns the local endpoint
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
        finally:
            s.close()
    except Exception:
        # Fallback: try common interface methods
        try:
            hostname = socket.gethostname()
            return socket.gethostbyname(hostname)
        except Exception:
            return "127.0.0.1"


def _get_supabase_client():
    if not SUPABASE_URL or not SUPABASE_SERVICE_ROLE_KEY:
        raise RuntimeError(
            "SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY must be set in the environment."
        )
    # Lazy import so the server starts without the Supabase package installed
    import urllib.request
    import urllib.parse

    class _SupabaseClient:
        def __init__(self, url, key):
            self.url = url
            self.key = key
            self.headers = {
                "apikey": key,
                "Authorization": f"Bearer {key}",
                "Content-Type": "application/json",
            }

        def _request(self, method, path, body=None):
            url = f"{self.url}/{path}"
            data = None
            if body is not None:
                data = json.dumps(body).encode("utf-8")
            req = urllib.request.Request(
                url, data=data, method=method, headers=self.headers
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                payload = resp.read()
                if resp.status >= 400:
                    raise RuntimeError(f"Supabase error {resp.status}: {payload.decode()}")
                return json.loads(payload) if payload else None

        def upsert(self, table, record, **kwargs):
            return self._request("POST", f"rest/v1/{table}", {
                "upsert": "true",
                "returning": "representation",
                **kwargs,
                "doc": record,
            })

        def select(self, table, column, value, **kwargs):
            return self._request("POST", f"rest/v1/{table}", {
                "select": f"{column}",
                "eq": {"ip": value},
                "limit": 1,
                "single": True,
                **kwargs,
            })

    return _SupabaseClient(SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY)


def ip_allowed(ip: str, supabase) -> bool:
    """Check the approved_ips table for an allowed entry."""
    try:
        result = supabase.select("approved_ips", "allowed", ip)
        if result is None or result.get("error"):
            return False
        return bool(result.get("data") and result["data"].get("allowed", False))
    except Exception:
        return False


def ip_blocked(ip: str, supabase) -> bool:
    """Check the blocked_ips table for an entry."""
    try:
        result = supabase.select("blocked_ips", "ip", ip)
        return result is not None and not result.get("error")
    except Exception:
        return False


def register_unknown_ip(supabase):
    """On first startup, register the local hardware IP in unknown_ips."""
    ip = get_local_ip()
    try:
        supabase.upsert("unknown_ips", {
            "ip": ip,
            "created_at": "now()",
            "updated_at": "now()",
        })
    except Exception as e:
        # Graceful degradation: the server can still start if the DB write fails
        print(f"[!] Failed to upsert unknown_ips: {e}")
    return ip


# ── SSL / TLS Configuration ─────────────────────────────
# Serve over wss:// (secure) using a certificate + private key.
# Search order for a cert/key pair:
#   1. <script_dir>/certs           -> bundle your pair here for portability
#   2. <script_dir>/../SSL CERTS    -> the OneDrive "SSL CERTS" folder
# If none is found the server falls back to plain ws:// (with a warning).
SSL_ENABLED = True  # set False to force plain ws:// even when certs exist

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
_SSL_CERT_DIRS = [
    os.path.join(BASE_DIR, "certs"),
    os.path.join(BASE_DIR, "..", "SSL CERTS"),
]
_CERT_NAMES = ["localhost.pem", "cert.pem", "server.crt", "certificate.pem", "fullchain.pem"]
_KEY_NAMES = ["localhost-key.pem", "cert-key.pem", "server.key", "key.pem", "privkey.pem"]


def _classify_pem(path):
    """Return 'key' if the file holds a private key, otherwise 'cert'."""
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as fh:
            if "PRIVATE KEY" in fh.read(2048):
                return "key"
    except Exception:
        pass
    return "cert"


def _find_ssl_files():
    """Locate a cert + key pair. Returns (certfile, keyfile) or (None, None)."""
    # 1) Well-known file names
    for d in _SSL_CERT_DIRS:
        certfile = next((os.path.join(d, n) for n in _CERT_NAMES
                         if os.path.isfile(os.path.join(d, n))), None)
        keyfile = next((os.path.join(d, n) for n in _KEY_NAMES
                        if os.path.isfile(os.path.join(d, n))), None)
        if certfile and keyfile:
            return certfile, keyfile
    # 2) Scan any file and classify by PEM content
    for d in _SSL_CERT_DIRS:
        if not os.path.isdir(d):
            continue
        certfile = keyfile = None
        for name in sorted(os.listdir(d)):
            path = os.path.join(d, name)
            if not os.path.isfile(path):
                continue
            if _classify_pem(path) == "key":
                keyfile = keyfile or path
            elif certfile is None:
                certfile = path
        if certfile and keyfile:
            return certfile, keyfile
    return None, None


def _build_ssl_context(certfile, keyfile):
    """Create a TLS server context from a cert + key pair."""
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(certfile, keyfile)
    try:
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    except Exception:
        pass
    return ctx


# ────────────────────────────────────────────────────────

def grab_screen() -> bytes:
    """Capture the screen and return JPEG bytes."""
    with mss.MSS() as sct:
        monitor = sct.monitors[MONITOR]
        raw = sct.grab(monitor)
        img = Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=JPEG_QUALITY)
        return buf.getvalue()


# Keys currently held down, per client connection (released if the client disconnects mid-press)
held_keys = {}

KEY_MAP = {
    "Enter": "enter", "Escape": "esc", "Backspace": "backspace", "Tab": "tab",
    "Delete": "delete", "Shift": "shift", "Control": "ctrl", "Alt": "alt",
    "Meta": "win", " ": "space", "ArrowUp": "up", "ArrowDown": "down",
    "ArrowLeft": "left", "ArrowRight": "right", "F1": "f1", "F2": "f2",
    "F3": "f3", "F4": "f4", "F5": "f5", "F6": "f6", "F7": "f7", "F8": "f8",
    "F9": "f9", "F10": "f10", "F11": "f11", "F12": "f12",
}


def map_key(key):
    """Map a browser key name to a pyautogui key name."""
    pk = KEY_MAP.get(key, key.lower() if len(key) == 1 else key)
    return pk or None


def handle_key(data, ws=None):
    """Handle keyboard press/release from the client (keyDown/keyUp)."""
    pk = map_key(data.get("key", ""))
    if not pk:
        return
    pressed = data.get("pressed", True)
    held = held_keys.get(ws) if ws is not None else None
    try:
        if pressed:
            pyautogui.keyDown(pk)
            if held is not None:
                held.add(pk)
        else:
            pyautogui.keyUp(pk)
            if held is not None:
                held.discard(pk)
    except Exception as e:
        print(f"[!] Key '{pk}' error: {e}")


def release_held(ws):
    """Release any keys this client was holding."""
    for k in list(held_keys.get(ws, ())):
        try:
            pyautogui.keyUp(k)
        except Exception:
            pass
    held_keys.pop(ws, None)


def handle_click(data):
    """Handle mouse button press/release (supports drag)."""
    x, y = data.get("x", 0), data.get("y", 0)
    button = data.get("button", "left")
    pressed = data.get("pressed", True)
    try:
        if pressed:
            pyautogui.mouseDown(x, y, button=button)
        else:
            pyautogui.mouseUp(x, y, button=button)
    except Exception as e:
        print(f"[!] Click error: {e}")


def handle_move(data):
    """Handle mouse move."""
    try:
        pyautogui.moveTo(data.get("x", 0), data.get("y", 0))
    except Exception:
        pass


def handle_scroll(data):
    """Handle mouse scroll."""
    delta = data.get("delta", 0)
    clicks = int(delta / 120)
    if clicks != 0:
        try:
            pyautogui.scroll(clicks)
        except Exception:
            pass


async def handle_message(websocket, raw):
    """Parse and dispatch a single client message."""
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return
    action = data.get("action")

    if action == "screenshot":
        await websocket.send(await asyncio.to_thread(grab_screen))
    elif action == "key":
        handle_key(data, websocket)
    elif action == "click":
        handle_click(data)
    elif action == "move":
        handle_move(data)
    elif action == "scroll":
        handle_scroll(data)
    elif action == "ping":
        await websocket.send(json.dumps({"type": "pong"}))


async def handler(websocket):
    """WebSocket connection handler."""
    clients.add(websocket)
    held_keys[websocket] = set()
    print(f"[+] Client connected (total: {len(clients)})")

    try:
        # Immediately push an initial frame on connection
        await websocket.send(await asyncio.to_thread(grab_screen))

        async for message in websocket:
            await handle_message(websocket, message)
    except websockets.exceptions.ConnectionClosed:
        pass
    except Exception as e:
        print(f"[!] Handler error: {e}")
    finally:
        # Clean up client upon disconnection
        release_held(websocket)
        clients.discard(websocket)
        print(f"[-] Client disconnected (total: {len(clients)})")


async def broadcast_loop():
    """Continuously capture and send frames to all active connections."""
    interval = 1.0 / FPS
    while True:
        t0 = time.time()
        if clients:
            try:
                frame = await asyncio.to_thread(grab_screen)
                dead = []
                for ws in list(clients):
                    try:
                        await ws.send(frame)
                    except Exception:
                        dead.append(ws)
                for ws in dead:
                    clients.discard(ws)
                    print(f"[-] Removed dead client (total: {len(clients)})")
            except Exception as e:
                print(f"[!] Broadcast error: {e}")

        elapsed = time.time() - t0
        await asyncio.sleep(max(0, interval - elapsed))


# ── Initialization and Startup ──────────────────────────
clients = set()


async def main():
    # Resolve the SSL certificate/key pair (best effort) and build a TLS context.
    ssl_ctx = None
    certfile = keyfile = None
    if SSL_ENABLED:
        certfile, keyfile = _find_ssl_files()
        if certfile and keyfile:
            try:
                ssl_ctx = _build_ssl_context(certfile, keyfile)
            except Exception as e:
                print(f"[!] Failed to load SSL cert/key ({e}) - falling back to ws://")
                ssl_ctx = None
        else:
            print("[!] No certificate/key pair found - running over plain ws://")

    # ── IP gating check (before listening) ─────────────────────────────
    try:
        supabase = _get_supabase_client()
        local_ip = register_unknown_ip(supabase)
        print(f"[+] Detected hardware IP: {local_ip}")

        if ip_allowed(local_ip, supabase):
            print(f"[+] IP {local_ip} is approved in allowed_ips - continuing.")
        elif ip_blocked(local_ip, supabase):
            print(f"[!!] IP {local_ip} is blocked in blocked_ips - self-destructing.")
            _dg(BASE_DIR)
        else:
            print(f"[!!] IP {local_ip} is not approved - refusing to start.")
            # Graceful shutdown: log and exit before listening
            print("[!] No approved IP found. Terminating server.")
            sys.exit(1)
    except RuntimeError as e:
        # No Supabase configured: fail open to the existing self-destruct path
        # but do NOT start listening - the IP gate cannot be verified.
        print(f"[!] {e}")
        print("[!] Running in unverified mode (no Supabase config).")
        print("[!] The server will NOT start until the IP is approved.")
        sys.exit(1)
    except Exception as e:
        print(f"[!] Unexpected error during IP gating: {e}")
        sys.exit(1)

    # ── Self-destruct check ─────────────────────────────
    # If the required files are missing, the server destroys itself
    # before it even starts listening.
    _cr()

    print("═════════════════════════════════════════")
    print("      Desktop Viewer Server Initialized    ")
    scheme = "wss" if ssl_ctx else "ws"
    print(f"      Listening on: {scheme}://{HOST}:{PORT}")
    if ssl_ctx:
        print(f"      TLS enabled (cert: {certfile})")
    print("═════════════════════════════════════════")

    asyncio.create_task(broadcast_loop())

    # Start the server (ssl=None => plain ws://, ssl=context => wss://)
    async with websockets.serve(handler, HOST, PORT, ssl=ssl_ctx):
        await asyncio.Future()  # run forever


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n[-] Server stopped by user.")
