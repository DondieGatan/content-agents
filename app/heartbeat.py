"""Heartbeat: the timer behind everything Agent HQ does by itself (posting what is due, the manager's check, the look ahead, Autopilot,
learning). It used to swallow every error, so a job that failed every half minute left no trace. Now each job is timed and scored:

  * a failure is written to the log with its traceback, and to the activity list when it is the first, third, tenth ... in a row
    (a job that keeps failing must not fill the list);
  * a job that runs for a very long time, a job that keeps failing, and a timer that stopped are named in problems(), which Chief
    reports and /api/health shows.

One job failing never stops the others, and nothing here posts, approves or deletes anything."""
import sys
import threading
import time
import traceback

from .trace import scrub

TELL_AT = (1, 3, 10, 50, 200, 1000)   # the consecutive failure counts that reach the activity list
FAIL_STREAK = 3                       # this many in a row is a problem worth the manager's attention
SLOW = 20 * 60                        # a job running longer than this is reported (never interrupted)


class Heartbeat:
    def __init__(self, jobs, interval=30, clock=time.time, log=None, slow=SLOW, err=None):
        """jobs: [(name, function)]. log(message): where a failure is told (the activity list). err(text): where the traceback goes."""
        self.jobs, self.interval, self.clock, self.slow = list(jobs), interval, clock, slow
        self.log = log or (lambda message: None)
        self.err = err or (lambda text: print(scrub(text), file=sys.stderr, flush=True))
        self.stats = {name: {"runs": 0, "fails": 0, "streak": 0, "seconds": 0.0, "ok_at": None, "error": "", "error_at": None, "since": None}
                      for name, _ in self.jobs}
        self.cycles, self.cycle_at, self.started_at = 0, None, None
        self._thread, self._stop, self._lock = None, threading.Event(), threading.Lock()

    # ---- running -----------------------------------------------------------------------------------------------
    def run_job(self, name, fn):
        s = self.stats[name]
        began = self.clock()
        with self._lock:
            s["since"] = began
        try:
            fn()
        except Exception as exc:   # one job must never stop the others, but it must leave a trace
            with self._lock:
                s["fails"] += 1
                s["streak"] += 1
                s["error"], s["error_at"] = scrub(f"{type(exc).__name__}: {exc}")[:200], self.clock()
                streak = s["streak"]
            self.err(f"[heartbeat] {name} failed ({streak} in a row):\n{traceback.format_exc()}")
            if streak in TELL_AT:
                again = f" ({streak} times in a row)" if streak > 1 else ""
                self.log(f"The {name.replace('_', ' ')} job failed{again}: {s['error']}")
        else:
            with self._lock:
                s["streak"], s["ok_at"] = 0, self.clock()
        finally:
            with self._lock:
                s["runs"] += 1
                s["seconds"], s["since"] = round(self.clock() - began, 2), None

    def run_once(self):
        for name, fn in self.jobs:
            self.run_job(name, fn)
        with self._lock:
            self.cycles += 1
            self.cycle_at = self.clock()

    def start(self, interval=None):
        """Runs forever in a background thread. Calling it twice does nothing the second time."""
        if self._thread and self._thread.is_alive():
            return self._thread
        self.interval = interval or self.interval
        self._stop.clear()
        self.started_at = self.clock()
        self._thread = threading.Thread(target=self._loop, daemon=True, name="heartbeat")
        self._thread.start()
        return self._thread

    def stop(self, wait=5):
        self._stop.set()
        if self._thread:
            self._thread.join(wait)

    def _loop(self):
        while not self._stop.is_set():
            try:
                self.run_once()
            except Exception:   # the loop itself must outlive anything
                self.err("[heartbeat] cycle failed:\n" + traceback.format_exc())
            self._stop.wait(self.interval)

    # ---- looking at it -----------------------------------------------------------------------------------------
    def alive(self):
        return bool(self._thread and self._thread.is_alive())

    def problems(self) -> list:
        """What is wrong with the timer, in plain words: empty when it is healthy (or has not been started, as in a test)."""
        now, found = self.clock(), []
        with self._lock:
            for name, s in self.stats.items():
                label = name.replace("_", " ")
                if s["streak"] >= FAIL_STREAK:
                    found.append(f"The {label} job has failed {s['streak']} times in a row: {s['error']}")
                if s["since"] is not None and now - s["since"] > self.slow:
                    found.append(f"The {label} job has been running for {int((now - s['since']) // 60)} minutes.")
            running = any(s["since"] is not None for s in self.stats.values())
            if self._thread is not None:
                if not self._thread.is_alive():
                    found.append("The timer that posts and checks by itself has stopped: restart Agent HQ.")
                elif not running and self.cycle_at is not None and now - self.cycle_at > max(self.interval * 10, 120):
                    found.append(f"The timer has not run for {int((now - self.cycle_at) // 60)} minutes.")
        return found

    def snapshot(self) -> dict:
        now = self.clock()
        with self._lock:
            jobs = [{"job": name, "runs": s["runs"], "fails": s["fails"], "streak": s["streak"], "seconds": s["seconds"],
                     "ok_ago": None if s["ok_at"] is None else round(now - s["ok_at"]), "error": s["error"],
                     "running_for": None if s["since"] is None else round(now - s["since"])}
                    for name, s in self.stats.items()]
            age = None if self.cycle_at is None else round(now - self.cycle_at)
            cycles = self.cycles
        problems = self.problems()
        return {"alive": self.alive(), "interval": self.interval, "cycles": cycles, "last_cycle_ago": age, "ok": not problems,
                "problems": problems, "jobs": jobs}
