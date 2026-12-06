"""Suggestions about Agent HQ itself, written on WhatsApp, are looked at by Claude Code on this computer.

Two steps, and the second only after the owner says yes:
  check  Claude reads the code and answers with a plan. It has no tool that could change anything.
  apply  Claude edits the files. It cannot run commands (so no commit, push, post or delete), cannot open data/ or .env, and
         cannot edit this file. Agent HQ then runs the tests itself; if they fail, every file is put back as it was.

Only the admin's linked number can ask. It uses the Claude subscription Claude Code is signed in with, and refuses to run on a
pay-per-use API key."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path
from . import trace

ROOT = Path(__file__).resolve().parent.parent
KEEP_JOBS = 20
PLAN_LASTS = 24 * 3600
EVERY = 5                                  # seconds between looks at the list
CHECK_LIMIT, APPLY_LIMIT, TEST_LIMIT = 15 * 60, 25 * 60, 45 * 60
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_SECRET_NAME = re.compile(r"(?i)^(claude|anthropic)|key|token|secret|passw|authtoken|credential")

# what Claude may never open or change, whatever the request says
DENY = ["Read(./data/**)", "Read(./.env)", "Read(./.env.*)", "Edit(./data/**)", "Edit(./.env)", "Edit(./.env.*)", "Edit(./.git/**)",
        "Edit(./.claude/**)", "Edit(./app/dev_desk.py)", "Edit(./tests/test_dev_desk.py)",
        # sign-in, the front door and what starts Agent HQ: changed only at the computer
        "Edit(./app/security.py)", "Edit(./app/accounts.py)", "Edit(./app/hub.py)", "Edit(./app/envfile.py)", "Edit(./app/backup.py)", "Edit(./run.py)",
        "Edit(./autostart.py)", "Edit(./.gitignore)", "Edit(./tests/test_security.py)", "Edit(./tests/test_hub.py)"]

RULES = (
    "You are looking after this project (Agent HQ) for its owner, who wrote a request on WhatsApp. Your answer is read on a "
    "phone: plain text, short sentences, no tables, no code blocks, at most 900 characters. Keep to what was asked. Never open "
    "data/ or .env, never write keys, tokens or phone numbers, and do not weaken sign-in, the webhook signature check or the "
    "approval steps before posting. If the request needs something you cannot do here (posting, installing, paying, running "
    "commands), say so plainly."
)
CHECK_ASK = ("The owner wrote:\n<<<{request}>>>\n\nRead the code and answer with: what you found, then exactly what you would "
             "change (which files, what behaviour). Change nothing now. If nothing needs changing, or you need to know "
             "something first, say that.\nEnd with the line CHANGE: yes  if there is something to change if they agree, "
             "otherwise  CHANGE: no")
APPLY_ASK = ("The owner agreed. Make exactly the change you proposed, and add or update a test where it makes sense. Then say in "
             "a few short sentences what you changed and how they can see it.")


class DeskError(Exception):
    pass


def clean_env():
    """The child gets no keys or tokens, and none of a surrounding Claude session's settings: only the stored sign-in."""
    return {k: v for k, v in os.environ.items() if not _SECRET_NAME.search(k)}


def find_claude():
    named = os.environ.get("CLAUDE_EXE") or shutil.which("claude")
    if named and os.path.exists(named):
        return named
    found = []
    for base, pattern in ((os.environ.get("LOCALAPPDATA", ""), "Claude-Data/*/claude-code/*/*/claude.exe"),
                          (os.environ.get("APPDATA", ""), "Claude/claude-code/*/claude.exe")):
        if base:
            found += Path(base).glob(pattern)

    def version(p):
        return max((tuple(int(n) for n in part.split(".")) for part in p.parts if re.fullmatch(r"\d+(\.\d+)+", part)), default=())
    return str(max(found, key=version)) if found else ""


def python_exe():
    p = Path(sys.executable)
    return str(p.with_name("python.exe")) if p.name.lower() == "pythonw.exe" else str(p)


