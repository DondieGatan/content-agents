"""Runs inside Blender: the nine shots of part 12, "Tock".
blender -b --factory-startup --python part12.py -- job.json"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
for _file in ("world.py", "night.py"):
    _path = os.path.join(HERE, _file)
    exec(compile(open(_path, encoding="utf-8").read(), _path, "exec"))   # the cast, the places and run()

CAST.update({
    "THEO": dict(shirt=(200, 200, 230), pants=(50, 50, 70), hair=(60, 50, 40), style="cap", outfit="overall"),
    "MOM": dict(shirt=(190, 100, 150), pants=(70, 70, 110), hair=(120, 70, 40), style="long", outfit="stripe", bow=(250, 230, 120)),
})

ORANGE = (240, 132, 48)
BRASS = (230, 190, 90)
# who stands where: name, x, y, phase (nobody overlaps, nobody near the tower wall)
FOUR = [("JAY", -1.7, -0.9, 0.0), ("MOM", -0.62, 0.3, 1.0), ("WREN", 0.62, 0.3, 2.0), ("THEO", 1.7, -0.9, 3.0)]


def bed():
    """Tock's tiny bed in front of the friends, low enough to hide nobody: Tock asleep, orange shoes at the foot."""
    y = -2.4
    box((0, y, 0.14), (1.4, 0.6, 0.24), mat("bwood", (150, 100, 60), rough=0.7), 0.03)
    box((-0.7, y, 0.3), (0.1, 0.64, 0.6), mat("bwood", (150, 100, 60), rough=0.7), 0.02)
    box((-0.45, y, 0.31), (0.36, 0.5, 0.12), mat("bpillow", (245, 245, 250), rough=0.8), 0.04)
    sphere((-0.43, y - 0.05, 0.48), (0.17,) * 3, mat("bskin", (240, 196, 150), rough=0.7))
    box((0.12, y, 0.35), (0.76, 0.62, 0.18), mat("bblanket", (90, 120, 210), rough=0.8), 0.06)
    for dy in (-0.14, 0.14):
        box((0.6, y + dy, 0.39), (0.14, 0.18, 0.24), mat("bshoe", ORANGE, rough=0.5), 0.04)


def cellar():
    """The second door, in the ground before the bed, with a red light round it. Returns the group to pop in."""
    g = empty((0, -3.35, 0.0))
    box((0, 0, 0.03), (1.7, 1.0, 0.05), mat("crim", (255, 60, 60), emit=GLOW), 0.01, g)
    box((0, 0, 0.07), (1.45, 0.78, 0.05), mat("cdoor", (40, 26, 20), rough=0.8, coat=0), 0.01, g)
    box((0.45, 0, 0.12), (0.16, 0.16, 0.06), mat("cknob", (230, 190, 90), rough=0.3), 0.02, g)
    return g


def quake(t, at):
    """The camera shake of one hit."""
    return 0.04 * math.sin(50 * t) * ramp(t, at, at + 0.1) * (1 - ramp(t, at + 0.5, at + 0.9))


def tableau(frames, cues, sign=None, sign_at=0, sign_stop=None, cam_a=(0.0, -13.8, 3.6), cam_b=(0.0, -13.0, 3.7),
            look=(0.0, 1.5, 1.9), cast=FOUR, tremble=0.006, scare=1.0, voices=0, ring=False, bang=None, rock=0.0,
            door_at=None):
    """One shot of the cast watching the tower. sign is a ready card or headline; door_at opens the cellar door."""
    street(houses=False)
    tw = tower(0.0, 5.0)
    tower_door(0.0, 5.0)
    bed()
    trap = cellar() if door_at is not None else None
    toys = [(toy(n), x, y, ph) for n, x, y, ph in cast]
    wisps = [wisp(c) for c in [(255, 120, 180), ORANGE, (150, 190, 255), BRASS][:voices]]
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        clock_hands(tw, f)
        if trap is not None:
            pop(trap, f, t, door_at)
        for c, x, y, ph in toys:
            stand(c, f, x, y, face=face_to(x, y, 0.0, 3.0), t=t, phase=ph, shake=tremble * math.sin(40 * t))
            face_anim(c, f, t, 0.0, wide=1.0, scared=scare)
        for i, w in enumerate(wisps):
            a = (3.0 if ring else 4.0) * t + i * 2 * PI / max(1, len(wisps))
            wisp_at(w, f, (3.0 * math.cos(a), 1.2 + 1.2 * math.sin(a), 1.8 + 0.3 * math.sin(2 * a)), ramp(t, 0.2, 0.6))
        if sign is not None:
            pop(sign, f, t, sign_at, stop=sign_stop) if sign_stop else pop(sign, f, t, sign_at)
        q = quake(t, bang) if bang is not None else 0.0
        q += rock * math.sin(9 * t)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix(cam_a, cam_b, u), (look[0] + q, look[1], look[2] + q))


# ---- 1: the hook ----------------------------------------------------------------------------------------------------------
def hook(frames, env, cues):
    title = card([("PART 12", 0.3, YELLOW), ("TOCK", 0.3, WHITE)], (0.0, -2.0, 2.6), 1.8)
    tableau(frames, cues, sign=title, sign_at=0.1, sign_stop=cues[1] - 0.1, rock=0.01)


