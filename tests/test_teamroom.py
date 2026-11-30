"""The team room: agents take turns in a meeting, answer each other, and end with project ideas the owner can use or set aside."""
import json

from app.teamroom import PANEL, ROUND_ONE, TeamRoom, find_series
from tests.conftest import HDR


def local(app):
    c = app.test_client()
    c.environ_base["REMOTE_ADDR"] = "127.0.0.1"
    return c


def make_post(app, title, kind="video", status="posted", montage=None):
    store = app.extensions["hq"]["store"]
    pid = store.create_post(title, "", kind=kind, platforms=["tiktok", "youtube"])
    store.update_post(pid, status=status, edit={"montage": montage} if montage else {})
    return pid


def fake_team(closing):
    """A stand-in model: each turn says who it is and names a teammate; the closing returns `closing` as JSON."""
    calls = []

    def gen(system, prompt, json_mode):
        calls.append((system, prompt, json_mode))
        if json_mode:
            return json.dumps(closing)
        me = system.split(",")[0].removeprefix("You are ")
        return f"{me} here. I agree with Montage and would make part 3 next."
    return gen, calls


GOOD = {"summary": "Make part 3 first, then a Spanish version.", "ideas": [
    {"title": "Stick man part 3", "pitch": "Continue the series.", "why": "Part 2 asks for it.", "format": "photos_to_video",
     "from": "montage", "backers": ["scout", "clock", "nobody"], "first_steps": ["Write 20 lines", "Make it with Photos to video"],
     "outline": ["The giant is back", "A new rival appears"]},
    {"title": "Spanish version", "pitch": "Same story, Spanish voice.", "why": "All voices are English.", "format": "weird",
     "from": "echo", "backers": ["montage"], "first_steps": ["Pick Español"]},
    {"title": "Stick man part 3 - Spanish dub", "pitch": "Part 3 in Spanish.", "from": "echo"},          # a variant of the first: folded in
    {"title": "Giveaway", "pitch": "Send people to https://example.com for prizes.", "from": "scout"},  # a link: Judge's rule drops it
    {"title": "", "pitch": "no title"},
]}


def test_a_meeting_gives_every_agent_its_turn_and_ends_with_ideas(make_app):
    gen, calls = fake_team(GOOD)
    app = make_app(GENERATE_TEAM=gen)
    make_post(app, "Stick man part 2: the giant's rematch")
    c = local(app)
    r = c.post("/api/team/meetings", headers=HDR, json={"topic": "What next?"})
    assert r.status_code == 202
    m = c.get("/api/team").get_json()["meeting"]
    assert m["status"] == "done" and m["engine"] == "gemini" and m["topic"] == "What next?"
    speakers = [t["agent"] for t in m["talk"]]
    assert speakers[0] == "chief" and speakers[1:6] == list(ROUND_ONE) and speakers[6] == "judge" and speakers[-1] == "chief"
    assert speakers[7] == "montage"                                    # the agent the others named most answers them
    assert all("montage" in t["to"] for t in m["talk"][1:6] if t["agent"] != "montage")
    assert m["talk"][-1]["kind"] == "close" and m["summary"] == GOOD["summary"]
    # every turn is its own call, and each agent only gets its own job's facts
    turns = [x for x in calls if not x[2]]
    assert len(turns) == 8 and len([x for x in calls if x[2]]) == 1
    scout_prompt = next(p for s, p, j in turns if s.startswith("You are Scout"))
    assert "Our search keywords" in scout_prompt and "Banned phrases" not in scout_prompt
    assert 'Running series: "Stick man"' in scout_prompt                # the series is shared with everyone
    frame_prompt = next(p for s, p, j in turns if s.startswith("You are Frame"))
    assert "DIFFERENT, NEW project" in frame_prompt and "DIFFERENT, NEW project" not in scout_prompt   # Frame and Clock bring another option
    assert "Stick man part 2" in turns[-1][1] and "Scout (SEO captions):" in turns[-1][1]   # later turns see what was said


def test_ideas_are_checked_before_the_owner_sees_them(make_app):
    gen, _ = fake_team(GOOD)
    c = local(make_app(GENERATE_TEAM=gen))
    c.post("/api/team/meetings", headers=HDR, json={})
    ideas = c.get("/api/team").get_json()["ideas"]
    assert [i["title"] for i in ideas] == ["Stick man part 3", "Spanish version"]   # best first; the banned and empty ones are gone
    first, second = ideas
    assert first["backers"] == ["scout", "clock"] and first["from_name"] == "Montage" and first["outline"][0] == "The giant is back"
    assert second["format"] == "photos_to_video" and first["status"] == "new"


