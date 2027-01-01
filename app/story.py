"""Storyteller: makes a series of original animated stories (the "best friend" Roblox-style story, parts 1 to 3 and onwards).

A series is a folder in stories/ with a series.json (the title, the words of every shot, the posting text) and one Blender scene file per
part. The words are read aloud by Echo, Blender draws each shot to the length of its sentence, Montage joins the shots with sound, and the
finished video goes into Agent HQ as a post that waits for the owner's OK. Nothing here approves, posts or deletes anything.

    python -m app.story best_friend 3 voice | stills [shot ...] | video [shot ...] | submit
    python -m app.story best_friend 5 new freeze call learns ...     starts part 5: its series.json entry and a scene file with one shot each
"""
import ast
import glob
import json
import keyword
import os
import shutil
import subprocess
import sys
import time
from contextlib import contextmanager

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STORIES = os.path.join(ROOT, "stories")
STILLS_AT = (0.15, 0.45, 0.72, 0.95)     # where in a shot the preview pictures are taken
MAX_WORDS = 185                          # the words of a new part: about a minute (videos of 50 to 66 seconds get far more views than longer ones)
UNIT = "Follow for part"                 # the invitation every part but the last ends with


class StoryError(Exception):
    pass


# ---- the series file ----------------------------------------------------------------------------------------------------------
def scene_shots(scene_path: str) -> list:
    """The shot names a Blender scene file offers, read from its SHOTS = {...} without running Blender."""
    with open(scene_path, encoding="utf-8") as f:
        tree = ast.parse(f.read())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "SHOTS" for t in node.targets) and isinstance(node.value, ast.Dict):
            return [k.value for k in node.value.keys if isinstance(k, ast.Constant)]
    raise StoryError(f"{os.path.basename(scene_path)} has no SHOTS = {{...}}")


class Series:
    def __init__(self, folder: str):
        self.folder = folder
        path = os.path.join(folder, "series.json")
        if not os.path.exists(path):
            raise StoryError(f"No series.json in {folder}")
        with open(path, encoding="utf-8") as f:
            self.data = json.load(f)
        self.name = self.data["series"]

    @classmethod
    def named(cls, name: str, stories_dir: str = STORIES):
        return cls(os.path.join(stories_dir, name))

    @property
    def parts(self) -> list:
        return self.data["parts"]

    def part(self, number: int) -> dict:
        for p in self.parts:
            if p["part"] == number:
                return p
        raise StoryError(f"{self.name} has no part {number}")

    def next_number(self) -> int:
        return max((p["part"] for p in self.parts), default=0) + 1

    def problems(self, number: int = None) -> list:
        """What is wrong with the series file, in plain words: empty when it is ready to build. Every part is checked unless one is named."""
        found = []
        for p in ([self.part(number)] if number else self.parts):
            tag = f"part {p['part']}"
            scene = os.path.join(self.folder, p.get("scene", ""))
            names = [s["shot"] for s in p.get("shots", [])]
            if not names:
                found.append(f"{tag} has no shots")
            if len(set(names)) != len(names):
                found.append(f"{tag} names a shot twice")
            if not p.get("title"):
                found.append(f"{tag} has no title")
            if not os.path.exists(scene):
                found.append(f"{tag}: the scene file {p.get('scene')} is missing")
            else:
                drawn = scene_shots(scene)
                found += [f"{tag}: shot '{n}' is not drawn in {p['scene']}" for n in names if n not in drawn]
                found += [f"{tag}: {p['scene']} draws '{n}' but the story never uses it" for n in drawn if n not in names]
            found += [f"{tag}: impact '{n}' is not one of its shots" for n in p.get("impacts", []) if n not in names]
            if any(not (s.get("text") or "").strip() for s in p.get("shots", [])):
                found.append(f"{tag} has a shot with no words")
            for s in p.get("shots", []):
                if s.get("text_ar") is not None:
                    from .voiceover import sentences
                    ar = s["text_ar"] if isinstance(s["text_ar"], list) else [s["text_ar"]]
                    if len(ar) != len(sentences(s.get("text"))) or not all(isinstance(x, str) and x.strip() for x in ar):
                        found.append(f"{tag}: shot '{s.get('shot')}' needs text_ar with one Arabic sentence for each sentence of its text")
            post = p.get("posting") or {}
            if not (post.get("youtube", {}).get("title") and post.get("tiktok", {}).get("caption")):
                found.append(f"{tag} has no YouTube and TikTok text")
        return found

    def too_long(self, number: int) -> list:
        """A new part must stay about a minute: what to cut when its words run past MAX_WORDS (the older parts are not judged)."""
        words = sum(len((s.get("text") or "").split()) for s in self.part(number).get("shots", []))
        if words <= MAX_WORDS:
            return []
        return [f"part {number} has {words} words, which is about {round(12 + 0.256 * words)} seconds: too long. Cut it to at most {MAX_WORDS} words "
                "(about a minute): fewer shots or shorter sentences. Keep the scene file's shots, SHOTS and the cues in step, and keep one text_ar sentence "
                "for each sentence of text"]

    def ends_on_cliffhanger(self, number: int) -> bool:
        """A part that is not the last one invites viewers to follow for the next part."""
        return UNIT.lower() in self.part(number)["shots"][-1]["text"].lower()

    def recap(self, upto: int = None) -> str:
        """What happened so far, for whoever writes the next part: each part's words, one after another."""
        out = []
        for p in self.parts:
            if upto is None or p["part"] <= upto:
                out.append(f"Part {p['part']} ({p['title']}): " + " ".join(s["text"] for s in p["shots"]))
        return "\n".join(out)