# ---- 2: kneeling ----------------------------------------------------------------------------------------------------------
def kneel(frames, env, cues):
    words = card([("YOUR NAME?", 0.22, WHITE)], (0.0, -1.0, 2.8), 2.0)
    tableau(frames, cues, sign=words, sign_at=cues[1], cam_a=(0.0, -13.0, 2.6), cam_b=(0.0, -12.4, 2.7), look=(0.0, 2.0, 1.6),
            scare=0.6, tremble=0.005)


# ---- 3: Tock --------------------------------------------------------------------------------------------------------------
def tock(frames, env, cues):
    words = card([("TOCK", 0.34, BRASS)], (0.0, -1.0, 2.8), 1.8)
    tableau(frames, cues, sign=words, sign_at=cues[3], cam_a=(0.0, -13.0, 2.6), cam_b=(0.0, -12.2, 2.7), look=(0.0, 2.0, 1.8),
            scare=0.7, voices=1)


# ---- 4: my own deal -------------------------------------------------------------------------------------------------------
def deal(frames, env, cues):
    words = headline("NOT ALONE", 0.3, YELLOW, (0.0, -2.0, 2.9))
    tableau(frames, cues, sign=words, sign_at=cues[1], cam_a=(0.0, -13.2, 3.2), cam_b=(0.0, -12.0, 3.0), look=(0.0, 1.0, 1.5),
            scare=0.5)


# ---- 5: the lullaby -------------------------------------------------------------------------------------------------------
def lullaby(frames, env, cues):
    words = card([("HUM", 0.3, WHITE)], (0.0, -1.0, 2.8), 1.8)
    tableau(frames, cues, sign=words, sign_at=cues[0], voices=4, ring=True, cam_a=(0.0, -12.8, 5.0), cam_b=(0.0, -12.4, 4.5),
            look=(0.0, 0.0, 1.0), scare=0.3, tremble=0.003)


# ---- 6: the crack ---------------------------------------------------------------------------------------------------------
def crack(frames, env, cues):
    words = headline("CRACK", 0.4, RED, (0.0, -2.0, 2.9))
    tableau(frames, cues, sign=words, sign_at=cues[1], cam_a=(0.0, -13.4, 3.6), cam_b=(0.0, -12.4, 3.6), look=(0.0, 1.0, 1.2),
            bang=cues[1], tremble=0.014, door_at=cues[2])


# ---- 7: the cellar --------------------------------------------------------------------------------------------------------
def below(frames, env, cues):
    words = card([("THE CELLAR", 0.24, RED)], (0.0, -1.0, 2.8), 1.8)
    tableau(frames, cues, sign=words, sign_at=cues[0], cam_a=(0.0, -13.0, 3.6), cam_b=(0.0, -12.4, 3.6), look=(0.0, 1.0, 1.2),
            bang=cues[2], tremble=0.012, door_at=0.0)


# ---- 8: the voice below ---------------------------------------------------------------------------------------------------
def voice(frames, env, cues):
    words = card([("I AM THE", 0.2, WHITE), ("REAL JAY", 0.3, RED)], (0.0, -1.0, 2.9), 1.9)
    tableau(frames, cues, sign=words, sign_at=cues[3], voices=1, cam_a=(0.0, -13.2, 3.4), cam_b=(0.0, -12.4, 3.6),
            look=(0.0, 1.0, 1.4), tremble=0.014, rock=0.012, door_at=0.0)


# ---- 9: open or leave -----------------------------------------------------------------------------------------------------
def end(frames, env, cues):
    ask, follow, loop = cues[1], cues[2], cues[3]
    sign_a = card([("A  OPEN", 0.22, YELLOW)], (-0.6, -1.7, 3.45), 0.85)
    sign_b = card([("B  LEAVE", 0.22, WHITE)], (0.6, -1.7, 3.45), 0.85)
    banners = [(headline(body, size, colour, (0.0, -2.0, z)), wait)
               for body, z, size, colour, wait in (("FOLLOW", 2.85, 0.36, YELLOW, 0.0), ("PART 13", 2.38, 0.3, WHITE, 0.2))]
    street(houses=False)
    tw = tower(0.0, 5.0)
    tower_door(0.0, 5.0)
    bed()
    cellar()
    toys = [(toy(n), x, y, ph) for n, x, y, ph in FOUR]
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        clock_hands(tw, f)
        for c, x, y, ph in toys:
            stand(c, f, x, y, face=face_to(x, y, 0.0, 3.0), t=t, phase=ph, shake=0.006 * math.sin(40 * t))
            face_anim(c, f, t, 0.0, wide=1.0, scared=1.0)
        pop(sign_a, f, t, ask)
        pop(sign_b, f, t, ask + 0.3)
        for banner, wait in banners:
            pop(banner, f, t, follow + wait, stop=loop - 0.1)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -13.4, 2.8), (0.0, -12.8, 2.9), u), (0.0, 0.0, 1.4))


SHOTS = {"hook": hook, "kneel": kneel, "tock": tock, "deal": deal, "lullaby": lullaby, "crack": crack,
         "below": below, "voice": voice, "end": end}


run()