class ClaudeCode:
    """The real runner: Claude Code in print mode, locked down."""

    def __init__(self, root=ROOT, run=subprocess.run):
        self.root, self.run = Path(root), run

    def ready(self):
        """'' when it can be used, else what the owner has to do."""
        exe = find_claude()
        if not exe:
            return "Claude Code is not installed on this computer."
        try:
            out = self.run([exe, "auth", "status"], capture_output=True, timeout=60, env=clean_env(), creationflags=NO_WINDOW)
            who = json.loads(out.stdout.decode("utf-8", "replace"))
        except (OSError, ValueError, subprocess.SubprocessError):
            return "I could not check Claude Code's sign-in."
        if not who.get("loggedIn") or not who.get("subscriptionType"):
            return ("Claude Code on this computer is not signed in with your Claude subscription (an API key would cost money, so I "
                    "will not use it). On the computer, open PowerShell and sign in once: see README, 'Suggestions on WhatsApp'.")
        return ""

    def command(self, apply, session=""):
        tools = "Read,Grep,Glob,Edit,Write" if apply else "Read,Grep,Glob"
        cmd = [find_claude() or "claude", "-p", "--output-format", "json", "--model", os.environ.get("DEV_MODEL", "sonnet"),
               "--restricted", "--strict-mcp-config", "--tools", tools, "--allowedTools", tools,
               "--permission-mode", "acceptEdits" if apply else "dontAsk", "--permission-prompts", "none",
               "--settings", json.dumps({"permissions": {"deny": DENY}}), "--append-system-prompt", RULES]
        return cmd + (["--resume", session] if session else [])

    def __call__(self, prompt, apply, session=""):
        """Returns (answer, session id)."""
        try:
            out = self.run(self.command(apply, session), input=prompt.encode("utf-8"), capture_output=True, cwd=str(self.root),
                           timeout=APPLY_LIMIT if apply else CHECK_LIMIT, env=clean_env(), creationflags=NO_WINDOW)
        except subprocess.TimeoutExpired:
            raise DeskError("Claude took too long.") from None
        except OSError as exc:
            raise DeskError(f"Claude Code did not start: {exc}") from None
        text = out.stdout.decode("utf-8", "replace").strip()
        try:
            data = json.loads(text.splitlines()[-1])
        except (ValueError, IndexError):
            raise DeskError((text or out.stderr.decode("utf-8", "replace"))[:200] or "Claude gave no answer.") from None
        answer = str(data.get("result") or "").strip()
        if data.get("is_error") or not answer:
            raise DeskError(answer[:200] or "Claude could not finish.")
        return answer, str(data.get("session_id") or "")


def run_tests(root=ROOT):
    """Returns (passed, the last line of the test run)."""
    try:
        out = subprocess.run([python_exe(), "-m", "pytest", "tests", "-q"], cwd=str(root), capture_output=True, timeout=TEST_LIMIT,
                             env=clean_env(), creationflags=NO_WINDOW)
    except (OSError, subprocess.SubprocessError):
        return False, "the tests did not finish"
    lines = [ln for ln in out.stdout.decode("utf-8", "replace").splitlines() if ln.strip()]
    return out.returncode == 0, (lines[-1] if lines else "no test output")[:200]


# ---- remembering the files, to see what changed and to put them back --------------------------------------------------------
def project_files(root):
    """Every file of the project that git would keep (so never data/, .env or caches)."""
    out = subprocess.run(["git", "ls-files", "-z", "-co", "--exclude-standard"], cwd=str(root), capture_output=True, timeout=60,
                         creationflags=NO_WINDOW)
    if out.returncode != 0:
        raise DeskError("I could not list the project's files (git).")
    return [n for n in out.stdout.decode("utf-8").split("\0") if n and (Path(root) / n).is_file()]


def _hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else ""


def snapshot(root, folder):
    root, folder = Path(root), Path(folder)
    hashes = {}
    for name in project_files(root):
        target = folder / "files" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(root / name, target)
        hashes[name] = _hash(root / name)
    (folder / "hashes.json").write_text(json.dumps(hashes), encoding="utf-8")
    return hashes


def changes_since(root, before):
    """{file: its hash now, '' when it is gone} for every file that differs from the snapshot."""
    root = Path(root)
    now = {name: _hash(root / name) for name in set(before) | set(project_files(root))}
    return {name: h for name, h in now.items() if h != before.get(name, "")}


def put_back(root, folder, changed):
    """Undo these changes. A file someone else touched since then is left alone. The undone version is kept in folder/undone."""
    root, folder = Path(root), Path(folder)
    for name, mine in changed.items():
        path, old = root / name, folder / "files" / name
        if _hash(path) != mine:
            continue
        if path.is_file():
            kept = folder / "undone" / name
            kept.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, kept)
        if old.is_file():
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(old, path)
        elif path.is_file():
            path.unlink()                  # a file the change itself created


