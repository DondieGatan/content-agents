"""Proof: the agent that checks (and revises) Splice's edit. Plain measurements, no AI, so the same video always gets the same verdict.

It measures the finished file, not what Splice says it did: size and shape, length against each chosen platform's limit, sound level,
black frames at the start, how much was cut away and how choppy the cuts are. A problem it knows how to fix comes back as new edit
settings, and the pipeline sends the clip back to Splice (at most twice). Anything else waits for the owner."""
import os

from . import media

PLATFORM_LIMITS = {          # seconds: what each platform accepts for a short, per its own rules
    "tiktok": 600,           # the API also reports the creator's own limit when posting
    "youtube": 180,          # YouTube Shorts: up to three minutes, vertical
}
MAX_FILE_BYTES = 256 * 1024 * 1024


def issue(code, message, blocking=True, fix=None):
    return {"code": code, "message": message, "blocking": blocking, "fix": fix}


def check(path: str, report: dict, settings: dict, platforms: list, brand: dict) -> tuple:
    """(issues, measured). An issue is {code, message, blocking, fix}; fix is a dict of edit settings or None."""
    video = brand.get("video", {})
    issues = []
    if not os.path.exists(path):
        return [issue("missing", "There is no edited video.")], {}
    info = media.probe(path)
    lufs = media.loudness(path)
    if lufs is not None and lufs <= -60:  # digital silence measures about -70 LUFS: that is "no sound", not "too quiet"
        lufs = None
    black = media.black_spans(path)
    measured = {"seconds": info["duration"], "size": f"{info['width']}x{info['height']}", "lufs": lufs,
                "megabytes": round(os.path.getsize(path) / 1e6, 1), "black_seconds": round(sum(b - a for a, b in black), 2)}

    if (info["width"], info["height"]) != (1080, 1920):
        issues.append(issue("shape", f"The video is {measured['size']}, not 1080x1920 (9:16)."))
    if info["vcodec"] != "h264" or not info["has_audio"]:
        issues.append(issue("format", "The video must be H.264 with a sound track."))
    if measured["megabytes"] * 1e6 > MAX_FILE_BYTES:
        issues.append(issue("file_size", "The file is too large to upload."))

    min_s = video.get("min_seconds", 3)
    if info["duration"] < min_s:
        fix = {"jump_cuts": False} if settings.get("jump_cuts") else None
        issues.append(issue("too_short", f"The edit is only {info['duration']:.1f} s long (at least {min_s} s).", fix=fix))
    for p in platforms:
        limit = min(PLATFORM_LIMITS.get(p, 600), settings.get("max_seconds", 60) + 1)
        if info["duration"] > limit:
            issues.append(issue("too_long", f"{info['duration']:.0f} s is over the {limit} s limit for {p}.", fix={"max_seconds": limit - 1}))

    if black and black[0][0] < 0.5 and black[0][1] - black[0][0] >= 0.5:
        issues.append(issue("black_start", f"It opens on {black[0][1]:.1f} s of black: the first seconds decide if people stay.",
                            fix={"trim_start": round(settings.get("trim_start", 0) + black[0][1], 2)}))
    if info["duration"] and measured["black_seconds"] > info["duration"] * 0.5:
        issues.append(issue("mostly_black", "More than half of the video is black."))

    removed = report.get("removed_quiet_seconds", 0) or 0
    if settings.get("jump_cuts") and report.get("input_seconds") and removed > report["input_seconds"] * 0.6:
        issues.append(issue("cut_too_much", f"The jump cuts removed {removed:.0f} s, most of the clip: probably music or quiet talk.",
                            fix={"jump_cuts": False}))
    if settings.get("jump_cuts") and info["duration"] and report.get("pieces", 1) / info["duration"] > 1.2:
        issues.append(issue("choppy", f"{report['pieces']} cuts in {info['duration']:.0f} s is too choppy to watch.", fix={"jump_cuts": False}))

    target = video.get("loudness", -14)
    if lufs is None:
        issues.append(issue("silent", "There is no sound at all. Fine for some posts, but check it is meant to be silent.", blocking=False))
    elif abs(lufs - target) > 3:
        issues.append(issue("loudness", f"The sound is at {lufs:.0f} LUFS, far from {target} LUFS.", blocking=False))
    return issues, measured


def next_settings(settings: dict, issues: list):
    """The settings for another try, or None when nothing blocking can be fixed by Splice."""
    blocking = [i for i in issues if i["blocking"]]
    if not blocking or any(i["fix"] is None for i in blocking):
        return None
    out = dict(settings)
    for i in blocking:
        out.update(i["fix"])
    return out if out != settings else None
