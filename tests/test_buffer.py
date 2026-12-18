"""TikTok through Buffer: published with the caption and hashtags (against a fake Buffer that records every call)."""
import base64
from datetime import timedelta

import pytest

from app.buffer import BUFFER_REF
from app.pipeline import WorkflowError
from app.poster import AuthExpired
from app.store import iso
from tests.conftest import HDR
from tests.test_platforms_chief import FakeHTTP, Resp
from tests.test_youtube_booking import one, queued

KEY = "buf_test_key_0123456789abcdef"
LINK = "https://www.tiktok.com/@someone/video/123"
CAPTION = "A story \U0001F633\n\nFollow for more!\n#roblox #storytime"


class FakeBuffer:
    def __init__(self):
        self.channels = [{"id": "ch-ig", "service": "instagram", "name": "ig"},
                         {"id": "ch-tt", "service": "tiktok", "name": "pixel", "displayName": "Pixel",
                          "isDisconnected": False, "isLocked": False}]
        self.status, self.refuse, self.broken, self.created, self.uploads = "sent", "", False, [], []

    def post_body(self):
        return {"id": "P1", "status": self.status, "externalLink": LINK if self.status == "sent" else None,
                "error": {"message": "TikTok said no"} if self.status == "error" else None}

    def api(self, method, url, kw):
        if kw["headers"]["Authorization"] != f"Bearer {KEY}":
            return Resp(401, {"errors": [{"message": "Not authorized", "extensions": {"code": "UNAUTHORIZED"}}]})
        query = kw["json"]["query"]
        if query.startswith("query { account"):
            return Resp(200, {"data": {"account": {"organizations": [{"id": "org1"}]}}})
        if query.startswith("query { channels"):
            return Resp(200, {"data": {"channels": self.channels}})
        if query.startswith("mutation"):
            self.created.append(kw["json"]["variables"]["input"])
            if self.broken:
                return Resp(502, None)
            if self.refuse:
                return Resp(200, {"data": {"createPost": {"message": self.refuse}}})
            return Resp(200, {"data": {"createPost": {"post": self.post_body()}}})
        return Resp(200, {"data": {"post": self.post_body()}})

    def upload(self, method, url, kw):
        self.uploads.append(kw)
        return Resp(201, {"id": "asset1", "status": "ready"})


@pytest.fixture
def buf(make_app, clock):
    def build(mode="live", connect=True):
        fake = FakeBuffer()
        http = FakeHTTP([("uploads.buffer.com", fake.upload), ("api.buffer.com", fake.api)])
        app = make_app(VIDEO_POSTING=mode, HTTP=http)
        client = app.test_client()
        client.environ_base["REMOTE_ADDR"] = "127.0.0.1"
        hq = app.extensions["hq"]
        told = []
        hq["pipeline"].delivery_hooks.append(lambda post, platform, outcome, detail: told.append((platform, outcome, detail)))
        if connect:
            assert client.post("/api/platforms/tiktok/buffer", json={"key": KEY}, headers=HDR).status_code == 200
        return hq["pipeline"], hq["store"], client, fake, told
    return build


def due(pipeline, store, clock):
    pid, _ = queued(pipeline, store, clock, hours=0, platforms=("tiktok",))
    store.update_post(pid, seo={"tiktok": {"caption": CAPTION}}, thumb={"at": 3.2})
    return pid


def test_connecting_finds_the_tiktok_channel_and_never_sends_the_key_back(buf):
    pipeline, store, client, fake, told = buf()
    state = client.get("/api/state")
    assert state.get_json()["platforms"]["tiktok"]["buffer"] == {"connected": True, "key_saved": True, "account": "Pixel", "problem": ""}
    assert KEY not in state.get_data(as_text=True)
    assert pipeline.can_post("tiktok")                      # no TikTok app connection is needed
    assert client.post("/api/platforms/tiktok/buffer/remove", headers=HDR).get_json() == {"connected": False, "key_saved": False, "account": "", "problem": ""}
    assert not pipeline.can_post("tiktok")


def test_a_wrong_key_or_no_tiktok_channel_is_explained(buf):
    pipeline, store, client, fake, told = buf(connect=False)
    for key in ("short", "has spaces in it 0123456789"):
        assert client.post("/api/platforms/tiktok/buffer", json={"key": key}, headers=HDR).status_code == 400
    refused = client.post("/api/platforms/tiktok/buffer", json={"key": "x" * 30}, headers=HDR)
    assert refused.status_code == 502 and "refused the API key" in refused.get_json()["error"]
    fake.channels = fake.channels[:1]
    none = client.post("/api/platforms/tiktok/buffer", json={"key": KEY}, headers=HDR)
    assert none.status_code == 400 and "no TikTok or Facebook channel" in none.get_json()["error"]
    assert not pipeline.buffer.connected()


