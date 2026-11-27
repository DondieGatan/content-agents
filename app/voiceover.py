"""Echo: the voiceover agent. Reads the owner's narration aloud, one scene at a time, so every scene's length and every subtitle's
timing come from the real audio. Two engines:

  * kokoro (default when its model files are present): the open Kokoro voice model running on this computer. Free, no daily limit,
    nothing sent anywhere, Apache-2.0 licensed (fine for monetised videos). Files: data/models/kokoro/kokoro-v1.0.onnx + voices-v1.0.bin;
  * gemini: Google's Gemini voices through GEMINI_API_KEY (the free tier allows about 10 requests a day per model).

  * one request per scene (a paragraph), so a long story is never one fragile request, and a busy moment (HTTP 429) is waited out;
  * the audio comes back as 24 kHz 16-bit mono PCM and is kept as a WAV file per scene;
  * subtitles: the scene's text is split into sentences and each sentence is shown for its share of the scene's audio (by length),
    which follows natural speech closely without needing word timings.

Echo reads only what the owner wrote: the words are never rewritten. A short style hint (for example "like an excited storyteller")
shapes the delivery and is not spoken."""
import base64
import os
import re
import time
import wave

import requests

MODELS = ("gemini-2.5-flash-preview-tts", "gemini-2.5-pro-preview-tts")
RATE = 24000
VOICES = ("Puck", "Fenrir", "Kore", "Charon", "Aoede", "Leda", "Orus", "Zephyr")
MAX_SCENE_CHARS = 700
SENTENCE = re.compile(r"[^.!?]+[.!?]+[\"')\]]*|[^.!?]+$")


class VoiceError(RuntimeError):
    pass


MAX_SUBTITLE = 70  # characters on screen at once: a long sentence is shown in pieces, split at its commas


def _pieces(sentence: str) -> list:
    if len(sentence) <= MAX_SUBTITLE:
        return [sentence]
    out, cur = [], ""
    for part in re.split(r"(?<=,)\s+", sentence):
        if cur and len(cur) + 1 + len(part) > MAX_SUBTITLE:
            out.append(cur)
            cur = part
        else:
            cur = f"{cur} {part}".strip()
    if cur:
        out.append(cur)
    return out


def sentences(text: str) -> list:
    parts = [" ".join(s.split()) for s in SENTENCE.findall(" ".join(str(text or "").split()))]
    return [piece for p in parts if p for piece in _pieces(p)]


def subtitle_times(text: str, seconds: float, lead: float = 0.0) -> list:
    """[(sentence, start, end)] across `seconds`, each sentence's share proportional to its length."""
    parts = sentences(text)
    if not parts:
        return []
    total = sum(len(p) for p in parts)
    out, t = [], lead
    for p in parts:
        d = seconds * len(p) / total
        out.append((p, round(t, 3), round(t + d, 3)))
        t += d
    return out


def _daily_limit(r) -> bool:
    """True when a 429 is the per-day quota (not a short burst limit)."""
    try:
        details = r.json().get("error", {}).get("details", [])
    except (ValueError, AttributeError):
        return False
    return any("PerDay" in str(v.get("quotaId", "")) for d in details for v in d.get("violations", []))


def wav_seconds(path: str) -> float:
    with wave.open(path, "rb") as w:
        return round(w.getnframes() / w.getframerate(), 3)


def write_wav(pcm: bytes, path: str) -> float:
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm)
    return round(len(pcm) / 2 / RATE, 3)


KOKORO_FILES = ("kokoro-v1.0.onnx", "voices-v1.0.bin")


def kokoro_ready(folder: str) -> bool:
    return bool(folder) and all(os.path.exists(os.path.join(folder, f)) for f in KOKORO_FILES)


