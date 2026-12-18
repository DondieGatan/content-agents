"""Lookout: the pre-flight check. Chief reports what has already gone wrong; Lookout looks ahead, so there is still time to fix it.

For everything due in the next twelve hours it asks whether it can really go out:
  * the platform is not paused, is connected, and the video file is still there;
  * YouTube still accepts the saved permission, and Buffer still accepts its key (read only: nothing is sent);
  * the computer is plugged in, when it has to be awake to send something;
and it points out a video that was asked for at a time that is getting close but has not been approved, and a nearly full disk.

It only reads and tells. It never approves, posts, edits, connects or deletes anything. Each warning is told to the owner once."""
import os
import shutil
import sys
from datetime import timedelta

import requests

from . import trace
from .buffer import WARN_AFTER_DAYS, BufferUnsure
from .pipeline import video_files
from .platforms import PLATFORMS
from .poster import PostError
from .store import iso, parse_iso

HORIZON = timedelta(hours=12)       # how far ahead to look
UNAPPROVED = timedelta(hours=3)     # an asked time this close without an approval is worth a reminder
EVERY = timedelta(minutes=10)       # the platforms are not asked more often than this
LOW_DISK = 3 * 1024 ** 3
STALE_BACKUP = timedelta(hours=36)
TOLD_LIMIT = 200
TESTING_DAYS = 7                    # Google ends the sign-in of an app still in "Testing" after this many days
TESTING_HINT = ("Fix for good: in Google Cloud open Google Auth Platform, Audience, press Publish app, then Disconnect and Connect YouTube "
                "again. Until then, reconnecting under Platforms restarts the 7 days.")


def on_battery() -> bool:
    """True only when Windows says the computer is running on its battery. Anything unknown counts as plugged in."""
    if sys.platform != "win32":
        return False
    import ctypes

    class Status(ctypes.Structure):
        _fields_ = [("ac", ctypes.c_byte), ("flag", ctypes.c_byte), ("percent", ctypes.c_byte), ("saver", ctypes.c_byte),
                    ("life", ctypes.c_ulong), ("full", ctypes.c_ulong)]

    s = Status()
    return bool(ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(s))) and s.ac == 0


