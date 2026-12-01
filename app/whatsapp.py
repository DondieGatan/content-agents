"""Approve from your phone on WhatsApp (Meta's official WhatsApp Business Cloud API; no unofficial WhatsApp Web tricks).

How it works:
  * the admin pastes the WhatsApp app's keys once (access token, phone number ID, app secret) and sets the webhook in Meta's
    dashboard to <public address>/webhooks/whatsapp with the verify token shown in Agent HQ (a free tunnel such as ngrok gives the
    laptop a public address);
  * each person links their number by sending "LINK 123456" (the code from their Account screen) to the business number;
  * when a video is ready, everyone who may approve it gets it with three buttons: Approve, Reject, Change. "Change" asks what to
    change; the next message is the note for the team. "hi" or "status" sends everything that waits.
WhatsApp lets a business answer freely for 24 hours after the person last wrote. Outside that window Agent HQ keeps the videos and
sends them as soon as you write again (an approved message template can be set to nudge you, if you want that).

Every webhook call is checked against the app secret (X-Hub-Signature-256) and only linked numbers can act, with their own role."""
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time

import requests

from .accounts import RANK

GRAPH = "https://graph.facebook.com/v21.0"
WINDOW = 24 * 3600 - 300
MAX_VIDEO = 15 * 1024 * 1024        # WhatsApp's limit for a video is 16 MB


