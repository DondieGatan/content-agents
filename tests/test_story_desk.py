"""Story requests sent on WhatsApp: Claude writes the part, Agent HQ checks, previews, draws and submits it, and nothing is ever posted."""
import json

import pytest
from PIL import Image

from app import wa_brain
from app.story_desk import REVIEW, StoryDesk, effort_flag, keep_stories, plain_error, restore_stories, story_so_far
from tests.test_whatsapp_brain import body, linked, replies, say


def part_entry(n, text="Words."):
    return {"part": n, "title": f"PART {n}: x", "post_title": f"Part {n}: x", "scene": f"part{n}.py", "impacts": [], "brief": "b",
            "shots": [{"shot": "a", "text": text}], "posting": {"youtube": {"title": "t", "description": "d"}, "tiktok": {"caption": "c"}}}


@pytest.fixture
def project(tmp_path):
    root = tmp_path / "project"
    folder = root / "stories" / "best_friend"
    folder.mkdir(parents=True)
    (folder / "series.json").write_text(json.dumps({"series": "best_friend", "voice": "am_adam", "parts": [part_entry(1), part_entry(2)]}), encoding="utf-8")
    (folder / "part1.py").write_text("SHOTS = {'a': a}\n", encoding="utf-8")
    (folder / "part2.py").write_text("SHOTS = {'a': a}\n", encoding="utf-8")
    (folder / "world.py").write_text("WORLD = 1\n", encoding="utf-8")
    return root


class FakeClaude:
    """Writes part 3 the way Claude would: an entry in series.json and a scene file."""

    def __init__(self, root, mess=None, new_file=False):
        self.root, self.calls, self.problem, self.locked, self.mess, self.new_file = root, [], "", (), mess, new_file
        self.review_answer = "OK, nothing overlaps."

    def ready(self):
        return self.problem

    def __call__(self, prompt, apply, session=""):
        self.calls.append(prompt)
        folder = self.root / "stories" / "best_friend"
        if prompt.startswith("The owner wrote") and self.new_file:       # the way the short prompt asks: series.json is never opened
            (folder / "new_part.json").write_text(json.dumps(part_entry(3)), encoding="utf-8")
            (folder / "part3.py").write_text("SHOTS = {'a': a}\n", encoding="utf-8")
            return "PART 3: x. Jay wins.", "session-1"
        if prompt.startswith("The owner wrote"):
            data = json.loads((folder / "series.json").read_text(encoding="utf-8"))
            data["parts"].append(part_entry(3))
            if self.mess:
                data["parts"][0]["shots"][0]["text"] = "Changed after it was posted."
            (folder / "series.json").write_text(json.dumps(data), encoding="utf-8")
            (folder / "part3.py").write_text("SHOTS = {'a': a}\n", encoding="utf-8")
            return "PART 3: x. Jay wins.", "session-1"
        if prompt.startswith("Agent HQ drew"):
            assert (self.root / "stories" / REVIEW / "job1.jpg").is_file()           # Claude can read the sheet
            return self.review_answer, session
        return "Fixed.", session


class Steps:
    """Stands in for `python -m app.story`: records each call, and answers like the real one."""

    def __init__(self, root, check=("ready",), fail=None):
        self.root, self.calls, self.check, self.fail = root, [], list(check), fail or {}

    def __call__(self, args, limit):
        self.calls.append(args[2])
        if args[2] in self.fail:
            return 1, self.fail[args[2]]
        if args[2] == "check":
            out = self.check.pop(0) if len(self.check) > 1 else self.check[0]
            return (0 if out == "ready" else 1), out
        if args[2] == "voice":
            return 0, "a 7.0s\nb 6.5s"
        if args[2] == "stills":
            paths = []
            for name in ("a", "b"):
                p = self.root / f"{name}.jpg"
                Image.new("RGB", (1470, 640), "grey").save(p)
                paths.append(str(p))
            return 0, "\n".join(paths)
        if args[2] == "video":
            return 0, "seconds 70.9 video.mp4"
        return 0, "post 50"


def setup(tmp_path, clock, project, claude=None, steps=None):
    hub, bot, http, _ = linked(tmp_path, clock)
    desk = bot.story_desk
    desk.root, desk.stories = project, project / "stories"
    desk.backups = tmp_path / "story_backups"
    desk.runner = claude or FakeClaude(project)
    desk.steps = steps or Steps(project)
    return desk, bot, http


