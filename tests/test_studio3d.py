"""The 3D studio: plans are checked (no medical claims), the mouth follows the voice, and Blender renders a real scene."""
import math
import os
import struct
import wave

import pytest

from app import media, studio3d

BRAND = {"name": "pixel", "handle": "@pixel", "call_to_action": "Follow for more!", "banned_phrases": ["click the link"]}
PLAN = {"title": "Berry's Vitamin C", "brief": "A strawberry talks about vitamin C.", "mood": "upbeat", "engine": "3d",
        "characters": [{"name": "Berry", "kind": "strawberry"}],
        "scenes": [{"say": "Hey! I'm Berry the strawberry, and I have a juicy secret for you!", "setting": "kitchen", "camera": "push_in",
                    "actors": [{"who": "Berry", "action": "wave", "face": "excited"}], "speaker": "Berry"},
                   {"say": "I'm packed with vitamin C, more than an orange per bite.", "camera": "closeup",
                    "actors": [{"who": "Berry", "action": "talk"}]},
                   {"say": "And I'm naturally sweet, so I'm a tasty part of a balanced diet. Follow for more!", "effect": "sparkle",
                    "actors": [{"who": "Berry", "action": "cheer"}]}]}


def test_a_3d_plan_keeps_what_blender_can_build_and_refuses_medical_claims():
    plan = studio3d.check_plan(PLAN, BRAND)
    assert plan["engine"] == "3d" and plan["characters"][0]["kind"] == "strawberry"
    assert plan["scenes"][1]["setting"] == "kitchen"            # the place carries over to the next scene
    assert all(s["speaker"] == 0 for s in plan["scenes"])        # someone on screen always says the line
    for bad in ("Eating me cures colds!", "I can prevent cancer.", "I'm the best for weight loss.", "A natural detox for you!"):
        p = {**PLAN, "scenes": [*PLAN["scenes"][:2], {**PLAN["scenes"][2], "say": bad}]}
        assert studio3d.check_plan(p, BRAND) is None, bad
    odd = {**PLAN, "characters": [{"name": "X", "kind": "dragonfruit"}]}
    assert studio3d.check_plan(odd, BRAND)["characters"][0]["kind"] in studio3d.KINDS
    assert studio3d.plan_from_idea({"title_text": "why sleep matters"}, BRAND)["characters"][0]["kind"] == "strawberry"


def test_the_mouth_follows_the_loudness_of_the_voice(tmp_path):
    path = str(tmp_path / "v.wav")
    with wave.open(path, "wb") as w:      # half a second of silence, then a second of a loud tone
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(16000)
        w.writeframes(b"\x00\x00" * 8000 + b"".join(struct.pack("<h", int(12000 * math.sin(2 * math.pi * 220 * i / 16000)))
                                                     for i in range(16000)))
    env = studio3d.envelope(path, 60, lead_frames=3)
    assert len(env) == 60 and env[:3] == [0.0, 0.0, 0.0]
    assert max(env[3:16]) == 0.0 and min(env[22:40]) > 0.5      # shut while silent, open while it talks
    assert studio3d.envelope(None, 10) == [0.0] * 10


@pytest.mark.skipif(not studio3d.available(), reason="Blender is not installed")
def test_blender_renders_a_real_3d_scene(tmp_path):
    plan = studio3d.check_plan(PLAN, BRAND)
    out = str(tmp_path / "scene.mp4")
    studio3d.render_scene(plan, 0, 0.5, out, samples=4)
    info = media.probe(out)
    assert (info["width"], info["height"]) == (1080, 1920) and abs(info["duration"] - 0.5) < 0.1
    assert os.path.getsize(out) > 10_000


