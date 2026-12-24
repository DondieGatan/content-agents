"""Puppets: picture-book characters that really move, on their own animated backgrounds, made on this computer.

A character is drawn once as one picture on a flat green screen (front view, arms held a little out, see ART_PROMPT). It is cut out
(key_out), joints are found from its shape (joints), and every frame the picture is bent around those joints (Rig.frame): the head
nods and tilts, the arms wave, cheer and swing, the legs step, the body hops, sways and squashes. The place is a second picture with
nobody in it, drifting slowly under twinkling stars and floating light. Scenes join with an eased cross-fade that carries both scenes
on moving (Scene.transition), so a cut is never a jump.

Nothing here is a video model: there is no GPU for one. It is cut-out puppetry, the way many cartoons for little ones are made, and
it is honest about what it can do: the actions in ACTIONS, no more."""
import math
import os
import random
import subprocess

import cv2
import numpy as np

from . import media
from .montage import FPS, H, W

STYLE = ("Pixar-style 3D animated film still, cute expressive cartoon characters with big shiny eyes, soft cinematic lighting, "
         "vibrant colours, highly detailed, no text, no watermark")
ART_PROMPT = (STYLE + ". Full body front view of {look}, standing straight and facing the camera with a happy smile, both arms held a "
              "little away from the body with open hands, feet slightly apart, character centered, on a perfectly flat solid bright green "
              "chroma key background, no floor, no shadow, no props")
PLACE_PROMPT = ("Pixar-style 3D animated film background, soft cinematic lighting, vibrant colours, highly detailed, vertical 9:16 "
                "composition, no text, no watermark, completely empty of people and characters. {place}. A wide clear empty area of floor "
                "or ground in the lower foreground")
ACTIONS = ("idle", "wave", "cheer", "dance", "point", "bounce", "sleepy", "count", "clap", "tiptoe")
EFFECTS = ("none", "sparkle", "dust", "glow")
MOVES = ("drift", "push_in", "pull_out", "pan_left", "pan_right")
FEET_Y, WIDTH_AT_ONE = 0.86, 0.46         # where the feet stand (fraction of the height) and the character's height as a share of the frame
TRANSITION = 0.55                          # seconds of cross-fade at the start of every scene but the first


# ---- cutting a character out of its green screen --------------------------------------------------------------------------
def key_out(bgr: np.ndarray) -> np.ndarray:
    """RGBA (uint8) of a character on a flat colour: the colour the picture's edge is, kept only where it touches the edge or is a
    gap seen through the body (between the legs, beside a pigtail). Chroma only, so the darker floor shadow goes with it."""
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
    h, w = bgr.shape[:2]
    ref = np.median(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]), axis=0)
    dist = np.linalg.norm(lab[:, :, 1:] - ref[1:], axis=2)
    _, lbl = cv2.connectedComponents((dist < 30).astype(np.uint8), connectivity=4)
    touch = set(np.unique(np.concatenate([lbl[0], lbl[-1], lbl[:, 0], lbl[:, -1]]))) - {0}
    bg = np.isin(lbl, list(touch))
    n, lbl2, stats, _ = cv2.connectedComponentsWithStats((dist < 22).astype(np.uint8), connectivity=4)
    for k in range(1, n):
        if stats[k, cv2.CC_STAT_AREA] >= 100:
            bg |= lbl2 == k
    edge = (cv2.dilate(bg.astype(np.uint8), np.ones((7, 7), np.uint8)) > 0) & ~bg
    alpha = np.ones((h, w), np.float32)
    alpha[bg] = 0
    alpha[edge] = np.clip((dist - 16) / (40 - 16), 0, 1)[edge]
    alpha = cv2.GaussianBlur(alpha, (0, 0), 0.8)
    rgb = bgr[:, :, ::-1].astype(np.float32)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    rgb[..., 1] = np.minimum(g, 0.78 * r + 0.22 * b + 8)        # no green left over from the screen
    warm = (r - b) > 40                                          # skin, orange cloth: green never exceeds 0.82 of red there (a green bounce is not their colour)
    rgb[..., 1] = np.where(warm, np.minimum(rgb[..., 1], np.where(b < 0.45 * r, 0.72, 0.84) * r), rgb[..., 1])
    return np.dstack([rgb, alpha * 255]).clip(0, 255).astype(np.uint8)


# ---- the rig --------------------------------------------------------------------------------------------------------------
def _rot(deg, pivot):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, pivot[0] - c * pivot[0] + s * pivot[1]], [s, c, pivot[1] - s * pivot[0] - c * pivot[1]], [0, 0, 1]])


def _seg_dist(px, py, a, b):
    ax, ay, bx, by = a[0], a[1], b[0], b[1]
    dx, dy = bx - ax, by - ay
    t = np.clip(((px - ax) * dx + (py - ay) * dy) / max(dx * dx + dy * dy, 1e-6), 0, 1)
    return np.hypot(px - (ax + t * dx), py - (ay + t * dy))


def joints(alpha: np.ndarray) -> dict:
    """Where the neck, shoulders, elbows, hands and hips are, from the silhouette of a character standing with its arms a little out."""
    ys, xs = np.where(alpha > 128)
    top, bottom = ys.min(), ys.max()
    hc = float(bottom - top)
    row = lambda y: np.where(alpha[int(y)] > 128)[0]
    head = row(top + 0.30 * hc)
    cx = float(np.median(head)) if len(head) else float(xs.mean())
    j = {"top": float(top), "bottom": float(bottom), "cx": cx, "height": hc, "neck": (cx, top + 0.34 * hc)}
    band = [(y, row(y)) for y in range(int(top + 0.42 * hc), int(top + 0.78 * hc), 3)]
    band = [(y, r) for y, r in band if len(r)]
    left = min(band, key=lambda yr: yr[1].min())
    right = max(band, key=lambda yr: yr[1].max())
    for side, sign, (y, r) in (("L", -1, left), ("R", 1, right)):
        tip = (float(r.min() if sign < 0 else r.max()), float(y))
        shoulder = (cx + sign * 0.104 * hc, top + 0.40 * hc)
        elbow = (shoulder[0] + 0.36 * (tip[0] - shoulder[0]), shoulder[1] + 0.36 * (tip[1] - shoulder[1]))
        j[side] = {"shoulder": shoulder, "elbow": elbow, "hand": tip}
    j["hips"] = {"L": (cx - 0.071 * hc, top + 0.68 * hc), "R": (cx + 0.071 * hc, top + 0.68 * hc)}
    j["feet"] = (cx, float(bottom))
    return j


