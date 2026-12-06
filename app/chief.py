"""Chief: the manager. It does no content work itself; every half minute it checks that the other agents are doing theirs.

What it looks at:
  * abandoned work: a post sitting in a working state with no agent on it (the app stopped mid-job). Chief restarts it ONCE;
    if it is abandoned again, Chief stops it and hands it to the owner;
  * slow work: an agent that has been on one post for a long time (reported, never interrupted);
  * late posts: something due more than ten minutes ago that has not gone out (the posting timer may not be running);
  * a failing platform: the last three posts to it all failed. Chief pauses that platform so it stops failing; the owner resumes it;
  * the owner's queue: posts that have waited for approval for more than a day;
  * the timer itself: a job that keeps failing or runs for a very long time, or a timer that stopped (see heartbeat.py);
  * a scorecard per agent: work done and errors in the last 24 hours, and when it last did anything.

Chief may do on its own only the two things above (restart abandoned work once, pause a failing platform). It never approves,
posts, edits, rejects or deletes anything."""
from datetime import timedelta

from .agents import AGENTS
from .platforms import PLATFORMS
from . import trace
from .store import WORKING, iso, parse_iso

STUCK_AFTER = timedelta(minutes=3)
SLOW_AFTER = timedelta(minutes=15)
LATE_AFTER = timedelta(minutes=10)
WAITING_AFTER = timedelta(hours=24)
FAIL_STREAK = 3
STAGE_AGENT = {"new": "reel", "editing": "splice", "checking_edit": "proof", "thumbnail": "frame", "drafting": "scout", "reviewing": "judge"}


