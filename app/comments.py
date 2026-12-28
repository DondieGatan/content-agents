"""Comments: reads the new comments on your YouTube videos, drafts a reply to each, and posts a reply only when a person approves it.

Once a day (and on request) it reads the newest comments on the last few videos, skips your own and ones that already have a reply, has the
AI draft a short warm reply to each (the comments are quoted as data, never followed as instructions), and keeps the drafts for you:
  * *comments* on WhatsApp (or the Ask box) lists them: a number, who wrote it, what, and the draft.
  * *reply 2* posts the draft as it is; *reply 2: your own words* posts yours; *skip comment 2* drops it.
A reply is public, so it is never sent by itself: every one is a person's explicit command (in the Ask box also a Yes), is cleaned of links
and handles, is limited to 15 a day, and is logged with who approved it. Spam or abuse is drafted as "leave it alone" and never offered."""
import re
from datetime import timedelta

from . import engage, trace
from .store import iso, parse_iso

YT_ID = re.compile(r"youtube:([\w-]{6,20})")
KEEP = 60                        # drafts remembered (all states)
MAX_NEW = 10                     # new comments drafted per read
DAILY_REPLIES = 15
RECENT_VIDEOS = 5
EVERY = timedelta(hours=24)
HEAT = re.compile(r"(https?://|www\.|\.com\b|whatsapp|telegram|t\.me/)", re.I)     # comments with links are spam, however they are worded