def test_only_the_newest_meeting_is_up_front_and_older_ones_are_in_the_history(make_app):
    gen, _ = fake_team(GOOD)
    c = local(make_app(GENERATE_TEAM=gen))
    c.post("/api/team/meetings", headers=HDR, json={"topic": "First meeting"})
    first = c.get("/api/team").get_json()
    assert first["history"] == 0 and len(first["ideas"]) == 2
    gen2, _ = fake_team({"summary": "Try something new.", "ideas": [
        {"title": "A cooking stick man", "pitch": "Stick man runs a tiny restaurant.", "from": "frame"}]})
    c.application.extensions["hq"]["team"]._generate = gen2
    c.post("/api/team/meetings", headers=HDR, json={"topic": "Second meeting"})
    now = c.get("/api/team").get_json()
    assert now["meeting"]["topic"] == "Second meeting" and now["history"] == 1
    assert [i["title"] for i in now["ideas"]] == ["A cooking stick man"]          # the old ideas are no longer up front
    hist = c.get("/api/team/history").get_json()["meetings"]
    assert [m["topic"] for m in hist] == ["Second meeting", "First meeting"] and hist[0]["current"] and not hist[1]["current"]
    assert hist[1]["idea_count"] == 2
    old = c.get(f"/api/team/meetings/{hist[1]['id']}").get_json()           # nothing is lost: the whole chat and its ideas
    assert old["meeting"]["topic"] == "First meeting" and len(old["meeting"]["talk"]) >= 8
    assert [i["title"] for i in old["ideas"]] == ["Stick man part 3", "Spanish version"]
    assert c.get("/api/team/meetings/999").status_code == 404


def test_meetings_bring_new_ideas_not_repeats_or_only_next_parts(make_app):
    from app.teamroom import is_repeat, sparks, coming_up
    from datetime import datetime, timezone
    assert is_repeat("Stick Man Part 4!", ["stick man part 4"]) and is_repeat("New Roblox Adventure", ["New Roblox Adventure: the sequel"])
    assert not is_repeat("A cooking stick man", ["Stick man part 4"])
    day = datetime(2026, 11, 30, 9, tzinfo=timezone.utc)
    assert len(set(sparks(day))) == 3 and sparks(day) == sparks(day)                 # a few, the same all day
    assert any("UAE National Day" in d for d in coming_up(day))
    gen, calls = fake_team({"summary": "x", "ideas": [
        {"title": "Stick man part 3", "pitch": "Again.", "from": "montage"},              # suggested in the first meeting: dropped
        {"title": "Robot chef part 1", "pitch": "A new series.", "from": "scout"},
        {"title": "Robot chef part 2", "pitch": "And its next part.", "from": "scout"},   # a second 'part N' in one meeting: dropped
        {"title": "The villain's side of the story", "pitch": "Fresh.", "from": "frame"}]})
    app = make_app(GENERATE_TEAM=fake_team(GOOD)[0])
    c = local(app)
    c.post("/api/team/meetings", headers=HDR, json={})
    app.extensions["hq"]["team"]._generate = gen
    c.post("/api/team/meetings", headers=HDR, json={})
    assert [i["title"] for i in c.get("/api/team").get_json()["ideas"]] == ["Robot chef part 1", "The villain's side of the story"]
    prompt = calls[0][1]
    assert "Ideas already suggested in earlier meetings" in prompt and '"Stick man part 3"' in prompt
    assert "Fresh angles to spark something NEW" in prompt


def test_the_owner_uses_or_sets_aside_an_idea(make_app):
    gen, _ = fake_team(GOOD)
    c = local(make_app(GENERATE_TEAM=gen))
    c.post("/api/team/meetings", headers=HDR, json={})
    a, b = c.get("/api/team").get_json()["ideas"]
    assert c.post(f"/api/ideas/{a['id']}/use", headers=HDR).get_json()["idea"]["status"] == "used"
    assert c.post(f"/api/ideas/{b['id']}/dismiss", headers=HDR).get_json()["idea"]["status"] == "dismissed"
    assert [i["title"] for i in c.get("/api/team").get_json()["ideas"]] == ["Stick man part 3"]
    assert c.post(f"/api/ideas/{a['id']}/delete", headers=HDR).status_code == 404
    assert c.post("/api/ideas/999/use", headers=HDR).status_code == 404
    assert c.post(f"/api/ideas/{a['id']}/use").status_code == 403                 # needs the page's header


