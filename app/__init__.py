"""Agent HQ: small agents that turn a photo or a raw video clip into scheduled social posts (Instagram-style photos through a webhook,
TikTok and YouTube Shorts videos), with a manager agent watching the team and a person approving every post before anything goes out."""
import base64
import hmac
import json
import os
import secrets
import threading
import time
from functools import wraps

from datetime import timedelta

from flask import Flask, abort, jsonify, redirect, request, send_file, send_from_directory, session

from .accounts import RANK, required_role
from .agents import AGENTS, AgentBoard
from .captioner import Captioner
from . import engage, montage, music, prompts
from .characters import Cast
from .autopilot import Autopilot
from .buffer import Buffer
from .local_ai import MODEL as LOCAL_MODEL, LocalWriter
from .learning import YT_ID, Learner
from .transcribe import Transcriber
from .notify import Notifier
from .chief import Chief
from .lookout import Lookout
from .editor import BadImage, media_path
from .pipeline import Pipeline, WorkflowError, video_files
from .platforms import PLATFORMS, DryRunVideo, TikTok, WebhookVideo, YouTube, new_oauth_state, check_keys, set_keys
from .poster import DryRunPoster, PostError, WebhookPoster
from .seo import Scout
from . import timezones
from .teamroom import TeamRoom
from .trends import Trends
from .translator import Translator
from .voiceover import LANGUAGES, TONES, Echo, VoiceError, kokoro_ready, voice_catalog
from .pictures import ImageUnavailable, Pictures, cloudflare_keys
from .security import protect
from .store import Store, iso, utcnow

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def create_app(config=None):
    cfg = {
        "DATA_DIR": os.path.join(ROOT, "data"),
        "BRAND_FILE": os.environ.get("BRAND_FILE") or os.path.join(ROOT, "brand", "pixel.json"),
        "GEMINI_API_KEY": os.environ.get("GEMINI_API_KEY", ""),
        "LOCAL_MODEL": os.environ.get("LOCAL_MODEL") or LOCAL_MODEL,    # backup writer in Ollama; "off" turns it off
        "LOCAL_HTTP": None,
        "POSTER": os.environ.get("POSTER", "dry-run"),
        "WEBHOOK_URL": os.environ.get("WEBHOOK_URL", ""),
        "WEBHOOK_SECRET": os.environ.get("WEBHOOK_SECRET", ""),
        "ADMIN_KEY": os.environ.get("ADMIN_KEY", ""),
        "SYNC": False,
        "CLOCK": utcnow,
        "GENERATE": None,
        "GENERATE_SEO": None,
        "GENERATE_VOICE": None,
        "GENERATE_TRANSLATE": None,
        "GENERATE_TEAM": None,
        "GENERATE_IMAGE": None,
        "LOCATE_MOUTH": None,
        "VOICE": os.environ.get("VOICE", ""),
        "VOICE_ENGINE": os.environ.get("VOICE_ENGINE", ""),
        "VOICE_SPEED": float(os.environ.get("VOICE_SPEED", "1.1") or 1.1),
        "ALLOW_HTTP_WEBHOOK": False,
        "VIDEO_POSTING": os.environ.get("VIDEO_POSTING", "dry-run"),
        "APP_URL": os.environ.get("APP_URL", "http://127.0.0.1:5057").rstrip("/"),
        "YOUTUBE_CLIENT_ID": os.environ.get("YOUTUBE_CLIENT_ID", ""),
        "YOUTUBE_CLIENT_SECRET": os.environ.get("YOUTUBE_CLIENT_SECRET", ""),
        "YOUTUBE_PRIVACY": os.environ.get("YOUTUBE_PRIVACY", "private"),
        "TIKTOK_CLIENT_KEY": os.environ.get("TIKTOK_CLIENT_KEY", ""),
        "TIKTOK_CLIENT_SECRET": os.environ.get("TIKTOK_CLIENT_SECRET", ""),
        "TIKTOK_REDIRECT_URI": os.environ.get("TIKTOK_REDIRECT_URI", ""),
        "TIKTOK_PRIVACY": os.environ.get("TIKTOK_PRIVACY", "SELF_ONLY"),
        "HTTP": None,
        "NOTIFY_SEND": None,
        "EAR": os.environ.get("EAR", "on") != "off",
        "ACCOUNTS": None,       # app/accounts.Accounts when the hub runs this workspace: then every call needs a signed-in member
        "WORKSPACE": "main",
        "SECRET_KEY": None,
        "OAUTH_ROUTES": None,   # shared with the other workspaces: which one started a TikTok/YouTube sign-in
        "ALLOW_REMOTE": os.environ.get("ALLOW_REMOTE", "") == "1",   # Proof listens to every video (speech to text, on this computer)
        "TRANSCRIBE": None,
    }
    cfg.update(config or {})

    app = Flask(__name__, static_folder=os.path.join(ROOT, "static"), static_url_path="/static")
    app.config["MAX_CONTENT_LENGTH"] = 210 * 1024 * 1024
    app.secret_key = cfg["SECRET_KEY"] or secrets.token_hex(32)
    app.config.update(SESSION_COOKIE_NAME="agenthq_session", SESSION_COOKIE_PATH="/", SESSION_COOKIE_HTTPONLY=True,
                      SESSION_COOKIE_SAMESITE="Lax", PERMANENT_SESSION_LIFETIME=timedelta(days=30))
    accounts, workspace = cfg["ACCOUNTS"], cfg["WORKSPACE"]
    protect(app)
    app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0   # the browser re-checks the dashboard files, so an update shows without a hard refresh

    @app.after_request
    def _fresh(resp):
        if request.path == "/" or request.path.startswith("/static/"):
            resp.headers["Cache-Control"] = "no-cache"
        return resp

    os.makedirs(cfg["DATA_DIR"], exist_ok=True)
    with open(cfg["BRAND_FILE"], encoding="utf-8") as f:
        brand = json.load(f)
    media_dir = os.path.join(cfg["DATA_DIR"], "media")
    store = Store(os.path.join(cfg["DATA_DIR"], "agents.db"), clock=cfg["CLOCK"])
    board = AgentBoard()
    local = None
    if cfg["LOCAL_MODEL"] != "off" and (cfg["LOCAL_HTTP"] or not cfg["SYNC"]):
        local = LocalWriter(cfg["LOCAL_MODEL"], **({"http": cfg["LOCAL_HTTP"]} if cfg["LOCAL_HTTP"] else {}))
    captioner = Captioner(brand, cfg["GEMINI_API_KEY"], generate=cfg["GENERATE"], local=local)
    if cfg["POSTER"] == "webhook":
        poster = WebhookPoster(cfg["WEBHOOK_URL"], cfg["WEBHOOK_SECRET"], allow_http_localhost=cfg["ALLOW_HTTP_WEBHOOK"])
    else:
        poster = DryRunPoster(os.path.join(cfg["DATA_DIR"], "outbox"))
    scout = Scout(brand, cfg["GEMINI_API_KEY"], generate=cfg["GENERATE_SEO"], local=local)
    http = cfg["HTTP"] or __import__("requests")
    youtube = YouTube(store, cfg["YOUTUBE_CLIENT_ID"], cfg["YOUTUBE_CLIENT_SECRET"], cfg["APP_URL"] + "/connect/youtube/callback",
                      privacy=cfg["YOUTUBE_PRIVACY"], category=str(brand.get("platforms", {}).get("youtube", {}).get("category_id", "26")),
                      http=http)
    tiktok = TikTok(store, cfg["TIKTOK_CLIENT_KEY"], cfg["TIKTOK_CLIENT_SECRET"],
                    cfg["TIKTOK_REDIRECT_URI"] or cfg["APP_URL"] + "/connect/tiktok/callback", privacy=cfg["TIKTOK_PRIVACY"], http=http,
                    sleep=(lambda s: None) if cfg["SYNC"] else __import__("time").sleep)
    clients = {"youtube": youtube, "tiktok": tiktok}
    # app keys the owner pasted in the dashboard (kept in the local database, never sent to the page); .env wins when it has them
    for name, saved in (store.get_setting("platform_keys", {}) or {}).items():
        set_keys(clients.get(name), saved.get("id", ""), saved.get("secret", ""), only_if_empty=True)
    mode = cfg["VIDEO_POSTING"] if cfg["VIDEO_POSTING"] in ("dry-run", "webhook", "live") else "dry-run"
    if mode == "live":
        video_posters = dict(clients)
    elif mode == "webhook":
        hook = WebhookVideo(cfg["WEBHOOK_URL"], cfg["WEBHOOK_SECRET"], allow_http_localhost=cfg["ALLOW_HTTP_WEBHOOK"])
        video_posters = {p: hook for p in PLATFORMS}
    else:
        dry = DryRunVideo(os.path.join(cfg["DATA_DIR"], "outbox"))
        video_posters = {p: dry for p in PLATFORMS}
    kokoro_dir = os.path.join(cfg["DATA_DIR"], "models", "kokoro")
    engine = cfg["VOICE_ENGINE"] or ("kokoro" if kokoro_ready(kokoro_dir) else "gemini")   # free and local when it is installed
    echo = Echo(cfg["GEMINI_API_KEY"], voice=cfg["VOICE"] or ("am_adam" if engine == "kokoro" else "Puck"), generate=cfg["GENERATE_VOICE"],
                engine=engine, kokoro_dir=kokoro_dir, speed=cfg["VOICE_SPEED"] if engine == "kokoro" else 1.0)
    pipeline = Pipeline(store, board, brand, captioner, poster, media_dir, clock=cfg["CLOCK"], synchronous=cfg["SYNC"],
                        scout=scout, video_posters=video_posters,
                        echo=echo)
    library = music.Library(store, os.path.join(cfg["DATA_DIR"], "music"))
    pipeline.music = library
    buffer = Buffer(store, http=http, sleep=(lambda s: None) if cfg["SYNC"] else time.sleep)
    if mode == "live":
        pipeline.buffer = buffer
    if not cfg["SYNC"]:   # make the built-in tracks' previews ahead, so the first ▶ plays at once
        def warm():
            for key in music.BUILTIN:
                try:
                    music.sample(key, os.path.join(cfg["DATA_DIR"], "voice_samples"))
                except Exception:
                    pass
        __import__("threading").Thread(target=warm, daemon=True, name="music-previews").start()
    translator = Translator(cfg["GEMINI_API_KEY"], generate=cfg["GENERATE_TRANSLATE"])
    samples_dir = os.path.join(cfg["DATA_DIR"], "voice_samples")
    chief = Chief(store, pipeline, board, cfg["CLOCK"])
    lookout = Lookout(store, pipeline, board, cfg["CLOCK"], media_dir)
    team = TeamRoom(store, board, brand, cfg["GEMINI_API_KEY"], generate=cfg["GENERATE_TEAM"], clock=cfg["CLOCK"],
                    synchronous=cfg["SYNC"], chief=chief)
    team.recover()
    autopilot = Autopilot(store, board, brand, pipeline, team, cfg["CLOCK"], synchronous=cfg["SYNC"], ask=team._ask)
    learner = Learner(store, brand, cfg["CLOCK"], ask=team._ask if team.engine == "gemini" else None)
    autopilot.learner = learner
    trends = Trends(store, brand, cfg["CLOCK"], search=youtube.search, http=cfg["HTTP"],
                    connected=lambda: bool(store.get_connection("youtube") and youtube.configured))
    pipeline.pictures = Pictures(cfg["GEMINI_API_KEY"], generate=cfg["GENERATE_IMAGE"], locate=cfg["LOCATE_MOUTH"],
                                 cloudflare=lambda: cloudflare_keys(accounts), http=cfg["HTTP"])
    pipeline.ear = Transcriber(os.path.join(cfg["DATA_DIR"], "models", "whisper"), transcribe=cfg["TRANSCRIBE"]) if cfg["EAR"] else None

    def youtube_stats():   # what the learner reads once a day; None when YouTube is not connected
        return youtube.stats if store.get_connection("youtube") and youtube.configured else None
    notifier = Notifier(store, cfg["APP_URL"] + "/", **({"send": cfg["NOTIFY_SEND"]} if cfg["NOTIFY_SEND"] else {}))
    lookout.hooks.append(notifier.warn)
    for p in store.posts_in(("posted",)):   # TikTok drafts counted as posted before the "inbox" state existed
        for d in store.deliveries_for(p["id"]):
            if d["status"] == "posted" and "sent to your TikTok inbox" in (d["ref"] or ""):
                store.update_delivery(d["id"], status="inbox")
                store.update_post(p["id"], status="scheduled")
    for done in store.posts_in(("posted",)):   # videos posted before "done frees the space" existed
        if done["kind"] == "video" and not (done["edit"] or {}).get("freed"):
            pipeline.free_space(done["id"])
    oauth_states = {}  # state -> (platform, verifier, created): single use, ten minutes
    app.extensions["hq"] = {"store": store, "board": board, "pipeline": pipeline, "brand": brand, "media_dir": media_dir, "poster": poster,
                            "chief": chief, "clients": clients, "video_mode": mode,
                            "team": team, "autopilot": autopilot, "notifier": notifier, "music": library, "learner": learner,
                            "youtube_stats": youtube_stats, "trends": trends, "lookout": lookout}

    # ---- access control ----------------------------------------------------------------------------------------
    # With ADMIN_KEY set, every API call needs it in the X-Admin-Key header. Without one, only this computer may call the API.
    # Changes also need a custom header, which a web page on another site cannot add, so a stray page cannot post to localhost.
    # Behind the hub (accounts on): a signed-in member of this workspace, with a role high enough for the request.
    def signed_in():
        uid = accounts.session_user(session) if accounts else None
        return accounts.user(uid) if uid else None

    def guarded(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            key = cfg["ADMIN_KEY"]
            keyed = bool(key) and hmac.compare_digest(request.headers.get("X-Admin-Key", ""), key)
            if accounts is None:
                if key and not keyed:
                    abort(401)
                if not key and request.remote_addr not in ("127.0.0.1", "::1"):
                    abort(403)
            elif not keyed:
                if not cfg["ALLOW_REMOTE"] and request.remote_addr not in ("127.0.0.1", "::1"):
                    abort(403)
                user = signed_in()
                if not user:
                    return jsonify(error="Sign in first.", login=True), 401
                role, need = accounts.role(user["id"], workspace), required_role(request.method, request.path)
                if role is None or RANK[role] < RANK[need]:
                    return jsonify(error=f"Your role here ({role or 'none'}) cannot do that: it needs {need}."), 403
            if request.method != "GET" and request.headers.get("X-Requested-With") != "agent-hq":
                abort(403)
            return fn(*args, **kwargs)
        return wrapper

    def me_info():
        user = signed_in()
        if not user:
            return None
        spaces = [dict(w, url="/" if w["slug"] == "main" else f"/w/{w['slug']}/") for w in accounts.my_workspaces(user["id"])]
        return {**user, "role": accounts.role(user["id"], workspace), "workspace": workspace, "workspaces": spaces}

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
                              "configured": clients[key].configured, "paused": paused.get(key, ""),
                              "mode": mode, "redirect_uri": clients[key].redirect_uri, "privacy": clients[key].privacy}
        platforms["tiktok"]["buffer"] = buffer.status()
        return jsonify(
            brand={"name": brand["name"], "handle": brand["handle"], "slots": brand["slots"], "daily_cap": brand["daily_cap"],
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
        )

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

    # ---- the team room: meetings where the agents talk, and the ideas they end with -----------------------------------
    @app.get("/api/team")
    @guarded
    def team_state():
        return jsonify(team.state())

    @app.get("/api/team/history")
    @guarded
    def team_history():
        return jsonify(meetings=team.history())

    @app.get("/api/team/meetings/<int:meeting_id>")
    @guarded
    def team_past(meeting_id):
        found = team.past(meeting_id)
        if found is None:
            abort(404)
        return jsonify(found)

    @app.post("/api/team/meetings")
    @guarded
    def team_meeting():
        body = request.get_json(silent=True) or {}
        return jsonify(id=team.start(body.get("topic", ""), pitch=body.get("pitch", ""))), 202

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
        body = request.get_json(silent=True) or {}
        key_id, secret = check_keys(platform, body.get("id", ""), body.get("secret", ""))
        keys = store.get_setting("platform_keys", {}) or {}
        keys[platform] = {"id": key_id, "secret": secret}
        store.set_setting("platform_keys", keys)
        set_keys(clients[platform], key_id, secret)
        store.log("postie", None, f"Owner added the {PLATFORMS[platform]} app keys")
        return jsonify(ok=True, configured=clients[platform].configured)

    @app.post("/api/platforms/tiktok/buffer")
    @guarded
    def connect_buffer():
        name = buffer.connect((request.get_json(silent=True) or {}).get("key", ""))
        store.log("postie", None, f"TikTok now goes through Buffer ({name}): public, with the caption and hashtags")
        return jsonify(buffer.status())

    @app.post("/api/platforms/tiktok/buffer/remove")
    @guarded
    def remove_buffer():
        buffer.forget()
        store.log("postie", None, "Buffer disconnected: TikTok goes through the TikTok app connection again")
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

    # ---- autopilot: the team makes videos by itself; the owner only approves -------------------------------------------
    @app.post("/api/autopilot")
    @guarded
    def set_autopilot():
        before = autopilot.config()["on"]
        cfg = autopilot.set_config(request.get_json(silent=True) or {})
        if cfg["on"] != before:
            store.log("chief", None, f"Autopilot switched {'on: the team makes up to ' + str(cfg['per_day']) + ' video(s) a day by itself' if cfg['on'] else 'off'}")
        return jsonify(autopilot.status())

    @app.post("/api/autopilot/run")
    @guarded
    def run_autopilot():
        body = request.get_json(silent=True) or {}
        idea = store.get_idea(int(body["idea"])) if str(body.get("idea", "")).isdigit() else None
        if body.get("idea") and idea is None:
            abort(404)
        state, place = autopilot.request(idea) if idea else (("started", 0) if autopilot.start() else autopilot.request(autopilot._next_idea()))
        return jsonify({**autopilot.status(), "request": state, "place": place}), 202

    @app.post("/api/animate")
    @guarded
    def animate():
        """Make an animated cartoon about anything, now: Toon plans it, draws the characters and acts it out, Echo voices it."""
        body = request.get_json(silent=True) or {}
        topic = " ".join(str(body.get("topic") or "").split())[:700]
        if len(topic) < 3:
            raise WorkflowError("Write what the cartoon should be about.")
        meeting_id = store.create_meeting("Requested in Agent HQ", "owner", "owner", topic)
        idea_id = store.add_idea(meeting_id, (topic[:1].upper() + topic[1:])[:90],
                                 {"pitch": topic, "why": "The owner asked for it.", "format": "photos_to_video", "by": "owner"})
        store.update_meeting(meeting_id, status="done", summary="An animation the owner asked for.", finished_at=iso(cfg["CLOCK"]()))
        style = body.get("style") if body.get("style") in ("animated", "3d", "pictures", "meme") else "animated"
        state, place = autopilot.request(store.get_idea(idea_id), style=style)   # never refused: it waits in line if needed
        return jsonify({**autopilot.status(), "request": state, "place": place}), 202

    # ---- learning: what the team has learned from the owner's decisions ------------------------------------------------------
    @app.get("/api/learning")
    @guarded
    def learning_state():
        return jsonify(learner.state())

    @app.post("/api/learning/results")
    @guarded
    def learning_results():
        stats = youtube_stats()
        if stats is None:
            raise WorkflowError("Connect YouTube first: the results come from your own videos there.")
        read = learner.check_performance(stats)
        store.log("chief", None, f"Read the results of {read} video(s) on YouTube")
        return jsonify(learner.state())

    @app.post("/api/learning/reflect")
    @guarded
    def learning_reflect():
        learner.reflect()
        return jsonify(learner.state())

    @app.post("/api/learning/lessons/<int:lesson_id>/forget")
    @guarded
    def learning_forget(lesson_id):
        if not learner.forget(lesson_id):
            abort(404)
        store.log("chief", None, "Owner told the team to forget a lesson")
        return jsonify(learner.state())

    @app.post("/api/settings/notify")
    @guarded
    def set_notify():
        on = bool((request.get_json(silent=True) or {}).get("on"))
        store.set_setting("notify", on)
        return jsonify(notify=on)

    # ---- the music shelf: built-in tracks and the owner's own ------------------------------------------------------------
    @app.get("/api/music")
    @guarded
    def music_list():
        return jsonify(tracks=library.catalog(), moods=list(music.MOODS))

    @app.post("/api/music")
    @guarded
    def music_add():
        upload = request.files.get("music")
        if upload is None:
            raise ValueError("Choose a music file to upload.")
        track = library.add(upload.read(), request.form.get("name", ""), request.form.get("mood", ""))
        store.log("splice", None, f'Owner added the track "{track["name"]}" ({track["mood"]}) to the music shelf')
        return jsonify(track=track, tracks=library.catalog()), 201

    @app.post("/api/music/<track_id>/remove")
    @guarded
    def music_remove(track_id):
        if not library.remove(track_id):
            abort(404)
        return jsonify(tracks=library.catalog())

    @app.get("/api/music/<key>/sample")
    @guarded
    def music_sample(key):
        try:
            path = music.sample(key, samples_dir, library)
        except music.BadTrack:
            abort(404)
        return send_file(path, mimetype="audio/mp4", max_age=3600, conditional=True)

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

    @app.post("/api/team/auto")
    @guarded
    def team_auto():
        team.set_auto(bool((request.get_json(silent=True) or {}).get("on")))
        return jsonify(team.state())

    @app.post("/api/ideas/<int:idea_id>/<action>")
    @guarded
    def idea_action(idea_id, action):
        if action not in ("use", "dismiss"):
            abort(404)
        idea = store.get_idea(idea_id)
        if idea is None:
            abort(404)
        store.set_idea_status(idea_id, "used" if action == "use" else "dismissed")
        learner.record("idea_used" if action == "use" else "idea_dismissed", idea=idea)
        store.log("chief", None, f'Owner {"picked" if action == "use" else "set aside"} the idea "{idea["title"][:60]}"')
        return jsonify(idea=store.get_idea(idea_id))

    # ---- trends: what is doing well on YouTube, and what the owner saw on TikTok --------------------------------------
    @app.get("/api/trends")
    @guarded
    def trends_state():
        return jsonify(trends.state())

    @app.post("/api/trends/check")
    @guarded
    def trends_check():
        return jsonify(trends.check())

    @app.post("/api/trends/notes")
    @guarded
    def trends_note():
        trends.add_note((request.get_json(silent=True) or {}).get("text"))
        return jsonify(trends.state()), 201

    @app.post("/api/trends/notes/<note_id>/remove")
    @guarded
    def trends_note_remove(note_id):
        if not trends.remove_note(note_id):
            abort(404)
        return jsonify(trends.state())

    # ---- voices: the picker, "how does it sound" previews, and translating the text into the voice's language -------------
    @app.get("/api/voices")
    @guarded
    def voices():
        return jsonify(engine=echo.engine, available=echo.available, languages=voice_catalog(echo.engine),
                       tones=[{"key": k, "label": t["label"], "speed": t["speed"]} for k, t in TONES.items()],
                       translate=translator.available)

    @app.get("/api/voices/<voice>/sample")
    @guarded
    def voice_sample(voice):
        try:
            path = echo.sample(voice, request.args.get("tone", "normal"), samples_dir)
        except VoiceError as exc:
            return jsonify(error=str(exc)), 503
        return send_file(path, mimetype="audio/wav", max_age=3600, conditional=True)

    @app.post("/api/translate")
    @guarded
    def translate():
        body = request.get_json(silent=True) or {}
        names = {lang["code"]: lang["english"] for lang in LANGUAGES.values()}
        language = names.get(str(body.get("language", "")))
        if not language:
            raise ValueError("Pick one of the listed languages.")
        out = translator.translate(language, {"narration": body.get("narration") or [], "texts": body.get("texts") or []})
        store.log("echo", None, f"Translated the text into {language}")
        return jsonify(out)

    # ---- the character library --------------------------------------------------------------------------------------
    cast = Cast(cfg["DATA_DIR"])

    @app.get("/api/characters")
    @guarded
    def characters_list():
        return jsonify(characters=cast.list())

    @app.post("/api/characters")
    @guarded
    def characters_add():
        given = request.files.get("picture")
        entry = cast.add(request.form.get("name"), request.form.get("look"), given.read() if given else None)
        return jsonify(character=entry, characters=cast.list()), 201

    @app.get("/api/characters/<character_id>/picture")
    @guarded
    def characters_picture(character_id):
        path = cast.picture_path(character_id)
        if not path or not os.path.exists(path):
            abort(404)
        return send_file(os.path.abspath(path), mimetype="image/jpeg", max_age=0)

    @app.post("/api/characters/<character_id>/remove")
    @guarded
    def characters_remove(character_id):
        if not cast.remove(character_id):
            abort(404)
        return jsonify(characters=cast.list())

    # ---- suggestions: opening lines and replies to comments (the owner sends them) -----------------------------------
    def ask_ai(system, prompt, schema, read):
        """Gemini first, then the model on this computer; the first answer that can be read."""
        if team.engine == "gemini":
            out = read(team._ask(system, prompt, True))
            if out:
                return out
        if local and local.available() and not local.busy():
            out = read(local.ask(system, prompt, schema))
            if out:
                return out
        raise WorkflowError("No AI could answer just now: Gemini is busy or has no key, and the one on this computer is not free.")

    @app.post("/api/hooks")
    @guarded
    def opening_lines():
        body = request.get_json(silent=True) or {}
        prompt = engage.hook_prompt(body.get("title"), body.get("brief"), body.get("lines"))
        return jsonify(hooks=ask_ai(engage.HOOK_SYSTEM, prompt, engage.HOOK_SCHEMA, engage.hooks))

    @app.post("/api/replies")
    @guarded
    def draft_replies():
        items = engage.comments((request.get_json(silent=True) or {}).get("comments"))
        out = ask_ai(engage.REPLY_SYSTEM, engage.reply_prompt(items), engage.REPLY_SCHEMA, lambda r: engage.replies(r, len(items)))
        return jsonify(replies=out)

    @app.get("/api/comments")
    @guarded
    def new_comments():
        if not youtube_stats():
            raise WorkflowError("Connect YouTube first, or paste the comments yourself.")
        titles = {}
        for post in store.posts_in(("posted", "scheduled")):
            for d in store.deliveries_for(post["id"]):
                found = YT_ID.search(d["ref"] or "") if d["platform"] == "youtube" and d["status"] == "posted" else None
                if found:
                    titles[found.group(1)] = (d["posted_at"] or "", post["title"])
        newest = sorted(titles, key=lambda v: titles[v][0], reverse=True)[:5]
        got = youtube.comments(newest)
        return jsonify(comments=[{"title": titles[c["video"]][1], "author": c["author"], "text": c["text"]} for c in got], videos=len(newest))

    @app.post("/api/posts/<int:post_id>/translate")
    @guarded
    def translate_post(post_id):
        code = str((request.get_json(silent=True) or {}).get("language", ""))
        return jsonify(id=pipeline.submit_translation(post_id, code, translator)), 202

    # ---- Create: who writes the picture prompts, and making a picture here ------------------------------------------------
    @app.get("/api/create-tools")
    @guarded
    def create_tools():
        return jsonify(gemini=team.engine == "gemini", local=bool(local and local.available()),
                       pictures=bool(pipeline.pictures.cloud_keys()))

    @app.post("/api/prompts")
    @guarded
    def write_prompts():
        writer, lines, start, count, characters, style = prompts.check(request.get_json(silent=True) or {})
        ask = prompts.request(lines, start, count, characters, style)
        if writer == "gemini":
            if team.engine != "gemini":
                raise WorkflowError("There is no Gemini key: pick another writer.")
            reply = team._ask(prompts.SYSTEM, ask, True)
        else:
            if not local or not local.available():
                raise WorkflowError("The AI on this computer is not running: start Ollama, or pick another writer.")
            if local.busy():
                raise WorkflowError("A video is rendering on this computer: try again when it is done, or pick another writer.")
            reply = local.ask(prompts.SYSTEM, ask, prompts.SCHEMA)
        scenes = prompts.scenes(reply, count)
        if not scenes:
            who = "Gemini" if writer == "gemini" else "The AI on this computer"
            raise WorkflowError(f"{who} gave no usable answer (busy, or the free allowance is used up). Try again or pick another writer.")
        return jsonify(start=start, scenes=scenes)

    @app.post("/api/picture")
    @guarded
    def make_picture():
        prompt = " ".join(request.form.get("prompt", "").split())[:1900]
        if not prompt:
            raise ValueError("There is no prompt to draw.")
        given = request.files.get("reference")
        try:
            picture = pipeline.pictures.free(prompt, given.read() if given else None, sheet=request.form.get("sheet") == "1")
        except ImageUnavailable as exc:
            raise WorkflowError(f"{exc}.") from None
        except OSError:
            raise ValueError("The first picture could not be read.") from None
        kind = "image/png" if picture[1:4] == b"PNG" else "image/jpeg"
        return jsonify(image=base64.b64encode(picture).decode(), type=kind)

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

    def action(name):
        @app.post(f"/api/posts/<int:post_id>/{name}", endpoint=name)
        @guarded
        def run(post_id):
            body = request.get_json(silent=True) or {}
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
                return jsonify(ok=True, removed=post_id)
            learned = {"approve": "approved", "reject": "rejected", "revise": "revised", "caption": "edited", "seo": "edited",
                       "posted": "posted"}.get(name)
            if learned:   # the team learns from every decision the owner makes
                try:
                    learner.record(learned, post=store.get_post(post_id), note=body.get("note", "") if name == "revise" else "")
                except Exception:
                    pass
            return jsonify(ok=True, post=store.get_post(post_id))
        return run

    for n in ("approve", "publish_at", "revise", "caption", "reject", "retry", "recut", "thumbnail", "seo", "posted", "finish", "remove"):
        action(n)

    # ---- the manager -------------------------------------------------------------------------------------------
    @app.post("/api/chief/check")
    @guarded
    def chief_check():
        return jsonify(chief=chief.inspect(), lookout=lookout.inspect())

    @app.post("/api/platforms/<platform>/resume")
    @guarded
    def resume_platform(platform):
        if platform not in PLATFORMS:
            abort(404)
        if not chief.resume(platform):
            raise WorkflowError(f"{PLATFORMS[platform]} is not paused.")
        return jsonify(ok=True)

    # ---- connecting TikTok and YouTube (OAuth). The tokens never leave the server. ------------------------------
    @app.post("/api/connect/<platform>")
    @guarded
    def connect_start(platform):
        if platform not in PLATFORMS:
            abort(404)
        client = clients[platform]
        if not client.configured:
            raise WorkflowError(f"Add the {PLATFORMS[platform]} app keys to .env first (see the README).")
        now = time.time()
        for k in [k for k, v in oauth_states.items() if now - v[2] > 600]:
            oauth_states.pop(k, None)
        state, verifier = new_oauth_state()
        oauth_states[state] = (platform, verifier, now)
        if cfg["OAUTH_ROUTES"] is not None:   # TikTok and Google send everyone back to the first workspace: remember who asked
            cfg["OAUTH_ROUTES"][state] = request.script_root
        return jsonify(url=client.auth_url(state, verifier))

    @app.get("/connect/<platform>/callback")
    def connect_callback(platform):
        # no admin header can ride on a redirect from TikTok or Google, so the one-time state (made by a guarded call) is the check
        state = request.args.get("state", "")
        routes = cfg["OAUTH_ROUTES"]
        if state not in oauth_states and routes is not None and routes.get(state) and routes[state] != request.script_root:
            return redirect(routes.pop(state) + request.full_path)   # another workspace started this sign-in
        if routes is not None:
            routes.pop(state, None)
        saved = oauth_states.pop(state, None)
        here = request.script_root
        if platform not in PLATFORMS or saved is None or saved[0] != platform or time.time() - saved[2] > 600:
            return redirect(f"{here}/?connect=expired")
        if request.args.get("error") or not request.args.get("code"):
            return redirect(f"{here}/?connect=declined&platform={platform}")
        try:
            clients[platform].finish(request.args["code"], saved[1])
        except PostError:
            return redirect(f"{here}/?connect=failed&platform={platform}")
        store.log("postie", None, f"Connected {PLATFORMS[platform]}")
        return redirect(f"{here}/?connect=ok&platform={platform}")

    @app.post("/api/connections/<platform>/disconnect")
    @guarded
    def disconnect(platform):
        if platform not in PLATFORMS:
            abort(404)
        store.delete_connection(platform)
        store.log("postie", None, f"Disconnected {PLATFORMS[platform]}")
        return jsonify(ok=True)

    @app.post("/api/tick")
    @guarded
    def tick():
        return jsonify(posted=pipeline.tick())

    return app


def start_ticker(app, interval: int = 30):
    """Background timer: posts whatever is due, then the manager checks on the team, every `interval` seconds."""
    hq = app.extensions["hq"]
    pipeline, chief, team, autopilot, notifier = hq["pipeline"], hq["chief"], hq["team"], hq["autopilot"], hq["notifier"]
    learner, youtube_stats, trends, lookout = hq["learner"], hq["youtube_stats"], hq["trends"], hq["lookout"]

    def loop():
        while True:
            for job in (pipeline.tick, chief.inspect, lookout.maybe_check, trends.maybe_check, team.maybe_auto, autopilot.maybe_run, notifier.check, learner.maybe_reflect,
                        lambda: learner.maybe_check_performance(youtube_stats())):
                try:
                    job()
                except Exception:
                    pass
            time.sleep(interval)

    threading.Thread(target=loop, daemon=True, name="ticker").start()
