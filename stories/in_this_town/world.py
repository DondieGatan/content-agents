"""Runs inside Blender (loaded by each part): the cast and the places of "In This Town".
The town of Hushvale, where everybody goes to bed at nine o'clock. Same blocky avatars as the other stories."""
import os
import sys

ENGINE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "app", "blender", "story", "base.py")
exec(compile(open(ENGINE, encoding="utf-8").read(), ENGINE, "exec"))   # toys, avatars, lights, cameras and run()

CAST.update({
    "JAY": dict(shirt=(240, 132, 48), pants=(36, 58, 92), hair=(58, 40, 30), style="spiky", outfit="hoodie", sleeves=True),
    "WREN": dict(shirt=(70, 170, 190), pants=(80, 60, 120), hair=(30, 22, 36), style="long", outfit="stripe", bow=(250, 210, 80)),
    "OTIS": dict(shirt=(196, 80, 80), pants=(60, 64, 80), hair=(150, 150, 156), style="cap", outfit="vest", sleeves=True),
    "PIP": dict(shirt=(120, 180, 90), pants=(90, 70, 50), hair=(210, 150, 60), style="long", outfit="overall"),
    "DOT": dict(shirt=(230, 190, 70), pants=(50, 70, 110), hair=(40, 30, 28), style="shades", outfit="apron"),
})
GREEN, RED, WHITE, YELLOW, GREY, AMBER = (70, 220, 120), (255, 60, 60), (255, 255, 255), (255, 220, 70), (170, 176, 200), (255, 190, 70)
GLOW = 0.9                                   # nothing in this story glows brighter than this
HOLD = {1: (-0.8, -0.12, -1.15)}
HOUSES = ((-2.9, 1.6, 2.0, (118, 96, 150), (74, 54, 96)), (-1.05, 1.7, 2.6, (200, 160, 110), (60, 90, 140)),
          (0.85, 1.6, 2.1, (110, 160, 190), (150, 70, 70)), (2.7, 1.7, 2.7, (150, 130, 200), (70, 60, 120)))
DOORS = (-3.19, -1.36, 0.56, 2.39)           # where each house's front door is (x), the houses stand at y = 5


def face_to(x0, y0, x1, y1):
    """The turn that makes a toy at (x0, y0) look at (x1, y1) (a toy with face=0 looks towards the camera, along -y)."""
    return math.atan2(x1 - x0, -(y1 - y0))


def talk(t, a, b):
    """A moving mouth between two moments."""
    return 0.5 * abs(math.sin(13 * t)) if a <= t < b else 0.0


def card(rows, pos, width):
    """A notification: a dark rounded panel with rows of (text, size, colour)."""
    g = empty(pos)
    height = sum(size * 1.55 for _, size, _ in rows) + 0.16
    box((0, 0.012, 0), (width + 0.05, 0.05, height + 0.05), mat("rim", (96, 110, 170), rough=0.3), 0.025, g)
    box((0, 0, 0), (width, 0.09, height), mat("panel", (18, 20, 34), rough=0.55, coat=0), 0.04, g)
    z = height / 2 - 0.08
    for body, size, colour in rows:
        z -= size * 1.55 / 2
        text3d(body, size, colour, GLOW, g, (0, -0.062, z))
        z -= size * 1.55 / 2
    return g


def headline(body, size, colour, pos):
    return text3d(body, size, colour, GLOW, None, pos)


def pop(o, f, t, start, stop=None, base=1.0):
    u = ramp(t, start, start + 0.25)
    size = u * (1 + 0.25 * math.sin(PI * u)) * (1 - (ramp(t, stop, stop + 0.15) if stop else 0.0))
    key(o, f, scale=(max(size * base, 0.001),) * 3)


# ---- the town -------------------------------------------------------------------------------------------------------------
def home(x, y, w, h, wall, roof, i):
    """A house with a door and lit windows. Returns where its door is."""
    box((x, y, h / 2), (w, 1.1, h), mat("hw%d" % i, wall, rough=0.65), 0.05)
    cone((x, y, h + 0.42), w * 0.8, 0.0, 0.85, mat("hr%d" % i, roof, rough=0.5), rot=(0, 0, PI / 4), verts=4, smooth=False)
    frame = mat("hframe", (250, 250, 246), rough=0.5)
    box((x - w * 0.18, y - 0.57, 0.5), (0.42, 0.06, 1.0), mat("hdoor", (120, 72, 44), rough=0.6), 0.03)
    lit = mat("winlit", (255, 208, 110), emit=GLOW)
    for wx, wz in ((0.24, 0.62), (-0.2, 1.45), (0.24, 1.45)):
        if wz < h - 0.25:
            box((x + w * wx, y - 0.56, wz), (0.4, 0.06, 0.4), frame, 0.02)
            box((x + w * wx, y - 0.595, wz), (0.32, 0.02, 0.32), lit, 0.01)
    return x - w * 0.18


def windows(f, amount):
    """Every lit window of the town at once: 1 warm and lit, 0 dark."""
    p = MATS["winlit"].node_tree.nodes.get("Principled BSDF")
    colour = (*lin(tuple(int(v) for v in mix((22, 28, 58), (255, 208, 110), amount))), 1.0)
    for name in ("Base Color", "Emission Color"):
        p.inputs[name].default_value = colour
        p.inputs[name].keyframe_insert("default_value", frame=f)
    p.inputs["Emission Strength"].default_value = GLOW * amount
    p.inputs["Emission Strength"].keyframe_insert("default_value", frame=f)


