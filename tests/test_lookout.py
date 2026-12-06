"""Lookout looks ahead: it warns once about whatever could stop an upload, and touches nothing."""
import os
from collections import namedtuple
from datetime import timedelta

from app.poster import PostError
from tests.conftest import HDR
from tests.test_video import post_of, send
from tests.test_video import clips  # noqa: F401  (the generated clips)

Usage = namedtuple("Usage", "total used free")
ROOMY = lambda _path: Usage(10, 1, 50 * 1024 ** 3)  # noqa: E731


def lookout_of(app, battery=False, disk=ROOMY):
    look = app.extensions["hq"]["lookout"]
    look.battery, look.disk = (lambda: battery), disk
    return look


def texts(look):
    return [f["text"] for f in look.inspect()["findings"]]


def booked(client, app, clips, clock, hours=2, approve=True):
    pid = send(client, clips["talk"], title="Morning").get_json()["id"]
    app.extensions["hq"]["pipeline"].set_publish_at(pid, clock.now + timedelta(hours=hours))
    if approve:
        client.post(f"/api/posts/{pid}/approve", headers=HDR)
    return pid


def test_nothing_in_the_way_says_so(client, app, clips, clock):
    booked(client, app, clips, clock)
    look = lookout_of(app)
    assert texts(look) == [] and look.last["verdict"] == "Nothing in the way."


def test_it_warns_once_about_what_would_stop_an_upload_and_changes_nothing(client, app, clips, clock):
    pid = booked(client, app, clips, clock)
    pipeline = app.extensions["hq"]["pipeline"]

    class Refuses:
        def _token(self):
            raise PostError("YouTube permission has expired or was removed: connect again.")

    pipeline.video_posters["youtube"] = Refuses()
    app.extensions["hq"]["store"].save_connection("youtube", {"refresh_token": "r"}, "me")
    told = []
    look = lookout_of(app, battery=True, disk=lambda _p: Usage(10, 9, 1024 ** 3))
    look.hooks = [told.append]
    before = post_of(client, pid)
    found = " | ".join(texts(look))
    assert "permission has expired" in found and "on battery" in found and "GB is free" in found
    look.inspect()
    assert len(told) == 1 and len(told[0]) == 3                       # each problem is told once
    assert post_of(client, pid) == before                             # and nothing was changed
    assert any(e["agent"] == "lookout" for e in app.extensions["hq"]["store"].events(40))


def test_paused_platform_missing_file_and_a_time_that_waits_for_the_owner(client, app, clips, clock):
    pid = booked(client, app, clips, clock)
    waiting = booked(client, app, clips, clock, approve=False)
    store = app.extensions["hq"]["store"]
    store.set_setting("paused_platforms", {"tiktok": "test"})
    os.remove(os.path.join(app.extensions["hq"]["media_dir"], f"{pid}_video.mp4"))
    found = texts(lookout_of(app))
    assert any("is paused" in t for t in found) and any("video file is missing" in t for t in found)
    assert any(f"#{waiting} is meant for" in t and "your OK" in t for t in found)


def test_far_off_uploads_are_left_alone_and_the_dashboard_has_the_report(client, app, clips, clock):
    booked(client, app, clips, clock, hours=30)
    lookout_of(app)
    r = client.post("/api/chief/check", headers=HDR).get_json()
    assert r["lookout"]["findings"] == [] and client.get("/api/state").get_json()["lookout"]["verdict"] == "Nothing in the way."


def test_the_dashboard_sets_a_time_in_the_owners_zone(client, app, clips, clock):
    pid = send(client, clips["talk"], title="Later").get_json()["id"]
    pipeline = app.extensions["hq"]["pipeline"]
    local = (clock.now + timedelta(days=1)).astimezone(pipeline.tz()).strftime("%Y-%m-%dT06:00")
    assert client.post(f"/api/posts/{pid}/publish_at", headers=HDR, json={"at": local}).status_code == 200
    at = pipeline.asked_time(app.extensions["hq"]["store"].get_post(pid))
    assert at.astimezone(pipeline.tz()).strftime("%Y-%m-%dT%H:%M") == local
    assert client.post(f"/api/posts/{pid}/publish_at", headers=HDR, json={"at": "soon"}).status_code == 409
    assert client.post(f"/api/posts/{pid}/publish_at", headers=HDR, json={"at": "2001-01-01T06:00"}).status_code == 409
    client.post(f"/api/posts/{pid}/publish_at", headers=HDR, json={"at": ""})
    assert "publish_at" not in app.extensions["hq"]["store"].get_post(pid)["edit"]


def test_an_approval_makes_it_look_again_at_once(client, app, clips, clock):
    pid = booked(client, app, clips, clock, approve=False)
    look = lookout_of(app)
    look.maybe_check()
    assert look.last["findings"]
    client.post(f"/api/posts/{pid}/approve", headers=HDR)
    look.maybe_check()                                                # the ten minutes have not passed
    assert look.last["findings"] == []


def test_a_new_setup_without_a_media_folder_can_still_be_checked(client, app, tmp_path):
    def disk(path):
        assert os.path.isdir(path)                                    # the real one fails on a folder that is not there
        return ROOMY(path)

    look = lookout_of(app, disk=disk)
    look.media_dir = str(tmp_path / "not" / "yet")
    assert client.post("/api/chief/check", headers=HDR).status_code == 200 and look.last["findings"] == []


def test_a_daily_backup_that_failed_or_went_stale_is_warned_about(app, clock):
    from app.store import iso
    store, look = app.extensions["hq"]["store"], lookout_of(app)
    assert not any("backup" in t for t in texts(look))                       # never run yet: nothing to say
    store.set_setting("auto_backup", {"at": iso(clock.now), "files": 2, "error": ""})
    assert not any("backup" in t for t in texts(look))                       # fresh
    store.set_setting("auto_backup", {"at": iso(clock.now), "files": 0, "error": "OSError: disk is full"})
    assert any("backup" in t and "disk is full" in t for t in texts(look))   # failed
    store.set_setting("auto_backup", {"at": iso(clock.now - timedelta(hours=40)), "files": 2, "error": ""})
    assert any("backup" in t for t in texts(look))                           # stale
