"""Posting to TikTok and YouTube (against fakes that record every call: the real APIs need the owner's own app keys and accounts),
connecting the accounts, and Chief the manager."""
import io
import json
import os
import sqlite3
from datetime import timedelta
from urllib.parse import parse_qs, urlparse

import pytest

from app.platforms import MB, TikTok, YouTube
from app.poster import AuthExpired, PostError
from app.store import Store, iso
from tests.conftest import HDR
from tests.test_video import make_clip, post_of, send, state


class Resp:
    def __init__(self, status=200, body=None, headers=None):
        self.status_code, self._body, self.headers = status, body, headers or {}

    def json(self):
        if self._body is None:
            raise ValueError("no json")
        return self._body


class FakeHTTP:
    """Stands in for `requests`: each call is recorded, and answered by the first route whose text is in the URL."""

    def __init__(self, routes):
        self.routes, self.calls = routes, []

    def _answer(self, method, url, **kw):
        if hasattr(kw.get("data"), "read"):
            kw["data"] = kw["data"].read()
        self.calls.append((method, url, kw))
        for key, fn in self.routes:
            if key in url and (key.split(" ")[0] != method or True):
                out = fn(method, url, kw)
                if out is not None:
                    return out
        return Resp(404, {"error": "no route"})

    def post(self, url, **kw):
        return self._answer("POST", url, **kw)

    def put(self, url, **kw):
        return self._answer("PUT", url, **kw)

    def get(self, url, **kw):
        return self._answer("GET", url, **kw)


def youtube_routes(thumb_status=200):
    return [
        ("oauth2.googleapis.com/token", lambda m, u, k: Resp(200, {"access_token": "AT-" + k["data"]["grant_type"], "expires_in": 3600,
                                                                   "refresh_token": "RT-secret"})),
        ("youtube/v3/channels", lambda m, u, k: Resp(200, {"items": [{"snippet": {"title": "Sample Cafe"}}]})),
        ("upload/youtube/v3/videos", lambda m, u, k: Resp(200, {}, {"Location": "https://upload.example/session1"})),
        ("upload.example/session1", lambda m, u, k: Resp(200, {"id": "VID123"})),
        ("thumbnails/set", lambda m, u, k: Resp(thumb_status, {} if thumb_status == 200 else {"error": {"code": 403, "message": "forbidden"}})),
    ]


def tiktok_routes(options=("SELF_ONLY",), fail_init=False, max_seconds=600):
    return [
        ("oauth/token", lambda m, u, k: Resp(200, {"access_token": "TT-AT", "expires_in": 86400, "refresh_token": "TT-RT-secret", "open_id": "o1"})),
        ("user/info", lambda m, u, k: Resp(200, {"data": {"user": {"display_name": "sampletea"}}})),
        ("creator_info/query", lambda m, u, k: Resp(200, {"data": {"privacy_level_options": list(options), "max_video_post_duration_sec": max_seconds},
                                                         "error": {"code": "ok"}})),
        ("video/init", lambda m, u, k: Resp(500, {"error": {"code": "internal_error", "message": "try later"}}) if fail_init
         else Resp(200, {"data": {"publish_id": "P1", "upload_url": "https://upload.tiktok.example/u1"}, "error": {"code": "ok"}})),
        ("upload.tiktok.example", lambda m, u, k: Resp(201, {})),
        ("status/fetch", lambda m, u, k: Resp(200, {"data": {"status": "PUBLISH_COMPLETE"}, "error": {"code": "ok"}})),
    ]


@pytest.fixture
def live(make_app, tmp_path):
    def build(routes):
        http = FakeHTTP(routes)
        app = make_app(VIDEO_POSTING="live", HTTP=http, YOUTUBE_CLIENT_ID="yt-id", YOUTUBE_CLIENT_SECRET="yt-secret",
                       TIKTOK_CLIENT_KEY="tt-key", TIKTOK_CLIENT_SECRET="tt-secret")
        c = app.test_client()
        c.environ_base["REMOTE_ADDR"] = "127.0.0.1"
        return app, c, http
    return build


