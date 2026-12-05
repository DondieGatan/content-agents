"""Suggestions about Agent HQ sent on WhatsApp: Claude plans, the owner says yes, and only then are files changed."""
import json
import subprocess
import time

import pytest

from app import dev_desk, wa_brain
from tests.test_hub import FakeWhatsApp, make_hub
from tests.test_whatsapp_brain import body, linked, replies, say


class FakeClaude:
    def __init__(self, root, plan="I would make the captions bigger.\nCHANGE: yes", edit=None):
        self.root, self.plan, self.calls = root, plan, []
        self.edit = edit or (lambda: (root / "app.py").write_text("SIZE = 80\n", encoding="utf-8"))
        self.problem = ""

    def ready(self):
        return self.problem

    def __call__(self, prompt, apply, session=""):
        self.calls.append((prompt, apply, session))
        if apply:
            self.edit()
            return "Captions are bigger now.", session
        return self.plan, "session-1"


@pytest.fixture
def project(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    (root / "app.py").write_text("SIZE = 60\n", encoding="utf-8")
    (root / ".gitignore").write_text("data/\n.env\n", encoding="utf-8")
    (root / ".env").write_text("SECRET=1\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    return root


def setup(tmp_path, clock, project, claude=None, passes=True, restarts=None):
    hub, bot, http, _ = linked(tmp_path, clock)
    desk = bot.desk
    desk.root, desk.runner = project, claude or FakeClaude(project)
    desk.tester = lambda: (passes, "3 passed" if passes else "1 failed")
    desk.restart = (lambda: restarts.append(1)) if restarts is not None else None
    return desk, bot, http


def press(bot, data):
    say(bot, "", kind="interactive", interactive={"button_reply": {"id": data}})


def size(project):
    return (project / "app.py").read_text(encoding="utf-8")


@pytest.mark.parametrize("text, request_", [
    ("claude make the captions bigger", "make the captions bigger"),
    ("Claude, the video is too dark", "the video is too dark"),
    ("fix: the captions cover the faces", "the captions cover the faces"),
    ("Suggestion: add a dark mode", "add a dark mode"),
    ("claude", ""),
    ("claude status", ""),
])
def test_what_counts_as_a_request_about_the_app(text, request_):
    assert wa_brain.rule_intent(text) == {"do": "system", "request": request_}


def test_everyday_commands_are_not_taken_for_requests():
    assert wa_brain.rule_intent("fix the title of the video")["do"] == "change"
    assert wa_brain.rule_intent("any suggestions?")["do"] == "ideas"
    assert wa_brain.rule_intent("make a video about claude monet")["do"] == "make_video"


def test_nothing_changes_before_the_yes(tmp_path, clock, project):
    desk, bot, http = setup(tmp_path, clock, project)
    say(bot, "claude make the captions bigger")
    assert "nothing changes until you say yes" in body(replies(http)[-1])
    desk.work()
    asked = replies(http)[-1]
    assert asked["type"] == "interactive" and "bigger" in body(asked) and "CHANGE:" not in body(asked)
    assert [b["reply"]["id"] for b in asked["interactive"]["action"]["buttons"]] == ["dv|ok|1", "dv|no|1"]
    desk.work()                                                     # waiting for the yes: nothing more happens
    assert size(project) == "SIZE = 60\n" and [c[1] for c in desk.runner.calls] == [False]


@pytest.mark.parametrize("yes", ["button", "words"])
def test_after_the_yes_it_changes_tests_and_reports(tmp_path, clock, project, yes):
    restarts = []
    desk, bot, http = setup(tmp_path, clock, project, restarts=restarts)
    say(bot, "claude make the captions bigger")
    desk.work()
    press(bot, "dv|ok|1") if yes == "button" else say(bot, "yes")
    desk.work()
    assert size(project) == "SIZE = 80\n" and desk.job(1)["state"] == "done"
    assert desk.runner.calls[-1][1:] == (True, "session-1")          # the same conversation that made the plan
    told = body(replies(http)[-1])
    assert "tests pass" in told and "app.py" in told and "Nothing was committed" in told and restarts == [1]


def test_no_means_no(tmp_path, clock, project):
    desk, bot, http = setup(tmp_path, clock, project)
    say(bot, "claude make the captions bigger")
    desk.work()
    say(bot, "no")
    desk.work()
    assert size(project) == "SIZE = 60\n" and desk.job(1)["state"] == "cancelled"
    press(bot, "dv|ok|1")                                            # a late tap on the old button does nothing
    desk.work()
    assert size(project) == "SIZE = 60\n"


def test_a_day_old_plan_is_not_carried_out(tmp_path, clock, project):
    desk, bot, http = setup(tmp_path, clock, project)
    say(bot, "claude make the captions bigger")
    desk.work()
    desk.clock = lambda: time.time() + 3 * 24 * 3600
    press(bot, "dv|ok|1")
    desk.work()
    assert size(project) == "SIZE = 60\n" and desk.job(1)["state"] == "cancelled"


def test_failing_tests_put_every_file_back(tmp_path, clock, project):
    def edit():
        (project / "app.py").write_text("broken(\n", encoding="utf-8")
        (project / "new.py").write_text("x = 1\n", encoding="utf-8")
    restarts = []
    desk, bot, http = setup(tmp_path, clock, project, claude=FakeClaude(project, edit=edit), passes=False, restarts=restarts)
    say(bot, "fix: captions")
    desk.work()
    say(bot, "yes")
    desk.work()
    assert size(project) == "SIZE = 60\n" and not (project / "new.py").exists()
    assert desk.job(1)["state"] == "failed" and "put every file back" in body(replies(http)[-1]) and not restarts
    assert (desk.backups / "1" / "undone" / "new.py").exists()


def test_the_backup_never_holds_secrets(tmp_path, project):
    names = set(dev_desk.snapshot(project, tmp_path / "backup"))
    assert names == {"app.py", ".gitignore"}


def test_a_question_gets_an_answer_and_no_buttons(tmp_path, clock, project):
    desk, bot, http = setup(tmp_path, clock, project, claude=FakeClaude(project, plan="Captions are set in montage.py.\nCHANGE: no"))
    say(bot, "claude where are the captions set?")
    desk.work()
    last = replies(http)[-1]
    assert last["type"] == "text" and "montage.py" in body(last) and desk.job(1)["state"] == "answered"


def test_it_says_why_when_claude_code_is_not_ready(tmp_path, clock, project):
    claude = FakeClaude(project)
    claude.problem = "Claude Code is not signed in."
    desk, bot, http = setup(tmp_path, clock, project, claude=claude)
    say(bot, "claude make the captions bigger")
    assert "not signed in" in body(replies(http)[-1]) and desk.jobs() == []


def test_a_message_nobody_understands_can_be_handed_to_claude(tmp_path, clock, project):
    desk, bot, http = setup(tmp_path, clock, project)
    bot._do_unknown("971500000001", 1, None, {"do": "unknown", "full": "the colours feel off lately"})
    offer = replies(http)[-1]
    assert offer["interactive"]["action"]["buttons"][0]["reply"]["id"] == "dv|send|0"
    press(bot, "dv|send|0")
    assert desk.job(1)["request"] == "the colours feel off lately"


def test_only_the_admin_may_ask(tmp_path, clock, project):
    desk, bot, http = setup(tmp_path, clock, project)
    bot._is_admin = lambda user_id: False
    say(bot, "claude delete everything")
    press(bot, "dv|ok|1")
    assert desk.jobs() == [] and "Only the admin" in body(replies(http)[-1])


def test_tests_never_start_the_real_claude(tmp_path, clock):
    hub = make_hub(tmp_path, clock, WHATSAPP_HTTP=FakeWhatsApp())
    assert hub.whatsapp.desk.runner is None


def test_claude_is_locked_down(monkeypatch, tmp_path):
    monkeypatch.setattr(dev_desk, "find_claude", lambda: "claude.exe")
    claude = dev_desk.ClaudeCode(tmp_path)
    check, apply = claude.command(False), claude.command(True, "abc")
    assert check[check.index("--tools") + 1] == "Read,Grep,Glob"                       # the plan step cannot change anything
    assert apply[apply.index("--tools") + 1] == "Read,Grep,Glob,Edit,Write"            # and neither step can run commands
    assert "--restricted" in check and "--restricted" in apply and apply[-2:] == ["--resume", "abc"]
    deny = json.loads(apply[apply.index("--settings") + 1])["permissions"]["deny"]
    assert {"Read(./data/**)", "Read(./.env)", "Edit(./app/dev_desk.py)"} <= set(deny)


def test_claude_gets_no_keys_and_an_api_key_sign_in_is_refused(monkeypatch, tmp_path):
    for name in ("GEMINI_API_KEY", "WHATSAPP_TOKEN", "WHATSAPP_APP_SECRET", "ANTHROPIC_API_KEY", "CLAUDE_CODE_SESSION_ID"):
        monkeypatch.setenv(name, "x")
    assert not [k for k in dev_desk.clean_env() if "KEY" in k or "TOKEN" in k or "SECRET" in k or k.startswith(("CLAUDE", "ANTHROPIC"))]
    monkeypatch.setattr(dev_desk, "find_claude", lambda: "claude.exe")

    def signed_in_as(who):
        return lambda *a, **kw: subprocess.CompletedProcess(a, 0, json.dumps(who).encode(), b"")
    paid = {"loggedIn": True, "authMethod": "api_key", "subscriptionType": None}
    assert "API key would cost money" in dev_desk.ClaudeCode(tmp_path, run=signed_in_as(paid)).ready()
    plan = {"loggedIn": True, "authMethod": "claude.ai", "subscriptionType": "pro"}
    assert dev_desk.ClaudeCode(tmp_path, run=signed_in_as(plan)).ready() == ""
