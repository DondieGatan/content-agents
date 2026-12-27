"""The dashboard's prompt box (app/webprompt.py): what the person wrote, what they tapped, and the replies waiting for them."""
from flask import jsonify, request


def register(hub, c):
    need_user, self = c.need_user, c.self

    def from_host():
        """True only for a request from the computer that runs Agent HQ: through the tunnel or a proxy it is False, even for the admin."""
        from ..hub import tunneled
        return not tunneled(request.environ)

    def reply(user, after):
        return jsonify(messages=self.webprompt.inbox(user["id"], after))

    @hub.get("/api/hub/ask")
    def inbox():
        user = need_user()
        return reply(user, request.args.get("after", 0))

    @hub.post("/api/hub/ask")
    def say():
        user = need_user()
        body = request.get_json(silent=True) or {}
        self.webprompt.say(user, body.get("text"), from_host())
        return reply(user, body.get("after", 0))

    @hub.post("/api/hub/ask/tap")
    def tap():
        user = need_user()
        body = request.get_json(silent=True) or {}
        self.webprompt.tap(user, body.get("id"), from_host())
        return reply(user, body.get("after", 0))