def connect(client, platform):
    url = client.post(f"/api/connect/{platform}", headers=HDR).get_json()["url"]
    q = parse_qs(urlparse(url).query)
    r = client.get(f"/connect/{platform}/callback?state={q['state'][0]}&code=CODE1")
    assert r.status_code == 302 and "connect=ok" in r.headers["Location"], r.headers["Location"]
    return q


# ---- connecting accounts -----------------------------------------------------------------------------------------------
def test_connecting_youtube_uses_pkce_and_a_one_time_state_and_keeps_the_tokens_server_side(live):
    app, client, http = live(youtube_routes())
    q = connect(client, "youtube")
    assert q["code_challenge_method"] == ["S256"] and q["access_type"] == ["offline"] and "youtube.upload" in q["scope"][0]
    token_call = next(k for m, u, k in http.calls if "oauth2.googleapis.com/token" in u)
    assert token_call["data"]["code_verifier"] and token_call["data"]["redirect_uri"].endswith("/connect/youtube/callback")
    s = state(client)
    assert s["platforms"]["youtube"]["connected"] and s["platforms"]["youtube"]["account"] == "Sample Cafe"
    text = client.get("/api/state").get_data(as_text=True)
    for secret in ("RT-secret", "AT-authorization_code", "yt-secret"):
        assert secret not in text
    # the same state cannot be used twice, and a made-up one is refused
    assert "connect=expired" in client.get(f"/connect/youtube/callback?state={q['state'][0]}&code=X").headers["Location"]
    assert "connect=expired" in client.get("/connect/youtube/callback?state=guess&code=X").headers["Location"]
    assert client.post("/api/connections/youtube/disconnect", headers=HDR).status_code == 200
    assert not state(client)["platforms"]["youtube"]["connected"]


def test_connect_needs_the_app_keys_and_an_allowed_caller(make_app):
    app = make_app()
    c = app.test_client()
    c.environ_base["REMOTE_ADDR"] = "127.0.0.1"
    r = c.post("/api/connect/tiktok", headers=HDR)
    assert r.status_code == 409 and ".env" in r.get_json()["error"]
    c.environ_base["REMOTE_ADDR"] = "10.0.0.9"
    assert c.post("/api/connect/tiktok", headers=HDR).status_code == 403
    assert c.post("/api/connect/nope", headers=HDR).status_code in (403, 404)


def test_tiktok_connect_and_a_declined_consent(live):
    app, client, http = live(tiktok_routes())
    url = client.post("/api/connect/tiktok", headers=HDR).get_json()["url"]
    q = parse_qs(urlparse(url).query)
    assert q["scope"] == ["user.info.basic,video.publish,video.upload"] and q["client_key"] == ["tt-key"]
    assert "connect=declined" in client.get(f"/connect/tiktok/callback?state={q['state'][0]}&error=access_denied").headers["Location"]
    connect(client, "tiktok")
    assert state(client)["platforms"]["tiktok"]["account"] == "sampletea"


# ---- the platform desks on their own -----------------------------------------------------------------------------------
@pytest.fixture
def video_file(tmp_path):
    path = tmp_path / "v.mp4"
    path.write_bytes(b"\x00" * (12 * MB + 5))
    thumb = tmp_path / "t.jpg"
    thumb.write_bytes(b"\xff\xd8jpeg")
    return {"video": str(path), "thumbnail": str(thumb)}


def a_post():
    return {"id": 7, "title": "Blueberry", "seo": {"youtube": {"title": "T", "description": "D", "tags": ["a"]},
                                                  "tiktok": {"caption": "C #SampleCafe"}},
            "thumb": {"at": 2.5}, "edit": {"measured": {"seconds": 20}}}


