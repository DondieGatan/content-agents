"""Run Agent HQ from your phone on WhatsApp (Meta's official WhatsApp Business Cloud API; no unofficial WhatsApp Web tricks).

How it works:
  * the admin pastes the WhatsApp app's keys once (access token, phone number ID, app secret) and sets the webhook in Meta's
    dashboard to <public address>/webhooks/whatsapp with the verify token shown in Agent HQ (a free tunnel such as ngrok gives the
    laptop a public address);
  * each person links their number by sending "LINK 123456" (the code from their Account screen) to the business number;
  * when a video is ready, everyone who may approve it gets it with three buttons: Approve, Reject, Change. "Change" asks what to
    change; the next message is the note for the team;
  * anything else you write is understood (app/wa_brain.py): "make a video about rainy days", "approve 14", "what's scheduled",
    "autopilot off", "how are my videos doing"... and done with your own role's rights. Every message gets an answer.
WhatsApp lets a business answer freely for 24 hours after the person last wrote. Outside that window Agent HQ keeps the videos and
sends them as soon as you write again.

Videos bigger than WhatsApp allows get a smaller copy made just for your phone, so a video always arrives as a video.
Every webhook call is checked against the app secret (X-Hub-Signature-256) and only linked numbers can act, with their own role."""
import hashlib
import hmac
import os
import re
import secrets
import threading
import time
from datetime import date, datetime, timedelta, timezone

import requests
from . import trace

from . import media, wa_brain
from .accounts import RANK
from .notify import version
from .platforms import BOOKED_REF
from .scheduler import MIN_LEAD, next_slot
from . import timezones
from .store import WORKING, parse_iso

GRAPH = "https://graph.facebook.com/v21.0"
WINDOW = 24 * 3600 - 300
MAX_VIDEO = 15 * 1024 * 1024        # WhatsApp's limit for a video is 16 MB
OUTSIDE_WINDOW = (131047, 131026)    # "re-engagement needed": more than 24 hours since the person last wrote
WEB = "web:"                         # a chat id that is not a phone: the dashboard's prompt box (app/webprompt.py). Its replies go to an inbox, never to Meta
INBOX_KEEP = 60                      # messages kept per person in that inbox
SENT_KEEP = 300                      # how many sent messages we remember (to know what a failed delivery was)
WORKER_EVERY = 15                    # seconds between looks at the video requests and meetings people asked for


def _now_iso(clock):
    return datetime.fromtimestamp(clock(), timezone.utc).isoformat(timespec="seconds")