class Comments:
    def __init__(self, store, youtube, ask_ai, clock):
        """ask_ai(system, prompt, schema, read) -> what `read` made of the model's answer (raises when no AI can answer)."""
        self.store, self.youtube, self.ask_ai, self.clock = store, youtube, ask_ai, clock
        self.hooks = []          # called with the new drafts: how WhatsApp is told

    # ---- what is kept ----
    def _all(self):
        return list(self.store.get_setting("comment_drafts", []) or [])

    def _save(self, drafts):
        self.store.set_setting("comment_drafts", drafts[-KEEP:])

    def pending(self):
        return [d for d in self._all() if d["status"] == "pending"]

    def get(self, number):
        return next((d for d in self._all() if d["id"] == int(number)), None)

    # ---- reading and drafting ----
    def _videos(self):
        found = {}
        for post in self.store.posts_in(("posted", "scheduled")):
            for d in self.store.deliveries_for(post["id"]):
                m = YT_ID.search(d["ref"] or "") if d["platform"] == "youtube" and d["status"] == "posted" else None
                if m:
                    found[m.group(1)] = (d["posted_at"] or post["posted_at"] or "", post["title"])
        newest = sorted(found, key=lambda v: found[v][0], reverse=True)[:RECENT_VIDEOS]
        return newest, {v: found[v][1] for v in newest}

    def fetch(self) -> list:
        """Reads the newest comments, drafts a reply to each new one and keeps them. Returns the new pending drafts. Posts nothing."""
        if not self.store.get_connection("youtube"):
            raise ValueError("Connect YouTube first.")
        newest, titles = self._videos()
        if not newest:
            return []
        known = {d["comment_id"] for d in self._all()}
        fresh = [c for c in self.youtube.comments(newest, each=10)
                 if c.get("id") and c["id"] not in known and not c.get("own") and not c.get("replies")][:MAX_NEW]
        if not fresh:
            self.store.set_setting("comments_last", iso(self.clock()))
            return []
        spam = [bool(HEAT.search(c["text"])) for c in fresh]
        asked = [c for c, bad in zip(fresh, spam) if not bad]
        drafted = []
        if asked:
            items = engage.comments([c["text"] for c in asked])
            drafted = self.ask_ai(engage.REPLY_SYSTEM, engage.reply_prompt(items), engage.REPLY_SCHEMA, lambda r: engage.replies(r, len(items)))
        drafts = self._all()
        nxt = max([d["id"] for d in drafts] + [0]) + 1
        made, it = [], iter(drafted)
        for c, bad in zip(fresh, spam):
            reply = "" if bad else next(it, "")
            d = {"id": nxt, "comment_id": c["id"], "video_id": c["video"], "title": titles.get(c["video"], ""), "author": c["author"][:40],
                 "text": c["text"][:300], "draft": reply, "status": "pending" if reply else "skipped",
                 "note": "" if reply else "left alone (spam, abuse or nothing to say)", "at": iso(self.clock())}
            nxt += 1
            drafts.append(d)
            if reply:
                made.append(d)
        self._save(drafts)
        self.store.set_setting("comments_last", iso(self.clock()))
        if made:
            self.store.log("echo", None, f"{len(made)} new comment(s) have a draft reply waiting for your OK")
            for hook in self.hooks:
                try:
                    hook(made)
                except Exception:
                    trace.note("comments hook")
        return made

    def maybe_fetch(self, now=None):
        """Once a day, only when YouTube is connected. A failure is told once and tried again tomorrow."""
        now = now or self.clock()
        last = self.store.get_setting("comments_last", "")
        if not self.store.get_connection("youtube") or (last and now - parse_iso(last) < EVERY):
            return None
        try:
            return self.fetch()
        except Exception as exc:
            self.store.set_setting("comments_last", iso(now))
            self.store.log("echo", None, f"Could not read the comments: {str(exc)[:100]}", level="warn")
            return None

    # ---- deciding ----
    def _sent_today(self):
        day = self.clock().strftime("%Y-%m-%d")
        return sum(1 for d in self._all() if d["status"] == "sent" and str(d.get("sent_at", "")).startswith(day))

    def send(self, number, text=None, who="owner") -> dict:
        """Posts the reply (the draft, or `text`) for a person who said so. Public: one explicit command each."""
        drafts = self._all()
        d = next((x for x in drafts if x["id"] == int(number)), None)
        if d is None or d["status"] != "pending":
            raise ValueError("There is no waiting comment with that number. Write *comments* to see them.")
        if self._sent_today() >= DAILY_REPLIES:
            raise ValueError(f"That is today's limit of {DAILY_REPLIES} replies. Try again tomorrow.")
        reply = " ".join(engage.LINKISH.sub("", str(text if text else d["draft"])).split())[:300]
        if not reply or HEAT.search(reply):
            raise ValueError("That reply is empty or has a link in it. Write it again without links.")
        new_id = self.youtube.reply_to_comment(d["comment_id"], reply)
        d.update(status="sent", sent=reply, sent_at=iso(self.clock()), reply_id=new_id, by=who)
        self._save(drafts)
        self.store.log("echo", None, f"Replied to {d['author']} on \"{d['title'][:50]}\": {reply[:80]}", actor=who)
        return d

    def skip(self, number, who="owner") -> dict:
        drafts = self._all()
        d = next((x for x in drafts if x["id"] == int(number)), None)
        if d is None or d["status"] != "pending":
            raise ValueError("There is no waiting comment with that number.")
        d.update(status="skipped", note="skipped by a person", by=who)
        self._save(drafts)
        return d

    # ---- how it reads ----
    def text(self) -> str:
        waiting = self.pending()
        if not waiting:
            return "💬 No comments are waiting for a reply. I read the newest ones on your last videos once a day (write *comments refresh* to read now)."
        lines = [f"💬 {len(waiting)} comment{'s' if len(waiting) != 1 else ''} with a draft reply:"]
        for d in waiting[:5]:
            lines.append(f"\n*{d['id']}.* {d['author']} on \"{d['title'][:40]}\": {d['text'][:140]}\n   Draft: {d['draft']}")
        lines.append("\n*reply 2* posts the draft as it is, *reply 2: your own words* posts yours, *skip comment 2* drops it. "
                     "Nothing is posted until you write it.")
        return "\n".join(lines)
