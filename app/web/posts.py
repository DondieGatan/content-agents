"""Making posts (a photo, a video, a set of photos), the owner's decisions on a post, and translating one."""
from .. import montage
from .. import trace
from flask import abort
from flask import jsonify
from flask import request


def register(app, c):
    guarded, learner, pipeline, store, translator = c.guarded, c.learner, c.pipeline, c.store, c.translator

    def who():
        """The person behind this request, for the audit trail."""
        user = c.signed_in()
        return (user or {}).get("email") or ("admin key" if request.headers.get("X-Admin-Key") else "this computer")

    # ---- actions -----------------------------------------------------------------------------------------------
    @app.post("/api/posts")
    @guarded
    def create_post():
        if (request.content_length or 0) > 9 * 1024 * 1024:  # photos keep their own, smaller limit
            abort(413)
        upload = request.files.get("image")
        if upload is None:
            raise ValueError("Choose a photo to upload.")
        post_id = pipeline.submit(request.form.get("title", ""), request.form.get("brief", ""), upload.read())
        return jsonify(id=post_id), 202

    @app.post("/api/videos")
    @guarded
    def create_video():
        upload = request.files.get("video")
        if upload is None:
            raise ValueError("Choose a video to upload.")
        settings = {"hook": request.form.get("hook", "")}
        if request.form.get("jump_cuts") in ("0", "1"):
            settings["jump_cuts"] = request.form["jump_cuts"] == "1"
        if request.form.get("max_seconds"):
            settings["max_seconds"] = request.form["max_seconds"]
        if request.form.get("highlights") in ("0", "1"):
            settings["highlights"] = request.form["highlights"] == "1"
        if request.form.get("music"):
            settings["music"] = request.form["music"]
        if request.form.get("labels"):
            settings["labels"] = request.form["labels"]
        for key in ("look", "voiceover", "voice", "tone"):
            if request.form.get(key):
                settings[key] = request.form[key]
        post_id = pipeline.submit_video(request.form.get("title", ""), request.form.get("brief", ""), upload.read(),
                                        request.form.getlist("platforms"), settings)
        return jsonify(id=post_id), 202

    @app.post("/api/montages")
    @guarded
    def create_montage():
        photos = request.files.getlist("photos")
        if len(photos) < 2:
            raise ValueError("Choose at least 2 photos.")
        if len(photos) > montage.MAX_PHOTOS:
            raise ValueError(f"Choose at most {montage.MAX_PHOTOS} photos.")
        texts = request.form.getlist("texts")
        if len(texts) == 1:  # one line per photo, from a text box
            texts = texts[0].splitlines()
        narration = request.form.getlist("narration")
        if len(narration) == 1:  # one line per photo, from a text box
            narration = [n for n in narration[0].splitlines() if n.strip()]
        post_id = pipeline.submit_montage(request.form.get("title", ""), request.form.get("brief", ""), [f.read() for f in photos],
                                          texts, request.form.getlist("platforms"), request.form.get("sound", "beat"), narration,
                                          request.form.get("captions", "lines"), request.form.get("voice", ""),
                                          request.form.get("tone", "normal"),
                                          keep={k: request.form.get(k) for k in ("characters", "style", "hook_kind")})
        return jsonify(id=post_id), 202

    @app.post("/api/posts/<int:post_id>/translate")
    @guarded
    def translate_post(post_id):
        code = str((request.get_json(silent=True) or {}).get("language", ""))
        return jsonify(id=pipeline.submit_translation(post_id, code, translator)), 202

    def action(name):
        @app.post(f"/api/posts/<int:post_id>/{name}", endpoint=name)
        @guarded
        def run(post_id):
            body = request.get_json(silent=True) or {}
            title = (store.get_post(post_id) or {}).get("title", "")[:60]
            if name == "approve":
                pipeline.approve(post_id)
            elif name == "revise":
                pipeline.revise(post_id, body.get("note", ""))
            elif name == "caption":
                pipeline.edit_caption(post_id, body.get("caption", ""))
            elif name == "reject":
                pipeline.reject(post_id)
            elif name == "publish_at":
                pipeline.publish_at_local(post_id, body.get("at"))
            elif name == "retry":
                pipeline.retry(post_id)
            elif name == "recut":
                pipeline.recut(post_id, body.get("settings") or {})
            elif name == "thumbnail":
                pipeline.pick_thumbnail(post_id, body.get("at"))
            elif name == "seo":
                pipeline.edit_seo(post_id, body.get("seo") or {})
            elif name == "posted":
                pipeline.mark_posted(post_id, body.get("links") or {})
            elif name == "finish":
                pipeline.finish(post_id)
            elif name == "remove":
                pipeline.remove_post(post_id)
                store.log("owner", post_id, f"Removed #{post_id} {title}", actor=who())
                return jsonify(ok=True, removed=post_id)
            store.log("owner", post_id, f"{name.replace('_', ' ').capitalize()} #{post_id} {title}", actor=who())
            learned = {"approve": "approved", "reject": "rejected", "revise": "revised", "caption": "edited", "seo": "edited",
                       "posted": "posted"}.get(name)
            if learned:   # the team learns from every decision the owner makes
                try:
                    learner.record(learned, post=store.get_post(post_id), note=body.get("note", "") if name == "revise" else "")
                except Exception:
                    trace.note("learner record")
            return jsonify(ok=True, post=store.get_post(post_id))
        return run

    for n in ("approve", "publish_at", "revise", "caption", "reject", "retry", "recut", "thumbnail", "seo", "posted", "finish", "remove"):
        action(n)

    @app.get("/api/audit")
    @guarded
    def audit():
        """Who did what, as JSON or (with ?format=csv) a file the owner can keep: every approve, reject, edit and removal by a person."""
        rows = store.audit(request.args.get("limit", 500, type=int))
        if request.args.get("format") != "csv":
            return jsonify(audit=rows)
        import csv
        import io
        out = io.StringIO()
        w = csv.writer(out)
        w.writerow(["time (UTC)", "person", "post", "what"])
        for r in rows:
            w.writerow([r["ts"], r["actor"], r["post_id"] or "", ("'" if str(r["message"])[:1] in "=+-@" else "") + r["message"]])   # no formula injection
        return app.response_class(out.getvalue(), mimetype="text/csv", headers={"Content-Disposition": "attachment; filename=audit.csv"})
