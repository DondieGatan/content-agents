"""TikTok through Buffer: an approved video is published on TikTok by itself, public and with its caption and hashtags.

TikTok only lets an app it has reviewed do that, and its "upload to inbox" way cannot carry a caption. Buffer's TikTok connection is
reviewed, and its API (free plan included) takes the video file itself, so nothing has to be put on a public address. The owner makes
a Buffer account, connects TikTok there and pastes an API key here; the key stays in the local database."""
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
BUFFER_REF = "handed to Buffer: it is publishing it on TikTok"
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

    def connected(self) -> bool:
        s = self.saved()
        return bool(s.get("key") and s.get("channel") and s.get("organization"))

    def status(self) -> dict:
        return {"connected": self.connected(), "account": self.saved().get("account", ""),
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
        """Check the key, find the TikTok channel in that Buffer account and keep both. Returns the account's name."""
        key = str(key or "").strip()
        if not 20 <= len(key) <= 300 or any(c.isspace() or not c.isprintable() or ord(c) > 126 for c in key):
            raise ValueError("That does not look like a Buffer API key: copy it from Buffer under Settings, API.")
        account = self._gql(key, "query { account { organizations { id } } }").get("account") or {}
        for org in account.get("organizations") or []:
            channels = self._gql(key, "query { channels(input: { organizationId: %s }) { id service name displayName "
                                      "isDisconnected isLocked } }" % _text(org["id"])).get("channels") or []
            for c in channels:
                if c.get("service") == "tiktok" and not c.get("isDisconnected") and not c.get("isLocked"):
                    name = str(c.get("displayName") or c.get("name") or "TikTok account")[:80]
                    self.store.set_setting(SETTING, {"key": key, "organization": org["id"], "channel": c["id"], "account": name, "saved_at": iso(self.clock())})
                    self.store.set_connection_problem("buffer", "")
                    return name
        raise ValueError("The key works, but there is no TikTok channel in that Buffer account. Connect your TikTok in Buffer "
                         "first (Channels, Connect), then save the key again.")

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
        if not self.connected():
            raise PostError("Buffer is not connected. Add the Buffer key under Platforms.")
        saved = self.saved()
        caption = ((post.get("seo") or {}).get("tiktok") or {}).get("caption", "").strip()
        if not caption:
            raise PostError("This video has no TikTok caption yet.")
        asset = self._upload(saved["key"], saved["organization"], files["video"])
        video = {"id": asset}
        cover_ms = int(float((post.get("thumb") or {}).get("at") or 0) * 1000)
        if cover_ms:
            video["metadata"] = {"thumbnailOffset": cover_ms}
        wanted = {"text": caption, "channelId": saved["channel"], "schedulingType": "automatic", "mode": "shareNow",
                  "assets": [{"video": video}]}
        try:
            made = self._gql(saved["key"], "mutation Create($input: CreatePostInput!) { createPost(input: $input) { %s } }" % DONE,
                             {"input": wanted}).get("createPost") or {}
        except BufferUnsure:     # the post may have arrived even though the answer did not
            raise PostError("Buffer did not answer after getting the post. Check Buffer and TikTok before trying again, "
                            "so it is not posted twice.") from None
        sent = made.get("post")
        if not sent or not sent.get("id"):
            raise PostError("Buffer did not accept the post: " + str(made.get("message") or "no reason given")[:200])
        for _ in range(6):   # TikTok usually has it within a minute; later runs keep asking if not
            state = self._state(sent)
            if state is not None:
                return state
            self.sleep(5)
            try:
                sent = self.lookup(sent["id"]) or sent
            except PostError:
                break        # it is with Buffer: never report a failure that would send it a second time
        return f"buffer:{sent['id']} {BUFFER_REF}"

    @staticmethod
    def _state(sent):
        """The ref of a post TikTok has, None while Buffer is still working; a post Buffer gave up on raises."""
        if sent.get("status") == "sent":
            link = str(sent.get("externalLink") or "")
            return link if link.startswith("https://") else f"buffer:{sent['id']} public"
        if sent.get("status") == "error":
            raise BufferGaveUp("Buffer could not publish it on TikTok: "
                            + str((sent.get("error") or {}).get("message") or "no reason given")[:200])
        return None

    def lookup(self, post_id) -> dict:
        return self._gql(self.saved().get("key", ""),
                         "query { post(input: { id: %s }) { id status externalLink error { message } } }" % _text(post_id)).get("post")

    def check(self, ref):
        """For a post handed over earlier: its ref once TikTok has it, None while it is still on the way."""
        post_id = (ref or "").split(" ")[0].partition(":")[2]
        sent = self.lookup(post_id)
        if not sent:
            raise BufferGaveUp("Buffer no longer has this post. Check TikTok before sending it again.")
        return self._state(sent)
