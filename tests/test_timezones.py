"""The owner's time zone: slots are wall-clock times in it, the dashboard is told which one, and only listed zones are accepted."""
from datetime import datetime, timezone

from app import timezones
from app.scheduler import next_slot
from tests.conftest import HDR


def local(app):
    c = app.test_client()
    c.environ_base["REMOTE_ADDR"] = "127.0.0.1"
    return c


def test_a_slot_is_that_wall_clock_time_in_the_chosen_zone():
    now = datetime(2026, 11, 27, 0, 0, tzinfo=timezone.utc)
    dubai = next_slot(now, [], ["17:00"], tz=timezones.zone("Asia/Dubai"))
    manila = next_slot(now, [], ["17:00"])
    assert dubai == datetime(2026, 11, 27, 13, 0, tzinfo=timezone.utc)      # 17:00 in the UAE (UTC+4)
    assert manila == datetime(2026, 11, 27, 9, 0, tzinfo=timezone.utc)      # 17:00 in Manila (UTC+8), the old default
    assert timezones.zone("Nowhere/Else").utcoffset(None).total_seconds() == 8 * 3600
    assert timezones.short_label("Asia/Dubai") == "UAE" and timezones.short_label("Asia/Manila") == "Manila"


def test_the_owner_picks_a_zone_and_new_posts_follow_it(make_app):
    app = make_app()
    c = local(app)
    tz = c.get("/api/state").get_json()["brand"]["time_zone"]
    assert tz["name"] == "Asia/Manila" and tz["short"] == "Manila"            # the test brand sets none
    zones = [z["name"] for z in c.get("/api/state").get_json()["brand"]["time_zones"]]
    assert "Asia/Dubai" in zones and "UTC" in zones
    r = c.post("/api/settings/time_zone", headers=HDR, json={"zone": "Asia/Dubai"})
    assert r.status_code == 200
    tz = c.get("/api/state").get_json()["brand"]["time_zone"]
    assert tz == {"name": "Asia/Dubai", "label": "UAE: Dubai, Sharjah, Abu Dhabi (UTC+4)", "short": "UAE", "offset": 240}
    assert app.extensions["hq"]["pipeline"].tz().utcoffset(None).total_seconds() == 4 * 3600
    assert c.post("/api/settings/time_zone", headers=HDR, json={"zone": "Mars/Base"}).status_code == 400
    assert c.post("/api/settings/time_zone", json={"zone": "UTC"}).status_code == 403   # needs the page's header


def test_the_channel_brand_is_set_to_the_uae():
    import json
    assert json.load(open("brand/pixel.json", encoding="utf-8"))["time_zone"] == "Asia/Dubai"
