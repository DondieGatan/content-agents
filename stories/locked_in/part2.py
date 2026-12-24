"""Runs inside Blender: the seven shots of part 2, "In this town, I opened the lock" (realistic people, street and light).
blender -b --factory-startup --python part2.py -- job.json"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
_path = os.path.join(HERE, "world2.py")
exec(compile(open(_path, encoding="utf-8").read(), _path, "exec"))   # realistic cast, street, gate, lock, run()

CROWD = (("OTTO", -2.5, -11.6), ("SUNNY", -1.55, -10.2), ("MAE", -0.95, -12.4), ("BRAM", 1.0, -11.0), ("ROSA", 1.75, -12.6), ("LIV", 2.6, -10.4))


def watchers(names, glad=0.45):
    """The townspeople, standing and smiling, as (person, x, y, face) records."""
    out = []
    for i, (n, x, y) in enumerate(CROWD):
        if n in names:
            out.append((person(n), x, y, PI + 0.05 * (i - 2.5)))
    return out


def idle(c, f, t, x, y, face, i=0, glad=0.45, **kw):
    move(c, f, x, y, face=face, t=t, phase=i * 1.7, **kw)
    face_real(c, f, t, glad=glad, wide=0.1, gaze=0.0)


def people_light(target, key_at, key_power=900, rim_power=1400, rim_at=None, warm=None):
    """A soft cool key on faces from the camera side, a rim from behind, and (optional) a warm or red kicker."""
    light("AREA", key_at, key_power, (0.66, 0.76, 1.0), size=3.5, target=target)
    light("AREA", rim_at or (target[0] + 1.2, target[1] + 5.0, 3.2), rim_power, (0.6, 0.72, 1.0), size=3.0, target=(target[0], target[1], 1.2))
    if warm:
        light("AREA", warm[0], warm[1], warm[2], size=2.0, target=target)


def lip(env, f):
    """The narrator's mouth follows the voice: the louder the word, the wider it opens."""
    return min(0.55, env[f - 1] * 1.0)


def lookat(cam, f, loc, target, t=0.0, roll=0.0, shake=0.008, seed=0.0):
    shoot(cam, f, loc, target, t, roll=roll, shake=shake, seed=seed)


# ---- 1: the walk to the lock -----------------------------------------------------------------------------------------------------
def hook(frames, env, cues):
    town()
    parts = gate_real()
    people_light((0, -6.0, 1.4), (-2.5, -13.5, 4.5), 450, 900, rim_at=(0.5, 0.5, 3.4), warm=((0.0, -1.2, 1.9), 60, (1.0, 0.16, 0.2)))
    jay = person("JAY")
    crowd = watchers(("OTTO", "SUNNY", "MAE", "BRAM", "ROSA", "LIV"))
    post(glow=0.9, size=0.6, threshold=0.75)
    cam = pull(lens(2.2), 30)
    dur = frames / FPS
    v = 0.78
    for f in range(1, frames + 1):
        t = f / FPS
        jy = -9.4 + v * t
        move(jay, f, 0.0, jy, face=PI, t=t, dist=v * t, gait="walk", mood=0.6)
        face_real(jay, f, t, openness=lip(env, f), scared=0.55, gaze=0.0, wide=0.2)
        for i, (c, x, y, fc) in enumerate(crowd):
            idle(c, f, t, x, y, fc, i)
        lock_state(parts, f, 0.85 + 0.15 * math.sin(5.0 * t))
        gates_open(parts, f, 0.0)
        u = ramp(t, 0.0, dur)
        lookat(cam, f, mix((0.15, -15.2, 0.85), (0.35, -12.2, 1.45), u), (0.0, jy + 1.6, mix(1.2, 1.55, u)), t, roll=mix(0.03, -0.02, u), shake=0.012)