class WhatsAppBot:
    def __init__(self, accounts, apps, http=None, clock=time.time, synchronous=False, watch_tunnel=False):
        self.accounts, self.apps, self.http, self.clock, self.synchronous = accounts, apps, http or requests, clock, synchronous
        self.watch_tunnel = watch_tunnel   # restart ngrok when it stops (only for the real app, never in tests)
        self.waiting_note = {}               # wa_id -> (workspace, post id) after "Change"
        self.desk = None                     # suggestions about Agent HQ itself go to Claude (app/dev_desk.py)
        self.story_desk = None               # "make the next part of the story": Claude writes it, Agent HQ draws it (app/story_desk.py)
        self.auto = None                     # Auto-schedule: keeps the next parts made and booked, when the owner switched it on (app/autoschedule.py)
        self._lock = threading.Lock()
        self._web_lock = threading.Lock()
        self._work_lock = threading.Lock()
        self._stop = threading.Event()

    # ---- keys ----
    def _keys(self):
        k = self.accounts.get("wa_keys", {}) or {}
        return {"token": k.get("token") or os.environ.get("WHATSAPP_TOKEN", ""), "phone_id": k.get("phone_id") or os.environ.get("WHATSAPP_PHONE_ID", ""),
                "secret": k.get("secret") or os.environ.get("WHATSAPP_APP_SECRET", ""), "verify": self.verify_token()}

    def verify_token(self):
        tok = self.accounts.get("wa_verify")
        if not tok:
            tok = "agenthq-" + secrets.token_hex(8)
            self.accounts.set("wa_verify", tok)
        return tok

    def set_keys(self, token="", phone_id="", secret=""):
        # copying from Meta's pages can bring spaces or invisible characters along: keep only what a key can contain
        token, phone_id, secret = (re.sub(r"[\s​-‏⁠﻿]", "", str(x or "")) for x in (token, phone_id, secret))
        if token and (len(token) < 40 or not re.fullmatch(r"[A-Za-z0-9_\-.]+", token)):
            raise ValueError("That does not look like a WhatsApp access token.")
        if phone_id and not re.fullmatch(r"\d{6,20}", phone_id):
            raise ValueError("The phone number ID is the long number Meta shows under 'Phone number ID'.")
        if secret and not re.fullmatch(r"[A-Za-z0-9]{16,64}", secret):
            raise ValueError("That does not look like the app secret: copy the code next to App secret in App settings > Basic "
                             "(press Show first; it is letters and digits only).")
        saved = self.accounts.get("wa_keys", {}) or {}
        saved.update({k: v for k, v in (("token", token), ("phone_id", phone_id), ("secret", secret)) if v})
        self.accounts.set("wa_keys", saved)
        return self.status()

    def status(self):
        k = self._keys()
        return {"ready": bool(k["token"] and k["phone_id"] and k["secret"]), "has_token": bool(k["token"]), "has_phone_id": bool(k["phone_id"]),
                "has_secret": bool(k["secret"]), "verify_token": k["verify"], "webhook_path": "/webhooks/whatsapp",
                "last_error": self.accounts.get("wa_last_error", {}) or {}, "receipts": (self.accounts.get("wa_receipts", []) or [])[-5:],
                "bad_signatures": self.accounts.get("wa_bad_signature", {}) or {}, "queue": len(self.accounts.get("wa_requests", []) or [])}

    def live_check(self):
        """Asks Meta, for real, whether the token and number are still accepted (read-only). Returns a Checkup row."""
        from .checkup import row
        k = self._keys()
        if not (k["token"] and k["phone_id"]):
            return row("WhatsApp", None, "not set up", "Account: WhatsApp setup (the admin enters the token and phone ID).")
        try:
            r = self.http.get(f"{GRAPH}/{k['phone_id']}", params={"fields": "display_phone_number,verified_name"},
                              headers={"Authorization": f"Bearer {k['token']}"}, timeout=15)
        except Exception as exc:
            return row("WhatsApp", False, "could not reach Meta: " + type(exc).__name__, "Check the internet connection.")
        if r.status_code in (400, 401, 403):
            return row("WhatsApp", False, "Meta refused the token (it may have expired)",
                       "Make a new permanent token in Meta's WhatsApp settings and give it to the admin to save.")
        if r.status_code != 200:
            return row("WhatsApp", False, f"Meta answered HTTP {r.status_code}")
        name = (r.json() or {}).get("display_phone_number") or ""
        return row("WhatsApp", True, "the token is accepted" + (f", number {name}" if name else ""))

    # ---- the background helper: video requests and meetings people asked for ----
    def start(self):
        if self.synchronous:
            return
        threading.Thread(target=self._worker, daemon=True, name="whatsapp-worker").start()
        if self.desk:
            self.desk.start()
        if self.story_desk:
            self.story_desk.start()
        if self.auto:
            self.auto.start()

    def stop(self):
        self._stop.set()
        if self.desk:
            self.desk.stop()
        if self.story_desk:
            self.story_desk.stop()
        if self.auto:
            self.auto.stop()

    def _worker(self):
        rounds = 0
        while not self._stop.wait(WORKER_EVERY):
            try:
                self.work()
            except Exception as exc:
                self._note_error("worker", exc)
                trace.note("whatsapp worker")
            rounds += 1
            if self.watch_tunnel and rounds % 20 == 1 and self.status()["ready"]:   # about every 5 minutes
                try:
                    from . import tunnel
                    if tunnel.ensure() == "started":
                        self._note_error("tunnel", "ngrok had stopped: started it again")
                except Exception:
                    trace.note("whatsapp tunnel check")

    def work(self):
        """Start the next video someone asked for (when that workspace's team is free) and report finished meetings."""
        with self._work_lock:
            queue = list(self.accounts.get("wa_requests", []) or [])
            left = []
            for req in queue:
                app = self.apps.get(req.get("slug"))
                if app is None:
                    continue
                hq = app.extensions["hq"]
                idea = hq["store"].get_idea(req.get("idea_id") or 0)
                if idea is None or idea.get("status") != "new":
                    self.text(req["wa_id"], "That idea was already made (or set aside) before I got to it. Write *what's waiting* to see "
                                            "what is ready.")
                    continue
                if hq["autopilot"].status()["busy"]:
                    left.append(req)
                    continue
                try:
                    started = hq["autopilot"].start(idea, on_done=self._made_cb(req), style=req.get("style"))
                except ValueError as exc:
                    self.text(req["wa_id"], f"I could not start that video: {exc}")
                    continue
                if not started:
                    left.append(req)
            self.accounts.set("wa_requests", left)
            meetings = list(self.accounts.get("wa_meetings", []) or [])
            still = []
            for m in meetings:
                app = self.apps.get(m.get("slug"))
                meeting = app.extensions["hq"]["store"].get_meeting(m["meeting_id"]) if app else None
                if meeting is None:
                    continue
                if meeting.get("status") in ("running", "new", "", None):
                    still.append(m)
                    continue
                self._send_ideas(m["wa_id"], m["slug"], header=f"The team meeting about \"{meeting.get('topic', '')[:80]}\" is done.")
            self.accounts.set("wa_meetings", still)

    def _made_cb(self, req):
        def done(post_id, problem):
            if post_id:
                self.text(req["wa_id"], f"✍️ Planned: post #{post_id}. Toon is animating it and Echo is voicing it now; I'll send the finished "
                                        "video here as soon as it passes its checks (usually a few minutes).")
                self._remember(req["wa_id"], slug=req["slug"], last_post=post_id)
            else:
                self.text(req["wa_id"], f"⚠️ I could not make that video. {problem or 'Something went wrong.'} "
                                        "Try another topic, or write *health* to see what is wrong.")
        return done

    # ---- sending ----
    def _note_error(self, where, info):
        self.accounts.set("wa_last_error", {"at": _now_iso(self.clock), "where": where, "error": str(info)[:300]})

    def _post(self, url, **kw):
        """POST to Meta, once more after a network hiccup or a server error. Returns (status code, JSON) or (0, {})."""
        for attempt in range(2):
            try:
                r = self.http.post(url, timeout=kw.pop("timeout", 30) if attempt == 0 else 30, **kw)
            except requests.RequestException as exc:
                if attempt:
                    self._note_error("network", exc)
                    return 0, {}
                time.sleep(0 if self.synchronous else 2)
                continue
            try:
                data = r.json()
            except ValueError:
                data = {}
            if r.status_code >= 500 and attempt == 0:
                time.sleep(0 if self.synchronous else 2)
                continue
            return r.status_code, data
        return 0, {}

    def _web_put(self, payload):
        """A reply for the dashboard's prompt box: kept in the person's inbox in a plain shape the page can draw."""
        to, kind = str(payload["to"]), payload.get("type")
        msg = {"who": "bot", "at": _now_iso(self.clock)}
        if kind == "text":
            msg.update(text=payload["text"]["body"])
        else:
            ia = payload.get("interactive") or {}
            msg.update(text=(ia.get("body") or {}).get("text", ""))
            if ia.get("type") == "button":
                msg["buttons"] = [{"id": b["reply"]["id"], "title": b["reply"]["title"]} for b in (ia.get("action") or {}).get("buttons", [])]
            elif ia.get("type") == "list":
                act = ia.get("action") or {}
                msg["label"] = act.get("button", "Choose")
                msg["rows"] = [{"id": r["id"], "title": r["title"], "description": r.get("description", "")}
                               for s in act.get("sections", []) for r in s.get("rows", [])]
        with self._web_lock:
            inbox = dict(self.accounts.get("web_inbox", {}) or {})
            mine = list(inbox.get(to, []))
            msg["id"] = (mine[-1]["id"] + 1) if mine else 1
            inbox[to] = [*mine, msg][-INBOX_KEEP:]
            self.accounts.set("web_inbox", inbox)
        return {"messages": [{"id": f"web{msg['id']}"}]}

    def _send(self, payload, about=None):
        if str(payload.get("to", "")).startswith(WEB):
            return self._web_put(payload)
        k = self._keys()
        if not (k["token"] and k["phone_id"]):
            return None
        code, data = self._post(f"{GRAPH}/{k['phone_id']}/messages", json={"messaging_product": "whatsapp", **payload},
                                headers={"Authorization": f"Bearer {k['token']}"}, timeout=30)
        if code == 200:
            mid = ((data.get("messages") or [{}])[0] or {}).get("id")
            if mid and about:
                sent = dict(self.accounts.get("wa_sent", {}) or {})
                sent[mid] = about
                self.accounts.set("wa_sent", dict(list(sent.items())[-SENT_KEEP:]))
            return data
        err = (data or {}).get("error") or {}
        if err.get("code") in OUTSIDE_WINDOW:
            self._window_closed(payload.get("to"))
            if about and about.get("pid"):
                self._keep_for_later(payload.get("to"), about["slug"], about["pid"])
        self._note_error("send", f"{code} {err.get('code', '')} {err.get('message', '')}".strip())
        return None

    def _upload(self, path, mime):
        k = self._keys()
        with open(path, "rb") as f:
            blob = f.read()          # bytes, so a second try sends the whole file again
        code, data = self._post(f"{GRAPH}/{k['phone_id']}/media", data={"messaging_product": "whatsapp", "type": mime},
                                files={"file": (os.path.basename(path), blob, mime)}, headers={"Authorization": f"Bearer {k['token']}"},
                                timeout=180)
        if code == 200 and data.get("id"):
            return data["id"]
        self._note_error("upload", f"{code} {((data or {}).get('error') or {}).get('message', '')}")
        return None

    def text(self, wa_id, body):
        self._heard(wa_id, "agent_hq", body)
        return self._send({"to": wa_id, "type": "text", "text": {"body": body[:4000]}})

    def _heard(self, wa_id, who, text):
        """The last few lines of the chat, so a short follow-up ("I want it now") can be understood."""
        if not wa_id or not text or self.accounts is None:
            return
        ctx = dict(self.accounts.get("wa_ctx", {}) or {})
        mine = dict(ctx.get(wa_id) or {})
        mine["chat"] = [*(mine.get("chat") or []), {"who": who, "text": " ".join(str(text).split())[:200]}][-8:]
        ctx[wa_id] = mine
        self.accounts.set("wa_ctx", ctx)

    def buttons(self, wa_id, body, choices, about=None):
        """A message with up to three reply buttons: choices = [(id, title), ...]."""
        btns = [{"type": "reply", "reply": {"id": cid[:256], "title": title[:20]}} for cid, title in choices[:3]]
        return self._send({"to": wa_id, "type": "interactive",
                           "interactive": {"type": "button", "body": {"text": body[:1024]}, "action": {"buttons": btns}}}, about)

    def mark_read(self, message_id):
        k = self._keys()
        if message_id and k["token"] and k["phone_id"]:
            self._post(f"{GRAPH}/{k['phone_id']}/messages", json={"messaging_product": "whatsapp", "status": "read", "message_id": message_id},
                       headers={"Authorization": f"Bearer {k['token']}"}, timeout=10)

    def _window_closed(self, wa_id):
        """Meta says the 24 hours are over, so our own idea of it was wrong (a button tap may or may not have counted): believe Meta,
        so the next message is held for the person's next real reply instead of being sent into a refusal."""
        if not wa_id or str(wa_id).startswith(WEB):
            return
        with self._lock:
            last = dict(self.accounts.get("wa_last_in", {}) or {})
            last[str(wa_id)] = self.clock() - WINDOW
            self.accounts.set("wa_last_in", last)

    def _open(self, wa_id):
        if str(wa_id).startswith(WEB):
            return True                              # the dashboard has no 24-hour window
        return self.clock() - (self.accounts.get("wa_last_in", {}) or {}).get(wa_id, 0) < WINDOW

    def phone_copy(self, video):
        """The video as WhatsApp takes it: the file itself when it is small enough, else a smaller copy made once (720p)."""
        if os.path.getsize(video) <= MAX_VIDEO:
            return video
        out = video[:-4] + "_whatsapp.mp4"
        if os.path.exists(out) and os.path.getmtime(out) >= os.path.getmtime(video) and os.path.getsize(out) <= MAX_VIDEO:
            return out
        try:
            seconds = max(1.0, media.probe(video)["duration"])
        except Exception:
            seconds = 60.0
        kbps = max(250, int(MAX_VIDEO * 8 * 0.88 / seconds / 1000) - 96)   # leave room for the sound and the container
        proc = media.run(["-y", "-i", video, "-vf", "scale=-2:'min(1280,ih)'", "-c:v", "libx264", "-preset", "veryfast", "-b:v", f"{kbps}k",
                          "-maxrate", f"{kbps}k", "-bufsize", f"{kbps * 2}k", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", out],
                         timeout=600)
        if proc.returncode == 0 and os.path.exists(out) and os.path.getsize(out) <= MAX_VIDEO:
            return out
        return None

    def send_post(self, wa_id, slug, post):
        """The video (or its thumbnail) with Approve / Reject / Change buttons."""
        hq = self.apps[slug].extensions["hq"]
        media_dir = hq["media_dir"]
        pid = post["id"]
        seo = post.get("seo") or {}
        cap = ((seo.get("tiktok") or seo.get("facebook") or {}).get("caption") or post.get("caption") or "")[:600]
        name = self.accounts.workspace(slug)["name"] if self.accounts.workspace(slug) else slug
        header = None
        video, thumb = os.path.join(media_dir, f"{pid}_video.mp4"), os.path.join(media_dir, f"{pid}_thumb.jpg")
        web = str(wa_id).startswith(WEB)             # the dashboard shows the video in Review: nothing is uploaded to Meta for it
        if os.path.exists(video) and not web:
            try:
                small = self.phone_copy(video)
            except Exception as exc:
                small = None
                self._note_error("phone copy", exc)
            mid = self._upload(small, "video/mp4") if small else None
            header = {"type": "video", "video": {"id": mid}} if mid else None
        if header is None and os.path.exists(thumb) and not web:
            mid = self._upload(thumb, "image/jpeg")
            header = {"type": "image", "image": {"id": mid}} if mid else None
        where = ", ".join(p.title() if p != "youtube" else "YouTube" for p in (post.get("platforms") or []))
        body = f"*{name}* · #{pid}: {post['title']}\n\n{cap}" + (f"\n\nGoes to: {where}" if where else "")
        at = hq["pipeline"].asked_time(post)
        if at:
            body += f"\n\n⏰ Approve and it goes up on {self._local(hq['pipeline'], at)}, not before."
        buttons = [{"type": "reply", "reply": {"id": f"ok|{slug}|{pid}|v{version(post)}", "title": "Approve"}},
                   {"type": "reply", "reply": {"id": f"no|{slug}|{pid}", "title": "Reject"}},
                   {"type": "reply", "reply": {"id": f"ch|{slug}|{pid}", "title": "Change"}}]
        interactive = {"type": "button", "body": {"text": body.strip()[:1024]}, "action": {"buttons": buttons}}
        if header:
            interactive["header"] = header
        sent = self._send({"to": wa_id, "type": "interactive", "interactive": interactive}, about={"slug": slug, "pid": pid, "wa_id": wa_id})
        if sent:
            self._remember(wa_id, slug=slug, last_post=pid, dev_wait=None)     # a bare "ok" now means this video
            self._schedule_offer(wa_id, slug, post)
        return sent

    def _schedule_offer(self, wa_id, slug, post):
        """Under a video that waits for the OK: a card holds only three buttons, so choosing a date and time gets its own message."""
        if post.get("kind") != "video" or post.get("status") != "ready_for_approval":
            return None
        pid = post["id"]
        label = timezones.short_label(self.apps[slug].extensions["hq"]["pipeline"].zone_name())
        return self.buttons(wa_id, f"#{pid}: want it at a certain day and time instead? ({label} time)",
                            [(f"sc|{slug}|{pid}", "📅 Pick date & time"), (f"sn|{slug}|{pid}", "⭐ Next best slot")])

    @staticmethod
    def _local(pipeline, at):
        return at.astimezone(pipeline.tz()).strftime("%a %b %d, %I:%M %p")

    def _keep_for_later(self, wa_id, slug, pid):
        if not wa_id:
            return
        pending = self.accounts.get("wa_pending", {}) or {}
        pending[wa_id] = sorted(set(pending.get(wa_id, [])) | {f"{slug}|{pid}"})
        self.accounts.set("wa_pending", pending)

    def delivered(self, slug, post, platform, outcome, detail=""):
        """Say where an upload ended up, to each linked approver whose chat window is open."""
        if not self.status()["ready"]:
            return
        name = {"tiktok": "TikTok", "youtube": "YouTube Shorts", "facebook": "Facebook"}.get(platform, platform)
        what = f"#{post['id']} \"{post['title'][:60]}\""
        caption = ""
        if outcome == "inbox":
            caption = (((post.get("seo") or {}).get("tiktok") or {}).get("caption") or "").strip()
            body = (f"📥 {what} is in your TikTok inbox, not public yet. Open the TikTok app, tap *Inbox*, tap the notification "
                    "and press *Post*." + (" TikTok does not take the caption with a draft: copy the next message and paste it." if caption else ""))
        elif outcome == "stuck":
            body = (f"⚠️ {what} was booked on YouTube, but {detail}." if platform == "youtube"
                    else f"⚠️ {what} is not on {name} yet: {detail}.")
        elif outcome == "booked":
            body = (f"🗓️ {what} is on YouTube, private for now. YouTube publishes it on *{detail}* by itself, "
                    "even if the computer is off.")
        elif outcome == "failed":
            body = f"⚠️ {what} did not upload to {name}: {detail}\nWrite *upload {post['id']} to {platform}* to try again."
        else:
            url, link = "", detail.startswith("https://")     # Buffer hands back the video's own address
            if platform == "youtube" and detail.startswith("youtube:"):
                url = "\nhttps://youtube.com/shorts/" + detail.split()[0].split(":", 1)[1]
            elif link:
                url = "\n" + detail.split()[0]
            public = link or " public" in f" {detail}" or "PUBLIC" in detail
            body = f"✅ {what} is uploaded to {name}" + (" (public)" if public else "") + "." + url
        for wa_id in self.accounts.chats_for(slug):
            if self._open(wa_id):
                self.text(wa_id, body)
                if caption:          # on its own, so a long press copies exactly the caption and its hashtags
                    self.text(wa_id, caption)

    def warn(self, slug, warnings, title="🔭 Before the next upload:"):
        """Lookout's warnings (and Chief's late uploads), to each linked approver whose chat window is open."""
        if not self.status()["ready"]:
            return
        body = title + "\n" + "\n".join(f"• {w['text']}" for w in warnings[:5])
        for wa_id in self.accounts.chats_for(slug):
            if self._open(wa_id):
                self.text(wa_id, body)

    def notify(self, slug, ready, failed):
        """New posts that need someone: sent now to each linked approver whose chat window is open, kept for the others."""
        if not self.status()["ready"]:
            return
        for wa_id in self.accounts.chats_for(slug):
            if self._open(wa_id):
                for p in ready:
                    if not self.send_post(wa_id, slug, p):
                        self._keep_for_later(wa_id, slug, p["id"])
                for p in failed:
                    self.text(wa_id, f"⚠️ Something needs a look in {slug}: #{p['id']} {p['title']}: {(p.get('error') or p['status'])[:200]}"
                                     + ("\nWrite *retry " + str(p["id"]) + "* to try again." if p.get("status") == "failed" else ""))
            else:
                for p in ready:
                    self._keep_for_later(wa_id, slug, p["id"])

    def send_waiting(self, wa_id, user_id):
        sent = 0
        for ws in self.accounts.my_workspaces(user_id):
            if RANK.get(ws["role"], -1) < RANK["approver"] or ws["slug"] not in self.apps:
                continue
            store = self.apps[ws["slug"]].extensions["hq"]["store"]
            for p in store.posts_in(("ready_for_approval",)):
                self.send_post(wa_id, ws["slug"], p)
                sent += 1
        pending = self.accounts.get("wa_pending", {}) or {}
        pending.pop(wa_id, None)
        self.accounts.set("wa_pending", pending)
        if not sent:
            busy = self._in_progress(user_id)
            self.text(wa_id, "Nothing is waiting for you right now." + (f" {busy}" if busy else "")
                      + " I'll send new videos here as soon as they are ready. Write *help* to see what I can do.")
        return sent

    def _in_progress(self, user_id):
        n = 0
        for ws in self.accounts.my_workspaces(user_id):
            if ws["slug"] in self.apps:
                n += len(self.apps[ws["slug"]].extensions["hq"]["store"].posts_in(("new", "editing", "checking_edit", "thumbnail",
                                                                                     "drafting", "reviewing")))
        return f"{n} video{'s are' if n != 1 else ' is'} being made." if n else ""

    # ---- receiving (the webhook) ----
    def verify(self, mode, token, challenge):
        return challenge if mode == "subscribe" and token and hmac.compare_digest(token, self.verify_token()) else None

    def signature_ok(self, body: bytes, header: str):
        secret = self._keys()["secret"]
        if not secret or not header.startswith("sha256="):
            return False
        return hmac.compare_digest(hmac.new(secret.encode(), body, hashlib.sha256).hexdigest(), header[7:])

    def handle(self, payload):
        for entry in payload.get("entry", []) or []:
            for change in entry.get("changes", []) or []:
                value = change.get("value") or {}
                for st in value.get("statuses", []) or []:
                    try:
                        self._status(st)
                    except Exception:
                        trace.note("whatsapp delivery report")
                for msg in value.get("messages", []) or []:
                    try:
                        self._message(msg)
                        self._receipt(msg, "handled")
                    except Exception as exc:   # one bad message must not stop the others, and the sender still hears back
                        self._note_error("message", exc)
                        self._receipt(msg, "error")
                        trace.note("whatsapp message")
                        wa_id = str(msg.get("from", ""))
                        if wa_id and self.accounts.user_by_chat(wa_id) is not None:
                            self.text(wa_id, "Sorry, something went wrong on my side while doing that. Please try again in a minute.")

    def _receipt(self, msg, result):
        """A line in the log of what arrived (the kind, a button's code, and what became of it), so a tap that seems lost can be traced.
        No phone numbers and no message text are kept."""
        kind = msg.get("type") or "?"
        code = ((msg.get("interactive") or {}).get("button_reply") or {}).get("id", "") if kind == "interactive" else ""
        log = list(self.accounts.get("wa_receipts", []) or [])
        log.append({"at": _now_iso(self.clock), "kind": kind, "button": code[:40], "result": result})
        self.accounts.set("wa_receipts", log[-30:])

    def note_bad_signature(self):
        """A call to the webhook that was not signed with the app secret was refused. Many of these in a row usually means the secret saved
        here is no longer the one Meta uses, and every tap is being thrown away."""
        bad = dict(self.accounts.get("wa_bad_signature", {}) or {})
        self.accounts.set("wa_bad_signature", {"at": _now_iso(self.clock), "count": int(bad.get("count", 0)) + 1})

    def _seen(self, message_id):
        """True for a message already handled: Meta may deliver one twice, and a copied request must not act again."""
        if not message_id:
            return False
        with self._lock:
            seen = list(self.accounts.get("wa_seen", []) or [])
            if message_id in seen:
                return True
            self.accounts.set("wa_seen", (seen + [message_id])[-SENT_KEEP:])
        return False

    def _status(self, st):
        """Delivery reports. A failed video card is kept and sent again when the person next writes."""
        if st.get("status") != "failed":
            return
        about = (self.accounts.get("wa_sent", {}) or {}).get(st.get("id") or "")
        codes = [e.get("code") for e in st.get("errors", []) or []]
        if any(c in OUTSIDE_WINDOW for c in codes):
            self._window_closed((about or {}).get("wa_id") or st.get("recipient_id"))
        self._note_error("delivery", f"failed {codes}")
        if about and about.get("pid"):
            self._keep_for_later(about.get("wa_id") or st.get("recipient_id"), about["slug"], about["pid"])

    def _message(self, msg):
        wa_id = str(msg.get("from", ""))
        if not wa_id or self._seen(msg.get("id")):
            return
        last = self.accounts.get("wa_last_in", {}) or {}
        last[wa_id] = self.clock()
        self.accounts.set("wa_last_in", last)
        text = ((msg.get("text") or {}).get("body") or "").strip()
        m = re.match(r"(?i)^link\s+(\d{6})$", text)
        if m:
            uid = self.accounts.pair_chat(m.group(1), wa_id)
            if uid is False:
                return
            self.text(wa_id, "Linked! I'll send videos here for you to approve. Write *help* to see everything I can do."
                      if uid else "That code did not work (it lasts 15 minutes). Make a new one on your Account screen in Agent HQ.")
            return
        user_id = self.accounts.user_by_chat(wa_id)
        if user_id is None:
            return                                   # an unknown number: no answer, nothing done
        self.mark_read(msg.get("id"))
        if self.desk and self._is_admin(user_id):
            self.desk.flush(wa_id)
        if self.story_desk and self._is_admin(user_id):
            self.story_desk.flush(wa_id)
        kind = msg.get("type")
        if kind == "interactive":
            tapped = msg.get("interactive") or {}
            reply = tapped.get("button_reply") or tapped.get("list_reply") or {}
            return self._button(wa_id, user_id, reply.get("id", ""))
        if kind == "button":                         # a quick-reply button on a template message
            return self._command(wa_id, user_id, (msg.get("button") or {}).get("text", ""))
        if wa_id in self.waiting_note and text:
            slug, pid = self.waiting_note.pop(wa_id)
            return self._act(wa_id, user_id, "revise", slug, pid, note=text)
        if not text:
            if kind in ("image", "video", "audio", "voice", "document", "sticker"):
                return self.text(wa_id, "I can only read text messages for now. Write what you want, e.g. *make a video about ...*")
            return
        self._command(wa_id, user_id, text)

    # ---- buttons ----
    def _button(self, wa_id, user_id, data):
        d = re.match(r"^dv\|(ok|no|send)\|(\d+)$", data)
        if d:
            if not (self.desk and self._is_admin(user_id)):
                return self.text(wa_id, "Only the admin can ask for changes to Agent HQ.")
            if d.group(1) == "send":
                offered = self._ctx(wa_id).get("dev_offer")
                self._remember(wa_id, dev_offer=None)
                return self.desk.ask(wa_id, offered) if offered else self.text(wa_id, "Write *claude* and then what you want changed.")
            return self.desk.decide(wa_id, int(d.group(2)), d.group(1) == "ok")
        step = re.match(r"^(sc|sn|sd|st|sy)\|([a-z0-9-]{2,31})\|(\d+)(?:\|(\d{8}))?(?:\|(\d{4}))?$", data)
        if step:
            return self._schedule_step(wa_id, user_id, *step.groups())
        m = re.match(r"^(ok|no|ch|cx|mk|up)\|([a-z0-9-]{2,31})\|(\d+)(?:\|(tiktok|youtube|facebook|all))?(?:\|v([0-9a-f]{8}))?$", data)
        if not m:
            return
        what, slug, pid = m.group(1), m.group(2), int(m.group(3))
        if what == "cx":
            return self.text(wa_id, "OK, I left it as it is.")
        if what == "mk":
            return self._make_from_idea_id(wa_id, user_id, slug, pid)
        if what == "up":
            return self._upload_post(wa_id, user_id, slug, pid, m.group(4))
        if what == "ch":
            if not self._allowed(user_id, slug):
                return self.text(wa_id, "You cannot change posts in that workspace.")
            self.waiting_note[wa_id] = (slug, pid)
            return self.text(wa_id, "What should change? Write it in one message and the team will redo it.")
        if what == "ok" and self._allowed(user_id, slug):
            post = self.apps[slug].extensions["hq"]["store"].get_post(pid)
            if post and post["status"] == "ready_for_approval" and m.group(5) != version(post):
                self.text(wa_id, f"#{pid} changed after that message was sent, so nothing was approved. Here it is as it is now:")
                return self.send_post(wa_id, slug, post)
        return self._act(wa_id, user_id, "approve" if what == "ok" else "reject", slug, pid)

    def _allowed(self, user_id, slug, need="approver"):
        return slug in self.apps and RANK.get(self.accounts.role(user_id, slug) or "", -1) >= RANK[need]

    def _act(self, wa_id, user_id, action, slug, pid, note=""):
        if not self._allowed(user_id, slug):
            return self.text(wa_id, "You cannot approve posts in that workspace.")
        hq = self.apps[slug].extensions["hq"]
        pipeline, store, learner = hq["pipeline"], hq["store"], hq["learner"]
        if action == "approve" and (store.get_post(pid) or {}).get("status") in WORKING:
            return self.text(wa_id, f"⏳ #{pid} is being redone right now, so nothing was approved. I'll send you the new version "
                                    "here when it is ready.")
        try:
            with self._lock:
                if action == "approve":
                    pipeline.approve(pid)
                elif action == "reject":
                    pipeline.reject(pid)
                else:
                    pipeline.revise(pid, note)
        except Exception as exc:
            return self.text(wa_id, f"Could not do that: {str(exc)[:200]}")
        post = store.get_post(pid)
        learner.record({"approve": "approved", "reject": "rejected", "revise": "revised"}[action], post=post, note=note)
        who = (self.accounts.user(user_id) or {}).get("email", "") or f"user {user_id}"
        store.log("judge", pid, f"{'Approved' if action == 'approve' else 'Rejected' if action == 'reject' else 'Changes asked'} on WhatsApp", actor=who)
        self._remember(wa_id, slug=slug, last_post=pid)
        goes = ("It is uploading now, and I'll tell you here where it ends up." if action == "approve" and post["kind"] == "video"
                and pipeline.post_on_approve() else "It goes out by itself on schedule: nothing else to tap (write *schedule* to see when).")
        asked = pipeline.asked_time(post) if action == "approve" and post["kind"] == "video" else None
        first_now = (post.get("edit") or {}).get("now_first") if asked else None
        if asked:
            goes = f"It is scheduled for {self._local(pipeline, asked)} and goes out by itself: nothing else to tap. Keep the computer on until then."
        if first_now:
            goes = f"YouTube is uploading now. TikTok goes up on {self._local(pipeline, asked)}: keep the computer on until then."
        self.text(wa_id, {"approve": f"✅ Approved: {post['title']}. {goes}",
                          "reject": f"❌ Rejected: {post['title']}.",
                          "revise": f"✏️ Sent to the team: \"{note[:120]}\". You'll get the new version here."}[action])

    # ---- understanding what people write ----
    def _ctx(self, wa_id):
        return (self.accounts.get("wa_ctx", {}) or {}).get(wa_id, {}) or {}

    def _remember(self, wa_id, **fields):
        ctx = dict(self.accounts.get("wa_ctx", {}) or {})
        ctx[wa_id] = {**(ctx.get(wa_id) or {}), **fields}
        self.accounts.set("wa_ctx", ctx)

    def _workspace(self, wa_id, user_id):
        spaces = [w for w in self.accounts.my_workspaces(user_id) if w["slug"] in self.apps]
        if not spaces:
            return None, spaces
        want = self._ctx(wa_id).get("slug")
        for w in spaces:
            if w["slug"] == want:
                return w, spaces
        return next((w for w in spaces if w["slug"] == "main"), spaces[0]), spaces

    def _ask(self, slug):
        team = self.apps[slug].extensions["hq"]["team"]
        return team._ask if getattr(team, "engine", "rules") == "gemini" else None

    def _context(self, wa_id, ws, spaces):
        store = self.apps[ws["slug"]].extensions["hq"]["store"]
        posts = [{"id": p["id"], "title": p["title"][:80], "status": p["status"]}
                 for p in store.posts_in(("ready_for_approval", "blocked", "failed", "scheduled"))][:15]
        ideas = [{"n": i + 1, "title": (d.get("title") or "")[:80]} for i, d in enumerate(store.list_ideas(("new",), limit=9))]
        return {"workspace": ws["slug"], "workspaces": [{"slug": w["slug"], "name": w["name"]} for w in spaces],
                "last_post_sent_to_them": self._ctx(wa_id).get("last_post"), "posts": posts, "ideas": ideas,
                "recent_conversation": (self._ctx(wa_id).get("chat") or [])[-6:],
                "videos_being_made": len(store.posts_in(("new", "editing", "checking_edit", "thumbnail", "drafting", "reviewing"))),
                "video_requests_in_line": len([r for r in (self.accounts.get("wa_requests", []) or []) if r.get("slug") == ws["slug"]])}

    def _command(self, wa_id, user_id, text, guard=None):
        """guard(act) -> True when it dealt with the request itself (the dashboard's prompt box checks every action here first)."""
        ws, spaces = self._workspace(wa_id, user_id)
        if ws is None:
            return self.text(wa_id, "Your account is not part of any workspace yet. Ask the admin to add you.")
        wait = self._ctx(wa_id).get("dev_wait")
        if wait and self.desk and self._is_admin(user_id):        # a plan waits for their answer
            short = re.sub(r"[\s.!,]+$", "", text.strip().lower())
            if short in ("yes", "yes do it", "yes please", "do it", "go ahead", "ok", "okay", "sure"):
                return self.desk.decide(wa_id, wait, True)
            if short in ("no", "no thanks", "cancel", "don't", "stop"):
                return self.desk.decide(wa_id, wait, False)
        context = self._context(wa_id, ws, spaces)
        act = wa_brain.understand(text, context, self._ask(ws["slug"]))
        act["said"] = text[:400]
        act["full"] = text[:1500]
        self._heard(wa_id, "owner", text)
        if guard is not None and guard(act, ws):
            return None
        handler = getattr(self, "_do_" + act["do"], None)
        if handler is None:
            return self.text(wa_id, "I'm not sure what you mean. " + wa_brain.HELP)
        return handler(wa_id, user_id, ws, act)

    def _need(self, wa_id, user_id, ws, role):
        if RANK.get(ws["role"], -1) >= RANK[role]:
            return True
        self.text(wa_id, f"You need the {role} role in {ws['name']} for that.")
        return False

    def _target(self, wa_id, ws, act, statuses):
        """Which post the person means: the number they wrote, the last one sent to them, or the only one there is."""
        store = self.apps[ws["slug"]].extensions["hq"]["store"]
        if act.get("post"):
            return store.get_post(act["post"])
        last = self._ctx(wa_id).get("last_post")
        if last and self._ctx(wa_id).get("slug", ws["slug"]) == ws["slug"]:
            post = store.get_post(last)
            if post and post["status"] in statuses:
                return post
        options = store.posts_in(statuses)
        return options[0] if len(options) == 1 else None

    def _is_admin(self, user_id):
        return bool((self.accounts.user(user_id) or {}).get("admin"))

    def _do_system(self, wa_id, user_id, ws, act):
        if not (self.desk and self._is_admin(user_id)):
            return self.text(wa_id, "Only the admin can ask for changes to Agent HQ.")
        request = act["request"] if "request" in act else act.get("full", "")
        return self.desk.ask(wa_id, request) if request else self.desk.status(wa_id)

    def _do_story(self, wa_id, user_id, ws, act):
        if not (self.story_desk and self._is_admin(user_id)):
            return self.text(wa_id, "Only the admin can ask for a story to be made.")
        return self.story_desk.ask(wa_id, act.get("request", ""), new=bool(act.get("new")))

    def _do_autoschedule(self, wa_id, user_id, ws, act):
        """"autoschedule on/off/status/series X/ahead N": only the admin, only by writing it."""
        if not (self.auto and self.story_desk and self._is_admin(user_id)):
            return self.text(wa_id, "Only the admin can use Auto-schedule.")
        slug, mode = ws["slug"], act.get("mode")
        if mode == "on":
            only_autopilot = self.auto.config(slug)["autopilot"]
            problem = "this is switched off" if self.story_desk.runner is None else getattr(self.story_desk.runner, "ready", lambda: "")()
            if problem and not only_autopilot:
                return self.text(wa_id, f"Auto-schedule needs Claude Code to write the parts, and it is not ready: {problem}")
            cfg = self.auto.turn_on(slug)
            if not cfg["series"] and not only_autopilot:
                self.auto.turn_off(slug)
                return self.text(wa_id, "There is no story series to continue yet, so Auto-schedule stays off.")
            self.text(wa_id, f"✅ Auto-schedule is ON. It keeps {cfg['ahead']} videos ahead of *{cfg['series']}*: it asks Claude for the next part, "
                             f"sends it here to review, and after {cfg['review_minutes']} minutes books it for the next free slot unless you reject it "
                             f"or ask for changes. At most {cfg['make_per_day']} new parts a day. Write *autoschedule off* to stop.")
        elif mode == "off":
            self.auto.turn_off(slug)
            self.text(wa_id, "⏹ Auto-schedule is OFF. What is already booked stays booked (write *reject N* to cancel one).")
        elif mode == "series":
            if act.get("value") not in self.story_desk.series_names():
                return self.text(wa_id, "I do not know that series. I have: " + ", ".join(self.story_desk.series_names()) + ".")
            self.auto.set_config(slug, series=act["value"])
            self.text(wa_id, f"OK, Auto-schedule continues *{act['value']}*.")
        elif mode == "autopilot":
            cfg = self.auto.set_config(slug, autopilot=bool(act.get("value")))
            self.text(wa_id, ("OK, Auto-schedule will also book the videos Autopilot makes, after the same review window. "
                              "Switch it on with *autoschedule on* if it is not on yet." if cfg["autopilot"]
                              else "OK, Auto-schedule books only story parts again."))
        elif mode == "review":
            cfg = self.auto.set_config(slug, review_minutes=act.get("value"))
            self.text(wa_id, f"OK, a new part now waits {cfg['review_minutes']} minute{'s' if cfg['review_minutes'] != 1 else ''} for your Reject "
                             "before it is booked (write *reject N* in that time to stop one).")
        elif mode == "ahead":
            cfg = self.auto.set_config(slug, ahead=act.get("value"))
            self.text(wa_id, f"OK, Auto-schedule keeps {cfg['ahead']} videos ahead.")
        else:
            self.text(wa_id, self.auto.status_text(slug))

    def _do_best_times(self, wa_id, user_id, ws, act):
        """"best times" shows; "apply", "reset" and "auto on/off" change the posting slots and need the owner role (and, in the dashboard
        prompt box, a Yes). The AI path can only ever show."""
        timing = self.apps[ws["slug"]].extensions["hq"]["timing"]
        mode = act.get("mode") or "show"
        if mode == "show":
            return self.text(wa_id, timing.text())
        if not self._need(wa_id, user_id, ws, "owner"):
            return
        who = (self.accounts.user(user_id) or {}).get("email", "owner")
        if mode == "apply":
            a = timing.analyse()
            if not a["changes"]:
                return self.text(wa_id, "There is nothing better to apply yet.\n" + timing.text())
            chosen = timing.apply(a["suggested"], who=who)
            return self.text(wa_id, f"✅ Posting slots are now {', '.join(chosen)}. Videos already booked keep their time. Write *best times reset* to go back.")
        if mode == "reset":
            timing.reset(who=who)
            return self.text(wa_id, "↩️ Back to the brand file's slots: " + ", ".join(self.apps[ws["slug"]].extensions["hq"]["pipeline"].slots()) + ".")
        timing.set_auto(mode == "auto_on")
        self.text(wa_id, "OK, Agent HQ will re-pick the posting slots by itself (once a week at most, only with enough data and a clear gain)."
                  if mode == "auto_on" else "OK, the posting slots only change when you write *best times apply*.")

    def _comments_for(self, ws):
        return self.apps[ws["slug"]].extensions["hq"]["comments"]

    def _do_comments(self, wa_id, user_id, ws, act):
        """Lists the comments with a draft reply each; "comments refresh" reads YouTube now. Replying is a separate, explicit command."""
        if not self._need(wa_id, user_id, ws, "approver"):
            return
        comments = self._comments_for(ws)
        if act.get("refresh"):
            try:
                made = comments.fetch()
            except Exception as exc:
                return self.text(wa_id, "I could not read the comments: " + str(exc)[:160])
            if not made:
                return self.text(wa_id, "No new comments to answer.")
        self.text(wa_id, comments.text())

    def _do_comment_reply(self, wa_id, user_id, ws, act):
        """"reply 2" / "reply 2: words": posts a public reply. Only this exact command does it (the model cannot), and the box asks first."""
        if not self._need(wa_id, user_id, ws, "approver"):
            return
        who = (self.accounts.user(user_id) or {}).get("email", "owner")
        try:
            d = self._comments_for(ws).send(act["n"], act.get("text") or None, who=who)
        except Exception as exc:
            return self.text(wa_id, "⚠️ " + str(exc)[:200])
        self.text(wa_id, f"✅ Replied to {d['author']}: {d['sent']}")

    def _do_comment_skip(self, wa_id, user_id, ws, act):
        if not self._need(wa_id, user_id, ws, "approver"):
            return
        try:
            self._comments_for(ws).skip(act["n"], who=(self.accounts.user(user_id) or {}).get("email", "owner"))
        except Exception as exc:
            return self.text(wa_id, "⚠️ " + str(exc)[:200])
        self.text(wa_id, f"OK, comment {act['n']} is dropped.")

    def _do_checkup(self, wa_id, user_id, ws, act):
        """Asks every real service whether it still works (read-only; about 20 seconds), then reports in this chat."""
        if not self._need(wa_id, user_id, ws, "approver"):
            return
        from . import checkup
        ck = self.apps[ws["slug"]].extensions["hq"]["checkup"]

        def work():
            try:
                self.text(wa_id, checkup.text(ck.run()))
            except Exception:
                trace.note("checkup")
                self.text(wa_id, "The checkup itself failed. Look at the Activity screen.")
        if self.synchronous:
            return work()
        self.text(wa_id, "🔎 Asking each service for real (about 20 seconds)…")
        threading.Thread(target=work, daemon=True, name="checkup").start()

    def _do_unknown(self, wa_id, user_id, ws, act):
        words = "I'm not sure what you mean. " + wa_brain.HELP
        if self.desk and self.desk.runner is not None and self._is_admin(user_id) and act.get("full"):
            self._remember(wa_id, dev_offer=act["full"])
            self.text(wa_id, words)
            return self.buttons(wa_id, "Or should Claude look at what you wrote?", [("dv|send|0", "Send to Claude")])
        self.text(wa_id, words)

    def _do_setup(self, wa_id, user_id, ws, act):
        from . import onboarding
        self.text(wa_id, onboarding.text(self.apps[ws["slug"]].extensions["hq"], self.accounts, ws["slug"], ws["name"]))

    def _do_help(self, wa_id, user_id, ws, act):
        self.text(wa_id, wa_brain.HELP)

    def _do_chat(self, wa_id, user_id, ws, act):
        self.text(wa_id, act["reply"] + "\n\n(Write *help* to see what I can do.)")

    def _do_waiting(self, wa_id, user_id, ws, act):
        self.send_waiting(wa_id, user_id)

    def _do_workspace(self, wa_id, user_id, ws, act):
        self._remember(wa_id, slug=act["slug"], last_post=None)
        name = next((w["name"] for w in self.accounts.my_workspaces(user_id) if w["slug"] == act["slug"]), act["slug"])
        self.text(wa_id, f"Switched to {name}. What should I do there?")

    def _decide(self, wa_id, user_id, ws, act, action):
        if not self._need(wa_id, user_id, ws, "approver"):
            return
        statuses = ("ready_for_approval", "blocked") if action == "approve" else ("ready_for_approval", "blocked", "scheduled", "failed")
        post = self._target(wa_id, ws, act, statuses)
        if post is None:
            options = self.apps[ws["slug"]].extensions["hq"]["store"].posts_in(statuses)
            if not options:
                return self.text(wa_id, "There is nothing to " + action + " right now.")
            listed = "\n".join(f"#{p['id']} {p['title'][:60]}" for p in options[:8])
            return self.text(wa_id, f"Which one? Write e.g. *{action} {options[0]['id']}*:\n{listed}")
        if act.get("sure"):
            return self._act(wa_id, user_id, action, ws["slug"], post["id"])
        verb = "Approve" if action == "approve" else "Reject"
        seen = f"|v{version(post)}" if action == "approve" else ""
        self.buttons(wa_id, f"{verb} #{post['id']} \"{post['title'][:80]}\"?",
                     [(f"{'ok' if action == 'approve' else 'no'}|{ws['slug']}|{post['id']}{seen}", f"Yes, {verb.lower()}"),
                      (f"cx|{ws['slug']}|{post['id']}", "No, leave it")])

    @staticmethod
    def _wall_time(pipeline, act):
        """The moment meant by "10pm" / "tomorrow at 6am" in the owner's time zone, or None when it is already past today."""
        now = pipeline.clock().astimezone(pipeline.tz())
        if act.get("date"):                                   # "28 dec", "monday": a real day
            day = WhatsAppBot._day_of(pipeline, act)
            if day is None:
                return None
            when = datetime(day.year, day.month, day.day, act["hour"], act["minute"], tzinfo=pipeline.tz())
            if when <= now:
                if "weekday" not in act["date"]:
                    return None
                when += timedelta(days=7)
            return when.astimezone(timezone.utc)
        when = now.replace(hour=act["hour"], minute=act["minute"], second=0, microsecond=0)
        if act.get("day") == "tomorrow":
            when += timedelta(days=1)
        elif when <= now:
            if act.get("day") == "today":
                return None
            when += timedelta(days=1)
        return when.astimezone(timezone.utc)

    def _do_split(self, wa_id, user_id, ws, act):
        """"41 youtube now, tiktok at 10pm": for a waiting video this approves it; for a booked one it publishes YouTube early."""
        if not self._need(wa_id, user_id, ws, "approver"):
            return
        if act.get("hour") is None:
            return self.text(wa_id, "Which time for TikTok? Write it with am or pm, like *youtube now, tiktok at 10pm*.")
        hq = self.apps[ws["slug"]].extensions["hq"]
        pipeline, store = hq["pipeline"], hq["store"]
        post = self._target(wa_id, ws, act, ("ready_for_approval", "scheduled"))
        if post is None or post["kind"] != "video" or post["status"] not in ("ready_for_approval", "scheduled"):
            return self.text(wa_id, "Which video? Write its number too, like *41 youtube now, tiktok at 10pm*.")
        if not {"youtube", "tiktok"} <= set(post["platforms"] or []):
            return self.text(wa_id, f"#{post['id']} is not set to go to both YouTube and TikTok, so nothing was changed.")
        when = self._wall_time(pipeline, act)
        if when is None:
            return self.text(wa_id, "That time has already passed today. Nothing was changed.")
        if post["status"] == "ready_for_approval":
            try:
                pipeline.set_publish_at(post["id"], when, now_first=("youtube",))
            except Exception as exc:
                return self.text(wa_id, f"Could not do that: {str(exc)[:200]}")
            return self._act(wa_id, user_id, "approve", ws["slug"], post["id"])
        self._upload_post(wa_id, user_id, ws["slug"], post["id"], "youtube")
        if pipeline.move_delivery(post["id"], "tiktok", when):
            self.text(wa_id, f"⏰ TikTok: {self._local(pipeline, when)}. Keep the computer on until then.")
        else:
            self.text(wa_id, "TikTok is already out or already handed on, so its time was not changed.")

    def _do_publish_at(self, wa_id, user_id, ws, act):
        """"approve 41 at 6am" and "schedule 41 at 6pm" both approve the video and book it for that moment."""
        if not self._need(wa_id, user_id, ws, "approver"):
            return
        if act.get("hour") is None and not (act.get("date") or act.get("day")):
            return self.text(wa_id, "Which time exactly? Write it with am or pm, like *approve 41 at 6am*.")
        hq = self.apps[ws["slug"]].extensions["hq"]
        pipeline, store = hq["pipeline"], hq["store"]
        post = self._target(wa_id, ws, act, ("ready_for_approval",))
        if post is None or post["status"] != "ready_for_approval" or post["kind"] != "video":
            waiting = [p for p in store.posts_in(("ready_for_approval",)) if p["kind"] == "video"]
            if post is not None:
                return self.text(wa_id, f"A time can be set only for a video that waits for your OK, and #{post['id']} does not.")
            if not waiting:
                return self.text(wa_id, "No video is waiting for your OK right now.")
            listed = "\n".join(f"#{p['id']} {p['title'][:60]}" for p in waiting[:8])
            return self.text(wa_id, f"Which one? Write e.g. *approve {waiting[0]['id']} at 6am*:\n{listed}")
        if act.get("hour") is None:                                     # a day but no time: show the times of that day
            day = self._day_of(pipeline, act)
            if day is None:
                return self.text(wa_id, "That day has already passed, or it is not a real date. Nothing was changed.")
            return self._pick_time(wa_id, ws["slug"], post["id"], day)
        when = self._wall_time(pipeline, act)
        if when is None:
            return self.text(wa_id, "That time has already passed. Nothing was changed.")
        return self._book(wa_id, user_id, ws["slug"], post["id"], when)         # naming a time is the OK: nothing left to tap

    def _do_pick_time(self, wa_id, user_id, ws, act):
        """"schedule 41" / "schedule it" / "pick a time": a list of days, then a list of times, then one tap to confirm."""
        if not self._need(wa_id, user_id, ws, "approver"):
            return
        store = self.apps[ws["slug"]].extensions["hq"]["store"]
        post = self._target(wa_id, ws, act, ("ready_for_approval",))
        if post is None or post["status"] != "ready_for_approval" or post["kind"] != "video":
            waiting = [p for p in store.posts_in(("ready_for_approval",)) if p["kind"] == "video"]
            if post is not None:
                return self.text(wa_id, f"A time can be set only for a video that waits for your OK, and #{post['id']} does not.")
            if not waiting:
                return self.text(wa_id, "No video is waiting for your OK right now.")
            listed = "\n".join(f"#{p['id']} {p['title'][:60]}" for p in waiting[:8])
            return self.text(wa_id, f"Which one? Write e.g. *schedule {waiting[0]['id']}*:\n{listed}")
        self._pick_day(wa_id, ws["slug"], post["id"])

    # ---- choosing a day and a time by tapping ----
    SLOT_TIMES = ("07:00", "09:00", "10:30", "12:15", "13:30", "15:00", "17:30", "19:30", "21:00", "23:00")

    @staticmethod
    def _day_of(pipeline, act):
        """The calendar day meant ("today", "tomorrow", "monday", "28 dec"), or None when it has passed or is not a real date."""
        today = pipeline.clock().astimezone(pipeline.tz()).date()
        d = act.get("date") or {}
        if act.get("day") == "tomorrow":
            return today + timedelta(days=1)
        if act.get("day") == "today":
            return today
        if "weekday" in d:
            return today + timedelta(days=(d["weekday"] - today.weekday()) % 7)
        if "month" in d:
            try:
                day = date(today.year, d["month"], d["day"])
            except ValueError:
                return None
            return day if day >= today else None
        return None

    def _list(self, wa_id, body, button, rows):
        """A tap-to-choose list. WhatsApp allows ten rows, a 20-letter button, and 24 letters in a row title."""
        rows = [{**r, "title": r["title"][:24], "description": r.get("description", "")[:72]} for r in rows[:10]]
        return self._send({"to": wa_id, "type": "interactive", "interactive": {"type": "list", "body": {"text": body[:1024]},
                                                                               "action": {"button": button[:20], "sections": [{"title": "Choose one", "rows": rows}]}}})

    def _times_for(self, pipeline, store, day):
        """The times offered on a day: the brand's own slots first among a fixed set, none already past, none beyond 30 days."""
        slots = pipeline.slots()
        times = sorted(set(self.SLOT_TIMES) | set(slots))
        for drop in ("23:00", "07:00", "21:00", "10:30", "15:00", "17:30", "13:30", "19:30"):
            if len(times) <= 10:
                break
            if drop in times and drop not in slots:
                times.remove(drop)
        now = pipeline.clock()
        taken = {t.astimezone(timezone.utc) for p in ("youtube", "tiktok") for t in store.platform_times(p)}
        out = []
        for hhmm in times:
            hour, minute = (int(x) for x in hhmm.split(":"))
            at = datetime(day.year, day.month, day.day, hour, minute, tzinfo=pipeline.tz()).astimezone(timezone.utc)
            if now + MIN_LEAD <= at <= now + timedelta(days=30):
                out.append((hhmm, at, at in taken, hhmm in slots))
        return out

    def _pick_day(self, wa_id, slug, pid):
        hq = self.apps[slug].extensions["hq"]
        pipeline, store = hq["pipeline"], hq["store"]
        today = pipeline.clock().astimezone(pipeline.tz()).date()
        rows = []
        for i in range(10):
            day = today + timedelta(days=i)
            if i == 0 and not self._times_for(pipeline, store, day):
                continue                                     # nothing left today
            name = "Today" if i == 0 else "Tomorrow" if i == 1 else day.strftime("%A")
            rows.append({"id": f"sd|{slug}|{pid}|{day:%Y%m%d}", "title": f"{name} {day.day} {day:%b}", "description": day.strftime("%A %d %B %Y")})
        post = store.get_post(pid)
        label = timezones.short_label(pipeline.zone_name())
        self._list(wa_id, f"📅 Which day should #{pid} \"{post['title'][:60]}\" go up? ({label} time)\n\nAny other day: write e.g. *approve {pid} on 3 jan at 12:15pm*.",
                   "Choose a day", rows)

    def _pick_time(self, wa_id, slug, pid, day):
        hq = self.apps[slug].extensions["hq"]
        pipeline, store = hq["pipeline"], hq["store"]
        options = self._times_for(pipeline, store, day)
        if not options:
            self.text(wa_id, "No time is left on that day (or it is more than 30 days away). Pick another day:")
            return self._pick_day(wa_id, slug, pid)
        rows = []
        for hhmm, at, taken, mine in options:
            wall = at.astimezone(pipeline.tz())
            note = "⚠ another video is already booked then" if taken else "⭐ one of your daily slots" if mine else ""
            rows.append({"id": f"st|{slug}|{pid}|{day:%Y%m%d}|{hhmm.replace(':', '')}", "title": wall.strftime("%I:%M %p").lstrip("0"), "description": note})
        label = timezones.short_label(pipeline.zone_name())
        self._list(wa_id, f"🕐 What time on {day.strftime('%A %d %B')}? ({label} time)\n\nAnother time: write e.g. *approve {pid} on {day.day} {day:%b} at 5:45pm*.", "Choose a time", rows)

    def _confirm_time(self, wa_id, slug, pid, when):
        hq = self.apps[slug].extensions["hq"]
        pipeline, post = hq["pipeline"], hq["store"].get_post(pid)
        wall = when.astimezone(pipeline.tz())
        where = " and ".join("YouTube" if p == "youtube" else p.title() for p in (post.get("platforms") or [])) or "your platforms"
        self.buttons(wa_id, f"📅 Schedule #{pid} \"{post['title'][:70]}\" for *{self._local(pipeline, when)}* ({timezones.short_label(pipeline.zone_name())} time) on {where}?\n\n"
                            "Yes approves it now; it goes up by itself at that time.",
                     [(f"sy|{slug}|{pid}|{wall:%Y%m%d}|{wall:%H%M}", "Yes, schedule"), (f"sc|{slug}|{pid}", "Pick another"), (f"cx|{slug}|{pid}", "No, leave it")])

    def _next_slot_for(self, hq):
        """The next free daily slot of the brand (two a day: 09:00 and 12:15), skipping what is already booked."""
        pipeline, store = hq["pipeline"], hq["store"]
        taken = [t for p in ("youtube", "tiktok") for t in store.platform_times(p)]
        return next_slot(pipeline.clock(), taken, pipeline.brand["slots"], pipeline.brand["daily_cap"], tz=pipeline.tz())

    def _schedule_step(self, wa_id, user_id, step, slug, pid, ymd=None, hm=None):
        """A tap on the scheduling buttons and lists: sc start, sn next best slot, sd a day, st a time, sy yes."""
        pid = int(pid)
        if not self._allowed(user_id, slug):
            return self.text(wa_id, "You cannot approve posts in that workspace.")
        hq = self.apps[slug].extensions["hq"]
        pipeline, post = hq["pipeline"], hq["store"].get_post(pid)
        if post is None or post["kind"] != "video" or post["status"] != "ready_for_approval":
            return self.text(wa_id, f"#{pid} is not waiting for your OK any more, so there is nothing to schedule.")
        if step == "sc":
            return self._pick_day(wa_id, slug, pid)
        if step == "sn":
            try:
                return self._confirm_time(wa_id, slug, pid, self._next_slot_for(hq))
            except (RuntimeError, ValueError, KeyError):
                self.text(wa_id, "I could not find a free slot. Pick a day and time instead.")
                return self._pick_day(wa_id, slug, pid)
        try:
            day = date(int(ymd[:4]), int(ymd[4:6]), int(ymd[6:8]))
            when = datetime(day.year, day.month, day.day, int(hm[:2]), int(hm[2:]), tzinfo=pipeline.tz()).astimezone(timezone.utc) if hm else None
        except (TypeError, ValueError):
            return self.text(wa_id, "That day or time is not valid. Write *schedule* and the number to start again.")
        if step == "sd":
            return self._pick_time(wa_id, slug, pid, day)
        if when is None:
            return None
        if step == "st":
            return self._confirm_time(wa_id, slug, pid, when) if when > pipeline.clock() else self.text(wa_id, "That time has already passed. Pick another one.")
        return self._book(wa_id, user_id, slug, pid, when)

    def _book(self, wa_id, user_id, slug, pid, when):
        """Approve a waiting video and book it for that moment (Pipeline.set_publish_at, then the usual approval)."""
        if not self._allowed(user_id, slug):
            return self.text(wa_id, "You cannot approve posts in that workspace.")
        pipeline = self.apps[slug].extensions["hq"]["pipeline"]
        now = pipeline.clock()
        if when <= now + timedelta(minutes=5):
            return self.text(wa_id, "That time has already passed. Nothing was changed.")
        if when - now > timedelta(days=30):
            return self.text(wa_id, "Pick a time within the next 30 days. Nothing was changed.")
        try:
            pipeline.set_publish_at(pid, when)
        except Exception as exc:
            return self.text(wa_id, f"Could not do that: {str(exc)[:200]}")
        return self._act(wa_id, user_id, "approve", slug, pid)

    def _do_approve(self, wa_id, user_id, ws, act):
        self._decide(wa_id, user_id, ws, act, "approve")

    def _do_reject(self, wa_id, user_id, ws, act):
        self._decide(wa_id, user_id, ws, act, "reject")

    def _do_upload(self, wa_id, user_id, ws, act):
        if not self._need(wa_id, user_id, ws, "approver"):
            return
        statuses = ("ready_for_approval", "scheduled", "failed")
        post = self._target(wa_id, ws, act, statuses)
        platform = act.get("platform") or "all"
        if post is None:
            options = [p for p in self.apps[ws["slug"]].extensions["hq"]["store"].posts_in(statuses) if p["kind"] == "video"]
            if not options:
                return self.text(wa_id, "There is no video waiting to be uploaded.")
            listed = "\n".join(f"#{p['id']} {p['title'][:60]}" for p in options[:8])
            return self.text(wa_id, f"Which one? Write e.g. *upload {options[0]['id']}*:\n{listed}")
        if not act.get("sure"):      # the model guessed, and an upload cannot be taken back: ask first
            where = {"tiktok": "TikTok", "youtube": "YouTube Shorts", "facebook": "Facebook"}.get(platform, "all its platforms")
            return self.buttons(wa_id, f"Upload #{post['id']} \"{post['title'][:80]}\" to {where} now?",
                                [(f"up|{ws['slug']}|{post['id']}|{platform}", "Yes, upload"), (f"cx|{ws['slug']}|{post['id']}", "No, leave it")])
        return self._upload_post(wa_id, user_id, ws["slug"], post["id"], platform)

    def _upload_post(self, wa_id, user_id, slug, pid, platform=None):
        if not self._allowed(user_id, slug):
            return self.text(wa_id, "You cannot upload posts in that workspace.")
        hq = self.apps[slug].extensions["hq"]
        pipeline, store, learner = hq["pipeline"], hq["store"], hq["learner"]
        before = store.get_post(pid)
        try:
            with self._lock:
                result = pipeline.upload_now(pid, None if platform in (None, "all") else [platform])
        except Exception as exc:
            return self.text(wa_id, f"Could not upload #{pid}: {str(exc)[:200]}")
        post = store.get_post(pid)
        published = result.get("published") or []
        if before and before["status"] == "ready_for_approval" and result["sending"]:
            learner.record("approved", post=post)
        self._remember(wa_id, slug=slug, last_post=pid)
        lines = []
        if published:
            store.log("judge", pid, "Publish now asked on WhatsApp")
            lines.append(f"▶️ #{pid} \"{post['title'][:60]}\" is public on {', '.join(published)} now.")
        if result["sending"]:
            store.log("judge", pid, "Upload asked on WhatsApp")
            lines.append(f"⬆️ Uploading #{pid} \"{post['title'][:60]}\" to {', '.join(result['sending'])}. I'll tell you here where it ends up.")
        lines += result["notes"]
        self.text(wa_id, "\n".join(lines) or f"Nothing to upload for #{pid}.")

    def _do_change(self, wa_id, user_id, ws, act):
        if not self._need(wa_id, user_id, ws, "approver"):
            return
        post = self._target(wa_id, ws, act, ("ready_for_approval", "blocked"))
        if post is None:
            return self.text(wa_id, "Which video should change? Write the number too, e.g. *change 14: shorter title*. "
                                    "Write *what's waiting* to see them.")
        self._act(wa_id, user_id, "revise", ws["slug"], post["id"], note=act["note"])

    def _do_retry(self, wa_id, user_id, ws, act):
        if not self._need(wa_id, user_id, ws, "editor"):
            return
        post = self._target(wa_id, ws, act, ("failed",))
        if post is None:
            return self.text(wa_id, "Nothing has failed, or tell me which one: *retry 14*.")
        try:
            self.apps[ws["slug"]].extensions["hq"]["pipeline"].retry(post["id"])
        except Exception as exc:
            return self.text(wa_id, f"Could not retry #{post['id']}: {str(exc)[:200]}")
        self.text(wa_id, f"🔁 Trying #{post['id']} \"{post['title'][:60]}\" again.")

    def _queue_video(self, wa_id, ws, idea_id, title, style=None):
        queue = list(self.accounts.get("wa_requests", []) or [])
        queue.append({"wa_id": wa_id, "slug": ws["slug"], "idea_id": idea_id, "at": _now_iso(self.clock), "style": style})
        self.accounts.set("wa_requests", queue)
        ahead = len(queue) - 1 + (1 if self.apps[ws["slug"]].extensions["hq"]["autopilot"].status()["busy"] else 0)
        self.text(wa_id, f"🎬 On it: \"{title[:80]}\". Toon plans it and "
                  + ("Blender renders the 3D characters (about 10 minutes)" if style == "3d" else "animates the characters")
                  + ", Echo voices it and the editors check it"
                  + (f" ({ahead} ahead of it)" if ahead else "") + ". I'll message you when it's written and send the video when it's ready.")
        if self.synchronous:
            self.work()

    def _do_make_video(self, wa_id, user_id, ws, act):
        if not self._need(wa_id, user_id, ws, "editor"):
            return
        hq = self.apps[ws["slug"]].extensions["hq"]
        topic = act.get("topic") or ""
        if not topic:
            ideas = hq["store"].list_ideas(("new",), limit=1)
            if not ideas:
                return self.text(wa_id, "What should it be about? Write e.g. *make a video about 3 tricks to sleep better*.")
            return self._queue_video(wa_id, ws, ideas[0]["id"], ideas[0]["title"], act.get("style"))
        store = hq["store"]
        meeting_id = store.create_meeting("Requested on WhatsApp", "owner", "whatsapp", topic)
        title = topic[:1].upper() + topic[1:]
        said = " ".join(str(act.get("said") or "").split())
        pitch = topic if not said or said.lower() == topic.lower() else f"{topic} (the owner's own words: \"{said[:300]}\")"
        idea_id = store.add_idea(meeting_id, title[:90], {"pitch": pitch, "why": "The owner asked for it on WhatsApp.",
                                                          "format": "photos_to_video", "by": "owner"})
        store.update_meeting(meeting_id, status="done", summary="A video the owner asked for on WhatsApp.", finished_at=_now_iso(self.clock))
        self._queue_video(wa_id, ws, idea_id, title, act.get("style"))

    def _idea_list(self, ws):
        return self.apps[ws["slug"]].extensions["hq"]["store"].list_ideas(("new",), limit=9)

    def _send_ideas(self, wa_id, slug, header=""):
        store = self.apps[slug].extensions["hq"]["store"]
        ideas = store.list_ideas(("new",), limit=9)
        if not ideas:
            return self.text(wa_id, (header + " " if header else "") + "There are no saved ideas. Write *hold a meeting about ...* or "
                                                                        "*make a video about ...*.")
        lines = "\n".join(f"{i + 1}. {d['title'][:70]}" for i, d in enumerate(ideas))
        self.text(wa_id, (header + "\n\n" if header else "") + f"💡 Ideas:\n{lines}\n\nWrite *make idea 1* (or another number) and the team makes it.")

    def _do_ideas(self, wa_id, user_id, ws, act):
        self._send_ideas(wa_id, ws["slug"])

    def _do_make_idea(self, wa_id, user_id, ws, act):
        if not self._need(wa_id, user_id, ws, "editor"):
            return
        ideas = self._idea_list(ws)
        n = act.get("idea") or 0
        if not 1 <= n <= len(ideas):
            return self.text(wa_id, f"There is no idea {n}. Write *ideas* to see the list.")
        self._queue_video(wa_id, ws, ideas[n - 1]["id"], ideas[n - 1]["title"])

    def _make_from_idea_id(self, wa_id, user_id, slug, idea_id):
        ws = next((w for w in self.accounts.my_workspaces(user_id) if w["slug"] == slug), None)
        if ws is None or not self._need(wa_id, user_id, ws, "editor"):
            return
        idea = self.apps[slug].extensions["hq"]["store"].get_idea(idea_id)
        if idea is None or idea.get("status") != "new":
            return self.text(wa_id, "That idea was already used or set aside.")
        self._queue_video(wa_id, ws, idea_id, idea["title"])

    def _do_meeting(self, wa_id, user_id, ws, act):
        if not self._need(wa_id, user_id, ws, "editor"):
            return
        team = self.apps[ws["slug"]].extensions["hq"]["team"]
        try:
            meeting_id = team.start(act.get("topic") or "", started_by="owner")
        except ValueError as exc:
            return self.text(wa_id, str(exc))
        meetings = list(self.accounts.get("wa_meetings", []) or [])
        meetings.append({"wa_id": wa_id, "slug": ws["slug"], "meeting_id": meeting_id})
        self.accounts.set("wa_meetings", meetings)
        self.text(wa_id, "🗣️ The team is meeting" + (f" about \"{act['topic'][:80]}\"" if act.get("topic") else "")
                  + ". I'll send you their ideas when they finish.")
        if self.synchronous:
            self.work()

    def _do_schedule(self, wa_id, user_id, ws, act):
        hq = self.apps[ws["slug"]].extensions["hq"]
        store, tz = hq["store"], hq["pipeline"].tz()
        rows = []
        for p in store.posts_in(("scheduled",)):
            for d in store.deliveries_for(p["id"]):
                booked = d["status"] == "inbox" and BOOKED_REF in (d.get("ref") or "")
                if (d["status"] == "scheduled" or booked) and d.get("scheduled_at"):
                    rows.append((d["scheduled_at"], p, d["platform"]))
            if p.get("kind") == "photo" and p.get("scheduled_at"):
                rows.append((p["scheduled_at"], p, "instagram"))
        if not rows:
            return self.text(wa_id, "Nothing is scheduled. Approve a video and it gets the next free slot.")
        rows.sort(key=lambda r: r[0])
        lines = []
        for at, p, platform in rows[:10]:
            when = parse_iso(at).astimezone(tz).strftime("%a %d %b, %H:%M")
            lines.append(f"• {when}: {p['title'][:50]} ({'YouTube' if platform == 'youtube' else platform.title()})")
        self.text(wa_id, "📅 Coming up:\n" + "\n".join(lines))

    def _do_results(self, wa_id, user_id, ws, act):
        learner = self.apps[ws["slug"]].extensions["hq"]["learner"]
        rows = learner.performance(limit=6)
        if not rows:
            return self.text(wa_id, "No results yet: once videos are out on YouTube for a while, I read their views every day.")
        verdict = {"hit": " 🔥 hit", "flop": " 📉 under usual"}
        lines = [f"• {(r.get('title') or 'Post #' + str(r['post_id']))[:50]}: {r['views']:,} views, {r['likes']:,} likes"
                 + verdict.get(r.get("judged") or "", "") for r in rows]
        self.text(wa_id, "📊 Your best videos:\n" + "\n".join(lines))

    def _do_autopilot(self, wa_id, user_id, ws, act):
        auto = self.apps[ws["slug"]].extensions["hq"]["autopilot"]
        change = {k: act[k] for k in ("on", "per_day", "hour", "style") if k in act}
        if change:
            if not self._need(wa_id, user_id, ws, "owner"):
                return
            try:
                auto.set_config(change)
            except ValueError as exc:
                return self.text(wa_id, str(exc))
        st = auto.status()
        self.text(wa_id, (f"🤖 Autopilot is {'ON' if st['on'] else 'OFF'}" + (f": {st['per_day']} a day from {st['hour']:02d}:00" if st["on"] else "")
                          + f", {'animated characters' if st.get('style', 'animated') == 'animated' else 'drawn cards'}"
                          + f". Made today: {st['made_today']}. Waiting for you: {st['waiting']}."
                          + ("" if change else " Write *autopilot off*, *autopilot 2 a day* or *autopilot at 9am* to change it.")))

    def _do_health(self, wa_id, user_id, ws, act):
        hq = self.apps[ws["slug"]].extensions["hq"]
        st, auto = self.status(), hq["autopilot"].status()
        from . import tunnel
        tun = tunnel.status()
        problems = [e for e in hq["store"].events(limit=40) if e.get("level") == "error"][:2]
        lines = [f"{'✅' if tun['up'] else '❌'} WhatsApp link (tunnel): {'up' if tun['up'] else 'down: ' + tun['why']}",
                 f"{'✅' if auto['writer'] == 'gemini' else '⚠️'} AI writer: {'Gemini' if auto['writer'] == 'gemini' else 'rules only (no Gemini right now)'}",
                 f"🤖 Autopilot: {'on' if auto['on'] else 'off'}, {auto['waiting']} waiting for you",
                 f"🎬 Video requests in line: {st['queue']}"]
        if st["last_error"]:
            lines.append(f"⚠️ Last WhatsApp problem ({st['last_error'].get('at', '')[:16].replace('T', ' ')}): {st['last_error'].get('error', '')[:120]}")
        for e in problems:
            lines.append(f"⚠️ {e.get('message', '')[:140]}")
        for f in hq["lookout"].inspect()["findings"][:3]:
            lines.append(f"🔭 {f['text'][:200]}")
        self.text(wa_id, "🩺 Agent HQ health\n" + "\n".join(lines))
