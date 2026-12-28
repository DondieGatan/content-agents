"""Postie's platform desks: how an approved, scheduled video reaches TikTok and YouTube, and how the owner connects each account.

Three ways to post a video, chosen with VIDEO_POSTING:
  * dry-run (default): writes exactly what would be sent into data/outbox/ and posts nothing;
  * webhook: hands the post to your own n8n / Make / Zapier flow (signed, https only);
  * live: the official APIs. YouTube Data API v3 (resumable upload, then the custom thumbnail) and the TikTok Content Posting API
    (Direct Post, file upload in chunks). Each needs the owner to connect the account once with the Connect button (OAuth).

Honest limits, from the platforms' own rules: a YouTube API project that Google has not audited uploads as PRIVATE only, and a TikTok
app that TikTok has not audited may only post SELF_ONLY (visible to the account owner). Both defaults here are therefore private, and
changing them needs the platform's approval first. Tokens are kept in the local database, never in responses, logs or the repo."""
import base64
import hashlib
import json
import os
import secrets
import time
from urllib.parse import urlencode

import requests

from .poster import AuthExpired, PostError, WebhookPoster

PLATFORMS = {"tiktok": "TikTok", "youtube": "YouTube Shorts", "facebook": "Facebook"}

GOOGLE_AUTH = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN = "https://oauth2.googleapis.com/token"
YT_SCOPES = ("https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly "
             "https://www.googleapis.com/auth/youtube.force-ssl")   # force-ssl: needed to add subtitles to our own videos
YT_CAPTIONS = "https://www.googleapis.com/upload/youtube/v3/captions"
YT_VIDEOS = "https://www.googleapis.com/youtube/v3/videos"
YT_UPLOAD = "https://www.googleapis.com/upload/youtube/v3/videos"
YT_THUMB = "https://www.googleapis.com/upload/youtube/v3/thumbnails/set"
YT_CHANNELS = "https://www.googleapis.com/youtube/v3/channels"
YT_COMMENTS = "https://www.googleapis.com/youtube/v3/commentThreads"
YT_COMMENT_INSERT = "https://www.googleapis.com/youtube/v3/comments"
YT_SEARCH = "https://www.googleapis.com/youtube/v3/search"

TT_AUTH = "https://www.tiktok.com/v2/auth/authorize/"
TT_TOKEN = "https://open.tiktokapis.com/v2/oauth/token/"
TT_USER = "https://open.tiktokapis.com/v2/user/info/"
TT_CREATOR = "https://open.tiktokapis.com/v2/post/publish/creator_info/query/"
TT_INIT = "https://open.tiktokapis.com/v2/post/publish/video/init/"
HELD_REF = "held until you say upload"
STUDIO_REF = "waiting for you to schedule it in TikTok Studio on the web (tiktok.com/tiktokstudio/upload) for this time"
INBOX_REF = "sent to your TikTok inbox: open TikTok, tap the notification and Post it (paste the caption)"
BOOKED_REF = "booked on YouTube: it publishes by itself, even with this computer off"
TT_INBOX_INIT = "https://open.tiktokapis.com/v2/post/publish/inbox/video/init/"   # "Upload to TikTok": a draft in the owner's TikTok inbox
TT_STATUS = "https://open.tiktokapis.com/v2/post/publish/status/fetch/"
TT_SCOPES = "user.info.basic,video.publish,video.upload"

MB = 1024 * 1024


def _safe(r) -> str:
    """A short, token-free description of a failed platform answer."""
    try:
        body = r.json()
    except ValueError:
        return f"HTTP {r.status_code}"
    err = body.get("error")
    if isinstance(err, dict):
        return f"HTTP {r.status_code} {str(err.get('code') or err.get('status') or '')} {str(err.get('message', ''))[:120]}".strip()
    if isinstance(err, str):
        return f"HTTP {r.status_code} {err} {str(body.get('error_description', ''))[:120]}".strip()
    return f"HTTP {r.status_code}"


def payload(post: dict, platform: str, brand: dict) -> dict:
    """What a video post looks like when it leaves (dry run file or webhook body). Never contains tokens."""
    seo = post.get("seo", {}).get(platform, {})
    return {"brand": brand["name"], "post_id": post["id"], "platform": platform, "title": post["title"], "text": seo,
            "scheduled_at": post.get("scheduled_at"), "cover_seconds": (post.get("thumb") or {}).get("at"),
            "media": {"video": f"{post['id']}_video.mp4", "thumbnail": f"{post['id']}_thumb.jpg"}}