class Echo:
    def __init__(self, api_key: str = "", voice: str = "Puck", style: str = "Read this like an excited storyteller talking to friends",
                 generate=None, sleep=time.sleep, http=requests, engine: str = "gemini", kokoro_dir: str = "", speed: float = 1.0):
        self.engine = engine if engine in ("gemini", "kokoro") else "gemini"
        self.kokoro_dir, self.speed = kokoro_dir, min(max(float(speed), 0.7), 1.4)
        if self.engine == "gemini":
            voice = voice if voice in VOICES else "Puck"
        self.api_key, self.voice, self.style = api_key, voice, style
        self._generate, self.sleep, self.http = generate, sleep, http   # generate: (text) -> PCM bytes, for tests
        self._kokoro = None

    @property
    def available(self):
        if self._generate:
            return True
        return kokoro_ready(self.kokoro_dir) if self.engine == "kokoro" else bool(self.api_key)

    def _local(self, text: str) -> bytes:
        """Kokoro on this computer: 24 kHz float samples -> 16-bit PCM."""
        import numpy as np
        if self._kokoro is None:
            from kokoro_onnx import Kokoro
            self._kokoro = Kokoro(*(os.path.join(self.kokoro_dir, f) for f in KOKORO_FILES))
            if self.voice not in self._kokoro.get_voices():
                raise VoiceError(f"There is no Kokoro voice called {self.voice}.")
        samples, rate = self._kokoro.create(text, voice=self.voice, speed=self.speed, lang="en-gb" if self.voice.startswith("b") else "en-us")
        if rate != RATE:
            raise VoiceError("Unexpected sample rate from the voice model.")
        return (np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes()

    def _call(self, text: str) -> bytes:
        body = {"contents": [{"parts": [{"text": f"{self.style}: {text}"}]}],
                "generationConfig": {"responseModalities": ["AUDIO"],
                                     "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": self.voice}}}}}
        last = "no answer"
        for model in MODELS:
            for attempt in range(4):
                try:
                    r = self.http.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                                       json=body, headers={"x-goog-api-key": self.api_key}, timeout=120)
                except requests.RequestException as exc:
                    last = type(exc).__name__
                    self.sleep(5)
                    continue
                if r.status_code == 429 and _daily_limit(r):  # the day's free quota is used up: waiting minutes will not help
                    raise VoiceError("The voice service's daily limit is used up for this key. It resets within a day, "
                                     "or turn on billing for the Google project. Scenes already recorded are kept.")
                if r.status_code == 429 or r.status_code >= 500:  # busy: wait and try again
                    last = f"HTTP {r.status_code}"
                    self.sleep(20 * (attempt + 1))
                    continue
                if r.status_code != 200:
                    last = f"HTTP {r.status_code}"
                    break
                try:
                    data = r.json()["candidates"][0]["content"]["parts"][0]["inlineData"]["data"]
                    return base64.b64decode(data)
                except (KeyError, IndexError, ValueError):
                    last = "no audio in the answer"
                    break
        raise VoiceError(f"The voice could not be made ({last}).")

    def speak(self, scenes: list, out_dir: str, progress=None) -> list:
        """One WAV per scene in out_dir. Returns [{"path", "seconds", "subtitles"}]."""
        if not self.available:
            raise VoiceError("A voiceover needs the Kokoro voice files in data/models/kokoro, or GEMINI_API_KEY.")
        os.makedirs(out_dir, exist_ok=True)
        out = []
        for i, text in enumerate(scenes):
            text = " ".join(str(text or "").split())[:MAX_SCENE_CHARS]
            if not text:
                out.append({"path": None, "seconds": 0.0, "subtitles": []})
                continue
            path = os.path.join(out_dir, f"voice{i}.wav")
            if os.path.exists(path) and os.path.getsize(path) > 44:  # recorded on an earlier try: keep it, do not pay twice
                seconds = wav_seconds(path)
            else:
                pcm = self._generate(text) if self._generate else self._local(text) if self.engine == "kokoro" else self._call(text)
                if not pcm:
                    raise VoiceError(f"Scene {i + 1} came back without sound.")
                seconds = write_wav(pcm, path)
            out.append({"path": path, "seconds": seconds, "subtitles": subtitle_times(text, seconds)})
            if progress:
                progress(i + 1, len(scenes))
        return out
