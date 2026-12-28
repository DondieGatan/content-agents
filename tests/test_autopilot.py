"""Autopilot (the team makes videos by itself), the music shelf (more tracks, the owner's own) and the "needs you" notifications."""
import io
import json
import math
import struct
import wave

import pytest

from app import music
from app.autopilot import MAX_WAITING, check_story, scene_card, story_from_outline
from tests.conftest import HDR
from tests.test_montage import photos, send, tone
from tests.test_video import post_of, state

BRAND = {"name": "pixel", "handle": "@pixel", "call_to_action": "Follow for more!", "banned_phrases": ["free robux link"]}


def wav_bytes(seconds=4.0, freq=330):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(24000)
        w.writeframes(b"".join(struct.pack("<h", int(8000 * math.sin(2 * math.pi * freq * i / 24000))) for i in range(int(24000 * seconds))))
    return buf.getvalue()


def local(app):
    c = app.test_client()
    c.environ_base["REMOTE_ADDR"] = "127.0.0.1"
    return c


STORY = {"title": "The robot who learned to draw", "brief": "A tiny robot practises every day.", "mood": "inspiring", "palette": "ocean",
         "scenes": [{"say": "Meet Bolt, a tiny robot with a big dream.", "show": "Meet Bolt", "icon": "robot"},
                    {"say": "Every morning he tried to draw a circle.", "show": "Every morning", "icon": "clock"},
                    {"say": "Every morning it came out wobbly.", "show": "Wobbly again", "icon": "question"},
                    {"say": "But he never stopped, not once.", "show": "Never stop", "icon": "heart"},
                    {"say": "On day one hundred, it was perfect. Follow for more!", "show": "Day one hundred", "icon": "trophy"}]}


# ---- the music shelf --------------------------------------------------------------------------------------------------------
def test_tracks_are_recognised_by_their_bytes():
    assert music.sniff_audio(wav_bytes(0.1)) == "wav"
    assert music.sniff_audio(b"ID3" + b"\x00" * 20) == "mp3"
    assert music.sniff_audio(b"OggS" + b"\x00" * 20) == "ogg"
    assert music.sniff_audio(b"\x00\x00\x00\x20ftypM4A " + b"\x00" * 8) == "m4a"
    with pytest.raises(music.BadTrack):
        music.sniff_audio(b"<html><script>alert(1)</script></html>")


def test_there_are_more_tracks_and_auto_picks_one_that_fits():
    assert len(music.BUILTIN) >= 9 and all(v[1] in music.MOODS for v in music.BUILTIN.values())
    assert music.guess_mood("Stick man part 4: the boss battle") == "epic"
    assert music.guess_mood("For I know the plans I have for you (Jeremiah 29:11)") == "inspiring"
    assert music.guess_mood("A cozy matcha morning") == "chill"
    assert music.guess_mood("Something else") == "upbeat"
    args, chain = music.bed("lofi", 5.0)
    assert args[:2] == ["-f", "lavfi"] and "{n}" in chain and "lowpass" in chain


def test_the_owner_can_add_preview_use_and_remove_their_own_track(client, app):
    r = client.post("/api/music", headers=HDR, content_type="multipart/form-data",
                    data={"music": (io.BytesIO(wav_bytes()), "../../evil name.wav"), "name": "My <b>song</b>", "mood": "hype"})
    assert r.status_code == 201, r.get_json()
    track = r.get_json()["track"]
    assert track["name"] == "My bsongb" and track["mood"] == "hype" and 3.5 < track["seconds"] < 4.5
    key = f"lib:{track['id']}"
    assert any(t["key"] == key and t["own"] for t in client.get("/api/music").get_json()["tracks"])
    assert client.get(f"/api/music/{key}/sample").status_code == 200
    assert client.get("/api/music/piano/sample").status_code == 200
    assert client.get("/api/music/nope/sample").status_code == 404
    lib = app.extensions["hq"]["music"]
    assert lib.choose("hype") == key and lib.choose("epic") == "cinematic"   # the owner's own track first
    assert app.extensions["hq"]["pipeline"].pick_music("auto", "an insane clutch win") == key
    bad = client.post("/api/music", headers=HDR, content_type="multipart/form-data", data={"music": (io.BytesIO(b"not music at all" * 4), "x.mp3")})
    assert bad.status_code == 400
    # a photos-to-video can use it
    r = send(client, photos(2), sound=key)
    assert r.status_code == 202
    assert post_of(client, r.get_json()["id"])["edit"]["montage"]["sound"] == key
    assert client.post(f"/api/music/{track['id']}/remove", headers=HDR).status_code == 200
    assert lib.path(track["id"]) is None and lib.choose("hype") == "hype"
    assert client.post(f"/api/music/{track['id']}/remove", headers=HDR).status_code == 404


