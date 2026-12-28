"""Auto-schedule: keep the next videos made and booked, so the channel never runs dry. Off until the owner switches it on.

Every couple of minutes, for each brand where the owner switched it on (WhatsApp: *autoschedule on*):
  1. MAKE. When fewer than `ahead` videos are booked or on the way, the story desk is asked for the next part of the series
     (Claude Code writes it, Agent HQ draws and checks it, exactly as when the owner asks for it). One part at a time, at most
     `make_per_day` a day, so the Claude subscription is never run dry.
  2. BOOK. A part made this way that has passed Judge and Proof waits `review_minutes` (the owner gets the usual card on WhatsApp
     at once, with Approve / Reject / Change). If nobody rejected it or asked for changes by then, it is approved in the owner's
     name for the next free slot of the brand (Clock's slots and daily cap) and the owner is told when it goes up. Rejecting it
     afterwards still works until it is posted.
Optionally (WhatsApp: *autoschedule autopilot on*) it also books the videos that Autopilot makes, the same way (the same review
window, the same checks, the same Reject): Autopilot makes them, Auto-schedule gives each its time.
What it never does: approve a post it did not make, a post Judge or Proof did not pass, a post the owner asked changes for, or
anything while it is off. After two parts in a row that failed or were rejected it stops by itself and tells the owner.
Every approval is logged with the actor "Auto-schedule" and is not counted by the team as the owner's own taste (no lesson learned)."""
import threading
from datetime import timedelta

from . import timezones, trace
from .scheduler import next_slot
from .store import WORKING, iso, parse_iso

EVERY = 120                         # seconds between looks
DEFAULTS = {"on": False, "series": "", "ahead": 4, "review_minutes": 90, "make_per_day": 2, "autopilot": False}
LIMITS = {"ahead": (1, 14), "review_minutes": (10, 1440), "make_per_day": (1, 6)}
STOP_AFTER = 2                      # failed or rejected parts in a row
MIN_LEAD = timedelta(minutes=30)    # a booking is never closer than this to now
OPEN = ("new", "writing", "written", "drawing")
REQUEST = ("Make the next part of the story. Keep the characters, style and length of the last part, open with a strong first second, "
           "and end so that people want the next part. (Made automatically to keep the schedule full.)")


