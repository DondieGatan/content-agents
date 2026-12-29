"""The prompt box in the dashboard: write what you want in plain words and Agent HQ does it, exactly as on WhatsApp.

It is the same command engine as WhatsApp (app/wa_brain.py understands, app/whatsapp.py does), so everything WhatsApp can do works
here: make a video, approve, schedule, results, ideas, autopilot, the story desk, asking Claude to change Agent HQ. Replies land in the
person's inbox (the page polls it). Nothing here is a second, looser way in. The guardrails:

  1. SIGNED IN, WITH THEIR OWN ROLE: every action is checked against the role of the signed-in person in that brand (viewer < approver <
     editor < owner), by the same checks as WhatsApp. A viewer cannot approve however they phrase it.
  2. NOTHING GOES PUBLIC ON A TYPED SENTENCE ALONE: approve, upload, book a time, split and retry first ask "Do this?" with Yes / No
     buttons that say exactly what will happen. Only the Yes (which expires after 5 minutes and works once) does it.
  3. ADMIN-ONLY AND LONG WORK STAYS HOME: asking Claude to change Agent HQ, writing a story part and Auto-schedule are available only
     on the computer that runs Agent HQ (never through the public address, even for the admin), and only to the admin.
  4. LIMITS: at most 30 prompts per person in 10 minutes, 1000 characters each, and 6 video, idea or meeting requests per person a day.
  5. NO SECRETS: text that looks like a key, token or password is refused and never saved or echoed.
  6. AUDIT: every prompt that acts or asks to act is logged with the person's e-mail and the action (not the secrets, not the whole text).
  7. THE MODEL ONLY CHOOSES FROM A FIXED LIST: wa_brain checks what the AI answers against the known actions; it can never start a
     story, Auto-schedule or a change to Agent HQ by guessing (only the exact words can), and it never gets to run code.
  8. OFF SWITCH: WEB_PROMPT=off in .env turns the whole prompt box off.
Anything outside what Agent HQ can do is answered with what it can do; the admin on this computer can pass it on to Claude, who reads the
code and asks before changing anything."""
import os
import re
import threading
import time

from . import trace, wa_brain
from .security import Throttle
from .whatsapp import WEB

MAX_CHARS = 1000
PROMPTS_PER_WINDOW, WINDOW_SECONDS = 30, 600
DAILY = {"make_video": 6, "make_idea": 6, "meeting": 6}        # per person per day: each one keeps the computer busy
CONFIRM = ("approve", "upload", "publish_at", "split", "retry", "comment_reply")  # anything that can put a video on a public channel (or tries again to)
HOME_ONLY = ("system", "story")                                   # Claude changing Agent HQ, and writing story parts
ADMIN_ONLY = ("system", "story", "autoschedule")
PENDING_SECONDS = 300
SECRET = re.compile(
    r"(?i)(?:\bsk-[A-Za-z0-9_-]{16,}|\bAIza[0-9A-Za-z_-]{20,}|\bEAA[A-Za-z0-9]{20,}|\bgh[pousr]_[A-Za-z0-9]{20,}|\bxox[abp]-[A-Za-z0-9-]{10,}"
    r"|\bAKIA[0-9A-Z]{12,}|\bya29\.[A-Za-z0-9_-]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY"
    r"|\b(?:password|passcode|passwd|api[ _-]?key|secret|token)\b\s*(?:is|=|:)\s*\S{6,}"
    r"|(?<![A-Za-z0-9/+_=-])[A-Za-z0-9+/_=-]{40,}(?![A-Za-z0-9/+_=-]))")


def looks_secret(text):
    return bool(SECRET.search(str(text or "")))


def enabled():
    return os.environ.get("WEB_PROMPT", "").strip().lower() not in ("off", "0", "false", "no")


