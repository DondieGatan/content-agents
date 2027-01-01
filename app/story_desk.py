"""Story desk: write "make the next part of the story" on WhatsApp, and the part is written, drawn and sent back for your OK.

Claude Code on this computer writes the words and the scene file (it may only touch stories/, and it cannot run commands). Agent HQ
then does everything else itself, with the same steps you would run by hand: check, voice, preview pictures (Claude looks at them
and fixes what overlaps), the full video, and `submit`, which puts the finished video in Agent HQ as a post that waits for you.
Nothing is ever approved, scheduled or posted here: the video reaches your WhatsApp with Approve / Reject / Change like any other.

If the writing goes wrong, every file in stories/ is put back as it was. If only the drawing fails, the script is kept and
`story retry` tries the drawing again. Only the admin's linked number can ask. It uses the Claude subscription Claude Code is signed
in with, and refuses to run on a pay-per-use API key (see dev_desk.py)."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import threading
from pathlib import Path

from . import trace
from .dev_desk import DENY, EVERY, NO_WINDOW, ClaudeCode, DeskError, find_claude, python_exe
from .story import ROOT as STORY_ROOT, Series, StoryError

KEEP_JOBS = 20
EFFORTS = ("low", "medium", "high", "xhigh", "max")
BRIEF_CHARS = 400                           # how much of each earlier part's summary the short story-so-far keeps
FIX_ROUNDS = 2
DRAW_FIXES = 1                              # when drawing the video hits a bug in the script, Claude gets this many tries to fix it
WRITE_LIMIT = 25 * 60                       # Claude Code's own limit for one answer (dev_desk.APPLY_LIMIT)
LIMITS = {"check": 5 * 60, "voice": 30 * 60, "stills": 30 * 60, "video": 120 * 60, "submit": 15 * 60}
REVIEW = "_review"                          # inside stories/, where Claude may read the preview sheet (data/ is closed to it)
STATES = {"new": "is in line", "writing": "is being written", "written": "is written and waits to be drawn",
          "drawing": "is being drawn", "done": "is made", "failed": "did not work", "cancelled": "was cancelled"}

RULES = (
    "You write original animated story parts for a Roblox-style short-video channel, for its owner, who wrote a request on "
    "WhatsApp. You may only read the project and edit files inside stories/. Your final answer is read on a phone: plain text, "
    "at most 500 characters. Use only original characters, places, pictures and music: never a real brand, logo or someone else's "
    "story. Never write keys, tokens or phone numbers. You cannot run commands: Agent HQ checks and draws it after you."
)
CONTINUE_ASK = (
    "The owner wrote on WhatsApp:\n<<<{request}>>>\n\n"
    "Write part {number} of the series `{series}`. Read .claude/agents/storyteller.md, then stories/{series}/story_so_far.md (the story so far, "
    "how part {previous} ended, and one whole entry to copy the shape from), stories/{series}/part{previous}.py and night.py as your model, "
    "and app/blender/story/ for the helpers. Do NOT open series.json: it is long and Agent HQ keeps it up to date for you.\n"
    "Do exactly this:\n"
    "1. Write part {number}'s entry as ONE JSON object in a new file stories/{series}/new_part.json (Agent HQ adds it to series.json): "
    "part, title (like \"PART {number}: ...\"), post_title, scene \"part{number}.py\", "
    "impacts (shots with a bang), brief, shots (each with shot and text) and posting (youtube title and description, tiktok caption).\n"
    "2. Write stories/{series}/part{number}.py. Begin it the way part {previous}.py begins, and end with SHOTS = {{...}} listing every shot.\n"
    "Rules: 6 to 8 shots; each shot's text is 2 to 4 short sentences (about 6 seconds); the whole part runs 52 to 62 seconds and its text has "
    "at most 185 words in all (on this channel videos of 50 to 66 seconds get about 740 views and longer ones about 25, so NEVER run over a minute). A shot's "
    "cue list must have exactly one start time per sentence of its text. Continue straight from the end of part {previous}. End on a "
    "cliffhanger and say \"Follow for part {next_number}\" in the last shot. Keep the characters apart so nobody overlaps or stands "
    "inside a wall; put the first shot's title cards at z about 2.6; keep emission strength at 0.9 or lower. Do not change earlier parts "
    "or world.py; if you need a new helper, add it at the end of night.py. If the owner's request says what should happen, follow it; "
    "otherwise decide yourself.\n"
    "Growth rules (the channel has few followers, so every part must work for someone who has not seen the earlier ones):\n- Shot 1 starts with a hook in its first sentence, then ONE short sentence that tells a newcomer what has happened so far (\"Last time: ...\"), so nobody is lost. For part 1 just hook them.\n- The last shot ends with a question with exactly two answers the viewer can type in the comments (\"Would you open it, A or B?\"), and the very last sentence echoes the first sentence of the part, so the video loops when it replays.\n- In series.json, for every shot add \"text_ar\": the same sentences in natural Gulf-friendly Modern Standard Arabic, one Arabic sentence for each sentence of \"text\", same order, same count.\n- Posting text: the youtube description starts with a line that says new viewers should start with Part 1 (no link, no URL), then an Arabic line summarising the part, then the question. The tiktok caption holds the hook, the question, one Arabic line and at most 5 hashtags in all, one of them Arabic (for example #\u0642\u0635\u0635_\u0631\u0639\u0628). Never write a link.\n- Titles: post_title and the youtube title are a fresh hook, a question or a shock (for example \"Which mom is real?\"), at most 8 words, and they must NOT repeat the wording pattern of the titles of earlier parts (no more \"nobody can ___, except me\").\n"
    "Finish with a short answer: the part's title and one sentence on what happens.")
NEW_ASK = (
    "The owner wrote on WhatsApp:\n<<<{request}>>>\n\n"
    "Start a new story series. Read .claude/agents/storyteller.md and look at stories/best_friend/ (series.json, world.py, night.py, part1.py) "
    "and app/blender/story/. Create stories/<name>/ (letters, digits and underscores only, a name that is not used yet) with series.json "
    "(series, voice \"am_adam\", parts) holding part 1, a world.py and night.py copied from best_friend and changed for your own original "
    "characters and place, and part1.py. Same rules as the best_friend parts, but shorter: 6 to 8 shots; 2 to 4 short sentences each; 52 to 62 seconds and at most 185 words of text in all; "
    "one cue per sentence; end on a cliffhanger saying \"Follow for part 2\"; the first shot's cards at z about 2.6; emission 0.9 or lower; "
    "nobody overlapping. "
    "Growth rules (the channel has few followers, so every part must work for someone who has not seen the earlier ones):\n- Shot 1 starts with a hook in its first sentence, then ONE short sentence that tells a newcomer what has happened so far (\"Last time: ...\"), so nobody is lost. For part 1 just hook them.\n- The last shot ends with a question with exactly two answers the viewer can type in the comments (\"Would you open it, A or B?\"), and the very last sentence echoes the first sentence of the part, so the video loops when it replays.\n- In series.json, for every shot add \"text_ar\": the same sentences in natural Gulf-friendly Modern Standard Arabic, one Arabic sentence for each sentence of \"text\", same order, same count.\n- Posting text: the youtube description starts with a line that says new viewers should start with Part 1 (no link, no URL), then an Arabic line summarising the part, then the question. The tiktok caption holds the hook, the question, one Arabic line and at most 5 hashtags in all, one of them Arabic (for example #\u0642\u0635\u0635_\u0631\u0639\u0628). Never write a link.\n"
    "Finish with the line SERIES: <name>, then the title and one sentence on what happens.")
FIX_ASK = ("Agent HQ checked what you wrote and it is not ready:\n{problems}\nFix it in the files ({entry} and stories/{series}/part{number}.py) "
           "and answer in one line.")
DRAW_FIX_ASK = ("Agent HQ was drawing the video of part {number} of `{series}` and Blender stopped with this error:\n{problem}\n"
                "Find the cause in stories/{series}/part{number}.py (for example a number given where a position (x, y, z) is expected, or the other way round) "
                "and fix it there. Do not touch the other parts or world.py. Answer in one line.")
REVIEW_ASK = (
    "Agent HQ drew a preview picture of every shot of part {number} of `{series}`. Read the picture stories/{review}. Each row is "
    "two shots; each shot is four pictures from left to right, in the order {shots}. Look at them as a viewer would: nobody should "
    "overlap or hide another character, stand inside a wall or float, every title card must be fully inside the frame and readable, "
    "and each shot should show what its words say. If something is wrong, fix it in stories/{series}/part{number}.py (change positions, "
    "sizes, timings; keep the sentence cue counts). If all of it is fine, change nothing. Answer with one line: FIXED or OK, then what you saw.")


def effort_flag(value=None):
    """["--effort", level] from STORY_EFFORT in .env (default medium: a story part does not need the deepest thinking, and thinking is
    most of what it costs). "off", empty or an unknown word leaves Claude Code's own default."""
    level = (os.environ.get("STORY_EFFORT", "medium") if value is None else value).strip().lower()
    return ["--effort", level] if level in EFFORTS else []


