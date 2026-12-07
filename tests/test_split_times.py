"""One video, two times: YouTube at once and TikTok later, asked for on WhatsApp."""
import io
import json
from datetime import timedelta

from app import wa_brain
from tests.conftest import HDR
from tests.test_hub import Browser, FakeWhatsApp, make_hub, photos


def test_the_words_are_understood_without_the_ai():
    for said in ("post it on youtube right now and in tiktok later at 10pm", "46 youtube now, tiktok at 10pm",
                 "approve 46 youtube now tiktok at 10 pm"):
        act = wa_brain.rule_intent(said)
        assert act["do"] == "split" and act["hour"] == 22 and act["minute"] == 0, said
    assert wa_brain.rule_intent("youtube now tiktok tomorrow at 6:30am") == {
        "do": "split", "verb": "split", "post": None, "hour": 6, "minute": 30, "day": "tomorrow"}
    assert wa_brain.rule_intent("youtube now tiktok at 10")["hour"] is None           # morning or evening: it is asked
    assert wa_brain.rule_intent("upload 46 to youtube")["do"] == "upload"
    assert wa_brain.rule_intent("approve 46 at 10pm")["do"] == "publish_at"


def test_youtube_now_and_tiktok_later_by_message_and_by_button(tmp_path, clock):
    http = FakeWhatsApp()
    hub = make_hub(tmp_path, clock, WHATSAPP_HTTP=http)
    b = Browser(hub)
    b.post("/auth/setup", {"email": "boss@example.com", "password": "a-long-password"})
    b.post("/api/hub/whatsapp/keys", {"token": "EAAG" + "x" * 60, "phone_id": "123456789012", "secret": "0123456789abcdef" * 2})
    code = b.post("/api/hub/whatsapp/link", {}).get_json()["code"]
    bot = hub.whatsapp
    msg = lambda **m: {"entry": [{"changes": [{"value": {"messages": [{"from": "971500000001", **m}]}}]}]}   # noqa: E731
    say = lambda text: bot.handle(msg(type="text", text={"body": text}))                                       # noqa: E731
    say(f"link {code}")
    hq = hub.apps["main"].extensions["hq"]
    store, pipeline = hq["store"], hq["pipeline"]

    def video():
        r = b.post("/api/montages", headers=HDR, data={"title": "Robot draws", "brief": "x", "platforms": ["youtube", "tiktok"], "sound": "beat",
                   "texts": "One\nTwo", "photos": [(io.BytesIO(p), f"p{i}.png") for i, p in enumerate(photos(2))]},
                   content_type="multipart/form-data")
        return r.get_json()["id"]

    def where(pid):
        return {d["platform"]: d for d in store.deliveries_for(pid)}

    # one message approves it with two times
    first = video()
    at = (clock.now.astimezone(pipeline.tz()) + timedelta(hours=3)).replace(minute=0)
    say(f"{first} youtube now, tiktok at {at.strftime('%I%p').lstrip('0').lower()}")
    pipeline.tick()
    assert where(first)["youtube"]["status"] == "posted" and where(first)["tiktok"]["status"] == "scheduled"
    assert where(first)["tiktok"]["scheduled_at"] > where(first)["youtube"]["scheduled_at"]
    assert any("YouTube is uploading now" in json.dumps(s) for s in http.sent)

    # approving with one time offers YouTube now as a button, which leaves TikTok waiting
    second = video()
    say(f"approve {second} at {at.strftime('%I%p').lstrip('0').lower()}")
    offer = http.sent[-1]["interactive"]["action"]["buttons"]
    assert [x["reply"]["title"] for x in offer] == ["YouTube now", "Keep both"]
    bot.handle(msg(type="interactive", interactive={"button_reply": {"id": offer[0]["reply"]["id"]}}))
    pipeline.tick()
    assert where(second)["youtube"]["status"] == "posted" and where(second)["tiktok"]["status"] == "scheduled"