def needs_restart(names):
    return any(n.endswith(".py") and not n.startswith("tests/") for n in names)


# ---- the desk -----------------------------------------------------------------------------------------------------------------
class DevDesk:
    """The list of requests and the one worker that takes them in turn."""

    def __init__(self, accounts, bot, root=ROOT, data_dir=None, runner=None, tester=None, restart=None, idle=None, clock=None,
                 synchronous=False):
        self.accounts, self.bot, self.root, self.synchronous = accounts, bot, Path(root), synchronous
        self.backups = Path(data_dir or self.root / "data") / "dev_backups"
        # in tests (synchronous) nothing real ever runs unless a fake is handed in
        self.runner = runner or (None if synchronous else ClaudeCode(self.root))
        self.tester = tester or (lambda: run_tests(self.root))
        self.restart, self.idle = restart, idle or (lambda: True)
        self.clock = clock or bot.clock
        self._lock = threading.RLock()
        self._stop = threading.Event()

    # ---- the list ----
    def jobs(self):
        return list(self.accounts.get("dev_jobs", []) or [])

    def job(self, job_id):
        return next((j for j in self.jobs() if j["id"] == job_id), None)

    def _save(self, job):
        with self._lock:
            jobs = [j for j in self.jobs() if j["id"] != job["id"]] + [job]
            self.accounts.set("dev_jobs", sorted(jobs, key=lambda j: j["id"])[-KEEP_JOBS:])

    def _say(self, job, text, ask=False):
        """Tell the person. If WhatsApp will not take it now (24 hours passed), it is kept until they write again."""
        choices = [(f"dv|ok|{job['id']}", "Yes, do it"), (f"dv|no|{job['id']}", "No")] if ask else None
        if ask and len(text) > 900:
            self.bot.text(job["wa_id"], text)
            text = "Shall I make this change?"
        sent = self.bot.buttons(job["wa_id"], text, choices) if choices else self.bot.text(job["wa_id"], text)
        job["unsent"] = None if sent else {"text": text, "ask": ask}
        if ask:
            self.bot._remember(job["wa_id"], dev_wait=job["id"])
        self._save(job)

    def flush(self, wa_id):
        """They wrote again: send what could not be delivered."""
        for job in self.jobs():
            if job["wa_id"] == wa_id and job.get("unsent"):
                self._say(job, job["unsent"]["text"], job["unsent"]["ask"])

    def ask(self, wa_id, request):
        request = str(request or "").strip()[:1500]
        if not request:
            return self.status(wa_id)
        problem = "this is switched off" if self.runner is None else getattr(self.runner, "ready", lambda: "")()
        if problem:
            return self.bot.text(wa_id, f"🛠 I can't pass this to Claude yet. {problem}")
        with self._lock:
            number = max((j["id"] for j in self.jobs()), default=0) + 1
            self._save({"id": number, "wa_id": wa_id, "request": request, "state": "new", "at": self.clock(), "session": "",
                        "unsent": None})
        self.bot.text(wa_id, f"🛠 Request {number} noted. Claude will read the code first; nothing changes until you say yes.")

    def status(self, wa_id):
        mine = [j for j in self.jobs() if j["wa_id"] == wa_id]
        if not mine:
            return self.bot.text(wa_id, "Write *claude* and then what you want changed, e.g. *claude make the captions bigger*.")
        job = mine[-1]
        if job["state"] == "planned":
            return self._say(job, f"Request {job['id']} waits for your yes:\n\n{job['plan']}", ask=True)
        words = {"new": "is in line", "checking": "is being checked", "approved": "is in line to be made",
                 "applying": "is being made and tested", "done": "is done", "answered": "was answered",
                 "failed": "did not work", "cancelled": "was cancelled"}
        self.bot.text(wa_id, f"Request {job['id']} {words.get(job['state'], job['state'])}: \"{job['request'][:200]}\"")

    def decide(self, wa_id, job_id, yes):
        with self._lock:
            job = self.job(job_id)
            if not job or job["wa_id"] != wa_id or job["state"] != "planned":
                return self.bot.text(wa_id, "That request is not waiting for a yes any more. Write *claude* to see the last one.")
            self.bot._remember(wa_id, dev_wait=None)
            if yes and self.clock() - job.get("planned_at", 0) > PLAN_LASTS:
                job["state"] = "cancelled"
                self._save(job)
                return self.bot.text(wa_id, "That plan is more than a day old, so I dropped it. Send the request again.")
            job["state"] = "approved" if yes else "cancelled"
            self._save(job)
        self.bot.text(wa_id, "OK, making the change now, then testing it. This can take 20 minutes or more." if yes
                      else "OK, I changed nothing.")

    # ---- the work ----
    def start(self):
        if self.synchronous:
            return
        threading.Thread(target=self._loop, daemon=True, name="dev-desk").start()

    def stop(self):
        self._stop.set()

    def _loop(self):
        try:
            self.recover()
        except Exception:
            trace.note("dev desk recover")
        while not self._stop.wait(EVERY):
            try:
                self.work()
            except Exception:
                trace.note("dev desk")

    def recover(self):
        """Agent HQ stopped in the middle of a job."""
        for job in self.jobs():
            if job["state"] == "checking":
                job["state"] = "new"
                self._save(job)
            elif job["state"] == "applying":
                folder = self.backups / str(job["id"])
                if (folder / "hashes.json").is_file():
                    before = json.loads((folder / "hashes.json").read_text(encoding="utf-8"))
                    put_back(self.root, folder, changes_since(self.root, before))
                job["state"] = "failed"
                self._say(job, f"Agent HQ stopped while I was making request {job['id']}, so I put the files back as they were.")

    def work(self):
        """Do the next waiting thing, if any."""
        job = next((j for j in self.jobs() if j["state"] in ("approved", "new")), None)
        if job is not None:
            try:
                self._apply(job) if job["state"] == "approved" else self._check(job)
            except DeskError as exc:
                job["state"] = "failed"
                self._say(job, f"⚠️ Request {job['id']} did not work: {exc}")
            except Exception as exc:
                job["state"] = "failed"
                self._say(job, f"⚠️ Request {job['id']} did not work ({type(exc).__name__}). Nothing else was done.")
        self._maybe_restart()

    def _check(self, job):
        job["state"] = "checking"
        self._save(job)
        answer, session = self.runner(CHECK_ASK.format(request=job["request"]), False, "")
        wants = re.search(r"(?im)^\W*CHANGE:\s*(yes|no)\b.*$", answer)
        answer = re.sub(r"(?im)^\W*CHANGE:.*$", "", answer).strip()[:3000]
        job.update(session=session, plan=answer, planned_at=self.clock())
        if wants and wants.group(1).lower() == "yes":
            job["state"] = "planned"
            self._say(job, f"🛠 Request {job['id']}, nothing changed yet:\n\n{answer}", ask=True)
        else:
            job["state"] = "answered"
            self._say(job, f"🛠 Request {job['id']}:\n\n{answer}")

    def _apply(self, job):
        folder = self.backups / str(job["id"])
        shutil.rmtree(folder, ignore_errors=True)
        before = snapshot(self.root, folder)
        job["state"] = "applying"
        self._save(job)
        try:
            answer, _ = self.runner(APPLY_ASK, True, job["session"])
        except Exception:
            put_back(self.root, folder, changes_since(self.root, before))
            raise
        changed = changes_since(self.root, before)
        if not changed:
            job["state"] = "answered"
            return self._say(job, f"Request {job['id']}: no file was changed.\n\n{answer[:1500]}")
        passed, line = self.tester()
        if not passed:
            put_back(self.root, folder, changed)
            job["state"] = "failed"
            return self._say(job, f"⚠️ Request {job['id']}: the tests failed after the change ({line}), so I put every file back. "
                                  "Nothing is different now.")
        job["state"] = "done"
        restart = needs_restart(changed)
        names = ", ".join(sorted(changed)[:6]) + (" and more" if len(changed) > 6 else "")
        self._say(job, f"✅ Request {job['id']} is done and the tests pass ({line}).\n\n{answer[:1500]}\n\nFiles: {names}\n"
                       + ("Agent HQ restarts by itself in a minute or two. " if restart and self.restart else
                          "Restart Agent HQ to use it. " if restart else "")
                       + "Nothing was committed.")
        if restart and self.restart:
            self.accounts.set("dev_restart", True)

    def _maybe_restart(self):
        if self.restart and self.accounts.get("dev_restart") and self.idle():
            self.accounts.set("dev_restart", False)
            self.restart()