def story_so_far(series_dir):
    """A short stand-in for the whole series.json, which grows with every part and was re-read by every Claude call: one line per earlier
    part, and the last part in full (how it ended, and the shape a new entry must have). Rewritten before each part is written."""
    series_dir = Path(series_dir)
    data = json.loads((series_dir / "series.json").read_text(encoding="utf-8"))
    parts = sorted(data.get("parts", []), key=lambda p: p["part"])
    lines = [f"# {data.get('series', series_dir.name)}: the story so far", "",
             "Made by Agent HQ for you to read instead of series.json. Do not edit it.", ""]
    for p in parts[:-1]:
        lines.append(f"- Part {p['part']} ({p.get('title', '')}): {str(p.get('brief', ''))[:BRIEF_CHARS]}")
    if parts:
        lines += ["", f"## Part {parts[-1]['part']}, the last one, in full", "",
                  "Its last shots show where the story stands. A new entry has the same fields.", "", "```json",
                  json.dumps(parts[-1], indent=1, ensure_ascii=False), "```"]
    (series_dir / "story_so_far.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


class StoryClaude(ClaudeCode):
    """Claude Code in print mode, allowed to read the project and to write only inside stories/."""

    def __init__(self, root=STORY_ROOT, run=subprocess.run):
        super().__init__(root, run)
        self.locked = ()

    def command(self, apply=True, session=""):
        allowed = "Read,Grep,Glob,Edit(./stories/**),Write(./stories/**)"
        deny = list(DENY) + [f"Edit(./stories/{name})" for name in self.locked]
        cmd = [find_claude() or "claude", "-p", "--output-format", "json", "--model", os.environ.get("STORY_MODEL") or os.environ.get("DEV_MODEL", "sonnet"),
               *effort_flag(), "--restricted", "--strict-mcp-config", "--tools", "Read,Grep,Glob,Edit,Write", "--allowedTools", allowed,
               "--permission-mode", "dontAsk", "--permission-prompts", "none",
               "--settings", json.dumps({"permissions": {"deny": deny}}), "--append-system-prompt", RULES]
        return cmd + (["--resume", session] if session else [])


def plain_error(text, limit=220):
    """The part of a Blender/Python failure a person can use: the last line that names the error, not the whole traceback."""
    lines = [ln.strip() for ln in str(text or "").replace("\r", "\n").split("\n") if ln.strip()]
    found = next((ln for ln in reversed(lines) if re.match(r"^[A-Za-z_.]*(Error|Exception)\b", ln)), "")
    where = next((ln for ln in reversed(lines) if ln.startswith("File ") and "story" in ln), "")
    where = re.sub(r'^File "[^"]*[\\/]([^\\/"]+)", line (\d+).*$', r"\1 line \2", where)
    return (f"{found} ({where})" if found and where else found or (lines[-1] if lines else "no details"))[:limit]


def run_story(args, limit, root=STORY_ROOT):
    """One step of `python -m app.story ...` as its own process. Returns (exit code, what it printed)."""
    try:
        out = subprocess.run([python_exe(), "-m", "app.story", *map(str, args)], cwd=str(root), capture_output=True, timeout=limit,
                             env={**os.environ, "PYTHONIOENCODING": "utf-8"}, creationflags=NO_WINDOW)
    except subprocess.TimeoutExpired:
        return 1, "it took too long"
    except OSError as exc:
        return 1, f"could not start: {exc}"
    return out.returncode, (out.stdout + out.stderr).decode("utf-8", "replace").strip()


# ---- stories/ as it was, so a failed job can put it back ------------------------------------------------------------------------
def _files(folder):
    return [p for p in Path(folder).rglob("*") if p.is_file() and "__pycache__" not in p.parts and REVIEW not in p.relative_to(folder).parts]


def _hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def keep_stories(stories, folder):
    shutil.rmtree(folder, ignore_errors=True)
    for p in _files(stories):
        target = Path(folder) / p.relative_to(stories)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, target)


