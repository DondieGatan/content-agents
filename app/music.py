"""The music shelf the video agents choose from: tracks made here from plain tones (no licence to worry about), and the owner's
own tracks, uploaded in the dashboard.

  * built-in tracks are ffmpeg sound expressions, so they cost nothing and always play the same;
  * an owner's track is recognised by its bytes (MP3, WAV, OGG, FLAC, M4A), ffmpeg is told that format, and it is stored again
    under our own name as AAC (no file name from the upload is ever used); it loops if the video is longer than the track;
  * every track has a mood, so an agent making a video by itself can pick one that fits ("auto"), preferring the owner's own.

The owner is responsible for having the right to use any track they upload."""
import os
import re
import secrets

from . import media

# ---- built-in tracks -----------------------------------------------------------------------------------------------------


def _pick(step: str, values) -> str:
    """An expression that is values[step] (step counts 0, 1, 2 ...): nested ifs, as ffmpeg's expressions have no lists."""
    out = f"{values[-1]}"
    for i in range(len(values) - 2, -1, -1):
        out = f"if(eq({step},{i}),{values[i]},{out})"
    return out


def _chord(step: str, chords, amp: float, attack: float = 4, release: float = 0.35, period: float = 2.0) -> str:
    """A pad: each chord a sum of sines, swelling in at the start of its bar."""
    voices = []
    for k in range(len(chords[0])):
        f = _pick(step, [c[k] for c in chords])
        voices.append(f"sin(2*PI*{f}*t)")
    env = f"(1-exp(-{attack}*mod(t,{period})))*exp(-{release}*mod(t,{period}))"
    return f"{amp}*{env}*({'+'.join(voices)})"


def _pluck(step: str, notes, amp: float, every: float, decay: float = 7) -> str:
    """A plucked note (a piano-ish tone with two overtones) on every `every` seconds."""
    f = _pick(step, notes)
    env = f"(1-exp(-300*mod(t,{every})))*exp(-{decay}*mod(t,{every}))"
    return f"{amp}*{env}*(sin(2*PI*{f}*t)+0.35*sin(4*PI*{f}*t)+0.12*sin(6*PI*{f}*t))"


def _kick(every: float, amp: float = 0.9, low: float = 50, drop: float = 3, decay: float = 7, offset: float = 0) -> str:
    m = f"mod(t+{offset},{every})" if offset else f"mod(t,{every})"
    return f"{amp}*sin(2*PI*({low}*{m}+{drop}*(1-exp(-30*{m}))))*exp(-{decay}*{m})"


def _noise(every: float, amp: float, decay: float, offset: float = 0) -> str:
    m = f"mod(t+{offset},{every})" if offset else f"mod(t,{every})"
    return f"{amp}*(2*random(0)-1)*exp(-{decay}*{m})"


C, D, E, F, G, A, B = 261.63, 293.66, 329.63, 349.23, 392.0, 440.0, 493.88

BEAT = ("0.9*sin(2*PI*(52*mod(t,0.5)+3.4*(1-exp(-30*mod(t,0.5)))))*exp(-7*mod(t,0.5))"          # a kick on every beat (120 bpm)
        "+0.10*(2*random(0)-1)*exp(-55*mod(t+0.25,0.5))"                                     # a soft hi-hat between kicks
        "+0.18*sin(2*PI*110*t)*exp(-4*mod(t,2))*lt(mod(t,2),1)")                              # a low note every two bars
# a darker, heavier bed in the spirit of phonk: a long 808 on every beat, a cowbell riff on the off-steps, a closed hat
PHONK = ("0.95*sin(2*PI*(42*mod(t,0.5)+2.2*(1-exp(-12*mod(t,0.5)))))*exp(-3.2*mod(t,0.5))"
         "+0.16*(sgn(sin(2*PI*560*(1+0.12*eq(mod(floor(t/2),4),2)-0.06*eq(mod(floor(t/2),4),3))*t))"
         "+sgn(sin(2*PI*845*(1+0.12*eq(mod(floor(t/2),4),2)-0.06*eq(mod(floor(t/2),4),3))*t)))"
         "*exp(-22*mod(t,0.125))*(eq(mod(floor(t*8),8),0)+eq(mod(floor(t*8),8),3)+eq(mod(floor(t*8),8),6))"
         "+0.07*(2*random(0)-1)*exp(-70*mod(t,0.125))")