class DryRunVideo:
    mode = "dry-run"

    def __init__(self, outbox):
        self.outbox = outbox

    def post(self, post, platform, brand, files) -> str:
        os.makedirs(self.outbox, exist_ok=True)
        path = os.path.join(self.outbox, f"post_{int(post['id'])}_{platform}.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(payload(post, platform, brand), f, ensure_ascii=False, indent=2)
        return f"dry-run:{os.path.basename(path)}"


class WebhookVideo:
    mode = "webhook"

    def __init__(self, url, secret, allow_http_localhost=False):
        self.hook = WebhookPoster(url, secret, allow_http_localhost=allow_http_localhost)

    def post(self, post, platform, brand, files) -> str:
        body = json.dumps(payload(post, platform, brand), ensure_ascii=False).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if self.hook.secret:
            import hmac
            headers["X-Signature"] = "sha256=" + hmac.new(self.hook.secret.encode(), body, hashlib.sha256).hexdigest()
        try:
            r = requests.post(self.hook.url, data=body, headers=headers, timeout=self.hook.timeout, allow_redirects=False)
        except requests.RequestException as exc:
            raise PostError(f"The webhook could not be reached: {type(exc).__name__}") from exc
        if not 200 <= r.status_code < 300:
            raise PostError(f"The webhook answered {r.status_code}.")
        return f"webhook:{platform}:{r.status_code}"


# ---- YouTube -----------------------------------------------------------------------------------------------------------------
class BufferChannel:
    """A platform that has no app connection of its own and goes through the owner's Buffer key (Facebook). It is the poster the
    pipeline asks for that platform: ready once Buffer has a channel for it, and everything else is Buffer's."""
    name = "buffer"
    configured = False          # nothing to connect here: the key is pasted under Platforms (Buffer)
    redirect_uri = privacy = ""

    def __init__(self, buffer, service):
        self.buffer, self.service = buffer, service

    def ready(self) -> bool:
        return self.buffer.has(self.service)

    def post(self, post, platform, brand, files, publish_at=None) -> str:
        return self.buffer.post(post, platform, brand, files)

    def __getattr__(self, item):        # saved(), _gql() and the rest are Buffer's
        if item.startswith("__"):
            raise AttributeError(item)
        return getattr(self.buffer, item)


class YouTube:
    key = "youtube"

    def __init__(self, store, client_id, client_secret, redirect_uri, privacy="private", category="26", http=requests, clock=time.time,
                 made_for_kids=False):
        self.store, self.client_id, self.client_secret, self.redirect_uri = store, client_id, client_secret, redirect_uri
        self.privacy, self.category, self.http, self.clock = privacy, category, http, clock
        self.made_for_kids = bool(made_for_kids)      # a kids channel (brand "made_for_kids"): YouTube must be told every video is for children

    @property
    def configured(self):
        return bool(self.client_id and self.client_secret)

    def auth_url(self, state, verifier):
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        return GOOGLE_AUTH + "?" + urlencode({
            "client_id": self.client_id, "redirect_uri": self.redirect_uri, "response_type": "code", "scope": YT_SCOPES,
            "access_type": "offline", "prompt": "consent", "include_granted_scopes": "true", "state": state,
            "code_challenge": challenge, "code_challenge_method": "S256",
        })

    def finish(self, code, verifier):
        r = self.http.post(GOOGLE_TOKEN, data={"code": code, "client_id": self.client_id, "client_secret": self.client_secret,
                                               "redirect_uri": self.redirect_uri, "grant_type": "authorization_code",
                                               "code_verifier": verifier}, timeout=15)
        if r.status_code != 200:
            raise PostError("Google refused the sign-in: " + _safe(r))
        tok = r.json()
        if not tok.get("refresh_token"):
            raise PostError("Google did not give a long-lived permission. Remove the app's access in your Google account and connect again.")
        data = {"refresh_token": tok["refresh_token"], "access_token": tok.get("access_token", ""),
                "expires_at": self.clock() + int(tok.get("expires_in", 3600)) - 60,
                "connected_at": self.clock()}      # kept across token renewals: Lookout warns before Google's 7-day Testing limit
        name = ""
        ch = self.http.get(YT_CHANNELS, params={"part": "snippet", "mine": "true"},
                           headers={"Authorization": f"Bearer {data['access_token']}"}, timeout=15)
        if ch.status_code == 200 and ch.json().get("items"):
            name = ch.json()["items"][0]["snippet"].get("title", "")
        self.store.save_connection("youtube", data, name or "YouTube channel")
        return name

    def _token(self):
        conn = self.store.get_connection("youtube")
        if not conn:
            raise PostError("YouTube is not connected. Use Connect YouTube first.")
        data = conn["data"]
        if data.get("access_token") and data.get("expires_at", 0) > self.clock():
            return data["access_token"]
        r = self.http.post(GOOGLE_TOKEN, data={"client_id": self.client_id, "client_secret": self.client_secret,
                                               "refresh_token": data["refresh_token"], "grant_type": "refresh_token"}, timeout=15)
        if r.status_code != 200:
            why = "YouTube permission has expired or was removed: connect again (" + _safe(r) + ")."
            if r.status_code in (400, 401):      # Google says this sign-in is over; a busy server (5xx) or no internet is not
                self.store.set_connection_problem("youtube", why)
                raise AuthExpired(why)
            raise PostError(why)
        tok = r.json()
        data.update(access_token=tok["access_token"], expires_at=self.clock() + int(tok.get("expires_in", 3600)) - 60)
        self.store.save_connection("youtube", data, conn["account"])
        return data["access_token"]

    def _finished_upload(self, session_url, size):
        """YouTube's resumable-upload question "how much do you have?": 200/201 with the video means all of it arrived; 308 means not yet."""
        try:
            r = self.http.put(session_url, data=b"", headers={"Content-Length": "0", "Content-Range": f"bytes */{size}"}, timeout=30)
        except (requests.RequestException, OSError):
            return None
        return r if r.status_code in (200, 201) and (r.json() or {}).get("id") else None

    @property
    def can_book(self):
        """YouTube's own timer only ever makes a video public, so it is used only when public is what was asked for."""
        return self.privacy == "public"

    def post(self, post, platform, brand, files, publish_at=None) -> str:
        """Uploads the video. With publish_at (UTC, ISO) it goes up private and YouTube makes it public at that moment itself."""
        text = post["seo"]["youtube"]
        token = self._token()
        size = os.path.getsize(files["video"])
        status = {"privacyStatus": self.privacy, "selfDeclaredMadeForKids": self.made_for_kids}
        if publish_at:
            status.update(privacyStatus="private", publishAt=publish_at)
        meta = {"snippet": {"title": text["title"], "description": text["description"], "tags": text.get("tags", []),
                            "categoryId": self.category},
                "status": status}
        r = self.http.post(YT_UPLOAD, params={"uploadType": "resumable", "part": "snippet,status"}, data=json.dumps(meta),
                           headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8",
                                    "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)}, timeout=30)
        if r.status_code != 200 or not r.headers.get("Location"):
            raise PostError("YouTube did not accept the upload: " + _safe(r))
        with open(files["video"], "rb") as f:
            try:
                up = self.http.put(r.headers["Location"], data=f, headers={"Content-Type": "video/mp4", "Content-Length": str(size)},
                                   timeout=600)
            except (requests.ConnectionError, requests.Timeout) as exc:
                # the line dropped, maybe after YouTube had everything (a reset once recorded a posted video as failed, and "try again"
                # would have uploaded it twice): ask the same upload session whether it is complete before calling it a failure
                up = self._finished_upload(r.headers["Location"], size)
                if up is None:
                    raise PostError(f"The connection to YouTube dropped during the upload and it is not complete there: {str(exc)[:120]}") from exc
        if up.status_code not in (200, 201):
            raise PostError("The video upload to YouTube failed: " + _safe(up))
        video_id = up.json().get("id", "")
        note = ""
        if files.get("thumbnail") and os.path.exists(files["thumbnail"]):
            with open(files["thumbnail"], "rb") as f:
                th = self.http.post(YT_THUMB, params={"videoId": video_id, "uploadType": "media"}, data=f.read(),
                                    headers={"Authorization": f"Bearer {token}", "Content-Type": "image/jpeg"}, timeout=60)
            if th.status_code != 200:
                note = " (thumbnail not set: custom thumbnails need a verified channel)"
        if files.get("captions") and os.path.exists(files["captions"]):
            note += self._captions(token, video_id, files["captions"], (post.get("edit") or {}).get("transcript", {}).get("language") or "en")
        return f"youtube:{video_id} {BOOKED_REF if publish_at else self.privacy}{note}"

    def video_status(self, video_id):
        """{"privacy", "publish_at"} of our own video, or None when YouTube no longer has it."""
        r = self.http.get(YT_VIDEOS, params={"part": "status", "id": video_id},
                          headers={"Authorization": f"Bearer {self._token()}"}, timeout=20)
        if r.status_code != 200:
            raise PostError("YouTube would not say how the video is: " + _safe(r))
        items = r.json().get("items") or []
        if not items:
            return None
        status = items[0].get("status") or {}
        return {"privacy": status.get("privacyStatus", ""), "publish_at": status.get("publishAt", "")}

    def publish_now(self, video_id):
        """Makes a booked video public at once instead of at its time. It is the same video: nothing is uploaded again."""
        r = self.http.put(YT_VIDEOS, params={"part": "status"},
                          data=json.dumps({"id": video_id, "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": self.made_for_kids}}),
                          headers={"Authorization": f"Bearer {self._token()}", "Content-Type": "application/json; charset=UTF-8"},
                          timeout=30)
        if r.status_code != 200:
            raise PostError("YouTube would not publish it now: " + _safe(r))
        if (r.json().get("status") or {}).get("privacyStatus") != "public":
            raise PostError("YouTube answered but the video is not public: look at it in YouTube Studio")

    def unbook(self, video_id):
        """Takes the publish time off a booked video: it stays on the channel as private. Leaving publishAt out removes it."""
        r = self.http.put(YT_VIDEOS, params={"part": "status"},
                          data=json.dumps({"id": video_id, "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": self.made_for_kids}}),
                          headers={"Authorization": f"Bearer {self._token()}", "Content-Type": "application/json; charset=UTF-8"},
                          timeout=30)
        if r.status_code == 404:
            return      # already deleted on YouTube: nothing will be published
        if r.status_code != 200:
            raise PostError("YouTube would not cancel the publish time: " + _safe(r))

    def _captions(self, token, video_id, path, language):
        """Subtitles from Proof's listening, added to the video. A missing permission is a note, never a failed post."""
        boundary = "agenthq" + hashlib.sha1(video_id.encode()).hexdigest()[:12]
        meta = {"snippet": {"videoId": video_id, "language": language[:8], "name": "", "isDraft": False}}
        with open(path, "rb") as f:
            body = (f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{json.dumps(meta)}\r\n"
                    f"--{boundary}\r\nContent-Type: application/octet-stream\r\n\r\n").encode() + f.read() + f"\r\n--{boundary}--".encode()
        try:
            r = self.http.post(YT_CAPTIONS, params={"uploadType": "multipart", "part": "snippet"}, data=body, timeout=60,
                               headers={"Authorization": f"Bearer {token}", "Content-Type": f"multipart/related; boundary={boundary}"})
        except requests.RequestException:
            return " (subtitles not added: YouTube did not answer)"
        if r.status_code == 200:
            return " +subtitles"
        if r.status_code in (401, 403):
            return " (subtitles not added: press Disconnect, then Connect YouTube again to allow them)"
        return f" (subtitles not added: HTTP {r.status_code})"

    def comments(self, video_ids, each: int = 10):
        """The newest comments on our own videos: [{"video", "author", "text"}]. Reading only; nothing is ever posted."""
        out, refused = [], ""
        ids = [v for v in dict.fromkeys(video_ids) if v][:5]
        for video in ids:
            r = self.http.get(YT_COMMENTS, params={"part": "snippet", "videoId": video, "maxResults": each, "order": "time",
                                                   "textFormat": "plainText"},
                              headers={"Authorization": f"Bearer {self._token()}"}, timeout=20)
            if r.status_code != 200:            # comments switched off, or a video that is gone: try the others
                refused = _safe(r)
                continue
            for item in r.json().get("items", []):
                thread = item.get("snippet") or {}
                top = ((thread.get("topLevelComment") or {}).get("snippet")) or {}
                text = " ".join(str(top.get("textDisplay") or "").split())[:500]
                if text:
                    out.append({"video": video, "author": str(top.get("authorDisplayName") or "")[:60], "text": text,
                                "id": str((thread.get("topLevelComment") or {}).get("id") or ""), "replies": int(thread.get("totalReplyCount") or 0),
                                "own": bool(top.get("authorChannelId")) and (top.get("authorChannelId") or {}).get("value") == thread.get("channelId")})
        if refused and not out and ids:
            raise PostError("YouTube would not share the comments: " + refused)
        return out

    def reply_to_comment(self, parent_id, text) -> str:
        """Posts a public reply to a comment on our own video (the force-ssl permission). Only ever called for a reply a person approved."""
        text = " ".join(str(text or "").split())[:300]
        if not parent_id or not text:
            raise PostError("There is nothing to post.")
        r = self.http.post(YT_COMMENT_INSERT, params={"part": "snippet"}, json={"snippet": {"parentId": parent_id, "textOriginal": text}},
                           headers={"Authorization": f"Bearer {self._token()}", "Content-Type": "application/json"}, timeout=20)
        if r.status_code != 200:
            raise PostError("YouTube would not post the reply: " + _safe(r))
        return str((r.json() or {}).get("id") or "")

    def search(self, query, since, limit: int = 10):
        """The most viewed short videos for a search since a date (UTC, ISO): [{"id", "title", "channel", "views"}]. Reading only."""
        auth = {"Authorization": f"Bearer {self._token()}"}
        r = self.http.get(YT_SEARCH, params={"part": "snippet", "q": query, "type": "video", "order": "viewCount", "publishedAfter": since,
                                             "videoDuration": "short", "safeSearch": "strict", "maxResults": limit}, headers=auth, timeout=20)
        if r.status_code != 200:
            raise PostError("YouTube would not search: " + _safe(r))
        ids = [i["id"]["videoId"] for i in r.json().get("items", []) if (i.get("id") or {}).get("videoId")]
        if not ids:
            return []
        r = self.http.get(YT_VIDEOS, params={"part": "snippet,statistics", "id": ",".join(ids)}, headers=auth, timeout=20)
        if r.status_code != 200:
            raise PostError("YouTube would not share the numbers: " + _safe(r))
        return [{"id": v["id"], "title": (v.get("snippet") or {}).get("title", ""), "channel": (v.get("snippet") or {}).get("channelTitle", ""),
                 "views": int((v.get("statistics") or {}).get("viewCount", 0))} for v in r.json().get("items", [])]

    def stats(self, video_ids):
        """{video_id: {"views", "likes", "comments"}} for our own videos (the readonly permission is enough)."""
        ids = [v for v in dict.fromkeys(video_ids) if v][:50]
        if not ids:
            return {}
        r = self.http.get(YT_VIDEOS, params={"part": "statistics", "id": ",".join(ids)},
                          headers={"Authorization": f"Bearer {self._token()}"}, timeout=20)
        if r.status_code != 200:
            raise PostError("YouTube would not share the numbers: " + _safe(r))
        out = {}
        for item in r.json().get("items", []):
            st = item.get("statistics", {})
            out[item["id"]] = {"views": int(st.get("viewCount", 0) or 0), "likes": int(st.get("likeCount", 0) or 0),
                               "comments": int(st.get("commentCount", 0) or 0)}
        return out


