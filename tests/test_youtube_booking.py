"""Booking on YouTube: a video for later is uploaded now, and YouTube publishes it itself (against a fake that records every call)."""
import json
import os
from datetime import timedelta

import pytest

from app.platforms import BOOKED_REF
from app.store import iso
from tests.conftest import HDR
from tests.test_platforms_chief import FakeHTTP, Resp, youtube_routes


@pytest.fixture
def yt(make_app, clock):
    def build(privacy="public"):
        video = {"status": {"privacyStatus": "private"}, "unbook": 200}     # what YouTube says about VID123 (unbook: the answer to any change)

        def videos(method, url, kw):
            if method == "PUT":
                return Resp(video["unbook"], json.loads(kw["data"]) if video["unbook"] == 200 else {"error": {"code": 403, "message": "forbidden"}})
            return Resp(200, {"items": [] if video["status"] is None else [{"status": video["status"]}]})

        routes = youtube_routes()
        http = FakeHTTP(routes + [("www.googleapis.com/youtube/v3/videos", videos)])
        app = make_app(VIDEO_POSTING="live", HTTP=http, YOUTUBE_CLIENT_ID="id", YOUTUBE_CLIENT_SECRET="secret",
                       YOUTUBE_PRIVACY=privacy)
        client = app.test_client()
        client.environ_base["REMOTE_ADDR"] = "127.0.0.1"
        hq = app.extensions["hq"]
        hq["store"].save_connection("youtube", {"refresh_token": "RT"}, "x")
        told = []
        hq["pipeline"].delivery_hooks.append(lambda post, platform, outcome, detail: told.append((platform, outcome, detail)))
        return hq["pipeline"], hq["store"], client, http, video, told
    return build


def queued(pipeline, store, clock, hours=4, platforms=("youtube",)):
    """An approved video waiting for its time."""
    at = iso(clock.now + timedelta(hours=hours))
    pid = store.create_post("Later one", "", kind="video", platforms=list(platforms))
    store.update_post(pid, status="scheduled", approved_at=iso(clock.now), scheduled_at=at,
                      seo={"youtube": {"title": "T", "description": "D", "tags": []}, "tiktok": {"caption": "C"}})
    for p in platforms:
        store.add_delivery(pid, p, at)
    os.makedirs(pipeline.media_dir, exist_ok=True)
    with open(os.path.join(pipeline.media_dir, f"{pid}_video.mp4"), "wb") as f:
        f.write(b"\x00" * 100)
    return pid, at


def one(store, pid, platform="youtube"):
    return next(d for d in store.deliveries_for(pid) if d["platform"] == platform)


def uploads(http):
    return [json.loads(k["data"]) for m, u, k in http.calls if m == "POST" and "upload/youtube/v3/videos" in u]


def unbooks(http):
    return [json.loads(k["data"]) for m, u, k in http.calls if m == "PUT" and u.endswith("/youtube/v3/videos")]


def test_a_later_video_goes_up_now_with_a_publish_time_and_is_posted_only_once_youtube_made_it_public(yt, clock):
    pipeline, store, client, http, video, told = yt()
    pid, at = queued(pipeline, store, clock)
    assert pipeline.tick() == 1
    assert uploads(http)[0]["status"] == {"privacyStatus": "private", "publishAt": at, "selfDeclaredMadeForKids": False}
    d = one(store, pid)
    assert d["status"] == "inbox" and BOOKED_REF in d["ref"] and d["ref"].startswith("youtube:VID123 ") and d["scheduled_at"] == at
    assert store.get_post(pid)["status"] == "scheduled" and told[-1][:2] == ("youtube", "booked")
    assert pipeline.tick() == 0 and len(uploads(http)) == 1                 # never uploaded twice
    assert clock.now + timedelta(hours=4) in store.platform_times("youtube")   # its time stays taken

    clock.now += timedelta(hours=4, minutes=5)
    video["status"] = {"privacyStatus": "public"}
    assert pipeline.tick() == 1
    d = one(store, pid)
    assert d["status"] == "posted" and d["ref"] == "youtube:VID123 public" and d["posted_at"] == at
    assert store.get_post(pid)["status"] == "posted" and told[-1] == ("youtube", "posted", "youtube:VID123 public")


def test_a_video_youtube_did_not_publish_is_not_called_posted_and_is_not_uploaded_again(yt, clock):
    pipeline, store, client, http, video, told = yt()
    pid, _ = queued(pipeline, store, clock)
    pipeline.tick()
    clock.now += timedelta(hours=6)
    pipeline.tick()
    d = one(store, pid)
    assert d["status"] == "inbox" and "YouTube Studio" in d["error"] and told[-1][1] == "stuck"
    asked = len([1 for m, u, k in http.calls if m == "GET" and u.endswith("/youtube/v3/videos")])
    pipeline.tick()                                                         # not asked again every 30 seconds
    assert len([1 for m, u, k in http.calls if m == "GET" and u.endswith("/youtube/v3/videos")]) == asked
    video["unbook"] = 403                                                   # and when YouTube will not publish it either, it stays booked
    r = pipeline.upload_now(pid)
    assert r["sending"] == [] and r["published"] == [] and "already uploaded" in r["notes"][0] and len(uploads(http)) == 1
    assert one(store, pid)["status"] == "inbox"


def test_a_time_changed_in_youtube_studio_is_followed(yt, clock):
    pipeline, store, client, http, video, told = yt()
    pid, _ = queued(pipeline, store, clock)
    pipeline.tick()
    clock.now += timedelta(hours=5)
    moved = iso(clock.now + timedelta(days=1))
    video["status"] = {"privacyStatus": "private", "publishAt": moved}
    pipeline.tick()
    assert one(store, pid)["scheduled_at"] == moved and one(store, pid)["error"] == ""


