"""TikTok and Facebook through Buffer: an approved video is published there by itself, public and with its caption and hashtags.

TikTok only lets an app it has reviewed do that, and its "upload to inbox" way cannot carry a caption. Buffer's TikTok connection is
reviewed, and its API (free plan included) takes the video file itself, so nothing has to be put on a public address. The owner makes
a Buffer account, connects TikTok and/or a Facebook Page there and pastes one API key here; the key stays in the local database.
Facebook has no app connection of its own in Agent HQ (Meta only lets a reviewed app post to a Page): Buffer's reviewed connection is the way."""
import base64
import json
import os
import time

import requests

from .poster import AuthExpired, PostError
from .store import iso, parse_iso, utcnow

API = "https://api.buffer.com"
UPLOADS = "https://uploads.buffer.com/uploads"
SETTING = "buffer"
KEY_LIFE_DAYS = 365   # Buffer's longest key; the owner may have chosen a shorter one, so the warning comes early
WARN_AFTER_DAYS = 330
BUFFER_PREFIX = "handed to Buffer: it is publishing it on"
BUFFER_REF = BUFFER_PREFIX + " TikTok"
SERVICES = {"tiktok": "TikTok", "facebook": "Facebook"}     # the Buffer channels that carry Agent HQ's videos
REEL_MAX_SECONDS = 90                                       # longer videos go to a Facebook Page as an ordinary video post
ONE_REQUEST = 100 * 1024 * 1024   # the largest file Buffer's upload service takes in one request

DONE = "... on PostActionSuccess { post { id status externalLink error { message } } } ... on MutationError { message }"


class BufferUnsure(PostError):
    """No usable answer (offline, or a broken reply): what was asked may or may not have happened."""


class BufferGaveUp(PostError):
    """Buffer says this post will not be published."""


def _text(value) -> str:
    """A value written inside a GraphQL query (JSON strings are valid GraphQL strings)."""
    return json.dumps(str(value))


