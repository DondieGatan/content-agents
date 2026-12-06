"""release.py: it merges a branch only when everything is in order, and changes nothing without --go."""
import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import release  # noqa: E402


def run(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path, monkeypatch):
    remote, work = tmp_path / "remote.git", tmp_path / "work"
    run(tmp_path, "init", "--bare", "-b", "main", str(remote))
    run(tmp_path, "clone", str(remote), str(work))
    for k, v in (("user.name", "t"), ("user.email", "t@example.com"), ("commit.gpgsign", "false")):
        run(work, "config", k, v)
    (work / "a.txt").write_text("1")
    run(work, "add", "."), run(work, "commit", "-m", "first"), run(work, "push", "origin", "HEAD:main")
    run(work, "checkout", "-b", "feature")
    (work / "b.txt").write_text("2")
    run(work, "add", "."), run(work, "commit", "-m", "second"), run(work, "push", "-u", "origin", "feature")
    monkeypatch.chdir(work)
    return work


def test_a_pushed_branch_that_main_can_fast_forward_to_is_ready(repo):
    assert release.problems("feature") == []


def test_it_says_what_is_wrong(repo):
    (repo / "c.txt").write_text("dirty")
    run(repo, "add", ".")
    assert any("uncommitted" in p for p in release.problems("feature"))
    assert any("no branch" in p for p in release.problems("nope"))


def test_an_unpushed_branch_and_a_main_that_moved_on_are_refused(repo):
    run(repo, "checkout", "-q", "main")
    (repo / "m.txt").write_text("m")
    run(repo, "add", "."), run(repo, "commit", "-m", "main moved"), run(repo, "push", "origin", "main")
    run(repo, "checkout", "-q", "feature")
    assert any("fast-forwarded" in p for p in release.problems("feature"))
    (repo / "d.txt").write_text("d")
    run(repo, "add", "."), run(repo, "commit", "-m", "unpushed")
    assert any("differs from origin" in p for p in release.problems("feature"))


def test_without_go_nothing_changes(repo, capsys):
    before = subprocess.run(["git", "rev-parse", "main"], capture_output=True, text=True).stdout
    assert release.main(["feature"]) == 0
    assert subprocess.run(["git", "rev-parse", "main"], capture_output=True, text=True).stdout == before
    assert "nothing changed" in capsys.readouterr().out
