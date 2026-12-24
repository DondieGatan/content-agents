"""Runs inside Blender: the nine shots of part 10, "The Real Bell".
blender -b --factory-startup --python part10.py -- job.json"""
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
    title = card([("PART 10", 0.3, YELLOW), ("THE REAL BELL", 0.2, GREY)], (0.0, -2.0, 2.6), 1.8)
    tableau(frames, cues, sign=title, sign_at=0.1, sign_stop=cues[1] - 0.1, bang=cues[3], rock=0.01)


# ---- 2: the wall cracks ---------------------------------------------------------------------------------------------------
def crack(frames, env, cues):
    words = headline("CRACK", 0.34, RED, (0.0, -2.0, 2.9))
    tableau(frames, cues, sign=words, sign_at=cues[1], cam_a=(0.0, -13.0, 3.0), cam_b=(0.0, -12.2, 3.1), look=(0.0, 2.0, 1.8),
            tremble=0.012, bang=cues[0])


# ---- 3: the tower splits --------------------------------------------------------------------------------------------------
def rise(frames, env, cues):
    words = headline("IT RISES", 0.3, RED, (0.0, -2.0, 3.0))
    tableau(frames, cues, sign=words, sign_at=cues[1], cam_a=(0.0, -14.5, 2.4), cam_b=(0.0, -13.5, 3.3), look=(0.0, 3.0, 2.6),
            tremble=0.015, bang=cues[0], rock=0.02)


# ---- 4: it speaks ---------------------------------------------------------------------------------------------------------
def speak(frames, env, cues):
    words = card([("GIVE IT TO ME", 0.17, RED)], (0.0, -1.0, 2.8), 2.2)
    tableau(frames, cues, sign=words, sign_at=cues[2], voices=4, cam_a=(0.0, -13.0, 2.6), cam_b=(0.0, -12.2, 2.8),
            look=(0.0, 1.5, 1.6))


# ---- 5: the tiny bells ring names -----------------------------------------------------------------------------------------
def names(frames, env, cues):
    words = card([("WREN", 0.3, WHITE), ("THEO", 0.3, YELLOW), ("MOM", 0.3, WHITE)], (0.0, -1.0, 2.8), 1.6)
    tableau(frames, cues, sign=words, sign_at=cues[0], voices=3, ring=True, cam_a=(0.0, -12.6, 2.2), cam_b=(0.0, -11.6, 2.3),
            look=(0.0, 1.5, 1.5), tremble=0.01)


# ---- 6: the voices circle -------------------------------------------------------------------------------------------------
def circle(frames, env, cues):
    words = headline("NO WAY OUT", 0.24, RED, (0.0, -2.0, 2.9))
    tableau(frames, cues, sign=words, sign_at=cues[2], voices=4, ring=True, cam_a=(0.0, -11.5, 6.0), cam_b=(0.0, -10.7, 5.6),
            look=(0.0, 0.0, 0.8), scare=1.0)


# ---- 7: Mom's hand --------------------------------------------------------------------------------------------------------
def hand(frames, env, cues):
    street(houses=False)
    tw = tower(0.0, 5.0)
    tower_door(0.0, 5.0)
    jay, mum, wren, theo = toy("JAY"), toy("MOM"), toy("WREN"), toy("THEO")
    grab, whisper, point = cues[0], cues[1], cues[2]
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        clock_hands(tw, f)
        near = ramp(t, grab, grab + 0.8)
        reach = both(-1.2, 0.3, -0.3)
        stand(jay, f, mix(-1.5, -0.7, near), -0.4, face=face_to(-0.7, -0.4, 0.0, 3.0), t=t,
              arms={s: mix(REST[s], reach[s], near * 0.6) for s in (-1, 1)})
        face_anim(jay, f, t, 0.0, wide=1.0, scared=0.8)
        stand(mum, f, 0.6, -0.4, face=face_to(0.6, -0.4, 0.0, 3.0), t=t, phase=1.0,
              arms={s: mix(REST[s], reach[s], near * 0.6) for s in (-1, 1)})
        face_anim(mum, f, t, 0.0, wide=1.0, scared=0.8)
        stand(wren, f, 1.7, 0.9, face=face_to(1.7, 0.4, 0.0, 3.0), t=t, phase=2.0, shake=0.006 * math.sin(40 * t))
        face_anim(wren, f, t, talk(t, whisper, point - 0.1) * 0.6, wide=1.0, scared=0.8)
        stand(theo, f, -1.9, 0.9, face=face_to(-1.9, 0.9, 0.0, 3.0), t=t, phase=3.0, shake=0.006 * math.sin(40 * t))
        face_anim(theo, f, t, 0.0, wide=1.0, scared=0.8)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -12.6, 2.4), (0.0, -11.6, 2.2), u), (0.0, 0.2, 1.3))


# ---- 8: the moon turns brass ----------------------------------------------------------------------------------------------
def moon(frames, env, cues):
    words = card([("SAY GOODNIGHT", 0.17, YELLOW)], (0.0, -1.0, 2.8), 2.2)
    tableau(frames, cues, sign=words, sign_at=cues[3], voices=2, cam_a=(0.0, -13.2, 2.2), cam_b=(0.0, -12.4, 2.6),
            look=(0.0, 2.0, 2.3), bang=cues[1], tremble=0.01)


# ---- 9: say it or stay silent ---------------------------------------------------------------------------------------------
def end(frames, env, cues):
    ask, follow, loop = cues[3], cues[4], cues[5]
    sign_a = card([("SAY IT", 0.22, YELLOW)], (-0.6, -1.7, 0.3), 0.85)
    sign_b = card([("STAY SILENT", 0.15, WHITE)], (0.6, -1.7, 0.3), 0.85)
    banners = [(headline(body, size, colour, (0.0, -2.0, z)), wait)
               for body, z, size, colour, wait in (("FOLLOW", 2.85, 0.36, YELLOW, 0.0), ("PART 11", 2.38, 0.3, WHITE, 0.2))]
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


SHOTS = {"hook": hook, "crack": crack, "rise": rise, "speak": speak, "names": names, "circle": circle, "hand": hand,
         "moon": moon, "end": end}


run()
