"""The 3D studio: Pixar-style talking characters (fruit, a robot, a blob) rendered by Blender on this computer, for free.

Toon plans the video as usual (who is in it, where, what they do and say); Blender (installed separately, free) builds each scene
from its own shapes and materials (app/blender/scene3d.py) and renders it with soft lights, glossy materials and depth of field.
The mouth opens with the loudness of the real recorded voice, frame by frame, so the lip-sync follows what is said.

Slower than the 2D cartoons: about a second a frame on this laptop (a 25 second video takes around 10 minutes), so requests wait in
line. Health videos may state simple, well-known nutrition facts ("rich in vitamin C"), never medical claims: a plan that says a
food cures, treats or prevents a disease, or makes you lose weight, is refused."""
import glob
import json
import os
import re
import shutil
import subprocess
import tempfile

import numpy as np

from . import media, music
from .montage import FPS, H, W
from .toon import LINK, MAX_SCENES, MIN_SCENES, NAME, clean_say

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "blender", "scene3d.py")
KINDS = ("strawberry", "apple", "green_apple", "orange", "lemon", "banana", "avocado", "watermelon", "blueberry", "peach", "tomato",
         "pineapple", "broccoli", "cauliflower", "carrot", "beet", "garlic", "cucumber", "cabbage", "cat", "blocky", "robot", "blob")
SETTINGS = ("kitchen", "studio", "garden", "beach", "space", "bedroom", "gut", "dancehall", "baseplate", "night_plate")
COLORS = {"orange": (1.0, 0.50, 0.12), "gray": (0.58, 0.58, 0.64), "grey": (0.58, 0.58, 0.64), "white": (0.97, 0.96, 0.93), "black": (0.10, 0.10, 0.12),
          "cream": (0.93, 0.82, 0.62), "brown": (0.50, 0.32, 0.20), "pink": (1.0, 0.62, 0.72), "blue": (0.45, 0.62, 0.95), "yellow": (1.0, 0.82, 0.25)}
ACCESSORIES = ("none", "sunglasses", "glasses", "bow", "cap", "hair")
DANCE_STYLES = ("cool", "neat", "chaos")
MAX_ACTORS = 6
CAMERAS = ("push_in", "closeup", "wide", "orbit")
ACTIONS = ("talk", "wave", "jump", "cheer", "dance", "point", "think", "spin", "idle")
FACES = ("happy", "excited", "surprised", "thinking", "sad")
EFFECTS = ("none", "sparkle", "confetti")
SPOTS = ("left", "center", "right", "offleft", "offright")
MEDICAL = re.compile(r"\b(cures?|curing|treats?|treating|treatment|prevents?|preventing|heals?|healing|detox\w*|cancer|diabetes|disease\w*|"
                     r"covid|virus\w*|infection\w*|weight[- ]loss|lose weight|burns? fat|fat[- ]burning|miracle|guarantee\w*|medicine|"
                     r"medication|doctor-approved|clinically)\b", re.I)
RENDER_W, RENDER_H = 720, 1280       # rendered at 720p and scaled up: four times faster than 1080p, and soft cartoon shapes stay smooth


def blender_exe():
    found = shutil.which("blender")
    if found:
        return found
    hits = sorted(glob.glob(r"C:\Program Files\Blender Foundation\Blender *\blender.exe"), reverse=True)
    return hits[0] if hits else ""


def available():
    return bool(blender_exe())


def _pick(value, allowed, default):
    v = str(value or "").strip().lower().replace(" ", "_").replace("-", "_")
    return v if v in allowed else default


