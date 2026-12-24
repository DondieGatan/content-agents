"""Runs inside Blender: the nine shots of part 4, "In this town, the bell speaks with my voice".
blender -b --factory-startup --python part4.py -- job.json"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
for _file in ("world.py", "night.py"):
    _path = os.path.join(HERE, _file)
    exec(compile(open(_path, encoding="utf-8").read(), _path, "exec"))   # the cast, the places and run()

CAST.update({
    "MOM": dict(shirt=(190, 100, 150), pants=(70, 70, 110), hair=(120, 70, 40), style="long", outfit="stripe", bow=(250, 230, 120)),
    "THEO": dict(shirt=(200, 200, 230), pants=(50, 50, 70), hair=(60, 50, 40), style="cap", outfit="overall"),
    "ECHO": dict(shirt=(170, 176, 196), pants=(60, 66, 84), hair=(58, 40, 30), style="spiky", outfit="hoodie", sleeves=True),
})


def tower_scene():
    """The street in front of the clock tower, with its little door. Returns the tower."""
    street(False)
    tw = tower(0.0, 3.5)
    tower_door(0.0, 3.5)
    return tw


def pulse_tower(tw, f, t, amount):
    tw["glow"].data.energy = 80 + 500 * amount * (0.5 + 0.5 * math.sin(6 * t))
    tw["glow"].data.keyframe_insert("energy", frame=f)
    clock_hands(tw, f)


# ---- 1: the voice behind me -----------------------------------------------------------------------------------------------
def voice(frames, env, cues):
    crank, gear, mine = inside()
    jay = toy("JAY")
    title = card([("PART 4", 0.3, YELLOW), ("MY VOICE", 0.16, GREY)], (0.0, -2.0, 2.6), 1.8)
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        stand(jay, f, 0.6, -1.0, face=0.0, t=t, shake=0.006 * math.sin(38 * t))
        face_anim(jay, f, t, 0.0, wide=0.9, scared=0.9)
        key(crank, f, rot=(0, 6.0 + 2.0 * t, 0))
        key(gear, f, rot=(0, -3.0 - t, 0))
        pop(title, f, t, 0.1, stop=cues[2] - 0.1)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -8.0, 2.4), (0.0, -7.2, 2.5), u), (0.0, 1.0, 1.8))


# ---- 2: another Jay -------------------------------------------------------------------------------------------------------
def twin(frames, env, cues):
    crank, gear, mine = inside()
    jay, pale = toy("JAY"), toy("ECHO")
    spin, said = cues[0], cues[3]
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        turn = ramp(t, spin, spin + 0.4)
        stand(jay, f, 1.2, -1.0, face=-0.3 * turn + 0.6 * (1 - turn), t=t, shake=0.005 * math.sin(40 * t))
        face_anim(jay, f, t, 0.0, wide=1.0, scared=1.0)
        stand(pale, f, -1.4, 0.2, face=-0.3, t=t, phase=2.0, arms=SLEEP)
        asleep(pale, f, t, talk(t, said, said + 2.0))
        key(crank, f, rot=(0, 6.0, 0))
        key(gear, f, rot=(0, -3.0, 0))
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -8.0, 2.2), (-0.2, -6.4, 2.0), u), (-0.2, 0.6, 1.6))


# ---- 3: Theo at the little door -------------------------------------------------------------------------------------------
def outside(frames, env, cues):
    tw = tower_scene()
    boy = toy("THEO")
    folk = [(toy("OTIS"), -2.4, 0.6), (toy("PIP"), 2.4, 0.6), (toy("DOT"), -1.4, -0.8), (toy("MOM"), 1.6, -0.8)]
    pull = cues[2]
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        windows(f, 0.0)
        lean = 0.15 * ramp(t, cues[0], cues[0] + 0.4)
        stand(boy, f, 0.0, 1.5, face=PI, t=t, phase=1.0, lean=lean,
              arms={-1: mix(REST[-1], (-1.2, 0.1, -0.2), ramp(t, pull, pull + 0.3)), 1: REST[1]},
              shake=0.01 * math.sin(40 * t) * ramp(t, pull, pull + 0.2))
        face_anim(boy, f, t, 0.0, wide=0.3, scared=1.0)
        for i, (c, x, y) in enumerate(folk):
            sway = 0.06 * math.sin(2.0 * t + i)
            stand(c, f, x, y, face=face_to(x, y, 0.0, 1.5) + sway, t=t, phase=i, arms=SLEEP)
            face_anim(c, f, t, 0.3 * (0.5 + 0.5 * math.sin(6 * t)) * ramp(t, cues[1], cues[1] + 0.3), wide=1.0)
        pulse_tower(tw, f, t, 0.4)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -10.2, 2.4), (0.0, -9.0, 2.2), u), (0.0, 1.5, 1.7))


# ---- 4: the bell is learning your voice -----------------------------------------------------------------------------------
def learning(frames, env, cues):
    crank, gear, mine = inside()
    jay, pale = toy("JAY"), toy("ECHO")
    last = cues[3]
    words = card([("IT IS LEARNING", 0.2, RED), ("YOUR VOICE", 0.24, WHITE)], (0.0, -1.2, 3.2), 1.9)
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        point = ramp(t, cues[0], cues[0] + 0.4)
        stand(jay, f, 1.2, -1.0, face=-0.4, t=t, shake=0.004 * math.sin(40 * t))
        face_anim(jay, f, t, 0.0, wide=0.8, scared=1.0)
        stand(pale, f, -1.4, 0.2, face=-0.2, t=t, phase=2.0,
              arms={1: mix(SLEEP[1], (-2.6, -0.1, -0.3), point), -1: SLEEP[-1]})
        asleep(pale, f, t, talk(t, cues[2], last + 1.5))
        key(crank, f, rot=(0, 6.5, 0))
        key(gear, f, rot=(0, -3.0, 0))
        pop(words, f, t, last)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.4, -7.8, 2.2), (-0.4, -6.6, 2.0), u), (0.0, 1.0, 1.6))


# ---- 5: the crank runs and I cannot speak ---------------------------------------------------------------------------------
def crank_shot(frames, env, cues):
    crank, gear, mine = inside()
    jay = toy("JAY")
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        fast = ramp(t, cues[0], cues[0] + 0.8)
        stand(jay, f, 0.8, -1.0, face=0.0, t=t, shake=0.008 * math.sin(44 * t) * fast)
        gasp = ramp(t, cues[3], cues[3] + 0.3)
        face_anim(jay, f, t, 0.25 * gasp * (0.5 + 0.5 * math.sin(9 * t)), wide=1.0, scared=1.0)
        key(crank, f, rot=(0, 6.0 + 30.0 * t * fast, 0))
        key(gear, f, rot=(0, -3.0 - 15.0 * t * fast, 0))
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -8.0, 2.4), (0.4, -6.0, 2.0), u), (0.2, 0.6, 1.7))


# ---- 6: Wren sneaks round the tower ---------------------------------------------------------------------------------------
def wren(frames, env, cues):
    tw = tower_scene()
    girl = toy("WREN")
    folk = [(toy("OTIS"), -2.4, 1.0), (toy("DOT"), 2.2, 0.0), (toy("PIP"), 2.9, 1.6)]
    go = cues[0]
    said = cues[3]
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        windows(f, 0.0)
        step = ramp(t, go, go + 1.6)
        walking = ramp(t, go, go + 0.2) * (1 - ramp(t, go + 1.4, go + 1.6))
        x, y = -1.0 - 1.0 * step, -0.6 + 1.6 * step
        stand(girl, f, x, y, face=face_to(x, y, -2.0, 1.0) * step + 0.3 * (1 - step), t=t, step=walking,
              look=0.0)
        face_anim(girl, f, t, talk(t, said, said + 2.0), wide=1.0, scared=1.0)
        for i, (c, cx, cy) in enumerate(folk):
            stand(c, f, cx, cy, face=0.0, t=t, phase=i, arms=SLEEP)
            face_anim(c, f, t, 0.0, wide=1.0)
        pulse_tower(tw, f, t, 0.3)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((-0.6, -9.6, 2.4), (-1.4, -8.6, 2.2), u), (-1.2, 0.8, 1.7))


# ---- 7: a key falls through the window ------------------------------------------------------------------------------------
def key_fall(frames, env, cues):
    crank, gear, mine = inside()
    hinge = hatch()
    jay = toy("JAY")
    brass = box((0.1, -0.5, 4.0), (0.3, 0.08, 0.1), mat("tkey", (240, 190, 60), rough=0.25), 0.02)
    tag = headline("UNDER THE CRANK", 0.3, YELLOW, (0.0, -2.0, 2.6))
    drop, read = cues[0], cues[2]
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        fall = ramp(t, drop, drop + 0.35)
        key(brass, f, loc=(0.1, -0.5, 4.0 - 3.9 * fall))
        stoop = ramp(t, cues[1], cues[1] + 0.5)
        stand(jay, f, 0.9, -1.2, face=0.5 * stoop, t=t, nod=0.2 * stoop, shake=0.004 * math.sin(40 * t))
        face_anim(jay, f, t, 0.0, wide=0.8, scared=0.7)
        key(hinge, f, rot=(0, 0, 0))
        key(crank, f, rot=(0, 6.5, 0))
        key(gear, f, rot=(0, -3.0, 0))
        pop(tag, f, t, read)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -8.0, 2.8), (0.0, -6.6, 2.0), u), (0.0, 0.4, 1.0 + 0.5 * (1 - u)))


# ---- 8: the hatch ---------------------------------------------------------------------------------------------------------
def trapdoor(frames, env, cues):
    crank, gear, mine = inside()
    hinge = hatch()
    jay = toy("JAY")
    open_at = cues[1]
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        kneel = ramp(t, 0.0, 0.4)
        stand(jay, f, 0.5, -0.4, face=-0.5, t=t, crouch=0.5 * kneel * (1 - ramp(t, cues[2], cues[2] + 0.4)),
              shake=0.005 * math.sin(40 * t) * ramp(t, cues[3], cues[3] + 0.2))
        face_anim(jay, f, t, 0.0, wide=0.7 + 0.3 * ramp(t, cues[3], cues[3] + 0.3), scared=1.0)
        key(hinge, f, rot=(-1.9 * ramp(t, open_at, open_at + 0.6), 0, 0))
        key(crank, f, rot=(0, 6.5, 0))
        key(gear, f, rot=(0, -3.0, 0))
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -7.6, 3.2), (-0.4, -6.0, 3.0), u), (-0.6, 0.8, 0.6))


# ---- 9: two doors ---------------------------------------------------------------------------------------------------------
def end(frames, env, cues):
    crank, gear, mine = inside()
    jay, boy = toy("JAY"), toy("THEO")
    box((-1.4, 1.6, 1.0), (1.0, 0.1, 2.0), mat("doorA", (60, 120, 200), rough=0.5), 0.03)
    box((1.4, 1.6, 1.0), (1.0, 0.1, 2.0), mat("doorB", (120, 40, 50), rough=0.5), 0.03)
    sign_a = headline("A", 0.5, GREEN, (-1.4, 1.5, 2.4))
    sign_b = headline("B", 0.5, RED, (1.4, 1.5, 2.4))
    banners = [(headline(body, size, colour, (-0.1, -2.0, z)), wait)
               for body, z, size, colour, wait in (("FOLLOW", 3.1, 0.38, YELLOW, 0.0), ("FOR PART 5", 2.62, 0.34, WHITE, 0.2))]
    doors, follow = cues[1], cues[2]
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        point = ramp(t, doors, doors + 0.4)
        stand(jay, f, -0.9, -1.2, face=0.3, t=t, shake=0.006 * math.sin(38 * t))
        face_anim(jay, f, t, 0.0, wide=1.0, scared=1.0)
        stand(boy, f, 0.9, -0.4, face=-0.3, t=t, phase=1.0,
              arms={-1: mix(REST[-1], (-1.6, 0.1, -0.2), point), 1: REST[1]})
        face_anim(boy, f, t, talk(t, cues[0], follow - 0.2), wide=0.3, scared=0.6)
        key(crank, f, rot=(0, 6.5, 0))
        key(gear, f, rot=(0, -3.0, 0))
        pop(sign_a, f, t, doors)
        pop(sign_b, f, t, doors + 0.3)
        for banner, wait in banners:
            pop(banner, f, t, follow + wait, stop=cues[3] - 0.1)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -8.2, 2.2), (0.0, -7.2, 2.6), u), (0.0, 1.0, 1.6))


SHOTS = {"voice": voice, "twin": twin, "outside": outside, "learning": learning, "crank": crank_shot, "wren": wren,
         "key": key_fall, "hatch": trapdoor, "end": end}


run()