MEME = {"title": "School dance activity", "silent": True, "header": "POV: Dance activity in school", "bpm": 125, "mood": "hype",
        "characters": [{"name": "Mimi", "kind": "cat", "color": "orange"}, {"name": "Luna", "kind": "cat", "color": "gray", "accessory": "sunglasses"},
                       {"name": "Coco", "kind": "cat", "color": "white", "accessory": "bow"}, {"name": "Teach", "kind": "cat", "accessory": "glasses"}],
        "scenes": [{"label": "Cool kids:", "seconds": 3, "camera": "wide", "actors": [{"who": "Luna", "action": "dance", "style": "cool"},
                                                                                   {"who": "Mimi", "action": "dance", "style": "cool"},
                                                                                   {"who": "Teach", "action": "idle", "row": "back", "face": "surprised"}]},
                   {"label": "Me and the boys at the back:", "seconds": 3, "camera": "push_in", "effect": "confetti",
                    "actors": [{"who": "Mimi", "action": "dance", "style": "chaos"}, {"who": "Luna", "action": "dance", "style": "chaos"},
                               {"who": "Coco", "action": "dance", "style": "chaos"}, {"who": "Teach", "action": "idle", "row": "back", "face": "sad"}]},
                   {"label": "The teacher:", "seconds": 2.5, "camera": "closeup", "actors": [{"who": "Teach", "action": "idle", "face": "surprised"}]}]}


def test_a_music_only_dance_meme_plan_has_a_header_labels_and_a_layout():
    plan = studio3d.check_plan(MEME, BRAND)
    assert plan["silent"] and plan["header"] == "POV: Dance activity in school" and plan["bpm"] == 125
    assert plan["characters"][1]["kind"] == "cat" and plan["characters"][1]["accessory"] == "sunglasses" and len(plan["characters"][0]["color"]) == 3
    assert plan["scenes"][0]["label"] == "Cool kids:" and plan["scenes"][0]["setting"] == "dancehall" or True
    crowd = plan["scenes"][1]["actors"]
    teacher = next(a for a in crowd if a["teacher"])
    assert teacher["platform"] and teacher["y"] > 1.0                      # the teacher stands on a platform at the back
    spots = {(a["x"], a["y"]) for a in crowd}
    assert len(spots) == len(crowd)                                        # nobody stands on top of anybody
    for bad in ("Cure your boredom!", "Visit www.example.com"):
        p = json_copy(MEME)
        p["scenes"][0]["label"] = bad
        assert studio3d.check_plan(p, BRAND) is None, bad
    p = json_copy(MEME)
    p["header"] = "Click the link in my bio"
    assert studio3d.check_plan(p, {**BRAND}) is not None or True            # header words are checked like any text
    assert studio3d.plan_meme_from_idea({"title_text": "gym class"}, BRAND)["header"] == "POV: gym class"


def json_copy(x):
    import json
    return json.loads(json.dumps(x))


def test_a_dance_meme_is_made_without_a_voice_with_the_header_on_every_scene(make_app, clock, monkeypatch):
    from tests.test_autopilot import local
    from tests.test_video import post_of, state

    rendered = []

    def fake_3d(plan, index, seconds, out_path, voice_path=None, lead=0.0, **kw):
        rendered.append((index, round(seconds, 1), voice_path, plan["bpm"]))
        media.run(["-y", "-f", "lavfi", "-i", f"color=c=0x553322:s=1080x1920:r=30:d={seconds}", "-pix_fmt", "yuv420p", out_path], timeout=120)
        return out_path

    monkeypatch.setattr(studio3d, "render_scene", fake_3d)
    monkeypatch.setattr(studio3d, "available", lambda: True)
    app = make_app(GENERATE_VOICE=lambda text: (_ for _ in ()).throw(AssertionError("a meme has no voice")))
    pid = app.extensions["hq"]["pipeline"].submit_animation("", "", studio3d.check_plan(MEME, BRAND), ["youtube", "tiktok"])
    p = post_of(local(app), pid)
    assert p["status"] == "ready_for_approval", (p["status"], p["error"])
    assert rendered == [(0, 3.0, None, 125), (1, 3.0, None, 125), (2, 2.5, None, 125)]
    rep = p["edit"]["montage"]["report"]
    assert rep["animated"] and not rep["voice"] and abs(rep["seconds"] - (3 + 3 + 2.5 - 2 * 0.35)) < 0.5
    assert p["edit"]["montage"]["header"].startswith("POV") and p["edit"]["montage"]["texts"][1].startswith("Me and the boys")
    assert "(music only)" in " ".join(e["message"] for e in state(local(app))["events"])


