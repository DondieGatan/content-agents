"""Toon, the animator: makes animated cartoon characters and acts out a story with them, all on this computer, for free.

Gemini (or the rules, without it) writes an animation plan: who is in it, where each scene happens, what every character does
(walk, run, jump, wave, punch, kick, fall, dance, fly...), their faces, and the line the narrator says. Toon then draws every
frame itself: jointed characters with faces that talk while the voice plays, backgrounds, effects (impact bursts, speed lines,
sparkles, confetti, rain, snow) and camera moves, at 1080x1920 and 30 frames a second. The scenes then go through the same
voice, music, captions, checks and approval as every other video. No image or video service is called, so nothing is paid.

The plan from the model is data: check_plan() keeps only the characters, actions and places Toon knows, and the channel's rules
for the spoken words (no links, handles, e-mails, prices or banned phrases)."""
import math
import random
import re
import subprocess

import cv2
import numpy as np

from . import media, music
from .montage import FPS, H, W

GROUND = int(H * 0.80)
SHIFT = 3                      # sub-pixel drawing: coordinates are multiplied by 2**SHIFT
ONE = 1 << SHIFT
MIN_SCENES, MAX_SCENES = 3, 16     # up to about three minutes when the owner asks for a long one
MAX_ACTORS = 3

COLORS = {"black": (30, 30, 36), "red": (222, 58, 58), "blue": (48, 118, 230), "green": (38, 166, 88), "orange": (245, 140, 38),
          "purple": (140, 82, 210), "pink": (238, 108, 168), "yellow": (236, 196, 36), "teal": (22, 158, 160), "brown": (130, 84, 50),
          "white": (238, 238, 238), "gray": (120, 124, 132)}
SKIN = {"light": (255, 226, 200), "tan": (226, 182, 142), "brown": (172, 116, 80), "dark": (112, 72, 50), "white": (250, 250, 250),
        "yellow": (255, 226, 92), "green": (150, 214, 120), "blue": (150, 196, 255)}
ACCESSORIES = ("none", "cap", "bow", "headband", "crown", "glasses", "cape", "hair", "tophat", "helmet")
ACTIONS = ("idle", "walk", "run", "jump", "wave", "talk", "point", "cheer", "punch", "kick", "fall", "dance", "think", "sad", "fly")
MOVING = ("walk", "run", "fly")
EXPRESSIONS = ("happy", "neutral", "sad", "angry", "surprised", "cool", "scared")
SETTINGS = ("park", "city", "room", "space", "forest", "beach", "night", "arena", "sky", "studio", "school", "snow")
CAMERAS = ("still", "zoom_in", "zoom_out", "shake", "pan")
EFFECTS = ("none", "impact", "speed", "sparkle", "hearts", "rain", "snow", "confetti")
PLACES = {"offleft": -0.22, "farleft": 0.16, "left": 0.28, "center": 0.5, "right": 0.72, "farright": 0.84, "offright": 1.22}
NAME = re.compile(r"[^A-Za-z0-9 '\-]")
LINK = re.compile(r"(https?://|www\.|\.com\b|\.net\b|\.org\b|@\w|\b\S+@\S+\.\w+|\$\s?\d|₱\s?\d|\b\d{6,}\b)", re.I)


# ---- the plan ------------------------------------------------------------------------------------------------------------
def _pick(value, allowed, default):
    v = str(value or "").strip().lower().replace(" ", "")
    return v if v in allowed else default


def _num(value, lo, hi, default):
    try:
        return min(max(float(value), lo), hi)
    except (TypeError, ValueError):
        return default


def clean_say(text, brand):
    text = " ".join(str(text or "").split())[:240]
    if not text or LINK.search(text):
        return ""
    low = text.lower()
    if any(p.lower() in low for p in brand.get("banned_phrases", [])):
        return ""
    return text


def check_plan(raw, brand) -> dict:
    """Keep only what Toon can draw and the channel allows. Returns a clean plan, or None when it cannot be made."""
    if not isinstance(raw, dict):
        return None
    title = " ".join(str(raw.get("title") or "").split())[:70]
    cast = []
    for i, c in enumerate((raw.get("characters") or [])[:MAX_ACTORS]):
        if not isinstance(c, dict):
            continue
        name = NAME.sub("", str(c.get("name") or "")).strip()[:20] or f"Buddy {i + 1}"
        cast.append({"name": name, "color": _pick(c.get("color"), COLORS, list(COLORS)[(i * 3 + 1) % len(COLORS)]),
                     "skin": _pick(c.get("skin"), SKIN, "white"), "accessory": _pick(c.get("accessory"), ACCESSORIES, "none"),
                     "size": _num(c.get("size"), 0.75, 1.25, 1.0)})
    if not title or not cast:
        return None
    names = {c["name"].lower(): i for i, c in enumerate(cast)}
    scenes, setting = [], _pick(raw.get("setting"), SETTINGS, "park")
    for s in (raw.get("scenes") or [])[:MAX_SCENES]:
        if not isinstance(s, dict):
            continue
        say = clean_say(s.get("say"), brand)
        if not say:
            return None                        # a line that breaks the rules: the whole plan is refused, not quietly changed
        setting = _pick(s.get("setting"), SETTINGS, setting)
        actors, seen = [], set()
        for a in (s.get("actors") or [])[:MAX_ACTORS]:
            if not isinstance(a, dict):
                continue
            who = a.get("who")
            idx = names.get(str(who).strip().lower()) if not isinstance(who, int) else who
            if idx is None or not 0 <= idx < len(cast) or idx in seen:
                continue
            seen.add(idx)
            actors.append({"who": idx, "action": _pick(a.get("action"), ACTIONS, "idle"),
                           "from": _pick(a.get("from"), PLACES, "center"), "to": _pick(a.get("to") or a.get("from"), PLACES, "center"),
                           "face": _pick(a.get("face") or a.get("expression"), EXPRESSIONS, "happy")})
        if not actors:
            actors = [{"who": 0, "action": "talk", "from": "center", "to": "center", "face": "happy"}]
        _spread(actors)
        speaker = s.get("speaker")
        speaker = names.get(str(speaker).strip().lower(), speaker) if not isinstance(speaker, int) else speaker
        scenes.append({"say": say, "setting": setting, "camera": _pick(s.get("camera"), CAMERAS, "still"),
                       "effect": _pick(s.get("effect"), EFFECTS, "none"), "actors": actors,
                       "speaker": speaker if isinstance(speaker, int) and any(a["who"] == speaker for a in actors) else -1})
    if not MIN_SCENES <= len(scenes) <= MAX_SCENES:
        return None
    words = sum(len(s["say"].split()) for s in scenes)
    if not 25 <= words <= 480:
        return None
    return {"title": title, "brief": " ".join(str(raw.get("brief") or "").split())[:240] or title,
            "mood": _pick(raw.get("mood"), music.MOODS, "upbeat"), "characters": cast, "scenes": scenes}


