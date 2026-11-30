"""The Ear: Proof listens to every finished video. Speech to text (the open Whisper model, run on this computer by faster-whisper:
free, no limit, nothing sent anywhere) turns the video's sound back into words, so the team can check:

  * that the voice really says the script (a word-match score; a low one becomes a note for the owner);
  * and it gives timed subtitles (an .srt file) that go up to YouTube with the video, which helps people and search.

Files: the model downloads once into data/models/whisper (the "base" model is about 140 MB). ffmpeg decodes the sound, so the
uploaded file is never opened by anything else."""
import os
import re

from . import media

MODEL = "base"
MIN_MATCH = 0.7          # under this, the voice probably does not say the script: a note for the owner


def words(text):
    return re.findall(r"[a-z0-9']+", str(text or "").lower().replace("’", "'"))


def match(expected, heard) -> float:
    """How much of the script was heard: 1 - word error rate (0..1), by edit distance over words."""
    a, b = words(expected), words(heard)
    if not a:
        return 1.0
    prev = list(range(len(b) + 1))
    for i, wa in enumerate(a, 1):
        cur = [i]
        for j, wb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (wa != wb)))
        prev = cur
    return round(max(0.0, 1 - prev[-1] / len(a)), 3)


def _ts(t):
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def srt(segments) -> str:
    out = []
    for k, (a, b, text) in enumerate([s for s in segments if str(s[2]).strip()], 1):
        out.append(f"{k}\n{_ts(a)} --> {_ts(max(b, a + 0.3))}\n{str(text).strip()}\n")
    return "\n".join(out)


class Transcriber:
    def __init__(self, model_dir, model=MODEL, transcribe=None):
        self.model_dir, self.model_name, self._fake = model_dir, model, transcribe   # transcribe: (path) -> dict, for tests
        self._model = None

    @property
    def available(self):
        if self._fake:
            return True
        try:
            import faster_whisper  # noqa: F401
            return True
        except ImportError:
            return False

    def transcribe(self, path) -> dict:
        """{"language", "text", "segments": [(start, end, text)]} for the sound of a video (our own output file)."""
        if self._fake:
            return self._fake(path)
        import numpy as np
        from faster_whisper import WhisperModel
        proc = media.run(["-protocol_whitelist", "file", "-i", path, "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], timeout=300)
        audio = np.frombuffer(proc.stdout or b"", dtype=np.float32)
        if not len(audio):
            return {"language": "", "text": "", "segments": []}
        if self._model is None:
            os.makedirs(self.model_dir, exist_ok=True)
            self._model = WhisperModel(self.model_name, device="cpu", compute_type="int8", download_root=self.model_dir)
        segs, info = self._model.transcribe(audio, vad_filter=True)
        segments = [(round(s.start, 2), round(s.end, 2), s.text.strip()) for s in segs]
        return {"language": info.language, "text": " ".join(t for _, _, t in segments), "segments": segments}
