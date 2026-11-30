"""Splice: the video editing agent. Turns a raw clip into a vertical short that is ready for TikTok and YouTube Shorts:

  1. trims the start and end the owner asked for;
  2. jump cuts: removes the quiet stretches (dead air between sentences), keeping a little breath around each cut;
  3. keeps it under the brand's length limit;
  4. reframes it to 1080x1920 (9:16) with a blurred copy behind, so nothing is cropped away;
  5. evens out the sound to the loudness the platforms play at (-14 LUFS);
  6. adds the brand handle, and the hook line for the first three seconds;
  7. for an ad or a long process video: "best moments" keeps the liveliest few seconds of every part of the clip (so a long clip
     tells its whole story within the limit, ending on its last shot), a music bed made here can play under the clip's own sound,
     and one line of on-screen text can be shown on each part.

Everything is plain ffmpeg, so the same clip and settings always give the same edit. Splice never invents footage, music or claims."""
import os

from PIL import Image, ImageDraw

from . import media
from .editor import _font
from . import music as music_shelf
from .montage import text_layer

W, H = 1080, 1920
FPS = 30
HOOK_SECONDS = 3
BREATH = 0.15          # seconds kept on each side of a cut, so speech is not clipped
MIN_PIECE = 0.25       # pieces shorter than this are dropped
MAX_PIECES = 80

DEFAULTS = {"trim_start": 0.0, "trim_end": 0.0, "jump_cuts": True, "hook": "", "max_seconds": 60,
            "highlights": False, "music": "none", "labels": [], "look": "none", "voiceover": [], "voice": "", "tone": "normal"}
LOOKS = {   # simple, even colour work: lift a dim room, add a little warmth (ffmpeg eq + colour balance)
    "bright": "eq=brightness=0.07:contrast=1.1:saturation=1.15:gamma=1.12",
    "warm": "eq=brightness=0.07:contrast=1.12:saturation=1.28:gamma=1.12,colorbalance=rs=0.09:gs=0.02:bs=-0.08:rm=0.06:bm=-0.05:rh=0.03:bh=-0.03",
}
SEGMENT = 4.5          # seconds kept from each part of a long clip in "best moments"
MAX_LABELS = 14


def clean_settings(raw: dict, brand: dict) -> dict:
    """The owner's edit settings, checked and clamped. Unknown keys are dropped."""
    video = brand.get("video", {})
    out = dict(DEFAULTS, max_seconds=int(video.get("max_seconds", 60)), jump_cuts=bool(video.get("jump_cuts", True)))
    raw = raw or {}
    for key in ("trim_start", "trim_end"):
        if key in raw:
            try:
                out[key] = round(min(max(float(raw[key]), 0.0), 600.0), 2)
            except (TypeError, ValueError):
                raise ValueError(f"{key.replace('_', ' ')} must be a number of seconds.") from None
    if "jump_cuts" in raw:
        out["jump_cuts"] = bool(raw["jump_cuts"])
    if "hook" in raw:
        out["hook"] = " ".join(str(raw["hook"] or "").split())[:60]
    if "highlights" in raw:
        out["highlights"] = bool(raw["highlights"]) and str(raw["highlights"]).lower() not in ("0", "false", "off")
    if "music" in raw:
        key = str(raw["music"] or "")
        out["music"] = key if key in music_shelf.BUILTIN or music_shelf.TRACK_ID.match(key[4:]) and key.startswith("lib:") else "none"
    if "look" in raw:
        out["look"] = raw["look"] if raw["look"] in ("none", *LOOKS) else "none"
    if "voiceover" in raw:   # one line per part; an empty line keeps its place (no voice on that part)
        lines = raw["voiceover"].splitlines() if isinstance(raw["voiceover"], str) else list(raw["voiceover"] or [])
        lines = [" ".join(str(x).split())[:240] for x in lines][:MAX_LABELS]
        while lines and not lines[-1]:
            lines.pop()
        out["voiceover"] = lines if any(lines) else []
    if "voice" in raw:
        out["voice"] = "".join(ch for ch in str(raw["voice"] or "") if ch.isalnum() or ch == "_")[:30]
    if "tone" in raw:
        out["tone"] = str(raw["tone"] or "normal")[:12]
    if "labels" in raw:
        lines = raw["labels"].splitlines() if isinstance(raw["labels"], str) else list(raw["labels"] or [])
        out["labels"] = [" ".join(str(x).split())[:70] for x in lines if str(x).strip()][:MAX_LABELS]
    if "max_seconds" in raw:
        try:
            out["max_seconds"] = int(min(max(int(raw["max_seconds"]), 5), int(video.get("hard_max_seconds", 180))))
        except (TypeError, ValueError):
            raise ValueError("The length limit must be a whole number of seconds.") from None
    return out