def test_a_kids_channel_tells_youtube_every_video_is_made_for_kids(tmp_path, video_file):
    store = Store(str(tmp_path / "s.db"))
    store.save_connection("youtube", {"refresh_token": "RT", "access_token": "", "expires_at": 0}, "Kids")
    http = FakeHTTP(youtube_routes())
    YouTube(store, "id", "secret", "http://x/cb", http=http, made_for_kids=True).post(a_post(), "youtube", {}, video_file)
    init = next(k for m, u, k in http.calls if "upload/youtube/v3/videos" in u)
    assert json.loads(init["data"])["status"]["selfDeclaredMadeForKids"] is True


def test_youtube_uploads_privately_resumably_then_sets_the_thumbnail(tmp_path, video_file):
    store = Store(str(tmp_path / "s.db"))
    store.save_connection("youtube", {"refresh_token": "RT", "access_token": "", "expires_at": 0}, "Sample Cafe")
    http = FakeHTTP(youtube_routes())
    ref = YouTube(store, "id", "secret", "http://x/cb", http=http).post(a_post(), "youtube", {}, video_file)
    assert ref.startswith("youtube:VID123 private") and "thumbnail not set" not in ref
    init = next(k for m, u, k in http.calls if "upload/youtube/v3/videos" in u)
    meta = json.loads(init["data"])
    assert meta["status"] == {"privacyStatus": "private", "selfDeclaredMadeForKids": False}
    assert meta["snippet"]["title"] == "T" and init["headers"]["X-Upload-Content-Length"] == str(12 * MB + 5)
    assert init["params"] == {"uploadType": "resumable", "part": "snippet,status"}
    assert store.get_connection("youtube")["data"]["access_token"] == "AT-refresh_token"          # refreshed and kept
    put = next(k for m, u, k in http.calls if m == "PUT")
    assert len(put["data"]) == 12 * MB + 5


def test_a_dropped_line_after_youtube_got_the_whole_video_is_not_recorded_as_a_failure(tmp_path, video_file):
    import requests
    store = Store(str(tmp_path / "s.db"))
    store.save_connection("youtube", {"refresh_token": "RT", "access_token": "", "expires_at": 0}, "Sample Cafe")
    state = {"puts": 0, "has_it": True}

    def session(m, u, k):
        state["puts"] += 1
        if state["puts"] == 1:
            raise requests.ConnectionError("Connection aborted (10054)")        # the upload itself: the line is cut
        if "Content-Range" in k["headers"] and state["has_it"]:
            return Resp(200, {"id": "VID999"})                                  # asked afterwards: YouTube has all of it
        return Resp(308, {})
    routes = [r for r in youtube_routes() if "session1" not in r[0]] + [("upload.example/session1", session)]
    ref = YouTube(store, "id", "secret", "http://x/cb", http=FakeHTTP(routes)).post(a_post(), "youtube", {}, video_file)
    assert ref.startswith("youtube:VID999")                                     # recorded as posted, so "try again" cannot make a second copy
    state.update(puts=0, has_it=False)                                          # the same drop when YouTube does NOT have it: a real failure
    with pytest.raises(PostError, match="not complete there"):
        YouTube(store, "id", "secret", "http://x/cb", http=FakeHTTP(routes)).post(a_post(), "youtube", {}, video_file)


def test_youtube_without_a_verified_channel_still_posts_and_says_why_the_thumbnail_is_missing(tmp_path, video_file):
    store = Store(str(tmp_path / "s.db"))
    store.save_connection("youtube", {"refresh_token": "RT"}, "x")
    ref = YouTube(store, "id", "secret", "http://x/cb", http=FakeHTTP(youtube_routes(thumb_status=403))).post(a_post(), "youtube", {}, video_file)
    assert "VID123" in ref and "verified channel" in ref


