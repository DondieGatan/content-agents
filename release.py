"""Merge a finished branch into main the same safe way every time: fast-forward only, after the quick tests pass, then push.

    python release.py <branch>            shows what would happen and checks everything, changes nothing
    python release.py <branch> --go       does it: tests, fast-forward main, push main

It refuses when the working tree is not clean, when the branch is not pushed, when main cannot be fast-forwarded (main moved on: rebase or
merge main into the branch first) or when the quick tests (pytest -m "not slow") fail. It never force-pushes and never deletes a branch."""
import subprocess
import sys


def git(*args, check=True):
    r = subprocess.run(["git", *args], capture_output=True, text=True)
    if check and r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {(r.stderr or r.stdout).strip()}")
    return r.stdout.strip()


def problems(branch: str) -> list:
    found = []
    if git("status", "--porcelain"):
        found.append("the working tree has uncommitted changes")
    if git("rev-parse", "--verify", "--quiet", branch, check=False) == "":
        return found + [f"there is no branch called {branch}"]
    git("fetch", "-q")
    if git("rev-parse", "--verify", "--quiet", f"origin/{branch}", check=False) == "":
        found.append(f"{branch} is not pushed to origin")
    elif git("rev-parse", branch) != git("rev-parse", f"origin/{branch}"):
        found.append(f"{branch} differs from origin/{branch}: push it first")
    if subprocess.run(["git", "merge-base", "--is-ancestor", "main", branch]).returncode != 0:
        found.append(f"main cannot be fast-forwarded to {branch}: main has commits the branch does not")
    return found


def main(argv) -> int:
    if not argv or argv[0].startswith("-"):
        print(__doc__)
        return 2
    branch, go = argv[0], "--go" in argv
    bad = problems(branch)
    if bad:
        print("Not ready:\n- " + "\n- ".join(bad))
        return 1
    ahead = git("log", "--oneline", f"main..{branch}")
    print(f"Ready: main would move to {git('rev-parse', '--short', branch)} with:\n{ahead}")
    if not go:
        print("\n(nothing changed; add --go to do it)")
        return 0
    print("\nRunning the quick tests...", flush=True)
    if subprocess.run([sys.executable, "-m", "pytest", "-q", "-m", "not slow"]).returncode != 0:
        print("The tests failed: nothing was merged.")
        return 1
    git("checkout", "main")
    git("merge", "--ff-only", branch)
    git("push", "origin", "main")
    print(f"main is now at {git('rev-parse', '--short', 'main')} and pushed.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
