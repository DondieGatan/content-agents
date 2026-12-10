"""Postie: the posting agent. Two adapters behind one interface.

DryRunPoster writes the finished post to outbox/ and posts nothing anywhere (the default).
WebhookPoster sends the post as JSON to a URL you control, such as an n8n, Make or Zapier webhook, which does the real publishing.
Neither one is ever called for a post that has not been approved by a person (the pipeline enforces that)."""
import hashlib
import hmac
import json
import os
from urllib.parse import urlparse

import requests


class PostError(RuntimeError):
    pass


class AuthExpired(PostError):
    """The platform no longer accepts the saved sign-in: only signing in again helps (a busy server or a lost connection is not this)."""


def payload_for(post: dict, brand: dict) -> dict:
    return {
        "brand": brand["name"],
        "post_id": post["id"],
        "title": post["title"],
        "caption": post["caption"],
        "scheduled_at": post["scheduled_at"],
        "media": {"feed": f"{post['id']}_feed.jpg", "story": f"{post['id']}_story.jpg"},
    }


class DryRunPoster:
    name = "dry-run"

    def __init__(self, outbox: str):
        self.outbox = outbox

    def post(self, post: dict, brand: dict) -> str:
        os.makedirs(self.outbox, exist_ok=True)
        path = os.path.join(self.outbox, f"post_{int(post['id'])}.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(payload_for(post, brand), f, ensure_ascii=False, indent=2)
        return f"dry-run:{os.path.basename(path)}"


class WebhookPoster:
    name = "webhook"

    def __init__(self, url: str, secret: str = "", timeout: int = 10, allow_http_localhost: bool = False):
        parsed = urlparse(url)
        local = parsed.hostname in ("localhost", "127.0.0.1", "::1")
        if parsed.scheme != "https" and not (allow_http_localhost and parsed.scheme == "http" and local):
            raise ValueError("The webhook URL must be https.")
        self.url, self.secret, self.timeout = url, secret, timeout

    def post(self, post: dict, brand: dict) -> str:
        body = json.dumps(payload_for(post, brand), ensure_ascii=False).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if self.secret:
            headers["X-Signature"] = "sha256=" + hmac.new(self.secret.encode(), body, hashlib.sha256).hexdigest()
        try:
            r = requests.post(self.url, data=body, headers=headers, timeout=self.timeout, allow_redirects=False)
        except requests.RequestException as exc:
            raise PostError(f"The webhook could not be reached: {type(exc).__name__}") from exc
        if not 200 <= r.status_code < 300:
            raise PostError(f"The webhook answered {r.status_code}.")
        return f"webhook:{r.status_code}"
