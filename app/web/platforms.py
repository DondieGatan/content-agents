"""The manager's check, resuming a paused platform, and connecting TikTok and YouTube."""
from ..pipeline import WorkflowError
from ..platforms import PLATFORMS
from ..platforms import new_oauth_state
from ..poster import PostError
from flask import abort
from flask import jsonify
from flask import redirect
from flask import request
import time


def register(app, c):
    cfg, chief, clients, guarded, lookout, oauth_states, store = c.cfg, c.chief, c.clients, c.guarded, c.lookout, c.oauth_states, c.store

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
        if platform == "facebook":
            raise WorkflowError("Facebook connects through Buffer: connect your Facebook Page in Buffer, then paste your Buffer key on the Facebook card.")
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
        if platform == "facebook":
            c.buffer.drop("facebook")
        else:
            store.delete_connection(platform)
        store.log("postie", None, f"Disconnected {PLATFORMS[platform]}")
        return jsonify(ok=True)
