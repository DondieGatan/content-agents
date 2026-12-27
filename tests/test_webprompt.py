"""The dashboard's prompt box: the same engine as WhatsApp, with guardrails (roles, confirmation, host-only admin work, limits, secrets, audit)."""
import pytest
from werkzeug.test import Client

from app import webprompt
from tests.test_hub import Browser
from tests.test_whatsapp_brain import linked, say


def ask(browser, text, after=0):
    r = browser.post("/api/hub/ask", {"text": text, "after": after})
    assert r.status_code == 200, r.get_data(as_text=True)
    return r.get_json()["messages"]


def tap(browser, button_id):
    r = browser.post("/api/hub/ask/tap", {"id": button_id, "after": 0})
    assert r.status_code == 200
    return r.get_json()["messages"]


def texts(messages):
    return [m["text"] for m in messages if m["who"] == "bot"]


def video(bot):
    say(bot, "make a video about a robot who learns to draw")
    hq = bot.apps["main"].extensions["hq"]
    post = [p for p in hq["store"].list_posts() if p["kind"] == "video"][0]
    return post["id"], hq


def test_it_answers_in_the_browser_like_whatsapp_and_sends_nothing_to_meta(tmp_path, clock):
    hub, bot, http, b = linked(tmp_path, clock)
    before = len(http.sent)
    messages = ask(b, "what's scheduled?")
    assert messages[0]["who"] == "you" and messages[0]["text"] == "what's scheduled?"
    assert any("Nothing is scheduled" in t for t in texts(messages))
    assert len(http.sent) == before                                          # the reply stayed in the inbox
    assert b.post("/api/hub/ask", {"text": "hi"}, headers={"X-Requested-With": "agent-hq"}).status_code == 200
    assert Browser(hub).post("/api/hub/ask", {"text": "hi"}).status_code == 401      # not signed in


def test_nothing_is_approved_on_a_typed_sentence_alone(tmp_path, clock):
    hub, bot, http, b = linked(tmp_path, clock)
    pid, hq = video(bot)
    store = hq["store"]
    messages = ask(b, f"approve {pid}")
    card = [m for m in messages if m.get("buttons")][-1]
    assert [x["id"] for x in card["buttons"]] == ["wp|yes", "wp|no"] and f"APPROVE #{pid}" in card["text"]
    assert store.get_post(pid)["status"] == "ready_for_approval"
    tap(b, "wp|no")
    assert store.get_post(pid)["status"] == "ready_for_approval"
    ask(b, f"approve {pid}")
    out = tap(b, "wp|yes")
    assert store.get_post(pid)["status"] == "scheduled" and any("Approved" in t for t in texts(out))
    assert any(e["actor"] == "boss@example.com" and "Dashboard prompt" in e["message"] for e in store.audit())
    again = tap(b, "wp|yes")                                                 # the Yes works once
    assert any("expired" in t for t in texts(again[-2:]))


def test_the_yes_expires_after_five_minutes(tmp_path, clock):
    hub, bot, http, b = linked(tmp_path, clock)
    pid, hq = video(bot)
    now = [1_000_000.0]
    hub.webprompt.clock = lambda: now[0]
    ask(b, f"approve {pid}")
    now[0] += 301
    out = tap(b, "wp|yes")
    assert "expired" in texts(out)[-1] and hq["store"].get_post(pid)["status"] == "ready_for_approval"


def test_the_signed_in_persons_own_role_decides_not_how_they_phrase_it(tmp_path, clock):
    hub, bot, http, admin = linked(tmp_path, clock)
    pid, hq = video(bot)
    admin.post("/api/hub/people", {"email": "view@example.com", "name": "V", "password": "viewer-long-password", "roles": {"main": "viewer"}})
    viewer = Browser(hub)
    viewer.post("/auth/login", {"email": "view@example.com", "password": "viewer-long-password"})
    ask(viewer, f"approve {pid}")
    out = tap(viewer, "wp|yes")
    assert any("approver role" in t for t in texts(out)) and hq["store"].get_post(pid)["status"] == "ready_for_approval"
    out = ask(viewer, f"schedule {pid} on friday at 9am")
    tap(viewer, "wp|yes")
    assert hq["store"].get_post(pid)["status"] == "ready_for_approval"


