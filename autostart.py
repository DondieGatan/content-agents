"""Start Agent HQ by itself when you log in to Windows, so scheduled posts go out without you opening it.

    python autostart.py install   # adds "Agent HQ" to your Windows start-up apps and starts it now
    python autostart.py remove    # takes it out again
    python autostart.py status    # is it set up, and is it running?

It runs `run.py --background`: no window, output in data/agent_hq.log. It only uses your own Windows account's
start-up folder (no admin rights, nothing system-wide). You can also switch it off in Task Manager > Startup apps.

With NGROK_DOMAIN in .env (your free ngrok address, for WhatsApp), it also starts the tunnel to Agent HQ, hidden.
"""
import re
import shutil
import os
import socket
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NAME = "Agent HQ.cmd"
PORT = 5057


def startup_folder() -> Path:
    return Path(os.environ.get("APPDATA", str(Path.home() / "AppData" / "Roaming"))) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"


def windowless_python(exe: str = sys.executable) -> str:
    """pythonw.exe next to this python (no console window), or this python if there is none."""
    p = Path(exe)
    w = p.with_name("pythonw.exe")
    return str(w) if w.exists() else str(p)


DOMAIN = re.compile(r"^[a-z0-9][a-z0-9.-]{3,120}\.(ngrok-free\.app|ngrok-free\.dev|ngrok\.app|ngrok\.dev|ngrok\.io)$")


def ngrok_exe():
    found = shutil.which("ngrok")
    if found:
        return found
    base = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Packages"
    hits = sorted(base.glob("Ngrok.Ngrok*/ngrok.exe")) if base.exists() else []
    return str(hits[0]) if hits else ""


def tunnel_domain(root: Path = ROOT) -> str:
    env = root / ".env"
    if not env.exists():
        return ""
    for line in env.read_text(encoding="utf-8").splitlines():
        if line.strip().startswith("NGROK_DOMAIN="):
            value = line.split("=", 1)[1].strip().strip('"').lower().removeprefix("https://").rstrip("/")
            return value if DOMAIN.match(value) else ""
    return ""


def launcher_text(python: str, root: Path = ROOT, ngrok: str = "", domain: str = "") -> str:
    text = ("@echo off\r\n"
            "rem Starts Agent HQ in the background at log-in (made by autostart.py; remove with: python autostart.py remove)\r\n"
            f'cd /d "{root}"\r\n'
            f'start "" "{python}" "{root / "run.py"}" --background\r\n')
    if ngrok and domain:   # WhatsApp reaches Agent HQ through this public address
        text += f'start "" /min "{ngrok}" http --domain={domain} {PORT} --log=false\r\n'
    return text


def running(port: int = PORT) -> bool:
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def install(folder: Path = None, start: bool = True) -> Path:
    folder = folder or startup_folder()
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / NAME
    target.write_text(launcher_text(windowless_python(), ngrok=ngrok_exe(), domain=tunnel_domain()), encoding="utf-8", newline="")
    if start and not running():
        subprocess.Popen([windowless_python(), str(ROOT / "run.py"), "--background"], cwd=str(ROOT),
                         creationflags=getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
                         close_fds=True)
    return target


def remove(folder: Path = None) -> bool:
    target = (folder or startup_folder()) / NAME
    if target.exists():
        target.unlink()
        return True
    return False


def main(argv):
    cmd = (argv[1] if len(argv) > 1 else "status").lower()
    if cmd == "install":
        print(f"Agent HQ now starts when you log in ({install()}).")
        print(f"It is {'running' if running() else 'starting'} at http://127.0.0.1:{PORT}  (log: data/agent_hq.log)")
    elif cmd == "remove":
        print("Removed: Agent HQ no longer starts at log-in." if remove() else "It was not set to start at log-in.")
    elif cmd == "status":
        print(f"Starts at log-in: {'yes' if (startup_folder() / NAME).exists() else 'no'}")
        print(f"Running now: {'yes' if running() else 'no'} (http://127.0.0.1:{PORT})")
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
