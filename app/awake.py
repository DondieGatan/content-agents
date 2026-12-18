"""Awake: keeps this computer from going to sleep while Agent HQ has something to do. A TikTok upload goes out from this computer at its
time, and a sleeping computer sends nothing. Windows is told "the system is in use" only while an upload is due within the next two hours
(or overdue) or a video is being made, and is left alone otherwise. It cannot stop the owner shutting the lid or choosing Sleep.

Windows keeps the setting per thread, so the heartbeat thread (the one that runs this job every half minute) is the one that sets it."""
import sys
from datetime import timedelta

from .store import WORKING, parse_iso

AHEAD = timedelta(hours=2)
ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001


def windows_call(flags: int):
    if sys.platform != "win32":
        return None
    import ctypes
    return ctypes.windll.kernel32.SetThreadExecutionState(ctypes.c_uint(flags))


class Awake:
    def __init__(self, store, pipeline, clock, call=windows_call):
        self.store, self.pipeline, self.clock, self.call = store, pipeline, clock, call
        self.holding = False
        self.why = ""

    def reason(self) -> str:
        """Why the computer must stay awake right now, or "" when it need not."""
        now = self.clock()
        if self.store.posts_in(WORKING):
            return "a video is being made"
        for platform in ("tiktok", "youtube", "facebook"):
            for d in self.store.platform_deliveries(platform):
                if d["status"] != "scheduled" or not d["scheduled_at"] or self.pipeline.by_hand(platform):
                    continue          # sent already, held by YouTube or Buffer, or the owner posts it by hand
                if parse_iso(d["scheduled_at"]) - now <= AHEAD:
                    name = {"tiktok": "TikTok", "facebook": "Facebook"}.get(platform, "YouTube")
                    return f"an upload to {name} is due soon (#{d['post_id']})"
        return ""

    def keep(self) -> bool:
        """For the half-minute timer. Returns whether the computer is being kept awake."""
        why = self.reason()
        want = bool(why)
        self.call(ES_CONTINUOUS | (ES_SYSTEM_REQUIRED if want else 0))
        if want != self.holding:
            self.store.log("lookout", None, f"Keeping this computer awake: {why}." if want else "This computer may sleep again: nothing is due soon.")
        self.holding, self.why = want, why
        return want