class AutoSchedule:
    def __init__(self, accounts, bot, apps, synchronous=False):
        self.accounts, self.bot, self.apps, self.synchronous = accounts, bot, apps, synchronous
        self._lock = threading.RLock()
        self._stop = threading.Event()

    # ---- settings and what it remembers ----
    def config(self, slug):
        raw = (self.accounts.get("autoschedule", {}) or {}).get(slug, {}) or {}
        out = {**DEFAULTS, **{k: raw[k] for k in DEFAULTS if k in raw}}
        out["on"] = out["on"] is True
        out["autopilot"] = out["autopilot"] is True
        for key, (low, high) in LIMITS.items():
            try:
                out[key] = max(low, min(high, int(out[key])))
            except (TypeError, ValueError):
                out[key] = DEFAULTS[key]
        out["series"] = str(out["series"] or "")[:60]
        return out

    def set_config(self, slug, **changes):
        with self._lock:
            everything = dict(self.accounts.get("autoschedule", {}) or {})
            everything[slug] = {**self.config(slug), **{k: v for k, v in changes.items() if k in DEFAULTS}}
            self.accounts.set("autoschedule", everything)
        return self.config(slug)

    def _state(self, slug):
        raw = (self.accounts.get("autoschedule_state", {}) or {}).get(slug, {}) or {}
        return {"seen": dict(raw.get("seen") or {}), "handled": list(raw.get("handled") or []), "made": dict(raw.get("made") or {}),
                "counted": list(raw.get("counted") or []), "bad": int(raw.get("bad") or 0), "paused": str(raw.get("paused") or "")}

    def _save(self, slug, st):
        st["handled"], st["counted"] = st["handled"][-60:], st["counted"][-60:]
        st["made"] = dict(sorted(st["made"].items())[-5:])
        with self._lock:
            everything = dict(self.accounts.get("autoschedule_state", {}) or {})
            everything[slug] = st
            self.accounts.set("autoschedule_state", everything)

    def _hq(self, slug):
        return self.apps[slug].extensions["hq"]

    def _owner_chat(self, slug):
        chats = self.accounts.chats_for(slug, "owner")
        return chats[0] if chats else ""

    def _tell(self, slug, text):
        chat = self._owner_chat(slug)
        if chat:
            self.bot.text(chat, text)         # outside WhatsApp's 24 hours it is simply not delivered: the work goes on

    def _now(self, slug):
        return self._hq(slug)["pipeline"].clock()

    # ---- switching it on and off ----
    def turn_on(self, slug):
        """Switches it on (and lifts a pause). Returns the settings, with the series filled in when none was chosen."""
        names = self.bot.story_desk.series_names() if self.bot.story_desk else []
        cfg = self.config(slug)
        if cfg["series"] not in names:
            cfg["series"] = self._newest_series(names)
        cfg = self.set_config(slug, on=True, series=cfg["series"])
        st = self._state(slug)
        st.update(paused="", bad=0)
        self._save(slug, st)
        self._hq(slug)["store"].log("chief", None, f"Auto-schedule switched on: keeps {cfg['ahead']} videos ahead of series {cfg['series'] or '(none)'}")
        return cfg

    def turn_off(self, slug):
        cfg = self.set_config(slug, on=False)
        self._hq(slug)["store"].log("chief", None, "Auto-schedule switched off")
        return cfg

    def _newest_series(self, names):
        desk = self.bot.story_desk
        best, stamp = "", -1.0
        for name in names:
            try:
                at = (desk.stories / name / "series.json").stat().st_mtime
            except OSError:
                continue
            if at > stamp:
                best, stamp = name, at
        return best

    # ---- what the owner sees ----
    def _ahead(self, slug, st):
        """Videos booked for the future, plus the ones it made that wait out their review window, plus parts being made."""
        hq, now = self._hq(slug), self._now(slug)
        count = 0
        for post in hq["store"].posts_in(("scheduled",)):
            if post["kind"] != "video":
                continue
            times = [parse_iso(d["scheduled_at"]) for d in hq["store"].deliveries_for(post["id"]) if d["status"] != "posted" and d.get("scheduled_at")]
            if times and max(times) > now:
                count += 1
        mine = self._auto_jobs()
        waiting = sum(1 for j in mine if j["state"] == "done" and j.get("post") and j["post"] not in st["handled"]
                      and (hq["store"].get_post(j["post"]) or {}).get("status") in ("ready_for_approval", *WORKING))
        making = sum(1 for j in mine if j["state"] in OPEN)
        waiting += len([p for p in self._autopilot_posts(slug, ("ready_for_approval",)) if str(p["id"]) not in map(str, st["handled"])])
        return count + waiting + making

    def status_text(self, slug):
        cfg, st = self.config(slug), self._state(slug)
        today = self._now(slug).astimezone(self._hq(slug)["pipeline"].tz()).date().isoformat()
        lines = [f"⏰ Auto-schedule is *{'ON' if cfg['on'] else 'OFF'}*."]
        if cfg["on"] or cfg["series"]:
            lines.append(f"Series: {cfg['series'] or '(none yet)'}. Keeps {cfg['ahead']} videos ahead (now {self._ahead(slug, st)}). "
                         f"A new part waits {cfg['review_minutes']} min for your Reject before it is booked. Made today: {st['made'].get(today, 0)} of {cfg['make_per_day']}.")
        lines.append("Autopilot videos: " + ("also booked here, after the same review window." if cfg["autopilot"] else "not booked here (write *autoschedule autopilot on* to include them)."))
        if st["paused"]:
            lines.append(f"⏸ Paused: {st['paused']}. Write *autoschedule on* to carry on.")
        lines.append("Write *autoschedule on* or *autoschedule off*; *autoschedule series NAME*; *autoschedule ahead 6*.")
        return "\n".join(lines)

    # ---- the timer ----
    def start(self):
        if not self.synchronous:
            threading.Thread(target=self._loop, daemon=True, name="auto-schedule").start()

    def stop(self):
        self._stop.set()

    def _loop(self):
        while not self._stop.wait(EVERY):
            try:
                self.run()
            except Exception:
                trace.note("auto-schedule")

    def run(self):
        for slug in list(self.apps):
            if not self.config(slug)["on"]:
                continue
            for step in (self._watch, self._book, self._make):
                try:
                    step(slug)
                except Exception:
                    trace.note("auto-schedule " + step.__name__)

    # ---- the parts made for it ----
    def _auto_jobs(self):
        desk = self.bot.story_desk
        return [j for j in (desk.jobs() if desk else []) if j.get("auto")]

    def _watch(self, slug):
        """Count failed parts, and stop after too many in a row."""
        st = self._state(slug)
        for job in self._auto_jobs():
            key = f"job{job['id']}"
            if key in st["counted"] or job["state"] not in ("failed", "done"):
                continue
            st["counted"].append(key)
            st["bad"] = st["bad"] + 1 if job["state"] == "failed" else 0
        self._stop_if_bad(slug, st, "two parts in a row did not work")
        self._save(slug, st)

    def _stop_if_bad(self, slug, st, why):
        if st["bad"] >= STOP_AFTER and not st["paused"]:
            st["paused"] = why
            self._hq(slug)["store"].log("chief", None, f"Auto-schedule paused: {why}", level="warn")
            self._tell(slug, f"⏸ Auto-schedule paused: {why}. Nothing more is made or booked until you write *autoschedule on*.")

    def _book(self, slug):
        hq, st, cfg = self._hq(slug), self._state(slug), self.config(slug)
        store, pipeline, now = hq["store"], hq["pipeline"], self._now(slug)
        for job in self._auto_jobs():
            pid = job.get("post")
            if job["state"] != "done" or not pid or pid in st["handled"]:
                continue
            post = store.get_post(pid)
            if post is None or post["kind"] != "video":
                st["handled"].append(pid)
                continue
            status = post["status"]
            if status == "rejected":                                   # the owner said no
                st["handled"].append(pid)
                st["bad"] += 1
                self._stop_if_bad(slug, st, "you rejected two parts in a row")
                continue
            if status in ("scheduled", "posted"):                      # the owner already decided
                st["handled"].append(pid)
                st["bad"] = 0
                continue
            if status != "ready_for_approval":
                if status in ("blocked", "failed"):                    # Judge or Proof did not pass it: it is the owner's to look at
                    st["handled"].append(pid)
                    self._tell(slug, f"⚠️ Auto-schedule did not book #{pid}: it is {status}. It is left for you.")
                continue                                               # still being redone: wait
            if post["notes"]:                                          # the owner asked for changes: theirs from here on
                st["handled"].append(pid)
                continue
            seen = parse_iso(st["seen"].setdefault(str(pid), iso(now)))
            if now - seen < timedelta(minutes=cfg["review_minutes"]):
                continue
            self._approve(slug, st, post, now)
        self._book_autopilot(slug, st, cfg, now)
        self._save(slug, st)

    def _autopilot_posts(self, slug, statuses):
        """Videos that Autopilot chose to make on its own (the post remembers it), in the given states. A video the owner asked for
        ("make a video about...", "make idea 2") is never in this list, and neither is one made before this was recorded."""
        if not self.config(slug)["autopilot"]:
            return []
        return [p for p in self._hq(slug)["store"].posts_in(statuses)
                if p["kind"] == "video" and ((p.get("edit") or {}).get("origin") or {}).get("by_timer") is True]

    def _book_autopilot(self, slug, st, cfg, now):
        """The same rules as for a story part: only what Autopilot made, only what passed the checks, after the review window, never
        what the owner asked changes for, and stop after two Rejects in a row. A video already rejected before this was switched on
        is ignored (it was never seen waiting)."""
        for post in self._autopilot_posts(slug, ("rejected",)):
            pid = post["id"]
            if str(pid) in st["seen"] and pid not in st["handled"]:
                st["handled"].append(pid)
                st["bad"] += 1
                self._stop_if_bad(slug, st, "you rejected two videos in a row")
        for post in self._autopilot_posts(slug, ("ready_for_approval",)):
            pid = post["id"]
            if pid in st["handled"] or st["paused"]:
                continue
            if post["notes"]:
                st["handled"].append(pid)
                continue
            seen = parse_iso(st["seen"].setdefault(str(pid), iso(now)))
            if now - seen < timedelta(minutes=cfg["review_minutes"]):
                continue
            self._approve(slug, st, post, now)

    def _approve(self, slug, st, post, now):
        hq = self._hq(slug)
        store, pipeline = hq["store"], hq["pipeline"]
        pid = post["id"]
        taken = [t for p in post["platforms"] for t in store.platform_times(p)]
        try:
            slot = next_slot(now + MIN_LEAD, taken, pipeline.slots(), pipeline.brand["daily_cap"], tz=pipeline.tz())
            with self.bot._lock:
                pipeline.set_publish_at(pid, slot)
                pipeline.approve(pid)
        except Exception as exc:
            st["handled"].append(pid)
            store.log("clock", pid, f"Auto-schedule could not book it: {str(exc)[:160]}", level="warn")
            self._tell(slug, f"⚠️ Auto-schedule could not book #{pid} ({str(exc)[:120]}). It waits for you.")
            return
        st["handled"].append(pid)
        st["bad"] = 0
        store.log("judge", pid, f"Approved by Auto-schedule (switched on by the owner); booked for {slot.astimezone(pipeline.tz()):%Y-%m-%d %H:%M}",
                  actor="Auto-schedule")
        when = timezones.short_label(pipeline.zone_name())
        self._tell(slug, f"⏰ Auto-schedule booked #{pid} \"{post['title'][:70]}\" for {slot.astimezone(pipeline.tz()):%a %d %b, %I:%M %p} ({when} time) "
                         f"on {' and '.join('YouTube' if p == 'youtube' else p.title() for p in post['platforms'])}. "
                         f"It already passed the checks. Write *reject {pid}* to cancel it.")

    def _make(self, slug):
        cfg, st = self.config(slug), self._state(slug)
        desk = self.bot.story_desk
        if st["paused"] or desk is None or desk.runner is None or getattr(desk.runner, "ready", lambda: "")():
            return
        if any(j["state"] in OPEN for j in desk.jobs()):               # one part at a time, whoever asked for it
            return
        pipeline = self._hq(slug)["pipeline"]
        today = self._now(slug).astimezone(pipeline.tz()).date().isoformat()
        if st["made"].get(today, 0) >= cfg["make_per_day"] or self._ahead(slug, st) >= cfg["ahead"]:
            return
        if cfg["series"] not in desk.series_names():
            return
        chat = self._owner_chat(slug)
        if not chat:
            return
        st["made"][today] = st["made"].get(today, 0) + 1
        self._save(slug, st)
        desk._queue(chat, REQUEST, cfg["series"], auto=True)
        self._hq(slug)["store"].log("chief", None, f"Auto-schedule asked for the next part of {cfg['series']}")