def series_parts(project):
    return [p["part"] for p in json.loads((project / "stories" / "best_friend" / "series.json").read_text(encoding="utf-8"))["parts"]]


@pytest.mark.parametrize("text, new", [
    ("make the continuation of the story", False),
    ("Make the next part of the story", False),
    ("make part 7", False),
    ("make the part 3 of the roblox series of in this town", False),
    ("make the part 3 of in this town", False),
    ("In this town, Part 3", False),
    ("Roblox part 3 in this town", False),
    ("continue the story", False),
    ("next part", False),
    ("story: Jay and Kai find the old server", False),
    ("new story: a haunted school", True),
])
def test_what_counts_as_a_story_request(text, new):
    act = wa_brain.rule_intent(text)
    assert act["do"] == "story" and act["new"] is new and act["request"]


@pytest.mark.parametrize("text, request_", [("story", ""), ("story status", "status"), ("story retry", "retry"), ("story again", "retry"), ("story cancel", "cancel")])
def test_the_short_story_words_ask_where_it_is_or_retry(text, request_):
    assert wa_brain.rule_intent(text) == {"do": "story", "request": request_, "new": False}


def test_everyday_commands_are_not_taken_for_story_requests():
    assert wa_brain.rule_intent("make a video about a story of a cat")["do"] == "make_video"
    assert wa_brain.rule_intent("approve 14")["do"] == "approve"
    assert wa_brain.check_ai({"do": "story"}, {}) is None                 # the model can never start half an hour of work by guessing


def test_a_part_is_written_checked_previewed_drawn_and_submitted_and_nothing_is_posted(tmp_path, clock, project):
    desk, bot, http = setup(tmp_path, clock, project)
    say(bot, "make the next part of the story")
    assert "Story request 1 noted" in body(replies(http)[-1])
    desk.work()
    assert series_parts(project) == [1, 2, 3] and desk.jobs()[0]["state"] == "written"
    assert desk.runner.locked == ("best_friend/part1.py", "best_friend/part2.py", "best_friend/world.py")
    desk.work()
    job = desk.jobs()[0]
    assert job["state"] == "done" and job["post"] == 50
    assert desk.steps.calls == ["check", "voice", "stills", "video", "submit"]
    done = body(replies(http)[-1])
    assert "Part 3 of best_friend is made: post #50" in done and "waits for your OK" in done
    assert not (project / "stories" / REVIEW).exists()                     # the review picture is cleaned away


def test_the_owners_own_words_are_what_claude_is_asked_to_follow(tmp_path, clock, project):
    desk, bot, http = setup(tmp_path, clock, project)
    say(bot, "story: Jay finds a second phone under his bed")
    desk.work()
    assert "second phone under his bed" in desk.runner.calls[0] and "part 3" in desk.runner.calls[0]


def test_what_claude_does_to_a_part_that_is_already_posted_is_undone(tmp_path, clock, project):
    desk, bot, http = setup(tmp_path, clock, project, claude=FakeClaude(project, mess=True))
    say(bot, "next part")
    desk.work()
    data = json.loads((project / "stories" / "best_friend" / "series.json").read_text(encoding="utf-8"))
    assert data["parts"][0]["shots"][0]["text"] == "Words." and [p["part"] for p in data["parts"]] == [1, 2, 3]


def test_a_part_that_is_not_ready_gets_two_fixes_then_everything_is_put_back(tmp_path, clock, project):
    steps = Steps(project, check=("shot 'a' has no words",))
    desk, bot, http = setup(tmp_path, clock, project, steps=steps)
    say(bot, "next part")
    desk.work()
    job = desk.jobs()[0]
    assert job["state"] == "failed" and "not ready" in body(replies(http)[-1]) and "Nothing was changed" in body(replies(http)[-1])
    assert series_parts(project) == [1, 2] and not (project / "stories" / "best_friend" / "part3.py").exists()
    assert sum(c.startswith("Agent HQ checked") for c in desk.runner.calls) == 2


def test_one_fix_is_enough_when_the_second_check_is_ready(tmp_path, clock, project):
    desk, bot, http = setup(tmp_path, clock, project, steps=Steps(project, check=("shot 'a' has no words", "ready")))
    say(bot, "next part")
    desk.work()
    assert desk.jobs()[0]["state"] == "written" and series_parts(project) == [1, 2, 3]


