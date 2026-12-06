"""Who may call the API: an admin key, this computer only, or a signed-in member of the workspace with a high enough role."""
from ..accounts import RANK
from ..accounts import required_role
from flask import abort
from flask import jsonify
from flask import request
from flask import session
from functools import wraps
import hmac


def make_access(cfg, accounts, workspace):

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
    return signed_in, guarded, me_info
