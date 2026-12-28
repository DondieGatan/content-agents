"""The hub: one sign-in in front of every workspace.

  /login, /auth/...      signing in and out (and making the first, admin account)
  /api/hub/...           your account (password, the second step, WhatsApp) and, for the admin, people and workspaces
  /webhooks/whatsapp     where WhatsApp delivers your button taps (the only address answered from outside, checked by signature)
  /w/<workspace>/...     another brand's Agent HQ; the first workspace ("main") stays at /, so nothing moves for it

Each workspace is a full Agent HQ (create_app) with its own data folder and brand file. They share the sign-in cookie, so one
login opens every workspace you are a member of. Like the dashboard, the hub only answers this computer unless an admin key is set."""
import io
import json
import os
import re
import secrets
import threading
import types
from datetime import date, timedelta

from flask import Flask, jsonify, redirect, request, send_file, send_from_directory, session
from werkzeug.wrappers import Response

from . import ROOT, create_app, start_ticker
from .accounts import ROLES, AccountError, Accounts
from .whatsapp import WhatsAppBot
from .dev_desk import DevDesk
from .story_desk import StoryDesk
from .autoschedule import AutoSchedule
from .uptime import Uptime
from .webprompt import WebPrompt
from . import backup, pictures, security
from .store import WORKING
from .web import hub_admin, hub_ask, hub_auth, hub_common

from .web.hub_common import LOCAL, TEMPLATE_BRAND  # noqa: F401  (the hub and its tests import these from here)


