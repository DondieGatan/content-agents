"""Agent HQ's idea of WhatsApp's 24-hour window corrects itself when Meta says it is over (a button tap may not reopen it)."""
from tests.test_whatsapp_brain import linked, say

WA = "971500000001"


def ready_post(hub):
    store = hub.apps["main"].extensions["hq"]["store"]
    pid = store.create_post("Wait for the window", "", kind="video", platforms=["youtube"])
    store.update_post(pid, status="ready_for_approval")
    return pid, store.get_post(pid)


def test_a_refusal_from_meta_closes_our_idea_of_the_window_and_new_cards_are_held(tmp_path, clock):
    hub, bot, http, _ = linked(tmp_path, clock)
    say(bot, "hi")                                               # a real message: the window is open
    assert bot._open(WA)
    real_post = bot._post
    bot._post = lambda *a, **k: (400, {"error": {"code": 131047, "message": "Re-engagement message"}})
    assert bot.text(WA, "anything") is None                      # Meta refuses it
    assert not bot._open(WA)                                     # so we now believe Meta, not our own clock
    bot._post = real_post
    pid, post = ready_post(hub)
    before = len(http.sent)
    bot.notify("main", [post], [])
    assert len(http.sent) == before                              # nothing is sent into another refusal
    assert bot.accounts.get("wa_pending")[WA] == [f"main|{pid}"]  # it is kept for the person's next real message
    say(bot, "hi")
    assert bot._open(WA) and WA not in (bot.accounts.get("wa_pending") or {})


def test_a_failed_delivery_report_for_the_window_also_closes_it(tmp_path, clock):
    hub, bot, http, _ = linked(tmp_path, clock)
    say(bot, "hi")
    assert bot._open(WA)
    bot.handle({"entry": [{"changes": [{"value": {"statuses": [{"id": "wamid.x", "status": "failed", "recipient_id": WA,
                                                                 "errors": [{"code": 131047}]}]}}]}]})
    assert not bot._open(WA)


def test_other_errors_do_not_close_the_window(tmp_path, clock):
    hub, bot, http, _ = linked(tmp_path, clock)
    say(bot, "hi")
    bot._post = lambda *a, **k: (500, {"error": {"code": 131000, "message": "something else"}})
    bot.text(WA, "anything")
    assert bot._open(WA)