# a soft café bed: a gentle kick at 80 bpm, a light hat, and two warm chords that swell in turn (Fmaj7, Em7)
CHILL = ("0.5*sin(2*PI*(48*mod(t,0.75)+2.6*(1-exp(-20*mod(t,0.75)))))*exp(-6*mod(t,0.75))"
         "+0.04*(2*random(0)-1)*exp(-60*mod(t+0.375,0.75))"
         "+0.08*(1-exp(-4*mod(t,3)))*exp(-0.35*mod(t,3))*if(lt(mod(t,6),3),"
         "sin(2*PI*174.61*t)+sin(2*PI*220*t)+sin(2*PI*261.63*t)+sin(2*PI*329.63*t),"
         "sin(2*PI*164.81*t)+sin(2*PI*196*t)+sin(2*PI*246.94*t)+sin(2*PI*293.66*t))")

# lo-fi: a lazy 75 bpm kick and snare with a swung hat under jazzy seventh chords (Dm9, G13, Cmaj9, Am7)
_LOFI_STEP = "mod(floor(t/3.2),4)"
LOFI = "+".join([
    _kick(1.6, 0.55, 46, 2.4, 6),
    _noise(1.6, 0.18, 18, offset=0.8),
    _noise(0.4, 0.035, 55, offset=0.13),
    _chord(_LOFI_STEP, [(146.83, 174.61, 220.0, 261.63, 329.63), (98.0, 174.61, 246.94, 329.63, 349.23),
                        (130.81, 164.81, 246.94, 293.66, 392.0), (110.0, 196.0, 261.63, 329.63, 392.0)], 0.07, 2.5, 0.25, 3.2),
])
# upbeat pop: four-on-the-floor at 120 bpm, a clap on two and four, an off-beat bass and a bright pluck over C, G, Am, F
_POP_STEP = "mod(floor(t/2),4)"
UPBEAT = "+".join([
    _kick(0.5, 0.75, 55, 3, 9),
    _noise(1.0, 0.22, 26, offset=0.5),
    _noise(0.25, 0.04, 70, offset=0.125),
    _pluck(_POP_STEP, [65.41, 49.0, 55.0, 43.65], 0.28, 0.5, 5).replace("mod(t,0.5)", "mod(t+0.25,0.5)"),
    _pluck(f"mod(floor(t*4),8)+8*{_POP_STEP}",
           [C, E, G, 2 * C, G, E, C, E] + [G / 2 * 2, B, D * 2, G * 2, D * 2, B, G, B]
           + [A, C * 2, E * 2, A * 2, E * 2, C * 2, A, C * 2] + [F, A, C * 2, F * 2, C * 2, A, F, A], 0.07, 0.25, 9),
])
# cinematic: a slow, wide build: low drum hits every two seconds and a swelling string-like pad (Am, F, C, G), each chord held 4 s
_CINE_STEP = "mod(floor(t/4),4)"
CINEMATIC = "+".join([
    _kick(2.0, 0.7, 38, 5, 2.2),
    _noise(2.0, 0.05, 6),
    _chord(_CINE_STEP, [(110.0, 220.0, 261.63, 329.63, 440.0), (87.31, 174.61, 220.0, 261.63, 349.23),
                        (65.41, 130.81, 196.0, 261.63, 329.63), (98.0, 196.0, 246.94, 293.66, 392.0)], 0.06, 0.9, 0.05, 4.0),
])
# hype / trap: 140 bpm, a long 808 on the one, a snare on the three, rolling hats
_TRAP = 60 / 140
HYPE = "+".join([
    _kick(_TRAP * 4, 0.95, 44, 2, 1.6),
    _kick(_TRAP * 4, 0.6, 44, 2, 2.4, offset=_TRAP * 2.5),
    _noise(_TRAP * 4, 0.3, 22, offset=_TRAP * 2),
    f"0.05*(2*random(0)-1)*exp(-90*mod(t,{_TRAP / 2:.4f}))*(1+eq(mod(floor(t/{_TRAP * 4:.4f}),2),1)*0.6)",
    f"0.03*(2*random(0)-1)*exp(-110*mod(t,{_TRAP / 4:.4f}))*eq(mod(floor(t/{_TRAP:.4f}),8),7)",
])
# piano: an uplifting arpeggio over C, G, Am, F with a soft pad, for heartfelt and inspiring stories
_PIANO_STEP = "mod(floor(t/2.4),4)"
PIANO = "+".join([
    _pluck(f"mod(floor(t/0.3),8)+8*{_PIANO_STEP}",
           [C, G, 2 * C, 2 * E, 2 * C, G, E, G] + [G / 2 * 2, D * 2 / 2 * 2, G * 2 / 2 * 2, B * 2, G * 2, D * 2, B, D * 2]
           + [A, E * 2, A * 2, C * 4, A * 2, E * 2, C * 2, E * 2] + [F, C * 2, F * 2, A * 2, F * 2, C * 2, A, C * 2], 0.22, 0.3, 5),
    _chord(_PIANO_STEP, [(65.41, 130.81, 164.81), (49.0, 98.0, 123.47), (55.0, 110.0, 130.81), (43.65, 87.31, 110.0)], 0.13, 1.5, 0.2, 2.4),
])
# ambient: no drums, two slow pads breathing in and out
AMBIENT = "+".join([
    _chord("mod(floor(t/6),3)", [(130.81, 196.0, 329.63, 493.88), (110.0, 164.81, 261.63, 392.0), (87.31, 130.81, 261.63, 440.0)],
           0.15, 0.6, 0.02, 6.0),
    "0.05*sin(2*PI*880*t)*(0.5+0.5*sin(2*PI*0.1*t))",
])

