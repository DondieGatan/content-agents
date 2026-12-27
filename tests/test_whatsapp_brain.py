"""WhatsApp: understanding what people write (rules first, then the model) and doing it, with the right role, always answering."""
import itertools
import json
import os

import pytest

from app import tunnel, wa_brain, whatsapp
from app.notify import version
from tests.conftest import HDR
from tests.test_autopilot import STORY
from tests.test_hub import Browser, FakeWhatsApp, make_hub
from tests.test_montage import tone

WS = [{"slug": "main", "name": "pixel"}, {"slug": "mori-caf", "name": "Mori Café"}]


@pytest.mark.parametrize("text, expected", [
    ("hi", {"do": "waiting"}),
    ("What's waiting?", {"do": "waiting"}),
    ("help", {"do": "help"}),
    ("approve 14", {"do": "approve", "post": 14, "sure": True}),
    ("Approve it!", {"do": "approve", "post": None, "sure": True}),
    ("reject #7", {"do": "reject", "post": 7, "sure": True}),
    ("ok", {"do": "approve", "post": None, "sure": False}),            # vague: confirm first
    ("nah", {"do": "reject", "post": None, "sure": False}),
    ("make a video about 3 tricks to sleep better", {"do": "make_video", "topic": "3 tricks to sleep better"}),
    ("Please create a short on rainy day hacks.", {"do": "make_video", "topic": "rainy day hacks"}),
    ("make another video", {"do": "make_video", "topic": ""}),
    ("make the animation of the stick man", {"do": "make_video", "topic": "the stick man"}),        # once read as a "change"
    ("make another one with a stick man animated", {"do": "make_video", "topic": "a stick man animated"}),
    ("make it shorter", {"do": "change", "post": None, "note": "make it shorter"}),
    ("make idea 2", {"do": "make_idea", "idea": 2}),
    ("go with the 3rd idea", {"do": "make_idea", "idea": 3}),
    ("hold a meeting about christmas", {"do": "meeting", "topic": "christmas"}),
    ("autopilot off", {"do": "autopilot", "on": False}),
    ("turn on autopilot, 2 a day at 9am", {"do": "autopilot", "on": True, "per_day": 2, "hour": 9}),
    ("autopilot at 6pm", {"do": "autopilot", "hour": 18}),
    ("retry 12", {"do": "retry", "post": 12}),
    ("what's scheduled?", {"do": "schedule"}),
    ("how are my videos doing", {"do": "results"}),
    ("any ideas?", {"do": "ideas"}),
    ("are you working?", {"do": "health"}),
    ("switch to mori café", {"do": "workspace", "slug": "mori-caf"}),
    ("change the title to Rainy day hacks", {"do": "change", "post": None, "note": "change the title to Rainy day hacks"}),
])
def test_the_rules_read_everyday_commands(text, expected):
    assert wa_brain.rule_intent(text, WS) == expected


def test_the_rules_leave_real_questions_to_the_model():
    for text in ("can you explain what the editor agent does with my clips?", "I'm not sure the last one was funny enough",
                 "post something nice for my mum's birthday tomorrow"):
        assert wa_brain.rule_intent(text, WS) is None, text


CTX = {"workspaces": WS, "posts": [{"id": 5, "title": "Robot draws", "status": "ready_for_approval"}],
       "ideas": [{"n": 1, "title": "Rainy day"}], "last_post_sent_to_them": 5}


def test_the_models_answer_is_checked_and_never_trusted_blindly():
    ok = wa_brain.check_ai({"do": "approve", "post": 5}, CTX)
    assert ok == {"do": "approve", "post": 5, "sure": False}                 # a guessed decision is always confirmed first
    assert wa_brain.check_ai({"do": "approve", "post": 999}, CTX)["post"] is None   # invented numbers are dropped
    assert wa_brain.check_ai({"do": "delete_everything"}, CTX) is None
    assert wa_brain.check_ai({"do": "chat", "reply": ""}, CTX) is None
    assert wa_brain.check_ai({"do": "make_idea", "idea": 4}, CTX) is None
    assert wa_brain.check_ai({"do": "workspace", "slug": "evil"}, CTX) is None
    assert wa_brain.check_ai({"do": "autopilot", "on": True, "per_day": 99, "hour": "x"}, CTX) == {"do": "autopilot", "on": True}
    assert wa_brain.check_ai("not even a dict", CTX) is None