def check_plan(raw, brand) -> dict:
    """Keep only what the 3D studio can build, and the channel's rules. Returns a clean plan, or None."""
    if not isinstance(raw, dict):
        return None
    title = " ".join(str(raw.get("title") or "").split())[:70]
    cast = []
    for i, c in enumerate((raw.get("characters") or [])[:MAX_ACTORS]):
        if not isinstance(c, dict):
            continue
        name = NAME.sub("", str(c.get("name") or "")).strip()[:20] or f"Buddy {i + 1}"
        kind = _pick(c.get("kind") or c.get("fruit"), KINDS, KINDS[i % len(KINDS)])
        spec = {"name": name, "kind": kind, "size": 1.0}
        color = COLORS.get(str(c.get("color") or "").strip().lower())
        if not color and kind == "cat":        # cats without a colour get different ones, so a group does not look cloned
            color = COLORS[("orange", "gray", "white", "cream", "brown", "black")[i % 6]]
        if color:
            spec["color"] = list(color)
        pants = COLORS.get(str(c.get("pants") or "").strip().lower())
        if pants and kind == "blocky":
            spec["pants"] = list(pants)
        if _pick(c.get("accessory"), ACCESSORIES, "none") != "none":
            spec["accessory"] = _pick(c.get("accessory"), ACCESSORIES, "none")
        try:
            spec["size"] = min(max(float(c.get("size", 1.0)), 0.6), 1.2)
        except (TypeError, ValueError):
            pass
        cast.append(spec)
    if not title or not cast:
        return None
    names = {c["name"].lower(): i for i, c in enumerate(cast)}
    silent = bool(raw.get("silent"))
    header = " ".join(str(raw.get("header") or "").split())[:60]
    if header and (LINK.search(header) or MEDICAL.search(header) or any(p.lower() in header.lower() for p in brand.get("banned_phrases", []))):
        return None
    scenes, setting = [], _pick(raw.get("setting"), SETTINGS, "dancehall" if silent else "kitchen")   # a dance meme is set in the dance hall
    for s in (raw.get("scenes") or [])[:MAX_SCENES]:
        if not isinstance(s, dict):
            continue
        say = clean_say(s.get("say"), brand) if not silent else ""
        label = " ".join(str(s.get("label") or "").split())[:60]
        if silent and label and (LINK.search(label) or MEDICAL.search(label) or any(p.lower() in label.lower() for p in brand.get("banned_phrases", []))):
            return None
        if (not silent and not say) or MEDICAL.search(say):
            return None                    # a line that breaks a rule or makes a medical claim: the plan is refused
        setting = _pick(s.get("setting"), SETTINGS, setting)
        actors, seen = [], set()
        for a in (s.get("actors") or [])[:MAX_ACTORS]:
            if not isinstance(a, dict):
                continue
            who = a.get("who")
            idx = names.get(str(who).strip().lower()) if not isinstance(who, int) else who
            if idx is None or not 0 <= idx < len(cast) or idx in seen:
                continue
            seen.add(idx)
            frm = _pick(a.get("from"), SPOTS, "center")
            actors.append({"who": idx, "action": _pick(a.get("action"), ACTIONS, "dance" if silent else "talk"), "from": frm,
                           "to": _pick(a.get("to") or frm, SPOTS[:3], "center" if frm.startswith("off") else frm),
                           "face": _pick(a.get("face"), FACES, "happy"), "style": _pick(a.get("style"), DANCE_STYLES, "cool"),
                           "teacher": str(a.get("row") or "").lower() in ("back", "teacher")})
        if not actors:
            actors = [{"who": 0, "action": "talk", "from": "center", "to": "center", "face": "happy"}]
        _layout(actors)
        speaker = s.get("speaker")
        speaker = names.get(str(speaker).strip().lower(), speaker) if not isinstance(speaker, int) else speaker
        if not (isinstance(speaker, int) and any(a["who"] == speaker for a in actors)):
            speaker = actors[0]["who"]       # in a talking-character video, someone on screen says the line
        try:
            seconds = min(max(float(s.get("seconds", 4.0)), 2.0), 9.0)
        except (TypeError, ValueError):
            seconds = 4.0
        scenes.append({"say": say, "label": label, "seconds": seconds, "setting": setting, "camera": _pick(s.get("camera"), CAMERAS, "push_in"),
                       "effect": _pick(s.get("effect"), EFFECTS, "none"), "actors": actors, "speaker": speaker})
    if not MIN_SCENES <= len(scenes) <= MAX_SCENES:
        return None
    words = sum(len(s["say"].split()) for s in scenes)
    if not silent and not 20 <= words <= 480:
        return None
    plan = {"title": title, "brief": " ".join(str(raw.get("brief") or "").split())[:240] or title,
            "mood": _pick(raw.get("mood"), music.MOODS, "hype" if silent else "upbeat"), "characters": cast, "scenes": scenes, "engine": "3d"}
    if silent:
        try:
            bpm = min(max(int(raw.get("bpm", 120)), 80), 170)
        except (TypeError, ValueError):
            bpm = 120
        plan.update(silent=True, header=header, bpm=bpm)
    return plan


