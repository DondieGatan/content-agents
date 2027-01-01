"""Watch: keeps an eye on the channels themselves, not just on single videos.

Once a day it writes down the channel numbers (YouTube: subscribers, total views, videos; TikTok: followers, likes, videos),
compares them with a week ago and, when a channel is losing people or its recent videos get far fewer views than the earlier ones,
it tells the owner (Windows toast and WhatsApp) with the likely reason and writes a short "growth focus" that every writer reads
(through Learner.guidance). It only reads: YouTube through the readonly permission already granted, TikTok through the public
profile page (the Login Kit scope for follower counts is not granted). It never posts, edits or deletes anything.
"""
import json
import re
import statistics
from datetime import timedelta

import requests

from . import trace
from .store import iso, parse_iso

KEEP = 200                                     # snapshots kept (about six months of days)
WEEK = timedelta(days=7)
TREND = 8                                      # videos compared: the latest ones against the same number before them
DROP_VIEWS = 0.5                               # recent videos get under half the views of the ones before
PART = re.compile(r"\bpart\s+(\d+)\b", re.I)
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
TT_STATS = re.compile(r'"statsV2":\{([^}]*)\}')
YT_CHANNELS = "https://www.googleapis.com/youtube/v3/channels"


def _num(blob, name):
    m = re.search(r'"%s":"?(\d+)"?' % name, blob)
    return int(m.group(1)) if m else None


