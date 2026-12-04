"""Picture videos: Gemini makes a picture per scene (here a fake), Agent HQ animates it to the voice; without pictures it tells the
story in 3D; and the plan is checked like every other."""
import base64
import io
import json
import math

import numpy as np
import pytest
from PIL import Image

from app import media, pictures, studio3d
from tests.conftest import HDR
from tests.test_autopilot import local
from tests.test_montage import tone
from tests.test_video import post_of, state

BRAND = {"name": "pixel", "handle": "@pixel", "call_to_action": "Follow for more!", "banned_phrases": ["click the link"]}
PLAN = {"title": "Meet Broccoli!", "brief": "A broccoli talks about fibre.", "mood": "upbeat", "engine": "pictures",
        "characters": [{"name": "Brock", "look": "a cute 3D broccoli character with big eyes and a blue apron"},
                       {"name": "Cara", "look": "a cute 3D carrot character with a green leafy top"}],
        "scenes": [{"say": "Hey! I'm Brock the broccoli and I love helping your tummy.", "image": "Brock waving in a glowing pink gut tunnel",
                    "speaker": "Brock", "camera": "push_in", "effect": "sparkle"},
                   {"say": "My fibre is part of a balanced diet, and it feels great.", "image": "Close-up of Brock smiling", "speaker": "Brock",
                    "camera": "pan_left", "effect": "glow"},
                   {"say": "And I'm Cara the carrot! Follow for more!", "image": "Cara cheering next to Brock", "speaker": "Cara",
                    "camera": "pull_out", "effect": "dust"}]}


def png(color=(40, 160, 90), size=(576, 1024)):
    buf = io.BytesIO()
    img = Image.new("RGB", size, color)
    img.paste((250, 220, 180), (200, 300, 380, 480))
    img.save(buf, "PNG")
    return buf.getvalue()


def test_a_picture_plan_is_checked_like_every_other():
    plan = pictures.check_plan(PLAN, BRAND)
    assert plan["engine"] == "pictures" and plan["scenes"][2]["speaker"] == 1 and plan["scenes"][1]["camera"] == "pan_left"
    for bad in ("Eating me cures colds!", "Visit www.example.com now", "Click the link in my bio"):
        p = json.loads(json.dumps(PLAN))
        p["scenes"][1]["say"] = bad
        assert pictures.check_plan(p, BRAND) is None, bad
    p = json.loads(json.dumps(PLAN))
    p["scenes"][0]["image"] = "a real person with a gun"
    assert pictures.check_plan(p, BRAND) is None                      # the picture prompt is checked too
    assert "Brock: a cute 3D broccoli" in pictures.scene_prompt(plan, 0) and plan["scenes"][0]["image"] in pictures.scene_prompt(plan, 0)


def test_the_picture_moves_breathes_and_its_mouth_opens_with_the_voice():
    data = png()
    quiet = list(pictures.frames(data, 1.0, [0.0] * 30, "push_in", "none", {"x": 0.45, "y": 0.35, "w": 0.1}))
    loud = list(pictures.frames(data, 1.0, [1.0] * 30, "push_in", "none", {"x": 0.45, "y": 0.35, "w": 0.1}))
    assert quiet[0].shape == (1920, 1080, 3) and len(quiet) == 30
    assert np.abs(quiet[0].astype(int) - quiet[-1].astype(int)).mean() > 0.3       # the camera moves
    diff = np.abs(quiet[15].astype(int) - loud[15].astype(int)).sum(axis=2)
    assert (diff > 60).sum() > 300                                                  # the mouth (and the bounce) differ with the voice


def test_a_picture_video_is_made_from_generated_pictures_in_the_same_style(make_app, clock):
    asked = []

    def fake_image(prompt, reference):
        asked.append((prompt, reference is not None))
        return png()

    app = make_app(GENERATE_VOICE=lambda text: tone(1.0), GENERATE_IMAGE=fake_image, LOCATE_MOUTH=lambda img, look: {"x": 0.45, "y": 0.35, "w": 0.1})
    pid = app.extensions["hq"]["pipeline"].submit_animation("", "", PLAN, ["youtube", "tiktok"])
    p = post_of(local(app), pid)
    assert p["status"] == "ready_for_approval", (p["status"], p["error"])
    assert p["edit"]["animation"]["engine"] == "pictures" and p["edit"]["montage"]["report"]["animated"] is True
    assert [a[1] for a in asked] == [False, True, True, True]            # a character sheet first, the reference for every scene
    assert "Character reference sheet: exactly 2" in asked[0][0]
    assert all(pictures.STYLE[:20] in a[0] and "Brock:" in a[0] and "Cara:" in a[0] for a in asked)
    info = media.probe(app.extensions["hq"]["media_dir"] + f"/{pid}_video.mp4")
    assert (info["width"], info["height"]) == (1080, 1920) and info["has_audio"]