def test_tiktok_uploads_in_chunks_with_the_cover_moment_and_private_by_default(tmp_path, video_file):
    store = Store(str(tmp_path / "s.db"))
    store.save_connection("tiktok", {"access_token": "TT", "expires_at": 9e12}, "m")
    http = FakeHTTP(tiktok_routes())
    tt = TikTok(store, "k", "s", "https://x/cb", http=http, sleep=lambda s: None, chunk=5 * MB)
    ref = tt.post(a_post(), "tiktok", {}, video_file)
    assert ref.startswith("tiktok:P1 SELF_ONLY")
    init = next(k for m, u, k in http.calls if "video/init" in u)["json"]
    assert init["post_info"]["privacy_level"] == "SELF_ONLY" and init["post_info"]["video_cover_timestamp_ms"] == 2500
    assert init["source_info"] == {"source": "FILE_UPLOAD", "video_size": 12 * MB + 5, "chunk_size": 5 * MB, "total_chunk_count": 2}
    puts = [k["headers"]["Content-Range"] for m, u, k in http.calls if m == "PUT"]
    assert puts == [f"bytes 0-{5 * MB - 1}/{12 * MB + 5}", f"bytes {5 * MB}-{12 * MB + 4}/{12 * MB + 5}"]   # the last chunk takes the rest
    assert tt.plan_chunks(3 * MB) == (3 * MB, 1)
    assert TikTok(store, "k", "s", "https://x/cb").plan_chunks(7 * MB + 123) == (7 * MB + 123, 1)   # smaller than a 10 MB chunk: one piece
    chunk, count = tt.plan_chunks(150 * MB)
    assert 5 * MB <= chunk <= 64 * MB and count == (150 * MB) // chunk and 150 * MB - chunk * (count - 1) <= 128 * MB


def test_tiktok_refuses_what_the_account_does_not_allow(tmp_path, video_file):
    store = Store(str(tmp_path / "s.db"))
    store.save_connection("tiktok", {"access_token": "TT", "expires_at": 9e12}, "m")
    public = TikTok(store, "k", "s", "u", privacy="PUBLIC_TO_EVERYONE", http=FakeHTTP(tiktok_routes(options=("SELF_ONLY",))),
                    sleep=lambda s: None).post(a_post(), "tiktok", {}, video_file)
    assert "sent to your TikTok inbox" in public          # public is not allowed yet: the owner posts it from the inbox
    with pytest.raises(PostError, match="up to 10 s"):
        TikTok(store, "k", "s", "u", http=FakeHTTP(tiktok_routes(max_seconds=10))).post(a_post(), "tiktok", {}, video_file)
    store.delete_connection("tiktok")
    with pytest.raises(PostError, match="not connected"):
        TikTok(store, "k", "s", "u", http=FakeHTTP(tiktok_routes())).post(a_post(), "tiktok", {}, video_file)


# ---- live posting through the app, and Chief pausing a failing platform -----------------------------------------------
@pytest.fixture(scope="module")
def clip(tmp_path_factory):
    path = str(tmp_path_factory.mktemp("c") / "c.mp4")
    return open(make_clip(path, seconds=5), "rb").read()


def test_live_posting_reaches_both_platforms(live, clip, clock):
    app, client, http = live(youtube_routes() + tiktok_routes())
    connect(client, "youtube")
    connect(client, "tiktok")
    pid = send(client, clip).get_json()["id"]
    assert client.post(f"/api/posts/{pid}/approve", headers=HDR).status_code == 200
    clock.now += timedelta(days=2)
    assert client.post("/api/tick", headers=HDR).get_json()["posted"] == 2
    p = post_of(client, pid)
    refs = {d["platform"]: d["ref"] for d in p["deliveries"]}
    assert p["status"] == "posted" and refs["youtube"].startswith("youtube:VID123") and refs["tiktok"].startswith("tiktok:P1")