# ---- TikTok ------------------------------------------------------------------------------------------------------------------
class TikTok:
    key = "tiktok"

    def __init__(self, store, client_key, client_secret, redirect_uri, privacy="SELF_ONLY", http=requests, clock=time.time,
                 sleep=time.sleep, chunk=10 * MB):
        self.store, self.client_key, self.client_secret, self.redirect_uri = store, client_key, client_secret, redirect_uri
        self.privacy, self.http, self.clock, self.sleep, self.chunk = privacy, http, clock, sleep, chunk

    @property
    def configured(self):
        return bool(self.client_key and self.client_secret)

    def auth_url(self, state, verifier=None):
        return TT_AUTH + "?" + urlencode({"client_key": self.client_key, "scope": TT_SCOPES, "response_type": "code",
                                          "redirect_uri": self.redirect_uri, "state": state})

    def _tokens(self, form):
        r = self.http.post(TT_TOKEN, data=form, headers={"Content-Type": "application/x-www-form-urlencoded"}, timeout=15)
        try:
            body = r.json()
        except ValueError:
            body = {}
        if r.status_code != 200 or not body.get("access_token"):
            if form.get("grant_type") == "refresh_token" and r.status_code in (400, 401):
                why = "TikTok sign-in has expired or was removed: connect again (" + _safe(r) + ")."
                self.store.set_connection_problem("tiktok", why)
                raise AuthExpired(why)
            raise PostError("TikTok refused: " + _safe(r))
        return {"access_token": body["access_token"], "refresh_token": body.get("refresh_token", ""),
                "expires_at": self.clock() + int(body.get("expires_in", 86400)) - 60, "open_id": body.get("open_id", "")}

    def finish(self, code, verifier=None):
        data = self._tokens({"client_key": self.client_key, "client_secret": self.client_secret, "code": code,
                             "grant_type": "authorization_code", "redirect_uri": self.redirect_uri})
        name = ""
        u = self.http.get(TT_USER, params={"fields": "display_name"}, headers={"Authorization": f"Bearer {data['access_token']}"}, timeout=15)
        if u.status_code == 200:
            name = ((u.json().get("data") or {}).get("user") or {}).get("display_name", "")
        self.store.save_connection("tiktok", data, name or "TikTok account")
        return name

    def _token(self):
        conn = self.store.get_connection("tiktok")
        if not conn:
            raise PostError("TikTok is not connected. Use Connect TikTok first.")
        data = conn["data"]
        if data.get("expires_at", 0) > self.clock():
            return data["access_token"]
        fresh = self._tokens({"client_key": self.client_key, "client_secret": self.client_secret,
                              "grant_type": "refresh_token", "refresh_token": data.get("refresh_token", "")})
        self.store.save_connection("tiktok", fresh, conn["account"])
        return fresh["access_token"]

    def _call(self, url, token, body):
        r = self.http.post(url, json=body, headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8"},
                           timeout=30)
        try:
            out = r.json()
        except ValueError:
            out = {}
        err = out.get("error") or {}
        if r.status_code != 200 or err.get("code", "ok") != "ok":
            raise PostError("TikTok refused: " + _safe(r))
        return out.get("data") or {}

    def plan_chunks(self, size):
        """TikTok's chunk rules: equal chunks of 5-64 MB, the last one taking the rest. A video no bigger than one chunk goes in one
        piece the size of the file: a chunk size bigger than the video itself is refused ("The chunk size is invalid")."""
        chunk = min(max(self.chunk, 5 * MB), 64 * MB)
        if size <= chunk:
            return size, 1
        return chunk, max(1, size // chunk)

    def post(self, post, platform, brand, files) -> str:
        token = self._token()
        info = self._call(TT_CREATOR, token, {})
        options = info.get("privacy_level_options") or []
        seconds = (post.get("edit") or {}).get("measured", {}).get("seconds", 0)
        limit = info.get("max_video_post_duration_sec")
        if limit and seconds > limit:
            raise PostError(f"This account can post videos up to {limit} s; this one is {seconds:.0f} s.")
        size = os.path.getsize(files["video"])
        chunk, count = self.plan_chunks(size)
        cover_ms = int(((post.get("thumb") or {}).get("at") or 0) * 1000)
        source = {"source": "FILE_UPLOAD", "video_size": size, "chunk_size": chunk, "total_chunk_count": count}
        if self.privacy not in options:
            # TikTok does not let this app post with the chosen privacy yet (a public post needs TikTok's review of the app):
            # the video goes to the owner's TikTok inbox, where they post it with any privacy they like.
            return self._to_inbox(token, files["video"], size, chunk, count, source)
        try:
            init = self._call(TT_INIT, token, {
                "post_info": {"title": post["seo"]["tiktok"]["caption"], "privacy_level": self.privacy, "disable_duet": False,
                              "disable_comment": False, "disable_stitch": False, "video_cover_timestamp_ms": cover_ms},
                "source_info": source,
            })
        except PostError as exc:
            # Until TikTok has reviewed the app it may only post straight to a private account. "Upload to TikTok" is allowed
            # for any account: the video waits in the owner's TikTok inbox, and they tap Post in the app.
            if "unaudited_client" not in str(exc):
                raise
            return self._to_inbox(token, files["video"], size, chunk, count, source)
        publish_id, upload_url = init.get("publish_id"), init.get("upload_url")
        if not publish_id or not upload_url:
            raise PostError("TikTok did not return an upload address.")
        self._upload(upload_url, files["video"], size, chunk, count)
        state = "PROCESSING"
        for _ in range(6):
            status = self._call(TT_STATUS, token, {"publish_id": publish_id})
            state = status.get("status", "")
            if state == "FAILED":
                raise PostError("TikTok could not publish it: " + str(status.get("fail_reason", "unknown reason"))[:120])
            if state == "PUBLISH_COMPLETE":
                break
            self.sleep(5)
        return f"tiktok:{publish_id} {self.privacy} {state.lower()}"

    def _to_inbox(self, token, path, size, chunk, count, source):
        try:
            init = self._call(TT_INBOX_INIT, token, {"source_info": source})
        except PostError as exc:
            if "scope" in str(exc).lower():
                raise PostError("TikTok only lets this app post to private accounts until it is reviewed, and sending a draft to "
                                "your TikTok inbox needs one more permission: press Disconnect, then Connect TikTok again.") from None
            raise
        publish_id, upload_url = init.get("publish_id"), init.get("upload_url")
        if not publish_id or not upload_url:
            raise PostError("TikTok did not return an upload address.")
        self._upload(upload_url, path, size, chunk, count)
        for _ in range(6):
            status = self._call(TT_STATUS, token, {"publish_id": publish_id})
            state = status.get("status", "")
            if state == "FAILED":
                raise PostError("TikTok could not take the draft: " + str(status.get("fail_reason", "unknown reason"))[:120])
            if state in ("SEND_TO_USER_INBOX", "PUBLISH_COMPLETE"):
                break
            self.sleep(5)
        return f"tiktok:{publish_id} {INBOX_REF}"

    def _upload(self, upload_url, path, size, chunk, count):
        with open(path, "rb") as f:
            for i in range(count):
                first = i * chunk
                last = size - 1 if i == count - 1 else first + chunk - 1
                f.seek(first)
                part = f.read(last - first + 1)
                r = self.http.put(upload_url, data=part, timeout=300, headers={
                    "Content-Type": "video/mp4", "Content-Length": str(len(part)), "Content-Range": f"bytes {first}-{last}/{size}"})
                if r.status_code not in (200, 201, 206):
                    raise PostError(f"The video upload to TikTok failed at part {i + 1} of {count} (HTTP {r.status_code}).")


def new_oauth_state():
    return secrets.token_urlsafe(24), secrets.token_urlsafe(48)


# ---- app keys pasted in the dashboard ---------------------------------------------------------------------------------------
def check_keys(platform: str, key_id: str, secret: str) -> tuple:
    """Light checks on pasted app keys, so a copy-paste slip is caught before the owner tries to connect. Returns (id, secret)."""
    key_id, secret = "".join(str(key_id or "").split()), "".join(str(secret or "").split())
    if platform == "youtube":
        if not key_id.endswith(".apps.googleusercontent.com"):
            raise ValueError("That is not a Google Client ID: it should end with .apps.googleusercontent.com.")
        if not secret.startswith("GOCSPX-") or len(secret) < 20:
            raise ValueError("That is not a Google Client secret: it should start with GOCSPX-.")
    else:
        if not key_id.isalnum() or len(key_id) < 8:
            raise ValueError("That does not look like a TikTok Client key (letters and numbers only).")
        if len(secret) < 16:
            raise ValueError("That does not look like a TikTok Client secret.")
    if key_id == secret:
        raise ValueError("The ID and the secret are the same: paste each one in its own box.")
    return key_id, secret


def set_keys(client, key_id: str, secret: str, only_if_empty: bool = False):
    if client is None or not key_id or not secret:
        return
    if isinstance(client, YouTube):
        if not (only_if_empty and client.configured):
            client.client_id, client.client_secret = key_id, secret
    elif isinstance(client, TikTok):
        if not (only_if_empty and client.configured):
            client.client_key, client.client_secret = key_id, secret