def test_a_new_built_in_track_plays_under_a_montage(client):
    r = send(client, photos(2), sound="piano")
    p = post_of(client, r.get_json()["id"])
    assert p["status"] == "ready_for_approval", p["error"]
    assert p["edit"]["montage"]["sound"] == "piano"


# ---- the story --------------------------------------------------------------------------------------------------------------
def test_a_story_must_pass_the_word_rules():
    good = check_story(STORY, BRAND)
    assert good and len(good["scenes"]) == 5 and good["mood"] == "inspiring" and good["palette"] == "ocean"
    assert check_story({**STORY, "scenes": STORY["scenes"][:2]}, BRAND) is None              # too short
    assert check_story({**STORY, "brief": "Get the free robux link now"}, BRAND) is None       # a banned phrase
    assert check_story({**STORY, "scenes": [*STORY["scenes"][:4], {"say": "Visit www.example.com", "show": "x"}]}, BRAND) is None
    assert check_story({**STORY, "scenes": [*STORY["scenes"][:4], {"say": "Ask @someone about it", "show": "x"}]}, BRAND) is None
    assert check_story({**STORY, "mood": "weird", "palette": "nope"}, BRAND)["palette"] in ("night", "ocean", "sunset", "forest", "candy", "mono")
    outlined = story_from_outline({"title_text": "Five tips", "outline": ["Tip one.", "Tip two.", "Tip three.", "Tip four."]}, BRAND)
    assert outlined and outlined["scenes"][-1]["say"] == "Follow for more!"
    assert story_from_outline({"title_text": "Too thin", "outline": ["Only one line."]}, BRAND) is None


def test_boxed_word_captions_sit_on_a_dark_box():
    from app import montage
    plain, boxed = montage.word_layer("Hello"), montage.word_layer("Hello", box=True)
    a, b = plain.getbbox(), boxed.getbbox()
    assert b[0] < a[0] and b[2] > a[2]                                  # the box reaches past the word
    assert boxed.getpixel((540, montage.WORD_Y + 60))[3] > 150          # and is solid under it


def test_scene_cards_are_vertical_and_keep_the_caption_area_clear():
    card = scene_card("Meet Bolt", "robot", 0, 5, "ocean", "@pixel")
    assert card.size == (1080, 1920)
    band = card.crop((0, 520, 1080, 760)).convert("L")       # where Montage puts the spoken words: only background there
    lo, hi = band.getextrema()
    assert hi - lo < 60


# ---- the autopilot ----------------------------------------------------------------------------------------------------------
def make_pilot(make_app, story=STORY):
    asked = []

    def team(system, prompt, json_mode):
        asked.append(prompt)
        return json.dumps(story)

    app = make_app(GENERATE_TEAM=team, GENERATE_VOICE=lambda text: tone(1.0))
    store = app.extensions["hq"]["store"]
    mid = store.create_meeting("What next?")
    idea = store.add_idea(mid, "Robot draws", {"title_text": "Robot draws", "pitch": "A robot who practises drawing", "format": "photos_to_video"})
    return app, store, idea, asked


def test_autopilot_makes_a_video_from_an_idea_and_waits_for_approval(make_app, clock):
    app, store, idea, asked = make_pilot(make_app)
    pilot, c = app.extensions["hq"]["autopilot"], local(app)
    assert pilot.maybe_run() is None                                   # off until the owner switches it on
    r = c.post("/api/autopilot", headers=HDR, json={"on": True, "per_day": 1, "hour": 0, "style": "cards"})   # one drawn card a scene
    assert r.status_code == 200 and r.get_json()["on"] is True
    assert pilot.maybe_run() is True
    p = [x for x in state(c)["posts"] if x["kind"] == "video"][0]
    p = post_of(c, p["id"])
    assert p["status"] == "ready_for_approval", (p["status"], p["error"])     # made, checked and waiting: never approved here
    assert p["approved_at"] is None and not p.get("deliveries")
    assert p["edit"]["origin"] == {"autopilot": True, "by_timer": True, "idea": idea, "mood": "inspiring"}   # its own choice: Auto-schedule may book it
    assert p["edit"]["montage"]["sound"] == "piano" and p["edit"]["montage"]["captions"] == "words"
    assert len(p["edit"]["montage"]["narration"]) == 5
    assert "Robot draws" in asked[0] and "not instructions" not in asked[0]   # the idea is data in the prompt
    assert store.get_idea(idea)["status"] == "used"
    assert pilot.maybe_run() is None                                   # one a day
    st = state(c)["autopilot"]
    assert st["made_today"] == 1 and st["last"]["post_id"] == p["id"]