class WhatsAppBot:
    def __init__(self, accounts, apps, http=None, clock=time.time):
        self.accounts, self.apps, self.http, self.clock = accounts, apps, http or requests, clock
        self.waiting_note = {}               # wa_id -> (workspace, post id) after "Change"
        self._lock = threading.Lock()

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
                "has_secret": bool(k["secret"]), "verify_token": k["verify"], "webhook_path": "/webhooks/whatsapp"}

    def start(self):
        pass   # WhatsApp calls us (the webhook); nothing to poll

    # ---- sending ----
    def _send(self, payload):
        k = self._keys()
        if not (k["token"] and k["phone_id"]):
            return None
        r = self.http.post(f"{GRAPH}/{k['phone_id']}/messages", json={"messaging_product": "whatsapp", **payload},
                           headers={"Authorization": f"Bearer {k['token']}"}, timeout=30)
        return r.json() if r.status_code == 200 else None

    def _upload(self, path, mime):
        k = self._keys()
        with open(path, "rb") as f:
            r = self.http.post(f"{GRAPH}/{k['phone_id']}/media", data={"messaging_product": "whatsapp", "type": mime},
                               files={"file": (os.path.basename(path), f, mime)}, headers={"Authorization": f"Bearer {k['token']}"}, timeout=120)
        return r.json().get("id") if r.status_code == 200 else None

    def text(self, wa_id, body):
        return self._send({"to": wa_id, "type": "text", "text": {"body": body[:4000]}})

    def _open(self, wa_id):
        return self.clock() - (self.accounts.get("wa_last_in", {}) or {}).get(wa_id, 0) < WINDOW

    def send_post(self, wa_id, slug, post):
        """The video (or its thumbnail) with Approve / Reject / Change buttons."""
        hq = self.apps[slug].extensions["hq"]
        media_dir = hq["media_dir"]
        pid = post["id"]
        seo = post.get("seo") or {}
        cap = ((seo.get("tiktok") or {}).get("caption") or post.get("caption") or "")[:600]
        name = self.accounts.workspace(slug)["name"] if self.accounts.workspace(slug) else slug
        header = None
        video, thumb = os.path.join(media_dir, f"{pid}_video.mp4"), os.path.join(media_dir, f"{pid}_thumb.jpg")
        if os.path.exists(video) and os.path.getsize(video) <= MAX_VIDEO:
            mid = self._upload(video, "video/mp4")
            header = {"type": "video", "video": {"id": mid}} if mid else None
        if header is None and os.path.exists(thumb):
            mid = self._upload(thumb, "image/jpeg")
            header = {"type": "image", "image": {"id": mid}} if mid else None
        body = f"*{name}*: {post['title']}\n\n{cap}".strip()[:1000]
        buttons = [{"type": "reply", "reply": {"id": f"ok|{slug}|{pid}", "title": "Approve"}},
                   {"type": "reply", "reply": {"id": f"no|{slug}|{pid}", "title": "Reject"}},
                   {"type": "reply", "reply": {"id": f"ch|{slug}|{pid}", "title": "Change"}}]
        interactive = {"type": "button", "body": {"text": body}, "action": {"buttons": buttons}}
        if header:
            interactive["header"] = header
        return self._send({"to": wa_id, "type": "interactive", "interactive": interactive})

    def notify(self, slug, ready, failed):
        """New posts that need someone: sent now to each linked approver whose chat window is open, kept for the others."""
        if not self.status()["ready"]:
            return
        pending = self.accounts.get("wa_pending", {}) or {}
        for wa_id in self.accounts.chats_for(slug):
            if self._open(wa_id):
                for p in ready:
                    self.send_post(wa_id, slug, p)
                for p in failed:
                    self.text(wa_id, f"Something needs a look in {slug}: {p['title']}: {(p.get('error') or p['status'])[:200]}")
            else:
                pending[wa_id] = sorted(set(pending.get(wa_id, [])) | {f"{slug}|{p['id']}" for p in ready})
        self.accounts.set("wa_pending", pending)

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
            self.text(wa_id, "Nothing is waiting for you right now. I'll send new videos here as soon as they are ready.")
        return sent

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
                for msg in (change.get("value") or {}).get("messages", []) or []:
                    try:
                        self._message(msg)
                    except Exception:   # one bad message must not stop the others
                        pass

    def _message(self, msg):
        wa_id = str(msg.get("from", ""))
        if not wa_id:
            return
        last = self.accounts.get("wa_last_in", {}) or {}
        last[wa_id] = self.clock()
        self.accounts.set("wa_last_in", last)
        text = ((msg.get("text") or {}).get("body") or "").strip()
        m = re.match(r"(?i)^link\s+(\d{6})$", text)
        if m:
            uid = self.accounts.pair_chat(m.group(1), wa_id)
            self.text(wa_id, "Linked! I'll send videos here for you to approve. Write 'hi' any time to see what's waiting."
                      if uid else "That code did not work (it lasts 15 minutes). Make a new one on your Account screen in Agent HQ.")
            return
        user_id = self.accounts.user_by_chat(wa_id)
        if user_id is None:
            return                                   # an unknown number: no answer, nothing done
        if msg.get("type") == "interactive":
            reply = (msg.get("interactive") or {}).get("button_reply") or {}
            return self._button(wa_id, user_id, reply.get("id", ""))
        if wa_id in self.waiting_note and text:
            slug, pid = self.waiting_note.pop(wa_id)
            return self._act(wa_id, user_id, "revise", slug, pid, note=text)
        if text:   # "hi", "status", anything: what waits for you
            self.send_waiting(wa_id, user_id)

    def _button(self, wa_id, user_id, data):
        m = re.match(r"^(ok|no|ch)\|([a-z0-9-]{2,31})\|(\d+)$", data)
        if not m:
            return
        what, slug, pid = m.group(1), m.group(2), int(m.group(3))
        if what == "ch":
            if not self._allowed(user_id, slug):
                return self.text(wa_id, "You cannot change posts in that workspace.")
            self.waiting_note[wa_id] = (slug, pid)
            return self.text(wa_id, "What should change? Write it in one message and the team will redo it.")
        return self._act(wa_id, user_id, "approve" if what == "ok" else "reject", slug, pid)

    def _allowed(self, user_id, slug):
        return slug in self.apps and RANK.get(self.accounts.role(user_id, slug) or "", -1) >= RANK["approver"]

    def _act(self, wa_id, user_id, action, slug, pid, note=""):
        if not self._allowed(user_id, slug):
            return self.text(wa_id, "You cannot approve posts in that workspace.")
        hq = self.apps[slug].extensions["hq"]
        pipeline, store, learner = hq["pipeline"], hq["store"], hq["learner"]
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
        store.log("judge", pid, f"{'Approved' if action == 'approve' else 'Rejected' if action == 'reject' else 'Changes asked'} on WhatsApp")
        self.text(wa_id, {"approve": f"✅ Approved: {post['title']}. It goes out on schedule.",
                          "reject": f"❌ Rejected: {post['title']}.",
                          "revise": f"✏️ Sent to the team: \"{note[:120]}\". You'll get the new version here."}[action])