def lamp(x, y):
    cyl((x, y, 0.95), 0.05, 1.9, mat("tpost", (50, 54, 74), rough=0.5))
    box((x, y, 2.0), (0.26, 0.26, 0.3), mat("tlamp", (255, 220, 140), emit=GLOW), 0.04)
    light("POINT", (x, y - 0.3, 1.9), 22, (1.0, 0.78, 0.45), shadow_soft_size=0.3)


def street(houses=True):
    """Hushvale at night: a road, four houses in a row (y = 5) with lit windows, lamp posts, trees and the moon."""
    sky((16, 22, 56), 0.7)
    sphere((2.4, 17, 8.4), (0.75, 0.2, 0.75), mat("tmoon", (255, 246, 216), emit=GLOW))
    star = mat("tstar", (255, 255, 255), emit=GLOW)
    for _ in range(70):
        sphere((rnd.uniform(-12, 12), rnd.uniform(15, 22), rnd.uniform(1, 15)), (0.028,) * 3, star, segs=6)
    lawn = mat("tlawn", (40, 96, 70), rough=0.85, coat=0)
    box((0, 8, -0.15), (60, 60, 0.3), lawn, 0)
    studs(-4.6, 4.6, -4.0, 0.0, 0.0, lawn)
    box((0, 1.6, 0.004), (14, 2.8, 0.02), mat("troad", (64, 68, 92), rough=0.8, coat=0), 0)
    mat("winlit", (255, 208, 110), emit=GLOW)
    if houses:
        for i, (x, w, h, wall, roof) in enumerate(HOUSES):
            home(x, 5.0, w, h, wall, roof, i)
    for x in (-1.95, 1.7):
        lamp(x, 3.4)
    for x, y in ((-4.8, 7.0), (4.8, 7.5), (-2.0, 8.6), (2.4, 9.2)):
        tree(x, y)
    light("AREA", (-3.0, -5.0, 4.5), 190, (0.55, 0.68, 1.0))
    light("AREA", (2.0, 5.0, 4.0), 350, (0.45, 0.6, 1.0))


def tower(x, y):
    """The clock tower. Returns its two clock hands and a light that can glow in front of it."""
    stone = mat("tstone", (120, 126, 160), rough=0.8, coat=0)
    dark = mat("tink", (20, 22, 34), rough=0.5)
    box((x, y, 2.1), (1.7, 1.7, 4.2), stone, 0.05)
    box((x, y, 5.0), (2.0, 2.0, 1.6), stone, 0.05)
    cone((x, y, 6.3), 1.6, 0.0, 1.3, mat("troof", (70, 60, 110), rough=0.5), rot=(0, 0, PI / 4), verts=4, smooth=False)
    fy = y - 1.03
    cyl((x, fy, 5.0), 0.62, 0.06, mat("tface", (236, 232, 214), rough=0.6), rot=(PI / 2, 0, 0))
    for dx, dz in ((0, 0.5), (0.5, 0), (0, -0.5), (-0.5, 0)):
        box((x + dx, fy - 0.04, 5.0 + dz), (0.07, 0.03, 0.07), dark, 0.005)
    hands = {}
    for which, length, width, off in (("hour", 0.34, 0.09, 0.15), ("minute", 0.54, 0.06, 0.25)):
        hub = empty((x, fy - 0.07, 5.0))
        box((0, 0, off), (width, 0.03, length), dark, 0.01, hub)
        hands[which] = hub
    glow = light("POINT", (x, y - 2.4, 5.0), 0, (1.0, 0.75, 0.35), shadow_soft_size=0.4)
    return {"hour": hands["hour"], "minute": hands["minute"], "glow": glow}


def clock_hands(tw, f, minute=0.0, hour=-PI / 2):
    """Turn the hands (radians, clockwise). The defaults show nine o'clock."""
    key(tw["minute"], f, rot=(0, minute, 0))
    key(tw["hour"], f, rot=(0, hour, 0))


def walk_in(c, f, t, start, dur, a, b):
    """A toy walks from a to b and is gone at the end (it went through a door)."""
    go = ramp(t, start, start + dur)
    moving = ramp(t, start, start + 0.15) * (1 - ramp(t, start + dur - 0.1, start + dur))
    stand(c, f, a[0] + (b[0] - a[0]) * go, a[1] + (b[1] - a[1]) * go, face=face_to(a[0], a[1], b[0], b[1]), t=t, step=moving)
    key(c["root"], f, scale=(max(SIZE * (1 - ramp(t, start + dur - 0.05, start + dur + 0.2)), 0.001),) * 3)


# ---- Jay's phone ----------------------------------------------------------------------------------------------------------
def phone_in_hand(c):
    """A phone held up in one hand: its back to us, the lit screen towards its owner."""
    hand = [h for _, _, h, side in c["arms"] if side == 1][0]
    case = part((0, 0, -0.13), (0.22, 0.04, 0.34), mat("case", (26, 28, 40), rough=0.3), hand, 0.012)
    case.rotation_euler = (-(HOLD[1][0] + HOLD[1][2]), 0, 0)
    part((0, 0.024, 0), (0.25, 0.012, 0.37), mat("glow", (150, 205, 255), emit=GLOW), case, 0.004)


def phone_light(f, amount):
    p = MATS["glow"].node_tree.nodes.get("Principled BSDF")
    p.inputs["Emission Strength"].default_value = GLOW * amount
    p.inputs["Emission Strength"].keyframe_insert("default_value", frame=f)


def jay_with_phone():
    jay = toy("JAY")
    phone_in_hand(jay)
    return jay