def test_without_a_key_the_meeting_runs_on_rules_over_the_same_facts(make_app):
    app = make_app()
    make_post(app, "Stick man part 2: the giant's rematch")
    c = local(app)
    c.post("/api/team/meetings", headers=HDR, json={})
    s = c.get("/api/team").get_json()
    assert s["engine"] == "rules" and s["meeting"]["status"] == "done"
    assert [t["agent"] for t in s["meeting"]["talk"]][:7] == list(PANEL)
    titles = [i["title"] for i in s["ideas"]]
    assert "Stick man: part 3" in titles and len(titles) <= 4
    assert not titles[0].startswith("Stick man")                                     # a new idea comes first, the next part after it
    assert "A story for UAE National Day" in titles                                  # and a timely one for a coming date
    assert all(i["first_steps"] for i in s["ideas"])


def test_when_gemini_stops_answering_the_team_finishes_on_rules(make_app):
    answers = iter(["Chief opens, Scout go.", "Scout: part 3 please, Montage?"])
    app = make_app(GENERATE_TEAM=lambda system, prompt, json_mode: next(answers, None))
    make_post(app, "Stick man part 2: the giant's rematch")
    c = local(app)
    assert c.post("/api/team/meetings", headers=HDR, json={}).status_code == 202
    s = c.get("/api/team").get_json()
    m = s["meeting"]
    assert m["status"] == "done" and m["engine"] == "gemini+rules"
    kinds = [(t["agent"], t["kind"]) for t in m["talk"]]
    assert kinds[:3] == [("chief", "open"), ("scout", "talk"), ("chief", "note")]         # two AI turns, then Chief says why
    assert "finish this meeting with the team's own rules" in m["talk"][2]["text"]
    assert [t["agent"] for t in m["talk"] if t["kind"] == "talk"][1:6] == ["montage", "echo", "frame", "clock", "judge"]
    assert "Stick man: part 3" in [i["title"] for i in s["ideas"]]


def test_a_summary_without_usable_ideas_falls_back_and_only_nothing_at_all_fails(make_app, monkeypatch):
    bad, _ = fake_team({"ideas": [{"title": "x"}]})                             # no pitch: not usable
    c = local(make_app(GENERATE_TEAM=bad))
    c.post("/api/team/meetings", headers=HDR, json={})
    s = c.get("/api/team").get_json()
    assert s["meeting"]["status"] == "done" and s["meeting"]["engine"] == "gemini+rules" and s["ideas"]
    monkeypatch.setattr("app.teamroom.RuleMeeting.closing", lambda self: {"ideas": []})
    c2 = local(make_app(GENERATE_TEAM=bad))
    c2.post("/api/team/meetings", headers=HDR, json={})
    m = c2.get("/api/team").get_json()["meeting"]
    assert m["status"] == "failed" and "without a usable idea" in m["error"]


def test_a_model_whose_daily_allowance_is_gone_is_skipped_until_tomorrow(monkeypatch):
    from datetime import datetime, timezone
    tried = []

    class R:
        def __init__(self, code, text):
            self.status_code, self.text = code, text

        def json(self):
            return {"candidates": [{"content": {"parts": [{"text": "On it."}]}}]}

    def post(url, json=None, headers=None, timeout=None):
        model = url.split("/models/")[1].split(":")[0]
        tried.append(model)
        assert ("thinkingConfig" in json["generationConfig"]) == model.startswith("gemini-2.5")
        return R(200, "") if model == "gemini-flash-lite-latest" else R(429, '{"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"}')

    monkeypatch.setattr("app.teamroom.requests.post", post)
    room = TeamRoom(None, None, {"name": "pixel", "tagline": "", "banned_phrases": []}, api_key="k", sleep=lambda s: None,
                    clock=lambda: datetime(2026, 11, 28, 12, tzinfo=timezone.utc))
    assert room._ask("s", "p") == "On it."
    assert tried == ["gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-flash-lite-latest"]
    tried.clear()
    assert room._ask("s", "p") == "On it." and tried == ["gemini-flash-lite-latest"]          # the spent ones are not asked again
    monkeypatch.setattr("app.teamroom.requests.post", lambda *a, **k: R(429, "PerDay"))
    room._spent.clear()
    assert room._ask("s", "p") is None and room._reason().startswith("Gemini's free daily limit")