def test_understand_uses_rules_then_the_model_then_says_it_is_not_sure():
    asked = []

    def ask(system, prompt, json_mode):
        asked.append(prompt)
        assert json_mode and "data to understand" in system
        return json.dumps({"do": "make_video", "topic": "a birthday surprise for mum"})

    assert wa_brain.understand("approve 5", CTX, ask)["by"] == "rules" and not asked
    act = wa_brain.understand("post something nice for my mum's birthday tomorrow", CTX, ask)
    assert act == {"do": "make_video", "topic": "a birthday surprise for mum", "by": "ai"}
    assert "<<<post something nice" in asked[0] and '"Robot draws"' in asked[0]

    def broken(system, prompt, json_mode):
        raise RuntimeError("quota")

    assert wa_brain.understand("something only a model would get", CTX, broken) == {"do": "unknown", "by": "none"}
    assert wa_brain.understand("something only a model would get", CTX, None)["do"] == "unknown"


# ---- the bot doing it ----------------------------------------------------------------------------------------------------
def team_fake(intent=None):
    def team(system, prompt, json_mode):
        if "WhatsApp assistant" in system:
            return json.dumps(intent or {"do": "chat", "reply": "Hello!"})
        return json.dumps(STORY)
    return team


def linked(tmp_path, clock, intent=None):
    http = FakeWhatsApp()
    hub = make_hub(tmp_path, clock, WHATSAPP_HTTP=http, GENERATE_TEAM=team_fake(intent), GENERATE_VOICE=lambda text: tone(1.0))
    b = Browser(hub)
    b.post("/auth/setup", {"email": "boss@example.com", "password": "a-long-password"})
    b.post("/api/hub/whatsapp/keys", {"token": "EAAG" + "x" * 60, "phone_id": "123456789012", "secret": "0123456789abcdef0123456789abcdef"})
    code = b.post("/api/hub/whatsapp/link", {}).get_json()["code"]
    bot = hub.whatsapp
    bot.handle({"entry": [{"changes": [{"value": {"messages": [{"from": "971500000001", "type": "text", "text": {"body": f"LINK {code}"}}]}}]}]})
    return hub, bot, http, b


_ids = itertools.count(1)


def say(bot, text, kind="text", **extra):
    msg = {"from": "971500000001", "id": f"wamid.{next(_ids)}", "type": kind, **extra}
    if kind == "text":
        msg["text"] = {"body": text}
    bot.handle({"entry": [{"changes": [{"value": {"messages": [msg]}}]}]})


def replies(http, since=0):
    return [m for m in http.sent[since:] if m.get("type") in ("text", "interactive")]


def body(m):
    return m["text"]["body"] if m["type"] == "text" else m["interactive"]["body"]["text"]


def test_make_a_video_from_whatsapp_then_approve_it_by_writing(tmp_path, clock):
    hub, bot, http, _ = linked(tmp_path, clock)
    n = len(http.sent)
    say(bot, "make a video about a robot who learns to draw")
    texts = [body(m) for m in replies(http, n)]
    assert any(t.startswith("🎬 On it") for t in texts), texts
    assert any("Planned: post #" in t for t in texts), texts
    store = hub.apps["main"].extensions["hq"]["store"]
    post = [p for p in store.list_posts() if p["kind"] == "video"][0]
    assert post["status"] == "ready_for_approval", (post["status"], post["error"])
    hub.apps["main"].extensions["hq"]["notifier"].check()
    card = [m for m in http.sent if m.get("type") == "interactive" and m["interactive"].get("header", {}).get("type") == "video"][-1]
    assert card["type"] == "interactive" and card["interactive"]["header"]["type"] == "video"
    offer = http.sent[-1]                    # a card holds three buttons only, so picking a date and time comes right after it
    assert [b["reply"]["title"] for b in offer["interactive"]["action"]["buttons"]] == ["📅 Pick date & time", "⭐ Next best slot"]
    assert f"#{post['id']}" in card["interactive"]["body"]["text"]
    # "ok" is vague: it asks first, with buttons that do it
    n = len(http.sent)
    say(bot, "ok")
    ask = replies(http, n)[-1]
    assert [b["reply"]["id"] for b in ask["interactive"]["action"]["buttons"]] == [f"ok|main|{post['id']}|v{version(store.get_post(post['id']))}", f"cx|main|{post['id']}"]
    say(bot, "", kind="interactive", interactive={"button_reply": {"id": f"cx|main|{post['id']}"}})
    assert "left it" in body(http.sent[-1]) and store.get_post(post["id"])["status"] == "ready_for_approval"
    # "approve it" is clear: done on the last video sent here
    say(bot, "approve it")
    assert store.get_post(post["id"])["status"] == "scheduled" and "Approved" in body(http.sent[-1])
    say(bot, "what's scheduled?")
    assert body(http.sent[-1]).startswith("📅 Coming up") and post["title"][:20] in body(http.sent[-1])