def _spread(actors):
    """Characters must not end up on top of each other: a later one moves to the free place farthest from the others."""
    taken = []
    for a in actors:
        if any(abs(PLACES[a["to"]] - PLACES[t]) < 0.3 for t in taken):
            options = [o for o in ("left", "right", "center", "farleft", "farright")]
            best = max(options, key=lambda o: min(abs(PLACES[o] - PLACES[t]) for t in taken))
            if a["from"] == a["to"]:
                a["from"] = best
            a["to"] = best
        taken.append(a["to"])


def short_title(text, limit=60):
    """A long request ("Stick Man Part 4: he faces a giant robot, gets knocked down...") as a clean title: its first part, whole words."""
    text = " ".join(str(text or "").split())
    if len(text) <= limit:
        return text
    head = re.split(r"\s*[:,;.!?]\s+|\s+-\s+", text)[0]
    if 3 <= len(head) <= limit:
        return head
    return text[:limit].rsplit(" ", 1)[0]


def plan_from_idea(idea, brand) -> dict:
    """Without a model: a short, friendly story acted out by one character, from the idea's outline or just its title."""
    topic = short_title(idea.get("title_text") or idea.get("title") or "") or "a big day"
    hero = {"name": "Pip", "color": "blue", "skin": "white", "accessory": "cap", "size": 1.0}
    lines = [x for x in (idea.get("outline") or []) if isinstance(x, str) and x.strip()][:MAX_SCENES - 1]
    if len(lines) < MIN_SCENES - 1:
        lines = [f"Meet Pip. Today Pip wants to figure out one thing: {topic}.",
                 "First, Pip thinks really hard about it.",
                 "Then Pip runs off to try it for real.",
                 "It does not work the first time. Pip falls flat.",
                 "But Pip gets back up and tries again.",
                 "And this time, it works!"]
    acts = [("walk", "offleft", "center", "happy", "none"), ("think", "center", "center", "neutral", "none"),
            ("run", "left", "right", "happy", "speed"), ("fall", "center", "center", "surprised", "impact"),
            ("jump", "center", "center", "happy", "none"), ("cheer", "center", "center", "happy", "confetti"),
            ("talk", "center", "center", "happy", "sparkle"), ("dance", "center", "center", "happy", "none")]
    settings = ("park", "room", "city", "park", "park", "studio", "park", "studio", "park")
    scenes = []
    for i, line in enumerate(lines):
        action, a, b, face, effect = acts[i % len(acts)]
        scenes.append({"say": line, "setting": settings[i % len(settings)], "camera": "zoom_in" if i == 0 else "still", "effect": effect,
                       "actors": [{"who": 0, "action": action, "from": a, "to": b, "face": face}], "speaker": -1})
    scenes.append({"say": brand.get("call_to_action") or "Follow for more!", "setting": "studio", "camera": "zoom_in", "effect": "sparkle",
                   "actors": [{"who": 0, "action": "wave", "from": "center", "to": "center", "face": "happy"}], "speaker": -1})
    plan = check_plan({"title": topic[:1].upper() + topic[1:], "brief": f"An animated short about {topic}.", "mood": "upbeat",
                       "characters": [hero], "scenes": scenes}, brand)
    if plan is None and idea.get("outline"):   # an outline too short (or with a line the rules refuse): tell the topic instead
        return plan_from_idea({**idea, "outline": []}, brand)
    return plan


# ---- poses: every joint angle in degrees from "straight down"; positive points the way the character faces ---------------
def _ease(u):
    u = min(max(u, 0.0), 1.0)
    return u * u * (3 - 2 * u)