def test_chief_pauses_a_platform_after_three_failures_and_the_owner_resumes_it(live, clip, clock):
    app, client, http = live(tiktok_routes(fail_init=True))
    connect(client, "tiktok")
    ids = []
    for i in range(3):
        pid = send(client, clip, title=f"Tea clip {i}", platforms=("tiktok",)).get_json()["id"]
        client.post(f"/api/posts/{pid}/approve", headers=HDR)
        ids.append(pid)
    clock.now += timedelta(days=5)
    client.post("/api/tick", headers=HDR)
    assert all(post_of(client, i)["status"] == "failed" for i in ids)
    report = client.post("/api/chief/check", headers=HDR).get_json()["chief"]
    assert any(f["acted"] and "Paused TikTok" in f["text"] for f in report["findings"])
    assert state(client)["platforms"]["tiktok"]["paused"]
    # while paused, a retried post waits instead of failing again
    client.post(f"/api/posts/{ids[0]}/retry", headers=HDR)
    clock.now += timedelta(days=2)
    before = len(http.calls)
    client.post("/api/tick", headers=HDR)
    assert len(http.calls) == before and post_of(client, ids[0])["deliveries"][0]["status"] == "scheduled"
    assert client.post("/api/platforms/tiktok/resume", headers=HDR).status_code == 200
    assert not state(client)["platforms"]["tiktok"]["paused"]
    assert client.post("/api/platforms/tiktok/resume", headers=HDR).status_code == 409


# ---- Chief, the manager ------------------------------------------------------------------------------------------------
def test_chief_restarts_abandoned_work_once_then_hands_it_to_the_owner(client, app, clip, clock):
    store = app.extensions["hq"]["store"]
    pid = send(client, clip, platforms=("tiktok",)).get_json()["id"]
    store.update_post(pid, status="editing")                      # as if the app stopped half way through the edit
    clock.now += timedelta(minutes=5)
    report = client.post("/api/chief/check", headers=HDR).get_json()["chief"]
    assert any(f["acted"] and f["post_id"] == pid and "restarted" in f["text"] for f in report["findings"])
    assert post_of(client, pid)["status"] == "ready_for_approval"   # the team finished it
    store.update_post(pid, status="drafting")                    # abandoned again
    clock.now += timedelta(minutes=5)
    report = client.post("/api/chief/check", headers=HDR).get_json()["chief"]
    p = post_of(client, pid)
    assert p["status"] == "blocked" and "stuck twice" in p["error"]
    assert any("stuck twice" in f["text"] for f in report["findings"])


def test_chief_leaves_slow_work_alone_but_reports_it(client, app, clock):
    store, pipeline = app.extensions["hq"]["store"], app.extensions["hq"]["pipeline"]
    pid = store.create_post("Slow one", "", kind="video", platforms=["tiktok"])
    store.update_post(pid, status="editing")
    pipeline.active.add(pid)
    clock.now += timedelta(minutes=20)
    report = client.post("/api/chief/check", headers=HDR).get_json()["chief"]
    assert any(f["level"] == "warn" and "Splice has been on" in f["text"] for f in report["findings"])
    assert post_of(client, pid)["status"] == "editing" and store.get_post(pid)["requeues"] == 0


def test_chief_reports_late_posts_and_a_long_wait_and_scores_every_agent(client, app, clip, clock):
    store = app.extensions["hq"]["store"]
    pid = send(client, clip, platforms=("youtube",)).get_json()["id"]
    waiting = send(client, clip, title="Waiting clip", platforms=("tiktok",)).get_json()["id"]
    client.post(f"/api/posts/{pid}/approve", headers=HDR)
    clock.now += timedelta(days=3)                               # no tick has run: the post is late
    report = client.post("/api/chief/check", headers=HDR).get_json()["chief"]
    texts = " | ".join(f["text"] for f in report["findings"])
    assert f"#{pid} to YouTube Shorts is" in texts and "late" in texts
    assert f"#{waiting}" in texts and "waited for you" in texts
    assert report["verdict"].endswith("need a look.")
    keys = [s["key"] for s in report["scorecard"]]
    assert keys == ["reel", "splice", "montage", "toon", "echo", "proof", "frame", "quill", "scout", "judge", "clock", "postie", "chief", "lookout"]
    splice = next(s for s in report["scorecard"] if s["key"] == "splice")
    assert splice["last"] and splice["done_24h"] == 0          # 3 days later: nothing in the last 24 hours
    assert state(client)["chief"]["checked_at"] == iso(clock.now)