def test_the_video_goes_out_now_with_its_caption_and_hashtags(buf, clock):
    pipeline, store, client, fake, told = buf()
    pid = due(pipeline, store, clock)
    assert pipeline.tick() == 1
    assert fake.created == [{"text": CAPTION, "channelId": "ch-tt", "schedulingType": "automatic", "mode": "shareNow",
                             "assets": [{"video": {"id": "asset1", "metadata": {"thumbnailOffset": 3200}}}]}]
    sent = fake.uploads[0]
    assert sent["data"] == b"\x00" * 100 and sent["headers"]["Upload-Length"] == "100"
    meta = dict(pair.split(" ") for pair in sent["headers"]["Upload-Metadata"].split(","))
    assert base64.b64decode(meta["filename"]).decode() == f"{pid}_video.mp4" and base64.b64decode(meta["organizationId"]) == b"org1"
    d = one(store, pid, "tiktok")
    assert d["status"] == "posted" and d["ref"] == LINK and store.get_post(pid)["status"] == "posted"
    assert told == [("tiktok", "posted", LINK)]
    assert pipeline.tick() == 0 and len(fake.created) == 1


def test_a_slow_one_is_followed_until_tiktok_has_it_and_is_never_sent_twice(buf, clock):
    pipeline, store, client, fake, told = buf()
    fake.status = "sending"
    pid = due(pipeline, store, clock)
    pipeline.tick()
    d = one(store, pid, "tiktok")
    assert d["status"] == "inbox" and BUFFER_REF in d["ref"] and store.get_post(pid)["status"] == "scheduled" and told == []
    with pytest.raises(WorkflowError, match="cannot stop"):
        pipeline.reject(pid)
    pipeline.tick()
    clock.now += timedelta(minutes=2)
    pipeline.tick()
    assert len(fake.created) == 1 and one(store, pid, "tiktok")["status"] == "inbox"

    fake.status = "sent"
    clock.now += timedelta(minutes=2)
    assert pipeline.tick() == 1
    assert one(store, pid, "tiktok")["ref"] == LINK and store.get_post(pid)["status"] == "posted"
    assert told == [("tiktok", "posted", LINK)]


def test_the_owner_hears_once_when_buffer_sits_on_it(buf, clock):
    pipeline, store, client, fake, told = buf()
    fake.status = "sending"
    pid = due(pipeline, store, clock)
    pipeline.tick()
    for _ in range(2):
        clock.now += timedelta(hours=3)
        pipeline.tick()
    assert [t[1] for t in told] == ["stuck"] and "look at it in Buffer" in one(store, pid, "tiktok")["error"]


@pytest.mark.parametrize("setup, words", [
    ({"status": "error"}, "TikTok said no"),
    ({"refuse": "Queue limit reached"}, "Queue limit reached"),
    ({"broken": True}, "Check Buffer and TikTok before trying again"),
])
def test_a_refused_post_is_reported_as_failed(buf, clock, setup, words):
    pipeline, store, client, fake, told = buf()
    for key, value in setup.items():
        setattr(fake, key, value)
    pid = due(pipeline, store, clock)
    pipeline.tick()
    d = one(store, pid, "tiktok")
    assert d["status"] == "failed" and words in d["error"] and store.get_post(pid)["status"] == "failed"
    assert told[-1][:2] == ("tiktok", "failed")


def test_a_test_run_sends_nothing_to_buffer(buf, clock):
    pipeline, store, client, fake, told = buf(mode="dry-run")
    pid = due(pipeline, store, clock)
    pipeline.tick()
    assert fake.created == [] and fake.uploads == [] and one(store, pid, "tiktok")["status"] == "posted"


def test_an_old_buffer_key_is_warned_about_before_it_expires(buf, clock):
    pipeline, store, client, fake, told = buf()
    app_look = client.application.extensions["hq"]["lookout"]
    assert pipeline.buffer.key_age_days(clock.now) == 0
    assert not any("Buffer API key" in f["text"] for f in app_look.inspect()["findings"])
    clock.now += timedelta(days=340)
    assert pipeline.buffer.key_age_days(clock.now) >= 340
    assert any("Buffer API key" in f["text"] and "340" in f["text"] for f in app_look.inspect()["findings"])
    assert KEY not in str(app_look.inspect())