def pose(action, t, moving=False):
    p = dict(ba1=14, ba2=8, fa1=-14, fa2=-8, bl1=5, bl2=2, fl1=-5, fl2=-2, lean=0.0, dy=0.0, tilt=0.0, rot=0.0, hit=None, arms_front=False)
    breathe = math.sin(2 * math.pi * 0.7 * t)
    p["dy"] = 3 * breathe
    if action == "walk" or (moving and action not in ("run", "fly")):
        w = 2 * math.pi * 1.7 * t
        s = math.sin(w)
        p.update(fl1=28 * s, fl2=28 * s - 28 * max(0.0, -s), bl1=-28 * s, bl2=-28 * s - 28 * max(0.0, s),
                 fa1=-24 * s, fa2=-24 * s + 18, ba1=24 * s, ba2=24 * s + 18, dy=-7 * abs(math.cos(w)), lean=3)
    elif action == "run":
        w = 2 * math.pi * 2.7 * t
        s = math.sin(w)
        p.update(fl1=48 * s + 8, fl2=48 * s - 70 * max(0.0, -s) - 10, bl1=-48 * s + 8, bl2=-48 * s - 70 * max(0.0, s) - 10,
                 fa1=-58 * s, fa2=-58 * s + 85, ba1=58 * s, ba2=58 * s + 85, dy=-16 * abs(math.cos(w)), lean=15)
    elif action == "fly":
        p.update(fl1=-25, fl2=-35, bl1=-15, bl2=-30, fa1=160, fa2=165, ba1=40, ba2=60, lean=55, dy=-330 + 18 * math.sin(2 * math.pi * 0.9 * t))
    elif action == "jump":
        u = (t % 1.1) / 1.1
        if u < 0.18:
            k = _ease(u / 0.18)
            p.update(fl1=40 * k, fl2=-40 * k, bl1=40 * k, bl2=-40 * k, fa1=-30 * k, ba1=-30 * k, lean=10 * k)
        elif u < 0.78:
            k = (u - 0.18) / 0.6
            p.update(dy=-300 * math.sin(math.pi * k), fl1=25, fl2=-20, bl1=15, bl2=-35, fa1=135, fa2=150, ba1=-135, ba2=-150)
        else:
            k = 1 - _ease((u - 0.78) / 0.22)
            p.update(fl1=35 * k, fl2=-35 * k, bl1=35 * k, bl2=-35 * k, fa1=20 * k, ba1=20 * k)
    elif action == "wave":
        p.update(fa1=125, fa2=150 + 25 * math.sin(2 * math.pi * 2.4 * t))
    elif action == "talk":
        g = math.sin(2 * math.pi * 1.1 * t)
        p.update(fa1=40 + 14 * g, fa2=95 + 20 * g, ba1=-18, ba2=-10)
    elif action == "point":
        p.update(fa1=88, fa2=88, ba1=-12, lean=4)
    elif action == "cheer":
        b = abs(math.sin(2 * math.pi * 1.4 * t))
        p.update(fa1=128 + 8 * b, fa2=145 + 8 * b, ba1=-128 - 8 * b, ba2=-145 - 8 * b, dy=-45 * b)
    elif action == "punch":
        u = (t % 0.8) / 0.8
        if u < 0.3:
            k = _ease(u / 0.3)
            p.update(fa1=30 + 10 * k, fa2=120 + 20 * k, lean=-4 * k)
        elif u < 0.55:
            k = _ease((u - 0.3) / 0.12)
            p.update(fa1=40 + 50 * k, fa2=140 - 50 * k, lean=10 * k)
            if 0.40 <= u < 0.47:
                p["hit"] = "front_hand"
        else:
            k = 1 - _ease((u - 0.55) / 0.45)
            p.update(fa1=40 + 50 * k, fa2=140 - 50 * k, lean=10 * k)
        p.update(ba1=55, ba2=150, fl1=-22, fl2=-18, bl1=22, bl2=10)
    elif action == "kick":
        u = (t % 1.0) / 1.0
        k = math.sin(math.pi * min(max((u - 0.15) / 0.55, 0), 1))
        p.update(fl1=-5 + 100 * k, fl2=-5 + 95 * k, bl1=5, bl2=0, lean=-14 * k, fa1=-40 * k - 10, ba1=60 * k + 10, ba2=80 * k + 10)
        if 0.38 <= u < 0.46:
            p["hit"] = "front_foot"
    elif action == "fall":
        k = _ease(t / 0.75)
        flail = math.sin(2 * math.pi * 5 * t) * (1 - k)
        p.update(rot=-86 * k, fa1=120 + 30 * flail, fa2=140, ba1=-120 - 30 * flail, ba2=-140, fl1=20 * (1 - k), bl1=-10, dy=0)
        if 0.72 <= t < 0.82:
            p["hit"] = "body"
    elif action == "dance":
        w = 2 * math.pi * 1.6 * t
        s = math.sin(w)
        p.update(fa1=90 + 70 * s, fa2=110 + 70 * s, ba1=-90 + 70 * s, ba2=-110 + 70 * s, fl1=18 * s, fl2=10 * s, bl1=-18 * s,
                 bl2=-10 * s, tilt=10 * s, dy=-14 * abs(math.cos(w)), lean=6 * s)
    elif action == "think":
        p.update(fa1=25, fa2=165, ba1=35, ba2=95, tilt=12 + 3 * breathe)
    elif action == "sad":
        p.update(fa1=3, fa2=0, ba1=-3, ba2=0, lean=12, tilt=14, dy=6 + 2 * breathe)
    return p


# ---- drawing --------------------------------------------------------------------------------------------------------------
def _pt(x, y):
    return (int(round(x * ONE)), int(round(y * ONE)))


def _line(img, a, b, color, th):
    cv2.line(img, _pt(*a), _pt(*b), color, th, cv2.LINE_AA, SHIFT)
    cv2.circle(img, _pt(*a), int(th / 2 * ONE), color, -1, cv2.LINE_AA, SHIFT)
    cv2.circle(img, _pt(*b), int(th / 2 * ONE), color, -1, cv2.LINE_AA, SHIFT)


def _poly(img, pts, color, outline=None, th=0):
    arr = np.array([_pt(x, y) for x, y in pts], dtype=np.int32)
    cv2.fillPoly(img, [arr], color, cv2.LINE_AA, SHIFT)
    if outline is not None and th:
        cv2.polylines(img, [arr], True, outline, th, cv2.LINE_AA, SHIFT)


def _circle(img, c, r, color, th=-1):
    cv2.circle(img, _pt(*c), max(1, int(r * ONE)), color, th, cv2.LINE_AA, SHIFT)


def _ellipse(img, c, axes, angle, a0, a1, color, th=-1):
    cv2.ellipse(img, _pt(*c), (max(1, int(axes[0] * ONE)), max(1, int(axes[1] * ONE))), angle, a0, a1, color, th, cv2.LINE_AA, SHIFT)


def _dirv(angle, facing):
    a = math.radians(angle)
    return math.sin(a) * facing, math.cos(a)


