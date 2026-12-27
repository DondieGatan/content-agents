"""Signing in and out, the first admin account, the password and the second step."""
from flask import jsonify, request, send_from_directory, session
from ..accounts import AccountError, ROLES
from ..security import client_ip


def register(hub, c):
    acc, me, need_user, pictures_status, self, start_session = c.acc, c.me, c.need_user, c.pictures_status, c.self, c.start_session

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

    def visitor():
        return client_ip(request.headers.get) or request.remote_addr or "?"

    def guard_guesses():
        if self.throttle.blocked(visitor()):
            raise AccountError("Too many wrong tries from this address: wait ten minutes and try again.")

    @hub.post("/auth/login")
    def login():
        body = request.get_json(silent=True) or {}
        guard_guesses()
        try:
            uid = acc.check_login(body.get("email"), body.get("password"), body.get("code", ""))
        except AccountError as err:
            if str(err) != "CODE_NEEDED":
                self.throttle.fail(visitor())
            raise
        self.throttle.clear(visitor())
        start_session(uid)
        return jsonify(ok=True)

    # ---- invite links and password-reset links (made by the admin: app/accounts.py) ----
    @hub.get("/invite/<token>")
    def invite_page(token):
        return send_from_directory(hub.static_folder, "invite.html")

    @hub.get("/api/hub/invite/<token>")
    def invite_info(token):
        guard_guesses()
        info = acc.link_info(token)
        if info is None:
            self.throttle.fail(visitor())
            return jsonify(error="This link is not valid any more. Ask for a new one."), 404
        return jsonify(info)

    @hub.post("/auth/invite/<token>")
    def invite_redeem(token):
        body = request.get_json(silent=True) or {}
        guard_guesses()
        info = acc.link_info(token)
        try:
            uid = acc.redeem_link(token, body.get("password"), body.get("email"), body.get("name"))
        except AccountError:
            self.throttle.fail(visitor())
            raise
        who = (acc.user(uid) or {}).get("email", "")
        for slug in (acc.role(uid, w["slug"]) and w["slug"] for w in acc.workspaces()):
            if slug and slug in self.apps:
                self.apps[slug].extensions["hq"]["store"].log(
                    "chief", None, ("Joined with an invite link" if info and info["kind"] == "invite" else "Chose a new password with a reset link"), actor=who)
        if info and info["kind"] == "reset":                # never signed in by a reset link: the second step (if any) still comes first
            return jsonify(ok=True, kind="reset")
        start_session(uid)
        return jsonify(ok=True, kind="invite")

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
