"""Montage: the photos-to-video agent. Turns a handful of photos into a short vertical video, with no AI and no stock footage:

  * each photo becomes a 1080x1920 slide (the photo whole, over a blurred copy of itself) with a slow camera move: zoom in, zoom out,
    pan left or pan right, so a still photo feels alive;
  * each slide can carry one line of big on-screen text (white with a dark outline, the style short-video viewers read at a glance);
  * slides are joined with quick transitions (fade, slide, wipe, zoom);
  * the sound is an optional simple beat made here from plain tones (so there is no music licence to worry about), or silence.

The result is a raw clip that goes to Splice like any uploaded video (Splice levels the sound and adds the handle, Proof checks it).
Montage only uses the photos it is given and the text it is given; it never adds words of its own."""
import os
import re

from PIL import Image, ImageDraw, ImageFilter, ImageOps

from . import media
from .editor import _font, load

W, H = 1080, 1920
SCALE = 2                     # slides are drawn at twice the size so the camera move stays smooth
FPS = 30
FADE = 0.35                   # seconds each transition takes
MIN_PHOTOS, MAX_PHOTOS = 2, 30   # fast-cut story videos use many short scenes
LEAD = 0.15                   # the voice starts this long after its scene appears
TAIL = 0.45                   # and the scene stays this long after the voice stops
BED = 0.12                    # the beat's volume under a voice
MOVES = ("zoom_in", "pan_right", "zoom_out", "pan_left")
TRANSITIONS = ("fade", "slideleft", "smoothup", "wipeleft", "circleopen")
NOT_DRAWABLE = re.compile("[\U0001F000-\U0001FAFF☀-➿️‍]")   # emoji: the outline font cannot draw them


def clean_text(text: str, limit: int = 90) -> str:
    return " ".join(NOT_DRAWABLE.sub("", str(text or "")).split())[:limit]


def _wrap(draw, text, font, width):
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if draw.textlength(trial, font=font) <= width or not line:
            line = trial
        else:
            lines.append(line)
            line = word
    if line:
        lines.append(line)
    return lines


