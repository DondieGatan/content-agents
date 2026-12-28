"""Uptime: tells an outside service that Agent HQ is alive, so you hear about it when it is not.

Agent HQ cannot tell you it has stopped (a sleeping PC, a crash, no internet cannot send a message). So the alarm is turned around, as a
"dead man's switch": while Agent HQ is healthy it opens one web address every 5 minutes (HEARTBEAT_URL in .env, from a free service such as
healthchecks.io, which waits for these visits and e-mails or messages you when they stop). Nothing but that address is contacted, nothing
is sent in it, and when anything is wrong (a background job failing again and again, the timer stopped) the visit is simply skipped, so the
silence is the alarm. Only an https address is used.

/healthz answers "ok" or "problem" and nothing more, for services that poll an address instead (for example the public tunnel address)."""
import threading
import time
from datetime import datetime, timezone

import requests

from . import trace

EVERY = 300


def valid(url) -> bool:
    return str(url or "").lower().startswith("https://") and " " not in str(url).strip() and len(str(url)) < 400


class Uptime:
    def __init__(self, url, problems, http=None, every=EVERY, clock=time.time):
        """problems(): the list of what is wrong right now (empty when healthy)."""
        self.url = str(url or "").strip() if valid(url) else ""
        self.problems, self.http, self.every, self.clock = problems, http or requests, every, clock
        self.last_ok = self.last_try = None
        self.error = ""
        self.skipped = 0
        self._stop = threading.Event()

    def configured(self) -> bool:
        return bool(self.url)

    def ping(self) -> bool:
        """One visit, only when healthy. Returns True when the service was told."""
        if not self.url:
            return False
        try:
            wrong = self.problems()
        except Exception:
            trace.note("uptime check")
            wrong = ["the health check itself failed"]
        if wrong:
            self.skipped += 1
            return False
        self.last_try = self.clock()
        try:
            r = self.http.get(self.url, timeout=15)
            ok = getattr(r, "status_code", 0) < 400
            self.error = "" if ok else f"the service answered {r.status_code}"
        except requests.RequestException as exc:
            ok, self.error = False, type(exc).__name__
        if ok:
            self.last_ok = self.clock()
        return ok

    def status(self) -> dict:
        iso = (lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if t else "")      # noqa: E731
        return {"configured": self.configured(), "last_ok": iso(self.last_ok), "error": self.error, "skipped": self.skipped,
                "recent": bool(self.last_ok and self.clock() - self.last_ok < self.every * 3)}

    def start(self):
        if self.url:
            threading.Thread(target=self._loop, daemon=True, name="uptime").start()

    def stop(self):
        self._stop.set()

    def _loop(self):
        while not self._stop.is_set():
            try:
                self.ping()
            except Exception:
                trace.note("uptime")
            self._stop.wait(self.every)