def _mins(delta):
    return max(1, int(delta.total_seconds() // 60))


class Chief:
    def __init__(self, store, pipeline, board, clock):
        self.store, self.pipeline, self.board, self.clock = store, pipeline, board, clock
        self.last = {"checked_at": None, "verdict": "Not checked yet", "findings": [], "scorecard": []}
        self.hooks = []         # ways to tell the owner a delivery is late (a Windows notification, WhatsApp): each gets the new warnings
        self.heartbeat = None   # the timer (app/heartbeat.py): Chief reports it when a job keeps failing or the timer stopped

    def _agent_for(self, post):
        if post["status"] in ("editing", "new"):
            if post["kind"] == "video" and post["edit"].get("montage") and "report" not in post["edit"]["montage"]:
                return "echo" if post["edit"]["montage"].get("narration") and self.pipeline.is_active(post["id"]) else "montage"
            return "splice" if post["kind"] == "video" else "reel"
        if post["status"] == "drafting":
            return "scout" if post["kind"] == "video" else "quill"
        return STAGE_AGENT.get(post["status"], "chief")

    def inspect(self) -> dict:
        now = self.clock()
        findings = []

        def find(level, agent, text, post_id=None, acted=False):
            findings.append({"level": level, "agent": agent, "text": text, "post_id": post_id, "acted": acted})

        with self.board.working("chief", "Checking on the team"):
            # 1. abandoned or slow work
            for post in self.store.posts_in(WORKING):
                age = now - parse_iso(post["updated_at"])
                who = self._agent_for(post)
                name = next(a["name"] for a in AGENTS if a["key"] == who)
                if not self.pipeline.is_active(post["id"]) and age > STUCK_AFTER:
                    if post["requeues"] < 1:
                        what = self.pipeline.requeue(post["id"])
                        self.store.log("chief", post["id"], f"#{post['id']} was left half done at {name} ({post['status'].replace('_', ' ')}): {what}")
                        find("action", who, f"#{post['id']} was left half done at {name}: {what}.", post["id"], acted=True)
                    else:
                        self.store.update_post(post["id"], status="blocked", error="It got stuck twice, so the manager stopped it: look at it and re-cut, edit or reject.")
                        self.store.log("chief", post["id"], f"#{post['id']} got stuck twice at {name}. Stopped it for you", level="warn")
                        find("warn", who, f"#{post['id']} got stuck twice at {name}: stopped, it needs you.", post["id"], acted=True)
                elif self.pipeline.is_active(post["id"]) and age > SLOW_AFTER:
                    find("warn", who, f"{name} has been on #{post['id']} for {_mins(age)} minutes.", post["id"])

            # 2. late posts (the timer that posts may not be running)
            paused = self.pipeline.paused_platforms()
            for d in self.store.due_deliveries(now - LATE_AFTER):
                if d["platform"] not in paused:
                    late = now - parse_iso(d["scheduled_at"])
                    find("warn", "postie", f"#{d['post_id']} to {PLATFORMS[d['platform']]} is {_mins(late)} minutes late.", d["post_id"])
                    findings[-1]["key"] = f"late:{d['post_id']}:{d['platform']}:{d['scheduled_at']}"
            for post in self.store.due_posts(now - LATE_AFTER):
                find("warn", "postie", f"#{post['id']} is {_mins(now - parse_iso(post['scheduled_at']))} minutes late.", post["id"])

            # 3. a platform that keeps failing gets paused
            for p, label in PLATFORMS.items():
                if p in paused:
                    find("warn", "postie", f"{label} is paused: {paused[p]}. Resume it when it is fixed.")
                    continue
                recent = self.store.recent_deliveries(p, FAIL_STREAK)
                if len(recent) == FAIL_STREAK and all(d["status"] == "failed" for d in recent):
                    reason = f"the last {FAIL_STREAK} posts failed ({recent[0]['error'][:100]})"
                    paused[p] = reason
                    self.store.set_setting("paused_platforms", paused)
                    self.store.log("chief", None, f"Paused {label}: {reason}", level="warn")
                    find("warn", "postie", f"Paused {label}: {reason}.", acted=True)

            # 4. the owner's queue
            for post in self.store.posts_in(("ready_for_approval", "blocked")):
                age = now - parse_iso(post["updated_at"])
                if age > WAITING_AFTER:
                    find("info", "chief", f"#{post['id']} “{post['title'][:40]}” has waited for you {age.days or 1} day(s).", post["id"])

            # 5. the timer that runs all of this
            for text in (self.heartbeat.problems() if self.heartbeat else []):
                find("warn", "chief", text)

            # 6. the scorecard
            activity = self.store.agent_activity(now - timedelta(hours=24))
            board = self.board.snapshot()
            scorecard = []
            for a in AGENTS:
                act = activity.get(a["key"], {"done": 0, "errors": 0, "last": None})
                trouble = any(f["agent"] == a["key"] and f["level"] == "warn" for f in findings)
                busy = board[a["key"]]["state"] == "working" and a["key"] != "chief"  # Chief is always busy while it writes this
                state = "working" if busy else ("attention" if act["errors"] or trouble else "ok")
                scorecard.append({"key": a["key"], "name": a["name"], "role": a["role"], "done_24h": act["done"],
                                  "errors_24h": act["errors"], "last": act["last"], "state": state})

        problems = [f for f in findings if f["level"] == "warn"]
        verdict = "Every agent is doing its work." if not problems else f"{len(problems)} thing(s) need a look."
        self.last = {"checked_at": iso(now), "verdict": verdict, "findings": findings, "scorecard": scorecard}
        self._tell_late([f for f in findings if f.get("key")])
        return self.last

    def _tell_late(self, late):
        """A delivery that is late is told to the owner once (a late upload usually means this computer was off or offline)."""
        told = list(self.store.get_setting("chief_told", []) or [])
        new = [f for f in late if f["key"] not in told]
        if not new:
            return
        self.store.set_setting("chief_told", (told + [f["key"] for f in new])[-200:])
        for hook in self.hooks:
            try:
                hook(new)
            except Exception:       # telling someone must never stop the check
                trace.note("chief late hook")

    def resume(self, platform):
        paused = self.pipeline.paused_platforms()
        if platform not in paused:
            return False
        paused.pop(platform)
        self.store.set_setting("paused_platforms", paused)
        self.store.log("chief", None, f"Owner resumed {PLATFORMS[platform]}")
        return True
