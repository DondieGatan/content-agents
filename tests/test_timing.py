"""Timing: the best posting hours from the channel's own results, honestly sized, only used when the owner says so."""
from datetime import datetime, timedelta, timezone

from tests.test_whatsapp_brain import body, linked, replies, say
from tests.test_webprompt import ask, tap, texts

DUBAI = timezone(timedelta(hours=4))


def seed(hub, clock, plan):
    """plan: [(local hour in Dubai, minute, views)], each posted 3+ days before 'now'."""
    hq = hub.apps["main"].extensions["hq"]
    store = hq["store"]
    ids = [store.create_post(f"v{i}", "", kind="video", platforms=["youtube"]) for i in range(len(plan))]
    with store._conn() as c:
        for i, (hour, minute, views) in enumerate(plan):
            when = (clock.now - timedelta(days=3 + i)).astimezone(DUBAI).replace(hour=hour, minute=minute).astimezone(timezone.utc)
            pid = ids[i]
            c.execute("INSERT INTO performance (post_id, platform, video_id, views, likes, comments, posted_at, checked_at) VALUES (?, 'youtube', ?, ?, 0, 0, ?, ?)",
                      (pid, f"vid{i}", views, when.strftime("%Y-%m-%dT%H:%M:%SZ"), clock.now.strftime("%Y-%m-%dT%H:%M:%SZ")))
    return hq["timing"], hq["pipeline"], store


def zone_dubai(store):
    store.set_setting("time_zone", "Asia/Dubai")


def two_slots(pipeline):
    pipeline.brand["slots"] = ["09:00", "12:15"]                       # like the real brand: two a day


def test_too_few_videos_say_so_and_change_nothing(tmp_path, clock):
    hub, bot, http, _ = linked(tmp_path, clock)
    timing, pipeline, store = seed(hub, clock, [(9, 0, 100), (12, 0, 500), (18, 0, 50)])
    zone_dubai(store)
    two_slots(pipeline)
    a = timing.analyse()
    assert a["confidence"] == "too few" and a["changes"] is False and a["suggested"] == a["current"]
    assert "too few" in timing.text()


def test_it_ranks_hours_by_views_against_the_usual_and_needs_three_videos_an_hour(tmp_path, clock):
    hub, bot, http, _ = linked(tmp_path, clock)
    plan = [(18, 0, 900)] * 4 + [(6, 0, 100)] * 4 + [(12, 0, 300)] * 4 + [(3, 0, 5000)] * 2      # 3am has only 2 videos: not counted
    timing, pipeline, store = seed(hub, clock, plan)
    zone_dubai(store)
    two_slots(pipeline)
    a = timing.analyse()
    assert a["confidence"] == "low" and a["total"] == 14
    assert [h["label"] for h in a["hours"]] == ["18:00", "12:00", "06:00"]
    assert a["hours"][0]["x_usual"] > a["hours"][-1]["x_usual"] and all(h["videos"] >= 3 for h in a["hours"])
    assert a["changes"] is True and a["suggested"] == ["12:15", "18:00"]


def test_a_video_is_only_counted_after_two_days_and_the_brands_own_minutes_are_kept(tmp_path, clock):
    hub, bot, http, _ = linked(tmp_path, clock)
    timing, pipeline, store = seed(hub, clock, [(18, 0, 900)] * 6 + [(12, 15, 400)] * 6 + [(6, 0, 100)] * 6)
    zone_dubai(store)
    two_slots(pipeline)
    store.set_setting("slots_override", ["06:00", "12:15"])
    fresh = store.create_post("new", "", kind="video", platforms=["youtube"])
    with store._conn() as c:
        c.execute("INSERT INTO performance (post_id, platform, video_id, views, likes, comments, posted_at, checked_at) VALUES (?, 'youtube', 'x', 99999, 0, 0, ?, ?)",
                  (fresh, (clock.now - timedelta(hours=5)).strftime("%Y-%m-%dT%H:%M:%SZ"), clock.now.strftime("%Y-%m-%dT%H:%M:%SZ")))
    a = timing.analyse()
    assert a["total"] == 18                                           # the five-hour-old video is not counted
    assert a["confidence"] == "low"
    assert a["suggested"] == ["12:15", "18:00"] and a["changes"] is True