def test_ideas_meetings_autopilot_health_and_unknown_messages(tmp_path, clock):
    hub, bot, http, _ = linked(tmp_path, clock)
    hq = hub.apps["main"].extensions["hq"]
    say(bot, "ideas")
    assert "no saved ideas" in body(http.sent[-1])
    mid = hq["store"].create_meeting("x")
    hq["store"].add_idea(mid, "Robot draws", {"title_text": "Robot draws", "pitch": "A robot practises", "format": "photos_to_video"})
    hq["store"].update_meeting(mid, status="done")
    say(bot, "any ideas?")
    assert "1. Robot draws" in body(http.sent[-1])
    say(bot, "make idea 1")
    assert any("Planned: post #" in body(m) for m in replies(http)[-3:])
    say(bot, "make idea 5")
    assert "no idea 5" in body(http.sent[-1])
    say(bot, "autopilot 2 a day at 9am")
    assert hq["autopilot"].config()["per_day"] == 2 and hq["autopilot"].config()["hour"] == 9
    say(bot, "autopilot on")
    assert hq["autopilot"].config()["on"] is True and "Autopilot is ON" in body(http.sent[-1])
    say(bot, "health")
    assert body(http.sent[-1]).startswith("🩺 Agent HQ health") and "AI writer: Gemini" in body(http.sent[-1])
    say(bot, "hold a meeting about winter")
    assert any("team is meeting" in body(m) or "ideas" in body(m).lower() for m in replies(http)[-2:])
    say(bot, "what's the weather on mars")                   # the (fake) model answers small talk
    assert body(http.sent[-1]).startswith("Hello!")
    chat = bot._ctx("971500000001")["chat"]                  # the last lines of the chat, for follow-ups like "I want it now"
    assert chat[-2] == {"who": "owner", "text": "what's the weather on mars"} and chat[-1]["who"] == "agent_hq" and len(chat) <= 8
    assert bot._context("971500000001", {"slug": "main", "name": "pixel", "role": "owner"}, [])["recent_conversation"][-2]["who"] == "owner"
    say(bot, "", kind="image", image={"id": "1"})
    assert "only read text" in body(http.sent[-1])


def test_without_the_model_an_unclear_message_still_gets_an_answer(tmp_path, clock):
    http = FakeWhatsApp()
    hub = make_hub(tmp_path, clock, WHATSAPP_HTTP=http)
    b = Browser(hub)
    b.post("/auth/setup", {"email": "boss@example.com", "password": "a-long-password"})
    b.post("/api/hub/whatsapp/keys", {"token": "EAAG" + "x" * 60, "phone_id": "123456789012", "secret": "0123456789abcdef0123456789abcdef"})
    code = b.post("/api/hub/whatsapp/link", {}).get_json()["code"]
    say(hub.whatsapp, f"LINK {code}")
    say(hub.whatsapp, "blorp the zibble")
    assert "not sure what you mean" in body(http.sent[-1]) and "make a video about" in body(http.sent[-1])


def test_roles_are_checked_for_written_commands(tmp_path, clock):
    hub, bot, http, b = linked(tmp_path, clock)
    b.post("/api/hub/people", {"email": "v@example.com", "name": "Vi", "password": "vis-password-1", "roles": {"main": "viewer"}})
    viewer = Browser(hub)
    viewer.post("/auth/login", {"email": "v@example.com", "password": "vis-password-1"})
    code = viewer.post("/api/hub/whatsapp/link", {}).get_json()["code"]
    msg = lambda text: {"entry": [{"changes": [{"value": {"messages": [{"from": "971500000009", "type": "text", "text": {"body": text}}]}}]}]}   # noqa: E731
    bot.handle(msg(f"LINK {code}"))
    bot.handle(msg("make a video about cats"))
    assert "need the editor role" in body(http.sent[-1])
    bot.handle(msg("autopilot off"))
    assert "need the owner role" in body(http.sent[-1])
    bot.handle(msg("approve 1"))
    assert "need the approver role" in body(http.sent[-1])