def test_without_pictures_the_story_is_told_in_3d_instead(make_app, clock, monkeypatch):
    def no_images(prompt, reference):
        raise pictures.ImageUnavailable("not on the free plan")

    made = []

    def fake_3d(plan, index, seconds, out_path, voice_path=None, lead=0.0, **kw):     # Blender is slow: a plain clip stands in
        made.append(plan["scenes"][index]["actors"][0]["who"])
        media.run(["-y", "-f", "lavfi", "-i", f"color=c=0x884422:s=1080x1920:r=30:d={seconds}", "-pix_fmt", "yuv420p", out_path], timeout=120)
        return out_path

    monkeypatch.setattr(studio3d, "render_scene", fake_3d)
    monkeypatch.setattr(studio3d, "available", lambda: True)
    app = make_app(GENERATE_VOICE=lambda text: tone(1.0), GENERATE_IMAGE=no_images)
    pid = app.extensions["hq"]["pipeline"].submit_animation("", "", PLAN, ["youtube"])
    p = post_of(local(app), pid)
    assert p["status"] == "ready_for_approval", (p["status"], p["error"])
    assert p["edit"]["animation"]["engine"] == "3d" and len(made) == 3
    assert [c["kind"] for c in p["edit"]["animation"]["characters"]] == ["broccoli", "carrot"]   # read from the characters' looks
    assert "making it in 3D instead" in " ".join(e["message"] for e in state(local(app))["events"])


def test_a_later_picture_that_fails_reuses_the_previous_one(make_app, clock):
    calls = []

    def flaky(prompt, reference):
        calls.append(1)
        if len(calls) == 3:                                              # the sheet, scene 1, then this one fails
            raise pictures.ImageUnavailable("busy")
        return png()

    app = make_app(GENERATE_VOICE=lambda text: tone(1.0), GENERATE_IMAGE=flaky, LOCATE_MOUTH=lambda img, look: None)
    pid = app.extensions["hq"]["pipeline"].submit_animation("", "", PLAN, ["youtube"])
    p = post_of(local(app), pid)
    assert p["status"] == "ready_for_approval" and p["edit"]["animation"]["engine"] == "pictures" and len(calls) == 4


class Cloud:
    """Stands in for Cloudflare: answers with the given (status, body) in turn."""

    def __init__(self, *answers):
        self.answers, self.calls = list(answers), []

    def post(self, url, headers=None, files=None, timeout=None):
        self.calls.append((url, headers, files))
        status, body = self.answers.pop(0)
        return type("R", (), {"status_code": status, "json": lambda s: body})()


ACCOUNT, TOKEN = "0123456789abcdef" * 2, "cf-test-token-0123456789-0123456789"
PICTURE = {"success": True, "result": {"image": base64.b64encode(b"the-picture").decode()}}


def test_cloudflare_makes_the_picture_with_a_small_reference():
    http = Cloud((200, PICTURE), (200, PICTURE))
    maker = pictures.Pictures("a-gemini-key", cloudflare=lambda: (ACCOUNT, TOKEN), http=http)
    assert maker.available and maker.image("a cat") == b"the-picture"
    url, headers, files = http.calls[0]
    assert url.endswith(f"/accounts/{ACCOUNT}/ai/run/@cf/black-forest-labs/flux-2-klein-4b")
    assert headers["Authorization"] == f"Bearer {TOKEN}" and files["prompt"] == (None, "a cat") and "input_image_0" not in files
    assert (files["width"][1], files["height"][1]) == ("768", "1344")
    maker.image("the cat again", reference=png())
    files = http.calls[1][2]
    assert max(Image.open(io.BytesIO(files["input_image_0"][1])).size) < 512 and "image 0" in files["prompt"][1]


def test_a_character_sheet_is_wide_and_gives_the_looks_but_not_the_pose():
    http = Cloud((200, PICTURE), (200, PICTURE), (400, {"errors": [{"message": "Your output has been flagged"}]}), (200, PICTURE))
    maker = pictures.Pictures(cloudflare=lambda: (ACCOUNT, TOKEN), http=http)
    maker.image("the sheet", wide=True)
    assert (http.calls[0][2]["width"][1], http.calls[0][2]["height"][1]) == ("1344", "768")
    maker.image("they walk", reference=png(), sheet=True)
    assert "not their pose" in http.calls[1][2]["prompt"][1]
    assert maker.image("seen from behind") == b"the-picture" and len(http.calls) == 4      # flagged once: asked again


def test_cloudflare_trouble_is_explained_and_never_leads_to_gemini(monkeypatch):
    monkeypatch.setattr(pictures, "_post", lambda *a, **k: pytest.fail("Gemini was asked"))
    monkeypatch.setattr(pictures.time, "sleep", lambda s: None)
    used_up = (429, {"success": False, "errors": [{"code": 3036, "message": "You have used up your daily free allocation"}]})
    busy = (429, {"success": False, "errors": [{"code": 3040, "message": "Capacity temporarily exceeded"}]})
    for answers, words, calls in (((used_up,), "used up", 1), (((401, {}),), "refused the token", 1), ((busy, busy), "Capacity", 2)):
        http = Cloud(*answers)
        with pytest.raises(pictures.ImageUnavailable) as err:
            pictures.Pictures("a-gemini-key", cloudflare=lambda: (ACCOUNT, TOKEN), http=http).image("a cat")
        assert words in str(err.value) and TOKEN not in str(err.value) and len(http.calls) == calls
    assert pictures.Pictures("", cloudflare=lambda: (ACCOUNT, TOKEN), http=Cloud(busy, (200, PICTURE))).image("a cat") == b"the-picture"
