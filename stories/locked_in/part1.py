"""Runs inside Blender: the nine shots of part 1, "In this town, nobody is locked in, except me".
blender -b --factory-startup --python part1.py -- job.json"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
_path = os.path.join(HERE, "world.py")
exec(compile(open(_path, encoding="utf-8").read(), _path, "exec"))   # the cast, the places and run()

DOOR_LOCK = (-2.61, 1.68, RZ + 0.78)          # where the red lock hangs on the bedroom door (world)
NEIGHBOURS = ("OTTO", "MAE", "LIV", "BRAM", "SUNNY", "ROSA")


def feet_set(parts):
    """The warm light of the hall, seen through the gap under the door."""
    box((-2.86, (DOORY[0] + DOORY[1]) / 2, RZ + 0.012), (0.1, DOORY[1] - DOORY[0], 0.02), mat("hallglow", WARM, emit=3.0, coat=0), 0, None)


def lantern(c):
    """OTTO's lantern in his right hand."""
    hand = [h for _, _, h, side in c["arms"] if side == 1][0]
    box((0, 0, -0.14), (0.16, 0.16, 0.2), mat("lantern", WARM, emit=5.0, coat=0), 0.04, hand)
    light("POINT", (0, 0, 0), 60, (1.0, 0.7, 0.4), shadow_soft_size=0.15).parent = hand


# ---- 1: the locked door ----------------------------------------------------------------------------------------------------------
def hook(frames, env, cues):
    sky_and_moon()
    street_across()
    parts = room()
    feet_set(parts)
    jay = put(toy("JAY"), parts["R"])
    woke, lockline = cues[2], cues[3]
    cam = pull(lens(3.2), 34)
    for f in range(1, frames + 1):
        t = f / FPS
        reach = ramp(t, woke, woke + 0.35)
        tug = reach * max(0.0, math.sin(13 * (t - woke - 0.5))) if t > woke + 0.5 else 0.0
        alive(jay, f, -2.0 + 0.05 * tug, 1.5, face=-PI / 2 + 0.3 * (1 - reach), t=t, mood=reach,
              arms={1: mix(REST[1], (-1.3 + 0.1 * tug, -0.03, -0.12), reach)}, lean=0.06 * reach - 0.05 * tug)
        face_anim(jay, f, t, talk(t, 0.0, woke - 0.2), wide=0.15 + 0.4 * ramp(t, woke, lockline), scared=0.9 * ramp(t, lockline, lockline + 0.3),
                  gaze=-0.9 * ramp(t, woke - 0.3, woke))
        door_swing(parts, f, 0.0, jolt=0.02 * tug)
        lock_glow(parts, f, 0.7 + 0.3 * math.sin(4 * t) + 0.8 * ramp(t, lockline, lockline + 0.2))
        u = ramp(t, woke, frames / FPS)
        shoot(cam, f, mix((1.3, -1.9, RZ + 1.45), (-1.0, 0.3, RZ + 1.0), u), mix((-1.9, 1.7, RZ + 1.0), (-2.62, 1.68, RZ + 0.85), u), t, shake=0.012,
              roll=0.04 * u)


# ---- 2: the window ---------------------------------------------------------------------------------------------------------------
def window(frames, env, cues):
    sky_and_moon()
    lamps = street_across()
    moon_fill((0.0, 10.0, 1.0), key_at=(0.0, 5.5, 4.8), power=1600, rim_power=2200)
    parts = room()
    jay = put(toy("JAY"), parts["R"])
    cam = pull(lens(3.0), 40)
    to_street, back = cues[1], cues[4]
    for f in range(1, frames + 1):
        t = f / FPS
        run_in = ramp(t, 0.0, 0.5)
        look_out = ramp(t, cues[0] + 0.3, cues[0] + 0.8)
        alive(jay, f, 1.2, 2.55 - 0.5 * (1 - run_in), face=PI, t=t,
              arms={-1: mix(REST[-1], (-0.5, 0.35, -0.9), look_out), 1: mix(REST[1], (-0.5, -0.35, -0.9), look_out)}, lean=0.05, step=0.0)
        c1 = t < to_street
        c3 = t >= back
        face_anim(jay, f, t, 0.0, wide=0.5 + 0.4 * ramp(t, back - 0.3, back), scared=0.6 * ramp(t, cues[3], back + 0.5), gaze=0.0)
        if c1:                                                              # outside, looking up at Jay in the window
            shoot(cam, f, (1.2, 8.5, 1.1), (1.2, 3.4, RZ + 1.35), t, shake=0.01)
        elif not c3:                                                        # Jay's own view of the street, panning
            u = ramp(t, to_street, back)
            shoot(cam, f, (1.2, BACK + 0.1, RZ + 1.5), (mix(-9.0, 9.0, u), 18.0, 1.0), t, shake=0.008, roll=0.03)
        else:                                                               # close on his face, from outside
            shoot(cam, f, (1.3, 5.4, RZ + 1.3), (1.2, 3.4, RZ + 1.4), t, shake=0.012)
        lens_mm = 30 if not c1 and not c3 else 44
        cam.data.lens = lens_mm
        cam.data.keyframe_insert("lens", frame=f)