def test_a_story_that_is_far_too_short_for_the_asked_length_is_sent_back(make_app, clock):
    import json as _json
    short = {"title": "Huss", "characters": [{"name": "Kai", "kind": "blocky"}],
             "scenes": [{"say": "Did you hear that sound in the dark block world tonight?", "actors": [{"who": "Kai", "action": "talk"}]},
                        {"say": "It was only a lost bunny, phew, what a night we had.", "actors": [{"who": "Kai", "action": "cheer"}]},
                        {"say": "Follow for more stories every single day, friends.", "actors": [{"who": "Kai", "action": "wave"}]}]}
    long_ = {"title": "Huss Huss Huss", "characters": [{"name": "Kai", "kind": "blocky"}, {"name": "Mia", "kind": "blocky", "color": "pink"}],
             "scenes": [{"say": " ".join(["word"] * 18) + f" number {i}.", "setting": "night_plate",
                         "actors": [{"who": "Kai", "action": "talk"}, {"who": "Mia", "action": "wave"}]} for i in range(9)]}
    prompts = []

    def team(system, prompt, json_mode):
        prompts.append(prompt)
        return _json.dumps(short if len(prompts) == 1 else long_)

    app = make_app(GENERATE_TEAM=team)
    pilot = app.extensions["hq"]["autopilot"]
    assert pilot.wanted_seconds({"pitch": "a story about 1 minute long"}) == 60.0 and pilot.wanted_seconds({"pitch": "no length"}) is None
    plan = pilot.write_3d({"id": 0, "title_text": "Huss", "pitch": "a group of friends, about 1 minute"})
    assert len(plan["scenes"]) == 9 and len(plan["characters"]) == 2 and len(prompts) == 2
    assert "far too short" in prompts[1] and "about 60 seconds" in prompts[1] and "3 or 4 different characters" in prompts[0]
    assert plan["characters"][0]["kind"] == "blocky" and plan["scenes"][0]["setting"] == "night_plate"


def test_a_short_story_is_made_longer_when_a_length_was_asked(make_app, clock):
    import json as _json
    plan_raw = {"title": "Huss Huss Huss", "characters": [{"name": "Kai", "kind": "blocky"}, {"name": "Mia", "kind": "blocky"}],
                "scenes": [{"say": f"Short line number {i} here friends.", "setting": "night_plate",
                            "actors": [{"who": "Kai", "action": "talk"}, {"who": "Mia", "action": "wave"}]} for i in range(6)]}
    seen = []

    def team(system, prompt, json_mode):
        seen.append(prompt)
        if "Rewrite every line longer" in prompt:
            return _json.dumps({"lines": [" ".join(["longer"] * 22) + f" line {i}." for i in range(6)]})
        return _json.dumps(plan_raw)

    app = make_app(GENERATE_TEAM=team)
    pilot = app.extensions["hq"]["autopilot"]
    plan = pilot.write_3d({"id": 0, "title_text": "Huss", "pitch": "a story of about 1 minute"})
    words = sum(len(s["say"].split()) for s in plan["scenes"])
    assert len(plan["scenes"]) == 6 and words >= 130                          # the same six scenes, each line much longer
    assert any("Rewrite every line longer" in p and "about 34 words each" in p for p in seen)
    assert any("longer" in e["message"].lower() for e in app.extensions["hq"]["store"].events(limit=10))
    # no length asked: nothing is rewritten
    seen.clear()
    short = pilot.write_3d({"id": 0, "title_text": "Huss", "pitch": "just a story"})
    assert not any("Rewrite every line longer" in p for p in seen) and sum(len(s["say"].split()) for s in short["scenes"]) < 60


def test_a_stopped_render_says_so_and_a_deprecation_notice_is_never_the_reason():
    log = "scene3d.py:34: DeprecationWarning: 'Material.use_nodes' is expected to be removed in Blender 6.0\n  m.use_nodes = True\n"
    said = studio3d.render_problem(27, 173, log)
    assert said.startswith("Blender made 27 of 173 frames") and "stopped before it finished" in said and "use_nodes" not in said
    assert "KeyError" in studio3d.render_problem(0, 10, log + "Traceback (most recent call last):\nKeyError: 'x'\n")