def test_admin_only_and_long_work_stays_on_the_host_computer(tmp_path, clock):
    hub, bot, http, admin = linked(tmp_path, clock)
    me = hub.accounts.users()[0]
    wp = hub.webprompt
    for text in ("story: Jay finds a door", "claude add a dark mode", "autoschedule on"):
        wp.say(me, text, local=False)
        last = texts(wp.inbox(me["id"]))[-1]
        assert "only available on the computer that runs Agent HQ" in last or "only on the computer" in last, (text, last)
    assert bot.story_desk.jobs() == [] and bot.auto.config("main")["on"] is False
    # a person who is not the admin cannot, even at the host computer
    admin.post("/api/hub/people", {"email": "ed@example.com", "name": "E", "password": "editor-long-password", "roles": {"main": "owner"}})
    ed = next(u for u in hub.accounts.users() if u["email"] == "ed@example.com")
    wp.say(ed, "autoschedule on", local=True)
    assert texts(wp.inbox(ed["id"]))[-1] == "Only the admin can do that."
    assert bot.auto.config("main")["on"] is False


def test_the_same_refusal_holds_through_the_public_address(tmp_path, clock, monkeypatch):
    monkeypatch.delenv("REMOTE_ACCESS", raising=False)
    from tests.test_hub import make_hub
    hub = make_hub(tmp_path, clock, APP_URL="https://calm-bird.ngrok-free.app", REMOTE_ACCESS=True)
    Browser(hub).post("/auth/setup", {"email": "boss@example.com", "password": "a-long-password"})
    headers = {"Host": "calm-bird.ngrok-free.app", "X-Forwarded-For": "8.8.8.8", "X-Forwarded-Proto": "https", "X-Requested-With": "agent-hq"}
    c = Client(hub)
    c.post("/auth/login", json={"email": "boss@example.com", "password": "a-long-password"}, environ_base={"REMOTE_ADDR": "127.0.0.1"}, headers=headers)
    r = c.post("/api/hub/ask", json={"text": "story: Jay finds a door"}, environ_base={"REMOTE_ADDR": "127.0.0.1"}, headers=headers)
    assert r.status_code == 200 and any("only available on the computer" in m["text"] for m in r.get_json()["messages"] if m["who"] == "bot")


def test_secrets_are_refused_and_never_kept(tmp_path, clock):
    hub, bot, http, b = linked(tmp_path, clock)
    for text in ("my password is hunter2hunter2", "here is the key sk-abcdefghijklmnopqrstuvwx", "token: EAAGabcdefghijklmnopqrstuvwxyz0123",
                 "a" * 12 + "B" * 30):
        out = ask(b, text)
        assert any("🔒" in t for t in texts(out)), text
    stored = str(hub.accounts.get("web_inbox", {}))
    assert "hunter2" not in stored and "sk-abc" not in stored and "EAAGabc" not in stored
    assert webprompt.looks_secret("approve 14 at 6pm") is False and webprompt.looks_secret("make a video about 3 sleep tricks") is False


def test_limits_on_length_rate_and_daily_video_requests(tmp_path, clock):
    hub, bot, http, b = linked(tmp_path, clock)
    assert "too long" in texts(ask(b, "x " * 600))[-1]
    for _ in range(webprompt.PROMPTS_PER_WINDOW):
        hub.webprompt.throttle.fail(hub.webprompt.chat_id(hub.accounts.users()[0]["id"]))
    assert "a lot of requests" in texts(ask(b, "hi"))[-1]
    hub2, bot2, http2, b2 = linked(tmp_path / "two", clock)
    me = hub2.accounts.users()[0]
    wp = hub2.webprompt
    key = f"{wp.chat_id(me['id'])}|make_video"
    day = __import__("time").strftime("%Y-%m-%d", __import__("time").gmtime(wp.clock()))
    hub2.accounts.set("web_counts", {"day": day, key: webprompt.DAILY["make_video"]})
    assert "limit for today" in texts(ask(b2, "make a video about rainy days"))[-1]
    assert not any(p["kind"] == "video" for p in hub2.apps["main"].extensions["hq"]["store"].list_posts())


def test_the_off_switch_turns_the_whole_box_off(tmp_path, clock, monkeypatch):
    hub, bot, http, b = linked(tmp_path, clock)
    monkeypatch.setenv("WEB_PROMPT", "off")
    assert "switched off" in texts(ask(b, "what's scheduled?"))[-1]
    assert "switched off" in texts(tap(b, "wp|yes"))[-1]