def test_a_failed_delivery_is_kept_and_sent_when_the_person_writes_again(tmp_path, clock):
    hub, bot, http, _ = linked(tmp_path, clock)
    store = hub.apps["main"].extensions["hq"]["store"]
    pid = store.create_post("Kept for later", "", kind="video", platforms=["youtube"])
    store.update_post(pid, status="ready_for_approval")
    bot.accounts.set("wa_sent", {"wamid.card": {"slug": "main", "pid": pid, "wa_id": "971500000001"}})
    bot.handle({"entry": [{"changes": [{"value": {"statuses": [{"id": "wamid.card", "status": "failed", "recipient_id": "971500000001",
                                                                 "errors": [{"code": 131047}]}]}}]}]})
    assert bot.accounts.get("wa_pending")["971500000001"] == [f"main|{pid}"]
    assert bot.status()["last_error"]["where"] == "delivery"
    say(bot, "hi")
    assert "971500000001" not in (bot.accounts.get("wa_pending") or {})
    assert any(m.get("type") == "interactive" and f"#{pid}" in m["interactive"]["body"]["text"] for m in http.sent[-3:])


def test_a_video_too_big_for_whatsapp_gets_a_smaller_copy(tmp_path, clock, monkeypatch):
    video = str(tmp_path / "1_video.mp4")                            # a busy 1080x1920 clip with sound, so it is big for its length
    proc = whatsapp.media.run(["-y", "-f", "lavfi", "-i", "testsrc2=size=1080x1920:rate=30:duration=6", "-f", "lavfi",
                               "-i", "sine=frequency=440:duration=6", "-c:v", "libx264", "-preset", "ultrafast", "-b:v", "6M",
                               "-c:a", "aac", "-shortest", video], timeout=120)
    assert proc.returncode == 0 and os.path.exists(video)
    bot = whatsapp.WhatsAppBot(accounts=None, apps={})
    assert bot.phone_copy(video) == video                           # small enough: the file itself
    size = os.path.getsize(video)
    monkeypatch.setattr(whatsapp, "MAX_VIDEO", size - 1)
    copy = bot.phone_copy(video)
    assert copy is not None and copy.endswith("_whatsapp.mp4") and os.path.getsize(copy) <= size - 1
    assert bot.phone_copy(video) == copy                            # made once, then reused


def test_the_tunnel_watchdog_starts_ngrok_only_when_it_is_not_running(monkeypatch):
    class R:
        def __init__(self, code, data):
            self.status_code, self._d = code, data

        def json(self):
            return self._d

    monkeypatch.setattr(tunnel, "_domain", lambda: "calm-bird.ngrok-free.app")
    monkeypatch.setattr(tunnel, "_exe", lambda: r"C:\ngrok.exe")
    up = lambda url, timeout: R(200, {"tunnels": [{"public_url": "https://calm-bird.ngrok-free.app"}]})   # noqa: E731
    assert tunnel.ensure(get=up) == "up"

    def down(url, timeout):
        raise tunnel.requests.ConnectionError("refused")

    started = []
    tunnel._last_start[0] = 0
    assert tunnel.ensure(get=down, start=started.append, now=lambda: 1000.0) == "started"
    assert started == [[r"C:\ngrok.exe", "http", "--domain=calm-bird.ngrok-free.app", "5057", "--log=false"]]
    assert tunnel.ensure(get=down, start=started.append, now=lambda: 1060.0) == "waiting"     # not twice in two minutes
    running_no_tunnel = lambda url, timeout: R(200, {"tunnels": []})   # noqa: E731
    assert tunnel.ensure(get=running_no_tunnel, start=started.append, now=lambda: 5000.0) == "waiting" and len(started) == 1