def test_a_failed_drawing_keeps_the_script_and_retry_draws_again(tmp_path, clock, project):
    steps = Steps(project, fail={"video": "Blender drew 3 pictures"})
    desk, bot, http = setup(tmp_path, clock, project, steps=steps)
    say(bot, "next part")
    desk.work()
    desk.work()
    assert desk.jobs()[0]["state"] == "failed" and "story retry" in body(replies(http)[-1])
    assert series_parts(project) == [1, 2, 3]                               # the script stays
    steps.fail = {}
    say(bot, "story retry")
    desk.work()
    assert desk.jobs()[0]["state"] == "done"


class FlakyVideo(Steps):
    """The video step crashes once (a bug in the part's script), then works."""

    def __call__(self, args, limit):
        if args[2] == "video" and "video" not in self.fail and not getattr(self, "crashed", False):
            self.crashed = True
            self.calls.append("video")
            return 1, 'File "x/story/toys.py", line 498, in mix\r\nTypeError: \'float\' object is not iterable'
        return super().__call__(args, limit)


def test_a_bug_in_the_script_is_fixed_by_claude_and_the_drawing_goes_on(tmp_path, clock, project):
    steps = FlakyVideo(project)
    desk, bot, http = setup(tmp_path, clock, project, steps=steps)
    say(bot, "next part")
    desk.work()
    desk.work()
    job = desk.jobs()[0]
    assert job["state"] == "done" and steps.calls.count("video") == 2
    assert any(c.startswith("Agent HQ was drawing the video") and "TypeError" in c for c in desk.runner.calls)
    assert any("Drawing hit a bug" in body(m) for m in replies(http))


def test_a_blender_failure_is_told_in_one_plain_line():
    raw = 'File "D:\\a\\app\\blender\\story\\toys.py", line 498, in mix\r\r\n    return tuple(...)\r\r\nTypeError: \'float\' object is not iterable'
    assert plain_error(raw) == "TypeError: 'float' object is not iterable (toys.py line 498)"
    assert plain_error("") == "no details"


def test_claude_that_is_not_signed_in_is_explained_and_nothing_starts(tmp_path, clock, project):
    desk, bot, http = setup(tmp_path, clock, project)
    desk.runner.problem = "Claude Code on this computer is not signed in."
    say(bot, "next part")
    assert desk.jobs() == [] and "not signed in" in body(replies(http)[-1])


def test_only_the_admin_may_ask(tmp_path, clock, project):
    desk, bot, http = setup(tmp_path, clock, project)
    bot._is_admin = lambda user_id: False
    say(bot, "next part")
    assert desk.jobs() == [] and "Only the admin" in body(replies(http)[-1])


def test_a_bad_review_never_stops_the_video(tmp_path, clock, project):
    class Broken(FakeClaude):
        def __call__(self, prompt, apply, session=""):
            if prompt.startswith("Agent HQ drew"):
                raise RuntimeError("never mind")
            return super().__call__(prompt, apply, session)
    desk, bot, http = setup(tmp_path, clock, project, claude=Broken(project))
    say(bot, "next part")
    desk.work()
    desk.work()
    assert desk.jobs()[0]["state"] == "done"


def test_when_the_review_fixes_something_the_part_is_checked_again(tmp_path, clock, project):
    claude = FakeClaude(project)
    claude.review_answer = "FIXED: moved Kai away from Jay"
    desk, bot, http = setup(tmp_path, clock, project, claude=claude)
    say(bot, "next part")
    desk.work()
    desk.work()
    assert desk.steps.calls == ["check", "voice", "stills", "check", "video", "submit"]


def test_a_stopped_job_is_picked_up_again_and_the_story_is_not_restarted_while_one_is_drawn(tmp_path, clock, project):
    desk, bot, http = setup(tmp_path, clock, project)
    say(bot, "next part")
    desk.work()
    job = desk.jobs()[0]
    job["state"] = "drawing"
    desk._save(job)
    assert desk.busy()
    desk.recover()                                                          # Agent HQ restarted in the middle of drawing
    assert desk.jobs()[0]["state"] == "written" and not desk.busy()


