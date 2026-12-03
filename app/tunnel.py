"""Keeps the WhatsApp tunnel (ngrok) up.

WhatsApp can only reach Agent HQ through the tunnel. If ngrok stops (it crashed, the laptop woke from sleep and it gave up, or
someone closed it), messages and button taps stop arriving. The WhatsApp helper calls ensure() every few minutes: when ngrok's
own local status page does not answer, it starts ngrok again with your address from .env (NGROK_DOMAIN), hidden.
It never starts a second copy while one is running."""
import subprocess
import threading
import time

import requests

from . import ROOT

STATUS_URL = "http://127.0.0.1:4040/api/tunnels"
PORT = 5057
_last_start = [0.0]
_lock = threading.Lock()


def _domain():
    try:
        import autostart   # the same reading of .env as the start-up launcher
        return autostart.tunnel_domain()
    except Exception:
        return ""


def _exe():
    try:
        import autostart
        return autostart.ngrok_exe()
    except Exception:
        return ""


def status(get=requests.get):
    """{"up": bool, "url": public address or "", "why": what is wrong}."""
    domain = _domain()
    try:
        r = get(STATUS_URL, timeout=2)
        tunnels = (r.json() or {}).get("tunnels", []) if r.status_code == 200 else []
    except (requests.RequestException, ValueError):
        return {"up": False, "url": "", "running": False, "why": "ngrok is not running" if domain else "no tunnel is set up (NGROK_DOMAIN in .env)"}
    urls = [t.get("public_url", "") for t in tunnels if str(t.get("public_url", "")).startswith("https://")]
    match = [u for u in urls if not domain or domain in u]
    if match:
        return {"up": True, "url": match[0], "running": True, "why": ""}
    return {"up": False, "url": "", "running": True, "why": "ngrok is running but the tunnel to Agent HQ is not open"}


def ensure(get=requests.get, start=None, now=time.time):
    """Start ngrok when it is not running and a tunnel address is set. Returns what it did: 'up', 'started', 'waiting' or 'off'."""
    st = status(get)
    if st["up"]:
        return "up"
    domain, exe = _domain(), _exe()
    if not domain or not exe or st["running"]:
        return "off" if not domain or not exe else "waiting"
    with _lock:
        if now() - _last_start[0] < 120:          # give a fresh start two minutes before trying again
            return "waiting"
        _last_start[0] = now()
    (start or _start)([exe, "http", f"--domain={domain}", str(PORT), "--log=false"])
    return "started"


def _start(cmd):
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    subprocess.Popen(cmd, cwd=str(ROOT), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     creationflags=flags, close_fds=True)
