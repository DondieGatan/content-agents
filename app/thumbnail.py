"""Frame: the thumbnail agent. Looks at a dozen moments of the finished video, scores each still (sharp, good contrast, not too dark or
washed out) and picks the best. From it Frame makes:

  * the YouTube thumbnail: 1280x720, the still beside the title in large letters (custom thumbnails need a verified YouTube channel);
  * the TikTok cover: TikTok takes a moment of the video itself, so the cover is the chosen time stamp plus a preview image.

The owner can pick another moment; Frame never adds words that are not the post's own title."""
import os

from PIL import Image, ImageDraw, ImageFilter, ImageOps, ImageStat

from . import media
from .editor import _font

SAMPLES = 12
YT = (1280, 720)


def score(img: Image.Image) -> float:
    gray = img.convert("L").resize((270, 480))
    stat = ImageStat.Stat(gray)
    brightness, contrast = stat.mean[0], stat.stddev[0]
    sharpness = ImageStat.Stat(gray.filter(ImageFilter.FIND_EDGES)).mean[0]
    return round(sharpness * 2 + contrast * 0.5 - abs(brightness - 125) * 0.4, 2)


def moments(duration: float, skip: float = 3.2) -> list:
    """Evenly spread times to look at, after the hook text has gone when the video is long enough."""
    start = min(skip, duration * 0.3)
    end = max(duration - 0.2, start + 0.1)
    if SAMPLES == 1:
        return [start]
    return [round(start + (end - start) * i / (SAMPLES - 1), 2) for i in range(SAMPLES)]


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


def _fit(draw, title, width):
    """The largest letters that show the whole title: 3 lines, or 4 once the letters are small. Returns (size, lines)."""
    for size in range(78, 35, -2):
        font = _font(size)
        lines = _wrap(draw, title, font, width)
        if len(lines) <= (3 if size > 60 else 4) and all(draw.textlength(line, font=font) <= width for line in lines):
            break
    return size, lines[:4]


def youtube_thumbnail(still: Image.Image, title: str, handle: str) -> Image.Image:
    w, h = YT
    bg = ImageOps.fit(still, (w, h), method=Image.LANCZOS).filter(ImageFilter.GaussianBlur(22))
    bg = Image.blend(bg, Image.new("RGB", (w, h), (12, 20, 16)), 0.45)
    shot = ImageOps.fit(still, (int(h * 9 / 16), h), method=Image.LANCZOS)
    bg.paste(shot, (w - shot.width - 40, 0))
    draw = ImageDraw.Draw(bg)
    size, lines = _fit(draw, title, w - shot.width - 140)
    font, step = _font(size), round(size * 96 / 78)
    y = (h - len(lines) * step) // 2 - 20
    for i, line in enumerate(lines):
        draw.text((62, y + i * step + 4), line, font=font, fill=(0, 0, 0))          # shadow, so it reads on any still
        draw.text((58, y + i * step), line, font=font, fill=(245, 238, 220))
    draw.rectangle([58, y - 28, 220, y - 18], fill=(123, 198, 126))
    small = _font(34)
    draw.text((58, h - 80), handle, font=small, fill=(200, 220, 205))
    return bg


def make(video_path: str, out_dir: str, post_id: int, title: str, handle: str, duration: float, at: float = None) -> dict:
    """Pick the moment (or use `at`), write <id>_thumb.jpg (YouTube) and <id>_cover.jpg (TikTok preview). Returns {at, score, looked_at}."""
    work = os.path.join(out_dir, f"{int(post_id)}_frames")
    os.makedirs(work, exist_ok=True)
    times = [min(max(float(at), 0.0), max(duration - 0.1, 0.0))] if at is not None else moments(duration)
    best = None
    for i, t in enumerate(times):
        path = os.path.join(work, f"{i}.jpg")
        if not media.grab_frame(video_path, t, path, width=1080):
            continue
        with Image.open(path) as img:
            img = img.convert("RGB")
            s = score(img)
            if best is None or s > best[1]:
                best = (t, s, img.copy())
    for name in os.listdir(work):
        os.remove(os.path.join(work, name))
    os.rmdir(work)
    if best is None:
        raise RuntimeError("Could not read any frame of the video.")
    t, s, still = best
    youtube_thumbnail(still, title, handle).save(os.path.join(out_dir, f"{int(post_id)}_thumb.jpg"), "JPEG", quality=88, optimize=True)
    still.save(os.path.join(out_dir, f"{int(post_id)}_cover.jpg"), "JPEG", quality=85, optimize=True)
    return {"at": round(t, 2), "score": s, "looked_at": len(times)}
