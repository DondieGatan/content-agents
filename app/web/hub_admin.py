"""The admin's side of the hub: picture keys, WhatsApp (keys and the webhook), the backup, people and workspaces."""
import io
import json
import os
import re
import threading

from datetime import date
from flask import jsonify, request, send_file
from .. import ROOT, backup, pictures
from ..accounts import AccountError, ROLES
from .hub_common import TEMPLATE_BRAND


def register(hub, c):
    acc, need_admin, need_user, pictures_status, self = c.acc, c.need_admin, c.need_user, c.pictures_status, c.self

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
            self.whatsapp.note_bad_signature()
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

    def link_url(token):
        base = (self.config.get("APP_URL") or os.environ.get("APP_URL", "")).rstrip("/") or request.host_url.rstrip("/")
        return f"{base}/invite/{token}"

    def note(slugs, message, actor):
        for slug in slugs:
            if slug in self.apps:
                self.apps[slug].extensions["hq"]["store"].log("chief", None, message, actor=actor)

    @hub.get("/api/hub/invites")
    def invites():
        need_admin()
        return jsonify(invites=acc.pending_links())

    @hub.post("/api/hub/invites")
    def new_invite():
        admin = need_admin()
        body = request.get_json(silent=True) or {}
        token, expires = acc.create_invite(admin["id"], body.get("roles"), body.get("email"), body.get("days"))
        roles = {s: r for s, r in (body.get("roles") or {}).items() if acc.workspace(s) and r in ROLES}
        note(roles, f"Made an invite link ({', '.join(f'{s}: {r}' for s, r in roles.items())})", admin["email"])
        return jsonify(url=link_url(token), expires_at=expires, invites=acc.pending_links()), 201

    @hub.post("/api/hub/invites/<int:link_id>/revoke")
    def revoke_invite(link_id):
        admin = need_admin()
        acc.revoke_link(link_id)
        note(["main"], f"Cancelled invite or reset link #{link_id}", admin["email"])
        return jsonify(invites=acc.pending_links())

    @hub.post("/api/hub/people/<int:user_id>/reset-link")
    def reset_link(user_id):
        admin = need_admin()
        token, expires = acc.create_reset(admin["id"], user_id)
        note(["main"], f"Made a password-reset link for {(acc.user(user_id) or {}).get('email', user_id)}", admin["email"])
        return jsonify(url=link_url(token), expires_at=expires, invites=acc.pending_links()), 201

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