def test_restoring_puts_stories_back_exactly(tmp_path, project):
    stories, kept = project / "stories", tmp_path / "kept"
    keep_stories(stories, kept)
    (stories / "best_friend" / "part1.py").write_text("changed\n", encoding="utf-8")
    (stories / "best_friend" / "new.py").write_text("new\n", encoding="utf-8")
    (stories / REVIEW).mkdir()
    (stories / REVIEW / "x.jpg").write_bytes(b"x")
    restore_stories(stories, kept)
    assert (stories / "best_friend" / "part1.py").read_text(encoding="utf-8") == "SHOTS = {'a': a}\n"
    assert not (stories / "best_friend" / "new.py").exists() and not (stories / REVIEW).exists()


def test_the_story_runner_can_only_write_inside_stories():
    from app.story_desk import StoryClaude
    claude = StoryClaude()
    claude.locked = ("best_friend/part1.py",)
    cmd = claude.command(True, "")
    allowed = cmd[cmd.index("--allowedTools") + 1]
    assert "Edit(./stories/**)" in allowed and "Write(./stories/**)" in allowed and "Bash" not in allowed
    deny = json.loads(cmd[cmd.index("--settings") + 1])["permissions"]["deny"]
    assert "Edit(./stories/best_friend/part1.py)" in deny and "Read(./.env)" in deny and "Read(./data/**)" in deny
    assert cmd[cmd.index("--permission-mode") + 1] == "dontAsk"


# ---- fewer tokens: a thinking-effort setting and a short story-so-far instead of the whole series.json -------------------------------
def test_story_effort_defaults_to_medium_and_can_be_changed_or_switched_off(monkeypatch):
    monkeypatch.delenv("STORY_EFFORT", raising=False)
    assert effort_flag() == ["--effort", "medium"]
    monkeypatch.setenv("STORY_EFFORT", "LOW")
    assert effort_flag() == ["--effort", "low"]
    for off in ("off", "", "fast", "none"):
        monkeypatch.setenv("STORY_EFFORT", off)
        assert effort_flag() == []                                       # Claude Code's own default is left alone


def test_the_story_so_far_is_short_and_keeps_the_last_part_whole(tmp_path):
    folder = tmp_path / "s"
    folder.mkdir()
    parts = [{**part_entry(n), "brief": f"what happened in part {n} " + "x" * 900} for n in range(1, 9)]
    (folder / "series.json").write_text(json.dumps({"series": "s", "voice": "v", "parts": parts}), encoding="utf-8")
    story_so_far(folder)
    text = (folder / "story_so_far.md").read_text(encoding="utf-8")
    assert "Part 1 (PART 1: x): what happened in part 1" in text and "Part 7 (" in text
    assert text.count("x" * 900) == 1 and text.count("x" * 401) == 2     # earlier parts are cut short: only the last one is whole
    assert "## Part 8, the last one, in full" in text and '"post_title": "Part 8: x"' in text
    assert len(text) < len((folder / "series.json").read_text(encoding="utf-8")) * 0.6


def test_claude_writes_the_entry_to_its_own_file_and_never_has_to_open_series_json(tmp_path, clock, project):
    desk, bot, http = setup(tmp_path, clock, project, claude=FakeClaude(project, new_file=True))
    say(bot, "make the next part of the story")
    desk.work()
    folder = project / "stories" / "best_friend"
    prompt = desk.runner.calls[0]
    assert "story_so_far.md" in prompt and "Do NOT open series.json" in prompt and "new_part.json" in prompt
    assert (folder / "story_so_far.md").is_file()
    assert series_parts(project) == [1, 2, 3] and desk.jobs()[0]["state"] == "written"
    assert not (folder / "new_part.json").exists()                       # merged, then removed
    desk.work()
    assert desk.jobs()[0]["state"] == "done"


def test_a_broken_new_part_file_fails_the_job_and_puts_everything_back(tmp_path, clock, project):
    class Broken(FakeClaude):
        def __call__(self, prompt, apply, session=""):
            out = super().__call__(prompt, apply, session)
            if prompt.startswith("The owner wrote"):
                (self.root / "stories" / "best_friend" / "new_part.json").write_text("{not json", encoding="utf-8")
            return out

    desk, bot, http = setup(tmp_path, clock, project, claude=Broken(project, new_file=True))
    say(bot, "make the next part of the story")
    desk.work()
    assert desk.jobs()[0]["state"] == "failed" and "not valid JSON" in desk.jobs()[0]["error"]
    assert series_parts(project) == [1, 2] and not (project / "stories" / "best_friend" / "part3.py").exists()
