"""Tells the owner when something needs them: a Windows notification when a video is ready for their OK, or when one failed.
Clicking it opens the dashboard. Nothing leaves the computer. On other systems, or with notifications switched off, it is silent."""
import hashlib
import json
import os
import subprocess
import sys
from xml.sax.saxutils import escape, quoteattr
from . import trace

SCRIPT = (
    "$ErrorActionPreference='Stop';"
    "[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] > $null;"
    "[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] > $null;"
    "$x = New-Object Windows.Data.Xml.Dom.XmlDocument; $x.LoadXml($env:HQ_TOAST);"
    "$t = [Windows.UI.Notifications.ToastNotification]::new($x);"
    "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier("
    "'{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\\WindowsPowerShell\\v1.0\\powershell.exe').Show($t)"
)
SEEN_LIMIT = 300


def toast_xml(title: str, text: str, url: str) -> str:
    return (f"<toast activationType=\"protocol\" launch={quoteattr(url)}><visual><binding template=\"ToastGeneric\">"
            f"<text>{escape(title[:80])}</text><text>{escape(text[:200])}</text></binding></visual></toast>")


def windows_toast(title: str, text: str, url: str) -> bool:
    if sys.platform != "win32":
        return False
    env = dict(os.environ, HQ_TOAST=toast_xml(title, text, url))   # the text travels as data, never inside the script
    try:
        proc = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", SCRIPT], env=env, capture_output=True,
                              timeout=30, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return proc.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def version(post: dict) -> str:
    """Changes whenever what the owner would be approving changes: the cut, the texts or where it goes."""
    what = [post.get("seo"), post.get("caption"), post.get("platforms"), post.get("revisions"), (post.get("edit") or {}).get("cut")]
    at = (post.get("edit") or {}).get("publish_at")
    return hashlib.sha1(json.dumps(what + ([at] if at else []), sort_keys=True, default=str).encode()).hexdigest()[:8]


class Notifier:
    def __init__(self, store, url="http://127.0.0.1:5057/", send=windows_toast):
        self.store, self.url, self.send = store, url, send
        self.hooks = []   # more ways to tell the owner (WhatsApp): each gets (ready posts, failed posts)

    @property
    def on(self) -> bool:
        return bool(self.store.get_setting("notify", True))

    def warn(self, warnings):
        """Lookout found something in the way of an upload."""
        if self.on:
            self.send("Agent HQ: check before the next upload", " ".join(w["text"] for w in warnings[:2]), self.url)

    def late(self, findings):
        """Chief found an upload that is late."""
        if self.on:
            self.send("Agent HQ: an upload is late", " ".join(f["text"] for f in findings[:2]), self.url)

    def mark(self, post):
        """This version was just shown to the owner another way, so check() does not send it again."""
        seen = list(self.store.get_setting("notified", []) or [])
        self.store.set_setting("notified", (seen + [f"{post['id']}:ready:{version(post)}"])[-SEEN_LIMIT:])

    def check(self) -> int:
        """One notification for the posts that newly need the owner. Returns how many posts it was about."""
        seen = list(self.store.get_setting("notified", []) or [])
        ready = [p for p in self.store.posts_in(("ready_for_approval",)) if f"{p['id']}:ready:{version(p)}" not in seen]
        failed = [p for p in self.store.posts_in(("failed", "blocked")) if f"{p['id']}:{p['status']}" not in seen]
        if not ready and not failed:
            return 0
        self.store.set_setting("notified", (seen + [f"{p['id']}:ready:{version(p)}" for p in ready]
                                            + [f"{p['id']}:{p['status']}" for p in failed])[-SEEN_LIMIT:])
        for hook in self.hooks:
            try:
                hook(ready, failed)
            except Exception:
                trace.note("notifier hook")
        if not self.on:
            return 0
        if ready:
            title = "Ready for your OK" if len(ready) == 1 else f"{len(ready)} videos ready for your OK"
            text = "; ".join(p["title"][:60] for p in ready[:3])
            self.send(f"Agent HQ: {title}", text, self.url)
        if failed:
            self.send("Agent HQ: something needs a look", "; ".join(f"{p['title'][:50]}: {(p['error'] or p['status'])[:60]}"
                                                                   for p in failed[:2]), self.url)
        return len(ready) + len(failed)
