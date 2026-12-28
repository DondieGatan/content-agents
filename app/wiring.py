"""Builds the parts of one Agent HQ (a workspace): the database, the agents, the platform clients, the timer. create_app (app/__init__.py)
calls build() and hands the result to the web routes in app/web."""
import json
import os
import time
import types

from . import music
from .agents import AgentBoard
from .autopilot import Autopilot
from .awake import Awake
from .buffer import Buffer
from .captioner import Captioner
from .characters import Cast
from .channelwatch import ChannelWatch
from .chief import Chief
from . import trace
from .autobackup import AutoBackup
from .timing import Timing
from .checkup import Checkup
from .comments import Comments
from .flow.common import WorkflowError
from .heartbeat import Heartbeat
from .learning import Learner
from .local_ai import LocalWriter
from .lookout import Lookout
from .notify import Notifier
from .pictures import Pictures, cloudflare_keys
from .pipeline import Pipeline
from .platforms import BufferChannel, DryRunVideo, PLATFORMS, TikTok, WebhookVideo, YouTube, set_keys
from .poster import DryRunPoster, WebhookPoster
from .seo import Scout
from .store import Store
from .teamroom import TeamRoom
from .transcribe import Transcriber
from .translator import Translator
from .trends import Trends
from .voiceover import Echo, kokoro_ready


def build(cfg):
    accounts, workspace = cfg["ACCOUNTS"], cfg["WORKSPACE"]

    os.makedirs(cfg["DATA_DIR"], exist_ok=True)
    with open(cfg["BRAND_FILE"], encoding="utf-8") as f:
        brand = json.load(f)
    media_dir = os.path.join(cfg["DATA_DIR"], "media")
    store = Store(os.path.join(cfg["DATA_DIR"], "agents.db"), clock=cfg["CLOCK"])
    store.seal_connections()      # sign-ins saved before sealing existed are sealed now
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
                      http=http, made_for_kids=bool(brand.get("made_for_kids")))
    tiktok = TikTok(store, cfg["TIKTOK_CLIENT_KEY"], cfg["TIKTOK_CLIENT_SECRET"],
                    cfg["TIKTOK_REDIRECT_URI"] or cfg["APP_URL"] + "/connect/tiktok/callback", privacy=cfg["TIKTOK_PRIVACY"], http=http,
                    sleep=(lambda s: None) if cfg["SYNC"] else __import__("time").sleep)
    buffer = Buffer(store, http=http, sleep=(lambda s: None) if cfg["SYNC"] else time.sleep, clock=cfg["CLOCK"])
    clients = {"youtube": youtube, "tiktok": tiktok, "facebook": BufferChannel(buffer, "facebook")}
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
                engine=engine, kokoro_dir=kokoro_dir, speed=cfg["VOICE_SPEED"] if engine == "kokoro" else 1.0,
                cloud=(lambda: cloudflare_keys(accounts)) if accounts else None)
    pipeline = Pipeline(store, board, brand, captioner, poster, media_dir, clock=cfg["CLOCK"], synchronous=cfg["SYNC"],
                        scout=scout, video_posters=video_posters,
                        echo=echo)
    library = music.Library(store, os.path.join(cfg["DATA_DIR"], "music"))
    pipeline.music = library
    if mode == "live":
        pipeline.buffer = buffer
    if not cfg["SYNC"]:   # make the built-in tracks' previews ahead, so the first ▶ plays at once
        def warm():
            for key in music.BUILTIN:
                try:
                    music.sample(key, os.path.join(cfg["DATA_DIR"], "voice_samples"))
                except Exception:
                    trace.note("music preview " + key)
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
    watch = ChannelWatch(store, cfg["CLOCK"], brand, youtube, cfg["HTTP"], learner)
    watch.notify = lambda title, text: notifier.send(title, text, notifier.url) if notifier.on else None
    chief.hooks.append(notifier.late)
    for p in store.posts_in(("posted",)):   # TikTok drafts counted as posted before the "inbox" state existed
        for d in store.deliveries_for(p["id"]):
            if d["status"] == "posted" and "sent to your TikTok inbox" in (d["ref"] or ""):
                store.update_delivery(d["id"], status="inbox")
                store.update_post(p["id"], status="scheduled")
    for done in store.posts_in(("posted",)):   # videos posted before "done frees the space" existed
        if done["kind"] == "video" and not (done["edit"] or {}).get("freed"):
            pipeline.free_space(done["id"])
    oauth_states = {}  # state -> (platform, verifier, created): single use, ten minutes
    hq = {"store": store, "board": board, "pipeline": pipeline, "brand": brand, "media_dir": media_dir, "poster": poster,
          "chief": chief, "clients": clients, "video_mode": mode,
          "team": team, "autopilot": autopilot, "notifier": notifier, "music": library, "learner": learner,
          "youtube_stats": youtube_stats, "trends": trends, "lookout": lookout, "watch": watch}
    # the recurring jobs: posting what is due, the manager, the look ahead, Autopilot, learning. start_ticker starts it.
    awake = Awake(store, pipeline, cfg["CLOCK"], **({"call": cfg["AWAKE_CALL"]} if cfg.get("AWAKE_CALL") else {}))
    backup = AutoBackup(store, cfg["DATA_DIR"], cfg["CLOCK"], extra_dir=cfg.get("BACKUP_DIR") or os.environ.get("BACKUP_DIR"),
                        password=cfg.get("BACKUP_PASSWORD") or os.environ.get("BACKUP_PASSWORD"))
    timing = Timing(store, pipeline, learner, cfg["CLOCK"])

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
    comments = Comments(store, youtube, ask_ai, cfg["CLOCK"])
    heartbeat = Heartbeat([("posting", pipeline.tick), ("timing", timing.maybe_auto), ("comments", comments.maybe_fetch), ("awake", awake.keep), ("backup", backup.maybe_run), ("manager", chief.inspect), ("lookout", lookout.maybe_check), ("trends", trends.maybe_check),
                           ("team_room", team.maybe_auto), ("autopilot", autopilot.maybe_run), ("notifier", notifier.check),
                           ("learning", learner.maybe_reflect), ("results", lambda: learner.maybe_check_performance(youtube_stats())), ("channels", watch.maybe_run)],
                          log=lambda message: store.log("chief", None, message, level="error"))
    hq["heartbeat"] = chief.heartbeat = heartbeat
    hq["awake"] = awake
    hq["backup"] = backup
    hq["timing"] = timing
    hq["comments"] = comments
    hq["checkup"] = Checkup(store, youtube, tiktok, buffer, cfg["DATA_DIR"], cfg["CLOCK"], backup=backup, heartbeat=heartbeat,
                            http=http)

    # ---- the character library --------------------------------------------------------------------------------------
    cast = Cast(cfg["DATA_DIR"])

    parts = dict(watch=watch, autopilot=autopilot, board=board, brand=brand, buffer=buffer, captioner=captioner, cast=cast, chief=chief, clients=clients, echo=echo, engine=engine, heartbeat=heartbeat, http=http, kokoro_dir=kokoro_dir, learner=learner, library=library, local=local, lookout=lookout, media_dir=media_dir, mode=mode, notifier=notifier, oauth_states=oauth_states, pipeline=pipeline, poster=poster, samples_dir=samples_dir, scout=scout, store=store, team=team, tiktok=tiktok, translator=translator, trends=trends, youtube=youtube, youtube_stats=youtube_stats)
    return types.SimpleNamespace(cfg=cfg, accounts=accounts, workspace=workspace, hq=hq, **parts)