def restore_stories(stories, folder):
    """stories/ exactly as kept: files made since are removed, changed ones put back (the review picture folder is removed too)."""
    stories, folder = Path(stories), Path(folder)
    kept = {p.relative_to(folder) for p in _files(folder)} if folder.is_dir() else set()
    for p in _files(stories):
        if p.relative_to(stories) not in kept:
            p.unlink()
    for rel in kept:
        target = stories / rel
        if not target.is_file() or _hash(target) != _hash(folder / rel):
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(folder / rel, target)
    for sub in sorted((p for p in stories.rglob("*") if p.is_dir()), key=lambda p: len(p.parts), reverse=True):
        if sub.name == REVIEW or (not any(sub.iterdir()) and sub != stories):
            shutil.rmtree(sub, ignore_errors=True)


class StoryDesk:
    """The list of story requests and the one worker that takes them in turn."""

    def __init__(self, accounts, bot, root=STORY_ROOT, data_dir=None, runner=None, steps=None, idle=None, clock=None, synchronous=False):
        self.accounts, self.bot, self.root, self.synchronous = accounts, bot, Path(root), synchronous
        self.stories = self.root / "stories"
        self.backups = Path(data_dir or self.root / "data") / "story_backups"
        self.runner = runner or (None if synchronous else StoryClaude(self.root))
        self.steps = steps or (lambda args, limit: run_story(args, limit, self.root))
        self.idle = idle or (lambda: True)
        self.clock = clock or bot.clock
        self._lock = threading.RLock()
        self._stop = threading.Event()
        self._working = False

    # ---- the list ----
    def jobs(self):
        return list(self.accounts.get("story_jobs", []) or [])

    def job(self, job_id):
        return next((j for j in self.jobs() if j["id"] == job_id), None)

    def _save(self, job):
        with self._lock:
            jobs = [j for j in self.jobs() if j["id"] != job["id"]] + [job]
            self.accounts.set("story_jobs", sorted(jobs, key=lambda j: j["id"])[-KEEP_JOBS:])

    def busy(self):
        """A part is being written or drawn: Agent HQ must not restart now."""
        return self._working or any(j["state"] in ("writing", "drawing") for j in self.jobs())

    def _say(self, job, text):
        """Tell the person. If WhatsApp will not take it now (24 hours passed), it is kept until they write again."""
        sent = self.bot.text(job["wa_id"], text)
        job["unsent"] = None if sent else {"text": text}
        self._save(job)

    def flush(self, wa_id):
        for job in self.jobs():
            if job["wa_id"] == wa_id and job.get("unsent"):
                self._say(job, job["unsent"]["text"])

    def series_names(self):
        return sorted(p.name for p in self.stories.iterdir() if (p / "series.json").is_file()) if self.stories.is_dir() else []

    def ask(self, wa_id, request, new=False):
        request = str(request or "").strip()[:1500]
        mine = [j for j in self.jobs() if j["wa_id"] == wa_id]
        if request.lower() in ("", "status"):
            return self.status(wa_id)
        if request.lower() in ("retry", "again", "try again"):
            failed = next((j for j in reversed(mine) if j["state"] == "failed" and j.get("series") and j.get("number")), None)
            if not failed:
                return self.bot.text(wa_id, "🎬 There is no story waiting to be drawn again.")
            failed.update(state="written", error="")
            self._save(failed)
            return self.bot.text(wa_id, f"🎬 OK, drawing part {failed['number']} again.")
        if request.lower() in ("cancel", "stop"):
            open_ = next((j for j in reversed(mine) if j["state"] in ("new", "written")), None)
            if not open_:
                return self.bot.text(wa_id, "🎬 Nothing is waiting that I can cancel. A story that is being written or drawn runs to its end.")
            open_["state"] = "cancelled"
            self._save(open_)
            return self.bot.text(wa_id, f"🎬 Story request {open_['id']} cancelled.")
        problem = "this is switched off" if self.runner is None else getattr(self.runner, "ready", lambda: "")()
        if problem:
            return self.bot.text(wa_id, f"🎬 I can't pass this to Claude yet. {problem}")
        names = self.series_names()
        series = "" if new or not names else next((n for n in names if re.search(rf"\b{re.escape(n)}\b|\b{re.escape(n.replace('_', ' '))}\b", request.lower())),
                                                 "best_friend" if "best_friend" in names else names[0])
        return self._queue(wa_id, request, series)

    def _queue(self, wa_id, request, series, auto=False):
        with self._lock:
            number = max((j["id"] for j in self.jobs()), default=0) + 1
            self._save({"id": number, "wa_id": wa_id, "request": request, "series": series, "state": "new", "at": self.clock(),
                        "session": "", "unsent": None, "number": 0, "error": "", "auto": bool(auto)})
        if auto:                                      # asked for by Auto-schedule (app/autoschedule.py), not by a message: say so
            return self.bot.text(wa_id, f"🎬 Auto-schedule is making the next part of {series or 'a new story'} (request {number}). "
                                        "It is booked by itself after a short review window unless you reject it.")
        waiting = [j for j in self.jobs() if j["state"] in ("new", "writing", "written", "drawing") and j["id"] != number]
        where = ("The part is written first, then drawn (about 30 to 40 minutes in all), then it comes here for your OK. Nothing is posted without it.")
        self.bot.text(wa_id, f"🎬 Story request {number} noted" + (f" ({len(waiting)} before it)" if waiting else "") + f". {where}")

    def status(self, wa_id):
        mine = [j for j in self.jobs() if j["wa_id"] == wa_id]
        if not mine:
            return self.bot.text(wa_id, "Write *make the next part of the story* (or *story: ...* with what should happen) and I will write it, "
                                        "draw it and send it here for your OK.")
        job = mine[-1]
        part = f" (part {job['number']} of {job['series']})" if job.get("number") else ""
        extra = f"\n{job['error']}" if job.get("error") else ""
        self.bot.text(wa_id, f"🎬 Story request {job['id']}{part} {STATES.get(job['state'], job['state'])}: \"{job['request'][:160]}\"{extra}")

    # ---- the work ----
    def start(self):
        if self.synchronous:
            return
        threading.Thread(target=self._loop, daemon=True, name="story-desk").start()

    def stop(self):
        self._stop.set()

    def _loop(self):
        try:
            self.recover()
        except Exception:
            trace.note("story desk recover")
        while not self._stop.wait(EVERY):
            try:
                self.work()
            except Exception:
                trace.note("story desk")

    def recover(self):
        """Agent HQ stopped in the middle of a job: writing starts over, drawing carries on (finished shots are kept)."""
        for job in self.jobs():
            if job["state"] == "writing":
                restore_stories(self.stories, self.backups / str(job["id"]))
                job.update(state="new", session="")
                self._save(job)
            elif job["state"] == "drawing":
                job["state"] = "written"
                self._save(job)

    def work(self):
        """Do the next waiting thing, if any."""
        job = next((j for j in self.jobs() if j["state"] in ("written", "new")), None)
        if job is None or not self.idle():
            return
        self._working = True
        try:
            if job["state"] == "new":
                self._write(job)
            else:
                self._draw(job)
        except (DeskError, StoryError) as exc:
            self._failed(job, str(exc))
        except Exception as exc:
            trace.note("story desk job")
            self._failed(job, f"{type(exc).__name__}")
        finally:
            self._working = False

    def _failed(self, job, why):
        if job["state"] == "writing":
            restore_stories(self.stories, self.backups / str(job["id"]))           # a half-written part would break the series
            tail = "Nothing was changed."
        else:
            tail = "The script is saved: write *story retry* to draw it again."
        job.update(state="failed", error=why[:300])
        self._say(job, f"⚠️ Story request {job['id']} did not work: {plain_error(why, 300)}\n{tail}")

    # ---- step 1: Claude writes the part ----
    def _write(self, job):
        keep_stories(self.stories, self.backups / str(job["id"]))
        before = {n: Series.named(n, str(self.stories)).data for n in self.series_names()}
        job["state"] = "writing"
        self._save(job)
        series = job["series"]
        if series:
            now = Series.named(series, str(self.stories))
            number = now.next_number()
            self.runner.locked = tuple(f"{series}/part{p['part']}.py" for p in now.parts) + (f"{series}/world.py",)
            story_so_far(self.stories / series)
            prompt = CONTINUE_ASK.format(request=job["request"], series=series, number=number, previous=number - 1, next_number=number + 1)
        else:
            number = 1
            self.runner.locked = ()
            prompt = NEW_ASK.format(request=job["request"])
        self._say(job, f"🎬 Writing {'part ' + str(number) + ' of ' + series if series else 'a new story'} now.")
        answer, session = self.runner(prompt, True, "")
        if not series:
            found = re.search(r"(?im)^\W*SERIES:\s*([A-Za-z0-9_]+)", answer)
            fresh = [n for n in self.series_names() if n not in before]
            series = (found.group(1) if found and found.group(1) in fresh else fresh[0] if len(fresh) == 1 else "")
            if not series:
                raise DeskError("Claude did not make a new series folder.")
            job["series"] = series
        job.update(number=number, session=session)
        self._take_entry(series, number)
        self._keep_old_parts(series, number, before.get(series))
        self._get_ready(job, session)
        (self.stories / series / "new_part.json").unlink(missing_ok=True)
        title = Series.named(series, str(self.stories)).part(number)["title"]
        job["state"] = "written"
        self._say(job, f"🎬 {title} is written. {re.sub(r'(?im)^.*SERIES:.*$', '', answer).strip()[:300]}\nNow drawing a preview to check it, then the video.")

    def _take_entry(self, series, number):
        """Claude wrote the new part's entry in its own small file so it never had to read the long series.json: add it there."""
        new = self.stories / series / "new_part.json"
        if not new.is_file():
            return                                  # an older way: Claude edited series.json itself
        path = self.stories / series / "series.json"
        try:
            entry, data = json.loads(new.read_text(encoding="utf-8")), json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise DeskError(f"new_part.json or series.json is not valid JSON ({str(exc)[:80]}).") from None
        if not isinstance(entry, dict) or entry.get("part", number) != number:
            raise DeskError(f"new_part.json must be one entry for part {number}.")
        entry["part"] = number
        data["parts"] = sorted([p for p in data["parts"] if p["part"] != number] + [entry], key=lambda p: p["part"])
        path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")

    def _keep_old_parts(self, series, number, old):
        """Earlier parts have been seen by viewers: whatever Claude did to their entries in series.json is undone."""
        path = self.stories / series / "series.json"
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raise DeskError("series.json is broken after the change.") from None
        if old:
            data["parts"] = [p for p in old["parts"]] + [p for p in data["parts"] if p["part"] >= number and p["part"] not in {q["part"] for q in old["parts"]}]
            path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")

    def _get_ready(self, job, session):
        """`check` until it says ready (Claude is asked to fix what it lists, twice at most)."""
        series, number = job["series"], job["number"]
        for attempt in range(FIX_ROUNDS + 1):
            code, out = self.steps([series, number, "check", "short"], LIMITS["check"])
            if code == 0 and out.strip().endswith("ready"):
                return
            if attempt == FIX_ROUNDS:
                raise DeskError("it is not ready after two fixes: " + out.replace("\n", " ")[:250])
            entry = f"stories/{series}/" + ("new_part.json" if (self.stories / series / "new_part.json").is_file() else "series.json")
            _, session = self.runner(FIX_ASK.format(problems=out[:1500], series=series, number=number, entry=entry), True, session)
            job["session"] = session
            self._take_entry(series, number)

    # ---- step 2: Agent HQ draws it ----
    def _draw(self, job):
        series, number = job["series"], job["number"]
        job["state"] = "drawing"
        self._save(job)
        code, out = self.steps([series, number, "voice"], LIMITS["voice"])
        if code != 0:
            raise StoryError("the voice failed: " + out[-250:])
        seconds = sum(float(s) for s in re.findall(r"(\d+(?:\.\d+)?)s\b", out))
        self._review(job)
        for attempt in range(DRAW_FIXES + 1):
            code, out = self.steps([series, number, "video"], LIMITS["video"])
            if code == 0:
                break
            if attempt == DRAW_FIXES:
                raise StoryError("drawing the video failed: " + plain_error(out))
            self._say(job, f"🔧 Drawing hit a bug ({plain_error(out, 160)}). I am fixing the script and drawing it again.")
            self._repair(job, out)
        code, out = self.steps([series, number, "submit"], LIMITS["submit"])
        found = re.search(r"post (\d+)", out)
        if code != 0 or not found:
            raise StoryError("adding it to Agent HQ failed: " + out[-250:])
        job["state"] = "done"
        job["post"] = int(found.group(1))
        self._say(job, f"✅ Part {number} of {series} is made: post #{job['post']}" + (f", about {seconds:.0f} seconds" if seconds else "")
                  + (". It was made by Auto-schedule: it arrives here to review, and is booked by itself unless you reject it."
                     if job.get("auto") else ". It waits for your OK and arrives here to approve in a moment.")
                  + " The new files are not committed.")

    def _repair(self, job, out):
        """Claude fixes the bug that stopped the drawing, then the usual `check` must pass again before it is drawn once more."""
        series, number = job["series"], job["number"]
        now = Series.named(series, str(self.stories))
        self.runner.locked = tuple(f"{series}/part{p['part']}.py" for p in now.parts if p["part"] != number) + (f"{series}/world.py",)
        _, session = self.runner(DRAW_FIX_ASK.format(problem=plain_error(out, 600), series=series, number=number), True, job.get("session") or "")
        job["session"] = session
        self._get_ready(job, session)

    def _review(self, job):
        """Previews of every shot; Claude looks at them once and fixes what overlaps or is cut off. A broken review never stops the video."""
        series, number = job["series"], job["number"]
        try:
            code, out = self.steps([series, number, "stills"], LIMITS["stills"])
            strips = [Path(line.strip()) for line in out.splitlines() if line.strip().lower().endswith(".jpg") and Path(line.strip()).is_file()]
            if code != 0 or not strips or self.runner is None:
                return
            sheet = self.stories / REVIEW / f"job{job['id']}.jpg"
            sheet.parent.mkdir(parents=True, exist_ok=True)
            make_sheet(strips, sheet)
            names = ", ".join(s.stem for s in strips)
            answer, session = self.runner(REVIEW_ASK.format(series=series, number=number, review=f"{REVIEW}/{sheet.name}", shots=names), True, job["session"])
            job["session"] = session
            if re.search(r"(?i)\bFIXED\b", answer[:40]):
                self._get_ready(job, session)
                self._say(job, "🎬 I fixed something in the preview. Drawing the video now (about 25 minutes).")
            else:
                self._say(job, "🎬 The preview looks right. Drawing the video now (about 25 minutes).")
        except Exception:                      # whatever goes wrong here, the video is still drawn from the script as it is
            trace.note("story desk review")
        finally:
            shutil.rmtree(self.stories / REVIEW, ignore_errors=True)


def make_sheet(strips, path):
    """All the shots' preview strips in one picture: two shots to a row, each strip shrunk to half size."""
    from PIL import Image
    tiles = []
    for p in strips:
        with Image.open(p) as im:
            tiles.append(im.resize((max(im.width // 2, 1), max(im.height // 2, 1))))
    cell_w, cell_h = max(t.width for t in tiles), max(t.height for t in tiles)
    rows = (len(tiles) + 1) // 2
    sheet = Image.new("RGB", (cell_w * 2 + 10, rows * cell_h + 10 * (rows - 1)), "white")
    for i, t in enumerate(tiles):
        sheet.paste(t, ((i % 2) * (cell_w + 10), (i // 2) * (cell_h + 10)))
    sheet.save(path, quality=85)