class ChannelWatch:
    def __init__(self, store, clock, brand=None, youtube=None, http=requests, learner=None):
        self.store, self.clock, self.brand, self.youtube, self.http, self.learner = store, clock, brand or {}, youtube, http or requests, learner
        self.hooks = []                         # more ways to tell the owner: each gets (findings, title)
        self.notify = None                      # the Windows toast: (title, text)

    # ---- reading the channels ---------------------------------------------------------------------------------------------
    def read_youtube(self):
        if self.youtube is None or not self.store.get_connection("youtube") or not self.youtube.configured:
            return None
        r = self.http.get(YT_CHANNELS, params={"part": "statistics", "mine": "true"},
                          headers={"Authorization": f"Bearer {self.youtube._token()}"}, timeout=20)
        if r.status_code != 200:
            raise RuntimeError(f"YouTube answered {r.status_code}")
        items = r.json().get("items") or []
        if not items:
            return None
        s = items[0].get("statistics") or {}
        return {"subs": int(s.get("subscriberCount", 0) or 0), "views": int(s.get("viewCount", 0) or 0), "videos": int(s.get("videoCount", 0) or 0)}

    def read_tiktok(self):
        handle = str(self.brand.get("handle") or "").lstrip("@")
        if not re.fullmatch(r"[A-Za-z0-9_.]{2,40}", handle):
            return None
        r = self.http.get(f"https://www.tiktok.com/@{handle}", headers={"User-Agent": UA}, timeout=25)
        if r.status_code != 200:
            raise RuntimeError(f"TikTok answered {r.status_code}")
        m = TT_STATS.search(r.text)
        if not m:
            raise RuntimeError("TikTok's profile page did not show the numbers")
        blob = m.group(1)
        out = {"followers": _num(blob, "followerCount"), "likes": _num(blob, "heartCount"), "videos": _num(blob, "videoCount")}
        if out["followers"] is None:
            raise RuntimeError("TikTok's profile page did not show the followers")
        return out

    # ---- history ----------------------------------------------------------------------------------------------------------
    def history(self):
        data = self.store.get_setting("channel_watch", []) or []
        return data if isinstance(data, list) else []

    def snapshot(self, now=None):
        """Read both channels now and keep the numbers. A channel that cannot be read is skipped (and counted), never guessed."""
        now = now or self.clock()
        snap = {"at": iso(now)}
        problems = self.store.get_setting("channel_watch_misses", {}) or {}
        for key, reader in (("youtube", self.read_youtube), ("tiktok", self.read_tiktok)):
            try:
                got = reader()
            except Exception as exc:
                problems[key] = int(problems.get(key, 0)) + 1
                trace.note(f"channel watch {key}: {str(exc)[:80]}")
                continue
            if got:
                snap[key] = got
                problems[key] = 0
        self.store.set_setting("channel_watch_misses", problems)
        hist = self.history()
        if len(snap) > 1:
            hist.append(snap)
            self.store.set_setting("channel_watch", hist[-KEEP:])
        return snap

    @staticmethod
    def _before(hist, now, age):
        """The newest snapshot that is at least `age` old, else the oldest one there is (if it is over a day old)."""
        old = [h for h in hist if now - parse_iso(h["at"]) >= age]
        if old:
            return old[-1]
        if hist and now - parse_iso(hist[0]["at"]) >= timedelta(days=1):
            return hist[0]
        return None

    # ---- judging ----------------------------------------------------------------------------------------------------------
    def video_trend(self):
        """Median views of the latest judged videos against the ones before them: (recent, earlier) or None."""
        rows = [r for r in (self.learner.performance(500) if self.learner else []) if r["posted_at"]]
        rows.sort(key=lambda r: r["posted_at"])
        cutoff = self.clock() - timedelta(days=1)
        rows = [r for r in rows if parse_iso(r["posted_at"]) <= cutoff]     # a video under a day old has not had its views yet
        if len(rows) < 8:
            return None
        recent, earlier = rows[-TREND:], rows[-2 * TREND:-TREND]
        if len(earlier) < 4:
            return None
        return statistics.median(r["views"] for r in recent), statistics.median(r["views"] for r in earlier)

    def part_pattern(self):
        """Do later parts of a chain get far fewer views than the first two? Returns (early avg, late avg) or None."""
        early, late = [], []
        for r in (self.learner.performance(500) if self.learner else []):
            m = PART.search(r.get("title") or "")
            (late if m and int(m.group(1)) >= 3 else early if m or "everyone goes to bed" in (r.get("title") or "") else []).append(r["views"])
        if len(early) >= 2 and len(late) >= 4:
            return sum(early) / len(early), sum(late) / len(late)
        return None

    def findings(self, now=None):
        """What is going wrong, in plain sentences (an empty list when the channels are healthy or there is not enough history)."""
        now = now or self.clock()
        hist = self.history()
        out = []
        if not hist:
            return out
        last = hist[-1]
        for key, label, people in (("youtube", "YouTube", "subs"), ("tiktok", "TikTok", "followers")):
            if key not in last:
                continue
            noun = "subscribers" if key == "youtube" else "followers"
            prev = self._before([h for h in hist[:-1] if key in h], now, WEEK)
            if prev and key in prev:
                lost = prev[key][people] - last[key][people]
                if lost > 0:
                    out.append({"platform": key, "kind": "people", "key": f"{key}:people:{last[key][people]}", "text": f"{label} lost {lost} {noun} in {self._days(prev, now)} "
                                f"({prev[key][people]} to {last[key][people]})."})
            if key == "youtube" and prev:
                gap = max((parse_iso(last["at"]) - parse_iso(prev["at"])).days, 1)
                gain = (last[key]["views"] - prev[key]["views"]) / gap
                older = self._before([h for h in hist if key in h and parse_iso(h["at"]) < parse_iso(prev["at"])], parse_iso(prev["at"]), WEEK)
                if older:
                    ogap = max((parse_iso(prev["at"]) - parse_iso(older["at"])).days, 1)
                    ogain = (prev[key]["views"] - older[key]["views"]) / ogap
                    if ogain >= 20 and gain <= ogain * DROP_VIEWS:
                        out.append({"platform": key, "kind": "views", "key": f"{key}:views", "text": f"{label} gets {gain:.0f} views a day now, down from {ogain:.0f}."})
        trend = self.video_trend()
        if trend and trend[1] >= 30 and trend[0] <= trend[1] * DROP_VIEWS:
            out.append({"platform": "youtube", "kind": "videos", "key": "youtube:videos", "text": f"The last {TREND} videos got {trend[0]:.0f} views each (middle value); "
                        f"the {TREND} before got {trend[1]:.0f}."})
        misses = self.store.get_setting("channel_watch_misses", {}) or {}
        for key, n in misses.items():
            if n >= 3:
                out.append({"platform": key, "kind": "blind", "key": f"{key}:blind", "text": f"Agent HQ could not read the {key} numbers for {n} days in a row."})
        return out

    @staticmethod
    def _days(prev, now):
        d = max((now - parse_iso(prev["at"])).days, 1)
        return "a day" if d == 1 else f"{d} days"

    def focus(self):
        """A short plan the writers read, from what the numbers show. Plain rules, no guessing at causes the data does not show."""
        notes = []
        pattern = self.part_pattern()
        if pattern and pattern[1] < pattern[0] * 0.5:
            notes.append(f"Long chains lose viewers (parts 1-2 average {pattern[0]:.0f} views, part 3 onwards {pattern[1]:.0f}): "
                         "make each video understandable alone and start fresh stories more often.")
        if self.learner:
            top = [r for r in self.learner.performance(3) if r["views"] > 0 and r.get("title")]
            if top:
                notes.append("Titles that pulled views: " + "; ".join(f'"{r["title"][:60]}"' for r in top) + ". Plain, concrete hooks beat abstract ones.")
        text = " ".join(notes)[:420]
        self.store.set_setting("growth_focus", text)
        if self.learner:
            self.learner.refresh()
        return text

    # ---- the daily job ----------------------------------------------------------------------------------------------------
    def maybe_run(self, now=None):
        """Once a day: read the channels, judge them, tell the owner once per problem. Returns the findings or None when not due."""
        now = now or self.clock()
        last = self.store.get_setting("channel_watch_last", "")
        if last and now - parse_iso(last) < timedelta(hours=24):
            return None
        self.store.set_setting("channel_watch_last", iso(now))
        self.snapshot(now)
        self.focus()
        found = self.findings(now)
        told = set(self.store.get_setting("channel_watch_told", []) or [])
        fresh = [f for f in found if f["key"] not in told]
        if fresh:
            self.store.set_setting("channel_watch_told", [f["key"] for f in found][-30:])
            for f in fresh:
                self.store.log("chief", None, "Channel watch: " + f["text"], level="warn")
            title = "📉 Channel watch:"
            if self.notify:
                try:
                    self.notify("Agent HQ: a channel is losing ground", " ".join(f["text"] for f in fresh[:2]))
                except Exception:
                    trace.note("channel watch toast")
            for hook in self.hooks:
                try:
                    hook(fresh, title)
                except Exception:
                    trace.note("channel watch hook")
        elif not found:
            self.store.set_setting("channel_watch_told", [])
        return found

    def report(self):
        """For the dashboard and the WhatsApp brain: the latest numbers, the change over a week and what is wrong."""
        hist, now = self.history(), self.clock()
        last = hist[-1] if hist else {}
        week = self._before(hist[:-1], now, WEEK) if len(hist) > 1 else None
        return {"latest": last, "week_ago": week, "problems": [f["text"] for f in self.findings(now)],
                "focus": self.store.get_setting("growth_focus", "") or ""}


def summary_text(report) -> str:
    """The report as a short chat message."""
    last, week = report["latest"], report["week_ago"] or {}
    if not last:
        return "No channel numbers yet: they are read once a day."
    lines = []
    for key, label, people, noun in (("youtube", "YouTube", "subs", "subscribers"), ("tiktok", "TikTok", "followers", "followers")):
        if key in last:
            now, then = last[key], (week.get(key) or {})
            delta = f" ({now[people] - then[people]:+d} this week)" if then else ""
            views = f", {now['views']} views" if "views" in now else f", {now['likes']} likes"
            lines.append(f"{label}: {now[people]} {noun}{delta}{views}")
    lines += ["⚠️ " + p for p in report["problems"]] or ["No channel is losing ground."]
    return "\n".join(lines)
