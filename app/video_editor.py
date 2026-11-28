"""Splice: the video editing agent. Turns a raw clip into a vertical short that is ready for TikTok and YouTube Shorts:

  1. trims the start and end the owner asked for;
  2. jump cuts: removes the quiet stretches (dead air between sentences), keeping a little breath around each cut;
  3. keeps it under the brand's length limit;
  4. reframes it to 1080x1920 (9:16) with a blurred copy behind, so nothing is cropped away;
  5. evens out the sound to the loudness the platforms play at (-14 LUFS);
  6. adds the brand handle, and the hook line for the first three seconds.

Everything is plain ffmpeg, so the same clip and settings always give the same edit. Splice never invents footage, music or claims."""
import os

from PIL import Image, ImageDraw

from . import media
from .editor import _font

W, H = 1080, 1920
FPS = 30
HOOK_SECONDS = 3
BREATH = 0.15          # seconds kept on each side of a cut, so speech is not clipped
MIN_PIECE = 0.25       # pieces shorter than this are dropped
MAX_PIECES = 80

DEFAULTS = {"trim_start": 0.0, "trim_end": 0.0, "jump_cuts": True, "hook": "", "max_seconds": 60}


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
    if "max_seconds" in raw:
        try:
            out["max_seconds"] = int(min(max(int(raw["max_seconds"]), 5), int(video.get("hard_max_seconds", 180))))
        except (TypeError, ValueError):
            raise ValueError("The length limit must be a whole number of seconds.") from None
    return out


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


def edit(source: str, out_path: str, settings: dict, handle: str, work_dir: str, info: dict = None, brand_video: dict = None) -> dict:
    """Make the edited short at out_path. Returns a report of what was done."""
    brand_video = brand_video or {}
    info = info or media.probe(source)
    quiet = []
    if settings["jump_cuts"] and info["has_audio"]:
        quiet = media.silences(source, brand_video.get("silence_db", -35), brand_video.get("min_silence", 0.6))
    pieces, removed, trimmed = plan(info["duration"], quiet, settings)
    os.makedirs(work_dir, exist_ok=True)
    band_png, hook_png = os.path.join(work_dir, "band.png"), os.path.join(work_dir, "hook.png")
    _band(handle).save(band_png)
    _hook(settings.get("hook", "")).save(hook_png)

    sel = _between(pieces)
    graph = [
        f"[0:v]fps={FPS},select='{sel}',setpts=N/{FPS}/TB,split[a][b]",
        f"[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=24:2[bg]",
        f"[b]scale={W}:{H}:force_original_aspect_ratio=decrease[fg]",
        "[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1[base]",
        "[base][1:v]overlay=0:0[branded]",
        f"[branded][2:v]overlay=0:0:enable='lt(t,{HOOK_SECONDS})',format=yuv420p[vout]",
    ]
    loud = brand_video.get("loudness", -14)
    args = [*media.input_args(source), "-protocol_whitelist", "file", "-i", band_png, "-protocol_whitelist", "file", "-i", hook_png]
    if info["has_audio"]:
        graph.append(f"[0:a]aselect='{sel}',asetpts=N/SR/TB,loudnorm=I={loud}:TP=-1.5:LRA=11,aresample=48000[aout]")
        audio_map = ["-map", "[aout]"]
    else:  # platforms expect a sound track: add silence
        args += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
        audio_map = ["-map", "3:a", "-shortest"]
    total = sum(b - a for a, b in pieces)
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
        "removed_quiet_seconds": removed if settings["jump_cuts"] else 0.0, "cut_to_limit": trimmed,
        "had_sound": info["has_audio"], "source_size": f"{info['width']}x{info['height']}",
    }