def _smooth(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


PARTS = ("legL", "legR", "torso", "armL2", "armR2", "armL1", "armR1", "head")      # drawn in this order, the last on top


class Rig:
    """A character cut into parts (legs, body, forearms, upper arms, head) that turn about the joints and overlap where they meet."""

    def __init__(self, rgba: np.ndarray, pad: int = 170):
        ys, xs = np.where(rgba[..., 3] > 8)
        y0, y1, x0, x1 = ys.min() - pad, ys.max() + pad, xs.min() - pad, xs.max() + pad
        padded = np.zeros((y1 - y0, x1 - x0, 4), np.uint8)
        sy0, sx0, sy1, sx1 = max(y0, 0), max(x0, 0), min(y1, rgba.shape[0]), min(x1, rgba.shape[1])
        padded[sy0 - y0:sy1 - y0, sx0 - x0:sx1 - x0] = rgba[sy0:sy1, sx0:sx1]
        rgba = padded
        self.h, self.w = rgba.shape[:2]
        a = rgba[..., 3:4].astype(np.float32) / 255.0
        pre = np.concatenate([rgba[..., :3].astype(np.float32) * a, a * 255.0], axis=2)          # premultiplied: no halo when turned
        j = self.j = joints(rgba[..., 3])
        yy, xx = np.mgrid[0:self.h, 0:self.w].astype(np.float32)
        neck_y, cx = j["neck"][1], j["cx"]
        hip_y = j["hips"]["L"][1]
        hipmid = self.hipmid = (cx, hip_y)
        d_torso = _seg_dist(xx, yy, j["neck"], hipmid)
        masks = {"head": _smooth(1 - (yy - (neck_y + 2)) / 16.0)}
        own = {}
        for side in ("L", "R"):
            sh, el, hd = j[side]["shoulder"], j[side]["elbow"], j[side]["hand"]
            solid = rgba[int(hip_y) - 15, :, 3] > 128                              # the body's edge at the waist: the arm is what lies outside the line from the shoulder to here
            x_ = int(cx)
            step = 1 if side == "R" else -1
            gap = 0
            edge = float(x_)
            while 0 < x_ < len(solid) - 1 and gap < 4:                              # walk out from the middle until the picture is empty (the hand hangs apart from the hem)
                x_ += step
                if solid[x_]:
                    edge, gap = float(x_), 0
                else:
                    gap += 1
            dx_, dy_ = edge - sh[0], (hip_y - 15) - sh[1]
            nrm = math.hypot(dx_, dy_)
            nx_, ny_ = dy_ / nrm, -dx_ / nrm
            if (nx_ > 0) != (side == "R"):
                nx_, ny_ = -nx_, -ny_
            sd = (xx - sh[0]) * nx_ + (yy - sh[1]) * ny_                           # how far outside the body's side line
            mine = _smooth(sd / 16.0 + 0.5) * _smooth((yy - (neck_y + 16)) / 20.0)
            ux, uy = hd[0] - el[0], hd[1] - el[1]
            norm = math.hypot(ux, uy)
            beyond = ((xx - el[0]) * ux + (yy - el[1]) * uy) / norm          # how far past the elbow, along the forearm
            lower = _smooth(beyond / 26.0 + 0.5)
            masks[f"arm{side}2"], masks[f"arm{side}1"] = mine * lower, mine * (1 - lower)
            own[side] = mine
        owned = np.maximum(own["L"], own["R"])
        shoulders = np.zeros_like(owned)
        for side in ("L", "R"):
            sh = j[side]["shoulder"]
            shoulders = np.maximum(shoulders, _smooth((64 - np.hypot(xx - sh[0], yy - sh[1])) / 22.0))   # the body keeps a patch under each shoulder
        masks["torso"] = np.clip(1 - owned * (1 - shoulders), 0, 1) * _smooth((yy - (neck_y - 6)) / 14.0) * _smooth((hip_y + 26 - yy) / 22.0)
        low = _smooth((yy - (hip_y - 34)) / 22.0)
        masks["legL"] = low * _smooth((cx + 5 - xx) / 10.0)
        masks["legR"] = low * _smooth((xx - (cx - 5)) / 10.0)
        self.parts = {}
        for name in PARTS:
            layer = pre * masks[name][..., None]
            n_, lab_, st_, _ = cv2.connectedComponentsWithStats((layer[..., 3] > 10).astype(np.uint8), connectivity=8)
            if n_ > 2:                                   # one piece per part: stray specks left by the cut would float about
                keep = 1 + int(np.argmax(st_[1:, cv2.CC_STAT_AREA]))
                near = cv2.dilate((lab_ == keep).astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
                layer = layer * near[..., None]
            ys2, xs2 = np.where(layer[..., 3] > 2)
            if len(ys2):
                self.parts[name] = (layer[ys2.min():ys2.max() + 1, xs2.min():xs2.max() + 1].copy(), xs2.min(), ys2.min())

    def _matrices(self, a: dict):
        j = self.j
        torso = _rot(a.get("torso", 0.0), self.hipmid)
        m = {"torso": torso, "head": torso @ _rot(a.get("head", 0.0), j["neck"]),
             "legL": _rot(a.get("legL", 0.0), j["hips"]["L"]), "legR": _rot(a.get("legR", 0.0), j["hips"]["R"])}
        for side, sign in (("L", 1), ("R", -1)):
            up = torso @ _rot(sign * a.get(f"arm{side}1", 0.0), j[side]["shoulder"])
            m[f"arm{side}1"], m[f"arm{side}2"] = up, up @ _rot(sign * a.get(f"arm{side}2", 0.0), j[side]["elbow"])
        return m

    def frame(self, a: dict, scale: float, feet_x: float, feet_y: float, body: dict = None, flip: bool = False):
        """The character in this pose as a window of the canvas: (premultiplied RGBA float32, x0, y0), or None when it is off the canvas."""
        body = body or {}
        fx, fy = self.j["feet"]
        sx, sy = scale * body.get("sx", 1.0), scale * body.get("sy", 1.0)
        ang = math.radians(body.get("rot", 0.0))
        cx, cy = feet_x + body.get("dx", 0.0), feet_y + body.get("dy", 0.0)
        mirror = -1.0 if flip else 1.0
        m = np.array([[sx * mirror * math.cos(ang), -sy * math.sin(ang), 0], [sx * mirror * math.sin(ang), sy * math.cos(ang), 0], [0, 0, 1]])
        m[0, 2], m[1, 2] = cx - (m[0, 0] * fx + m[0, 1] * fy), cy - (m[1, 0] * fx + m[1, 1] * fy)       # picture -> canvas
        corners = np.array([[0, 0, 1], [self.w, 0, 1], [0, self.h, 1], [self.w, self.h, 1]], dtype=np.float64) @ m.T
        x0, y0 = int(max(corners[:, 0].min(), -40)), int(max(corners[:, 1].min(), -40))
        x1, y1 = int(min(corners[:, 0].max(), W + 40)), int(min(corners[:, 1].max(), H + 40))
        if x1 <= x0 or y1 <= y0:
            return None
        win = np.zeros((y1 - y0, x1 - x0, 4), np.float32)
        move = self._matrices(a)
        for name in PARTS:
            if name not in self.parts:
                continue
            img, px, py = self.parts[name]
            full = m @ move[name] @ np.array([[1, 0, px], [0, 1, py], [0, 0, 1]], dtype=np.float64)       # this part's own pixels -> canvas
            full[0, 2] -= x0
            full[1, 2] -= y0
            ih, iw = img.shape[:2]
            box = np.array([[0, 0, 1], [iw, 0, 1], [0, ih, 1], [iw, ih, 1]], dtype=np.float64) @ full.T      # where this part lands
            bx0, by0 = max(int(box[:, 0].min()) - 1, 0), max(int(box[:, 1].min()) - 1, 0)
            bx1, by1 = min(int(box[:, 0].max()) + 2, x1 - x0), min(int(box[:, 1].max()) + 2, y1 - y0)
            if bx1 <= bx0 or by1 <= by0:
                continue
            local = full.copy()
            local[0, 2] -= bx0
            local[1, 2] -= by0
            layer = cv2.warpAffine(img, local[:2], (bx1 - bx0, by1 - by0), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
            region = win[by0:by1, bx0:bx1]
            region[...] = layer + region * (1 - layer[..., 3:4] / 255.0)
        return win, x0, y0


# ---- what each action does to the joints -----------------------------------------------------------------------------------
def _wave(t, hz, phase=0.0):
    return math.sin(2 * math.pi * hz * t + phase)


def _idle(t):
    """Standing and breathing: a slow rise and fall, a little weight shift, a head that looks around, arms that hang and drift."""
    br = _wave(t, 0.27)
    a = {"armL1": -14 + 2.0 * _wave(t, 0.19, 1.0) + 1.0 * br, "armR1": -14 + 2.0 * _wave(t, 0.23, 2.1) - 1.0 * br, "armL2": 3.0 * _wave(t, 0.21), "armR2": -3.0 * _wave(t, 0.17, 0.7),
         "head": 2.4 * _wave(t, 0.13, 0.5) + 1.2 * _wave(t, 0.31), "torso": 1.1 * _wave(t, 0.11, 1.3)}
    b = {"sy": 1.0 + 0.008 * br, "sx": 1.0 - 0.004 * br, "dx": 5 * _wave(t, 0.11, 1.3)}
    return a, b


def _soft(x):
    """A smooth bump 0..1..0 with no sharp corner, for hops and steps."""
    return 0.5 - 0.5 * math.cos(2 * math.pi * (x % 1.0))


def _action(action: str, t: float):
    a, b = _idle(t)
    if action == "wave":
        k = 1.0
        a.update(armR1=108 + 5 * _wave(t, 0.4), armR2=20 * _wave(t, 1.5), head=-5 + 1.5 * _wave(t, 0.3), torso=2.0 + 1.0 * _wave(t, 0.3))
    elif action == "cheer":
        hop = _soft(t * 0.9)
        a.update(armL1=112 + 7 * _wave(t, 0.9), armR1=112 + 7 * _wave(t, 0.9, 0.7), armL2=10 * _wave(t, 1.8), armR2=10 * _wave(t, 1.8, 1.0), head=-3 + 2 * _wave(t, 0.45), torso=1.5 * _wave(t, 0.45))
        b.update(dy=-18 * hop, sy=1.0 + 0.02 * hop, sx=1.0 - 0.012 * hop)
    elif action == "dance":
        hop = _soft(t * 0.8)
        a.update(armL1=70 + 32 * _wave(t, 0.8), armR1=70 - 32 * _wave(t, 0.8), armL2=10 * _wave(t, 1.6), armR2=-10 * _wave(t, 1.6), head=5 * _wave(t, 0.4, 1.2), torso=4 * _wave(t, 0.4),
                 legL=4 * _wave(t, 0.4), legR=-4 * _wave(t, 0.4))
        b.update(dy=-14 * hop, rot=1.2 * _wave(t, 0.4), dx=10 * _wave(t, 0.4))
    elif action == "point":
        a.update(armR1=96 + 3 * _wave(t, 0.3), armR2=3 * _wave(t, 0.5), head=-7 + 1.5 * _wave(t, 0.2), torso=2.0)
    elif action == "bounce":
        hop = _soft(t * 0.9)
        a.update(armL1=-8 + 8 * _wave(t, 0.9), armR1=-8 - 8 * _wave(t, 0.9), head=2 * _wave(t, 0.45))
        b.update(dy=-12 * hop, sy=1.0 + 0.015 * hop)
    elif action == "sleepy":
        slow = _wave(t, 0.22)
        a.update(armL1=-24 + 2 * slow, armR1=-24 - 2 * slow, head=9 + 2.5 * slow, torso=2.5 * slow)
        b.update(sy=1.0 + 0.012 * slow, dy=2 * slow)
    elif action == "count":
        a.update(armR1=100 + 3 * _wave(t, 0.5), armR2=16 * _wave(t, 1.0), armL1=-16, head=-4 + 2 * _wave(t, 0.5), torso=1.5)
    elif action == "clap":
        c = 0.5 + 0.5 * _wave(t, 1.6)
        a.update(armL1=58 + 8 * c, armR1=58 + 8 * c, armL2=-70 + 18 * c, armR2=-70 + 18 * c, head=2 * _wave(t, 0.4))
        b.update(dy=-4 * _soft(t * 0.8))
    elif action == "tiptoe":
        st = _wave(t, 0.7)
        a.update(armL1=-6 + 7 * st, armR1=-6 - 7 * st, legL=5 * st, legR=-5 * st, torso=2.5 * st, head=2 * _wave(t, 0.35))
        b.update(dy=-5 * abs(st), dx=5 * _wave(t, 0.35))
    elif action == "stroll":
        st = _wave(t, 0.9)
        a.update(armL1=-12 + 11 * st, armR1=-12 - 11 * st, legL=7 * st, legR=-7 * st, torso=1.6 * st, head=1.5 * _wave(t, 0.45))
        b.update(dy=-6 * abs(st), dx=14 * _wave(t, 0.3))
    return a, b


def pose(action: str, t: float, beat: float = 0.6):
    """(angles, body) at time t: the action, eased in from standing still during the first half second so nothing jumps."""
    a, b = _action(action, t)
    if action == "idle":
        return a, b
    k = _soft(min(t / 1.0, 1.0) * 0.5)                     # 0 -> 1 over the first second, smooth at both ends
    ia, ib = _idle(t)
    out_a = {key: ia.get(key, 0.0) + (a.get(key, 0.0) - ia.get(key, 0.0)) * k for key in set(a) | set(ia)}
    out_b = {key: ib.get(key, 1.0 if key in ("sx", "sy") else 0.0) + (b.get(key, 1.0 if key in ("sx", "sy") else 0.0) - ib.get(key, 1.0 if key in ("sx", "sy") else 0.0)) * k
             for key in set(b) | set(ib)}
    return out_a, out_b


# ---- places ---------------------------------------------------------------------------------------------------------------
def cover(image_bgr: np.ndarray, over: float = 1.16) -> np.ndarray:
    ih, iw = image_bgr.shape[:2]
    k = max(W / iw, H / ih) * over
    return cv2.resize(image_bgr, (int(iw * k), int(ih * k)), interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)


def _ease(u):
    u = min(max(u, 0.0), 1.0)
    return u * u * (3 - 2 * u)


class Place:
    """An empty place picture that drifts, with stars that twinkle and soft lights that float up."""

    def __init__(self, image_bgr: np.ndarray, move: str = "drift", effect: str = "sparkle", seed: int = 1):
        self.big = cover(image_bgr)
        self.move, self.effect = move, effect
        rnd = random.Random(seed)
        top = 0.62 if effect == "sparkle" else 0.95
        self.sparks = [(rnd.uniform(0.04, 0.96), rnd.uniform(0.04, top), rnd.uniform(0, 6.28), rnd.uniform(0.5, 1.3), rnd.uniform(5, 15)) for _ in range(46)]
        self.motes = [(rnd.uniform(0, 1), rnd.uniform(0, 1), rnd.uniform(0.02, 0.07), rnd.uniform(2, 6), rnd.uniform(0, 6.28)) for _ in range(30)]
        small = cv2.resize(self.big, (24, 24), interpolation=cv2.INTER_AREA)
        self.tone = small.reshape(-1, 3).mean(axis=0)[::-1] / 255.0            # RGB average, to light the characters to match

    def frame(self, t: float, seconds: float) -> np.ndarray:
        u = t / max(seconds, 0.01)
        bh, bw = self.big.shape[:2]
        z = {"push_in": 1.0 + 0.09 * _ease(u), "pull_out": 1.09 - 0.09 * _ease(u)}.get(self.move, 1.02 + 0.03 * math.sin(u * 3.0))
        dx = {"pan_left": 70 * (1 - 2 * _ease(u)), "pan_right": -70 * (1 - 2 * _ease(u))}.get(self.move, 26 * math.sin(t * 0.55))
        dy = 12 * math.sin(t * 0.43 + 1.0)
        m = np.array([[z, 0, W / 2 + dx - z * bw / 2], [0, z, H / 2 + dy - z * bh / 2]], dtype=np.float32)
        img = cv2.warpAffine(self.big, m, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT).astype(np.float32)
        if self.effect in ("sparkle", "dust", "glow"):
            layer = np.zeros((H, W, 3), np.float32)
            if self.effect == "sparkle":
                for sx, sy, ph, sp, r in self.sparks:
                    a = max(0.0, math.sin(t * 1.8 * sp + ph)) ** 2
                    if a > 0.05:
                        x, y = int(sx * W + dx * 0.4), int(sy * H + dy * 0.4)
                        k = int(r * (0.5 + a))
                        cv2.line(layer, (x - k, y), (x + k, y), (255, 244, 190), 1, cv2.LINE_AA)
                        cv2.line(layer, (x, y - k), (x, y + k), (255, 244, 190), 1, cv2.LINE_AA)
                        cv2.circle(layer, (x, y), max(1, k // 4), (255, 250, 220), -1, cv2.LINE_AA)
                glow = cv2.GaussianBlur(layer, (0, 0), 5)
                img = np.clip(img + layer * 0.9 + glow * 0.7, 0, 255)
            else:
                for mx, my, sp, r, ph in self.motes:
                    y = (my - t * sp) % 1.0
                    x = mx + 0.015 * math.sin(t * 0.9 + ph)
                    a = 0.5 + 0.5 * math.sin(t * 1.4 + ph)
                    cv2.circle(layer, (int(x * W), int(y * H)), int(r * 2), (255, 236, 190), -1, cv2.LINE_AA)
                layer = cv2.GaussianBlur(layer, (0, 0), 4)
                img = np.clip(img + layer * (0.55 if self.effect == "dust" else 0.9), 0, 255)
        return img


def light_for(tone: np.ndarray) -> np.ndarray:
    """How a place tints a character standing in it: dim for a night scene, and a little of the place's colour."""
    lum = float(tone @ np.array([0.3, 0.59, 0.11]))
    k = 0.74 + 0.26 * min(lum / 0.5, 1.0)
    mix = 0.10
    return (1 - mix + mix * (tone / max(tone.max(), 1e-3))) * k


class Sprite:
    """A small thing that is not a person (a star with a face): it floats, sways and glows, and can drift from one place to another."""

    def __init__(self, rgba: np.ndarray):
        ys, xs = np.where(rgba[..., 3] > 8)
        rgba = rgba[ys.min():ys.max() + 1, xs.min():xs.max() + 1].copy()
        core = cv2.erode(rgba[..., 3], np.ones((7, 7), np.uint8))                    # keep the body, not the pale glow the picture drew round it
        rgba[..., 3] = (np.clip((cv2.GaussianBlur(core, (0, 0), 1.6).astype(np.float32) - 60) / 120.0, 0, 1) * 255).astype(np.uint8)
        a = rgba[..., 3:4].astype(np.float32) / 255.0
        self.pre = np.concatenate([rgba[..., :3].astype(np.float32) * a, a * 255.0], axis=2)

    def draw(self, img: np.ndarray, t: float, seconds: float, prop: dict):
        u = _ease(t / max(seconds, 0.01))
        x = prop["x"] + (prop.get("to_x", prop["x"]) - prop["x"]) * u
        y = prop["y"] + (prop.get("to_y", prop["y"]) - prop["y"]) * u
        glow = prop.get("glow", 1.0) + (prop.get("glow_to", prop.get("glow", 1.0)) - prop.get("glow", 1.0)) * u
        size = prop.get("size", 0.14) * H
        k = size / self.pre.shape[0]
        pulse = 1.0 + 0.05 * math.sin(t * 2.6) * glow
        ww, hh = max(int(self.pre.shape[1] * k * pulse), 2), max(int(size * pulse), 2)
        small = cv2.resize(self.pre, (ww, hh), interpolation=cv2.INTER_AREA)
        ang = 6.0 * math.sin(t * 1.3)
        cx, cy = x * W + 9 * math.sin(t * 0.9), y * H + 14 * math.sin(t * 1.7)
        rot = cv2.getRotationMatrix2D((ww / 2, hh / 2), ang, 1.0)
        rot[0, 2] += cx - ww / 2
        rot[1, 2] += cy - hh / 2
        x0, y0, x1, y1 = int(cx - ww), int(cy - hh), int(cx + ww), int(cy + hh)
        rot[0, 2] -= x0
        rot[1, 2] -= y0
        layer = cv2.warpAffine(small, rot, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR, borderValue=0)
        dim = 0.42 + 0.58 * glow
        ya, xa, yb, xb = max(y0, 0), max(x0, 0), min(y1, H), min(x1, W)
        if yb <= ya or xb <= xa:
            return
        layer = layer[ya - y0:yb - y0, xa - x0:xb - x0]
        halo = cv2.GaussianBlur(layer[..., 3], (0, 0), max(size * 0.12, 3)) / 255.0 * glow * 0.85
        region = img[ya:yb, xa:xb]
        region[...] = np.clip(region + halo[..., None] * np.array([120, 215, 255], np.float32), 0, 255)
        a = layer[..., 3:4] / 255.0
        region[...] = region * (1 - a) + (layer[..., :3][..., ::-1] * dim)


# ---- a scene ---------------------------------------------------------------------------------------------------------------
class Scene:
    def __init__(self, place: Place, actors: list, rigs: list, sprite: "Sprite" = None, prop: dict = None):
        """actors: [{"who": index into rigs, "action", "x": 0..1 across the frame, "scale": 1.0, "flip": bool, "late": seconds}]"""
        self.place, self.actors, self.rigs, self.sprite, self.prop = place, actors, rigs, sprite, prop
        self.light = light_for(place.tone)

    def frame(self, t: float, seconds: float, loud: float = 0.0) -> np.ndarray:
        """loud: how loud the voice is now (0..1): whoever is talking nods with it."""
        img = self.place.frame(t, seconds)
        order = sorted(self.actors, key=lambda a: a.get("y", 0.0))
        for a in order:
            rig = self.rigs[a["who"]]
            scale = a.get("scale", 1.0) * WIDTH_AT_ONE * H / rig.j["height"]
            fx, fy = a.get("x", 0.5) * W, a.get("y", FEET_Y) * H
            ang, body = pose(a.get("action", "idle"), t + a.get("late", 0.0))
            if a.get("talks") and loud > 0:
                ang["head"] = ang.get("head", 0.0) + 4.0 * loud * math.sin(t * 9.0)
                body["sy"] = body.get("sy", 1.0) * (1 + 0.012 * loud)
            if t < 0.45:                                 # steps in with a little bounce when the scene opens
                e = _ease(t / 0.45)
                body["dy"] = body.get("dy", 0.0) + (1 - e) * 60
                body["sx"] = body.get("sx", 1.0) * (0.92 + 0.08 * e)
            if getattr(rig, "ai", False):
                body = (pose(a["action"], t + a.get("late", 0.0))[1] if a.get("action") in ("stroll", "tiptoe", "bounce")
                        else _idle(t + a.get("late", 0.0))[1])    # the pictures carry the gestures: the body only breathes and sways
                out = rig.frame(a.get("action", "idle"), t + a.get("late", 0.0), scale, fx, fy, body, a.get("flip", False))
            else:
                out = rig.frame(ang, scale, fx, fy, body, a.get("flip", False))
            if out is None:
                continue
            win, x0, y0 = out
            hh, ww = win.shape[:2]
            ya, xa = max(y0, 0), max(x0, 0)
            yb, xb = min(y0 + hh, H), min(x0 + ww, W)
            if yb <= ya or xb <= xa:
                continue
            win = win[ya - y0:yb - y0, xa - x0:xb - x0]
            # a soft shadow on the floor under the feet, smaller and fainter while the character is in the air
            air = min(max(-body.get("dy", 0.0) / 60.0, 0.0), 1.0)
            rx, ry = int(rig.j["height"] * scale * 0.20 * (1 - 0.25 * air)), int(rig.j["height"] * scale * 0.028)
            sx0, sy0 = max(int(fx + body.get("dx", 0.0)) - rx - 60, 0), max(int(fy) - ry - 60, 0)
            sx1, sy1 = min(int(fx + body.get("dx", 0.0)) + rx + 60, W), min(int(fy) + ry + 60, H)
            if sx1 > sx0 and sy1 > sy0:
                sh = np.zeros((sy1 - sy0, sx1 - sx0), np.float32)
                cv2.ellipse(sh, (int(fx + body.get("dx", 0.0)) - sx0, int(fy - 6) - sy0), (rx, ry), 0, 0, 360, 1.0, -1, cv2.LINE_AA)
                sh = cv2.GaussianBlur(sh, (0, 0), 14) * (0.34 - 0.16 * air)
                img[sy0:sy1, sx0:sx1] *= (1 - sh)[..., None]
            region = img[ya:yb, xa:xb]
            alpha = win[..., 3:4] / 255.0
            lit = (win[..., :3] * self.light[None, None, :])[..., ::-1]         # the picture is RGB, the canvas BGR
            region[...] = region * (1 - alpha) + lit
        if self.sprite is not None and self.prop:
            self.sprite.draw(img, t, seconds, self.prop)
        return img


def render_clip(scene: Scene, seconds: float, out_path: str, previous: "Scene" = None, previous_seconds: float = 0.0, loud=None):
    """Writes one scene as an mp4 (1080x1920, FPS). With `previous` the first TRANSITION seconds cross-fade from it, which keeps
    moving for those seconds, with a gentle push, so one scene flows into the next."""
    n = max(1, int(round(seconds * FPS)))
    cmd = [media.ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "17", out_path]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for f in range(n):
            t = f / FPS
            level = loud[f] if loud and f < len(loud) else 0.0
            frame = scene.frame(t, seconds, level)
            if previous is not None and t < TRANSITION:
                e = _ease(t / TRANSITION)
                old = previous.frame(previous_seconds + t, previous_seconds + TRANSITION)
                zoom = 1.0 + 0.06 * e                      # the old scene pushes on and fades; the new one settles in
                m = np.array([[zoom, 0, W / 2 * (1 - zoom)], [0, zoom, H / 2 * (1 - zoom)]], dtype=np.float32)
                old = cv2.warpAffine(old, m, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
                frame = old * (1 - e) + frame * e
            proc.stdin.write(np.clip(frame, 0, 255).astype(np.uint8).tobytes())
    finally:
        proc.stdin.close()
        proc.wait()
    if proc.returncode != 0:
        raise RuntimeError("ffmpeg could not write the scene")


# ---- AI poses: the character drawn in each pose by the picture model, and blended from one pose to the next --------------------
POSE_TEXT = {
    "wave_mid": "waving hello, the right hand raised to shoulder height with the palm open, smiling",
    "wave": "waving hello with the right hand raised high next to the head, palm open, big happy smile",
    "wave_b": "waving hello with the right hand raised high next to the head and tilted a little outward, big happy smile, head tilted slightly",
    "cheer_mid": "both arms half raised out to the sides, knees slightly bent as if about to jump, excited smile",
    "cheer": "jumping with joy, both arms raised straight up in the air, mouth open in a big laugh",
    "point_mid": "right arm raised half way up pointing forward, curious look",
    "point": "pointing up at the sky with the right arm stretched up, looking up with wonder, mouth open",
    "clap": "clapping both hands together in front of the chest, big smile",
    "sleepy": "yawning with one hand covering the mouth, eyes closed, sleepy",
}
POSES = ("idle",) + tuple(POSE_TEXT)
POSE_PROMPT = (STYLE + ". Full body front view of the same character as image 0 ({look}), exactly the same face, hair and clothes, {pose}, "
               "standing, character centered, on a perfectly flat solid bright green chroma key background, no floor, no shadow, no props")
# action -> poses to move through: (pose, seconds held, seconds to blend into the next); the loop restarts at the index after the list
CYCLES = {
    "idle": ([("idle", 1.0, 0.0)], 0),
    "wave": ([("idle", 0.1, 0.30), ("wave_mid", 0.0, 0.22), ("wave", 0.05, 0.20), ("wave_b", 0.05, 0.20)], 2),
    "cheer": ([("idle", 0.1, 0.25), ("cheer_mid", 0.0, 0.20), ("cheer", 0.10, 0.28), ("cheer_mid", 0.0, 0.22)], 1),
    "dance": ([("idle", 0.1, 0.30), ("wave_mid", 0.0, 0.28), ("cheer_mid", 0.05, 0.28), ("wave", 0.05, 0.28), ("cheer_mid", 0.05, 0.28)], 1),
    "point": ([("idle", 0.2, 0.40), ("point_mid", 0.0, 0.25), ("point", 1.4, 0.45), ("point_mid", 0.3, 0.45)], 2),
    "clap": ([("idle", 0.1, 0.25), ("clap", 0.05, 0.16), ("idle", 0.05, 0.16)], 1),
    "sleepy": ([("idle", 0.3, 0.8), ("sleepy", 3.0, 0.8), ("idle", 1.5, 0.8)], 1),
}
CYCLES["count"], CYCLES["bounce"] = CYCLES["point"], CYCLES["cheer"]


def _flow(a, b):
    """Optical flow from picture a to picture b (both premultiplied RGB + alpha), measured at half size."""
    def grey(p):
        img = (p[0] + (1 - p[1][..., None]) * 128).clip(0, 255).astype(np.uint8)
        return cv2.cvtColor(cv2.resize(img, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2GRAY)
    f = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM).calc(grey(a), grey(b), None)
    return cv2.resize(f, (a[1].shape[1], a[1].shape[0]), interpolation=cv2.INTER_LINEAR) * 2.0


class PoseSet:
    """A character as a set of pictures, one per pose, all drawn by the picture model from the same reference."""

    def __init__(self, images: dict, pad: int = 60):
        self.poses, self.flows = {}, {}
        ref = None
        for name in POSES:
            if name not in images:
                continue
            rgba = key_out(images[name])
            ys, xs = np.where(rgba[..., 3] > 8)
            if ref is None:
                ref = {"bottom": ys.max(), "cx": float(np.median(xs[ys > ys.max() - 120])), "height": float(ys.max() - ys.min())}
            shift = [0.0, 0.0]
            if name not in ("cheer", "cheer_mid"):          # standing poses: feet on the same spot as the first picture (a jump is left in the air)
                low = xs[ys > ys.max() - 120]
                shift = [ref["cx"] - float(np.median(low)), float(ref["bottom"] - ys.max())]
            m = np.float32([[1, 0, shift[0]], [0, 1, shift[1]]])
            rgba = cv2.warpAffine(rgba, m, (rgba.shape[1], rgba.shape[0]), flags=cv2.INTER_LINEAR, borderValue=0)
            a = rgba[..., 3].astype(np.float32) / 255.0
            self.poses[name] = (rgba[..., :3].astype(np.float32) * a[..., None], a)
        if "idle" not in self.poses:
            raise ValueError("a character needs its standing picture")
        self.h, self.w = self.poses["idle"][1].shape
        self.height, self.cx, self.bottom = ref["height"], ref["cx"], float(ref["bottom"])
        self.j = {"height": self.height}
        self.ai = True

    def _pair(self, a, b):
        if (a, b) not in self.flows:
            self.flows[(a, b)] = (_flow(self.poses[a], self.poses[b]), _flow(self.poses[b], self.poses[a]))
        return self.flows[(a, b)]

    def state(self, action: str, t: float):
        """(pose a, pose b, blend 0..1) at time t of this action."""
        seq, loop = CYCLES.get(action, CYCLES["idle"])
        seq = [(p, h, m) for p, h, m in seq if p in self.poses] or CYCLES["idle"][0]
        if len(seq) == 1:
            return seq[0][0], seq[0][0], 0.0
        loop = min(loop, len(seq) - 1)
        intro = sum(h + m for _, h, m in seq[:loop])
        span = sum(h + m for _, h, m in seq[loop:])
        u = t if t < intro else intro + ((t - intro) % span)
        clock = 0.0
        order = list(range(len(seq)))
        for i in order[:loop] + order[loop:]:
            p, hold, move = seq[i]
            nxt = seq[i + 1][0] if i + 1 < len(seq) else seq[loop][0]
            if u < clock + hold:
                return p, p, 0.0
            if u < clock + hold + move:
                return p, nxt, _ease((u - clock - hold) / max(move, 1e-3))
            clock += hold + move
        return seq[-1][0], seq[-1][0], 0.0

    def frame(self, action: str, t: float, scale: float, feet_x: float, feet_y: float, body: dict = None, flip: bool = False):
        body = body or {}
        a, b, k = self.state(action, t)
        if a == b or k <= 0.0:
            rgb, al = self.poses[a]
        elif a == b:
            rgb, al = self.poses[a]
        else:
            (fab, fba) = self._pair(a, b)
            h, w = self.h, self.w
            xx, yy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
            pa, pb = self.poses[a], self.poses[b]
            ra = cv2.remap(np.dstack([pa[0], pa[1]]), xx + k * fba[..., 0], yy + k * fba[..., 1], cv2.INTER_LINEAR)
            rb = cv2.remap(np.dstack([pb[0], pb[1]]), xx + (1 - k) * fab[..., 0], yy + (1 - k) * fab[..., 1], cv2.INTER_LINEAR)
            mix = ra * (1 - k) + rb * k
            rgb, al = mix[..., :3], mix[..., 3]
        sx, sy = scale * body.get("sx", 1.0), scale * body.get("sy", 1.0)
        ang = math.radians(body.get("rot", 0.0))
        cx, cy = feet_x + body.get("dx", 0.0), feet_y + body.get("dy", 0.0)
        mirror = -1.0 if flip else 1.0
        m = np.array([[sx * mirror * math.cos(ang), -sy * math.sin(ang), 0], [sx * mirror * math.sin(ang), sy * math.cos(ang), 0], [0, 0, 1]])
        m[0, 2], m[1, 2] = cx - (m[0, 0] * self.cx + m[0, 1] * self.bottom), cy - (m[1, 0] * self.cx + m[1, 1] * self.bottom)
        corners = np.array([[0, 0, 1], [self.w, 0, 1], [0, self.h, 1], [self.w, self.h, 1]], dtype=np.float64) @ m.T
        x0, y0 = int(max(corners[:, 0].min(), -40)), int(max(corners[:, 1].min(), -40))
        x1, y1 = int(min(corners[:, 0].max(), W + 40)), int(min(corners[:, 1].max(), H + 40))
        if x1 <= x0 or y1 <= y0:
            return None
        m[0, 2] -= x0
        m[1, 2] -= y0
        src = np.dstack([rgb, al[..., None] * 255.0]).astype(np.float32)
        out = cv2.warpAffine(src, m[:2], (x1 - x0, y1 - y0), flags=cv2.INTER_AREA if scale < 0.9 else cv2.INTER_LINEAR, borderValue=0)
        return out, x0, y0


def pose_art(service, character: dict, folder: str) -> dict:
    """The pictures of one character in every pose, drawn once and kept. A pose the picture model cannot make is left out."""
    os.makedirs(folder, exist_ok=True)
    base = character_art(service, character, folder)
    images = {"idle": cv2.imdecode(np.frombuffer(base, np.uint8), cv2.IMREAD_COLOR)}
    for name, text in POSE_TEXT.items():
        path = os.path.join(folder, f"{_slug(character['look'])}_{name}.png")
        if not os.path.exists(path):
            try:
                data = service.free(POSE_PROMPT.format(look=character["look"], pose=text), reference=base) if hasattr(service, "free") else service.image(
                    POSE_PROMPT.format(look=character["look"], pose=text), reference=base)
            except Exception:
                continue
            with open(path, "wb") as f:
                f.write(data)
        images[name] = cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_COLOR)
    return images


# ---- a whole episode -------------------------------------------------------------------------------------------------------
def check_plan(raw, brand):
    """Keep only what puppets can use: 1 to 3 characters, 3 to 16 scenes, each with a line, a place and who does what. Or None."""
    from . import pictures
    from .toon import NAME, clean_say
    if not isinstance(raw, dict):
        return None
    title = " ".join(str(raw.get("title") or "").split())[:70]
    cast = []
    for i, c in enumerate((raw.get("characters") or [])[:3]):
        if isinstance(c, dict):
            look = " ".join(str(c.get("look") or "").split())[:300]
            if look and not pictures.BAD_PROMPT.search(look):
                cast.append({"name": NAME.sub("", str(c.get("name") or "")).strip()[:20] or f"Buddy {i + 1}", "look": look})
    if not title or not cast:
        return None
    scenes = []
    for s in (raw.get("scenes") or [])[:pictures.MAX_SCENES]:
        if not isinstance(s, dict):
            return None
        say = clean_say(s.get("say"), brand)
        place = " ".join(str(s.get("place") or "").split())[:400]
        if not say or not place or pictures.BAD_PROMPT.search(place):
            return None
        actors = []
        for a in (s.get("actors") or [])[:3]:
            if isinstance(a, dict) and isinstance(a.get("who"), int) and 0 <= a["who"] < len(cast):
                act = str(a.get("action") or "idle").lower()
                actors.append({"who": a["who"], "action": act if act in ACTIONS else "idle", "x": min(max(float(a.get("x", 0.5)), 0.15), 0.85),
                               "flip": bool(a.get("flip")), "scale": min(max(float(a.get("scale", 1.0)), 0.6), 1.3), "late": float(a.get("late", 0.0))})
        if not actors:
            return None
        prop = s.get("prop") if isinstance(s.get("prop"), dict) else None
        if prop:
            try:
                prop = {k: min(max(float(prop[k]), 0.0), 1.2) for k in ("x", "y", "size", "to_x", "to_y", "glow", "glow_to") if k in prop}
            except (TypeError, ValueError):
                prop = None
            if prop and not ("x" in prop and "y" in prop):
                prop = None
        cam, eff = str(s.get("camera") or "drift").lower(), str(s.get("effect") or "sparkle").lower()
        speaker = s.get("speaker")
        scenes.append({"say": say, "place": place, "actors": actors, **({"prop": prop} if prop else {}), "camera": cam if cam in MOVES else "drift",
                       "effect": eff if eff in EFFECTS else "sparkle", "speaker": speaker if isinstance(speaker, int) and 0 <= speaker < len(cast) else -1})
    if not pictures.MIN_SCENES <= len(scenes) <= pictures.MAX_SCENES:
        return None
    if not 20 <= sum(len(s["say"].split()) for s in scenes) <= 480:
        return None
    mood = str(raw.get("mood") or "calm")
    from . import music as _music
    extra = raw.get("prop") if isinstance(raw.get("prop"), dict) else None
    extra = {"name": NAME.sub("", str(extra.get("name") or "Twinkle")).strip()[:20], "look": " ".join(str(extra.get("look") or "").split())[:300]} if extra and extra.get("look") else None
    return {"title": title, "brief": " ".join(str(raw.get("brief") or "").split())[:240] or title, "mood": mood if mood in _music.MOODS else "calm",
            "characters": cast, "scenes": scenes, "engine": "puppets", **({"ai_poses": True} if raw.get("ai_poses") else {}),
            **({"prop": extra} if extra else {})}


def _slug(text: str) -> str:
    import hashlib
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]


def character_art(service, character: dict, folder: str) -> bytes:
    """The green-screen picture of a character, drawn once and kept in `folder`: the same face in every episode."""
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"{_slug(character['look'])}.png")
    if os.path.exists(path):
        return open(path, "rb").read()
    img = service.image(ART_PROMPT.format(look=character["look"]))
    with open(path, "wb") as f:
        f.write(img)
    return img


def place_art(service, place: str, folder: str) -> bytes:
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"{_slug(place)}.png")
    if os.path.exists(path):
        return open(path, "rb").read()
    img = service.image(PLACE_PROMPT.format(place=place))
    with open(path, "wb") as f:
        f.write(img)
    return img


def build_rigs(service, plan: dict, folder: str) -> list:
    rigs = []
    for c in plan["characters"]:
        if plan.get("ai_poses"):
            rigs.append(PoseSet(pose_art(service, c, folder)))
            continue
        arr = cv2.imdecode(np.frombuffer(character_art(service, c, folder), np.uint8), cv2.IMREAD_COLOR)
        rigs.append(Rig(key_out(arr)))
    return rigs


PROP_PROMPT = (STYLE + ". A single small character, {look}, no arms and no legs, centered, glowing softly, on a perfectly flat solid bright green "
               "chroma key background, no floor, no shadow, no other objects")


def build_sprite(service, plan: dict, folder: str):
    """The picture of the story's little non-human friend (the star), drawn once and kept like the characters."""
    if not plan.get("prop"):
        return None
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"prop_{_slug(plan['prop']['look'])}.png")
    data = open(path, "rb").read() if os.path.exists(path) else service.image(PROP_PROMPT.format(look=plan["prop"]["look"]))
    if not os.path.exists(path):
        with open(path, "wb") as f:
            f.write(data)
    return Sprite(key_out(cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)))


def build_scene(service, plan: dict, index: int, rigs: list, folder: str, sprite=None) -> Scene:
    s = plan["scenes"][index]
    arr = cv2.imdecode(np.frombuffer(place_art(service, s["place"], folder), np.uint8), cv2.IMREAD_COLOR)
    actors = [dict(a, talks=a["who"] == s["speaker"], late=a["late"] or 0.5 * a["who"]) for a in s["actors"]]
    return Scene(Place(arr, s["camera"], s["effect"], seed=index + 3), actors, rigs, sprite, s.get("prop"))