class Figure:
    """One character's body at one moment: where every joint is."""

    def __init__(self, char, x, p, facing):
        h = H * 0.30 * char["size"]
        self.char, self.h, self.facing, self.p = char, h, facing, p
        self.r = h * 0.115
        self.th = max(9, int(h * 0.05))
        torso, ua, fa, th_, sh = h * 0.30, h * 0.17, h * 0.16, h * 0.215, h * 0.205
        hip = (0.0, 0.0)
        lean = p["lean"]
        up = (math.sin(math.radians(lean)) * facing, -math.cos(math.radians(lean)))
        neck = (hip[0] + up[0] * torso, hip[1] + up[1] * torso)
        shoulder = (hip[0] + up[0] * torso * 0.88, hip[1] + up[1] * torso * 0.88)
        head = (neck[0] + up[0] * (self.r * 1.08), neck[1] + up[1] * (self.r * 1.08))

        def limb(start, a1, a2, l1, l2):
            d1, d2 = _dirv(a1, facing), _dirv(a2, facing)
            mid = (start[0] + d1[0] * l1, start[1] + d1[1] * l1)
            return mid, (mid[0] + d2[0] * l2, mid[1] + d2[1] * l2)

        self.pts = {"hip": hip, "neck": neck, "shoulder": shoulder, "head": head}
        for side in ("f", "b"):
            self.pts[side + "elbow"], self.pts[side + "hand"] = limb(shoulder, p[side + "a1"], p[side + "a2"], ua, fa)
            self.pts[side + "knee"], self.pts[side + "foot"] = limb(hip, p[side + "l1"], p[side + "l2"], th_, sh)
        # stand on the ground: the lowest foot touches it (a jump lifts the whole body)
        low = max(self.pts["ffoot"][1], self.pts["bfoot"][1]) + self.th / 2
        dx, dy = x, GROUND - low + p["dy"]
        rot = p["rot"]
        if rot:
            pivot = ((self.pts["ffoot"][0] + self.pts["bfoot"][0]) / 2, low)
            ang = math.radians(abs(rot) * (1 if x < W / 2 else -1))   # always fall towards the middle, never off the screen
            cs, sn = math.cos(ang), math.sin(ang)
            for k, (px, py) in self.pts.items():
                vx, vy = px - pivot[0], py - pivot[1]
                self.pts[k] = (pivot[0] + vx * cs - vy * sn, pivot[1] + vx * sn + vy * cs)
            # the body rests on the ground (not a flailing hand), so a fallen character lies flat on the floor
            lying = max(self.pts["hip"][1], self.pts["neck"][1], self.pts["head"][1] + self.r * 0.9) + self.th / 2
            dy += low - lying
        floor = GROUND - self.th / 2
        for k, (px, py) in self.pts.items():
            y = py + dy
            self.pts[k] = (px + dx, min(y, floor) if rot else y)   # a falling body's flailing hands never go through the floor

    def hit_point(self):
        where = self.p.get("hit")
        if where == "front_hand":
            return self.pts["fhand"]
        if where == "front_foot":
            return self.pts["ffoot"]
        if where == "body":
            return self.pts["hip"]
        return None

    def draw(self, img, face="happy", mouth=0.0, t=0.0):
        c = self.char
        color, skin = COLORS[c["color"]], SKIN[c["skin"]]
        dark = tuple(max(0, v - 70) for v in color)
        ink = (24, 24, 30)
        P, th = self.pts, self.th
        if c["accessory"] == "cape":
            s, hip = P["shoulder"], P["hip"]
            wave = 18 * math.sin(2 * math.pi * 1.8 * t)
            back = -self.facing
            _poly(img, [(s[0] - 14, s[1]), (s[0] + 14, s[1]), (hip[0] + back * (self.h * 0.22) + wave, hip[1] + self.h * 0.18),
                        (hip[0] + back * (self.h * 0.06), hip[1] + self.h * 0.24)], (200, 40, 50))
        # a cartoon outline keeps every character readable on any background: light around dark bodies, dark around light ones
        edge = (236, 236, 242) if sum(color) < 200 else ink
        rim = max(4, int(th * 0.3))
        back = [(P["hip"], P["bknee"]), (P["bknee"], P["bfoot"]), (P["shoulder"], P["belbow"]), (P["belbow"], P["bhand"])]
        front = [(P["hip"], P["fknee"]), (P["fknee"], P["ffoot"]), (P["shoulder"], P["felbow"]), (P["felbow"], P["fhand"])]
        for a, b in back:                      # back limbs a little darker, so the body reads in depth
            _line(img, a, b, edge, th + rim)
        _circle(img, P["bhand"], th * 0.75 + rim / 2, edge)
        for a, b in back:
            _line(img, a, b, dark if sum(color) >= 200 else tuple(min(255, v + 45) for v in color), th)
        _circle(img, P["bhand"], th * 0.75, dark if sum(color) >= 200 else tuple(min(255, v + 45) for v in color))
        _line(img, P["hip"], P["neck"], edge, int(th * 1.25) + rim)
        for a, b in front:
            _line(img, a, b, edge, th + rim)
        _circle(img, P["fhand"], th * 0.75 + rim / 2, edge)
        _line(img, P["hip"], P["neck"], color, int(th * 1.25))
        for a, b in front:
            _line(img, a, b, color, th)
        _circle(img, P["fhand"], th * 0.75, color)
        self._head(img, P["head"], color, skin, ink, face, mouth)

    def _head(self, img, hc, color, skin, ink, face, mouth):
        r, f, c = self.r, self.facing, self.char
        tilt = self.p["tilt"] * f
        acc = c["accessory"]
        if acc == "hair":
            spikes = [(hc[0] + r * math.cos(math.radians(a)), hc[1] - r * math.sin(math.radians(a)) * 1.0) for a in (200, 160, 130, 100, 70, 40, -20)]
            pts = []
            for k, (sx, sy) in enumerate(spikes):
                pts.append((sx, sy))
                if k < len(spikes) - 1:
                    a = math.radians((200, 160, 130, 100, 70, 40, -20)[k] - 15)
                    pts.append((hc[0] + r * 1.45 * math.cos(a), hc[1] - r * 1.45 * math.sin(a)))
            _poly(img, pts, (40, 30, 26))
        _circle(img, hc, r, skin)
        _circle(img, hc, r, ink, max(3, int(r * 0.08)))
        # the face looks the way the character faces
        ex = hc[0] + f * r * 0.28
        eye_y = hc[1] - r * 0.12 + tilt * 0.3
        gap = r * 0.34
        eyes = [(ex - gap, eye_y), (ex + gap, eye_y)]
        if face == "cool" or acc == "glasses":
            for e in eyes:
                _ellipse(img, e, (r * 0.24, r * 0.18), 0, 0, 360, (20, 20, 26))
            _line(img, eyes[0], eyes[1], (20, 20, 26), max(3, int(r * 0.07)))
        else:
            size = r * (0.17 if face in ("surprised", "scared") else 0.13)
            for e in eyes:
                _circle(img, e, size, (250, 250, 250) if face in ("surprised", "scared") else ink)
                if face in ("surprised", "scared"):
                    _circle(img, (e[0] + f * size * 0.25, e[1]), size * 0.5, ink)
        brow = max(3, int(r * 0.07))
        if face == "angry":
            _line(img, (eyes[0][0] - r * 0.15, eye_y - r * 0.32), (eyes[0][0] + r * 0.12, eye_y - r * 0.2), ink, brow)
            _line(img, (eyes[1][0] - r * 0.12, eye_y - r * 0.2), (eyes[1][0] + r * 0.15, eye_y - r * 0.32), ink, brow)
        elif face in ("sad", "scared"):
            _line(img, (eyes[0][0] - r * 0.15, eye_y - r * 0.22), (eyes[0][0] + r * 0.12, eye_y - r * 0.32), ink, brow)
            _line(img, (eyes[1][0] - r * 0.12, eye_y - r * 0.32), (eyes[1][0] + r * 0.15, eye_y - r * 0.22), ink, brow)
        elif face == "surprised":
            for e in eyes:
                _ellipse(img, (e[0], e[1] - r * 0.34), (r * 0.14, r * 0.06), 0, 200, 340, ink, brow)
        mx, my = ex, hc[1] + r * 0.42
        if mouth > 0.05:
            _ellipse(img, (mx, my), (r * 0.2, r * (0.06 + 0.18 * mouth)), 0, 0, 360, (90, 20, 30))
        elif face in ("happy", "cool"):
            _ellipse(img, (mx, my - r * 0.1), (r * 0.26, r * 0.18), 0, 15, 165, ink, max(3, int(r * 0.07)))
        elif face in ("sad", "scared"):
            _ellipse(img, (mx, my + r * 0.08), (r * 0.22, r * 0.14), 0, 200, 340, ink, max(3, int(r * 0.07)))
        elif face == "surprised":
            _ellipse(img, (mx, my), (r * 0.12, r * 0.15), 0, 0, 360, (90, 20, 30))
        else:
            _line(img, (mx - r * 0.18, my), (mx + r * 0.18, my), ink, max(3, int(r * 0.07)))
        top = (hc[0], hc[1] - r)
        if acc == "cap":
            _ellipse(img, (hc[0], hc[1] - r * 0.35), (r * 1.02, r * 0.75), 0, 180, 360, color)
            _poly(img, [(hc[0], hc[1] - r * 0.42), (hc[0] + f * r * 1.55, hc[1] - r * 0.36), (hc[0] + f * r * 1.5, hc[1] - r * 0.22),
                        (hc[0], hc[1] - r * 0.24)], tuple(max(0, v - 50) for v in color))
        elif acc == "bow":
            bx, by = hc[0] - f * r * 0.55, hc[1] - r * 0.85
            _poly(img, [(bx, by), (bx - r * 0.5, by - r * 0.35), (bx - r * 0.5, by + r * 0.35)], (238, 90, 160))
            _poly(img, [(bx, by), (bx + r * 0.5, by - r * 0.35), (bx + r * 0.5, by + r * 0.35)], (238, 90, 160))
            _circle(img, (bx, by), r * 0.14, (200, 50, 120))
        elif acc == "headband":
            _ellipse(img, (hc[0], hc[1] - r * 0.45), (r * 1.0, r * 0.2), 0, 0, 360, (220, 40, 40))
            back = hc[0] - f * r
            _poly(img, [(back, hc[1] - r * 0.5), (back - f * r * 0.8, hc[1] - r * 0.15), (back - f * r * 0.7, hc[1] + r * 0.05)], (220, 40, 40))
        elif acc == "crown":
            pts = [(hc[0] - r * 0.7, top[1] + r * 0.2)]
            for k in range(5):
                x = hc[0] - r * 0.7 + k * r * 0.35
                pts += [(x, top[1] + r * 0.2), (x + r * 0.17, top[1] - r * 0.45)]
            pts += [(hc[0] + r * 0.7, top[1] + r * 0.2)]
            _poly(img, pts, (246, 196, 40), (170, 120, 10), 3)
        elif acc == "tophat":
            _poly(img, [(hc[0] - r * 0.62, hc[1] - r * 0.75), (hc[0] + r * 0.62, hc[1] - r * 0.75), (hc[0] + r * 0.55, hc[1] - r * 2.0),
                        (hc[0] - r * 0.55, hc[1] - r * 2.0)], (28, 28, 34))
            _ellipse(img, (hc[0], hc[1] - r * 0.75), (r * 1.05, r * 0.16), 0, 0, 360, (28, 28, 34))
            _poly(img, [(hc[0] - r * 0.6, hc[1] - r * 0.95), (hc[0] + r * 0.6, hc[1] - r * 0.95), (hc[0] + r * 0.6, hc[1] - r * 1.15),
                        (hc[0] - r * 0.6, hc[1] - r * 1.15)], (200, 40, 50))
        elif acc == "helmet":
            _ellipse(img, (hc[0], hc[1] - r * 0.1), (r * 1.12, r * 1.08), 0, 180, 360, (180, 188, 200))
            _ellipse(img, (hc[0], hc[1] - r * 0.1), (r * 1.12, r * 1.08), 0, 180, 360, (90, 96, 110), 4)