def secret_key(data_dir):
    path = os.path.join(data_dir, "secret.key")
    if not os.path.exists(path):
        os.makedirs(data_dir, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(secrets.token_hex(32))
    with open(path, encoding="utf-8") as f:
        return f.read().strip()


class Hub:
    def __init__(self, config=None):
        self.config = dict(config or {})
        self.data_dir = self.config.get("DATA_DIR") or os.path.join(ROOT, "data")
        self.accounts = self.config.get("ACCOUNTS_OBJ") or Accounts(os.path.join(self.data_dir, "accounts.db"))
        self.secret = self.config.get("SECRET_KEY") or secret_key(self.data_dir)
        self.routes = {}                       # OAuth state -> the workspace that started it
        self.throttle = security.Throttle(20, 600)   # wrong sign-in, invite and reset guesses per visitor address
        self.apps, self._lock, self._tickers = {}, threading.Lock(), set()
        main_brand = self.config.get("BRAND_FILE") or os.environ.get("BRAND_FILE") or os.path.join(ROOT, "brand", "pixel.json")
        if not self.accounts.workspace("main"):
            with open(main_brand, encoding="utf-8") as f:
                name = json.load(f).get("name") or "Main"
            self.accounts.add_workspace("main", name, self.data_dir, main_brand)
        for ws in self.accounts.workspaces():
            self._mount(ws)
        self.whatsapp = WhatsAppBot(self.accounts, self.apps, http=self.config.get("WHATSAPP_HTTP"), synchronous=bool(self.config.get("SYNC")),
                                    watch_tunnel=bool(self.config.get("WATCH_TUNNEL")))
        for slug in self.apps:
            self._hook(slug)
        self.whatsapp.desk = DevDesk(self.accounts, self.whatsapp, data_dir=self.data_dir, runner=self.config.get("DEV_RUNNER"),
                                     tester=self.config.get("DEV_TESTER"), root=self.config.get("DEV_ROOT") or ROOT, idle=self._idle,
                                     restart=self.config.get("DEV_RESTART") or (self._restart if self.config.get("WATCH_TUNNEL") else None),
                                     synchronous=bool(self.config.get("SYNC")))
        self.whatsapp.story_desk = StoryDesk(self.accounts, self.whatsapp, data_dir=self.data_dir, runner=self.config.get("STORY_RUNNER"),
                                             steps=self.config.get("STORY_STEPS"), root=self.config.get("STORY_ROOT") or ROOT, idle=self._idle,
                                             synchronous=bool(self.config.get("SYNC")))
        self.whatsapp.auto = AutoSchedule(self.accounts, self.whatsapp, self.apps, synchronous=bool(self.config.get("SYNC")))
        self.webprompt = WebPrompt(self.whatsapp, self.accounts, self.apps)
        self.uptime = Uptime(self.config.get("HEARTBEAT_URL") or os.environ.get("HEARTBEAT_URL"), self.problems,
                             http=self.config.get("UPTIME_HTTP"))
        for slug in self.apps:
            hq = self.apps[slug].extensions["hq"]
            hq["uptime"] = self.uptime
            hq["checkup"].uptime = self.uptime
            hq["checkup"].extra += [self.whatsapp.live_check, self._tunnel_check]
        self.web = self._hub_app()

    # ---- workspaces ----
    def _mount(self, ws):
        cfg = {k: v for k, v in self.config.items() if k not in ("ACCOUNTS_OBJ", "WHATSAPP_HTTP") and not k.startswith(("DEV_", "STORY_"))}
        cfg.update(DATA_DIR=ws["data_dir"], BRAND_FILE=ws["brand_file"], ACCOUNTS=self.accounts, WORKSPACE=ws["slug"], SECRET_KEY=self.secret,
                   OAUTH_ROUTES=self.routes, URL_PREFIX="" if ws["slug"] == "main" else f"/w/{ws['slug']}")
        self.apps[ws["slug"]] = create_app(cfg)
        return self.apps[ws["slug"]]

    def _hook(self, slug):
        hq = self.apps[slug].extensions["hq"]
        if getattr(self, "uptime", None):
            hq["uptime"] = self.uptime
        hq["comments"].hooks.append(lambda made, s=slug: self.whatsapp.warn(
            s, [{"text": f"{len(made)} new comment{'s have' if len(made) != 1 else ' has'} a draft reply: write *comments* to see "
                         f"{'them' if len(made) != 1 else 'it'}."}], "💬 New comments"))
        hq["notifier"].hooks.append(lambda ready, failed, s=slug: self.whatsapp.notify(s, ready, failed))
        hq["lookout"].hooks.append(lambda warnings, s=slug: self.whatsapp.warn(s, warnings))
        hq["watch"].hooks.append(lambda found, title, s=slug: self.whatsapp.warn(s, found, title))
        hq["chief"].hooks.append(lambda late, s=slug: self.whatsapp.warn(s, late, "⏰ An upload is late (this computer may have been off or offline):"))
        hq["pipeline"].delivery_hooks.append(lambda post, platform, outcome, detail, s=slug: self.whatsapp.delivered(s, post, platform, outcome, detail))

    def add_workspace(self, name, brand):
        slug = re.sub(r"[^a-z0-9]+", "-", str(name or "").lower()).strip("-")[:31] or "brand"
        with self._lock:
            base, n = slug, 2
            while self.accounts.workspace(slug) or slug == "main":
                slug, n = f"{base}-{n}", n + 1
            data_dir = os.path.join(self.data_dir, "workspaces", slug)
            os.makedirs(data_dir, exist_ok=True)
            brand_file = os.path.join(data_dir, "brand.json")
            with open(brand_file, "w", encoding="utf-8") as f:
                json.dump(brand, f, indent=2, ensure_ascii=False)
            self.accounts.add_workspace(slug, brand["name"], data_dir, brand_file)
            app = self._mount(self.accounts.workspace(slug))
            self._hook(slug)
        if self._tickers:
            self._tick(slug)
        return slug, app

    # ---- the background work ----
    def problems(self):
        """What is wrong with the timers of every brand right now (empty when healthy), for the uptime ping and /healthz."""
        found = []
        for slug, app in self.apps.items():
            beat = app.extensions["hq"].get("heartbeat")
            found += [f"{slug}: {p}" for p in (beat.problems() if beat else [])]
        return found

    def _tunnel_check(self):
        from . import tunnel
        from .checkup import row
        t = tunnel.status()
        return row("Public tunnel (WhatsApp link)", bool(t["up"]), "up" if t["up"] else "down: " + str(t.get("why", ""))[:120],
                   "" if t["up"] else "WhatsApp cannot reach Agent HQ while it is down: it restarts by itself within a minute; if not, restart Agent HQ.")

    def _tick(self, slug):
        if slug not in self._tickers or not self._tickers:
            start_ticker(self.apps[slug])
            self._tickers.add(slug)

    def start(self):
        for slug in list(self.apps):
            if slug not in self._tickers:
                start_ticker(self.apps[slug])
                self._tickers.add(slug)
        self.whatsapp.start()
        self.uptime.start()

    # ---- restarting after a change made from WhatsApp ----
    def _idle(self):
        """No video is being made or posted, so Agent HQ can stop for a moment."""
        for app in self.apps.values():
            hq = app.extensions["hq"]
            if hq["store"].posts_in((*WORKING, "posting")) or hq["autopilot"].status()["busy"] or hq["pipeline"]._tick_lock.locked():
                return False
        story = self.whatsapp.story_desk
        return not self.accounts.get("wa_meetings", []) and not (story and story.busy())

    def _restart(self):
        """Stop; the keep-running task (autostart.py install) starts Agent HQ again within a minute, with the new code."""
        import autostart
        if autostart.keeps_running():
            os._exit(0)

    # ---- the hub's own pages ----
    def _hub_app(self):
        hub = Flask(__name__, static_folder=os.path.join(ROOT, "static"), static_url_path="/static")
        hub.secret_key = self.secret
        hub.config.update(SESSION_COOKIE_NAME="agenthq_session", SESSION_COOKIE_PATH="/", SESSION_COOKIE_HTTPONLY=True,
                          SESSION_COOKIE_SAMESITE="Lax", PERMANENT_SESSION_LIFETIME=timedelta(days=30))
        hub.config["MAX_CONTENT_LENGTH"] = 1024 * 1024      # sign-in forms and WhatsApp messages are small; the webhook is public
        security.protect(hub)
        acc = self.accounts
        admin_key = self.config.get("ADMIN_KEY") or os.environ.get("ADMIN_KEY", "")

        helpers = hub_common.make_helpers(self, hub, acc, admin_key)
        c = types.SimpleNamespace(self=self, acc=acc, admin_key=admin_key, **vars(helpers))
        hub_auth.register(hub, c)
        hub_admin.register(hub, c)
        hub_ask.register(hub, c)
        return hub

    def remote_on(self):
        return bool(self.config.get("REMOTE_ACCESS") or os.environ.get("REMOTE_ACCESS", "") == "1")

    def remote_allowed(self, environ, path):
        """Remote access is opt-in, https only (the tunnel says so in X-Forwarded-Proto), and never for the admin's own screens."""
        app_url = self.config.get("APP_URL") or os.environ.get("APP_URL", "")
        proto = (environ.get("HTTP_X_FORWARDED_PROTO", "") or "").split(",")[-1].strip().lower()
        return self.remote_on() and app_url.startswith("https://") and proto == "https" and not path.startswith(LOCAL_ONLY)

    @staticmethod
    def _secure(start_response):
        """Through the tunnel every cookie is Secure (https only) and the browser is told to keep using https."""
        def wrapped(status, headers, exc_info=None):
            out = [(k, v if k.lower() != "set-cookie" or "secure" in v.lower() else v + "; Secure") for k, v in headers]
            out.append(("Strict-Transport-Security", "max-age=31536000"))
            return start_response(status, out, exc_info)
        return wrapped

    def _known_host(self, environ):
        """With an admin key Agent HQ is meant to be reached from elsewhere; otherwise only by its own names."""
        if self.config.get("ADMIN_KEY") or os.environ.get("ADMIN_KEY"):
            return True
        return security.host_allowed(environ.get("HTTP_HOST", ""), self.config.get("APP_URL") or os.environ.get("APP_URL", ""),
                                     os.environ.get("ALLOWED_HOSTS", ""))

    # ---- routing: which app answers this address ----
    def __call__(self, environ, start_response):
        path = environ.get("PATH_INFO", "") or "/"
        if path != "/webhooks/whatsapp" and not self._known_host(environ):
            return Response("Not found", status=404)(environ, start_response)
        if tunneled(environ) and path not in ("/webhooks/whatsapp", "/healthz"):
            # a tunnel (ngrok) hands outside visitors over as if they came from this computer: through it, only WhatsApp's
            # webhook is answered; the dashboard, sign-in and API stay private to this computer, unless the owner switched on
            # REMOTE_ACCESS (and the address is https): then signed-in people reach their brands, never the admin screens
            if not self.remote_allowed(environ, path):
                return Response("Not found", status=404)(environ, start_response)
            start_response = self._secure(start_response)
        if path == "/healthz":                      # "ok" or "problem" and nothing more: for an outside service that polls an address
            wrong = self.problems()
            return Response("problem" if wrong else "ok", status=503 if wrong else 200, mimetype="text/plain",
                            headers={"Cache-Control": "no-store"})(environ, start_response)
        if path == "/login" or path.startswith(("/auth/", "/api/hub/", "/webhooks/", "/invite/")):
            return self.web(environ, start_response)
        m = re.match(r"^/w/([a-z0-9][a-z0-9-]{1,30})(/.*)?$", path)
        if m:
            app = self.apps.get(m.group(1))
            if app is None or m.group(1) == "main":
                return Response("Not found", status=404)(environ, start_response)
            if m.group(2) is None:
                return Response(status=302, headers={"Location": f"/w/{m.group(1)}/"})(environ, start_response)
            environ = dict(environ, SCRIPT_NAME=environ.get("SCRIPT_NAME", "") + f"/w/{m.group(1)}", PATH_INFO=m.group(2))
            return app(environ, start_response)
        return self.apps["main"](environ, start_response)


LOCAL_ONLY = ("/api/hub/backup", "/api/hub/whatsapp", "/api/hub/pictures", "/api/hub/people", "/api/hub/invites", "/api/hub/workspaces")
TUNNEL_HOSTS = (".ngrok-free.dev", ".ngrok-free.app", ".ngrok.app", ".ngrok.dev", ".ngrok.io", ".trycloudflare.com")


def tunneled(environ) -> bool:
    """Did this request come in through a tunnel or proxy (so its 127.0.0.1 address is not really this computer)?"""
    host = environ.get("HTTP_HOST", "").split(":")[0].lower()
    return bool(environ.get("HTTP_X_FORWARDED_FOR") or environ.get("HTTP_X_FORWARDED_HOST") or environ.get("HTTP_FORWARDED")
                or environ.get("HTTP_NGROK_TRACE_ID") or host.endswith(TUNNEL_HOSTS))


def create_hub(config=None):
    return Hub(config)


def login_redirect(prefix=""):
    return redirect("/login?next=" + (prefix or "") + "/")
