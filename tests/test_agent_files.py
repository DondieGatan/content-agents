"""The agent files that Claude Code reads must stay in step with the agents the app draws."""
import os
import re

from app.agents import AGENTS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_every_agent_has_a_claude_code_file_with_clear_boundaries():
    for a in AGENTS:
        text = open(os.path.join(ROOT, ".claude", "agents", f"{a['key']}.md"), encoding="utf-8").read()
        front = re.match(r"---\nname: (\w+)\ndescription: .+\ntools: .+\n---\n", text)
        assert front and front.group(1) == a["key"], a["key"]
        for heading in ("## I can do on my own", "## I must ask the owner first", "## Never"):
            assert heading in text, f"{a['key']} is missing {heading}"


def test_the_agent_boundaries_in_the_app_match_the_files():
    norm = lambda t: " ".join(re.findall(r"[a-z0-9]+", t.lower()))
    for a in AGENTS:
        text = norm(open(os.path.join(ROOT, ".claude", "agents", f"{a['key']}.md"), encoding="utf-8").read())
        for item in a["ask"]:
            lead = " ".join(norm(item).split()[:3])  # the first three words of every "ask first" item must be in the agent's file
            assert lead in text, f"{a['key']}: {item!r} is not in its file"


def test_the_skill_and_project_instructions_exist():
    assert os.path.exists(os.path.join(ROOT, ".claude", "skills", "caption-style", "SKILL.md"))
    assert "Rules that must never break" in open(os.path.join(ROOT, "CLAUDE.md"), encoding="utf-8").read()