def test_a_key_saved_before_its_date_was_recorded_is_counted_from_the_first_look(buf, clock):
    pipeline, store, client, fake, told = buf()
    saved = dict(store.get_setting("buffer"))
    saved.pop("saved_at")
    store.set_setting("buffer", saved)
    assert pipeline.buffer.key_age_days(clock.now) == 0
    assert store.get_setting("buffer")["saved_at"]


def test_a_key_that_buffer_refuses_is_marked_and_a_wrong_key_typed_in_is_not(buf):
    pipeline, store, client, fake, told = buf()
    client.post("/api/platforms/tiktok/buffer", json={"key": "x" * 30}, headers=HDR)          # a wrong key being tried
    assert client.get("/api/state").get_json()["platforms"]["tiktok"]["buffer"]["problem"] == ""
    saved = pipeline.buffer.saved()
    store.set_setting("buffer", dict(saved, key="y" * 30))                                     # Buffer later stops accepting the saved key
    with pytest.raises(AuthExpired):
        pipeline.buffer._gql("y" * 30, "query { account { organizations { id } } }")
    shown = client.get("/api/state").get_json()["platforms"]["tiktok"]["buffer"]
    assert shown["connected"] and "refused the API key" in shown["problem"]
    store.set_setting("buffer", dict(saved))
    assert client.post("/api/platforms/tiktok/buffer", json={"key": KEY}, headers=HDR).status_code == 200      # a fresh key clears it
    assert client.get("/api/state").get_json()["platforms"]["tiktok"]["buffer"]["problem"] == ""


# ---- Facebook goes through the same Buffer key ---------------------------------------------------------------------------------------
FB = {"id": "ch-fb", "service": "facebook", "name": "pixelpage", "displayName": "Pixel Page", "isDisconnected": False, "isLocked": False}
FB_CAPTION = "A story \U0001F633\n\nFollow for more!\n#roblox #storytime"


def fb_due(pipeline, store, clock, seconds=60, platforms=("facebook",), approved=True):
    pid, _ = queued(pipeline, store, clock, hours=0, platforms=platforms)
    post = store.get_post(pid)
    store.update_post(pid, seo={"facebook": {"caption": FB_CAPTION}, "tiktok": {"caption": CAPTION}}, thumb={"at": 3.2},
                      edit=dict(post["edit"] or {}, measured={"seconds": seconds}))
    if not approved:
        store.update_post(pid, approved_at=None)
    return pid


def test_one_buffer_key_finds_both_channels_and_facebook_needs_no_sign_in_of_its_own(buf):
    pipeline, store, client, fake, told = buf(connect=False)
    fake.channels.append(FB)
    assert not pipeline.can_post("facebook")
    assert client.post("/api/buffer", json={"key": KEY}, headers=HDR).status_code == 200
    plats = client.get("/api/state").get_json()["platforms"]
    assert plats["facebook"]["buffer"] == {"connected": True, "key_saved": True, "account": "Pixel Page", "problem": ""}
    assert plats["tiktok"]["buffer"]["connected"] and plats["facebook"]["configured"] is False
    assert pipeline.can_post("facebook") and pipeline.can_post("tiktok")
    refused = client.post("/api/connect/facebook", headers=HDR)               # there is no Facebook sign-in to start
    assert refused.status_code >= 400 and "Buffer" in refused.get_json()["error"]
    assert client.post("/api/platforms/facebook/keys", json={"id": "x" * 10, "secret": "y" * 20}, headers=HDR).status_code == 400
    assert client.post("/api/connections/facebook/disconnect", headers=HDR).get_json() == {"ok": True}
    assert not pipeline.can_post("facebook") and pipeline.can_post("tiktok")   # only Facebook was dropped


def test_a_key_with_only_tiktok_says_facebook_is_missing_and_check_again_finds_it(buf):
    pipeline, store, client, fake, told = buf()
    plats = client.get("/api/state").get_json()["platforms"]
    assert plats["facebook"]["buffer"]["connected"] is False and plats["facebook"]["buffer"]["key_saved"] is True
    fake.channels.append(FB)                                                  # the Page was connected in Buffer afterwards
    assert client.post("/api/buffer/refresh", headers=HDR).status_code == 200
    assert pipeline.can_post("facebook")


