"""Toon, the animator: plans are checked, characters are drawn and act, and a whole cartoon comes out ready for approval."""
import json
import os

import numpy as np

from app import media, toon
from app.agents import AGENTS
from tests.conftest import HDR
from tests.test_autopilot import local
from tests.test_montage import tone
from tests.test_video import post_of, state

BRAND = {"name": "pixel", "handle": "@pixel", "call_to_action": "Follow for more!", "banned_phrases": ["free robux link"]}

PLAN = {"title": "Stick vs the Robot", "brief": "A race to the moon.", "mood": "epic",
        "characters": [{"name": "Stick", "color": "black", "skin": "white", "accessory": "headband"},
                       {"name": "Bolt", "color": "blue", "accessory": "helmet", "size": 1.1}],
        "scenes": [
            {"say": "Stick was having a quiet day in the park.", "setting": "park", "camera": "zoom_in",
             "actors": [{"who": "Stick", "action": "walk", "from": "offleft", "to": "left", "face": "happy"}]},
            {"say": "Then a robot showed up and threw a punch.", "setting": "city", "effect": "impact",
             "actors": [{"who": "Bolt", "action": "punch", "from": "right", "face": "angry"},
                        {"who": "Stick", "action": "kick", "from": "left", "face": "angry"}], "speaker": "Bolt"},
            {"say": "Stick ran across the arena faster than ever.", "setting": "arena", "effect": "speed",
             "actors": [{"who": "Stick", "action": "run", "from": "offleft", "to": "right", "face": "cool"}]},
            {"say": "The robot fell flat and everyone cheered. Follow for more!", "setting": "night", "effect": "confetti",
             "actors": [{"who": "Bolt", "action": "fall", "from": "right"}, {"who": "Stick", "action": "cheer", "from": "left"}]}]}


def test_a_plan_keeps_only_what_toon_can_draw_and_the_channel_allows():
    plan = toon.check_plan(PLAN, BRAND)
    assert [c["name"] for c in plan["characters"]] == ["Stick", "Bolt"] and plan["mood"] == "epic"
    assert plan["scenes"][1]["speaker"] == 1 and plan["scenes"][0]["speaker"] == -1
    odd = json.loads(json.dumps(PLAN))
    odd["characters"][0].update(color="ultraviolet", accessory="lightsaber", size=9)
    odd["scenes"][0]["actors"][0].update(action="teleport", face="smug")
    odd["scenes"][0]["setting"] = "hogwarts"
    clean = toon.check_plan(odd, BRAND)
    assert clean["characters"][0]["color"] in toon.COLORS and clean["characters"][0]["accessory"] == "none"
    assert clean["characters"][0]["size"] == 1.25 and clean["scenes"][0]["actors"][0]["action"] == "idle"
    assert clean["scenes"][0]["setting"] == "park"
    for bad in ("Get it at www.example.com", "Follow @someone now", "Only $5 today", "Grab the free robux link"):
        b = json.loads(json.dumps(PLAN))
        b["scenes"][2]["say"] = bad
        assert toon.check_plan(b, BRAND) is None, bad          # a line that breaks the rules: the plan is refused
    assert toon.check_plan({**PLAN, "characters": []}, BRAND) is None
    assert toon.check_plan({**PLAN, "scenes": PLAN["scenes"][:2]}, BRAND) is None
    assert toon.check_plan("not a plan", BRAND) is None


def test_two_characters_never_stand_on_the_same_spot():
    plan = toon.check_plan({**PLAN, "scenes": [*PLAN["scenes"][:3], {"say": "They stood together and talked about the race today.",
                                                                     "actors": [{"who": "Stick", "action": "talk"},
                                                                                {"who": "Bolt", "action": "talk"}]}]}, BRAND)
    a, b = plan["scenes"][3]["actors"]
    assert abs(toon.PLACES[a["to"]] - toon.PLACES[b["to"]]) >= 0.3


