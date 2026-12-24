"""Music-box tracks for a kids channel, made here from plain tones: nothing is copied from anyone's recording.

The three melodies are old folk tunes everyone may use (Twinkle Twinkle Little Star, Mary Had a Little Lamb, Row Your Boat). Each is
played on a soft music-box sound with a quiet bass under it and goes on the owner's music shelf (app/music.py Library) as a normal
track, so a kids video picks it by mood like any other. Only the tune is old: the arrangement here is ours."""
import io
import wave

import numpy as np

RATE = 44100
NOTES = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def hz(name: str) -> float:
    """"C" is the C above middle C's octave start (261.63 Hz), "C^" one octave higher, "C_" one lower."""
    semitone = NOTES[name[0]] + (12 if name.endswith("^") else -12 if name.endswith("_") else 0)
    return 261.63 * 2 ** (semitone / 12)


# melody: (note, length in units), "-" is a rest. unit = seconds per unit. roots: the bass note under each `bar` units.
SONGS = {
    "twinkle": {
        "name": "Music box Twinkle", "mood": "calm", "unit": 0.55, "bar": 2,
        "tune": [(n, 1) for n in "CCGGAA"] + [("G", 2)] + [(n, 1) for n in "FFEEDD"] + [("C", 2)]
                + [(n, 1) for n in "GGFFEE"] + [("D", 2)] + [(n, 1) for n in "GGFFEE"] + [("D", 2)]
                + [(n, 1) for n in "CCGGAA"] + [("G", 2)] + [(n, 1) for n in "FFEEDD"] + [("C", 2)],
        "roots": ["C_", "C_", "F_", "C_", "F_", "C_", "G_", "C_", "C_", "F_", "C_", "G_", "C_", "F_", "G_", "G_",
                  "C_", "C_", "F_", "C_", "F_", "C_", "G_", "C_"],
    },
    "mary": {
        "name": "Music box Mary's lamb", "mood": "upbeat", "unit": 0.5, "bar": 4,
        "tune": [("E", 1), ("D", 1), ("C", 1), ("D", 1), ("E", 1), ("E", 1), ("E", 2), ("D", 1), ("D", 1), ("D", 2),
                 ("E", 1), ("G", 1), ("G", 2), ("E", 1), ("D", 1), ("C", 1), ("D", 1), ("E", 1), ("E", 1), ("E", 1), ("E", 1),
                 ("D", 1), ("D", 1), ("E", 1), ("D", 1), ("C", 4)],
        "roots": ["C_", "C_", "G_", "C_", "C_", "C_", "G_", "C_"],
    },
    "row": {
        "name": "Music box Row the boat", "mood": "chill", "unit": 0.26, "bar": 6,
        "tune": [("C", 3), ("C", 3), ("C", 2), ("D", 1), ("E", 3), ("E", 2), ("D", 1), ("E", 2), ("F", 1), ("G", 6),
                 ("C^", 1), ("C^", 1), ("C^", 1), ("G", 1), ("G", 1), ("G", 1), ("E", 1), ("E", 1), ("E", 1), ("C", 1), ("C", 1), ("C", 1),
                 ("G", 2), ("F", 1), ("E", 2), ("D", 1), ("C", 6)],
        "roots": ["C_", "C_", "C_", "C_", "C_", "C_", "G_", "C_"],
    },
}


def _bell(freq: float, seconds: float, loud: float = 1.0):
    """One music-box note: a soft attack, a few bright partials and a quick fade."""
    t = np.arange(int(seconds * RATE)) / RATE
    wave_ = (np.sin(2 * np.pi * freq * t) + 0.35 * np.sin(2 * np.pi * freq * 2 * t) + 0.12 * np.sin(2 * np.pi * freq * 3.01 * t))
    return loud * wave_ * np.minimum(t / 0.004, 1.0) * np.exp(-3.2 * t)


def render(key: str, rounds: int = 2) -> bytes:
    """A WAV file (16-bit, mono) of the tune played `rounds` times with a bass note under every bar."""
    song = SONGS[key]
    unit = song["unit"]
    total_units = sum(u for _, u in song["tune"])
    length = total_units * unit * rounds + 1.5
    out = np.zeros(int(length * RATE) + RATE)
    for r in range(rounds):
        at = r * total_units * unit
        for note, units in song["tune"]:
            if note != "-":
                tone = _bell(hz(note), min(units * unit + 0.9, 2.2), 0.5)
                i = int(at * RATE)
                out[i:i + len(tone)] += tone
            at += units * unit
        for n, root in enumerate(song["roots"][: int(total_units / song["bar"])]):
            tone = _bell(hz(root), song["bar"] * unit + 0.4, 0.34)
            i = int((r * total_units + n * song["bar"]) * unit * RATE)
            out[i:i + len(tone)] += tone
    out = out[: int(length * RATE)]
    out *= 0.8 / max(np.abs(out).max(), 1e-6)
    fade = int(1.2 * RATE)
    out[-fade:] *= np.linspace(1, 0, fade)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes((out * 32767).astype("<i2").tobytes())
    return buf.getvalue()


def seed(library) -> list:
    """Puts the kids tracks on a music shelf (once: a track with the same name is not added again). Returns the names added."""
    have = {t["name"] for t in library.tracks()}
    added = []
    for key, song in SONGS.items():
        if song["name"] not in have:
            library.add(render(key), song["name"], song["mood"])
            added.append(song["name"])
    return added