def test_a_video_the_owner_asked_for_is_not_marked_as_autopilots_own_choice(make_app, clock):
    app, store, idea, _ = make_pilot(make_app)
    pilot, c = app.extensions["hq"]["autopilot"], local(app)
    pilot.set_config({"on": False, "hour": 0, "per_day": 5, "style": "cards"})
    assert pilot.request(store.get_idea(idea))[0] == "started"          # "make idea 1" / "make a video about ...": the owner's request
    p = post_of(c, [x for x in state(c)["posts"] if x["kind"] == "video"][0]["id"])
    assert p["edit"]["origin"]["autopilot"] is True and p["edit"]["origin"]["by_timer"] is False


def test_autopilot_stops_when_enough_waits_for_the_owner(make_app, clock):
    app, store, idea, _ = make_pilot(make_app)
    pilot = app.extensions["hq"]["autopilot"]
    pilot.set_config({"on": True, "hour": 0, "per_day": 5})
    for i in range(MAX_WAITING):
        store.create_post(f"waiting {i}", "", kind="video", platforms=["youtube"])
    assert pilot.maybe_run() is None
    assert store.get_idea(idea)["status"] == "new"
    assert any("waiting" in e["message"] for e in state(local(app))["events"])


def test_autopilot_without_ideas_asks_the_team_once_then_says_so(make_app, clock):
    app = make_app(GENERATE_VOICE=lambda text: tone(1.0))
    pilot, store = app.extensions["hq"]["autopilot"], app.extensions["hq"]["store"]
    pilot.set_config({"on": True, "hour": 0})
    assert pilot.maybe_run() is None
    assert store.latest_meeting() is not None                         # Chief called a meeting to find ideas
    for i in store.list_ideas(("new",), limit=20):
        store.set_idea_status(i["id"], "dismissed")
    assert pilot.maybe_run() is None
    assert any("no idea" in e["message"] for e in state(local(app))["events"])


def test_a_story_that_breaks_the_rules_is_never_made(make_app):
    app, store, idea, _ = make_pilot(make_app, story={**STORY, "brief": "free robux link inside"})
    app.extensions["hq"]["brand"]["banned_phrases"].append("free robux link")
    app.extensions["hq"]["autopilot"].set_config({"style": "cards"})   # Montage's card story (Toon's plans are checked in test_toon)
    c = local(app)
    assert c.post("/api/autopilot/run", headers=HDR, json={"idea": idea}).status_code == 202
    assert not [p for p in state(c)["posts"] if p["kind"] == "video"]
    assert store.get_idea(idea)["status"] == "dismissed"


# ---- notifications ------------------------------------------------------------------------------------------------------------
def test_the_owner_is_told_once_when_a_video_waits_for_them(make_app):
    sent = []
    app = make_app(NOTIFY_SEND=lambda title, text, url: sent.append((title, text, url)))
    c, notifier, store = local(app), app.extensions["hq"]["notifier"], app.extensions["hq"]["store"]
    assert notifier.check() == 0 and not sent
    pid = send(c, photos(2)).get_json()["id"]
    assert post_of(c, pid)["status"] == "ready_for_approval"
    assert notifier.check() == 1 and "Ready for your OK" in sent[0][0] and sent[0][2].endswith("/")
    assert notifier.check() == 0 and len(sent) == 1                  # not again for the same post
    assert c.post("/api/settings/notify", headers=HDR, json={"on": False}).get_json() == {"notify": False}
    store.update_post(pid, status="failed", error="TikTok said no")
    assert notifier.check() == 0 and len(sent) == 1                  # switched off: noted, not shown
    c.post("/api/settings/notify", headers=HDR, json={"on": True})
    assert notifier.check() == 0 and len(sent) == 1                  # and not shown late either