# ---- 3: they all wave ------------------------------------------------------------------------------------------------------------
def wave(frames, env, cues):
    sky_and_moon()
    street_across()
    moon_fill((0.0, 8.6, 1.0), key_at=(-2.0, 1.0, 3.4))
    folk = []
    for i, name in enumerate(NEIGHBOURS):
        c = toy(name)
        if name == "OTTO":
            lantern(c)
        folk.append((c, -3.25 + 1.3 * i, 8.4 + 0.35 * (i % 2), i))
    stop, turn, smile = cues[1], cues[2], cues[3]
    cam = pull(lens(3.2), 30)
    for f in range(1, frames + 1):
        t = f / FPS
        walking = 1.0 - ramp(t, stop - 0.2, stop)
        for c, x, y, i in folk:
            xx = x - 1.4 * max(0.0, stop - t)
            facing = mix(PI / 2, 0.0, ramp(t, turn, turn + 0.5))
            hello = ramp(t, smile, smile + 0.3)
            sd = -1 if c is folk[0][0] else 1                      # Otto holds his lantern in the right hand, so he waves the left
            wv = {sd: mix(REST[sd], (-0.2, -sd * (2.55 - 0.15 * math.sin(9 * t)), -0.5 + 0.4 * math.sin(9 * t + 1.0)), hello)}
            alive(c, f, xx, y, face=facing, t=t, step=0.85 * walking, phase=0.0, arms=wv, look=0.0)
            face_anim(c, f, t, 0.0, glad=hello, wide=0.2 * ramp(t, stop, stop + 0.3))
        u = ramp(t, 0.0, frames / FPS)
        shoot(cam, f, (mix(0.0, 0.3, u), mix(-1.8, 0.6, u), 0.85), (0.0, 9.0, 1.2), t, shake=0.01, roll=0.0 + 0.05 * ramp(t, turn, smile))


# ---- 4: the footprints -----------------------------------------------------------------------------------------------------------
def prints(frames, env, cues):
    sky_and_moon(0.4, 0.014)
    avenue(length=52)
    gate(50.0)
    lines = []
    for col, dx in enumerate((-1.6, 0.0, 1.6)):
        lines.append([(dx + 0.25 * math.sin(0.4 * k + col), 47.0 - 1.9 * k) for k in range(26)])
    trails(frames, lines, power=5.0)
    sparkles(frames, ((-4, 4), (0, 46), (0.2, 3.5)), n=60)
    cam = pull(lens(4.0), 34)
    for f in range(1, frames + 1):
        t = f / FPS
        u = ramp(t, 0.0, frames / FPS)
        shoot(cam, f, (mix(0.0, 0.0, u), mix(-7.5, 30.0, u * u), mix(9.5, 4.2, u)), (0.0, mix(14.0, 52.0, u), 0.0), t, shake=0.01, roll=mix(0.0, 0.05, u))


# ---- 5: Mom behind the door ------------------------------------------------------------------------------------------------------
def mom(frames, env, cues):
    sky_and_moon()
    street_across()
    parts = room()
    feet_set(parts)
    jay = put(toy("JAY"), parts["R"])
    shadows = []
    for y in (1.18, 1.52):
        shadows.append(box((-2.87, y, RZ + 0.025), (0.12, 0.16, 0.03), mat("hallshade", (6, 4, 6), rough=0.9, coat=0), 0.01))
    ask = cues[4]
    cam = pull(lens(3.2), 36)
    for f in range(1, frames + 1):
        t = f / FPS
        near = ramp(t, 0.0, 0.5)
        sc = ramp(t, cues[0], cues[0] + 0.15)
        for s in shadows:
            key(s, f, scale=(sc,) * 3)
        flare = ramp(t, ask, ask + 0.2)
        alive(jay, f, -2.05, 1.62, face=-PI / 2 + 0.5, t=t, mood=0.6 + 0.4 * flare, lean=0.05 + 0.05 * flare,
              arms={1: mix(REST[1], (-1.25, -0.05, -0.15), near)})
        face_anim(jay, f, t, 0.0, wide=0.3, scared=0.7 * ramp(t, cues[1], cues[1] + 0.4), sad=0.0, gaze=-0.6)
        door_swing(parts, f, 0.0, jolt=0.012 * math.sin(30 * t) * ramp(t, cues[2], cues[2] + 0.2) * (1 - flare) + 0.03 * flare * math.sin(40 * t))
        lock_glow(parts, f, 0.8 + 0.2 * math.sin(5 * t) + 1.2 * flare)
        u = ramp(t, 0.0, frames / FPS)
        shoot(cam, f, mix((1.2, -1.4, RZ + 1.3), (0.1, -0.1, RZ + 1.15), u), (-2.3, 1.6, RZ + 1.0), t, shake=0.01, roll=mix(0.0, 0.09, u))