def test_apply_changes_only_future_bookings_reset_goes_back_and_it_is_logged(tmp_path, clock):
    hub, bot, http, _ = linked(tmp_path, clock)
    timing, pipeline, store = seed(hub, clock, [(18, 0, 900)] * 6 + [(12, 15, 400)] * 6 + [(6, 0, 100)] * 6)
    zone_dubai(store)
    two_slots(pipeline)
    before = pipeline.slots()
    say(bot, "best times")
    assert "Suggested" in body(http.sent[-1]) and "best times apply" in body(http.sent[-1])
    assert pipeline.slots() == before                                  # showing changes nothing
    say(bot, "best times apply")
    assert pipeline.slots() == ["12:15", "18:00"] and "Posting slots are now" in body(http.sent[-1])
    assert any(e["actor"] == "boss@example.com" and "Posting slots changed" in e["message"] for e in store.audit())
    say(bot, "best times reset")
    assert pipeline.slots() == before and store.get_setting("slots_override") is None


def test_apply_needs_the_owner_role_and_a_junk_override_is_ignored(tmp_path, clock):
    hub, bot, http, admin = linked(tmp_path, clock)
    timing, pipeline, store = seed(hub, clock, [(18, 0, 900)] * 6 + [(12, 15, 400)] * 6 + [(6, 0, 100)] * 6)
    zone_dubai(store)
    two_slots(pipeline)
    admin.post("/api/hub/people", {"email": "ed@example.com", "name": "E", "password": "editor-long-password", "roles": {"main": "editor"}})
    ed = next(u for u in hub.accounts.users() if u["email"] == "ed@example.com")
    hub.webprompt.say(ed, "best times apply", local=True)
    hub.webprompt.tap(ed, "wp|yes", local=True)
    assert pipeline.slots() == list(pipeline.brand["slots"]) and any("owner role" in t for t in texts(hub.webprompt.inbox(ed["id"])))
    store.set_setting("slots_override", ["25:99", "nonsense", 7])
    assert pipeline.slots() == list(pipeline.brand["slots"])           # a bad value can never leave the channel without slots
    store.set_setting("slots_override", ["18:00", "06:00"])
    assert pipeline.slots() == ["06:00", "18:00"]


def test_the_prompt_box_asks_first_and_the_ai_can_only_show(tmp_path, clock):
    from app import wa_brain
    hub, bot, http, b = linked(tmp_path, clock)
    timing, pipeline, store = seed(hub, clock, [(18, 0, 900)] * 6 + [(12, 15, 400)] * 6 + [(6, 0, 100)] * 6)
    zone_dubai(store)
    two_slots(pipeline)
    card = [m for m in ask(b, "best times apply") if m.get("buttons")][-1]
    assert "CHANGE THE POSTING SLOTS" in card["text"] and pipeline.slots() == list(pipeline.brand["slots"])
    tap(b, "wp|yes")
    assert pipeline.slots() == ["12:15", "18:00"]
    assert wa_brain.check_ai({"do": "best_times", "mode": "apply"}, {}) == {"do": "best_times"}      # the model's mode is dropped: it can only show


def test_auto_repick_is_off_by_default_weekly_and_needs_enough_data_and_a_clear_gain(tmp_path, clock):
    hub, bot, http, _ = linked(tmp_path, clock)
    timing, pipeline, store = seed(hub, clock, [(18, 0, 900)] * 8 + [(12, 15, 400)] * 8 + [(6, 0, 100)] * 8)
    zone_dubai(store)
    two_slots(pipeline)
    assert timing.maybe_auto() is None and pipeline.slots() == list(pipeline.brand["slots"])       # off
    say(bot, "best times auto on")
    assert store.get_setting("auto_times") is True
    assert timing.maybe_auto() == ["12:15", "18:00"] and pipeline.slots() == ["12:15", "18:00"]
    store.set_setting("slots_override", None)
    assert timing.maybe_auto() is None and pipeline.slots() == list(pipeline.brand["slots"])       # only once a week
    clock.now += timedelta(days=8)
    assert timing.maybe_auto() == ["12:15", "18:00"]                  # a week later it may again
    say(bot, "best times auto off")
    assert store.get_setting("auto_times") is False


def test_the_schedule_screen_gets_the_same_text_from_the_api(tmp_path, clock):
    hub, bot, http, b = linked(tmp_path, clock)
    timing, pipeline, store = seed(hub, clock, [(18, 0, 900)] * 6 + [(12, 15, 400)] * 6 + [(6, 0, 100)] * 6)
    zone_dubai(store)
    two_slots(pipeline)
    r = b.get("/api/timing")
    assert r.status_code == 200
    data = r.get_json()
    assert data["analysis"]["suggested"] == ["12:15", "18:00"] and "Best posting times" in data["text"] and data["auto"] is False