def _layout(actors):
    """Where everyone stands. Up to three side by side (as before); more get two rows; a teacher stands on a platform at the back right."""
    teacher = [a for a in actors if a.get("teacher")]
    crowd = [a for a in actors if not a.get("teacher")]
    if len(actors) > 3 or teacher:
        n = len(crowd)
        front = crowd[: (n + 1) // 2] if n > 2 else crowd
        back = crowd[len(front):]
        for row, y in ((front, -0.2), (back, 0.9)):
            for k, a in enumerate(row):
                a["x"] = round((k - (len(row) - 1) / 2) * 1.5 + (0.5 if y > 0 else 0.0), 2)
                a["y"] = y
        for a in teacher:
            a.update(x=1.75, y=1.7, platform=True)
        return
    if len(actors) > 1:   # side by side, never on top of each other
        for a, spot in zip(actors, ("left", "right", "center")):
            if not a["from"].startswith("off"):
                a["from"] = spot
            a["to"] = spot


def plan_meme_from_idea(idea, brand):
    """Without a model: the classic school dance-class meme with cats (cool kids, teacher's pets, the back row, the teacher's face)."""
    from .toon import short_title
    topic = short_title(idea.get("title_text") or idea.get("title") or "")
    header = ("POV: " + topic if topic and not topic.lower().startswith("pov") else topic)[:60] or "POV: School dance activity"
    cats = [{"name": "Mimi", "kind": "cat", "color": "orange"}, {"name": "Luna", "kind": "cat", "color": "gray", "accessory": "sunglasses"},
            {"name": "Coco", "kind": "cat", "color": "white", "accessory": "bow"}, {"name": "Pip", "kind": "cat", "color": "cream", "accessory": "glasses"},
            {"name": "Max", "kind": "cat", "color": "brown", "accessory": "cap"}, {"name": "Teach", "kind": "cat", "color": "cream", "accessory": "glasses",
                                                                                "size": 0.8}]

    def scene(label, who_styles, face, teacher_face, cam="wide", effect="none"):
        actors = [{"who": w, "action": "dance", "style": st, "face": face} for w, st in who_styles]
        actors.append({"who": 5, "action": "idle", "row": "back", "face": teacher_face})
        return {"label": label, "seconds": 4.5, "setting": "dancehall", "camera": cam, "effect": effect, "actors": actors}

    scenes = [scene("Okay, next group!", [(1, "cool"), (0, "cool")], "happy", "happy"),
              scene("Cool kids:", [(1, "cool"), (4, "cool")], "happy", "surprised", "push_in"),
              scene("Teacher's pets:", [(2, "neat"), (3, "neat")], "happy", "happy", "push_in"),
              scene("Me and the boys at the back:", [(0, "chaos"), (4, "chaos"), (1, "chaos"), (3, "chaos")], "excited", "sad", "wide", "confetti"),
              scene("The teacher:", [(0, "chaos"), (4, "chaos")], "excited", "surprised", "closeup")]
    return check_plan({"title": header, "brief": "A dance-class meme with dancing cats.", "silent": True, "header": header, "bpm": 125, "mood": "hype",
                       "characters": cats, "setting": "dancehall", "scenes": scenes}, brand)


def plan_from_idea(idea, brand):
    """Without a model: one talking strawberry tells the topic in a few friendly lines, so a request never fails."""
    from .toon import short_title
    topic = short_title(idea.get("title_text") or idea.get("title") or "") or "something fun"
    lines = [f"Hey! I'm Berry, and today we're talking about {topic}!", "Here's the thing most people don't know.",
             "It's simpler than you think, and kind of fun.", "Try it today and tell me how it goes!",
             brand.get("call_to_action") or "Follow for more!"]
    acts = [("wave", "push_in", "excited"), ("think", "closeup", "thinking"), ("talk", "orbit", "happy"), ("point", "closeup", "happy"),
            ("cheer", "wide", "excited")]
    scenes = [{"say": line, "setting": "kitchen", "camera": cam, "effect": "sparkle" if i in (0, 4) else "none",
               "actors": [{"who": "Berry", "action": act, "face": face}], "speaker": "Berry"}
              for i, (line, (act, cam, face)) in enumerate(zip(lines, acts))]
    return check_plan({"title": topic[:1].upper() + topic[1:], "brief": f"A talking strawberry explains {topic}.", "mood": "upbeat",
                       "characters": [{"name": "Berry", "kind": "strawberry"}], "scenes": scenes}, brand)


def envelope(wav_path, frames, lead_frames=0):
    """How loud the voice is in each video frame (0..1): the mouth opens this much. Silence before the line keeps it shut."""
    if not wav_path or not os.path.exists(wav_path):
        return [0.0] * frames
    proc = media.run(["-i", wav_path, "-f", "s16le", "-ac", "1", "-ar", "16000", "-"], timeout=120)
    pcm = np.frombuffer(proc.stdout, dtype=np.int16).astype(np.float32) / 32768.0
    per = 16000 // FPS
    n = max(1, len(pcm) // per)
    rms = np.sqrt(np.mean(pcm[: n * per].reshape(n, per) ** 2, axis=1)) if len(pcm) >= per else np.zeros(1)
    peak = np.percentile(rms, 95) if rms.size else 0.0
    level = np.clip(rms / peak, 0, 1) if peak > 1e-4 else np.zeros_like(rms)
    level = np.where(level < 0.15, 0.0, level) ** 0.8
    out = [0.0] * lead_frames + [round(float(v), 3) for v in level]
    return (out + [0.0] * frames)[:frames]


def render_problem(got: int, frames: int, log: str) -> str:
    """Why a render came up short, in words. Blender's deprecation notices are not errors, so they are never given as the reason."""
    lines = [x.strip() for x in log.splitlines()]
    errors = [x for x in lines if re.search(r"Error|Exception|Traceback|out of memory", x) and "Warning" not in x]
    why = " / ".join(errors[-3:]) if errors else "it was stopped before it finished (Agent HQ or Blender was closed). Make the video again."
    return f"Blender made {got} of {frames} frames: {why[:200]}"


def render_scene(plan, index, seconds, out_path, voice_path=None, lead=0.0, samples=18, timeout=3600):
    """Blender builds and renders scene `index`; the frames become a silent 1080x1920 mp4 of exactly `seconds`."""
    exe = blender_exe()
    if not exe:
        raise RuntimeError("3D needs Blender (free): install it from blender.org or with: winget install BlenderFoundation.Blender")
    frames = max(1, int(round(seconds * FPS)))
    work = tempfile.mkdtemp(prefix="hq3d_")
    try:
        job = {"fps": FPS, "width": RENDER_W, "height": RENDER_H, "samples": samples, "seed": index + 7, "frames": frames, "bpm": plan.get("bpm", 120),
               "out_dir": work, "characters": plan["characters"], "scene": plan["scenes"][index],
               "envelope": envelope(voice_path, frames, int(round(lead * FPS)))}
        job_path = os.path.join(work, "job.json")
        with open(job_path, "w", encoding="utf-8") as f:
            json.dump(job, f)
        proc = subprocess.run([exe, "-b", "--factory-startup", "-noaudio", "--python", SCRIPT, "--", job_path], capture_output=True,
                              timeout=timeout, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        got = sorted(glob.glob(os.path.join(work, "f_*.jpg")))
        if len(got) < frames:
            raise RuntimeError(render_problem(len(got), frames, (proc.stdout + proc.stderr).decode("utf-8", "replace")))
        enc = media.run(["-y", "-framerate", str(FPS), "-start_number", os.path.basename(got[0])[2:-4].lstrip("0") or "0",
                         "-i", os.path.join(work, "f_%04d.jpg"), "-vf", f"scale={W}:{H}:flags=lanczos", "-c:v", "libx264", "-preset", "veryfast",
                         "-crf", "18", "-pix_fmt", "yuv420p", "-frames:v", str(frames), out_path], timeout=600)
        if enc.returncode != 0 or not os.path.exists(out_path):
            raise RuntimeError("Could not join the 3D frames: " + enc.stderr.decode("utf-8", "replace").strip().splitlines()[-1][:160])
        return out_path
    finally:
        shutil.rmtree(work, ignore_errors=True)