# ---- the places ------------------------------------------------------------------------------------------------------------
def _gradient(top, bottom, height=H):
    k = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None]
    col = (np.array(top, np.float32)[None, :] * (1 - k) + np.array(bottom, np.float32)[None, :] * k)
    return np.repeat(col[:, None, :], W, axis=1).astype(np.uint8)


def _cloud(img, x, y, s, color=(255, 255, 255)):
    for dx, dy, r in ((0, 0, 1.0), (0.9, 0.15, 0.8), (-0.9, 0.2, 0.75), (0.4, -0.45, 0.75), (-0.4, -0.35, 0.65)):
        _circle(img, (x + dx * s, y + dy * s), r * s, color)


def _tree(img, x, base, s, leaf=(60, 150, 70), trunk=(110, 74, 44)):
    _poly(img, [(x - s * 0.12, base), (x + s * 0.12, base), (x + s * 0.08, base - s * 1.1), (x - s * 0.08, base - s * 1.1)], trunk)
    for dx, dy, r in ((0, -1.45, 0.62), (-0.42, -1.15, 0.46), (0.42, -1.15, 0.46), (0, -1.95, 0.42)):
        _circle(img, (x + dx * s, base + dy * s), r * s, leaf)


def background(setting, seed=0):
    rnd = random.Random(f"{setting}:{seed}")
    g = GROUND
    if setting in ("park", "sky", "school"):
        img = _gradient((120, 190, 245), (205, 232, 250))
        _circle(img, (W * 0.82, H * 0.14), 70, (255, 228, 120))
        for _ in range(4):
            _cloud(img, rnd.uniform(80, W - 80), rnd.uniform(H * 0.08, H * 0.38), rnd.uniform(40, 70))
        if setting == "sky":
            for k in range(3):
                _ellipse(img, (W * (0.2 + 0.35 * k), g + 40), (W * 0.4, 160), 0, 180, 360, (110, 190, 110))
            img[g:] = (104, 180, 96)
        else:
            img[g - 4:] = (96, 172, 88)
            img[g + 60:] = (84, 156, 78)
            for x in (W * 0.12, W * 0.9):
                _tree(img, x, g + 2, rnd.uniform(170, 230))
            if setting == "school":
                _poly(img, [(W * 0.36, g), (W * 0.64, g), (W * 0.64, g - 330), (W * 0.36, g - 330)], (210, 92, 74))
                _poly(img, [(W * 0.33, g - 330), (W * 0.67, g - 330), (W * 0.5, g - 450)], (150, 60, 50))
                for k in range(3):
                    _poly(img, [(W * (0.39 + k * 0.08), g - 280), (W * (0.44 + k * 0.08), g - 280), (W * (0.44 + k * 0.08), g - 220),
                                (W * (0.39 + k * 0.08), g - 220)], (190, 226, 250))
    elif setting == "city":
        img = _gradient((255, 168, 112), (255, 226, 170))
        for k in range(9):
            bw, bh = rnd.uniform(110, 170), rnd.uniform(380, 900)
            x = -40 + k * 130
            shade = rnd.randint(70, 110)
            _poly(img, [(x, g), (x + bw, g), (x + bw, g - bh), (x, g - bh)], (shade, shade - 10, shade + 25))
            for wy in range(int(g - bh + 30), g - 60, 60):
                for wx in range(int(x + 18), int(x + bw - 30), 40):
                    if rnd.random() < 0.6:
                        cv2.rectangle(img, (wx, wy), (wx + 18, wy + 26), (255, 222, 140), -1)
        img[g:] = (70, 72, 80)
        for x in range(0, W, 140):
            cv2.rectangle(img, (x, g + 120), (x + 70, g + 132), (236, 220, 140), -1)
    elif setting in ("room", "studio"):
        if setting == "studio":
            img = _gradient((48, 52, 92), (120, 84, 150))
            _ellipse(img, (W / 2, g + 10), (W * 0.42, 70), 0, 0, 360, (150, 120, 190))
        else:
            img = _gradient((245, 226, 196), (232, 206, 170))
            cv2.rectangle(img, (int(W * 0.58), int(H * 0.28)), (int(W * 0.9), int(H * 0.5)), (140, 100, 70), -1)
            cv2.rectangle(img, (int(W * 0.6), int(H * 0.29)), (int(W * 0.88), int(H * 0.49)), (150, 205, 245), -1)
            cv2.rectangle(img, (int(W * 0.1), int(H * 0.32)), (int(W * 0.3), int(H * 0.44)), (120, 80, 60), 10)
            img[g:] = (176, 124, 80)
            for x in range(0, W, 180):
                cv2.line(img, (x, g), (x - 120, H), (150, 104, 66), 4, cv2.LINE_AA)
        if setting == "studio":
            img[g + 80:] = (40, 36, 60)
    elif setting in ("space", "night"):
        img = _gradient((8, 10, 32), (40, 30, 90) if setting == "space" else (30, 50, 110))
        for _ in range(140):
            _circle(img, (rnd.uniform(0, W), rnd.uniform(0, g - 100)), rnd.uniform(1.2, 3.5), (255, 255, 240))
        if setting == "space":
            _circle(img, (W * 0.25, H * 0.2), 120, (230, 140, 80))
            _ellipse(img, (W * 0.25, H * 0.2), (190, 40), -15, 0, 360, (250, 200, 150), 8)
            img[g:] = (150, 150, 160)
            for _ in range(8):
                _ellipse(img, (rnd.uniform(0, W), rnd.uniform(g + 40, H - 40)), (rnd.uniform(40, 90), 18), 0, 0, 360, (120, 120, 132))
        else:
            _circle(img, (W * 0.8, H * 0.13), 70, (250, 246, 220))
            for k in range(6):
                x = k * 190 - 20
                hh = rnd.uniform(200, 320)
                _poly(img, [(x, g), (x + 160, g), (x + 160, g - hh), (x + 80, g - hh - 90), (x, g - hh)], (36, 40, 70))
                cv2.rectangle(img, (int(x + 55), int(g - hh + 40)), (int(x + 100), int(g - hh + 90)), (255, 214, 110), -1)
            img[g:] = (36, 60, 50)
    elif setting == "forest":
        img = _gradient((150, 210, 190), (210, 236, 210))
        for k in range(10):
            _tree(img, rnd.uniform(0, W), g + rnd.uniform(-30, 10), rnd.uniform(190, 300), leaf=(40, rnd.randint(110, 150), 60))
        img[g:] = (70, 130, 64)
    elif setting == "beach":
        img = _gradient((110, 200, 250), (210, 240, 252))
        _circle(img, (W * 0.2, H * 0.15), 80, (255, 220, 100))
        img[int(g - 160):g] = (40, 150, 210)
        for x in range(0, W, 90):
            _ellipse(img, (x + 45, g - 160), (45, 12), 0, 180, 360, (230, 245, 255), 4)
        img[g:] = (240, 214, 150)
    elif setting == "arena":
        img = _gradient((30, 20, 40), (90, 40, 60))
        for _ in range(500):
            _circle(img, (rnd.uniform(0, W), rnd.uniform(H * 0.35, g - 60)), rnd.uniform(6, 11),
                    (rnd.randint(60, 200), rnd.randint(60, 200), rnd.randint(60, 200)))
        _poly(img, [(W * 0.3, 0), (W * 0.7, 0), (W * 0.95, g), (W * 0.05, g)], (90, 70, 100))
        img[g:] = (60, 110, 180)
        cv2.line(img, (0, g + 6), (W, g + 6), (240, 240, 240), 10, cv2.LINE_AA)
    else:   # snow
        img = _gradient((190, 210, 235), (235, 242, 250))
        for x in (W * 0.15, W * 0.85):
            _poly(img, [(x - 130, g), (x + 130, g), (x, g - 420)], (40, 110, 70))
            _poly(img, [(x - 110, g - 150), (x + 110, g - 150), (x, g - 470)], (50, 125, 80))
        img[g:] = (246, 248, 252)
    return np.ascontiguousarray(img)