# ---- one part ----------------------------------------------------------------------------------------------------------------
def shot_job(shot: str, frames: int, folder: str, cues: list, texts: list, envelope: list, only_frames: list = None) -> dict:
    """What Blender is given for one shot."""
    job = {"shot": shot, "frames": frames, "out_dir": folder, "cues": cues, "texts": texts, "envelope": envelope}
    if only_frames:
        job["only_frames"] = only_frames
    return job


def still_frames(frames: int, at=STILLS_AT) -> list:
    return [max(1, min(frames, int(s * frames))) for s in at]


ARABIC_FONTS = ("C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/tahomabd.ttf",
                "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")


def arabic_lines(part: dict) -> dict:
    """{English sentence: Arabic sentence} for a part whose shots carry text_ar, so the video can show both."""
    from .voiceover import sentences
    out = {}
    for s in part.get("shots", []):
        ar = s.get("text_ar")
        ar = [ar] if isinstance(ar, str) else (ar or [])
        for en, a in zip(sentences(s.get("text")), ar):
            out[" ".join(en.split())] = a.strip()
    return out


def arabic_shaper():
    """A function that makes Arabic text drawable by Pillow (joined letters, right to left), or None when the two helper packages
    (arabic-reshaper, python-bidi) or an Arabic font are missing: the video is then made with English captions only."""
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display
        from PIL import ImageFont
    except ImportError:
        return None
    path = next((f for f in ARABIC_FONTS if os.path.exists(f)), "")
    if not path:
        return None
    return (lambda text: get_display(arabic_reshaper.reshape(text)), lambda size: ImageFont.truetype(path, size))


