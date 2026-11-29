"""The video toolbox the video agents share: one place that runs ffmpeg, reads what is inside a video and measures it.

Safety, because an uploaded video is untrusted input:
  * the container is recognised from its first bytes (MP4/MOV or WebM/MKV only) and ffmpeg is TOLD that format with -f, so a file can
    never make ffmpeg pick a playlist or concat reader that would open other files or the network;
  * only the "file" protocol is allowed, every run has a time limit, and the file name the user sent is never used."""
import os
import re
import subprocess

TIMEOUT = 600
MAX_VIDEO_BYTES = 200 * 1024 * 1024
MAX_SECONDS = 10 * 60
MAX_SIDE = 4096


class BadVideo(ValueError):
    pass


def ffmpeg_exe() -> str:
    path = os.environ.get("FFMPEG_PATH", "")
    if path:
        return path
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as exc:  # pragma: no cover - depends on the machine
        raise RuntimeError("ffmpeg was not found: pip install imageio-ffmpeg, or set FFMPEG_PATH") from exc


def sniff(data: bytes) -> str:
    """'mp4' for MP4/MOV, 'webm' for WebM/Matroska, or raise BadVideo. Decided by the bytes, never by the name."""
    if len(data) < 16:
        raise BadVideo("That file is too small to be a video.")
    if data[4:8] == b"ftyp":
        return "mp4"
    if data[:4] == b"\x1a\x45\xdf\xa3":
        return "webm"
    raise BadVideo("Only MP4, MOV or WebM videos are accepted.")


FORMAT_FLAG = {"mp4": "mov", "webm": "matroska"}


def input_args(path: str) -> list:
    """The flags that go before every -i of an uploaded file."""
    ext = os.path.splitext(path)[1].lstrip(".").lower()
    fmt = FORMAT_FLAG.get(ext)
    if fmt is None:
        raise BadVideo("Unknown video container.")
    return ["-protocol_whitelist", "file", "-f", fmt, "-i", path]


def run(args: list, timeout: int = TIMEOUT) -> subprocess.CompletedProcess:
    cmd = [ffmpeg_exe(), "-hide_banner", "-nostdin", *args]
    try:
        return subprocess.run(cmd, capture_output=True, timeout=timeout, check=False,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"ffmpeg took longer than {timeout} s") from exc


def _err(proc) -> str:
    return proc.stderr.decode("utf-8", "replace")


DURATION = re.compile(r"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)")
VIDEO = re.compile(r"Stream #\d+:\d+.*?: Video: (\w+).*?, (\d{2,5})x(\d{2,5})")
FPS = re.compile(r"(\d+(?:\.\d+)?) fps")


def probe(path: str) -> dict:
    """What is inside a video: duration (s), width, height, video codec, whether it has sound, frame rate. Raises BadVideo."""
    proc = run([*input_args(path)], timeout=60)  # no output file: ffmpeg prints the stream list and exits
    text = _err(proc)
    d, v = DURATION.search(text), VIDEO.search(text)
    if not d or not v:
        raise BadVideo("That file is not a readable video.")
    duration = int(d.group(1)) * 3600 + int(d.group(2)) * 60 + float(d.group(3))
    line = next((ln for ln in text.splitlines() if ": Video: " in ln), "")
    fps = FPS.search(line)
    return {
        "duration": round(duration, 3), "width": int(v.group(2)), "height": int(v.group(3)), "vcodec": v.group(1),
        "has_audio": ": Audio: " in text, "fps": float(fps.group(1)) if fps else 30.0,
    }


def check_upload(path: str) -> dict:
    info = probe(path)
    if info["duration"] < 1:
        raise BadVideo("The video is shorter than a second.")
    if info["duration"] > MAX_SECONDS:
        raise BadVideo("The video is longer than 10 minutes.")
    if max(info["width"], info["height"]) > MAX_SIDE:
        raise BadVideo("The video is larger than 4K.")
    return info


SIL_START = re.compile(r"silence_start: (-?\d+(?:\.\d+)?)")
SIL_END = re.compile(r"silence_end: (\d+(?:\.\d+)?)")


def silences(path: str, noise_db: float = -35, min_len: float = 0.6) -> list:
    """The quiet stretches as [(start, end)], from ffmpeg's silencedetect."""
    proc = run([*input_args(path), "-vn", "-af", f"silencedetect=noise={noise_db}dB:d={min_len}", "-f", "null", "-"])
    text, out, start = _err(proc), [], None
    for line in text.splitlines():
        s, e = SIL_START.search(line), SIL_END.search(line)
        if s:
            start = max(0.0, float(s.group(1)))
        elif e and start is not None:
            out.append((start, float(e.group(1))))
            start = None
    if start is not None:  # quiet until the very end
        out.append((start, float("inf")))
    return out


LUFS = re.compile(r"I:\s+(-?\d+(?:\.\d+)?) LUFS")


def loudness(path: str):
    """Integrated loudness in LUFS (what the platforms normalise to), or None when there is no sound."""
    proc = run(["-protocol_whitelist", "file", "-i", path, "-vn", "-af", "ebur128", "-f", "null", "-"])
    found = LUFS.findall(_err(proc))
    return float(found[-1]) if found else None


BLACK = re.compile(r"black_start:(\d+(?:\.\d+)?) black_end:(\d+(?:\.\d+)?)")


def black_spans(path: str) -> list:
    proc = run(["-protocol_whitelist", "file", "-i", path, "-an", "-vf", "blackdetect=d=0.3:pix_th=0.10", "-f", "null", "-"])
    return [(float(a), float(b)) for a, b in BLACK.findall(_err(proc))]


def grab_frame(path: str, at: float, out_path: str, width: int = 540) -> bool:
    """Save one frame at `at` seconds as a JPEG (scaled to `width`). Our own output files only, so no format flag is needed."""
    proc = run(["-protocol_whitelist", "file", "-ss", f"{max(0.0, at):.3f}", "-i", path, "-frames:v", "1",
                "-vf", f"scale={width}:-2", "-q:v", "3", "-y", out_path], timeout=60)
    return proc.returncode == 0 and os.path.exists(out_path) and os.path.getsize(out_path) > 0


def motion(path: str, fps: int = 2) -> list:
    """How much the picture changes at each sample (fps per second), from tiny grey frames: a cheap way to find the busy moments
    (whisking, pouring) in a long clip. Returns one number per sample; the first is 0."""
    w, h = 32, 56
    proc = run([*input_args(path), "-vf", f"fps={fps},scale={w}:{h},format=gray", "-f", "rawvideo", "-"])
    data = proc.stdout or b""
    size = w * h
    frames = [data[i:i + size] for i in range(0, len(data) - size + 1, size)]
    out, prev = [], None
    for f in frames:
        out.append(0.0 if prev is None else sum(abs(a - b) for a, b in zip(f[::3], prev[::3])) / (size / 3))
        prev = f
    return out