# ---- effects and the camera ------------------------------------------------------------------------------------------------
def _burst(img, c, t_since, s=1.0):
    k = min(t_since / 0.25, 1.0)
    r1, r2 = (90 + 90 * k) * s, (40 + 40 * k) * s
    pts = []
    for i in range(16):
        a = math.pi * 2 * i / 16 + 0.2
        r = r1 if i % 2 == 0 else r2
        pts.append((c[0] + r * math.cos(a), c[1] + r * math.sin(a)))
    _poly(img, pts, (255, 236, 90), (240, 120, 30), 6)
    _poly(img, [(c[0] + (x - c[0]) * 0.45, c[1] + (y - c[1]) * 0.45) for x, y in pts], (255, 255, 240))


def _effect(img, kind, t, rnd_seed, figures):
    rnd = random.Random(rnd_seed)
    if kind == "rain":
        for _ in range(160):
            x, y0, sp = rnd.uniform(0, W), rnd.uniform(0, H), rnd.uniform(900, 1300)
            y = (y0 + sp * t) % H
            cv2.line(img, (int(x), int(y)), (int(x - 6), int(y + 34)), (170, 190, 230), 3, cv2.LINE_AA)
    elif kind == "snow":
        for _ in range(130):
            x0, y0, sp, r = rnd.uniform(0, W), rnd.uniform(0, H), rnd.uniform(60, 160), rnd.uniform(4, 9)
            y = (y0 + sp * t) % H
            _circle(img, (x0 + 20 * math.sin(t * 1.5 + x0), y), r, (255, 255, 255))
    elif kind == "confetti":
        for _ in range(120):
            x0, y0, sp = rnd.uniform(0, W), rnd.uniform(-H, 0), rnd.uniform(250, 520)
            y = (y0 + sp * t) % (H + 60) - 30
            a = t * rnd.uniform(3, 8)
            col = rnd.choice([(240, 80, 80), (80, 160, 240), (250, 210, 60), (90, 200, 120), (230, 110, 200)])
            dx, dy = 12 * math.cos(a), 7 * math.sin(a)
            _poly(img, [(x0 - dx, y - dy), (x0 + dy, y - dx), (x0 + dx, y + dy), (x0 - dy, y + dx)], col)
    elif kind == "sparkle":
        for _ in range(18):
            x, y, ph = rnd.uniform(60, W - 60), rnd.uniform(H * 0.1, GROUND - 100), rnd.uniform(0, 6.28)
            s = 16 + 14 * max(0.0, math.sin(t * 3 + ph))
            _poly(img, [(x, y - s), (x + s * 0.25, y - s * 0.25), (x + s, y), (x + s * 0.25, y + s * 0.25), (x, y + s),
                        (x - s * 0.25, y + s * 0.25), (x - s, y), (x - s * 0.25, y - s * 0.25)], (255, 240, 150))
    elif kind == "hearts":
        for _ in range(12):
            x0, y0, sp = rnd.uniform(80, W - 80), rnd.uniform(0, H), rnd.uniform(80, 160)
            y = (y0 - sp * t) % H
            s = rnd.uniform(18, 30)
            _circle(img, (x0 - s * 0.5, y), s * 0.55, (236, 70, 110))
            _circle(img, (x0 + s * 0.5, y), s * 0.55, (236, 70, 110))
            _poly(img, [(x0 - s * 1.03, y + s * 0.15), (x0 + s * 1.03, y + s * 0.15), (x0, y + s * 1.3)], (236, 70, 110))
    elif kind == "speed":
        for f in figures:
            if f.p.get("_moving"):
                hip = f.pts["hip"]
                for k in range(6):
                    y = hip[1] - f.h * 0.4 + k * f.h * 0.16
                    x = hip[0] - f.facing * (f.h * 0.35 + 30 * k % 70)
                    cv2.line(img, (int(x), int(y)), (int(x - f.facing * (160 + 40 * (k % 3))), int(y)), (255, 255, 255), 6, cv2.LINE_AA)