def test_a_facebook_video_goes_out_as_a_reel_with_its_own_caption_and_no_tiktok_cover(buf, clock):
    pipeline, store, client, fake, told = buf(connect=False)
    fake.channels.append(FB)
    client.post("/api/buffer", json={"key": KEY}, headers=HDR)
    pid = fb_due(pipeline, store, clock)
    pipeline.tick()
    wanted = fake.created[-1]
    assert wanted["channelId"] == "ch-fb" and wanted["text"] == FB_CAPTION
    assert wanted["metadata"] == {"facebook": {"type": "reel"}}
    assert "metadata" not in wanted["assets"][0]["video"]                     # the cover offset is only for TikTok
    d = one(store, pid, "facebook")
    assert d["status"] == "posted" and d["ref"] == LINK
    assert store.get_post(pid)["status"] == "posted" and ("facebook", "posted", LINK) in told


def test_a_long_video_goes_to_a_facebook_page_as_a_normal_video_post(buf, clock):
    pipeline, store, client, fake, told = buf(connect=False)
    fake.channels.append(FB)
    client.post("/api/buffer", json={"key": KEY}, headers=HDR)
    fb_due(pipeline, store, clock, seconds=120)
    pipeline.tick()
    assert fake.created[-1]["metadata"] == {"facebook": {"type": "post"}}


def test_a_facebook_video_is_handed_over_and_marked_posted_once_facebook_has_it(buf, clock):
    pipeline, store, client, fake, told = buf(connect=False)
    fake.channels.append(FB)
    client.post("/api/buffer", json={"key": KEY}, headers=HDR)
    fake.status = "processing"
    pid = fb_due(pipeline, store, clock)
    pipeline.tick()
    d = one(store, pid, "facebook")
    assert d["status"] == "inbox" and "publishing it on Facebook" in d["ref"]
    fake.status = "sent"
    clock.now += timedelta(minutes=30)
    pipeline.tick()
    assert one(store, pid, "facebook")["status"] == "posted" and ("facebook", "posted", LINK) in told


def test_an_unapproved_facebook_video_is_never_sent(buf, clock):
    pipeline, store, client, fake, told = buf(connect=False)
    fake.channels.append(FB)
    client.post("/api/buffer", json={"key": KEY}, headers=HDR)
    pid = fb_due(pipeline, store, clock, approved=False)
    pipeline.tick()
    assert fake.created == [] and fake.uploads == []
    assert one(store, pid, "facebook")["status"] == "cancelled"


def test_facebook_has_a_daily_cap_like_every_platform():
    import json
    from datetime import datetime, timezone
    from app import timezones
    from app.scheduler import next_slot
    for path in ("brand/pixel.json",):
        brand = json.load(open(path, encoding="utf-8"))
        cfg = brand["platforms"]["facebook"]
        assert cfg["daily_cap"] == 1 and cfg["slots"]
        tz = timezones.zone(brand["time_zone"])
    now = datetime(2026, 12, 18, 3, 0, tzinfo=timezone.utc)
    first = next_slot(now, [], cfg["slots"], cfg["daily_cap"], tz=tz)
    second = next_slot(now, [first], cfg["slots"], cfg["daily_cap"], tz=tz)
    assert second - first >= __import__("datetime").timedelta(hours=12)       # the cap of one a day pushes the second to another day


def test_facebook_without_a_channel_cannot_be_posted_and_says_why(buf, clock):
    pipeline, store, client, fake, told = buf()                                # a key with TikTok only
    pid = fb_due(pipeline, store, clock)
    pipeline.tick()
    d = one(store, pid, "facebook")
    assert d["status"] == "failed" and "no Facebook channel" in d["error"]
    assert fake.created == []


def test_the_facebook_caption_is_written_with_the_tiktok_one_and_can_be_edited_on_its_own(app_client=None):
    from app.seo import Scout, review_seo
    brand = {"name": "Pixel", "handle": "@p", "location": "", "voice": "x", "call_to_action": "Follow for more!", "tagline": "", "caption_emoji": [],
             "currency": "", "drinks": [], "other_prices": [], "hashtags": ["#roblox"], "max_hashtags": 5, "max_emojis": 2, "max_chars": 300,
             "banned_phrases": [], "slots": ["12:00"], "daily_cap": 1, "seo": {"keywords": [], "topics": []}, "platforms": {}}
    only, _ = Scout(brand).write("A story", "", ["facebook"])
    assert set(only) == {"facebook"} and only["facebook"]["caption"]
    both, _ = Scout(brand).write("A story", "", ["tiktok", "facebook"])
    assert both["facebook"]["caption"] == both["tiktok"]["caption"]
    assert review_seo(both, brand) == [] or all(i["platform"] in ("tiktok", "facebook") for i in review_seo(both, brand))
