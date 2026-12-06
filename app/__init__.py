"""Agent HQ: small agents that turn a photo or a raw video clip into scheduled social posts (Instagram-style photos through a webhook,
TikTok and YouTube Shorts videos), with a manager agent watching the team and a person approving every post before anything goes out.

create_app builds one Agent HQ: app/wiring.py makes the parts, app/web/*.py are the routes, start_ticker starts the timer (app/heartbeat.py)."""
import os
import secrets
from datetime import timedelta

from flask import Flask, request

from . import wiring
from .local_ai import MODEL as LOCAL_MODEL
from .security import protect
from .store import utcnow
from .web import access, pages, platforms, posts, settings, studio, team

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
    protect(app)
    app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0   # the browser re-checks the dashboard files, so an update shows without a hard refresh

    @app.after_request
    def _fresh(resp):
        if request.path == "/" or request.path.startswith("/static/"):
            resp.headers["Cache-Control"] = "no-cache"
        return resp

    c = wiring.build(cfg)
    app.extensions["hq"] = c.hq
    c.signed_in, c.guarded, c.me_info = access.make_access(cfg, c.accounts, c.workspace)
    for routes in (pages, posts, team, settings, studio, platforms):
        routes.register(app, c)
    return app


def start_ticker(app, interval: int = 30):
    """Starts the background timer (see app/heartbeat.py): every `interval` seconds it posts whatever is due, the manager checks on the team, and so on."""
    app.extensions["hq"]["heartbeat"].start(interval)
