"""The dashboard page, its state, the health check, the pictures and videos, and how errors are answered."""
from .. import timezones
from ..agents import AGENTS
from ..editor import BadImage
from ..editor import media_path
from ..pipeline import WorkflowError
from ..pipeline import video_files
from ..platforms import PLATFORMS
from ..poster import PostError
from flask import abort
from flask import jsonify
from flask import redirect
from flask import request
from flask import send_file
from flask import send_from_directory
import os


def register(app, c):
    accounts, autopilot, board, brand, buffer, cfg, chief, clients, echo, guarded, heartbeat, learner, library, lookout, me_info, media_dir, mode, notifier, pipeline, poster, signed_in, store, team = c.accounts, c.autopilot, c.board, c.brand, c.buffer, c.cfg, c.chief, c.clients, c.echo, c.guarded, c.heartbeat, c.learner, c.library, c.lookout, c.me_info, c.media_dir, c.mode, c.notifier, c.pipeline, c.poster, c.signed_in, c.store, c.team

    @app.errorhandler(WorkflowError)
    def _workflow(err):
        return jsonify(error=str(err)), 409

    @app.errorhandler(BadImage)
    @app.errorhandler(ValueError)
    def _bad(err):
        return jsonify(error=str(err)), 400

    @app.errorhandler(401)
    def _401(_):
        return jsonify(error="A valid admin key is required."), 401

    @app.errorhandler(403)
    def _403(_):
        return jsonify(error="Not allowed."), 403

    @app.errorhandler(404)
    def _404(_):
        return jsonify(error="Not found."), 404

    @app.errorhandler(413)
    def _413(_):
        return jsonify(error="That upload is too large (8 MB for a photo, 200 MB for a video or a set of photos)."), 413

    @app.errorhandler(PostError)
    def _post_error(err):
        return jsonify(error=str(err)), 502

    # ---- pages and data ----------------------------------------------------------------------------------------
    @app.get("/")
    def index():
        if accounts is not None and not signed_in():
            return redirect(f"/login?next={request.script_root}/")
        return send_from_directory(app.static_folder, "index.html")

    @app.get("/api/state")
    @guarded
    def state():
        counts = store.counts()
        snapshot = board.snapshot()
        needs_you = counts.get("ready_for_approval", 0) + counts.get("blocked", 0)
        agents = [{**a, **snapshot[a["key"]]} for a in AGENTS]
        posts = store.list_posts(40)
        for p in posts:
            if p["kind"] == "video":
                p["deliveries"] = [{k: d[k] for k in ("platform", "status", "scheduled_at", "posted_at", "ref", "error")}
                                   for d in store.deliveries_for(p["id"])]
        paused = pipeline.paused_platforms()
        platforms = {}
        for key, label in PLATFORMS.items():
            conn = store.get_connection(key)
            platforms[key] = {"label": label, "connected": bool(conn), "account": conn["account"] if conn else "",
                              "problem": store.connection_problem(key) if conn else "",
                              "configured": clients[key].configured, "paused": paused.get(key, ""),
                              "mode": mode, "redirect_uri": clients[key].redirect_uri, "privacy": clients[key].privacy}
        platforms["tiktok"]["buffer"] = buffer.status("tiktok")
        platforms["facebook"]["buffer"] = buffer.status("facebook")        # Facebook has no sign-in of its own: only Buffer carries it
        return jsonify(
            brand={"name": brand["name"], "handle": brand["handle"], "slots": pipeline.slots(), "daily_cap": brand["daily_cap"],
                   "max_seconds": brand.get("video", {}).get("max_seconds", 60),
                   "platform_slots": {k: v.get("slots", []) for k, v in brand.get("platforms", {}).items()},
                   "platform_caps": {k: v.get("daily_cap", brand["daily_cap"]) for k, v in brand.get("platforms", {}).items()},
                   "time_zone": {"name": pipeline.zone_name(), "label": timezones.ZONES[timezones.check(pipeline.zone_name())][0],
                                 "short": timezones.short_label(pipeline.zone_name()), "offset": timezones.ZONES[pipeline.zone_name()][1]},
                   "time_zones": timezones.listing(), "post_on_approve": pipeline.post_on_approve(),
                   "upload_gap_hours": pipeline.upload_gap(), "tiktok_by_hand": pipeline.tiktok_by_hand(),
                   "youtube_books": pipeline.youtube_books(), "youtube_can_book": bool(getattr(pipeline.video_posters.get("youtube"), "can_book", False)),
                   "notify": notifier.on},
            autopilot=autopilot.status(), music=library.catalog(),
            learning={"lessons": len(learner.lessons()), "decisions": learner._count()},
            poster=poster.name, video_posting=mode, ai=bool(cfg["GEMINI_API_KEY"] or cfg["GENERATE"]),
            me=me_info(),
            voice=echo.available, voice_engine=echo.engine, agents=agents, counts=counts,
            needs_you=needs_you, posts=posts, events=store.events(40), platforms=platforms, chief=chief.last, lookout=lookout.last, team=team.state(),
            health=heartbeat.snapshot(),
        )

    @app.get("/api/health")
    @guarded
    def health():
        """Is the timer running, and how did each recurring job last go?"""
        return jsonify(heartbeat.snapshot())

    @app.get("/api/media/<int:post_id>/<kind>")
    @guarded
    def media(post_id, kind):
        if kind in ("video", "thumbnail", "cover"):
            path = video_files(media_dir, post_id)[kind]
            mime = "video/mp4" if kind == "video" else "image/jpeg"
        else:
            try:
                path = media_path(media_dir, post_id, kind)
            except ValueError:
                abort(404)
            mime = "image/jpeg"
        if not os.path.exists(path):
            abort(404)
        return send_file(path, mimetype=mime, max_age=0 if kind != "video" else 60, conditional=True)

    @app.post("/api/tick")
    @guarded
    def tick():
        return jsonify(posted=pipeline.tick())