# ---- 2: the key ------------------------------------------------------------------------------------------------------------------
def key_note(frames, env, cues):
    town()
    parts = gate_real()
    people_light((0, -2.9, 1.5), (-1.8, -0.2, 2.8), 260, 700, rim_at=(-1.0, -7.0, 3.0), warm=((0.2, -0.6, 1.6), 22, (1.0, 0.1, 0.14)))
    jay = person("JAY")
    kp = key_prop(hand_of(jay, 1))
    post(glow=0.8, size=0.5, threshold=0.8)
    cam = pull(lens(1.8), 46)
    raise_at, see_lock = cues[1], cues[2]
    dur = frames / FPS
    for f in range(1, frames + 1):
        t = f / FPS
        up = ramp(t, raise_at, raise_at + 0.8)
        move(jay, f, 0.0, -2.9, face=PI, t=t, mood=0.7,
             arms={1: mix(REST3[1], (-1.05, 0.1, -1.5), up)}, fingers={1: 0.9 * up + 0.3 * (1 - up)}, look=-0.1 * ramp(t, see_lock, see_lock + 0.6))
        face_real(jay, f, t, openness=lip(env, f),
                  sad=0.5, scared=0.2, gaze=0.0, gazey=0.25 * ramp(t, see_lock - 0.3, see_lock) - 0.35 * up * (1 - ramp(t, see_lock - 0.3, see_lock)))
        lock_state(parts, f, 0.9 + 0.1 * math.sin(4.0 * t))
        gates_open(parts, f, 0.0)
        u = ramp(t, 0.0, dur)
        lookat(cam, f, mix((0.5, -0.45, 1.52), (0.35, -0.8, 1.5), u), (0.0, -2.9, 1.42), t, roll=mix(-0.03, 0.02, u), shake=0.01, seed=2.0)


# ---- 3: the lock opens -----------------------------------------------------------------------------------------------------------
def open_lock(frames, env, cues):
    town()
    parts = gate_real()
    people_light((-0.2, -0.6, 1.5), (-3.2, -3.8, 3.0), 380, 700, rim_at=(1.0, 3.0, 3.0), warm=((0.6, -1.5, 1.7), 40, (1.0, 0.12, 0.16)))
    jay = person("JAY")
    kp = key_prop(hand_of(jay, -1))
    post(glow=1.0, size=0.6, threshold=0.7)
    cam = pull(lens(2.4), 34)
    click, gates = cues[1], cues[2]
    dur = frames / FPS
    face_in = face_to(-0.5, -0.62, 0.0, -0.22)
    for f in range(1, frames + 1):
        t = f / FPS
        reach = ramp(t, 0.2, 1.4) * (1 - ramp(t, click + 1.2, click + 2.0))
        back = ramp(t, click + 0.8, click + 2.2)                              # he steps back and watches the gates
        jx, jy = -0.5 - 0.5 * back, -0.62 - 0.9 * back
        turned = face_to(jx, jy, 0.0, -0.22) if back < 1 else face_to(jx, jy, 0.0, 2.5)
        move(jay, f, jx, jy, face=mix(face_in, face_to(jx, jy, 0.0, 2.5), back), t=t, mood=0.7,
             arms={-1: mix(REST3[-1], (-1.42, 0.0, -0.3), reach)}, fingers={-1: 0.9 * reach + 0.3 * (1 - reach)}, lean=0.06 * reach)
        face_real(jay, f, t, openness=lip(env, f), scared=0.3, sad=0.25, wide=0.3 * ramp(t, gates, gates + 0.5), gaze=0.0)
        shack = ramp(t, click, click + 0.3)
        fall = ramp(t, click + 0.15, click + 1.0)
        glow = 1.0 - ramp(t, click, click + 0.5)
        lock_state(parts, f, max(0.02, glow), open_=shack, drop=fall)
        gates_open(parts, f, ramp(t, gates, gates + 3.2))
        u = ramp(t, 0.0, dur)
        lookat(cam, f, mix((-1.9, -3.2, 1.5), (-2.3, -3.4, 1.35), u), (mix(-0.2, 0.0, u), mix(-0.4, 2.5, ramp(t, gates, dur)), mix(1.5, 1.2, u)), t, roll=mix(0.02, -0.01, u), shake=0.01, seed=3.0)