def _camera(img, kind, t, length, shake):
    m = np.float32([[1, 0, 0], [0, 1, 0]])
    zoom = 1.0
    if kind == "zoom_in":
        zoom = 1.0 + 0.10 * _ease(t / max(length, 0.1))
    elif kind == "zoom_out":
        zoom = 1.10 - 0.10 * _ease(t / max(length, 0.1))
    dx = dy = 0.0
    if kind == "pan":
        zoom = 1.06
        dx = -40 + 80 * (t / max(length, 0.1))
    if kind == "shake":
        shake = max(shake, 0.35)
    if shake:
        dx += 14 * shake * math.sin(t * 61)
        dy += 10 * shake * math.cos(t * 47)
    if zoom == 1.0 and not dx and not dy:
        return img
    cx, cy = W / 2, GROUND - H * 0.18
    m = np.float32([[zoom, 0, (1 - zoom) * cx + dx], [0, zoom, (1 - zoom) * cy + dy]])
    return cv2.warpAffine(img, m, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


# ---- a scene, frame by frame -----------------------------------------------------------------------------------------------
def frames(plan, index, seconds, talk_from=0.0, talk_to=0.0):
    """Yield every frame (RGB arrays) of scene `index`, `seconds` long. The speaker's mouth moves while the voice plays."""
    scene, cast = plan["scenes"][index], plan["characters"]
    bg = background(scene["setting"], seed=index)
    n = max(1, int(round(seconds * FPS)))
    others = {a["who"]: PLACES[a["to"]] * W for a in scene["actors"]}
    hits = {}
    for k in range(n):
        t = k / FPS
        img = bg.copy()
        figures = []
        for a in scene["actors"]:
            char = cast[a["who"]]
            x0, x1 = PLACES[a["from"]] * W, PLACES[a["to"]] * W
            travel = abs(x1 - x0) > 1
            span = seconds * (0.55 if a["action"] == "run" else 0.75)
            u = _ease(t / span) if travel else 1.0
            moving = travel and t < span
            x = x0 + (x1 - x0) * u
            if travel:
                facing = 1 if x1 > x0 else -1
            else:
                near = [ox for w, ox in others.items() if w != a["who"]]
                facing = (1 if near[0] > x else -1) if near else (1 if x < W / 2 else -1)
            action = a["action"] if (moving or a["action"] not in MOVING) else ("talk" if scene["speaker"] == a["who"] else "idle")
            if travel and not moving and action in MOVING:
                action = "idle"
            p = pose(action, t + a["who"] * 0.37, moving=moving and action not in MOVING)
            p["_moving"] = moving
            fig = Figure(char, x, p, facing)
            figures.append((a, fig))
            hp = fig.hit_point()
            if hp and (a["who"] not in hits or t - hits[a["who"]][1] > 0.4):
                hits[a["who"]] = (hp, t)
        if scene["effect"] in ("rain", "snow"):
            _effect(img, scene["effect"], t, index, [f for _, f in figures])
        if scene["effect"] == "speed":
            _effect(img, "speed", t, index, [f for _, f in figures])
        for a, fig in sorted(figures, key=lambda af: af[1].h):
            speaking = scene["speaker"] == a["who"] and talk_from <= t <= talk_to
            mouth = abs(math.sin(2 * math.pi * 4.5 * t)) if speaking else 0.0
            fig.draw(img, face=a["face"], mouth=mouth, t=t)
        shake = 0.0
        for who, (hp, at) in hits.items():
            since = t - at
            if 0 <= since < 0.3:
                _burst(img, hp, since)
                shake = max(shake, 1.0 - since / 0.3)
        if scene["effect"] in ("confetti", "sparkle", "hearts"):
            _effect(img, scene["effect"], t, index, [f for _, f in figures])
        yield _camera(img, scene["camera"], t, seconds, shake)


def render_scene(plan, index, seconds, out_path, talk_from=0.0, talk_to=0.0):
    """Draw scene `index` into a silent 1080x1920 mp4 of exactly `seconds`."""
    cmd = [media.ffmpeg_exe(), "-hide_banner", "-nostdin", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", "-y", out_path]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    try:
        for frame in frames(plan, index, seconds, talk_from, talk_to):
            proc.stdin.write(frame.tobytes())
        proc.stdin.close()
        err = proc.stderr.read().decode("utf-8", "replace")
        if proc.wait(timeout=600) != 0:
            raise RuntimeError("Could not encode the animation: " + err.strip()[-160:])
    except BaseException:
        proc.kill()
        raise
    return out_path


def still(plan, index=0, at=0.6):
    """One frame of a scene, as a picture: for previews and tests."""
    seconds = max(at + 0.1, 1.0)
    for k, frame in enumerate(frames(plan, index, seconds)):
        if k >= int(at * FPS):
            return frame
    return frame