BUILTIN = {   # key: (label, mood, sound expression, volume under a voice)
    "beat": ("Simple beat", "upbeat", BEAT, 1.0),
    "upbeat": ("Upbeat pop", "upbeat", UPBEAT, 1.0),
    "chill": ("Chill café", "chill", CHILL, 1.0),
    "lofi": ("Lo-fi", "chill", LOFI, 1.2),
    "piano": ("Inspiring piano", "inspiring", PIANO, 1.1),
    "cinematic": ("Cinematic", "epic", CINEMATIC, 1.1),
    "hype": ("Hype / trap", "hype", HYPE, 0.9),
    "phonk": ("Phonk", "dark", PHONK, 1.6),
    "ambient": ("Ambient", "calm", AMBIENT, 1.3),
}
BEDS = {k: v[2] for k, v in BUILTIN.items()}
MOODS = ("upbeat", "chill", "inspiring", "epic", "hype", "dark", "calm", "funny")
MOOD_FALLBACK = {"upbeat": "upbeat", "chill": "lofi", "inspiring": "piano", "epic": "cinematic", "hype": "hype", "dark": "phonk",
                 "calm": "ambient", "funny": "upbeat"}
LOWPASS = {"phonk": 3500, "lofi": 4200}

# ---- the owner's own tracks ------------------------------------------------------------------------------------------------
MAX_TRACK_BYTES = 25 * 1024 * 1024
MAX_TRACK_SECONDS = 10 * 60
MAX_TRACKS = 40
FORMATS = {"mp3": "mp3", "wav": "wav", "ogg": "ogg", "flac": "flac", "m4a": "mov"}
TRACK_ID = re.compile(r"^[0-9a-f]{12}$")


class BadTrack(ValueError):
    pass


