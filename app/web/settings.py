"""The owner's settings: time zone, spacing, notifications, how approved videos go out, and the platform keys."""
from .. import onboarding, timezones
from ..platforms import PLATFORMS
from ..platforms import check_keys
from ..platforms import set_keys
from flask import abort
from flask import jsonify
from flask import request


def register(app, c):
    buffer, clients, guarded, store = c.buffer, c.clients, c.guarded, c.store

    @app.get("/api/onboarding")
    @guarded
    def setup_steps():
        return jsonify(onboarding.summary(c.hq, c.accounts, c.workspace))

    @app.get("/api/comment-drafts")
    @guarded
    def comment_drafts():
        """Comments on your YouTube videos with a draft reply each (app/comments.py). Reading only; a reply is sent by /send."""
        cm = c.hq["comments"]
        return jsonify(drafts=cm.pending(), last=store.get_setting("comments_last", ""))

    @app.post("/api/comment-drafts/refresh")
    @guarded
    def comment_refresh():
        return jsonify(new=len(c.hq["comments"].fetch()), drafts=c.hq["comments"].pending())

    @app.post("/api/comment-drafts/<int:number>/send")
    @guarded
    def comment_send(number):
        who = (c.accounts.user(request.environ.get("hq.user_id")) or {}).get("email", "") if c.accounts and request.environ.get("hq.user_id") else "owner"
        d = c.hq["comments"].send(number, (request.get_json(silent=True) or {}).get("text") or None, who=who or "owner")
        return jsonify(ok=True, draft=d)

    @app.post("/api/comment-drafts/<int:number>/skip")
    @guarded
    def comment_skip(number):
        return jsonify(ok=True, draft=c.hq["comments"].skip(number))

    @app.get("/api/checkup")
    @guarded
    def checkup_view():
        """Asks every real service whether it still works (read-only, about 20 seconds). See app/checkup.py."""
        from .. import checkup
        rows = c.hq["checkup"].run()
        return jsonify(rows=rows, text=checkup.text(rows))

    @app.get("/api/timing")
    @guarded
    def timing_view():
        """The best posting hours from the channel's own results (app/timing.py), for the Schedule screen."""
        t = c.hq["timing"]
        return jsonify(analysis=t.analyse(), text=t.text(), auto=store.get_setting("auto_times", False) is True,
                       changed=bool(store.get_setting("slots_override")))

    @app.post("/api/settings/time_zone")
    @guarded
    def set_time_zone():
        name = timezones.check(str((request.get_json(silent=True) or {}).get("zone", "")))
        store.set_setting("time_zone", name)
        store.log("clock", None, f"Time zone set to {timezones.ZONES[name][0]}")
        return jsonify(time_zone=name)

    @app.post("/api/platforms/<platform>/keys")
    @guarded
    def save_platform_keys(platform):
        if platform not in PLATFORMS:
            abort(404)
        if platform == "facebook":
            raise ValueError("Facebook has no app keys: it goes through Buffer. Paste your Buffer API key on its card instead.")
        body = request.get_json(silent=True) or {}
        key_id, secret = check_keys(platform, body.get("id", ""), body.get("secret", ""))
        keys = store.get_setting("platform_keys", {}) or {}
        keys[platform] = {"id": key_id, "secret": secret}
        store.set_setting("platform_keys", keys)
        set_keys(clients[platform], key_id, secret)
        store.log("postie", None, f"Owner added the {PLATFORMS[platform]} app keys")
        return jsonify(ok=True, configured=clients[platform].configured)

    # one Buffer key carries TikTok and Facebook: /api/buffer is the neutral address, the tiktok ones are kept for the older page
    @app.post("/api/buffer")
    @app.post("/api/platforms/tiktok/buffer")
    @guarded
    def connect_buffer():
        names = buffer.connect((request.get_json(silent=True) or {}).get("key", ""))
        store.log("postie", None, f"Buffer connected ({names}): videos go out public, with the caption and hashtags")
        return jsonify(buffer.status())

    @app.post("/api/buffer/refresh")
    @guarded
    def refresh_buffer():
        names = buffer.refresh()
        store.log("postie", None, f"Buffer checked again: {names}")
        return jsonify(buffer.status())

    @app.post("/api/buffer/remove")
    @app.post("/api/platforms/tiktok/buffer/remove")
    @guarded
    def remove_buffer():
        buffer.forget()
        store.log("postie", None, "Buffer disconnected: TikTok goes through the TikTok app connection again, Facebook stops")
        return jsonify(buffer.status())

    @app.post("/api/settings/upload_gap")
    @guarded
    def set_upload_gap():
        try:
            hours = min(max(float((request.get_json(silent=True) or {}).get("hours", 0)), 0.0), 24.0)
        except (TypeError, ValueError):
            raise ValueError("The spacing must be a number of hours (0 to 24).") from None
        store.set_setting("upload_gap_hours", hours)
        store.log("clock", None, f"Uploads to the same platform are now at least {hours:g} h apart" if hours else "Uploads are no longer spaced out")
        return jsonify(upload_gap_hours=hours)

    @app.post("/api/settings/notify")
    @guarded
    def set_notify():
        on = bool((request.get_json(silent=True) or {}).get("on"))
        store.set_setting("notify", on)
        return jsonify(notify=on)

    @app.post("/api/settings/tiktok_by_hand")
    @guarded
    def set_tiktok_by_hand():
        on = bool((request.get_json(silent=True) or {}).get("on"))
        store.set_setting("tiktok_by_hand", on)
        store.log("postie", None, "TikTok: approved videos now wait for you to schedule them in TikTok Studio" if on
                  else "TikTok: approved videos are sent through the TikTok app connection again")
        return jsonify(tiktok_by_hand=on)

    @app.post("/api/settings/post_on_approve")
    @guarded
    def set_post_on_approve():
        on = bool((request.get_json(silent=True) or {}).get("on"))
        store.set_setting("post_on_approve", on)
        store.log("clock", None, "Approved videos now go out right away" if on else "Approved videos now wait for the posting times")
        return jsonify(post_on_approve=on)

    @app.post("/api/settings/youtube_books")
    @guarded
    def set_youtube_books():
        on = bool((request.get_json(silent=True) or {}).get("on"))
        store.set_setting("youtube_books", on)
        store.log("postie", None, "YouTube: later videos are uploaded early and YouTube publishes them at their time" if on
                  else "YouTube: videos are uploaded when their time comes (this computer must be on). Already booked ones stay booked")
        return jsonify(youtube_books=on)
