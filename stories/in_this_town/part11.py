"""Runs inside Blender: the nine shots of part 11, "The Secret Goodnight".
blender -b --factory-startup --python part11.py -- job.json"""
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
FOUR = [("JAY", -1.5, -0.9, 0.0), ("MOM", -0.55, 0.2, 1.0), ("WREN", 0.55, 0.2, 2.0), ("THEO", 1.5, -0.9, 3.0)]


def quake(t, at):
    """The camera shake of one hit."""
    return 0.04 * math.sin(50 * t) * ramp(t, at, at + 0.1) * (1 - ramp(t, at + 0.5, at + 0.9))


def tableau(frames, cues, sign=None, sign_at=0, sign_stop=None, cam_a=(0.0, -13.8, 3.6), cam_b=(0.0, -13.0, 3.7),
            look=(0.0, 1.5, 1.9), cast=FOUR, tremble=0.006, scare=1.0, voices=0, ring=False, bang=None, rock=0.0):
    """One shot of the cast watching the tower. sign is a ready card or headline."""
    street(houses=False)
    tw = tower(0.0, 5.0)
    tower_door(0.0, 5.0)
    toys = [(toy(n), x, y, ph) for n, x, y, ph in cast]
    wisps = [wisp(c) for c in [(255, 120, 180), ORANGE, (150, 190, 255), BRASS][:voices]]
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        clock_hands(tw, f)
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
    title = card([("PART 11", 0.3, YELLOW), ("THE SECRET GOODNIGHT", 0.14, GREY)], (0.0, -2.0, 2.6), 1.8)
    tableau(frames, cues, sign=title, sign_at=0.1, sign_stop=cues[1] - 0.1, rock=0.01)


# ---- 2: the two taps ------------------------------------------------------------------------------------------------------
def taps(frames, env, cues):
    words = headline("TAP TAP", 0.34, YELLOW, (0.0, -2.0, 2.9))
    tableau(frames, cues, sign=words, sign_at=cues[1], cam_a=(0.0, -12.2, 2.4), cam_b=(0.0, -11.4, 2.5), look=(0.0, 1.0, 1.6),
            tremble=0.01, bang=cues[3])


# ---- 3: the others tap too ------------------------------------------------------------------------------------------------
def together(frames, env, cues):
    words = card([("ALL OF US", 0.22, WHITE)], (0.0, -1.0, 2.8), 1.8)
    tableau(frames, cues, sign=words, sign_at=cues[2], cam_a=(0.0, -13.0, 3.2), cam_b=(0.0, -12.0, 3.0), look=(0.0, 1.0, 1.5),
            scare=0.7)


# ---- 4: the voices come home ----------------------------------------------------------------------------------------------
def free(frames, env, cues):
    words = headline("VOICES HOME", 0.26, YELLOW, (0.0, -2.0, 2.9))
    tableau(frames, cues, sign=words, sign_at=cues[0], voices=4, ring=True, cam_a=(0.0, -11.5, 5.0), cam_b=(0.0, -10.8, 4.5),
            look=(0.0, 0.0, 1.0), scare=0.5)


# ---- 5: the bell whispers -------------------------------------------------------------------------------------------------
def whisper(frames, env, cues):
    words = card([("GOODNIGHT?", 0.2, BRASS)], (0.0, -1.0, 2.8), 2.0)
    tableau(frames, cues, sign=words, sign_at=cues[2], cam_a=(0.0, -13.2, 2.4), cam_b=(0.0, -12.4, 2.6), look=(0.0, 2.0, 2.0),
            scare=0.7, tremble=0.005)


# ---- 6: the small door ----------------------------------------------------------------------------------------------------
def door(frames, env, cues):
    words = headline("A SMALL DOOR", 0.26, RED, (0.0, -2.0, 2.9))
    tableau(frames, cues, sign=words, sign_at=cues[0], cam_a=(0.0, -13.0, 2.2), cam_b=(0.0, -11.6, 2.3), look=(0.0, 3.0, 1.5),
            bang=cues[0], tremble=0.012)


# ---- 7: the offer ---------------------------------------------------------------------------------------------------------
def offer(frames, env, cues):
    words = card([("STAY", 0.3, YELLOW), ("OR LEAVE", 0.2, WHITE)], (0.0, -1.0, 2.8), 1.8)
    tableau(frames, cues, sign=words, sign_at=cues[2], voices=2, cam_a=(0.0, -13.2, 2.2), cam_b=(0.0, -12.4, 2.6),
            look=(0.0, 2.0, 2.0), tremble=0.01, bang=cues[1])


# ---- 8: the clock ticks again ---------------------------------------------------------------------------------------------
def doom(frames, env, cues):
    words = headline("TICK", 0.4, RED, (0.0, -2.0, 2.9))
    tableau(frames, cues, sign=words, sign_at=cues[3], cam_a=(0.0, -12.6, 2.2), cam_b=(0.0, -11.6, 2.3), look=(0.0, 1.5, 1.5),
            tremble=0.012, rock=0.015)


# ---- 9: stay or run -------------------------------------------------------------------------------------------------------
def end(frames, env, cues):
    ask, follow, loop = cues[1], cues[2], cues[3]
    sign_a = card([("A  STAY", 0.22, YELLOW)], (-0.6, -1.7, 0.3), 0.85)
    sign_b = card([("B  RUN", 0.22, WHITE)], (0.6, -1.7, 0.3), 0.85)
    banners = [(headline(body, size, colour, (0.0, -2.0, z)), wait)
               for body, z, size, colour, wait in (("FOLLOW", 2.85, 0.36, YELLOW, 0.0), ("PART 12", 2.38, 0.3, WHITE, 0.2))]
    street(houses=False)
    tw = tower(0.0, 5.0)
    tower_door(0.0, 5.0)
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


SHOTS = {"hook": hook, "taps": taps, "together": together, "free": free, "whisper": whisper, "door": door,
         "offer": offer, "doom": doom, "end": end}


run()
