"""The web side's protections: which addresses the dashboard answers to, and what a browser may do with its pages.

  * host check: a page on another site can point its own domain name at 127.0.0.1 ("DNS rebinding") to reach local apps. Only the
    names this Agent HQ is really opened with are answered;
  * headers: no framing (so no hidden "Approve" button under another page), no guessing file types, no address passed on to other
    sites, and a Content-Security-Policy that lets a page run only the scripts served from here (the libraries are in static/vendor)."""
import base64
import hashlib
import os
import re
from urllib.parse import urlsplit

from flask import request

LOCAL_NAMES = {"127.0.0.1", "localhost", "::1"}
INLINE = re.compile(rb"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", re.S)
_seen = {}      # page -> (changed at, hashes), so an edited page is picked up without a restart


def host_allowed(host_header: str, app_url: str = "", extra: str = "") -> bool:
    """extra: more names, separated by commas (ALLOWED_HOSTS). No Host header at all cannot come from a browser."""
    if not host_header:
        return True
    name = (urlsplit("//" + host_header.strip().lower()).hostname or "").rstrip(".")
    own = urlsplit(app_url).hostname if app_url else None
    return name in LOCAL_NAMES or name == own or name in {x.strip().lower() for x in extra.split(",") if x.strip()}


def _hashes(path):
    """'sha256-...' for each script written inside this page."""
    try:
        changed = os.path.getmtime(path)
        if _seen.get(path, (None,))[0] != changed:
            with open(path, "rb") as f:
                page = f.read().replace(b"\r\n", b"\n")      # the browser reads line ends this way before it hashes
            _seen[path] = changed, tuple(f"'sha256-{base64.b64encode(hashlib.sha256(s).digest()).decode()}'" for s in INLINE.findall(page))
        return _seen[path][1]
    except OSError:
        return ()


def policy(static_dir: str) -> str:
    inline = [h for page in ("index.html", "login.html") for h in _hashes(os.path.join(static_dir, page))]
    return "; ".join((
        "default-src 'self'",
        " ".join(["script-src 'self'", *inline]),
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
        "font-src https://fonts.gstatic.com",
        "img-src 'self' data: blob:",
        "media-src 'self' blob:",
        "connect-src 'self'",
        "object-src 'none'",
        "base-uri 'none'",
        "form-action 'self'",
        "frame-ancestors 'none'",
    ))


def protect(app):
    """Add the headers to every answer of a Flask app."""
    @app.after_request
    def _headers(resp):
        resp.headers["Content-Security-Policy"] = policy(app.static_folder)
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Referrer-Policy"] = "no-referrer"
        resp.headers["Cross-Origin-Resource-Policy"] = "same-origin"
        resp.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        if request.path.startswith(("/api/hub/", "/auth/")):
            resp.headers["Cache-Control"] = "no-store"       # these carry account details and the two-step secret
        return resp
    return app