class Buffer:
    name = "buffer"

    def __init__(self, store, http=requests, sleep=time.sleep, clock=utcnow):
        self.store, self.http, self.sleep, self.clock = store, http, sleep, clock

    def saved(self) -> dict:
        return self.store.get_setting(SETTING, {}) or {}

    def channels(self) -> dict:
        """{service: {"id", "name"}} for the channels found when the key was saved. A key saved when only TikTok existed is read too."""
        s = self.saved()
        found = {k: dict(v) for k, v in (s.get("channels") or {}).items() if k in SERVICES and isinstance(v, dict) and v.get("id")}
        if s.get("channel") and "tiktok" not in found:
            found["tiktok"] = {"id": s["channel"], "name": s.get("account", "")}
        return found

    def has(self, service) -> bool:
        s = self.saved()
        return bool(s.get("key") and s.get("organization") and service in self.channels())

    def connected(self) -> bool:
        """A usable key with at least one channel (the key-level checks: how old it is, whether Buffer still accepts it)."""
        return any(self.has(service) for service in SERVICES)

    def status(self, service="tiktok") -> dict:
        s, mine = self.saved(), self.channels().get(service) or {}
        return {"connected": self.has(service), "key_saved": bool(s.get("key") and s.get("organization")),
                "account": mine.get("name") or ("" if service != "tiktok" else s.get("account", "")),
                "problem": self.store.connection_problem("buffer") if self.connected() else ""}

    def _refused(self, key):
        """Buffer will not take this key. If it is the saved one, the card must stop saying Connected (a new key being tried is not)."""
        why = "Buffer refused the API key: make a new one in Buffer under Settings, API."
        if key and key == self.saved().get("key"):
            self.store.set_connection_problem("buffer", why)
        return AuthExpired(why)

    def _gql(self, key, query, variables=None) -> dict:
        try:
            r = self.http.post(API, json={"query": query, "variables": variables or {}},
                               headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"}, timeout=30)
        except requests.RequestException:
            raise BufferUnsure("Buffer could not be reached. Check the internet connection.") from None
        if r.status_code == 401:
            raise self._refused(key)
        try:
            body = r.json()
        except ValueError:
            body = {}
        if body.get("errors"):
            err = body["errors"][0] or {}
            code = str((err.get("extensions") or {}).get("code", ""))
            if code == "UNAUTHORIZED":
                raise self._refused(key)
            raise PostError(f"Buffer refused: {code} {str(err.get('message', ''))[:160]}".strip())
        if r.status_code != 200 or not isinstance(body.get("data"), dict):
            raise BufferUnsure(f"Buffer did not answer properly (HTTP {r.status_code}).")
        return body["data"]

    # ---- connecting -------------------------------------------------------------------------------------------------
    def connect(self, key) -> str:
        """Check the key, find the TikTok and Facebook channels in that Buffer account and keep both. Returns the names found."""
        key = str(key or "").strip()
        if not 20 <= len(key) <= 300 or any(c.isspace() or not c.isprintable() or ord(c) > 126 for c in key):
            raise ValueError("That does not look like a Buffer API key: copy it from Buffer under Settings, API.")
        account = self._gql(key, "query { account { organizations { id } } }").get("account") or {}
        for org in account.get("organizations") or []:
            channels = self._gql(key, "query { channels(input: { organizationId: %s }) { id service name displayName "
                                      "isDisconnected isLocked } }" % _text(org["id"])).get("channels") or []
            found = {}
            for c in channels:
                service = str(c.get("service") or "")
                if service in SERVICES and service not in found and not c.get("isDisconnected") and not c.get("isLocked"):
                    found[service] = {"id": c["id"], "name": str(c.get("displayName") or c.get("name") or SERVICES[service])[:80]}
            if found:
                names = ", ".join(f"{v['name']} ({SERVICES[k]})" for k, v in found.items())
                self.store.set_setting(SETTING, {"key": key, "organization": org["id"], "channels": found,
                                                 "channel": (found.get("tiktok") or {}).get("id", ""), "account": names[:200],
                                                 "saved_at": iso(self.clock())})
                self.store.set_connection_problem("buffer", "")
                return names
        raise ValueError("The key works, but there is no TikTok or Facebook channel in that Buffer account. Connect one in Buffer "
                         "first (Channels, Connect), then save the key again.")

    def refresh(self) -> str:
        """Look again with the key already saved (a channel was connected in Buffer since)."""
        return self.connect(self.saved().get("key", ""))

    def drop(self, service):
        """Stop using one channel (Facebook, say) but keep the key and the others."""
        s = dict(self.saved())
        left = {k: v for k, v in self.channels().items() if k != service}
        if not left:
            return self.forget()
        s.update(channels=left, channel=(left.get("tiktok") or {}).get("id", ""))
        self.store.set_setting(SETTING, s)

    def key_age_days(self, now) -> int:
        """How old the saved key is. A key saved before this was recorded is counted from now on (the first time it is asked)."""
        s = self.saved()
        if not self.connected():
            return 0
        if not s.get("saved_at"):
            self.store.set_setting(SETTING, dict(s, saved_at=iso(now)))
            return 0
        return max((now - parse_iso(s["saved_at"])).days, 0)

    def forget(self):
        self.store.set_setting(SETTING, {})
        self.store.set_connection_problem("buffer", "")

    # ---- posting ----------------------------------------------------------------------------------------------------
    def _upload(self, key, organization, path) -> str:
        size = os.path.getsize(path)
        if size > ONE_REQUEST:
            raise PostError("This video is over 100 MB, too large to hand to Buffer.")
        meta = ",".join(f"{k} {base64.b64encode(v.encode()).decode()}"
                        for k, v in (("filename", os.path.basename(path)), ("organizationId", organization)))
        with open(path, "rb") as f:
            data = f.read()
        try:
            r = self.http.post(UPLOADS, data=data, timeout=600, headers={
                "Authorization": f"Bearer {key}", "Tus-Resumable": "1.0.0", "Content-Type": "application/offset+octet-stream",
                "Upload-Length": str(size), "Upload-Metadata": meta})
        except requests.RequestException:
            raise PostError("The upload to Buffer was cut off. Try again.") from None
        try:
            body = r.json()
        except ValueError:
            body = {}
        if r.status_code == 403:
            raise PostError("This Buffer key may not upload files: make a new key with the assets permissions switched on.")
        if r.status_code not in (200, 201) or not body.get("id"):
            raise PostError(f"Buffer did not take the video (HTTP {r.status_code}) {str(body.get('message', ''))[:120]}".strip())
        return str(body["id"])

    def post(self, post, platform, brand, files) -> str:
        service = platform if platform in SERVICES else "tiktok"
        name = SERVICES[service]
        if not self.has(service):
            raise PostError(f"Buffer has no {name} channel. Connect it in Buffer, then press Check again under Platforms.")
        saved, channel = self.saved(), self.channels()[service]
        seo = post.get("seo") or {}
        caption = ((seo.get(service) or (seo.get("tiktok") if service == "facebook" else None) or {}).get("caption") or "").strip()
        if not caption:
            raise PostError(f"This video has no {name} caption yet.")
        asset = self._upload(saved["key"], saved["organization"], files["video"])
        video = {"id": asset}
        cover_ms = int(float((post.get("thumb") or {}).get("at") or 0) * 1000)
        if cover_ms and service == "tiktok":
            video["metadata"] = {"thumbnailOffset": cover_ms}
        wanted = {"text": caption, "channelId": channel["id"], "schedulingType": "automatic", "mode": "shareNow",
                  "assets": [{"video": video}]}
        if service == "facebook":
            wanted["metadata"] = {"facebook": {"type": "reel" if self._seconds(post) <= REEL_MAX_SECONDS else "post"}}
        try:
            made = self._gql(saved["key"], "mutation Create($input: CreatePostInput!) { createPost(input: $input) { %s } }" % DONE,
                             {"input": wanted}).get("createPost") or {}
        except BufferUnsure:     # the post may have arrived even though the answer did not
            raise PostError(f"Buffer did not answer after getting the post. Check Buffer and {name} before trying again, "
                            "so it is not posted twice.") from None
        sent = made.get("post")
        if not sent or not sent.get("id"):
            raise PostError("Buffer did not accept the post: " + str(made.get("message") or "no reason given")[:200])
        for _ in range(6):   # the platform usually has it within a minute; later runs keep asking if not
            state = self._state(sent, name)
            if state is not None:
                return state
            self.sleep(5)
            try:
                sent = self.lookup(sent["id"]) or sent
            except PostError:
                break        # it is with Buffer: never report a failure that would send it a second time
        return f"buffer:{sent['id']} {BUFFER_PREFIX} {name}"

    @staticmethod
    def _seconds(post) -> float:
        try:
            return float((((post.get("edit") or {}).get("measured")) or {}).get("seconds") or 0)
        except (TypeError, ValueError):
            return 0.0

    @staticmethod
    def _state(sent, name="TikTok"):
        """The ref of a post the platform has, None while Buffer is still working; a post Buffer gave up on raises."""
        if sent.get("status") == "sent":
            link = str(sent.get("externalLink") or "")
            return link if link.startswith("https://") else f"buffer:{sent['id']} public"
        if sent.get("status") == "error":
            raise BufferGaveUp(f"Buffer could not publish it on {name}: "
                            + str((sent.get("error") or {}).get("message") or "no reason given")[:200])
        return None

    def lookup(self, post_id) -> dict:
        return self._gql(self.saved().get("key", ""),
                         "query { post(input: { id: %s }) { id status externalLink error { message } } }" % _text(post_id)).get("post")

    def check(self, ref):
        """For a post handed over earlier: its ref once TikTok has it, None while it is still on the way."""
        post_id = (ref or "").split(" ")[0].partition(":")[2]
        sent = self.lookup(post_id)
        name = (ref or "").partition(BUFFER_PREFIX)[2].strip() or "TikTok"
        if not sent:
            raise BufferGaveUp(f"Buffer no longer has this post. Check {name} before sending it again.")
        return self._state(sent, name)