def test_an_old_database_is_upgraded_in_place(tmp_path):
    path = str(tmp_path / "old.db")
    with sqlite3.connect(path) as c:
        c.executescript("""CREATE TABLE posts (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, brief TEXT NOT NULL DEFAULT '',
          status TEXT NOT NULL DEFAULT 'new', caption TEXT NOT NULL DEFAULT '', issues TEXT NOT NULL DEFAULT '[]', notes TEXT NOT NULL DEFAULT '[]',
          revisions INTEGER NOT NULL DEFAULT 0, has_media INTEGER NOT NULL DEFAULT 0, approved_at TEXT, scheduled_at TEXT, posted_at TEXT,
          error TEXT NOT NULL DEFAULT '', attempts INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
          CREATE TABLE events (id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, agent TEXT NOT NULL, post_id INTEGER, message TEXT NOT NULL);
          INSERT INTO posts (title, created_at, updated_at) VALUES ('old photo', '2026-11-20T00:00:00Z', '2026-11-20T00:00:00Z');""")
    store = Store(path)
    old = store.get_post(1)
    assert old["kind"] == "photo" and old["seo"] == {} and old["platforms"] == []
    store.log("reel", 1, "still works")


def test_media_names_are_fixed_and_unknown_kinds_are_refused(client):
    assert client.get("/api/media/1/../../agents.db").status_code == 404
    assert client.get("/api/media/1/source").status_code == 404
    assert client.get("/api/media/999/video").status_code == 404


def test_the_board_remembers_a_task_that_ended_between_two_refreshes():
    from app.agents import AgentBoard
    t = [100.0]
    board = AgentBoard(clock=lambda: t[0])
    assert "idle_for" not in board.snapshot()["proof"]
    with board.working("proof", "Checking #7"):
        assert board.snapshot()["proof"]["state"] == "working"
    t[0] += 1.5
    snap = board.snapshot()["proof"]
    assert snap["state"] == "idle" and snap["idle_for"] == 1.5 and snap["last_task"] == "Checking #7"


def test_tiktok_sends_a_draft_to_the_inbox_when_the_app_may_not_post_to_a_public_account(tmp_path, video_file):
    store = Store(str(tmp_path / "s.db"))
    store.save_connection("tiktok", {"access_token": "TT", "expires_at": 9e12}, "m")
    refused = Resp(403, {"error": {"code": "unaudited_client_can_only_post_to_private_accounts", "message": "review first"}})
    routes = [("inbox/video/init", lambda m, u, k: Resp(200, {"data": {"publish_id": "P9", "upload_url": "https://upload.tiktok.example/u9"},
                                                            "error": {"code": "ok"}})),
              ("video/init", lambda m, u, k: refused),
              ("status/fetch", lambda m, u, k: Resp(200, {"data": {"status": "SEND_TO_USER_INBOX"}, "error": {"code": "ok"}})),
              *tiktok_routes()]
    http = FakeHTTP(routes)
    ref = TikTok(store, "k", "s", "https://x/cb", http=http, sleep=lambda s: None).post(a_post(), "tiktok", {}, video_file)
    assert ref.startswith("tiktok:P9 sent to your TikTok inbox")
    inbox = next(k for m, u, k in http.calls if "inbox/video/init" in u)["json"]
    assert inbox == {"source_info": {"source": "FILE_UPLOAD", "video_size": 12 * MB + 5, "chunk_size": 10 * MB, "total_chunk_count": 1}}
    assert any(m == "PUT" and "u9" in u for m, u, k in http.calls)
    no_scope = [("inbox/video/init", lambda m, u, k: Resp(401, {"error": {"code": "scope_not_authorized", "message": "x"}})),
                ("video/init", lambda m, u, k: refused), *tiktok_routes()]
    with pytest.raises(PostError, match="Connect TikTok again"):
        TikTok(store, "k", "s", "https://x/cb", http=FakeHTTP(no_scope), sleep=lambda s: None).post(a_post(), "tiktok", {}, video_file)


