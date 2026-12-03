"""Start the dashboard: python run.py  ->  http://127.0.0.1:5057

python run.py --background   no console output (it goes to data/agent_hq.log), and quits quietly if Agent HQ is
                             already running. This is what `python autostart.py install` starts at log-in.
"""
import os
import socket
import sys

PORT = 5057


def already_running(port: int = PORT) -> bool:
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


if __name__ == "__main__" and "--background" in sys.argv:
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    if already_running():
        raise SystemExit(0)
    os.makedirs("data", exist_ok=True)
    log = open(os.path.join("data", "agent_hq.log"), "a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stderr = log   # pythonw has no console: without this the server's output has nowhere to go

from app.envfile import load_env  # noqa: E402

load_env()   # the keys in .env (GEMINI_API_KEY, ...), before the app reads its settings

from werkzeug.serving import run_simple  # noqa: E402

from app.hub import create_hub  # noqa: E402

hub = create_hub({"WATCH_TUNNEL": True})   # sign-in, workspaces and WhatsApp in front of every workspace's Agent HQ; keeps ngrok up
app = hub.apps["main"]

if __name__ == "__main__":
    hub.start()      # each workspace's timer (posting, the manager, Autopilot, learning)
    run_simple("127.0.0.1", PORT, hub, threaded=True, use_reloader=False)