def test_cancelling_takes_the_publish_time_off_youtube_first(yt, clock):
    pipeline, store, client, http, video, told = yt()
    pid, _ = queued(pipeline, store, clock)
    pipeline.tick()
    video["unbook"] = 403
    r = client.post(f"/api/posts/{pid}/reject", headers=HDR)
    assert r.status_code == 409 and "YouTube Studio" in r.get_json()["error"]
    assert store.get_post(pid)["status"] == "scheduled" and one(store, pid)["status"] == "inbox"     # nothing pretended
    video["unbook"] = 200
    assert client.post(f"/api/posts/{pid}/reject", headers=HDR).status_code == 200
    assert unbooks(http)[-1] == {"id": "VID123", "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": False}}
    assert store.get_post(pid)["status"] == "rejected" and one(store, pid)["status"] == "cancelled"


def test_i_posted_it_myself_for_tiktok_leaves_the_booked_youtube_copy_booked(yt, clock):
    pipeline, store, client, http, video, told = yt()
    pid, _ = queued(pipeline, store, clock, platforms=("youtube", "tiktok"))
    store.update_delivery(one(store, pid, "tiktok")["id"], status="inbox", ref="held until you say upload")
    pipeline.tick()
    assert client.post(f"/api/posts/{pid}/posted", headers=HDR, json={"links": {}}).status_code == 200
    assert one(store, pid, "tiktok")["status"] == "posted" and one(store, pid)["status"] == "inbox"
    assert store.get_post(pid)["status"] == "scheduled"
    assert os.path.exists(os.path.join(pipeline.media_dir, f"{pid}_video.mp4"))
    # with a YouTube link the owner is saying it is already out
    link = "https://youtube.com/shorts/VID123"
    assert client.post(f"/api/posts/{pid}/posted", headers=HDR, json={"links": {"youtube": link}}).status_code == 200
    assert one(store, pid)["status"] == "posted" and store.get_post(pid)["status"] == "posted"


def test_nothing_is_booked_when_switched_off_private_paused_or_due_very_soon(yt, clock):
    pipeline, store, client, http, video, told = yt()
    queued(pipeline, store, clock, hours=0.2)                       # 12 minutes away: just waited for
    pipeline.tick()
    assert uploads(http) == []
    queued(pipeline, store, clock)
    store.set_setting("paused_platforms", {"youtube": "testing"})
    pipeline.tick()
    assert uploads(http) == []
    store.set_setting("paused_platforms", {})
    assert client.post("/api/settings/youtube_books", headers=HDR, json={"on": False}).get_json() == {"youtube_books": False}
    pipeline.tick()
    assert uploads(http) == [] and client.get("/api/state").get_json()["brand"]["youtube_books"] is False
    assert client.get("/api/state").get_json()["brand"]["youtube_can_book"] is True


def test_a_private_setting_is_never_turned_public_by_a_booking(yt, clock):
    pipeline, store, client, http, video, told = yt(privacy="private")
    pid, _ = queued(pipeline, store, clock)
    pipeline.tick()
    assert uploads(http) == [] and one(store, pid)["status"] == "scheduled"
    clock.now += timedelta(hours=4)
    pipeline.tick()
    assert uploads(http)[0]["status"] == {"privacyStatus": "private", "selfDeclaredMadeForKids": False}


def test_saying_upload_to_youtube_makes_the_booked_copy_public_and_leaves_tiktok_waiting(yt, clock):
    pipeline, store, client, http, video, told = yt()
    pid, at = queued(pipeline, store, clock, platforms=("youtube", "tiktok"))
    pipeline.tick()
    r = pipeline.upload_now(pid, ["youtube"])
    assert r == {"sending": [], "published": ["YouTube Shorts"], "notes": []}
    assert unbooks(http)[-1] == {"id": "VID123", "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False}}
    d = one(store, pid)
    assert d["status"] == "posted" and d["ref"] == "youtube:VID123 public" and d["posted_at"] == iso(clock.now)
    assert len(uploads(http)) == 1 and told[-1] == ("youtube", "posted", "youtube:VID123 public")
    tiktok = one(store, pid, "tiktok")
    assert tiktok["status"] == "scheduled" and tiktok["scheduled_at"] == at and store.get_post(pid)["status"] == "scheduled"


def test_approving_with_youtube_first_uploads_it_at_once_and_keeps_the_time_for_tiktok(yt, clock):
    pipeline, store, client, http, video, told = yt()
    pid, _ = queued(pipeline, store, clock, platforms=("youtube", "tiktok"))
    for d in store.deliveries_for(pid):
        store.update_delivery(d["id"], status="cancelled")
    store.update_post(pid, status="ready_for_approval", approved_at=None)
    store.save_connection("tiktok", {"refresh_token": "RT"}, "x")
    when = clock.now + timedelta(hours=5)
    pipeline.set_publish_at(pid, when, now_first=("youtube",))
    assert store.get_post(pid)["edit"]["now_first"] == ["youtube"]
    pipeline.set_publish_at(pid, when)                                       # a plain time again forgets it
    assert "now_first" not in store.get_post(pid)["edit"]


def test_a_waiting_tiktok_upload_can_be_moved_but_a_sent_one_cannot(yt, clock):
    pipeline, store, client, http, video, told = yt()
    pid, _ = queued(pipeline, store, clock, platforms=("tiktok",))
    later = clock.now + timedelta(hours=7)
    assert pipeline.move_delivery(pid, "tiktok", later) and one(store, pid, "tiktok")["scheduled_at"] == iso(later)
    store.update_delivery(one(store, pid, "tiktok")["id"], status="posted")
    assert pipeline.move_delivery(pid, "tiktok", later + timedelta(hours=1)) is False