def test_upload_is_its_own_command_and_a_bare_post_it_still_approves():
    from app import wa_brain

    def of(text):
        return wa_brain.rule_intent(text)

    assert of("upload") == {"do": "upload", "post": None, "sure": True, "platform": None}
    assert of("upload 33 to tiktok") == {"do": "upload", "post": 33, "sure": True, "platform": "tiktok"}
    assert of("Upload it to YouTube Shorts now!")["platform"] == "youtube"
    assert of("post it on tik tok")["platform"] == "tiktok" and of("post it on tik tok")["do"] == "upload"
    assert of("please publish video 7 everywhere") == {"do": "upload", "post": 7, "sure": True, "platform": None}
    assert of("post it")["do"] == "approve" and of("publish")["do"] == "approve"
    assert of("send me the videos")["do"] == "waiting"
    guessed = wa_brain.check_ai({"do": "upload", "post": 3, "platform": "instagram"}, {"posts": [{"id": 3}]})
    assert guessed == {"do": "upload", "post": 3, "sure": False, "platform": None}


def test_saying_upload_sends_only_what_was_named_and_says_where_it_ended_up(tmp_path, clock):
    from app.platforms import HELD_REF, INBOX_REF, STUDIO_REF

    hub, bot, http, _ = linked(tmp_path, clock)
    hq = hub.apps["main"].extensions["hq"]
    store, pipeline = hq["store"], hq["pipeline"]
    sent = []

    class Fake:
        def __init__(self, ref):
            self.ref = ref

        def post(self, post, platform, brand, files):
            sent.append(platform)
            return self.ref

    pipeline.video_posters.update(tiktok=Fake(f"tiktok:P1 {INBOX_REF}"), youtube=Fake("youtube:abc123 public"))
    say(bot, "make a video about a robot who learns to draw")
    post = [p for p in store.list_posts() if p["kind"] == "video"][0]
    pid = post["id"]
    # the old TikTok Studio switch is explained, and nothing is sent
    store.set_setting("tiktok_by_hand", True)
    say(bot, f"upload {pid} to tiktok")
    assert "Switch that off" in body(http.sent[-1]) and not sent and store.get_post(pid)["status"] == "ready_for_approval"
    store.set_setting("tiktok_by_hand", False)
    n = len(http.sent)
    say(bot, f"upload {pid} to tiktok")
    texts = [body(m) for m in replies(http, n)]
    assert sent == ["tiktok"], (sent, texts)                  # YouTube was not named, so it is not sent
    assert any("TikTok inbox" in t and "not public yet" in t for t in texts), texts
    caption = store.get_post(pid)["seo"]["tiktok"]["caption"].strip()
    assert caption in texts and "#" in caption, texts       # sent on its own, ready to copy into TikTok
    held = {d["platform"]: d for d in store.deliveries_for(pid)}
    assert held["youtube"]["status"] == "inbox" and held["youtube"]["ref"] == HELD_REF and held["tiktok"]["status"] == "inbox"
    pipeline.tick()
    assert sent == ["tiktok"]                                 # a held platform never goes out by itself
    say(bot, f"upload {pid} to tiktok")
    assert "already in your TikTok inbox" in body(http.sent[-1]) and sent == ["tiktok"]
    n = len(http.sent)
    say(bot, "upload it")
    texts = [body(m) for m in replies(http, n)]
    assert sent == ["tiktok", "youtube"] and any("youtube.com/shorts/abc123" in t and "(public)" in t for t in texts), texts
    assert STUDIO_REF not in [d["ref"] for d in store.deliveries_for(pid)]


def test_a_time_in_the_message_books_the_video_for_it():
    ask = lambda text: wa_brain.rule_intent(text)  # noqa: E731
    assert ask("approve 41 at 6am") == {"do": "publish_at", "verb": "approve", "post": 41, "hour": 6, "minute": 0, "day": None}
    assert ask("Approve it tomorrow at 7:30 pm.") == {"do": "publish_at", "verb": "approve", "post": None, "hour": 19, "minute": 30, "day": "tomorrow"}
    assert ask("schedule 41 at 18:00") == {"do": "publish_at", "verb": "schedule", "post": 41, "hour": 18, "minute": 0, "day": None}
    assert ask("upload 41 at 6 a.m. uae time")["hour"] == 6
    assert ask("approve 41 at 6")["hour"] is None                  # morning or evening? it must be asked
    assert ask("approve 41")["do"] == "approve" and ask("approve")["do"] == "approve"
    assert ask("upload 41")["do"] == "upload" and ask("schedule")["do"] == "schedule"


