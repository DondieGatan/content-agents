"""Echo: the voiceover agent. Reads the owner's narration aloud, one scene at a time, so every scene's length and every subtitle's
timing come from the real audio. Two engines:

  * kokoro (default when its model files are present): the open Kokoro voice model running on this computer. Free, no daily limit,
    nothing sent anywhere, Apache-2.0 licensed (fine for monetised videos). Files: data/models/kokoro/kokoro-v1.0.onnx + voices-v1.0.bin;
  * cloud: Deepgram Aura 2 voices through Cloudflare Workers AI (the Cloudflare keys already saved for pictures; a few thousand
    characters a day are free). Far more natural than Kokoro for stories, and not limited to ten requests a day like Gemini;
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
CLOUD_MODEL = "@cf/deepgram/aura-2-en"
CLOUD_VOICES = ("cordelia", "amalthea", "thalia", "delia", "aurora", "luna", "phoebe", "callista", "andromeda", "harmonia", "helena", "iris",
                "apollo", "arcas", "atlas", "draco", "hermes", "orion", "orpheus", "pluto")
VOICES = ("Puck", "Fenrir", "Kore", "Charon", "Aoede", "Leda", "Orus", "Zephyr")
MAX_SCENE_CHARS = 700
SENTENCE = re.compile(r"[^.!?…]+[.!?…]+[\"')\]»”]*|[^.!?…]+$")

# The free local voices, by language. Kokoro names its voices <language letter><f|m>_<name>; the letter also picks how the words
# are pronounced. Japanese, Mandarin and Hindi voices exist in the model too, but need extra pronunciation packages (and Hindi
# subtitles need text shaping), so they are left out until those are installed.
LANGUAGES = {
    "a": {"code": "en-us", "label": "English (US)", "english": "American English",
          "sample": "Hey! This is how I sound when I tell your story. Ready when you are."},
    "b": {"code": "en-gb", "label": "English (UK)", "english": "British English",
          "sample": "Hello there! This is how I sound when I tell your story. Shall we begin?"},
    "e": {"code": "es", "label": "Español (Spanish)", "english": "Spanish",
          "sample": "¡Hola! Así suena mi voz cuando cuento tu historia. ¿Empezamos?"},
    "f": {"code": "fr-fr", "label": "Français (French)", "english": "French",
          "sample": "Salut ! Voici ma voix quand je raconte ton histoire. On commence ?"},
    "i": {"code": "it", "label": "Italiano (Italian)", "english": "Italian",
          "sample": "Ciao! Ecco come suona la mia voce quando racconto la tua storia. Iniziamo?"},
    "p": {"code": "pt-br", "label": "Português (Brazil)", "english": "Brazilian Portuguese",
          "sample": "Oi! É assim que a minha voz soa contando a sua história. Vamos começar?"},
}
KOKORO_VOICES = {
    "a": ["am_adam", "am_michael", "am_eric", "am_fenrir", "am_liam", "am_onyx", "am_puck", "am_echo", "am_santa",
          "af_heart", "af_bella", "af_nicole", "af_sarah", "af_sky", "af_nova", "af_alloy", "af_aoede", "af_jessica", "af_kore", "af_river"],
    "b": ["bm_george", "bm_daniel", "bm_lewis", "bm_fable", "bf_emma", "bf_isabella", "bf_alice", "bf_lily"],
    "e": ["em_alex", "em_santa", "ef_dora"],
    "f": ["ff_siwis"],
    "i": ["im_nicola", "if_sara"],
    "p": ["pm_alex", "pm_santa", "pf_dora"],
}
DEFAULT_VOICE = {"a": "am_adam", "b": "bm_george", "e": "em_alex", "f": "ff_siwis", "i": "im_nicola", "p": "pm_alex"}
# Tone: Kokoro has no "sound happy" switch, so a tone is a reading speed (the voice itself carries the character).
TONES = {"calm": {"label": "Calm", "speed": 0.88}, "normal": {"label": "Normal", "speed": 1.0},
         "excited": {"label": "Excited", "speed": 1.15}, "fast": {"label": "Fast storytime", "speed": 1.3}}


def voice_name(voice_id: str) -> str:
    return voice_id.split("_", 1)[1].capitalize()


def voice_catalog(engine: str) -> list:
    """The languages and voices the owner can pick from, for the form."""
    if engine != "kokoro":   # Gemini voices read whatever language the text is written in
        return [{"code": "auto", "label": "Any language (read as written)", "english": "", "default": "Puck",
                 "voices": [{"id": v, "name": v, "gender": ""} for v in VOICES]}]
    return [{"code": LANGUAGES[k]["code"], "label": LANGUAGES[k]["label"], "english": LANGUAGES[k]["english"], "default": DEFAULT_VOICE[k],
             "voices": [{"id": v, "name": voice_name(v), "gender": "male" if v[1] == "m" else "female"} for v in KOKORO_VOICES[k]]}
            for k in LANGUAGES]


def tone_speed(tone: str) -> float:
    return TONES.get(tone, TONES["normal"])["speed"]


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
                 generate=None, sleep=time.sleep, http=requests, engine: str = "gemini", kokoro_dir: str = "", speed: float = 1.0, cloud=None):
        self.engine = engine if engine in ("gemini", "kokoro", "cloud") else "gemini"
        self._cloud_keys = cloud          # () -> (Cloudflare account ID, token), asked at every use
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
        if self.engine == "cloud":
            keys = self._cloud_keys() if self._cloud_keys else None
            return bool(keys and keys[0] and keys[1])
        return kokoro_ready(self.kokoro_dir) if self.engine == "kokoro" else bool(self.api_key)

    def check_voice(self, voice: str) -> str:
        """The voice id if this engine has it, else a ValueError the owner can read."""
        voice = str(voice or "").strip()
        known = CLOUD_VOICES if self.engine == "cloud" else VOICES if self.engine == "gemini" else [v for vs in KOKORO_VOICES.values() for v in vs]
        if voice not in known:
            raise ValueError("Pick one of the listed voices.")
        return voice

    def _local(self, text: str, voice: str = "", speed: float = 0.0) -> bytes:
        """Kokoro on this computer: 24 kHz float samples -> 16-bit PCM."""
        import numpy as np
        voice = voice or self.voice
        if self._kokoro is None:
            from kokoro_onnx import Kokoro
            self._kokoro = Kokoro(*(os.path.join(self.kokoro_dir, f) for f in KOKORO_FILES))
        if voice not in self._kokoro.get_voices():
            raise VoiceError(f"There is no Kokoro voice called {voice}.")
        lang = LANGUAGES.get(voice[0], LANGUAGES["a"])["code"]
        speed = min(max(float(speed or self.speed), 0.7), 1.4)
        samples, rate = self._kokoro.create(text, voice=voice, speed=speed, lang=lang)
        if rate != RATE:
            raise VoiceError("Unexpected sample rate from the voice model.")
        return (np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes()

    def _cloud(self, text: str, voice: str = "") -> bytes:
        """One scene read by an Aura 2 voice on Cloudflare: MP3 -> 24 kHz 16-bit mono PCM."""
        from . import media
        account, token = self._cloud_keys()
        voice = voice if voice in CLOUD_VOICES else (self.voice if self.voice in CLOUD_VOICES else CLOUD_VOICES[0])
        last = "no answer"
        for attempt in range(3):
            try:
                r = self.http.post(f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{CLOUD_MODEL}",
                                   headers={"Authorization": f"Bearer {token}"}, json={"text": text, "speaker": voice}, timeout=120)
            except requests.RequestException as exc:
                last = type(exc).__name__
                self.sleep(4)
                continue
            if r.status_code == 200 and r.content[:1] not in (b"{", b""):
                path = os.path.join(os.environ.get("TEMP", "."), f"echo_cloud_{os.getpid()}.mp3")
                with open(path, "wb") as f:
                    f.write(r.content)
                try:
                    pcm = media.run(["-i", path, "-f", "s16le", "-ac", "1", "-ar", str(RATE), "-"], timeout=120).stdout
                finally:
                    try:
                        os.remove(path)
                    except OSError:
                        pass
                if pcm:
                    return pcm
                last = "unreadable audio"
                break
            last = f"HTTP {r.status_code}"
            if r.status_code in (401, 403):
                break
            if r.status_code == 429 or "limit" in r.text[:300].lower():
                raise VoiceError("The free Cloudflare allowance for today is used up (it resets every day). Scenes already recorded are kept.")
            self.sleep(5 * (attempt + 1))
        raise VoiceError(f"The voice could not be made ({last}).")

    def _call(self, text: str, voice: str = "") -> bytes:
        body = {"contents": [{"parts": [{"text": f"{self.style}: {text}"}]}],
                "generationConfig": {"responseModalities": ["AUDIO"],
                                     "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice or self.voice}}}}}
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

    def _make(self, text: str, voice: str = "", speed: float = 0.0) -> bytes:
        if self._generate:
            return self._generate(text)
        if self.engine == "cloud":
            return self._cloud(text, voice)
        return self._local(text, voice, speed) if self.engine == "kokoro" else self._call(text, voice)

    def sample(self, voice: str, tone: str, cache_dir: str) -> str:
        """A short "this is how I sound" clip for the voice picker, made once and kept."""
        if not self.available:
            raise VoiceError("Voice previews need the Kokoro voice files in data/models/kokoro, or GEMINI_API_KEY.")
        voice = self.check_voice(voice)
        tone = tone if tone in TONES else "normal"
        os.makedirs(cache_dir, exist_ok=True)
        path = os.path.join(cache_dir, f"{self.engine}_{voice}_{tone}.wav")
        if not (os.path.exists(path) and os.path.getsize(path) > 44):
            text = LANGUAGES.get(voice[0], LANGUAGES["a"])["sample"] if self.engine == "kokoro" else LANGUAGES["a"]["sample"]
            pcm = self._make(text, voice, tone_speed(tone))
            if not pcm:
                raise VoiceError("The preview came back without sound.")
            tmp = path + ".part"
            write_wav(pcm, tmp)
            os.replace(tmp, path)
        return path

    def speak(self, scenes: list, out_dir: str, progress=None, voice: str = "", speed: float = 0.0) -> list:
        """One WAV per scene in out_dir. Returns [{"path", "seconds", "subtitles"}]. voice/speed: the owner's pick for this video."""
        if not self.available:
            raise VoiceError("A voiceover needs the Kokoro voice files in data/models/kokoro, the Cloudflare keys, or GEMINI_API_KEY.")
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
                pcm = self._make(text, voice, speed)
                if not pcm:
                    raise VoiceError(f"Scene {i + 1} came back without sound.")
                seconds = write_wav(pcm, path)
            out.append({"path": path, "seconds": seconds, "subtitles": subtitle_times(text, seconds)})
            if progress:
                progress(i + 1, len(scenes))
        return out
