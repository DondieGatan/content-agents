"""What the hub routes share: who may call, the session, and the answer to an account error."""
import types

from flask import jsonify, request, session
from .. import pictures
from ..accounts import AccountError
from ..onboarding import DEFAULT_VOICE


LOCAL = ("127.0.0.1", "::1")
TEMPLATE_BRAND = {"name": "", "handle": "", "location": "", "voice": DEFAULT_VOICE, "call_to_action": "Follow for more!",
                  "tagline": "", "caption_emoji": [], "currency": "", "drinks": [], "other_prices": [], "hashtags": [], "max_hashtags": 5,
                  "max_emojis": 2, "max_chars": 300, "banned_phrases": ["guaranteed", "click the link", "100% real"], "time_zone": "Asia/Dubai",
                  "slots": ["12:00", "18:30"], "daily_cap": 2,
                  "video": {"max_seconds": 60, "hard_max_seconds": 180, "min_seconds": 3, "jump_cuts": True, "silence_db": -35,
                            "min_silence": 0.6, "loudness": -14},
                  "seo": {"keywords": [], "topics": []},
                  "platforms": {"tiktok": {"slots": ["12:30", "19:00"], "daily_cap": 2}, "youtube": {"slots": ["17:00"], "daily_cap": 1},
                                "facebook": {"slots": ["20:00"], "daily_cap": 1, "max_hashtags": 5}}}


def make_helpers(self, hub, acc, admin_key):

    @hub.before_request
    def only_here():
        if request.path == "/webhooks/whatsapp":
            return None                   # WhatsApp itself calls this; every call is checked by its signature below
        if not admin_key and request.remote_addr not in LOCAL:
            return jsonify(error="Not allowed."), 403
        if request.method != "GET" and request.headers.get("X-Requested-With") != "agent-hq":
            return jsonify(error="Not allowed."), 403

    def start_session(uid):
        session.clear()
        session.permanent = True
        session["uid"], session["v"] = uid, acc.session_version(uid)

    def me():
        uid = acc.session_user(session)
        return acc.user(uid) if uid else None

    def need_user():
        u = me()
        if not u:
            raise AccountError("Sign in first.")
        return u

    def need_admin():
        u = need_user()
        if not u["admin"]:
            raise AccountError("Only the admin can do that.")
        return u

    @hub.errorhandler(AccountError)
    def _acc(err):
        msg = str(err)
        return jsonify(error=msg, code_needed=msg == "CODE_NEEDED"), 401 if msg in ("Sign in first.", "CODE_NEEDED") else 400

    def pictures_status():
        account, token = pictures.cloudflare_keys(acc)
        return {"ready": bool(account and token), "has_account": bool(account), "has_token": bool(token)}
    return types.SimpleNamespace(me=me, need_user=need_user, need_admin=need_admin, start_session=start_session, pictures_status=pictures_status)
