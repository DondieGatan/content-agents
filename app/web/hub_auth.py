"""Signing in and out, the first admin account, the password and the second step."""
from flask import jsonify, request, send_from_directory, session
from ..accounts import AccountError, ROLES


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