# ---- 4: Mae and the line ---------------------------------------------------------------------------------------------------------
def mae_line(frames, env, cues):
    town()
    parts = gate_real()
    gates_open(parts, 1, 1.0)
    lock_state(parts, 1, 0.05, open_=1.0, drop=1.0)
    people_light((0, -0.4, 1.1), (-3.0, -4.2, 3.0), 360, 700, rim_at=(2.0, 5.0, 3.0))
    mae, jay = person("MAE"), person("JAY")
    crowd = watchers(("OTTO", "SUNNY", "BRAM", "ROSA", "LIV"))
    post(glow=0.9, size=0.6, threshold=0.75)
    stride, pulled, smile = cues[0] + 0.6, cues[2] - 0.2, cues[3]
    print_obj = foot(0.19, 0.32, True, BLUE, 6.0, scale=1.1, z=0.0)
    cam = pull(lens(2.6), 38)
    dur = frames / FPS
    v = 0.8
    for f in range(1, frames + 1):
        t = f / FPS
        walk_in = min(t, (0.28 + 5.0) / v) * v                       # distance walked
        my = (0.35 - v * pulled) + v * min(t, pulled)
        back = ramp(t, pulled, pulled + 1.5)
        my = my - back * 2.4                                          # dragged back toward town
        move(mae, f, 0.1, my, face=PI, t=t, dist=(v * min(t, pulled)) + 0.9 * (t - pulled) * (t > pulled), gait="walk", mood=0.5 + 0.5 * back,
             arms={1: mix(REST3[1], (-1.3, -0.1, -0.25), back), -1: mix(REST3[-1], (-1.3, 0.1, -0.25), back)} if t > pulled - 0.4 else None)
        face_real(mae, f, t, openness=0.0, glad=0.75, scared=0.8 * ramp(t, pulled - 0.2, pulled + 0.5), wide=0.5 * ramp(t, pulled, pulled + 0.4), gaze=0.0)
        shown = ramp(t, pulled - 0.35, pulled - 0.2)
        key(print_obj, f, loc=(0.19, mix(0.32, -2.1, back), 0.012), scale=(1.1 * shown + 0.001,) * 3)
        move(jay, f, 1.8, -1.6, face=PI - 0.6, t=t, mood=0.6, phase=3.0)
        face_real(jay, f, t, scared=0.4, wide=0.2, gaze=-0.5)
        for i, (c, x, y, fc) in enumerate(crowd):
            idle(c, f, t, x * 0.9 + 0.2, y + 5.0, fc, i)
        u = ramp(t, 0.0, dur)
        lookat(cam, f, mix((-2.8, -3.3, 0.5), (-2.5, -3.0, 0.6), u), (0.1, mix(-0.2, -0.8, u), 0.75), t, roll=0.02, shake=0.009, seed=4.0)


# ---- 5: the understanding --------------------------------------------------------------------------------------------------------
def realize(frames, env, cues):
    town()
    parts = gate_real()
    gates_open(parts, 1, 1.0)
    lock_state(parts, 1, 0.0, open_=1.0, drop=1.0)
    people_light((0, -2.7, 1.5), (-1.2, -0.6, 2.6), 260, 700, rim_at=(1.0, -7.0, 3.2))
    jay = person("JAY")
    post(glow=0.8, size=0.5, threshold=0.8)
    cam = pull(lens(1.8), 85)
    dur = frames / FPS
    for f in range(1, frames + 1):
        t = f / FPS
        move(jay, f, 0.0, -2.7, face=PI - 0.15, t=t, mood=0.9, look=0.05 * math.sin(0.6 * t))
        face_real(jay, f, t, openness=lip(env, f), sad=0.85 * ramp(t, 0.0, 2.0), scared=0.3, lids=0.15,
                  gaze=-0.5 * (1 - ramp(t, 0.0, 1.5)) + 0.0, gazey=-0.1 * ramp(t, 2.0, 3.0))
        u = ramp(t, 0.0, dur)
        lookat(cam, f, mix((0.55, -0.55, 1.5), (0.4, -0.95, 1.52), u), (0.0, -2.7, mix(1.5, 1.53, u)), t, roll=mix(-0.03, 0.0, u), shake=0.006, seed=5.0)


