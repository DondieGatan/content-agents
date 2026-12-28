"""Timing: which posting times actually work for this channel, read from its own results, and (only if the owner asks) used.

Every video that has had two days on YouTube has its views stored (Learner.check_performance). Each is compared with the channel's usual
(the median), grouped by the hour of the day it went up in the brand's time zone, and the hours whose videos beat the usual are ranked.
Honest about its size: with under 10 videos it says there is too little to tell, under 20 it calls the answer low confidence, and an hour
needs at least 3 videos to count. It looks at views only, not at what the video was about (a good part of a series will lift its hour).

  * *best times* (WhatsApp, anyone) shows the ranking and what it would change.
  * *best times apply* (owner, after "Do this?") books the suggested slots from then on: videos already booked keep their time.
  * *best times reset* goes back to the slots in the brand file.
  * *best times auto on* (owner) lets it re-pick by itself, at most once a week and only at "enough data" confidence.
The slots live in the setting `slots_override`; the brand file is never edited."""
import re
from datetime import timedelta
from statistics import median

from .store import iso, parse_iso

MIN_AGE = timedelta(days=2)       # a video's views have settled enough to compare
MIN_BUCKET = 3                    # videos an hour needs before it counts
TOO_FEW, ENOUGH = 10, 20
GAIN = 1.25                       # the suggested hours must beat the current ones by this much to be worth a change
EVERY = timedelta(days=7)
MAX_SLOTS = 4
SLOT = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


class Timing:
    def __init__(self, store, pipeline, learner, clock, tell=None):
        self.store, self.pipeline, self.learner, self.clock = store, pipeline, learner, clock
        self.tell = tell or (lambda text: None)

    # ---- the analysis ----
    def analyse(self, now=None) -> dict:
        now = now or self.clock()
        tz = self.pipeline.tz()
        rows = [r for r in self.learner.performance(500)
                if r.get("platform") == "youtube" and r.get("posted_at") and now - parse_iso(r["posted_at"]) >= MIN_AGE]
        current = self.pipeline.slots()
        out = {"total": len(rows), "usual": 0, "hours": [], "current": current, "suggested": current, "changes": False,
               "confidence": "too few" if len(rows) < TOO_FEW else "low" if len(rows) < ENOUGH else "enough data"}
        if not rows:
            return out
        usual = max(median(r["views"] for r in rows), 1)
        out["usual"] = int(usual)
        buckets = {}
        for r in rows:
            local = parse_iso(r["posted_at"]).astimezone(tz)
            hour = (local.hour + (1 if local.minute >= 30 else 0)) % 24
            buckets.setdefault(hour, []).append(r["views"] / usual)
        out["hours"] = sorted(({"hour": h, "label": f"{h:02d}:00", "videos": len(v), "x_usual": round(median(v), 2)}
                               for h, v in buckets.items() if len(v) >= MIN_BUCKET), key=lambda b: -b["x_usual"])
        if out["confidence"] == "too few" or not out["hours"]:
            return out
        top = out["hours"][:len(current)]
        minutes = {int(s[:2]): s[3:] for s in current}                       # keep the brand's own minutes (12:15 stays 12:15)
        suggested = sorted({f"{b['hour']:02d}:{minutes.get(b['hour'], '00')}" for b in top})
        ratio = {b["hour"]: b["x_usual"] for b in out["hours"]}
        now_scores = [ratio[int(s[:2])] for s in current if int(s[:2]) in ratio]
        new_scores = [b["x_usual"] for b in top]
        if suggested != sorted(current) and new_scores and (not now_scores or median(new_scores) >= GAIN * median(now_scores)):
            out["suggested"], out["changes"] = suggested, True
        return out

    def text(self, now=None) -> str:
        a = self.analyse(now)
        zone = self.pipeline.zone_name()
        auto = "on" if self.store.get_setting("auto_times", False) is True else "off"
        if not a["total"]:
            return "🕒 No video has had two days on YouTube yet, so there is nothing to learn the best times from. Current slots: " + ", ".join(a["current"]) + "."
        lines = [f"🕒 Best posting times, from {a['total']} videos ({a['confidence']}; usual views {a['usual']}; hours in {zone})."]
        if a["hours"]:
            lines += [f"• {b['label']}: {b['x_usual']}x usual, {b['videos']} videos" for b in a["hours"][:5]]
        else:
            lines.append("No hour has 3 videos yet, so none can be ranked.")
        lines.append("Now posting at: " + ", ".join(a["current"]) + (" (changed by Agent HQ)." if self.store.get_setting("slots_override") else "."))
        if a["confidence"] == "too few":
            lines.append("Under 10 videos is too few to tell: keep the current slots.")
        elif a["changes"]:
            lines.append("Suggested: " + ", ".join(a["suggested"]) + ". Write *best times apply* to use them from now on (videos already booked keep their time).")
        else:
            lines.append("The current slots are as good as any hour that has enough videos to judge. No change suggested.")
        lines.append(f"Views only, and a small sample: a strong part of a series lifts its hour. Auto re-pick is {auto} (*best times auto on*).")
        return "\n".join(lines)

    # ---- using it ----
    @staticmethod
    def valid(slots) -> list:
        slots = sorted({str(s) for s in slots or [] if SLOT.match(str(s))})
        return slots[:MAX_SLOTS]

    def apply(self, slots=None, who="the owner") -> list:
        chosen = self.valid(slots if slots is not None else self.analyse()["suggested"])
        if not chosen:
            raise ValueError("There are no valid slots to use.")
        self.store.set_setting("slots_override", chosen)
        self.store.set_setting("slots_applied_at", iso(self.clock()))
        self.store.log("clock", None, f"Posting slots changed to {', '.join(chosen)} by {who} (from the channel's own results)", actor=who)
        return chosen

    def reset(self, who="the owner"):
        self.store.set_setting("slots_override", None)
        self.store.log("clock", None, "Posting slots went back to the brand file's slots", actor=who)

    def set_auto(self, on: bool):
        self.store.set_setting("auto_times", bool(on))

    def maybe_auto(self, now=None):
        """Weekly, only when the owner switched it on, only with enough data, only when it is clearly better."""
        if self.store.get_setting("auto_times", False) is not True:
            return None
        now = now or self.clock()
        last = self.store.get_setting("slots_applied_at", "")
        if last and now - parse_iso(last) < EVERY:
            return None
        a = self.analyse(now)
        if a["confidence"] != "enough data" or not a["changes"]:
            return None
        chosen = self.apply(a["suggested"], who="Auto re-pick")
        self.tell(f"🕒 Auto re-pick changed the posting slots to {', '.join(chosen)} (they beat {', '.join(a['current'])} on your own views). "
                  f"Videos already booked keep their time. Write *best times reset* to go back.")
        return chosen