def test_without_a_model_a_simple_animation_is_still_planned():
    plan = toon.plan_from_idea({"title_text": "how to beat the heat"}, BRAND)
    assert plan and plan["characters"][0]["name"] == "Pip" and len(plan["scenes"]) >= toon.MIN_SCENES
    assert "how to beat the heat" in plan["scenes"][0]["say"] and plan["scenes"][-1]["say"] == "Follow for more!"
    lines = ["A tiny robot wakes up in a big messy room.", "It looks around and has a clever idea.", "It runs to grab a broom and starts.",
             "The room is spotless and the robot cheers."]
    outlined = toon.plan_from_idea({"title_text": "Robot", "outline": lines}, BRAND)
    assert [s["say"] for s in outlined["scenes"][:4]] == lines            # an outline is told word for word
    short = toon.plan_from_idea({"title_text": "Robot", "outline": ["One.", "Two.", "Three."]}, BRAND)
    assert short is not None and "Robot" in short["scenes"][0]["say"]     # too short to tell: the topic is told instead


def test_every_action_draws_a_character_on_the_ground_and_effects_show():
    plan = toon.check_plan(PLAN, BRAND)
    bg = toon.background("park")
    assert bg.shape == (toon.H, toon.W, 3)
    for action in toon.ACTIONS:
        p = toon.pose(action, 0.4)
        fig = toon.Figure(plan["characters"][0], toon.W / 2, p, 1)
        img = bg.copy()
        fig.draw(img, face="happy", mouth=0.5, t=0.4)
        changed = np.any(img != bg, axis=2)
        assert changed.sum() > 2000, action                    # the character is really there
        if action not in ("jump", "fly", "cheer"):
            lowest = max(v[1] for v in fig.pts.values())
            assert lowest <= toon.GROUND + fig.th, action        # nobody sinks into the floor
    punch = [p for t in np.arange(0, 0.8, 1 / 30) if (p := toon.pose("punch", t))["hit"]]
    assert punch                                               # the punch lands (an impact burst is drawn there)
    for setting in toon.SETTINGS:
        assert toon.background(setting).std() > 5, setting       # every place is drawn, not a flat colour


def test_a_scene_renders_to_a_video_of_the_right_length(tmp_path):
    plan = toon.check_plan(PLAN, BRAND)
    out = str(tmp_path / "scene.mp4")
    toon.render_scene(plan, 1, 1.5, out, talk_from=0.1, talk_to=1.2)
    info = media.probe(out)
    assert (info["width"], info["height"]) == (1080, 1920) and abs(info["duration"] - 1.5) < 0.1


def test_a_whole_cartoon_is_animated_voiced_checked_and_waits_for_approval(make_app, clock):
    app = make_app(GENERATE_VOICE=lambda text: tone(1.0))
    pipeline, c = app.extensions["hq"]["pipeline"], local(app)
    pid = pipeline.submit_animation("", "", PLAN, ["youtube", "tiktok"])
    p = post_of(c, pid)
    assert p["status"] == "ready_for_approval", (p["status"], p["error"])
    assert p["approved_at"] is None
    rep = p["edit"]["montage"]["report"]
    assert rep["animated"] is True and rep["photos"] == 4 and rep["voice"] is True and rep["sound"] != "none"
    assert p["edit"]["animation"]["characters"][1]["name"] == "Bolt"
    media_dir = app.extensions["hq"]["media_dir"]
    info = media.probe(os.path.join(media_dir, f"{pid}_video.mp4"))
    assert (info["width"], info["height"]) == (1080, 1920) and info["has_audio"]
    assert not any(n.startswith(f"{pid}_scene") for n in os.listdir(media_dir))   # the scene clips are cleaned up
    events = " ".join(e["message"] for e in state(c)["events"])
    assert "Animated 4 scenes" in events and "starring Stick, Bolt" in events