# ---- 6: the key and the note -----------------------------------------------------------------------------------------------------
def key_note(frames, env, cues):
    sky_and_moon()
    street_across()
    parts = room()
    feet_set(parts)
    jay = put(toy("JAY"), parts["R"])
    gold = mat("keygold", (240, 190, 80), emit=1.0, rough=0.25, coat=0.4)
    k = empty((-2.72, 1.35, RZ + 0.03))
    torus((0, 0, 0), 0.05, 0.014, gold, rot=(0, 0, 0), parent=k)
    box((0.12, 0, 0), (0.18, 0.028, 0.02), gold, 0.008, k)
    box((0.19, 0, -0.02), (0.03, 0.028, 0.05), gold, 0.006, k)
    note = box((-2.72, 1.6, RZ + 0.012), (0.24, 0.17, 0.008), mat("paper", (244, 238, 220), rough=0.8, coat=0), 0.003)
    words = text3d("RUN WHEN THE\nLAMPS GO OUT", 0.034, (40, 40, 60), 0.0, note, (0, 0, 0.007))
    words.rotation_euler = (0, 0, 0)
    cam = pull(lens(2.6), 36)
    slide, read, hand = cues[0], cues[2], cues[3]
    for f in range(1, frames + 1):
        t = f / FPS
        s = ramp(t, slide, slide + 0.9)
        key(k, f, loc=(-2.72 + 0.95 * s, 1.35, RZ + 0.03), rot=(0, 0, 0.4 * s))
        key(note, f, loc=(-2.72 + 0.75 * s, 1.6 - 0.1 * s, RZ + 0.012), rot=(0, 0, -0.25 * s))
        down = ramp(t, read - 0.5, read)
        alive(jay, f, -1.75, 1.95, face=-PI / 2 + 0.35 * ramp(t, slide, slide + 0.5), t=t, crouch=0.75 * down, lean=0.2 * down)
        face_anim(jay, f, t, 0.0, wide=0.6, scared=0.4 * ramp(t, hand, hand + 0.4), gaze=-0.8 * (1 - down))
        shoot(cam, f, mix((-0.5, 0.2, RZ + 0.42), (0.0, -0.4, RZ + 1.35), down), mix((-2.3, 1.45, RZ + 0.05), (-2.0, 1.6, RZ + 0.5), down), t,
              shake=0.01, roll=0.06 * down)


# ---- 7: the lamps go out, the lock opens ----------------------------------------------------------------------------------------------
def lamps_out(frames, env, cues):
    sky_and_moon()
    lamps = street_across()
    moon_fill((0.0, 10.0, 1.0), key_at=(0.0, 5.5, 4.8), power=1600, rim_power=2200)
    parts = room()
    prints = trails(frames, [[(-8.0 + 1.5 * k, 6.2 + 0.2 * math.sin(k)) for k in range(12)], [(8.0 - 1.5 * k, 6.9) for k in range(12)]], power=5.0)
    jay = put(toy("JAY"), parts["R"])
    clickline, openline = cues[2], cues[3]
    cam = pull(lens(3.2), 38)
    for f in range(1, frames + 1):
        t = f / FPS
        for i, lp in enumerate(lamps):
            lamp_level(lp, f, 1.0 - ramp(t, cues[0] + 0.4 * i, cues[0] + 0.4 * i + 0.25))
        footprint_light(f, 1.0 - ramp(t, cues[1], cues[1] + 0.9))
        near_door = t >= clickline - 0.05
        alive(jay, f, -1.85 if near_door else 1.2, 0.3 if near_door else 2.5, face=(-PI / 2 + 0.35) if near_door else PI, t=t, mood=0.7,
              arms={1: REST[1], -1: REST[-1]})
        face_anim(jay, f, t, 0.0, wide=0.5, scared=0.7)
        pop_open = ramp(t, openline, openline + 0.25)
        lock_open(parts, f, pop_open)
        lock_glow(parts, f, 1.0 * (1 - 0.9 * pop_open) + 0.8 * ramp(t, clickline, clickline + 0.1) * (1 - pop_open))
        door_swing(parts, f, 0.12 * ramp(t, openline + 0.2, openline + 0.9), jolt=0.0)
        if not near_door:
            shoot(cam, f, (0.2, 0.4, RZ + 1.45), (1.3, BACK, RZ + 1.5), t, shake=0.01)
        else:
            u = ramp(t, clickline, frames / FPS)
            shoot(cam, f, mix((1.2, -1.8, RZ + 1.4), (-0.3, -0.4, RZ + 1.2), u), mix((-1.9, 1.6, RZ + 1.0), (-2.5, 1.68, RZ + 0.85), u), t, shake=0.008, roll=0.04)