@contextmanager
def story_look(arabic=None, words=False):
    """Captions low over the ground and the title under the channel name, for the length of one build; Montage's own look comes back after."""
    from PIL import Image, ImageDraw
    from . import montage
    shaper = arabic_shaper() if arabic else None

    def low_captions(text, limit=160, top_at=None, below=0):
        img = Image.new("RGBA", (montage.W, montage.H), (0, 0, 0, 0))
        text = montage.clean_text(text, limit)
        if not text:
            return img
        draw = ImageDraw.Draw(img)
        size = 76
        while True:
            font = montage._font(size)
            lines = montage._wrap(draw, text, font, montage.W - 150)
            if len(lines) <= 2 or size <= 60:
                break
            size -= 4
        line_h = int(size * 1.2)
        top = 1600 - line_h * len(lines)
        for i, line in enumerate(lines):
            draw.text(((montage.W - draw.textlength(line, font=font)) / 2, top + i * line_h), line, font=font, fill=(255, 255, 255, 255),
                      stroke_width=8, stroke_fill=(10, 10, 10, 255))
        ar = shaper and (arabic or {}).get(" ".join(str(text).split()))
        if ar:                                     # the same sentence in Arabic, in gold, just above the English
            shape, ar_font = shaper
            afont = ar_font(54)
            alines = montage._wrap(draw, ar, afont, montage.W - 150)[:2]
            a_h = int(54 * 1.3)
            a_top = top - 14 - a_h * len(alines)
            for i, line in enumerate(alines):
                shown = shape(line)
                draw.text(((montage.W - draw.textlength(shown, font=afont)) / 2, a_top + i * a_h), shown, font=afont, fill=(255, 214, 64, 255),
                          stroke_width=7, stroke_fill=(10, 10, 10, 255))
        return img

    def title_under_handle(text, small=False):
        img = Image.new("RGBA", (montage.W, montage.H), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        size = 58
        font = montage._font(size)
        for i, line in enumerate(montage._wrap(draw, montage.clean_text(text, 70), font, montage.W - 120)[:2]):
            draw.text(((montage.W - draw.textlength(line, font=font)) / 2, 296 + i * int(size * 1.08)), line, font=font,
                      fill=(255, 214, 64, 255) if i % 2 == 0 else (255, 255, 255, 255), stroke_width=8, stroke_fill=(18, 60, 24, 255))
        return img

    def yellow_word(word, impact=False, box=False):
        """One bold yellow word with a thick black outline, in the lower middle of the picture (the look of cinematic story shorts)."""
        img = Image.new("RGBA", (montage.W, montage.H), (0, 0, 0, 0))
        word = montage.clean_text(word, 30)
        if not word:
            return img
        draw = ImageDraw.Draw(img)
        size = 150 if impact else 128
        font = montage._font(size)
        while draw.textlength(word, font=font) > montage.W - 140 and size > 64:
            size -= 8
            font = montage._font(size)
        w = draw.textlength(word, font=font)
        draw.text(((montage.W - w) / 2, 1290 - size // 2), word, font=font, fill=(255, 226, 40, 255), stroke_width=max(9, size // 10),
                  stroke_fill=(6, 6, 10, 255))
        return img

    before = montage.text_layer, montage.title_layer, montage.word_layer
    montage.text_layer, montage.title_layer = low_captions, title_under_handle
    if words:
        montage.word_layer = yellow_word
    try:
        yield
    finally:
        montage.text_layer, montage.title_layer, montage.word_layer = before


class Storyteller:
    def __init__(self, series: Series, number: int, data_dir: str = None, root: str = ROOT):
        self.series, self.part, self.root = series, series.part(number), root
        self.number = number
        self.out = os.path.join(data_dir or os.path.join(root, "data"), "stories", series.name, f"part{number}")
        self.work = os.path.join(self.out, "work")
        self.shots = [s["shot"] for s in self.part["shots"]]
        self.voice, self.seconds, self.cues = None, None, None

    @property
    def video_path(self) -> str:
        return os.path.join(self.out, f"{self.series.name}_part{self.number}.mp4")

    def speak(self):
        """Echo reads every shot; the voice lengths set how long Blender draws each one."""
        from . import montage
        from .voiceover import Echo, tone_speed
        bad = self.series.problems(self.number)
        if bad:
            raise StoryError("; ".join(bad))
        os.makedirs(self.work, exist_ok=True)
        echo = Echo("", voice=self.series.data["voice"], engine="kokoro", kokoro_dir=os.path.join(self.root, "data", "models", "kokoro"), speed=1.0)
        self.voice = echo.speak([s["text"] for s in self.part["shots"]], os.path.join(self.work, "narration"), voice=self.series.data["voice"],
                                speed=tone_speed(self.series.data.get("speed", "normal")))
        _, _, self.seconds = montage.scene_seconds(self.voice)
        self.cues = [[round(montage.LEAD + a, 2) for _, a, _ in line["subtitles"]] for line in self.voice]
        return self.seconds

    def render(self, index: int, stills: bool = False):
        """Blender draws one shot (every frame, or four stills to look at). Returns the folder and the pictures."""
        from . import montage, studio3d
        if self.voice is None:
            self.speak()
        shot, line = self.shots[index], self.voice[index]
        frames = int(round(self.seconds[index] * montage.FPS))
        folder = os.path.join(self.work, shot + ("_stills" if stills else ""))
        shutil.rmtree(folder, ignore_errors=True)
        os.makedirs(folder)
        job = shot_job(shot, frames, folder, self.cues[index], [t for t, _, _ in line["subtitles"]],
                       studio3d.envelope(line.get("path"), frames, int(round(montage.LEAD * montage.FPS))), still_frames(frames) if stills else None)
        path = os.path.join(self.work, shot + ".json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(job, f)
        began = time.time()
        scene = os.path.join(self.series.folder, self.part["scene"])
        proc = subprocess.run([studio3d.blender_exe(), "-b", "--factory-startup", "-noaudio", "--python", scene, "--", path],
                              capture_output=True, timeout=3 * 3600)
        got = sorted(glob.glob(os.path.join(folder, "*.jpg")))
        print(shot, f"{self.seconds[index]:.1f}s:", len(got), "pictures in", round(time.time() - began), "s", flush=True)
        if len(got) < (len(job.get("only_frames") or []) or frames):
            raise StoryError(f"Blender drew {len(got)} pictures of {shot}: " + (proc.stdout + proc.stderr).decode("utf-8", "replace")[-1500:])
        return folder, got

    def stills_sheet(self, name: str) -> str:
        from PIL import Image
        _, got = self.render(self.shots.index(name), stills=True)
        sheet = Image.new("RGB", (360 * len(got) + 10 * (len(got) - 1), 640), "white")
        for k, p in enumerate(got):
            sheet.paste(Image.open(p).resize((360, 640)), (k * 370, 0))
        path = os.path.join(self.work, name + ".jpg")
        sheet.save(path)
        return path

    def video(self, again=()):
        """Draws the shots that have no clip yet (or are named in again), then Montage joins them with the voice and the sound."""
        from . import media, montage
        if self.voice is None:
            self.speak()
        clips = []
        for i, shot in enumerate(self.shots):
            clip = os.path.join(self.work, shot + ".mp4")
            if not os.path.exists(clip) or shot in again:
                folder, _ = self.render(i)
                enc = media.run(["-y", "-framerate", str(montage.FPS), "-i", os.path.join(folder, "f_%04d.jpg"), "-vf", "scale=1080:1920:flags=lanczos",
                                 "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", clip], timeout=900)
                if enc.returncode != 0:
                    raise StoryError("Could not make the clip of " + shot + ": " + enc.stderr.decode("utf-8", "replace")[-500:])
                shutil.rmtree(folder, ignore_errors=True)
            clips.append(clip)
        words = self.series.data.get("captions") == "words"          # one yellow word at a time instead of two lines (and no Arabic overlay)
        with story_look(None if words else arabic_lines(self.part), words=words):
            report = montage.build([], [], self.video_path, os.path.join(self.work, "slides"), sound="cinematic",
                                   impacts=tuple(self.shots.index(n) for n in self.part.get("impacts", [])), voice=self.voice, captions="words" if words else "lines",
                                   clips=clips, title=self.part["title"])
        return report

    def submit(self, pipeline, store, platforms=("tiktok", "youtube")) -> int:
        """Puts the finished video into Agent HQ as a post that waits for the owner. Approves, schedules and posts nothing."""
        if not os.path.exists(self.video_path):
            raise StoryError("The video is not made yet: run 'video' first")
        title = self.part.get("post_title") or self.part["title"]
        if any(p["title"] == title for p in store.posts_in(("ready_for_approval", "blocked", "scheduled", "posted"))):
            raise StoryError(f"'{title}' is already in Agent HQ: nothing added")
        with open(self.video_path, "rb") as f:
            pid = pipeline.submit_video(title, self.part["brief"], f.read(), list(platforms),
                                        {"jump_cuts": False, "highlights": False, "hook": "", "max_seconds": 180})
        post = store.get_post(pid)
        if post["status"] in ("ready_for_approval", "blocked") and post["seo"]:
            pipeline.edit_seo(pid, self.part["posting"])
        return pid


SHOT_TEMPLATE = """

def {name}(frames, env, cues):
    hall(warm=0.55, opened=0.0)
    jay = toy("JAY")
    cam = lens(3.8)
    cam.data.lens = 38
    for f in range(1, frames + 1):
        t = f / FPS
        stand(jay, f, 0.55, 0.3, face=-1.1, t=t, nod=0.1)
        face_anim(jay, f, t, env[f - 1], wide=0.5, scared=0.7)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((1.2, -7.0, 2.1), (0.9, -6.0, 2.0), u), mix((-0.3, 1.0, 1.7), (-0.1, 0.9, 1.7), u))
"""

SCENE_TEMPLATE = '''"""Runs inside Blender: the shots of part {number}, "{title}".
blender -b --factory-startup --python part{number}.py -- job.json"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
WORLD = os.path.join(HERE, "world.py")
exec(compile(open(WORLD, encoding="utf-8").read(), WORLD, "exec"))   # the cast, the places and run()
NIGHT_FILE = os.path.join(HERE, "night.py")
exec(compile(open(NIGHT_FILE, encoding="utf-8").read(), NIGHT_FILE, "exec"))   # the hall and the tools parts 3 and 4 share
{shots}

SHOTS = {{{table}}}


run()
'''


def scaffold(series: "Series", number: int, shots: list, title: str = "") -> str:
    """Starts a part: its entry in series.json (empty words, to be written) and a scene file with one starting shot each. Refuses to overwrite."""
    shots = [s.strip() for s in shots if s.strip()]
    if not shots:
        raise StoryError("Name the shots, for example: new freeze call learns")
    for s in shots:
        if not s.isidentifier() or keyword.iskeyword(s):
            raise StoryError(f"'{s}' cannot be a shot name: use letters, digits and underscores, and not a Python word")
    if len(set(shots)) != len(shots):
        raise StoryError("A shot is named twice")
    if any(p["part"] == number for p in series.parts):
        raise StoryError(f"Part {number} is already in series.json")
    scene = os.path.join(series.folder, f"part{number}.py")
    if os.path.exists(scene):
        raise StoryError(f"{os.path.basename(scene)} already exists: nothing overwritten")
    title = title or f"PART {number}: ..."
    with open(os.path.join(series.folder, "series.json"), encoding="utf-8") as f:
        data = json.load(f)
    data["parts"].append({"part": number, "title": title, "post_title": title.replace("PART", "Part", 1), "scene": f"part{number}.py", "impacts": [],
                          "shots": [{"shot": s, "text": ""} for s in shots], "brief": "",
                          "posting": {"youtube": {"title": "", "description": ""}, "tiktok": {"caption": ""}}})
    body = "".join(SHOT_TEMPLATE.format(name=s) for s in shots)
    with open(scene, "w", encoding="utf-8", newline=chr(10)) as f:
        f.write(SCENE_TEMPLATE.format(number=number, title=title, shots=body, table=", ".join(f'"{s}": {s}' for s in shots)))
    with open(os.path.join(series.folder, "series.json"), "w", encoding="utf-8", newline=chr(10)) as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
    return scene


def main(argv):
    if len(argv) < 3 or argv[2] not in ("voice", "stills", "video", "submit", "check", "new"):
        print(__doc__)
        return 2
    series, number, mode, named = Series.named(argv[0]), int(argv[1]), argv[2], argv[3:]
    if mode == "new":
        print(scaffold(series, number, named))
        print("Now write the words of each shot in series.json (and the posting text), then edit the scene; 'check' lists what is still missing.")
        return 0
    if mode == "check":
        bad = series.problems(number) + (series.too_long(number) if "short" in named else [])
        print("\n".join(bad) or "ready")
        return 1 if bad else 0
    tell = Storyteller(series, number)
    if mode == "voice":
        seconds = tell.speak()
        for shot, s in zip(tell.shots, seconds):
            print(shot, f"{s:.1f}s")
    elif mode == "stills":
        for name in named or tell.shots:
            print(tell.stills_sheet(name))
    elif mode == "video":
        report = tell.video(again=named)
        print("seconds", round(report["seconds"], 1), tell.video_path)
    else:
        from . import create_app
        from .accounts import Accounts
        from .envfile import load_env
        load_env()
        ws = Accounts(os.path.join(ROOT, "data", "accounts.db")).workspace("main")
        hq = create_app({"DATA_DIR": ws["data_dir"], "BRAND_FILE": ws["brand_file"], "SYNC": True}).extensions["hq"]
        print("post", tell.submit(hq["pipeline"], hq["store"]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