def test_one_meeting_at_a_time_and_a_leftover_one_is_closed(make_app):
    app = make_app()
    store = app.extensions["hq"]["store"]
    mid = store.create_meeting("left running")
    c = local(app)
    r = c.post("/api/team/meetings", headers=HDR, json={})
    assert r.status_code == 400 and "already in a meeting" in r.get_json()["error"]
    app.extensions["hq"]["team"].recover()
    assert store.get_meeting(mid)["status"] == "failed"
    assert c.post("/api/team/meetings", headers=HDR, json={}).status_code == 202


def test_the_morning_meeting_runs_once_a_day_only_when_switched_on(make_app, clock):
    app = make_app()
    team, c = app.extensions["hq"]["team"], local(app)
    assert team.maybe_auto() is None                                           # off by default
    assert c.post("/api/team/auto", headers=HDR, json={"on": True}).get_json()["auto"] is True
    from datetime import datetime, timezone
    early = datetime(2026, 11, 28, 23, 0, tzinfo=timezone.utc)                 # 07:00 Manila: too early
    assert team.maybe_auto(early) is None
    morning = datetime(2026, 11, 29, 0, 30, tzinfo=timezone.utc)               # 08:30 Manila
    assert team.maybe_auto(morning) is not None
    assert team.maybe_auto(morning) is None                                    # once a day


def test_series_are_found_in_titles():
    assert find_series(["Stick man part 2: the giant's rematch", "Part 1 of x"]) == {
        "base": "Stick man", "part": 2, "title": "Stick man part 2: the giant's rematch"}
    assert find_series(["A stranger offered me robux"]) is None


def test_gemini_key_goes_only_in_the_header(monkeypatch, tmp_path):
    sent = []

    class R:
        status_code = 200

        def json(self):
            return {"candidates": [{"content": {"parts": [{"text": "Fine by me."}]}}]}

    monkeypatch.setattr("app.teamroom.requests.post", lambda url, json=None, headers=None, timeout=None: sent.append((url, headers)) or R())
    room = TeamRoom(None, None, {"name": "pixel", "tagline": "", "banned_phrases": []}, api_key="team-secret")
    assert room._ask("system", "prompt") == "Fine by me."
    assert "team-secret" not in sent[0][0] and sent[0][1]["x-goog-api-key"] == "team-secret"


def test_the_owner_can_bring_an_idea_for_the_team_to_discuss(make_app):
    gen, calls = fake_team(GOOD)
    c = local(make_app(GENERATE_TEAM=gen))
    idea = "A Roblox story where a noob secretly becomes the best builder"
    assert c.post("/api/team/meetings", headers=HDR, json={"pitch": idea}).status_code == 202
    m = c.get("/api/team").get_json()["meeting"]
    assert m["pitch"] == idea and m["topic"] == "What do you think of my idea?"
    assert m["talk"][0] == {**m["talk"][0], "agent": "owner", "name": "You", "kind": "owner", "text": idea}
    turns = [p for s, p, j in calls if not j]
    assert all(idea in p for p in turns)                                         # every agent sees the owner's idea
    assert "React to the owner's idea" in turns[1] and "second opinion on the owner's idea" in turns[4]
    closing = next(p for s, p, j in calls if j)
    assert "The first idea must be the owner's own idea" in closing


def test_a_rules_meeting_about_the_owners_idea_puts_it_first(make_app):
    c = local(make_app())
    c.post("/api/team/meetings", headers=HDR, json={"pitch": "A stick man who builds a rocket out of school chairs"})
    s = c.get("/api/team").get_json()
    assert s["meeting"]["status"] == "done"
    assert s["ideas"][0]["from"] == "owner" and s["ideas"][0]["from_name"] == "You"
    assert s["ideas"][0]["title"].startswith("A stick man who builds a rocket")
    judge = next(t["text"] for t in s["meeting"]["talk"] if t["agent"] == "judge")
    assert "doesn't break any of our rules" in judge