def text_layer(text: str, limit: int = 90) -> Image.Image:
    """The slide's words as a transparent 1080x1920 layer: big, outlined, in the upper third (clear of the platforms' buttons)."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    text = clean_text(text, limit)
    if not text:
        return img
    draw = ImageDraw.Draw(img)
    size = 104
    while True:  # shrink until it fits in four lines
        font = _font(size)
        lines = _wrap(draw, text, font, W - 140)
        if len(lines) <= 4 or size <= 60:
            break
        size -= 8
    line_h = int(size * 1.18)
    top = 360 - (len(lines) - 1) * line_h // 4
    for i, line in enumerate(lines[:4]):
        w = draw.textlength(line, font=font)
        draw.text(((W - w) / 2, top + i * line_h), line, font=font, fill=(255, 255, 255, 255),
                  stroke_width=max(6, size // 12), stroke_fill=(10, 10, 10, 255))
    return img


def still(img: Image.Image) -> Image.Image:
    """The photo whole, over a darkened, blurred copy of itself, at twice the slide size."""
    w, h = W * SCALE, H * SCALE
    bg = ImageOps.fit(img, (w // 4, h // 4), method=Image.LANCZOS).filter(ImageFilter.GaussianBlur(10)).resize((w, h), Image.LANCZOS)
    bg = Image.blend(bg, Image.new("RGB", (w, h), (8, 10, 12)), 0.35)
    fg = ImageOps.contain(img, (w, h), method=Image.LANCZOS)
    bg.paste(fg, ((w - fg.width) // 2, (h - fg.height) // 2))
    return bg


WORD_Y = 640  # the middle of the upper half: clear of the faces in the scene and of the platforms' buttons


def word_layer(word: str, impact: bool = False) -> Image.Image:
    """One word, big, in the middle of the screen: the one-word-at-a-time caption style of short meme videos."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    word = clean_text(word, 30)
    if not word:
        return img
    draw = ImageDraw.Draw(img)
    size = 150 if impact else 112
    font = _font(size)
    while draw.textlength(word, font=font) > W - 120 and size > 60:
        size -= 8
        font = _font(size)
    w = draw.textlength(word, font=font)
    draw.text(((W - w) / 2, WORD_Y - size // 2), word, font=font, fill=(255, 214, 64, 255) if impact else (255, 255, 255, 255),
              stroke_width=max(8, size // 11), stroke_fill=(8, 8, 8, 255))
    return img


def word_times(subtitles: list) -> list:
    """[(word, start, end)] from Echo's subtitle pieces: each piece's time shared by its words, by length."""
    out = []
    for line, a, b in subtitles:
        words = line.split()
        total = sum(len(w) + 1 for w in words) or 1
        t = a
        for w in words:
            d = (b - a) * (len(w) + 1) / total
            out.append((w, t, t + d))
            t += d
    return out


def _move(kind: str, frames: int) -> str:
    n = max(frames - 1, 1)
    centre_x, centre_y = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    if kind == "punch":  # a hard zoom that settles in a fifth of a second: the beat-drop hit
        return f"zoompan=z='1+0.22*max(1-on/6,0)+0.04*on/{n}':x='{centre_x}':y='{centre_y}'"
    if kind == "zoom_in":
        return f"zoompan=z='1+0.12*on/{n}':x='{centre_x}':y='{centre_y}'"
    if kind == "zoom_out":
        return f"zoompan=z='1.12-0.12*on/{n}':x='{centre_x}':y='{centre_y}'"
    if kind == "pan_right":
        return f"zoompan=z='1.1':x='(iw-iw/zoom)*on/{n}':y='{centre_y}'"
    return f"zoompan=z='1.1':x='(iw-iw/zoom)*(1-on/{n})':y='{centre_y}'"


BEAT = ("0.9*sin(2*PI*(52*mod(t,0.5)+3.4*(1-exp(-30*mod(t,0.5)))))*exp(-7*mod(t,0.5))"          # a kick on every beat (120 bpm)
        "+0.10*(2*random(0)-1)*exp(-55*mod(t+0.25,0.5))"                                     # a soft hi-hat between kicks
        "+0.18*sin(2*PI*110*t)*exp(-4*mod(t,2))*lt(mod(t,2),1)")                              # a low note every two bars


# a darker, heavier bed in the spirit of phonk: a long 808 on every beat, a cowbell riff on the off-steps, a closed hat (all made here)
PHONK = ("0.95*sin(2*PI*(42*mod(t,0.5)+2.2*(1-exp(-12*mod(t,0.5)))))*exp(-3.2*mod(t,0.5))"
         "+0.16*(sgn(sin(2*PI*560*(1+0.12*eq(mod(floor(t/2),4),2)-0.06*eq(mod(floor(t/2),4),3))*t))"
         "+sgn(sin(2*PI*845*(1+0.12*eq(mod(floor(t/2),4),2)-0.06*eq(mod(floor(t/2),4),3))*t)))"
         "*exp(-22*mod(t,0.125))*(eq(mod(floor(t*8),8),0)+eq(mod(floor(t*8),8),3)+eq(mod(floor(t*8),8),6))"
         "+0.07*(2*random(0)-1)*exp(-70*mod(t,0.125))")
# a soft café bed: a gentle kick at 80 bpm, a light hat, and two warm chords that swell in turn (Fmaj7, Em7; all made here)
CHILL = ("0.5*sin(2*PI*(48*mod(t,0.75)+2.6*(1-exp(-20*mod(t,0.75)))))*exp(-6*mod(t,0.75))"
         "+0.04*(2*random(0)-1)*exp(-60*mod(t+0.375,0.75))"
         "+0.08*(1-exp(-4*mod(t,3)))*exp(-0.35*mod(t,3))*if(lt(mod(t,6),3),"
         "sin(2*PI*174.61*t)+sin(2*PI*220*t)+sin(2*PI*261.63*t)+sin(2*PI*329.63*t),"
         "sin(2*PI*164.81*t)+sin(2*PI*196*t)+sin(2*PI*246.94*t)+sin(2*PI*293.66*t))")
BEDS = {"beat": BEAT, "phonk": PHONK, "chill": CHILL}
HIT = "0.95*sin(2*PI*(38*t+4*(1-exp(-16*t))))*exp(-3.5*t)+0.35*(2*random(0)-1)*exp(-30*t)"   # the boom under a beat drop


def beat_drops(narration: list) -> set:
    """The scenes whose whole narration is one short shout ("HUSS!", "BOOM!"): they get the flash, the punch-in and the boom."""
    return {i for i, n in enumerate(narration) if n and n.strip().endswith("!") and len(n.split()) <= 2}


def plan_seconds(count: int, per_slide: float, first: float = None) -> list:
    first = per_slide if first is None else first
    return [round(first if i == 0 else per_slide, 2) for i in range(count)]


def build(photos: list, texts: list, out_path: str, work_dir: str, per_slide: float = 2.6, first: float = 2.0, sound: str = "beat",
          voice: list = None, voice_speed: float = 1.0, captions: str = "lines", impacts=(), hold: float = None) -> dict:
    """Make the raw montage at out_path from photo files (already checked and re-encoded). Returns a report.

    With `voice` (Echo's [{"path", "seconds", "subtitles"}] per photo) each slide lasts as long as its narration, the narration's
    sentences appear as subtitles in time with it, and the beat plays quietly underneath."""
    if not MIN_PHOTOS <= len(photos) <= MAX_PHOTOS:
        raise ValueError(f"Use {MIN_PHOTOS} to {MAX_PHOTOS} photos.")
    os.makedirs(work_dir, exist_ok=True)
    if voice:
        if len(voice) != len(photos):
            raise ValueError("There must be one piece of narration per photo.")
        speed = min(max(float(voice_speed), 0.8), 2.0)  # up to double speed, the fast meme-narrator pace (pitch is kept)
        tail = TAIL if hold is None else min(max(float(hold), 0.1), 4.0)  # how long each scene stays after its line
        voice = [dict(v, seconds=v["seconds"] / speed, subtitles=[(t, a / speed, b / speed) for t, a, b in v["subtitles"]]) for v in voice]
        seconds = [round(max(v["seconds"], 0.5) + LEAD + tail + (FADE if i < len(photos) - 1 else 0.6), 3) for i, v in enumerate(voice)]
    else:
        seconds = plan_seconds(len(photos), per_slide, first)
    clips = []
    for i, path in enumerate(photos):
        with Image.open(path) as img:
            s = still(img.convert("RGB"))
        s_path, t_path, c_path = (os.path.join(work_dir, f"s{i}.{e}") for e in ("jpg", "png", "mp4"))
        s.save(s_path, "JPEG", quality=92)
        frames = int(round(seconds[i] * FPS))
        layers = []  # (png, start, end): one line of text for the whole slide, or the narration's subtitles in time
        if voice and captions == "words":
            for k, (word, a, b) in enumerate(word_times(voice[i]["subtitles"])):
                lp = os.path.join(work_dir, f"s{i}_{k}.png")
                word_layer(word, impact=i in impacts).save(lp)
                layers.append((lp, a + LEAD, b + LEAD))
        elif voice:
            for k, (line, a, b) in enumerate(voice[i]["subtitles"]):
                lp = os.path.join(work_dir, f"s{i}_{k}.png")
                text_layer(line, limit=160).save(lp)
                layers.append((lp, a + LEAD, b + LEAD))
        else:
            text_layer(texts[i] if i < len(texts) else "").save(t_path)
            layers.append((t_path, 0, seconds[i]))
        inputs = ["-protocol_whitelist", "file", "-i", s_path]
        move = "punch" if i in impacts else MOVES[i % len(MOVES)]
        graph, last = [f"[0:v]{_move(move, frames)}:d={frames}:s={W}x{H}:fps={FPS}[m0]"], "[m0]"
        for k, (lp, a, b) in enumerate(layers):
            inputs += ["-protocol_whitelist", "file", "-i", lp]
            graph.append(f"{last}[{k + 1}:v]overlay=0:0:enable='between(t,{a:.3f},{b:.3f})'[m{k + 1}]")
            last = f"[m{k + 1}]"
        graph.append(f"{last}format=yuv420p[v]")
        graph = ";".join(graph)
        proc = media.run([*inputs,
                          "-filter_complex", graph, "-map", "[v]", "-frames:v", str(frames), "-r", str(FPS),
                          "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-y", c_path])
        if proc.returncode != 0:
            raise RuntimeError(f"Could not make slide {i + 1}: " + proc.stderr.decode("utf-8", "replace").strip().splitlines()[-1][:160])
        clips.append(c_path)

    # join the slides with transitions
    args, chain, length = [], [], seconds[0]
    for c in clips:
        args += ["-protocol_whitelist", "file", "-i", c]
    last = "[0:v]"
    for k in range(1, len(clips)):
        out = f"[x{k}]"
        kind = "fadewhite" if k in impacts else TRANSITIONS[(k - 1) % len(TRANSITIONS)]   # a white flash into a beat drop
        chain.append(f"{last}[{k}:v]xfade=transition={kind}:duration={FADE}:offset={length - FADE:.3f}{out}")
        length = length + seconds[k] - FADE
        last = out
    chain.append(f"{last}format=yuv420p[v]")
    total = round(length, 3)
    n = len(clips)
    if sound in BEDS:
        args += ["-f", "lavfi", "-i", f"aevalsrc='{BEDS[sound]}':s=48000:d={total}"]
        vol = f",volume={BED * (1.6 if sound == 'phonk' else 1)}" if voice else ""
        tone = ",lowpass=f=3500" if sound == "phonk" else ""
        chain.append(f"[{n}:a]afade=t=out:st={max(total - 0.8, 0):.3f}:d=0.8{tone},pan=stereo|c0=c0|c1=c0{vol}[bed]")
    else:
        args += ["-f", "lavfi", "-i", f"anullsrc=r=48000:cl=stereo:d={total}"]
        chain.append(f"[{n}:a]anull[bed]")
    if voice:  # each scene's narration starts LEAD after its slide appears (slides overlap by FADE)
        mixed, start = ["[bed]"], 0.0
        for i, v in enumerate(voice):
            if v.get("path"):
                args += ["-protocol_whitelist", "file", "-i", v["path"]]
                idx = n + len(mixed)
                ms = int(round((start + LEAD) * 1000))
                tempo = f"atempo={speed:.3f}," if abs(speed - 1) > 0.001 else ""
                chain.append(f"[{idx}:a]aresample=48000,{tempo}pan=stereo|c0=c0|c1=c0,adelay={ms}|{ms}[v{i}]")
                mixed.append(f"[v{i}]")
            start += seconds[i] - FADE
        start = 0.0
        for i in range(len(voice)):  # a boom under every beat drop
            if i in impacts:
                args += ["-f", "lavfi", "-i", f"aevalsrc='{HIT}':s=48000:d=1.2"]
                idx = n + len(mixed)
                ms = int(round(start * 1000))
                chain.append(f"[{idx}:a]volume=0.8,pan=stereo|c0=c0|c1=c0,adelay={ms}|{ms}[h{i}]")
                mixed.append(f"[h{i}]")
            start += seconds[i] - FADE
        chain.append(f"{''.join(mixed)}amix=inputs={len(mixed)}:normalize=0:duration=first[a]")
    else:
        chain.append("[bed]anull[a]")
    proc = media.run(args + ["-filter_complex", ";".join(chain), "-map", "[v]", "-map", "[a]", "-t", f"{total:.3f}",
                             "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-c:a", "aac", "-b:a", "160k",
                             "-movflags", "+faststart", "-y", out_path])
    if proc.returncode != 0 or not os.path.exists(out_path):
        raise RuntimeError("Could not join the slides: " + proc.stderr.decode("utf-8", "replace").strip().splitlines()[-1][:160])
    for name in os.listdir(work_dir):
        os.remove(os.path.join(work_dir, name))
    return {"photos": len(photos), "seconds": total, "sound": sound, "voice": bool(voice), "voice_speed": speed if voice else None,
            "captions": captions, "impacts": sorted(impacts),
            "moves": [MOVES[i % len(MOVES)] for i in range(len(photos))]}


def check_photos(images: list) -> list:
    """Every photo decoded (like Reel does), all of them checked before anything is kept."""
    if not MIN_PHOTOS <= len(images) <= MAX_PHOTOS:
        raise ValueError(f"Choose {MIN_PHOTOS} to {MAX_PHOTOS} photos.")
    return [load(data) for data in images]


def keep_photos(decoded: list, media_dir: str, post_id: int) -> list:
    """Re-encode the checked photos under our own names. Returns the paths."""
    os.makedirs(media_dir, exist_ok=True)
    paths = []
    for i, img in enumerate(decoded):
        path = os.path.join(media_dir, f"{int(post_id)}_photo{i}.jpg")
        img.save(path, "JPEG", quality=92)
        paths.append(path)
    return paths