def sniff_audio(data: bytes) -> str:
    """'mp3', 'wav', 'ogg', 'flac' or 'm4a', from the first bytes; never from the name."""
    if len(data) < 16:
        raise BadTrack("That file is too small to be a song.")
    if data[:3] == b"ID3" or (data[0] == 0xFF and data[1] & 0xE0 == 0xE0):
        return "mp3"
    if data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return "wav"
    if data[:4] == b"OggS":
        return "ogg"
    if data[:4] == b"fLaC":
        return "flac"
    if data[4:8] == b"ftyp":
        return "m4a"
    raise BadTrack("Only MP3, WAV, OGG, FLAC or M4A music files are accepted.")


DURATION = re.compile(r"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)")


class Library:
    """The owner's tracks: files in data/music, the list in the settings table."""

    def __init__(self, store, folder):
        self.store, self.folder = store, folder

    def tracks(self):
        return [t for t in (self.store.get_setting("music_library", []) or []) if isinstance(t, dict) and TRACK_ID.match(str(t.get("id", "")))]

    def path(self, track_id: str):
        if not TRACK_ID.match(str(track_id or "")):
            return None
        p = os.path.join(self.folder, f"{track_id}.m4a")
        return p if os.path.exists(p) and any(t["id"] == track_id for t in self.tracks()) else None

    def add(self, data: bytes, name: str, mood: str) -> dict:
        if not data or len(data) > MAX_TRACK_BYTES:
            raise BadTrack("The music file is empty or larger than 25 MB.")
        if len(self.tracks()) >= MAX_TRACKS:
            raise BadTrack(f"The music shelf holds {MAX_TRACKS} tracks: remove one first.")
        kind = sniff_audio(data)
        name = " ".join(re.sub(r"[^\w .,'&()!?-]", "", str(name or ""), flags=re.UNICODE).split())[:60] or "My track"
        mood = mood if mood in MOODS else "upbeat"
        os.makedirs(self.folder, exist_ok=True)
        track_id = secrets.token_hex(6)
        raw = os.path.join(self.folder, f"upload_{track_id}.{kind}")
        out = os.path.join(self.folder, f"{track_id}.m4a")
        with open(raw, "wb") as f:
            f.write(data)
        try:
            proc = media.run(["-protocol_whitelist", "file", "-f", FORMATS[kind], "-i", raw, "-vn", "-t", str(MAX_TRACK_SECONDS),
                              "-ac", "2", "-ar", "48000", "-c:a", "aac", "-b:a", "160k", "-f", "mp4", "-y", out], timeout=300)
            found = DURATION.search(proc.stderr.decode("utf-8", "replace"))
            if proc.returncode != 0 or not os.path.exists(out) or not found:
                raise BadTrack("That file could not be read as music.")
            seconds = int(found.group(1)) * 3600 + int(found.group(2)) * 60 + float(found.group(3))
            if seconds < 3:
                raise BadTrack("The track is shorter than 3 seconds.")
        except Exception:
            if os.path.exists(out):
                os.remove(out)
            raise
        finally:
            os.remove(raw)
        track = {"id": track_id, "name": name, "mood": mood, "seconds": round(min(seconds, MAX_TRACK_SECONDS), 1)}
        self.store.set_setting("music_library", [*self.tracks(), track])
        return track

    def remove(self, track_id: str) -> bool:
        tracks = self.tracks()
        if not any(t["id"] == track_id for t in tracks):
            return False
        p = os.path.join(self.folder, f"{track_id}.m4a")
        if os.path.exists(p):
            os.remove(p)
        self.store.set_setting("music_library", [t for t in tracks if t["id"] != track_id])
        return True

    def catalog(self):
        """Everything the owner and the agents can choose from, for the forms."""
        return ([{"key": k, "label": v[0], "mood": v[1], "own": False} for k, v in BUILTIN.items()]
                + [{"key": f"lib:{t['id']}", "label": t["name"], "mood": t["mood"], "own": True, "seconds": t["seconds"]} for t in self.tracks()])

    def valid(self, key: str) -> bool:
        key = str(key or "")
        return key in BUILTIN or (key.startswith("lib:") and self.path(key[4:]) is not None)

    def choose(self, mood: str, avoid: str = "") -> str:
        """The track for a mood: the owner's own track with that mood first (the newest that is not `avoid`), else a built-in one."""
        mood = mood if mood in MOODS else "upbeat"
        own = [f"lib:{t['id']}" for t in self.tracks() if t["mood"] == mood and self.path(t["id"])]
        own = [k for k in own if k != avoid] or own
        return own[-1] if own else MOOD_FALLBACK[mood]


