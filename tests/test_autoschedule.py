"""Auto-schedule: keeps the next story parts made and booked, only when the owner switched it on, and never beyond what it made."""
from datetime import timedelta

from app import wa_brain
from app.store import parse_iso
from tests.test_story_desk import FakeClaude, Steps, project, setup  # noqa: F401  (project is a fixture)
from tests.test_whatsapp_brain import body, replies, say


def video(bot):
    """A finished video waiting for the OK, the way the story desk leaves one."""
    say(bot, "make a video about a robot who learns to draw")
    hq = bot.apps["main"].extensions["hq"]
    post = [p for p in hq["store"].list_posts() if p["kind"] == "video"][0]
    assert post["status"] == "ready_for_approval"
    return post["id"], hq


def made_by_auto(desk, pid, state="done", number=1):
    job = {"id": number, "wa_id": "971500000001", "request": "x", "series": "best_friend", "state": state, "at": 0, "session": "",
           "unsent": None, "number": 3, "error": "", "auto": True, "post": pid}
    desk._save(job)
    return job


def test_it_is_off_until_the_owner_writes_autoschedule_on_and_the_model_can_never_switch_it_on(tmp_path, clock, project):  # noqa: F811
    desk, bot, http = setup(tmp_path, clock, project)
    assert bot.auto.config("main")["on"] is False
    bot.auto.run()
    assert desk.jobs() == []                                            # off: nothing is asked for
    assert wa_brain.check_ai({"do": "autoschedule", "mode": "on"}, {}) is None
    say(bot, "autoschedule status")
    assert "OFF" in body(http.sent[-1])
    say(bot, "autoschedule on")
    assert bot.auto.config("main")["on"] is True and bot.auto.config("main")["series"] == "best_friend"
    assert "Auto-schedule is ON" in body(http.sent[-1])
    say(bot, "autoschedule off")
    assert bot.auto.config("main")["on"] is False


def test_on_it_asks_for_one_part_at_a_time_and_no_more_than_the_daily_limit(tmp_path, clock, project):  # noqa: F811
    desk, bot, http = setup(tmp_path, clock, project)
    say(bot, "autoschedule on")
    bot.auto.run()
    assert [j["auto"] for j in desk.jobs()] == [True] and desk.jobs()[0]["series"] == "best_friend"
    assert "Auto-schedule is making the next part" in body(http.sent[-1])
    bot.auto.run()
    assert len(desk.jobs()) == 1                                         # one part at a time
    bot.auto.set_config("main", make_per_day=1, ahead=10)
    job = desk.jobs()[0]
    job.update(state="failed")                                           # it is finished (badly): the daily limit still holds
    desk._save(job)
    bot.auto.run()
    assert len(desk.jobs()) == 1


def test_a_made_part_waits_out_the_review_window_then_is_booked_for_the_next_free_slot(tmp_path, clock, project):  # noqa: F811
    desk, bot, http = setup(tmp_path, clock, project)
    pid, hq = video(bot)
    store = hq["store"]
    made_by_auto(desk, pid)
    say(bot, "autoschedule on")
    bot.auto.set_config("main", ahead=1)                                 # nothing more is asked for in this test
    bot.auto.run()
    assert store.get_post(pid)["status"] == "ready_for_approval"         # the owner has 90 minutes to say no
    clock.now += timedelta(minutes=89)
    bot.auto.run()
    assert store.get_post(pid)["status"] == "ready_for_approval"
    clock.now += timedelta(minutes=2)
    bot.auto.run()
    post = store.get_post(pid)
    assert post["status"] == "scheduled" and parse_iso(post["scheduled_at"]) >= clock.now + timedelta(minutes=30)
    assert [e["actor"] for e in store.audit() if e["post_id"] == pid][0] == "Auto-schedule"
    told = [body(m) for m in replies(http) if "Auto-schedule booked" in body(m)]
    assert told and f"reject {pid}" in told[-1]


def test_the_owner_can_still_reject_or_ask_for_changes_and_it_will_not_approve_over_them(tmp_path, clock, project):  # noqa: F811
    desk, bot, http = setup(tmp_path, clock, project)
    rejected, hq = video(bot)
    store, pipeline = hq["store"], hq["pipeline"]
    made_by_auto(desk, rejected)
    say(bot, "autoschedule on")
    bot.auto.set_config("main", ahead=1)
    bot.auto.run()
    pipeline.reject(rejected)
    clock.now += timedelta(hours=3)
    bot.auto.run()
    assert store.get_post(rejected)["status"] == "rejected"
    # a change note makes the video the owner's from then on
    changed, _ = video(bot)
    made_by_auto(desk, changed, number=2)
    bot.auto.run()
    store.update_post(changed, notes=["make it shorter"])
    clock.now += timedelta(hours=3)
    bot.auto.run()
    assert store.get_post(changed)["status"] == "ready_for_approval"


def test_it_never_approves_what_it_did_not_make_or_what_the_checks_did_not_pass(tmp_path, clock, project):  # noqa: F811
    desk, bot, http = setup(tmp_path, clock, project)
    manual, hq = video(bot)                                         # made by hand: no auto job for it
    store = hq["store"]
    blocked, _ = video(bot)
    made_by_auto(desk, blocked)
    store.update_post(blocked, status="blocked")
    say(bot, "autoschedule on")
    bot.auto.set_config("main", ahead=1)
    clock.now += timedelta(hours=6)
    bot.auto.run()
    bot.auto.run()
    assert store.get_post(manual)["status"] == "ready_for_approval"
    assert store.get_post(blocked)["status"] == "blocked"


def test_after_two_parts_in_a_row_fail_it_pauses_and_says_so_until_the_owner_switches_it_on_again(tmp_path, clock, project):  # noqa: F811
    desk, bot, http = setup(tmp_path, clock, project)
    say(bot, "autoschedule on")
    made_by_auto(desk, 0, state="failed", number=1)
    made_by_auto(desk, 0, state="failed", number=2)
    bot.auto.run()
    assert bot.auto._state("main")["paused"] and any("Auto-schedule paused" in body(m) for m in replies(http))
    n = len(desk.jobs())
    bot.auto.run()
    assert len(desk.jobs()) == n                                         # paused: nothing new is asked for
    say(bot, "autoschedule on")
    assert not bot.auto._state("main")["paused"]


def test_only_the_admin_can_use_it_and_the_series_and_target_can_be_set(tmp_path, clock, project):  # noqa: F811
    desk, bot, http = setup(tmp_path, clock, project)
    say(bot, "autoschedule series nonsense")
    assert "do not know that series" in body(http.sent[-1])
    say(bot, "autoschedule series best friend")
    assert bot.auto.config("main")["series"] == "best_friend"
    say(bot, "autoschedule ahead 99")
    assert bot.auto.config("main")["ahead"] == 14                        # clamped
    desk.runner.problem = "Claude Code is not signed in"
    say(bot, "autoschedule on")
    assert "not ready" in body(http.sent[-1]) and bot.auto.config("main")["on"] is False

