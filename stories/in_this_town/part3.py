"""Runs inside Blender: the nine shots of part 3, "In this town, eyes open when the clock strikes nine".
blender -b --factory-startup --python part3.py -- job.json"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
for _file in ("world.py", "night.py"):
    _path = os.path.join(HERE, _file)
    exec(compile(open(_path, encoding="utf-8").read(), _path, "exec"))   # the cast, the places and run()

CAST.update({
    "MOM": dict(shirt=(190, 100, 150), pants=(70, 70, 110), hair=(120, 70, 40), style="long", outfit="stripe", bow=(250, 230, 120)),
    "DAD": dict(shirt=(90, 130, 170), pants=(60, 56, 70), hair=(70, 50, 40), style="cap", outfit="vest", sleeves=True),
    "THEO": dict(shirt=(200, 200, 230), pants=(50, 50, 70), hair=(60, 50, 40), style="cap", outfit="overall"),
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


# ---- 1: every eye is open -------------------------------------------------------------------------------------------------
def stare(frames, env, cues):
    tw = tower_scene()
    jay, boy = toy("JAY"), toy("THEO")
    folk = [(toy("OTIS"), -2.0, 2.0), (toy("WREN"), -1.2, 1.2), (toy("DOT"), 1.2, 1.2), (toy("PIP"), 2.0, 2.0)]
    title = card([("PART 3", 0.3, YELLOW), ("EYES OPEN", 0.16, GREY)], (0.0, -2.0, 2.6), 1.8)
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        windows(f, 0.0)
        stand(jay, f, -0.65, -1.0, face=0.3, t=t, shake=0.005 * math.sin(38 * t))
        face_anim(jay, f, t, 0.0, wide=1.0, scared=1.0)
        stand(boy, f, 0.65, -1.0, face=-0.4, t=t, phase=1.0)
        face_anim(boy, f, t, 0.0, wide=0.4, scared=0.5)
        for i, (c, x, y) in enumerate(folk):
            stand(c, f, x, y, face=0.0, t=t, phase=i, arms=SLEEP)
            face_anim(c, f, t, 0.0, wide=1.0)
        pop(title, f, t, 0.1, stop=cues[2] - 0.1)
        pulse_tower(tw, f, t, 0.3)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -10.4, 2.6), (0.0, -9.2, 2.4), u), (0.0, 0.0, 1.8))


# ---- 2: you tricked me ----------------------------------------------------------------------------------------------------
def sorry(frames, env, cues):
    tw = tower_scene()
    jay, boy = toy("JAY"), toy("THEO")
    yank, shoes, plea = cues[0], cues[2], cues[3]
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        windows(f, 0.0)
        pull = ramp(t, yank, yank + 0.3)
        stand(jay, f, -0.2 - 0.6 * pull, -1.0, face=0.6 - 0.2 * pull, t=t, shake=0.006 * math.sin(40 * t))
        face_anim(jay, f, t, talk(t, cues[1], shoes - 0.1), wide=0.8, scared=0.8)
        stand(boy, f, 0.8, -1.0, face=-0.4 * (1 - ramp(t, shoes, shoes + 0.4)), t=t, phase=1.0, nod=0.2 * ramp(t, shoes, shoes + 0.4))
        face_anim(boy, f, t, talk(t, plea, frames / FPS), wide=0.3, scared=1.0)
        pulse_tower(tw, f, t, 0.2)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -9.2, 2.3), (0.0, -8.4, 2.1), u), (0.0, 0.0, 1.7))


# ---- 3: the tower needs someone awake -------------------------------------------------------------------------------------
def truth(frames, env, cues):
    tw = tower_scene()
    jay, boy = toy("JAY"), toy("THEO")
    year, now = cues[2], cues[3]
    words = card([("ONE AWAKE", 0.2, AMBER), ("EVERY NIGHT", 0.16, WHITE)], (0.0, -2.0, 2.9), 1.8)
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        windows(f, 0.0)
        stand(jay, f, -0.9, -1.0, face=0.4, t=t)
        face_anim(jay, f, t, 0.0, wide=0.7 + 0.3 * ramp(t, now, now + 0.3), scared=0.9)
        stand(boy, f, 0.9, -1.0, face=-0.4, t=t, phase=1.0, arms={-1: mix(REST[-1], (-1.2, 0.1, -0.2), ramp(t, year, year + 0.3)), 1: REST[1]})
        face_anim(boy, f, t, talk(t, cues[0], frames / FPS - 0.3), wide=0.3, scared=1.0)
        pop(words, f, t, cues[0] + 0.2)
        pulse_tower(tw, f, t, ramp(t, now, now + 0.3))
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -8.4, 2.4), (0.0, -7.4, 2.2), u), (0.0, 0.0, 1.8))


# ---- 4: Wren wakes up -----------------------------------------------------------------------------------------------------
def wren(frames, env, cues):
    tw = tower_scene()
    jay, girl = toy("JAY"), toy("WREN")
    folk = [(toy("OTIS"), -2.4, 2.0), (toy("DOT"), 2.0, 1.4), (toy("PIP"), 2.9, 2.0)]
    said = cues[2]
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        windows(f, 0.0)
        step = ramp(t, cues[0], cues[0] + 1.4)
        walking = ramp(t, cues[0], cues[0] + 0.2) * (1 - ramp(t, cues[0] + 1.2, cues[0] + 1.4))
        x, y = -1.8 + 1.0 * step, 1.4 - 1.8 * step
        stand(girl, f, x, y, face=face_to(x, y, 0.6, -1.4), t=t, step=walking)
        face_anim(girl, f, t, talk(t, said, said + 2.2), wide=1.0, scared=1.0)
        stand(jay, f, 0.6, -1.4, face=0.6 * face_to(0.6, -1.4, x, y) * ramp(t, cues[0], cues[0] + 0.8), t=t)
        face_anim(jay, f, t, 0.0, wide=0.8, scared=0.9)
        for i, (c, cx, cy) in enumerate(folk):
            stand(c, f, cx, cy, face=0.0, t=t, phase=i, arms=SLEEP)
            face_anim(c, f, t, 0.0, wide=1.0)
        pulse_tower(tw, f, t, 0.3)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -9.8, 2.4), (0.0, -8.8, 2.2), u), (-0.2, 0.3, 1.7))


# ---- 5: the hum ------------------------------------------------------------------------------------------------------------
def hum(frames, env, cues):
    tw = tower_scene()
    jay = toy("JAY")
    ring = [toy(n) for n in ("OTIS", "PIP", "MOM", "DAD")]
    arc = (0.1, 0.3, 0.7, 0.9)                  # nobody stands right behind Jay, so he stays in view
    close = cues[2]
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        windows(f, 0.0)
        stand(jay, f, 0.0, -1.0, face=0.0, t=t, shake=0.006 * math.sin(40 * t))
        face_anim(jay, f, t, 0.0, wide=1.0, scared=1.0)
        come = ramp(t, close, frames / FPS)
        moving = ramp(t, close, close + 0.2)
        radius = 3.0 - 0.9 * come
        for i, c in enumerate(ring):
            a = PI * arc[i]                             # an arc behind and at both sides of Jay
            x, y = radius * math.cos(a), -1.0 + radius * math.sin(a)
            stand(c, f, x, y, face=face_to(x, y, 0.0, -1.0), t=t, phase=i, step=moving, arms=SLEEP)
            face_anim(c, f, t, 0.3 * (0.5 + 0.5 * math.sin(6 * t)) * ramp(t, cues[0], cues[0] + 0.3), wide=1.0)
        pulse_tower(tw, f, t, ramp(t, cues[0], cues[0] + 0.5))
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, (0.0, -9.0 + 0.8 * u, 4.2), (0.0, 0.4, 1.2))


# ---- 6: inside the tower ---------------------------------------------------------------------------------------------------
def room(frames, env, cues):
    crank, gear, mine = inside()
    jay = toy("JAY")
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        walk = ramp(t, 0.0, 1.2)
        stand(jay, f, 0.6, -2.2 + 1.4 * walk, face=0.0, t=t, step=ramp(t, 0.0, 0.15) * (1 - ramp(t, 1.0, 1.2)))
        face_anim(jay, f, t, 0.0, wide=0.8, scared=0.7)
        key(crank, f, rot=(0, 0.0, 0.0))
        key(gear, f, rot=(0, 0.0, 0.0))
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -8.2, 2.6), (0.0, -7.2, 2.3), u), (0.0, 1.6, 1.5))


# ---- 7: the names ----------------------------------------------------------------------------------------------------------
def names(frames, env, cues):
    crank, gear, mine = inside()
    jay = toy("JAY")
    label = headline("JAY", 0.34, YELLOW, (2.8, 2.5, 0.8))
    last = cues[3]
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        look = ramp(t, last - 0.6, last)
        stand(jay, f, -0.2, 0.0, face=1.0 + 1.0 * look, t=t, nod=0.1)
        face_anim(jay, f, t, 0.0, wide=0.6 + 0.4 * look, scared=0.5 + 0.5 * look)
        key(crank, f, rot=(0, 0.0, 0.0))
        key(gear, f, rot=(0, 0.0, 0.0))
        pop(label, f, t, last)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((-1.2, -6.6, 1.8), (1.4, -5.8, 1.5), u), (-1.0 + 3.4 * u, 3.2, 0.9))


# ---- 8: the door slams -----------------------------------------------------------------------------------------------------
def shut(frames, env, cues):
    crank, gear, mine = inside()
    jay = toy("JAY")
    slam, whisper, turn = cues[0], cues[1], cues[2]
    words = card([("sorry,", 0.16, GREY), ("Jay", 0.26, AMBER)], (0.0, -1.2, 3.0), 1.5)
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        jolt = 0.12 * math.sin(60 * t) * (1 - ramp(t, slam, slam + 0.5)) * ramp(t, slam - 0.05, slam)
        stand(jay, f, 0.6, -1.0, face=0.0, t=t, shake=0.01 * math.sin(40 * t) * ramp(t, slam, slam + 0.2))
        face_anim(jay, f, t, 0.0, wide=1.0, scared=1.0)
        spin = ramp(t, turn, frames / FPS)
        key(crank, f, rot=(0, 6.0 * spin, 0))
        key(gear, f, rot=(0, -3.0 * spin, 0))
        pop(words, f, t, whisper)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, (jolt, -7.8 + 0.6 * u, 2.4 + jolt), (0.0, 1.0, 1.5))


# ---- 9: a voice in the dark -------------------------------------------------------------------------------------------------
def end(frames, env, cues):
    crank, gear, mine = inside()
    jay = toy("JAY")
    voice, part_four = cues[2], cues[3]
    words = card([("DO NOT TRUST", 0.2, RED), ("THEO", 0.3, WHITE)], (0.0, -1.4, 3.4), 2.0)
    banners = [(headline(body, size, colour, (-0.1, -2.0, z)), wait)
               for body, z, size, colour, wait in (("FOLLOW", 3.1, 0.38, YELLOW, 0.0), ("FOR PART 4", 2.62, 0.34, WHITE, 0.2))]
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        rise = ramp(t, cues[0], frames / FPS)
        stand(jay, f, 0.6, -1.0, face=0.0, t=t, shake=0.006 * math.sin(38 * t))
        face_anim(jay, f, t, 0.0, wide=1.0, scared=1.0)
        key(crank, f, rot=(0, 6.0 + 8.0 * rise, 0))
        key(gear, f, rot=(0, -3.0 - 4.0 * rise, 0))
        pop(words, f, t, voice, stop=part_four - 0.1)
        for banner, wait in banners:
            pop(banner, f, t, part_four + wait)
        aim(cam, f, mix((0.0, -8.0, 2.2), (0.0, -7.2, 3.0), rise), (0.0, 1.0, mix(1.4, 2.6, rise)))


SHOTS = {"stare": stare, "sorry": sorry, "truth": truth, "wren": wren, "hum": hum, "room": room, "names": names,
         "shut": shut, "end": end}


run()