MOOD_WORDS = (   # first match wins
    ("funny", ("funny", "prank", "lol", "joke", "fail", "meme", "silly")),
    ("inspiring", ("faith", "god", "hope", "dream", "plans", "jeremiah", "bible", "verse", "never give up", "believe", "grateful",
                   "heart", "kind", "story of", "journey")),
    ("epic", ("epic", "battle", "boss", "giant", "war", "legend", "final", "rematch", "showdown", "maze", "escape")),
    ("hype", ("hype", "insane", "clutch", "speedrun", "win", "victory", "challenge", "1v1", "fast")),
    ("dark", ("scary", "horror", "creepy", "dark", "haunted", "night", "phonk")),
    ("chill", ("chill", "cozy", "coffee", "café", "cafe", "relax", "lofi", "lo-fi", "study", "matcha", "latte", "tea")),
    ("calm", ("calm", "sleep", "peace", "quiet", "rain", "meditat")),
)


def guess_mood(text: str) -> str:
    low = f" {str(text or '').lower()} "
    for mood, words in MOOD_WORDS:
        if any(w in low for w in words):
            return mood
    return "upbeat"


def bed(key: str, seconds: float, library: "Library" = None):
    """(ffmpeg input args, filter that reads that input as `[{n}:a]`-ready text) for a music track `seconds` long, or None.
    The caller formats the filter with the input's index: filter.format(n=index)."""
    if key in BUILTIN:
        tone = f",lowpass=f={LOWPASS[key]}" if key in LOWPASS else ""
        return (["-f", "lavfi", "-i", f"aevalsrc='{BUILTIN[key][2]}':s=48000:d={seconds:.3f}"],
                "[{n}:a]" + f"afade=t=out:st={max(seconds - 1.0, 0):.3f}:d=1.0{tone},pan=stereo|c0=c0|c1=c0")
    if str(key).startswith("lib:") and library is not None:
        path = library.path(key[4:])
        if path:
            return (["-stream_loop", "-1", "-protocol_whitelist", "file", "-f", "mov", "-i", path],
                    "[{n}:a]" + f"atrim=0:{seconds:.3f},asetpts=N/SR/TB,aresample=48000,afade=t=in:d=0.4,"
                    f"afade=t=out:st={max(seconds - 1.2, 0):.3f}:d=1.2,volume=0.45")
    return None


def under_voice(key: str) -> float:
    """How loud a track sits under a narration (built-in tracks differ; the owner's are already turned down in `bed`)."""
    return BUILTIN[key][3] if key in BUILTIN else 1.0


def sample(key: str, cache_dir: str, library: "Library" = None) -> str:
    """A 12-second preview of a track for the music picker, made once and kept."""
    os.makedirs(cache_dir, exist_ok=True)
    if str(key).startswith("lib:"):
        path = library.path(key[4:]) if library else None
        if not path:
            raise BadTrack("No such track.")
        return path
    if key not in BUILTIN:
        raise BadTrack("No such track.")
    out = os.path.join(cache_dir, f"music_{key}.m4a")
    if not os.path.exists(out):
        args, chain = bed(key, 12.0)
        proc = media.run([*args, "-filter_complex", chain.format(n=0) + ",volume=0.8[a]", "-map", "[a]", "-c:a", "aac", "-b:a", "128k",
                          "-f", "mp4", "-y", out + ".part"], timeout=120)
        if proc.returncode != 0:
            raise BadTrack("The preview could not be made.")
        os.replace(out + ".part", out)
    return out

