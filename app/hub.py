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
from datetime import date, timedelta

from flask import Flask, jsonify, redirect, request, send_file, send_from_directory, session
from werkzeug.wrappers import Response

from . import ROOT, create_app, start_ticker
from .accounts import ROLES, AccountError, Accounts
from .whatsapp import WhatsAppBot
from .dev_desk import DevDesk
from . import backup, pictures, security
from .store import WORKING

LOCAL = ("127.0.0.1", "::1")
TEMPLATE_BRAND = {"name": "", "handle": "", "location": "", "voice": "Friendly, clear and short.", "call_to_action": "Follow for more!",
                  "tagline": "", "caption_emoji": [], "currency": "", "drinks": [], "other_prices": [], "hashtags": [], "max_hashtags": 5,
                  "max_emojis": 2, "max_chars": 300, "banned_phrases": ["guaranteed", "click the link", "100% real"], "time_zone": "Asia/Dubai",
                  "slots": ["12:00", "18:30"], "daily_cap": 2,
                  "video": {"max_seconds": 60, "hard_max_seconds": 180, "min_seconds": 3, "jump_cuts": True, "silence_db": -35,
                            "min_silence": 0.6, "loudness": -14},
                  "seo": {"keywords": [], "topics": []},
                  "platforms": {"tiktok": {"slots": ["12:30", "19:00"], "daily_cap": 2}, "youtube": {"slots": ["17:00"], "daily_cap": 1}}}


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
        self.web = self._hub_app()

    # ---- workspaces ----
    def _mount(self, ws):
        cfg = {k: v for k, v in self.config.items() if k not in ("ACCOUNTS_OBJ", "WHATSAPP_HTTP") and not k.startswith("DEV_")}
        cfg.update(DATA_DIR=ws["data_dir"], BRAND_FILE=ws["brand_file"], ACCOUNTS=self.accounts, WORKSPACE=ws["slug"], SECRET_KEY=self.secret,
                   OAUTH_ROUTES=self.routes, URL_PREFIX="" if ws["slug"] == "main" else f"/w/{ws['slug']}")
        self.apps[ws["slug"]] = create_app(cfg)
        return self.apps[ws["slug"]]

    def _hook(self, slug):
        hq = self.apps[slug].extensions["hq"]
        hq["notifier"].hooks.append(lambda ready, failed, s=slug: self.whatsapp.notify(s, ready, failed))
        hq["lookout"].hooks.append(lambda warnings, s=slug: self.whatsapp.warn(s, warnings))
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

    # ---- restarting after a change made from WhatsApp ----
    def _idle(self):
        """No video is being made or posted, so Agent HQ can stop for a moment."""
        for app in self.apps.values():
            hq = app.extensions["hq"]
            if hq["store"].posts_in((*WORKING, "posting")) or hq["autopilot"].status()["busy"] or hq["pipeline"]._tick_lock.locked():
                return False
        return not self.accounts.get("wa_meetings", [])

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

        @hub.get("/login")
        def login_page():
            return send_from_directory(hub.static_folder, "login.html")

        @hub.get("/api/hub/me")
        def who():
            u = me()
            if not u:
                return jsonify(user=None, setup=acc.count() == 0)
            spaces = [dict(w, url="/" if w["slug"] == "main" else f"/w/{w['slug']}/") for w in acc.my_workspaces(u["id"])]
            return jsonify(user=u, workspaces=spaces, whatsapp=self.whatsapp.status() if u["admin"] else {"ready": self.whatsapp.status()["ready"]},
                           pictures=pictures_status() if u["admin"] else None,
                           roles=list(ROLES))

        @hub.post("/auth/setup")
        def setup():
            if acc.count():
                raise AccountError("The admin account already exists: sign in.")
            body = request.get_json(silent=True) or {}
            uid = acc.create_user(body.get("email"), body.get("password"), body.get("name"), admin=True)
            start_session(uid)
            return jsonify(ok=True)

        @hub.post("/auth/login")
        def login():
            body = request.get_json(silent=True) or {}
            uid = acc.check_login(body.get("email"), body.get("password"), body.get("code", ""))
            start_session(uid)
            return jsonify(ok=True)

        @hub.post("/auth/logout")
        def logout():
            session.clear()
            return jsonify(ok=True)

        @hub.post("/api/hub/password")
        def password():
            body = request.get_json(silent=True) or {}
            uid = need_user()["id"]
            acc.change_password(uid, body.get("old"), body.get("new"))
            start_session(uid)          # this browser stays signed in; every other one is signed out
            return jsonify(ok=True)

        @hub.post("/api/hub/2fa/<step>")
        def two_step(step):
            u, body = need_user(), request.get_json(silent=True) or {}
            if step == "start":
                secret, uri = acc.start_totp(u["id"])
                return jsonify(secret=secret, uri=uri)
            if step == "confirm":
                acc.confirm_totp(u["id"], body.get("code"))
                start_session(u["id"])
            elif step == "off":
                acc.stop_totp(u["id"], body.get("code"))
                start_session(u["id"])
            else:
                return jsonify(error="Not found."), 404
            return jsonify(user=acc.user(u["id"]))

        def pictures_status():
            account, token = pictures.cloudflare_keys(acc)
            return {"ready": bool(account and token), "has_account": bool(account), "has_token": bool(token)}

        @hub.post("/api/hub/pictures/<step>")
        def picture_keys(step):
            need_admin()
            body = request.get_json(silent=True) or {}
            if step == "keys":
                try:
                    account, token = pictures.clean_cloudflare_keys(body.get("account", ""), body.get("token", ""))
                except ValueError as exc:
                    raise AccountError(str(exc)) from None
                saved = acc.get("cf_keys", {}) or {}
                saved.update({k: v for k, v in (("account", account), ("token", token)) if v})
                acc.set("cf_keys", saved)
                return jsonify(pictures_status())
            if step == "remove":
                acc.set("cf_keys", {})
                return jsonify(pictures_status())
            if step == "test":                      # one tiny picture: proves the keys work
                account, token = pictures.cloudflare_keys(acc)
                if not (account and token):
                    raise AccountError("Save the Account ID and the token first.")
                try:
                    pictures.cloudflare_image(account, token, "a red apple on a white table", size=(256, 256),
                                              http=self.config.get("HTTP") or pictures.requests)
                except pictures.ImageUnavailable as exc:
                    raise AccountError(str(exc)) from None
                return jsonify(ok=True)
            return jsonify(error="Not found."), 404

        @hub.post("/api/hub/whatsapp/<step>")
        def whatsapp(step):
            u, body = need_user(), request.get_json(silent=True) or {}
            if step == "keys":
                need_admin()
                try:
                    return jsonify(self.whatsapp.set_keys(body.get("token", ""), body.get("phone_id", ""), body.get("secret", "")))
                except ValueError as exc:
                    raise AccountError(str(exc)) from None
            if step == "link":
                if not self.whatsapp.status()["ready"]:
                    raise AccountError("The admin adds the WhatsApp keys first (Account > WhatsApp).")
                return jsonify(code=acc.pairing_code(u["id"]))
            if step == "unlink":
                acc.unpair(u["id"])
                return jsonify(user=acc.user(u["id"]))
            return jsonify(error="Not found."), 404

        @hub.get("/webhooks/whatsapp")
        def wa_verify():
            answer = self.whatsapp.verify(request.args.get("hub.mode"), request.args.get("hub.verify_token"), request.args.get("hub.challenge", ""))
            return (answer, 200) if answer is not None else ("Forbidden", 403)

        @hub.post("/webhooks/whatsapp")
        def wa_message():
            raw = request.get_data()
            if not self.whatsapp.signature_ok(raw, request.headers.get("X-Hub-Signature-256", "")):
                return "Forbidden", 403
            try:
                payload = json.loads(raw or b"{}")
            except ValueError:
                return "Bad request", 400
            threading.Thread(target=self.whatsapp.handle, args=(payload,), daemon=True).start()   # answer WhatsApp at once
            return "OK", 200

        @hub.post("/api/hub/backup")
        def make_backup():
            admin = need_admin()
            body = request.get_json(silent=True) or {}
            acc.confirm_password(admin["id"], body.get("password"))
            env = self.config.get("ENV_FILE") or os.path.join(ROOT, ".env")
            try:
                blob = backup.make(self.data_dir, body.get("secret"), extra=[(env, ".env")])
            except backup.BackupError as exc:
                raise AccountError(str(exc)) from None
            return send_file(io.BytesIO(blob), mimetype="application/octet-stream", as_attachment=True,
                             download_name=f"agent-hq-backup-{date.today():%Y-%m-%d}.hqbackup")

        @hub.get("/api/hub/people")
        def people():
            need_admin()
            return jsonify(users=acc.users(), workspaces=[{"slug": w["slug"], "name": w["name"]} for w in acc.workspaces()], roles=list(ROLES))

        @hub.post("/api/hub/people")
        def add_person():
            need_admin()
            body = request.get_json(silent=True) or {}
            uid = acc.create_user(body.get("email"), body.get("password"), body.get("name"))
            for slug, role in (body.get("roles") or {}).items():
                if acc.workspace(slug) and role in ROLES:
                    acc.set_role(uid, slug, role)
            return jsonify(users=acc.users()), 201

        @hub.post("/api/hub/people/<int:user_id>/<action>")
        def person(user_id, action):
            admin = need_admin()
            body = request.get_json(silent=True) or {}
            if action == "remove":
                if user_id == admin["id"]:
                    raise AccountError("You cannot remove yourself.")
                acc.remove_user(user_id)
            elif action == "role":
                if not acc.workspace(body.get("slug", "")):
                    raise AccountError("No such workspace.")
                acc.set_role(user_id, body["slug"], body.get("role", "none"))
            else:
                return jsonify(error="Not found."), 404
            return jsonify(users=acc.users())

        @hub.post("/api/hub/workspaces")
        def new_workspace():
            need_admin()
            body = request.get_json(silent=True) or {}
            name = " ".join(str(body.get("name") or "").split())[:60]
            if not name:
                raise AccountError("Give the brand a name.")
            handle = str(body.get("handle") or "").strip()[:40]
            if handle and not handle.startswith("@"):
                handle = "@" + handle
            brand = json.loads(json.dumps(TEMPLATE_BRAND))
            brand.update(name=name, handle=handle or "@" + re.sub(r"[^a-z0-9_]", "", name.lower())[:30],
                         voice=" ".join(str(body.get("voice") or brand["voice"]).split())[:300],
                         call_to_action=" ".join(str(body.get("call_to_action") or brand["call_to_action"]).split())[:120],
                         hashtags=[("#" + h.lstrip("#"))[:40] for h in re.split(r"[\s,]+", str(body.get("hashtags") or "")) if h.strip("#")][:12])
            brand["seo"]["keywords"] = [k.strip()[:40] for k in str(body.get("keywords") or "").split(",") if k.strip()][:10]
            slug, _ = self.add_workspace(name, brand)
            return jsonify(slug=slug, url=f"/w/{slug}/", workspaces=[{"slug": w["slug"], "name": w["name"]} for w in acc.workspaces()]), 201

        return hub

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
        if tunneled(environ) and path != "/webhooks/whatsapp":
            # a tunnel (ngrok) hands outside visitors over as if they came from this computer: through it, only WhatsApp's
            # webhook is answered; the dashboard, sign-in and API stay private to this computer
            return Response("Not found", status=404)(environ, start_response)
        if path == "/login" or path.startswith(("/auth/", "/api/hub/", "/webhooks/")):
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
