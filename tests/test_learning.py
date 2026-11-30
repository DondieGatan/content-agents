"""The team learns from the owner's decisions: it keeps them, scores what gets approved, writes lessons and hands them to every writer."""
import json

from app.captioner import brand_facts
from app.learning import post_features
from tests.conftest import HDR
from tests.test_montage import photos, send
from tests.test_video import post_of


def local(app):
    c = app.test_client()
    c.environ_base["REMOTE_ADDR"] = "127.0.0.1"
    return c


def fake_post(store, title, sound="beat", captions="words", autopilot=False):
    pid = store.create_post(title, "", kind="video", platforms=["youtube"])
    store.update_post(pid, status="ready_for_approval", edit={"montage": {"sound": sound, "captions": captions},
                                                              **({"origin": {"autopilot": True}} if autopilot else {})})
    return store.get_post(pid)


def test_traits_of_a_post():
    f = post_features({"title": "Stick man part 4: the boss", "kind": "video",
                       "edit": {"montage": {"sound": "piano", "captions": "boxed", "voice": {"tone": "excited"}},
                                "origin": {"autopilot": True}, "measured": {"seconds": 42}}})
    assert f["kind"] == "photos_to_video" and f["maker"] == "autopilot" and f["mood"] == "inspiring" and f["captions"] == "boxed"
    assert f["tone"] == "excited" and f["length"] == "30-60 s" and "boss" in f["topic"] and "series" in f["topic"]


def test_decisions_teach_the_team_and_every_writer_reads_it(make_app):
    app = make_app()
    hq = app.extensions["hq"]
    store, learner = hq["store"], hq["learner"]
    for i in range(3):
        learner.record("approved", post=fake_post(store, f"Cozy rainy day {i}", sound="lofi", captions="boxed"))
    for i in range(2):
        learner.record("rejected", post=fake_post(store, f"Loud battle {i}", sound="phonk", captions="words", autopilot=True))
    taste = learner.taste()
    assert any(i["label"] == "music mood: chill" for i in taste["likes"])
    assert any(i["label"] == "music mood: dark" for i in taste["dislikes"])
    assert learner.lean("captions", ("words", "boxed", "lines"), "words") == "boxed"
    assert learner.avoid_mood("dark") == "chill"                                      # Autopilot steers away from what is rejected
    new = learner.reflect()                                                           # no Gemini key: lessons from the scores
    assert new and any("chill" in t for t in new)
    assert "Approved most" in hq["brand"]["learned"] and "chill" in hq["brand"]["learned"]
    assert "Learned from the owner's own decisions" in brand_facts(hq["brand"])       # Quill and Scout read it
    c = local(app)
    st = c.get("/api/learning").get_json()
    assert st["total"] == 5 and st["lessons"] and st["taste"]["likes"]
    lid = st["lessons"][0]["id"]
    assert c.post(f"/api/learning/lessons/{lid}/forget", headers=HDR).status_code == 200
    assert all(l["id"] != lid for l in c.get("/api/learning").get_json()["lessons"])
    assert c.post(f"/api/learning/lessons/{lid}/forget", headers=HDR).status_code == 404


def test_the_owners_buttons_are_recorded_and_reflection_waits_for_enough(make_app, clock):
    app = make_app()
    c, hq = local(app), app.extensions["hq"]
    learner = hq["learner"]
    pid = send(c, photos(2)).get_json()["id"]
    assert post_of(c, pid)["status"] == "ready_for_approval"
    c.post(f"/api/posts/{pid}/revise", headers=HDR, json={"note": "Shorter title please"})
    assert learner.recent(1)[0]["event"] == "revised" and learner.recent(1)[0]["note"] == "Shorter title please"
    assert learner.maybe_reflect() is not None and learner.lessons()   # the first decision of the day: a reflection
    assert learner.maybe_reflect() is None                              # nothing new since: no second one
    assert c.post(f"/api/posts/{pid}/reject", headers=HDR).status_code == 200
    assert learner.recent(1)[0]["event"] == "rejected"
    assert c.get("/api/state").get_json()["learning"]["decisions"] == 2


def test_gemini_lessons_are_checked_before_the_team_uses_them(make_app):
    def team(system, prompt, json_mode):
        if "lessons" in system:
            return json.dumps({"lessons": ["Keep stories under a minute with a strong first line.", "Visit www.example.com", "ok"]})
        return "fine"
    app = make_app(GENERATE_TEAM=team)
    hq = app.extensions["hq"]
    hq["learner"].record("approved", post=fake_post(hq["store"], "A short story"))
    assert hq["learner"].reflect() == ["Keep stories under a minute with a strong first line."]   # links and scraps are dropped
    assert hq["learner"].lessons()[0]["source"] == "gemini"