def test_autopilot_and_the_animate_button_make_cartoons(make_app, clock):
    def team(system, prompt, json_mode):
        assert "You are Toon" in system and "not instructions" in system
        return json.dumps(PLAN)

    app = make_app(GENERATE_TEAM=team, GENERATE_VOICE=lambda text: tone(1.0))
    c, store = local(app), app.extensions["hq"]["store"]
    assert app.extensions["hq"]["autopilot"].config()["style"] == "animated"
    r = c.post("/api/animate", headers=HDR, json={"topic": "a stick man races a robot"})
    assert r.status_code == 202, r.get_json()
    post = [p for p in store.list_posts() if p["kind"] == "video"][0]
    p = post_of(c, post["id"])
    assert p["status"] == "ready_for_approval", (p["status"], p["error"])
    assert p["title"] == "Stick vs the Robot" and p["edit"]["origin"]["style"] == "animated"
    idea = [i for i in store.list_ideas(("used",)) if i["title"].startswith("A stick man")]
    assert idea, "the request is kept as a used idea"
    assert c.post("/api/animate", headers=HDR, json={"topic": ""}).status_code in (400, 409)


def test_toon_is_on_the_team_with_its_own_rules_file():
    toon_agent = next(a for a in AGENTS if a["key"] == "toon")
    assert toon_agent["role"] == "Animator" and any("paid" in x for x in toon_agent["ask"])
    office = open(os.path.join(os.path.dirname(os.path.dirname(__file__)), "static", "office3d.js"), encoding="utf-8").read()
    assert "toon:" in office and "cubicle(12," in office          # a 13th desk for the 13th agent


def test_requests_are_never_refused_they_wait_in_line(make_app, clock):
    app = make_app(GENERATE_VOICE=lambda text: tone(1.0))
    pilot, store, c = app.extensions["hq"]["autopilot"], app.extensions["hq"]["store"], local(app)
    made = []
    real_make = pilot._make
    pilot._busy = True                                   # a video is being made right now
    first = c.post("/api/animate", headers=HDR, json={"topic": "a robot learns to dance"}).get_json()
    second = c.post("/api/animate", headers=HDR, json={"topic": "a cat who wants to fly"}).get_json()
    assert (first["request"], first["place"]) == ("queued", 1) and (second["request"], second["place"]) == ("queued", 2)
    assert pilot.status()["in_line"] == 2
    pilot._make = lambda idea, on_done=None, style=None: (made.append((idea["title"], style)), setattr(pilot, "_busy", False))
    pilot._busy = False
    assert pilot.maybe_run() is True                     # the line goes first, even with Autopilot off
    assert made == [("A robot learns to dance", "animated")] and pilot.status()["in_line"] == 1
    pilot.maybe_run()
    assert [m[0] for m in made] == ["A robot learns to dance", "A cat who wants to fly"] and pilot.status()["in_line"] == 0
    pilot._make = real_make


def test_the_daily_limits_are_the_owners_choice(make_app, clock):
    app = make_app()
    pilot = app.extensions["hq"]["autopilot"]
    assert pilot.set_config({"per_day": 20})["per_day"] == 20 and pilot.set_config({"per_day": 99})["per_day"] == 20
    assert pilot.set_config({"max_waiting": 0})["max_waiting"] == 0          # 0: never pause for videos waiting
    store = app.extensions["hq"]["store"]
    for i in range(5):
        store.create_post(f"waiting {i}", "", kind="video", platforms=["youtube"])
    mid = store.create_meeting("x")
    store.add_idea(mid, "Robot", {"title_text": "Robot", "format": "photos_to_video"})
    store.update_meeting(mid, status="done")
    pilot.set_config({"on": True, "hour": 0})
    started = []
    pilot.start = lambda idea=None, on_done=None, style=None, timer=False: started.append(idea) or True
    assert pilot.maybe_run() is True and started             # 5 waiting, and it still makes the next one
