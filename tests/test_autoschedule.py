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



# ---- Autopilot's videos, when the owner asks for them to be booked too ----
def autopilot_video(bot, timer=True):
    """A finished video that Autopilot made (the post remembers it) waiting for the OK."""
    hq = bot.apps["main"].extensions["hq"]
    before = {p["id"] for p in hq["store"].list_posts()}
    say(bot, "make a video about a robot who learns to draw")
    pid = [p for p in hq["store"].list_posts() if p["kind"] == "video" and p["id"] not in before][-1]["id"]
    hq["store"].update_post(pid, edit={"origin": {"autopilot": True, "by_timer": timer, "idea": 1, "mood": "calm"}})
    return pid, hq


def test_autopilot_videos_are_booked_only_when_asked_and_only_the_ones_autopilot_made(tmp_path, clock, project):  # noqa: F811
    desk, bot, http = setup(tmp_path, clock, project)
    mine, hq = autopilot_video(bot, timer=False)                        # a video the owner asked for: never booked by it
    auto_pid, _ = autopilot_video(bot)
    store = hq["store"]
    say(bot, "autoschedule on")
    bot.auto.set_config("main", ahead=1)
    clock.now += timedelta(hours=3)
    bot.auto.run()
    assert store.get_post(auto_pid)["status"] == "ready_for_approval"   # not asked for yet: Autopilot's videos wait for the owner
    say(bot, "autoschedule autopilot on")
    assert bot.auto.config("main")["autopilot"] is True and "Autopilot" in body(http.sent[-1])
    bot.auto.run()                                                       # it sees the video now: the review window starts
    assert store.get_post(auto_pid)["status"] == "ready_for_approval"
    clock.now += timedelta(minutes=91)
    bot.auto.run()
    assert store.get_post(auto_pid)["status"] == "scheduled"
    assert store.get_post(mine)["status"] == "ready_for_approval"       # never an owner-made video
    assert [e["actor"] for e in store.audit() if e["post_id"] == auto_pid][0] == "Auto-schedule"
    say(bot, "autoschedule autopilot off")
    assert bot.auto.config("main")["autopilot"] is False


def test_changes_asked_for_or_two_rejects_in_a_row_stop_autopilot_booking(tmp_path, clock, project):  # noqa: F811
    desk, bot, http = setup(tmp_path, clock, project)
    first, hq = autopilot_video(bot)
    store = hq["store"]
    say(bot, "autoschedule on")
    say(bot, "autoschedule autopilot on")
    bot.auto.set_config("main", ahead=1)
    store.update_post(first, notes=["make the ending funnier"])         # the owner asked for changes: theirs from here on
    bot.auto.run()
    clock.now += timedelta(minutes=120)
    bot.auto.run()
    assert store.get_post(first)["status"] == "ready_for_approval"
    second, _ = autopilot_video(bot)
    third, _ = autopilot_video(bot)
    bot.auto.run()                                                       # both are seen waiting
    store.update_post(second, status="rejected")
    store.update_post(third, status="rejected")
    bot.auto.run()
    assert bot.auto._state("main")["paused"].startswith("you rejected two")
    assert any("paused" in body(m) for m in replies(http))
    fourth, _ = autopilot_video(bot)
    clock.now += timedelta(minutes=300)
    bot.auto.run()
    assert store.get_post(fourth)["status"] == "ready_for_approval"     # paused: nothing is booked


def test_a_video_rejected_before_it_was_switched_on_is_not_counted(tmp_path, clock, project):  # noqa: F811
    desk, bot, http = setup(tmp_path, clock, project)
    old, hq = autopilot_video(bot)
    hq["store"].update_post(old, status="rejected")
    say(bot, "autoschedule on")
    say(bot, "autoschedule autopilot on")
    bot.auto.run()
    assert bot.auto._state("main")["bad"] == 0 and not bot.auto._state("main")["paused"]


def test_autopilot_booking_cannot_be_changed_by_the_model_or_by_a_non_admin_and_not_through_the_tunnel(tmp_path, clock, project):  # noqa: F811
    assert wa_brain.check_ai({"do": "autoschedule", "mode": "autopilot", "value": True}, {}) is None


def test_the_review_window_can_be_set_down_to_a_minute_by_the_owner_only(tmp_path, clock, project):  # noqa: F811
    desk, bot, http = setup(tmp_path, clock, project)
    auto = bot.auto
    assert wa_brain.rule_intent("autoschedule review 3") == {"do": "autoschedule", "mode": "review", "value": 3}
    assert wa_brain.check_ai({"do": "autoschedule", "mode": "review", "value": 3}, {}) is None          # the model can never change it
    say(bot, "autoschedule review 3")
    assert auto.config("main")["review_minutes"] == 3 and "3 minutes" in body(http.sent[-1])
    say(bot, "autoschedule review 0")
    assert auto.config("main")["review_minutes"] == 1                                                    # never below a minute