# ---- a sign-in that the platform no longer accepts must not be shown as "Connected" ------------------------------------------
def test_a_revoked_youtube_sign_in_is_marked_expired_and_reconnecting_clears_it(live, clock):
    revoked = [("oauth2.googleapis.com/token", lambda m, u, k: Resp(400, {"error": "invalid_grant", "error_description": "Token has been expired or revoked."})
                if k["data"]["grant_type"] == "refresh_token" else None)] + youtube_routes()
    app, client, http = live(revoked)
    store = app.extensions["hq"]["store"]
    connect(client, "youtube")
    assert state(client)["platforms"]["youtube"]["problem"] == ""
    youtube = app.extensions["hq"]["clients"]["youtube"]
    data = store.get_connection("youtube")["data"]
    store.save_connection("youtube", {**data, "expires_at": 0}, "Sample Cafe")           # the hour-long key has run out
    with pytest.raises(AuthExpired):
        youtube._token()
    shown = state(client)["platforms"]["youtube"]
    assert shown["connected"] and "invalid_grant" in shown["problem"]                    # the card can now say so
    assert "sign-in has expired" in " ".join(f["text"] for f in app.extensions["hq"]["lookout"].inspect()["findings"])
    connect(client, "youtube")                                                           # signing in again makes it work again
    assert state(client)["platforms"]["youtube"]["problem"] == ""


def _aged_youtube(app, days):
    store, look = app.extensions["hq"]["store"], app.extensions["hq"]["lookout"]
    data = store.get_connection("youtube")["data"]
    store.save_connection("youtube", {**data, "connected_at": look.clock().timestamp() - days * 86400}, "Sample Cafe")
    return store, look


def test_youtube_remembers_when_it_was_connected_and_warns_before_googles_testing_limit(live):
    app, client, http = live(youtube_routes())
    connect(client, "youtube")
    assert isinstance(app.extensions["hq"]["store"].get_connection("youtube")["data"]["connected_at"], float)
    warn = lambda look: [f["text"] for f in look.inspect()["findings"] if "days old" in f["text"]]
    store, look = _aged_youtube(app, 2)
    assert warn(look) == []                                         # fresh: nothing to say
    store, look = _aged_youtube(app, 5.5)
    said = warn(look)
    assert said and "Testing mode" in said[0] and "Publish app" in said[0]
    store, look = _aged_youtube(app, 8)                             # it outlived the limit: the app is published, so stay quiet
    assert warn(look) == []


def test_an_expiry_at_the_seven_day_mark_names_the_testing_limit(live):
    app, client, http = live(youtube_routes())
    connect(client, "youtube")
    store, look = _aged_youtube(app, 7.1)
    store.set_connection_problem("youtube", "invalid_grant")
    text = " ".join(f["text"] for f in look.inspect()["findings"])
    assert "sign-in has expired" in text and "Publish app" in text
    store, look = _aged_youtube(app, 2)                              # an early loss has another cause: no wrong advice
    store.set_connection_problem("youtube", "invalid_grant")
    assert "Publish app" not in " ".join(f["text"] for f in look.inspect()["findings"])


def test_a_busy_google_is_not_a_lost_sign_in(live):
    busy = [("oauth2.googleapis.com/token", lambda m, u, k: Resp(503, {"error": {"code": 503, "message": "try later"}})
             if k["data"]["grant_type"] == "refresh_token" else None)] + youtube_routes()
    app, client, http = live(busy)
    store = app.extensions["hq"]["store"]
    connect(client, "youtube")
    store.save_connection("youtube", {**store.get_connection("youtube")["data"], "expires_at": 0}, "Sample Cafe")
    with pytest.raises(PostError) as err:
        app.extensions["hq"]["clients"]["youtube"]._token()
    assert not isinstance(err.value, AuthExpired)
    assert state(client)["platforms"]["youtube"]["problem"] == ""


def test_disconnecting_forgets_the_problem(live):
    app, client, http = live(youtube_routes())
    store = app.extensions["hq"]["store"]
    connect(client, "youtube")
    store.set_connection_problem("youtube", "gone")
    assert client.post("/api/connections/youtube/disconnect", headers=HDR).get_json() == {"ok": True}
    assert store.connection_problem("youtube") == ""
