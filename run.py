"""Start the dashboard: python run.py  ->  http://127.0.0.1:5057

python run.py --background   no console output (it goes to data/agent_hq.log), and quits quietly if Agent HQ is
                             already running. This is what `python autostart.py install` starts at log-in and
                             keeps checking every minute.

Only one Agent HQ can run at a time (two would post the same video twice).
"""
import os
import socket
import sys

PORT = 5057


def already_running(port: int = PORT) -> bool:
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def single_instance(path: str):
    """A lock held for as long as this process lives, however it ends. None when another Agent HQ holds it, even one that is
    still starting and has not opened its port yet."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    f = open(path, "a+")
    try:
        if os.name == "nt":
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        f.close()
        return None
    return f


LOCK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "agent_hq.lock")

if __name__ == "__main__":
    background = "--background" in sys.argv
    held = None if already_running() else single_instance(LOCK)
    if held is None:
        if not background:
            print(f"Agent HQ is already running at http://127.0.0.1:{PORT}")
        raise SystemExit(0)

if __name__ == "__main__" and "--background" in sys.argv:
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    path = os.path.join("data", "agent_hq.log")
    try:
        if os.path.getsize(path) > 5 * 1024 * 1024:     # every dashboard refresh adds a line: keep the log from growing for ever
            os.replace(path, path + ".1")               # (the last one is kept, so a recent error is still there to read)
    except OSError:
        pass
    log = open(path, "a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stderr = log   # pythonw has no console: without this the server's output has nowhere to go

from app.envfile import load_env  # noqa: E402

load_env()   # the keys in .env (GEMINI_API_KEY, ...), before the app reads its settings

from werkzeug.serving import run_simple  # noqa: E402

from app.hub import create_hub  # noqa: E402

hub = create_hub({"WATCH_TUNNEL": True})   # sign-in, workspaces and WhatsApp in front of every workspace's Agent HQ; keeps ngrok up
app = hub.apps["main"]

if __name__ == "__main__":
    hub.start()      # each workspace's timer (posting, the manager, Autopilot, learning)
    try:
        from waitress import serve     # a real server: no "development server" warning, a thread pool that queues instead of piling up
    except ImportError:
        run_simple("127.0.0.1", PORT, hub, threaded=True, use_reloader=False)
    else:
        serve(hub, host="127.0.0.1", port=PORT, threads=16, channel_timeout=300, ident="agent-hq")