# ---- 8: the run ------------------------------------------------------------------------------------------------------------------------
def run_away(frames, env, cues):
    sky_and_moon(0.45, 0.02)
    avenue(length=44)
    sparkles(frames, ((-4, 4), (0, 40), (0.2, 3.0)), n=40, colour=(255, 120, 130))
    jay = toy("JAY")
    folk = [(toy(n), (-1.0 if i % 2 else 1.0) * (0.7 + 0.45 * (i // 2)), 6.5 + 2.3 * i) for i, n in enumerate(NEIGHBOURS)] + \
           [(toy("MOM"), 0.0, 5.0)]
    marks = []
    for k in range(10):
        marks.append(foot(0.12 * (1 if k % 2 else -1), 25.0 - 2.1 * k, k % 2 == 0, RED, 5.0, turn=0.0))
    for k, m in enumerate(marks):
        m.scale = (0.001,) * 3
    dur = frames / FPS
    speed = 3.0
    cam = pull(lens(3.0), 32)
    for f in range(1, frames + 1):
        t = f / FPS
        jy = 28.0 - speed * t
        alive(jay, f, 0.0, jy, face=0.0, t=t, step=1.5, lean=0.18, mood=1.0)
        face_anim(jay, f, t, talk(t, 0.0, cues[1] - 0.3) * 0.6, wide=0.5, scared=1.0)
        for k, m in enumerate(marks):
            at = (28.0 - (25.0 - 2.1 * k)) / speed
            key(m, f, scale=((1.0 if t >= at else 0.001),) * 3)
        smiling = ramp(t, cues[3] - 0.3, cues[3])
        for c, dx, off in folk:
            alive(c, f, dx, jy + off, face=0.0, t=t, step=0.8, phase=dx)
            face_anim(c, f, t, 0.0, glad=0.4 + 0.6 * smiling)
        u = ramp(t, 0.0, dur)
        shoot(cam, f, (mix(0.4, -0.3, u), 1.2, mix(0.75, 0.55, u)), (0.0, mix(16.0, 12.0, u), mix(1.2, 1.0, u)), t, shake=0.02, roll=mix(0.03, -0.04, u))


# ---- 9: the lock across the road --------------------------------------------------------------------------------------------------
def edge(frames, env, cues):
    sky_and_moon(0.45, 0.02)
    avenue(length=34)
    gate(32.0)
    lock = red_lock((0.55, 27.0, 2.3), 1.0)
    moon_fill((0.0, 22.0, 1.0), key_at=(1.2, 29.5, 3.2), power=1100, rim_power=1200)
    jay = toy("JAY")
    line = [(toy(n), (-1.6 + 0.64 * i), 17.0 + 0.5 * (i % 2)) for i, n in enumerate(("OTTO", "MAE", "LIV", "BRAM", "SUNNY", "ROSA", "MOM"))]
    sparkles(frames, ((-4, 4), (14, 32), (0.2, 3.5)), n=30, colour=(255, 120, 130))
    ask, echo, follow = cues[2], cues[4], cues[3]
    cam = pull(lens(3.0), 36)
    for f in range(1, frames + 1):
        t = f / FPS
        alive(jay, f, 0.0, 24.0, face=PI, t=t, mood=1.0, lean=0.04, arms={1: mix(REST[1], (-0.2, -2.4 + 0.2 * math.sin(7 * t), -0.5), ramp(t, follow, follow + 0.3))})
        face_anim(jay, f, t, talk(t, 0.0, ask - 0.3) * 0.4, wide=0.7 * ramp(t, 0.0, 0.8), scared=0.7)
        for c, x, y in line:
            alive(c, f, x, y, face=PI, t=t, phase=x)
            face_anim(c, f, t, 0.0, glad=1.0)
        key(lock, f, rot=(0, 0.0, 0.08 * math.sin(2 * t)), loc=(0.55, 27.0, 2.3 + 0.05 * math.sin(1.7 * t)))
        u = ramp(t, 0.0, frames / FPS)
        shoot(cam, f, (mix(1.0, 0.3, u), mix(30.5, 29.3, u), mix(1.2, 1.6, u)), (0.0, 23.0, mix(1.3, 1.5, u)), t, shake=0.012, roll=mix(-0.04, 0.0, u))


SHOTS = {"hook": hook, "window": window, "wave": wave, "prints": prints, "mom": mom, "key": key_note, "lamps": lamps_out, "run": run_away, "end": edge}


run()