def highlight_plan(duration: float, motion: list, settings: dict, fps: int = 2) -> list:
    """Best moments: split the clip (after the owner's trims) into equal parts and keep the busiest SEGMENT seconds of each, so
    the edit covers the whole clip within the limit. The last part always keeps its ending (the finished result). Pure."""
    start = min(settings["trim_start"], max(duration - 1, 0))
    end = min(max(duration - settings["trim_end"], start + 1), duration)
    limit = settings["max_seconds"]
    if end - start <= limit:
        return [(round(start, 3), round(end, 3))]
    parts = max(2, int(limit // SEGMENT))
    seg = limit / parts
    step = (end - start) / parts
    pieces = []
    for k in range(parts):
        p0, p1 = start + k * step, start + (k + 1) * step
        if k == parts - 1:
            a = max(p0, end - seg)
        else:
            best, a = -1.0, p0
            t = p0
            while t + seg <= p1 + 1e-6:
                i0, i1 = int(t * fps), int((t + seg) * fps)
                score = sum(motion[i0:i1]) if motion else 0.0
                if score > best:
                    best, a = score, t
                t += 1.0 / fps
        pieces.append((round(a, 3), round(min(a + seg, end), 3)))
    return pieces


def plan(duration: float, quiet: list, settings: dict) -> tuple:
    """Which pieces of the clip to keep, as [(start, end)], and how many seconds of quiet were removed. Pure, so it is easy to test."""
    start = min(settings["trim_start"], max(duration - 1, 0))
    end = max(duration - settings["trim_end"], start + 1)
    end = min(end, duration)
    pieces = [(start, end)]
    if settings["jump_cuts"] and quiet:
        pieces = []
        cursor = start
        for q0, q1 in sorted(quiet):
            cut0, cut1 = max(q0 + BREATH, start), min(q1 - BREATH, end)
            if cut1 - cut0 <= 0:
                continue
            if cut0 > cursor:
                pieces.append((cursor, cut0))
            cursor = max(cursor, cut1)
        if cursor < end:
            pieces.append((cursor, end))
        pieces = [(a, b) for a, b in pieces if b - a >= MIN_PIECE]
        if not pieces or len(pieces) > MAX_PIECES:  # all quiet, or too choppy to be watchable: keep it whole
            pieces = [(start, end)]
    kept = sum(b - a for a, b in pieces)
    removed = round((end - start) - kept, 2)
    # keep it under the limit: cut the end of the last pieces
    limit, out, total = settings["max_seconds"], [], 0.0
    for a, b in pieces:
        if total >= limit:
            break
        b = min(b, a + (limit - total))
        out.append((round(a, 3), round(b, 3)))
        total += b - a
    return out, removed, kept > limit


def _band(handle: str) -> Image.Image:
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if not handle:
        return img
    # A small handle near the top, outlined instead of on a dark strip: it stays clear of the picture's middle (where the people are
    # in a drawn story), of the subtitles below it, and of TikTok's caption and buttons at the bottom of the screen.
    draw = ImageDraw.Draw(img)
    font = _font(38)
    box = draw.textbbox((0, 0), handle, font=font)
    draw.text(((W - (box[2] - box[0])) // 2, 236), handle, font=font, fill=(255, 255, 255, 215),
              stroke_width=3, stroke_fill=(0, 0, 0, 150))
    return img


def _wrap(draw, text: str, font, width: int) -> list:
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
    return lines[:3]


def _hook(text: str) -> Image.Image:
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if not text:
        return img
    draw = ImageDraw.Draw(img)
    font = _font(72)
    lines = _wrap(draw, text, font, W - 160)
    line_h = 92
    top = 300
    pad = 34
    height = line_h * len(lines) + pad * 2
    draw.rounded_rectangle([60, top, W - 60, top + height], radius=36, fill=(12, 20, 16, 210))
    for i, line in enumerate(lines):
        w = draw.textlength(line, font=font)
        draw.text(((W - w) / 2, top + pad + i * line_h), line, font=font, fill=(245, 238, 220, 255))
    return img


def _between(pieces) -> str:
    return "+".join(f"between(t,{a:.3f},{b:.3f})" for a, b in pieces)


def edit(source: str, out_path: str, settings: dict, handle: str, work_dir: str, info: dict = None, brand_video: dict = None,
         voice: list = None, library=None) -> dict:
    """Make the edited short at out_path. Returns a report of what was done."""
    brand_video = brand_video or {}
    info = info or media.probe(source)
    quiet = []
    if settings["jump_cuts"] and info["has_audio"]:
        quiet = media.silences(source, brand_video.get("silence_db", -35), brand_video.get("min_silence", 0.6))
    pieces, removed, trimmed = plan(info["duration"], quiet, settings)
    best = False
    if settings.get("highlights") and info["duration"] - settings["trim_start"] - settings["trim_end"] > settings["max_seconds"]:
        pieces, removed, trimmed, best = highlight_plan(info["duration"], media.motion(source), settings), 0.0, False, True
    os.makedirs(work_dir, exist_ok=True)
    band_png, hook_png = os.path.join(work_dir, "band.png"), os.path.join(work_dir, "hook.png")
    _band(handle).save(band_png)
    _hook(settings.get("hook", "")).save(hook_png)

    sel = _between(pieces)
    # one line of text per part: the parts of "best moments", or equal stretches of a normal edit
    total = sum(b - a for a, b in pieces)
    labels = settings.get("labels") or []
    spans, t = [], 0.0
    if labels and best:
        per = max(1, len(pieces) // len(labels)) if len(labels) < len(pieces) else 1
        for i, label in enumerate(labels[:len(pieces)]):
            group = pieces[i * per:(i + 1) * per] if i < len(labels) - 1 else pieces[i * per:]
            if not group:
                break
            a = sum(b - c for c, b in pieces[:i * per])
            spans.append((label, a, a + sum(b - c for c, b in group)))
    elif labels:
        each = total / len(labels)
        spans = [(label, i * each, (i + 1) * each) for i, label in enumerate(labels)]
    # where each part starts in the finished video (for the voiceover: line k is read when part k appears)
    starts, acc = [], 0.0
    for a, b in pieces:
        starts.append(acc)
        acc += b - a
    if voice and (not best or len(voice) > len(pieces)):   # not one line per part: spread the lines evenly instead
        each = total / max(len(voice), 1)
        starts = [i * each for i in range(len(voice))]
    label_pngs = []
    for i, (label, a, b) in enumerate(spans):
        lp = os.path.join(work_dir, f"label{i}.png")
        text_layer(label).save(lp)
        label_pngs.append((lp, max(a, HOOK_SECONDS if settings.get("hook") and i == 0 else a), b))
    look = ("," + LOOKS[settings["look"]]) if settings.get("look") in LOOKS else ""
    graph = [
        f"[0:v]fps={FPS},select='{sel}',setpts=N/{FPS}/TB,split[a][b]",
        f"[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=24:2{look}[bg]",
        f"[b]scale={W}:{H}:force_original_aspect_ratio=decrease{look}[fg]",
        "[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1[base]",
        "[base][1:v]overlay=0:0[branded]",
        f"[branded][2:v]overlay=0:0:enable='lt(t,{HOOK_SECONDS})'[hooked]",
    ]
    loud = brand_video.get("loudness", -14)
    args = [*media.input_args(source), "-protocol_whitelist", "file", "-i", band_png, "-protocol_whitelist", "file", "-i", hook_png]
    last, n_in = "[hooked]", 3
    for k, (lp, a, b) in enumerate(label_pngs):
        args += ["-protocol_whitelist", "file", "-i", lp]
        graph.append(f"{last}[{n_in}:v]overlay=0:0:enable='between(t,{a:.3f},{b:.3f})'[lb{k}]")
        last, n_in = f"[lb{k}]", n_in + 1
    graph.append(f"{last}format=yuv420p[vout]")
    music = settings.get("music", "none")
    spoken = [(v, starts[i]) for i, v in enumerate(voice or []) if v.get("path") and i < len(starts)]
    if info["has_audio"]:
        graph.append(f"[0:a]aselect='{sel}',asetpts=N/SR/TB,aresample=48000[own]")
        own = "[own]"
    else:  # platforms expect a sound track: start from silence
        args += ["-f", "lavfi", "-i", f"anullsrc=r=48000:cl=stereo:d={total:.3f}"]
        graph.append(f"[{n_in}:a]anull[own]")
        own, n_in = "[own]", n_in + 1
    track = music_shelf.bed(music, total, library)   # a built-in track (no licence needed) or one of the owner's own
    if track:
        args += track[0]
        graph.append(track[1].format(n=n_in) + (",volume=0.55" if music in music_shelf.BUILTIN else "") + "[bed]")
        graph.append(f"{own}volume=0.8[ownq];[ownq][bed]amix=inputs=2:normalize=0:duration=first[mix]")
        own, n_in = "[mix]", n_in + 1
    if spoken:   # Echo's lines, each where its part starts; the music and the clip's sound dip only while a line is spoken
        lines = []
        for k, (v, at) in enumerate(spoken):
            args += ["-protocol_whitelist", "file", "-i", v["path"]]
            ms = int(round((at + 0.25) * 1000))
            graph.append(f"[{n_in}:a]aresample=48000,pan=stereo|c0=c0|c1=c0,volume=1.8,adelay={ms}|{ms}[vo{k}]")
            lines.append(f"[vo{k}]")
            n_in += 1
        graph.append(f"{''.join(lines)}amix=inputs={len(lines)}:normalize=0:duration=longest,apad=whole_dur={total:.3f},"
                     f"asplit=2[vsc][vsay]")
        graph.append(f"{own}[vsc]sidechaincompress=threshold=0.015:ratio=8:attack=20:release=450[ducked]")
        graph.append("[ducked][vsay]amix=inputs=2:normalize=0:duration=first[voiced]")
        own = "[voiced]"
    graph.append(f"{own}loudnorm=I={loud}:TP=-1.5:LRA=11,aresample=48000[aout]")
    audio_map = ["-map", "[aout]"]
    args += [
        "-filter_complex", ";".join(graph), "-map", "[vout]", *audio_map,
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-profile:v", "high", "-r", str(FPS),
        "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2",
        "-t", f"{total:.3f}", "-movflags", "+faststart", "-y", out_path,
    ]
    proc = media.run(args)
    if proc.returncode != 0 or not os.path.exists(out_path):
        tail = proc.stderr.decode("utf-8", "replace").strip().splitlines()[-1:] or ["no output"]
        raise RuntimeError(f"ffmpeg could not make the edit ({tail[0][:160]})")
    return {
        "input_seconds": round(info["duration"], 2), "output_seconds": round(total, 2), "pieces": len(pieces),
        "removed_quiet_seconds": removed if settings["jump_cuts"] and not best else 0.0, "cut_to_limit": trimmed,
        "best_moments": best, "music": music, "labels": len(label_pngs), "look": settings.get("look", "none"),
        "voiceover_lines": len(spoken),
        "had_sound": info["has_audio"], "source_size": f"{info['width']}x{info['height']}",
    }