class WebPrompt:
    def __init__(self, bot, accounts, apps, clock=time.time):
        self.bot, self.accounts, self.apps, self.clock = bot, accounts, apps, clock
        self.throttle = Throttle(PROMPTS_PER_WINDOW, WINDOW_SECONDS, clock=clock)
        self._lock = threading.Lock()

    # ---- the inbox the page reads ----
    @staticmethod
    def chat_id(user_id):
        return f"{WEB}{int(user_id)}"

    def inbox(self, user_id, after=0):
        mine = (self.accounts.get("web_inbox", {}) or {}).get(self.chat_id(user_id), [])
        return [m for m in mine if m["id"] > int(after or 0)]

    def _you(self, wa_id, text):
        """What the person wrote, as the page shows it (kept in the same inbox, so the conversation reads in order)."""
        self.bot._web_put({"to": wa_id, "type": "text", "text": {"body": text}})
        with self.bot._web_lock:
            inbox = dict(self.accounts.get("web_inbox", {}) or {})
            inbox[wa_id][-1]["who"] = "you"
            self.accounts.set("web_inbox", inbox)

    def _say(self, wa_id, text):
        self.bot.text(wa_id, text)

    # ---- one prompt ----
    def say(self, user, text, local):
        """`user` is the signed-in account (a dict with id, email, admin); `local` is True only for a request from this computer."""
        wa_id = self.chat_id(user["id"])
        if not enabled():
            return self._say(wa_id, "The prompt box is switched off on this Agent HQ (WEB_PROMPT=off).")
        text = " ".join(str(text or "").split())
        if not text:
            return None
        if looks_secret(text):                                         # guardrail 5: never saved, never echoed
            return self._say(wa_id, "🔒 That looks like a key, token or password, so I did not read or keep it. Never paste secrets here: "
                                    "keys go in the Account or Platforms screens (or .env on the host PC).")
        if len(text) > MAX_CHARS:                                      # guardrail 4
            return self._say(wa_id, f"That is too long (the limit is {MAX_CHARS} characters). Say it shorter.")
        if self.throttle.blocked(wa_id):
            return self._say(wa_id, "That is a lot of requests in a short time. Wait a few minutes and try again.")
        self.throttle.fail(wa_id)                                      # counts every prompt (Throttle counts what it is told to)
        self._you(wa_id, text)
        bot = self.bot
        if wa_id in bot.waiting_note:                                  # "Change" asked what should change: this is the note
            slug, pid = bot.waiting_note.pop(wa_id)
            return bot._act(wa_id, user["id"], "revise", slug, pid, note=text)
        bot._command(wa_id, user["id"], text, guard=lambda act, ws: self._guard(user, wa_id, act, ws, local))

    # ---- the guardrails that look at what it understood ----
    def _guard(self, user, wa_id, act, ws, local):
        do = act.get("do")
        if do in ADMIN_ONLY and not user.get("admin"):
            self._say(wa_id, "Only the admin can do that.")
            return True
        if do in HOME_ONLY and not local:                              # guardrail 3
            self._say(wa_id, "That changes Agent HQ itself or starts long work, so it is only available on the computer that runs Agent HQ "
                             "(or by writing it on WhatsApp). Nothing was changed.")
            self._audit(user, ws, act, "refused (not on the host computer)")
            return True
        if do == "autoschedule" and act.get("mode") in ("on", "series", "ahead", "autopilot", "review") and not local:
            self._say(wa_id, "Auto-schedule can be switched on or changed only on the computer that runs Agent HQ (or on WhatsApp). Nothing was changed.")
            self._audit(user, ws, act, "refused (not on the host computer)")
            return True
        cap = DAILY.get(do)
        if cap and not self._within_daily(wa_id, do, cap):             # guardrail 4
            self._say(wa_id, f"That is the limit for today ({cap} requests of this kind). Try again tomorrow.")
            return True
        if do == "best_times" and act.get("mode") in ("apply", "reset", "auto_on", "auto_off"):
            self._ask_to_confirm(user, wa_id, act, ws)                 # changes when videos go up: asks first, like approving
            return True
        if do in CONFIRM:                                              # guardrail 2
            self._ask_to_confirm(user, wa_id, act, ws)
            return True
        if do in ("make_video", "make_idea", "meeting", "reject", "change", "autopilot", "workspace", "autoschedule", "system", "story"):
            self._audit(user, ws, act, "asked")
        return False

    def _within_daily(self, wa_id, do, cap):
        day = time.strftime("%Y-%m-%d", time.gmtime(self.clock()))
        with self._lock:
            counts = dict(self.accounts.get("web_counts", {}) or {})
            if counts.get("day") != day:
                counts = {"day": day}
            key = f"{wa_id}|{do}"
            if counts.get(key, 0) >= cap:
                return False
            counts[key] = counts.get(key, 0) + 1
            self.accounts.set("web_counts", counts)
        return True

    def _describe(self, act, ws):
        post = f"#{act['post']}" if act.get("post") else "the video you were last shown"
        when = ""
        if act.get("hour") is not None:
            when = f" at {int(act['hour']) % 12 or 12}:{int(act.get('minute') or 0):02d} {'PM' if act['hour'] >= 12 else 'AM'}"
            if act.get("day"):
                when = f" {act['day']}" + when
            if act.get("date"):
                d = act["date"]
                when = (f" on {d['day']}/{d['month']}" if "month" in d else " on a weekday") + when
        what = {"approve": f"APPROVE {post}: it gets the next free slot (or goes up now, as your settings say)",
                "upload": f"UPLOAD {post} now to " + (act.get("platform") or "all its platforms"),
                "publish_at": f"APPROVE {post} and book it{when}",
                "split": f"UPLOAD {post} to YouTube now and book TikTok{when}",
                "retry": f"TRY {post} AGAIN",
                "comment_reply": f"POST A PUBLIC REPLY to comment {act.get('n')} on YouTube" + (f' saying: "{act["text"][:120]}"' if act.get("text") else " (its draft)"),
                "best_times": {"apply": "CHANGE THE POSTING SLOTS to the ones the channel's own results suggest",
                               "reset": "PUT THE POSTING SLOTS BACK to the brand file's",
                               "auto_on": "LET AGENT HQ RE-PICK THE POSTING SLOTS BY ITSELF (weekly, with enough data)",
                               "auto_off": "STOP re-picking the posting slots by itself"}.get(act.get("mode"), "")}[act["do"]]
        return f"{what} in {ws['name']}?"

    def _ask_to_confirm(self, user, wa_id, act, ws):
        with self._lock:
            pending = dict(self.accounts.get("web_pending", {}) or {})
            pending[wa_id] = {"act": act, "at": self.clock(), "slug": ws["slug"]}
            self.accounts.set("web_pending", pending)
        self.bot.buttons(wa_id, "🔐 " + self._describe(act, ws) + "\nNothing happens until you press Yes.",
                         [("wp|yes", "Yes, do it"), ("wp|no", "No, leave it")])

    def _audit(self, user, ws, act, what):
        try:
            hq = self.apps[ws["slug"]].extensions["hq"]
            hq["store"].log("chief", act.get("post"), f"Dashboard prompt: {act.get('do')} {what}"[:200], actor=user.get("email", ""))
        except Exception:
            trace.note("web prompt audit")

    # ---- a tap on a button or a list row ----
    def tap(self, user, data, local):
        wa_id, bot = self.chat_id(user["id"]), self.bot
        if not enabled():
            return self._say(wa_id, "The prompt box is switched off on this Agent HQ (WEB_PROMPT=off).")
        data = str(data or "")[:300]
        if data in ("wp|yes", "wp|no"):
            with self._lock:
                pending = dict(self.accounts.get("web_pending", {}) or {})
                job = pending.pop(wa_id, None)
                self.accounts.set("web_pending", pending)
            if data == "wp|no":
                return self._say(wa_id, "OK, I left it as it is.")
            if not job or self.clock() - job["at"] > PENDING_SECONDS:
                return self._say(wa_id, "That question has expired, so nothing was done. Ask again.")
            ws = next((w for w in bot.accounts.my_workspaces(user["id"]) if w["slug"] == job["slug"]), None)
            if ws is None:
                return self._say(wa_id, "You no longer have access to that brand.")
            act = dict(job["act"], sure=True)
            self._audit(user, ws, act, "confirmed")
            return getattr(bot, "_do_" + act["do"])(wa_id, user["id"], ws, act)
        if data.startswith("dv|") and not local:                       # asking Claude to change Agent HQ stays on the host computer
            return self._say(wa_id, "That is only available on the computer that runs Agent HQ. Nothing was changed.")
        return bot._button(wa_id, user["id"], data)