class Lookout:
    def __init__(self, store, pipeline, board, clock, media_dir, battery=on_battery, disk=shutil.disk_usage):
        self.store, self.pipeline, self.board, self.clock, self.media_dir = store, pipeline, board, clock, media_dir
        self.battery, self.disk = battery, disk
        self.hooks = []   # ways to tell the owner: each gets the list of new warnings
        self.last = {"checked_at": None, "verdict": "Not checked yet", "findings": []}
        self._checked = self._seen = None

    def _queue(self):
        """What is waiting or booked right now: when this changes (an approval, say), the old warnings are out of date."""
        return tuple(sorted((p["id"], p["status"]) for p in self.store.posts_in(("ready_for_approval", "scheduled", "failed"))))

    def maybe_check(self):
        """For the half-minute timer: a look every ten minutes, and at once when something was approved, rejected or sent."""
        if self._checked is None or self.clock() - self._checked >= EVERY or self._queue() != self._seen:
            self.inspect()

    def _when(self, at):
        return at.astimezone(self.pipeline.tz()).strftime("%a %I:%M %p")

    def _account(self, platform):
        """Why the platform would refuse us right now, or "" when it accepts the saved key. Asks, and sends nothing."""
        poster = self.pipeline.poster_for(platform)
        try:
            if getattr(poster, "name", "") == "buffer":
                poster._gql(poster.saved().get("key", ""), "query { account { organizations { id } } }")
            elif platform == "youtube" and hasattr(poster, "_token") and self.store.get_connection("youtube"):
                poster._token()
        except (BufferUnsure, requests.RequestException):
            return f"{PLATFORMS[platform]} could not be reached: check the internet connection."
        except (PostError, KeyError, ValueError) as exc:
            return f"{PLATFORMS[platform]} would refuse it: {str(exc)[:160]}"
        return ""

    @staticmethod
    def _signin_days(platform, conn, now):
        """How many days ago YouTube was connected (None when unknown or not YouTube). A sign-in that outlives the limit shows the
        Google app is published, and the warning then never appears again."""
        stamp = conn["data"].get("connected_at") if platform == "youtube" else None
        return (now.timestamp() - float(stamp)) / 86400 if isinstance(stamp, (int, float)) else None

    def _free(self):
        """Free space where the videos are kept, or None when it cannot be read. Before the first upload the folder is not there yet."""
        folder = os.path.abspath(self.media_dir)
        while not os.path.isdir(folder) and os.path.dirname(folder) != folder:
            folder = os.path.dirname(folder)
        try:
            return self.disk(folder).free
        except OSError:
            return None

    def inspect(self) -> dict:
        now, self._seen = self.clock(), self._queue()
        self._checked, findings = now, []

        def find(key, text, post_id=None, level="warn"):
            findings.append({"key": key, "level": level, "text": text, "post_id": post_id})

        with self.board.working("lookout", "Looking ahead"):
            paused, accounts, due = self.pipeline.paused_platforms(), {}, []
            for platform in PLATFORMS:
                for d in self.store.platform_deliveries(platform):
                    if d["status"] != "scheduled" or not d["scheduled_at"]:
                        continue    # sent, or already held by YouTube or Buffer
                    at = parse_iso(d["scheduled_at"])
                    post = self.store.get_post(d["post_id"])
                    if post is None or post["status"] not in ("scheduled", "failed") or at - now > HORIZON or self.pipeline.by_hand(platform):
                        continue
                    due.append(at)
                    pid, name, key = post["id"], PLATFORMS[platform], f"{post['id']}:{platform}:{d['scheduled_at']}"
                    start = f"#{pid} is due on {name} {self._when(at)}, but"
                    if platform in paused:
                        find(key + ":paused", f"{start} {name} is paused. Resume it under Platforms.", pid)
                        continue
                    if not self.pipeline.can_post(platform):
                        find(key + ":connect", f"{start} {name} is not connected.", pid)
                        continue
                    if post["kind"] == "video" and not os.path.exists(video_files(self.media_dir, pid)["video"]):
                        find(key + ":file", f"{start} its video file is missing. Re-cut it or reject it.", pid)
                        continue
                    if platform not in accounts:
                        accounts[platform] = self._account(platform)
                    if accounts[platform]:
                        find(key + ":account", f"#{pid} is due {self._when(at)}. {accounts[platform]}", pid)
            buffer_now = getattr(self.pipeline, "buffer", None)
            if buffer_now is not None and buffer_now.connected() and self.store.connection_problem("buffer"):
                find(f"signin:buffer:{buffer_now.saved().get('saved_at', '')}",
                     "The Buffer API key was refused. Make a new key in Buffer (Settings, API) and save it under Platforms.")
            for platform in PLATFORMS:      # a saved sign-in that the platform no longer accepts: warn even when nothing is due yet
                conn = self.store.get_connection(platform)
                if conn is None:
                    continue
                if platform not in accounts and platform == "youtube":
                    accounts[platform] = self._account(platform)      # asks Google only when the hour-long pass has run out
                age = self._signin_days(platform, conn, now)
                if self.store.connection_problem(platform):
                    hint = " " + TESTING_HINT if age is not None and TESTING_DAYS - 1 <= age <= TESTING_DAYS + 1 else ""
                    find(f"signin:{platform}:{conn['updated_at']}",
                         f"The {PLATFORMS[platform]} sign-in has expired. Press Disconnect, then Connect it again under Platforms." + hint)
                elif age is not None and TESTING_DAYS - 2 <= age < TESTING_DAYS:
                    find(f"signin_age:{platform}:{conn['data'].get('connected_at')}",
                         f"The YouTube sign-in is {age:.0f} days old. While the Google app is in Testing mode Google ends it after {TESTING_DAYS} days "
                         "and uploads stop. " + TESTING_HINT)
            if due and self.battery():
                find(f"battery:{iso(min(due))}", f"The computer is on battery and has an upload at {self._when(min(due))}: plug it in.")
            for post in self.store.posts_in(("ready_for_approval",)):
                at = self.pipeline.asked_time(post)
                if at and at - now <= UNAPPROVED:
                    find(f"{post['id']}:waiting:{iso(at)}",
                         f"#{post['id']} is meant for {self._when(at)} and still waits for your OK.", post["id"])
            free = self._free()
            if free is not None and free < LOW_DISK:
                find(f"disk:{now.date()}", f"Only {free / 1024 ** 3:.1f} GB is free on this disk: new videos may fail.")
            buffer = getattr(self.pipeline, "buffer", None)
            days = buffer.key_age_days(now) if buffer else 0
            if days >= WARN_AFTER_DAYS:
                find(f"buffer_key:{now.date()}", f"The Buffer API key is {days} days old and Buffer keys last at most a year: make a new one in Buffer "
                                                  "(Settings, API) and save it under Platforms before TikTok uploads stop.")
            saved = self.store.get_setting("auto_backup", {}) or {}
            if saved.get("at") and (saved.get("error") or now - parse_iso(saved["at"]) > STALE_BACKUP):
                find(f"backup:{now.date()}", "The daily backup of the databases has not worked for a day: " + (saved.get("error") or "it did not run") + ".")

        verdict = "Nothing in the way." if not findings else f"{len(findings)} thing(s) could stop an upload."
        self.last = {"checked_at": iso(now), "verdict": verdict, "findings": findings}
        self._tell(findings)
        return self.last

    def _tell(self, findings):
        told = list(self.store.get_setting("lookout_told", []) or [])
        new = [f for f in findings if f["key"] not in told]
        if not new:
            return
        self.store.set_setting("lookout_told", (told + [f["key"] for f in new])[-TOLD_LIMIT:])
        for f in new:
            text, own = f["text"], f"#{f['post_id']} "
            if f["post_id"] and text.startswith(own):      # the activity list already shows the number
                text = "This video " + text[len(own):]
            self.store.log("lookout", f["post_id"], text, level="warn")
        for hook in self.hooks:
            try:
                hook(new)
            except Exception:      # telling someone must never stop the checks
                trace.note("lookout warning hook")