# ---- 6: the first step out -------------------------------------------------------------------------------------------------------
def step_out(frames, env, cues):
    town()
    parts = gate_real()
    gates_open(parts, 1, 1.0)
    lock_state(parts, 1, 0.0, open_=1.0, drop=1.0)
    people_light((0, 3.0, 1.4), (1.6, 9.0, 3.0), 380, 600, rim_at=(-1.0, -4.0, 3.6))
    jay = person("JAY")
    wavers = [(person(n), x) for n, x in (("OTTO", -2.5), ("MAE", -1.4), ("LIV", -0.45), ("BRAM", 0.55), ("SUNNY", 1.45), ("ROSA", 2.4))]
    prints = []
    v = 1.0
    for k in range(16):
        py = 0.5 + 0.62 * k
        prints.append((py, foot((0.09 if k % 2 else -0.09), py, k % 2 == 0, BLUE, 6.0, scale=1.0, z=0.0)))
    sparkles(frames, ((-3, 3), (0, 14), (0.1, 2.6)), n=26)
    post(glow=1.0, size=0.7, threshold=0.7)
    cam = pull(lens(2.0), 40)
    dur = frames / FPS
    for f in range(1, frames + 1):
        t = f / FPS
        jy = -1.5 + v * t
        move(jay, f, 0.0, jy, face=0.0 if False else PI, t=t, dist=v * t, gait="walk", mood=0.3)
        face_real(jay, f, t, openness=lip(env, f), glad=0.2 * ramp(t, cues[2], dur), sad=0.35, gaze=0.0,
                  gazey=-0.1 * ramp(t, cues[2] + 1.0, dur))
        for i, (c, x) in enumerate(wavers):
            move(c, f, x, -2.3 + 0.2 * (i % 2), face=PI, t=t, mood=0.2, phase=i * 1.3,
                 arms={1: wave_pose(t, 0.8 + 0.2 * i, dur - 0.6, speed=7.0 + i * 0.4)})
            face_real(c, f, t, glad=0.7, scared=0.2, wide=0.1)
        for py, o in prints:
            tt = (py - (-1.5)) / v
            shown = ramp(t, tt + 0.05, tt + 0.2)
            key(o, f, scale=(max(0.001, shown),) * 3)
        u = ramp(t, 0.0, dur)
        cy = jy + 4.0
        lookat(cam, f, (mix(0.55, 0.3, u), cy, mix(0.85, 1.25, u)), (0.0, jy + 0.1, 1.35), t, roll=mix(0.03, -0.01, u), shake=0.01, seed=6.0)


# ---- 7: the footprints turn around -----------------------------------------------------------------------------------------------
def turn_back(frames, env, cues):
    town()
    parts = gate_real()
    gates_open(parts, 1, 1.0)
    lock_state(parts, 1, 0.0, open_=1.0, drop=1.0)
    people_light((0, 12.5, 1.4), (0.8, 6.0, 3.0), 380, 600, rim_at=(0.0, 19.0, 3.2))
    jay = person("JAY")
    cyan, red = [], []
    for k in range(16):
        py = 0.5 + 0.75 * k
        cyan.append(foot((0.09 if k % 2 else -0.09), py, k % 2 == 0, BLUE, 6.0, z=0.0))
        red.append(foot((0.09 if k % 2 else -0.09), py, k % 2 == 0, RED, 0.0 + 6.0, scale=1.1, turn=PI, z=0.0))
    sparkles(frames, ((-3, 3), (0, 18), (0.1, 2.6)), n=26, colour=(255, 120, 130))
    post(glow=1.1, size=0.7, threshold=0.7)
    cam = pull(lens(2.0), 36)
    dur = frames / FPS
    turn = cues[1]
    for f in range(1, frames + 1):
        t = f / FPS
        looking = ramp(t, 0.0, 1.0)
        move(jay, f, 0.0, 12.6, face=0.0, t=t, mood=0.9, look=0.0)
        face_real(jay, f, t, openness=lip(env, f), wide=0.6 * ramp(t, turn, turn + 0.6), scared=0.7 * ramp(t, turn, turn + 0.6), gaze=0.0)
        for k, (c, r) in enumerate(zip(cyan, red)):
            at = turn + 0.12 * (15 - k)
            flip = ramp(t, at, at + 0.25)
            key(c, f, scale=(max(0.001, 1.0 - flip),) * 3)
            key(r, f, scale=(max(0.001, 1.1 * flip),) * 3)
        u = ramp(t, 0.0, dur)
        lookat(cam, f, (mix(0.5, 0.2, u), mix(6.4, 8.8, u), mix(0.5, 0.75, u)), (0.0, 12.2, mix(1.05, 1.15, u)), t, roll=mix(0.04, -0.01, u), shake=0.01, seed=7.0)


SHOTS = {"hook": hook, "key": key_note, "open": open_lock, "mae": mae_line, "realize": realize, "step": step_out, "end": turn_back}


run()