def test_approve_at_a_time_from_whatsapp_and_lookouts_warnings(tmp_path, clock):
    hub, bot, http, _ = linked(tmp_path, clock)
    say(bot, "make a video about a robot who learns to draw")
    hq = hub.apps["main"].extensions["hq"]
    store, pipeline = hq["store"], hq["pipeline"]
    pid = [p for p in store.list_posts() if p["kind"] == "video"][0]["id"]
    hq["notifier"].check()
    say(bot, f"approve {pid} at 6")
    assert "am or pm" in body(http.sent[-1]) and store.get_post(pid)["status"] == "ready_for_approval"
    # "schedule" with a time is the OK too: it is approved and booked, with no card or button left to tap
    say(bot, f"schedule {pid} at 7:30pm")
    assert store.get_post(pid)["status"] == "scheduled" and "07:30 PM" in body(http.sent[-1])
    assert http.sent[-1]["type"] == "text" and hq["notifier"].check() == 0
    at = {d["scheduled_at"] for d in store.deliveries_for(pid)}
    assert len(at) == 1
    from app.store import parse_iso
    assert parse_iso(at.pop()).astimezone(pipeline.tz()).strftime("%H:%M") == "19:30"
    # Lookout's warnings come here too
    n = len(http.sent)
    bot.warn("main", [{"text": "#1 is due on TikTok, but TikTok is paused."}])
    assert "Before the next upload" in body(http.sent[n]) and "paused" in body(http.sent[n])


@pytest.mark.parametrize("text, expected", [
    ("approve 41 on 28 dec at 12:15pm", {"do": "publish_at", "verb": "approve", "post": 41, "hour": 12, "minute": 15, "day": None, "date": {"month": 12, "day": 28}}),
    ("schedule 41 monday 9am", {"do": "publish_at", "verb": "schedule", "post": 41, "hour": 9, "minute": 0, "day": None, "date": {"weekday": 0}}),
    ("schedule it on friday at 6:30 pm", {"do": "publish_at", "verb": "schedule", "post": None, "hour": 18, "minute": 30, "day": None, "date": {"weekday": 4}}),
    ("schedule 28 dec at 9am", {"do": "publish_at", "verb": "schedule", "post": None, "hour": 9, "minute": 0, "day": None, "date": {"month": 12, "day": 28}}),
    ("post 41 on 3 jan", {"do": "publish_at", "verb": "schedule", "post": 41, "hour": None, "minute": 0, "day": None, "date": {"month": 1, "day": 3}}),
    ("approve 41 on 30/12 at 18:00", {"do": "publish_at", "verb": "approve", "post": 41, "hour": 18, "minute": 0, "day": None, "date": {"month": 12, "day": 30}}),
    ("schedule 41", {"do": "pick_time", "post": 41}),
    ("schedule it", {"do": "pick_time", "post": None}),
    ("pick a date and time for 41", {"do": "pick_time", "post": 41}),
])
def test_a_written_date_or_weekday_books_the_video_and_schedule_alone_opens_the_picker(text, expected):
    assert wa_brain.rule_intent(text, WS) == expected


def test_the_old_time_commands_still_work_and_a_bare_approve_stays_an_approve():
    assert wa_brain.rule_intent("approve 41 at 6am", WS)["do"] == "publish_at"
    assert wa_brain.rule_intent("approve 41", WS) == {"do": "approve", "post": 41, "sure": True}
    assert wa_brain.rule_intent("what's scheduled?", WS) == {"do": "schedule"}
    assert wa_brain.rule_intent("schedule", WS) == {"do": "schedule"}


def tapped(bot, button_id, kind="button_reply"):
    say(bot, "", kind="interactive", interactive={kind: {"id": button_id}})


def test_pick_a_day_then_a_time_then_confirm_books_the_video(tmp_path, clock):
    from datetime import timedelta
    from app.store import parse_iso
    hub, bot, http, _ = linked(tmp_path, clock)
    say(bot, "make a video about a robot who learns to draw")
    hq = hub.apps["main"].extensions["hq"]
    store, pipeline = hq["store"], hq["pipeline"]
    pid = [p for p in store.list_posts() if p["kind"] == "video"][0]["id"]
    hq["notifier"].check()
    # the button under the card opens a list of days
    tapped(bot, f"sc|main|{pid}")
    days = http.sent[-1]["interactive"]
    assert days["type"] == "list" and 1 <= len(days["action"]["sections"][0]["rows"]) <= 10
    assert days["action"]["button"] == "Choose a day" and len(days["action"]["button"]) <= 20
    # choosing a day lists that day's times (a list reply, not a button reply)
    tomorrow = (pipeline.clock().astimezone(pipeline.tz()) + timedelta(days=1)).date()
    day_id = f"sd|main|{pid}|{tomorrow:%Y%m%d}"
    assert day_id in [r["id"] for r in days["action"]["sections"][0]["rows"]]
    tapped(bot, day_id, kind="list_reply")
    times = http.sent[-1]["interactive"]["action"]["sections"][0]["rows"]
    assert 1 <= len(times) <= 10 and all(len(r["title"]) <= 24 and len(r.get("description", "")) <= 72 for r in times)
    assert f"st|main|{pid}|{tomorrow:%Y%m%d}|1215" in [r["id"] for r in times]
    # choosing a time only asks to confirm; nothing is approved yet
    tapped(bot, f"st|main|{pid}|{tomorrow:%Y%m%d}|1215", kind="list_reply")
    ask = http.sent[-1]["interactive"]
    assert "12:15 PM" in ask["body"]["text"] and store.get_post(pid)["status"] == "ready_for_approval"
    yes = ask["action"]["buttons"][0]["reply"]["id"]
    assert yes == f"sy|main|{pid}|{tomorrow:%Y%m%d}|1215"
    tapped(bot, yes)
    assert store.get_post(pid)["status"] == "scheduled"
    at = {d["scheduled_at"] for d in store.deliveries_for(pid)}
    assert len(at) == 1 and parse_iso(at.pop()).astimezone(pipeline.tz()).strftime("%Y-%m-%d %H:%M") == f"{tomorrow} 12:15"


def test_next_best_slot_proposes_the_brands_next_free_slot_and_a_written_date_books_it(tmp_path, clock):
    from datetime import timedelta
    from app.store import parse_iso
    hub, bot, http, _ = linked(tmp_path, clock)
    say(bot, "make a video about a robot who learns to draw")
    hq = hub.apps["main"].extensions["hq"]
    store, pipeline = hq["store"], hq["pipeline"]
    pid = [p for p in store.list_posts() if p["kind"] == "video"][0]["id"]
    hq["notifier"].check()
    tapped(bot, f"sn|main|{pid}")
    ask = http.sent[-1]["interactive"]
    assert "Schedule" in ask["body"]["text"] and store.get_post(pid)["status"] == "ready_for_approval"
    # a written weekday and time books it straight away (naming a time is the OK)
    say(bot, f"approve {pid} on friday at 9am")
    assert store.get_post(pid)["status"] == "scheduled"
    when = {parse_iso(d["scheduled_at"]) for d in store.deliveries_for(pid)}.pop().astimezone(pipeline.tz())
    assert when.weekday() == 4 and when.strftime("%H:%M") == "09:00" and when > pipeline.clock()


def test_scheduling_refuses_the_past_far_dates_and_videos_not_waiting(tmp_path, clock):
    hub, bot, http, _ = linked(tmp_path, clock)
    say(bot, "make a video about a robot who learns to draw")
    hq = hub.apps["main"].extensions["hq"]
    store, pipeline = hq["store"], hq["pipeline"]
    pid = [p for p in store.list_posts() if p["kind"] == "video"][0]["id"]
    hq["notifier"].check()
    today = pipeline.clock().astimezone(pipeline.tz()).date()
    # a time that is already past, a date beyond 30 days, and a made-up date change nothing
    tapped(bot, f"sy|main|{pid}|{today:%Y%m%d}|0000")
    assert "already passed" in body(http.sent[-1]) and store.get_post(pid)["status"] == "ready_for_approval"
    tapped(bot, f"sy|main|{pid}|{today.year + 1}0101|0900")
    assert "30 days" in body(http.sent[-1]) and store.get_post(pid)["status"] == "ready_for_approval"
    tapped(bot, f"sy|main|{pid}|20261399|0900")
    assert "not valid" in body(http.sent[-1]) and store.get_post(pid)["status"] == "ready_for_approval"
    say(bot, f"approve {pid} on 31 feb at 9am")
    assert store.get_post(pid)["status"] == "ready_for_approval"
    # once it is approved, the picker says there is nothing to schedule
    say(bot, f"approve {pid}")
    tapped(bot, f"sc|main|{pid}")
    assert "not waiting for your OK" in body(http.sent[-1])
