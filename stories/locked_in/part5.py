"""Runs inside Blender: the seven shots of part 5, "In this town, nobody frowns" (Jay stays, and the town's brass keys).
blender -b --factory-startup --python part5.py -- job.json"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
_path = os.path.join(HERE, "part4.py")
_src = open(_path, encoding="utf-8").read()
exec(compile(_src[:_src.index("\nSHOTS = {")], _path, "exec"))   # everything parts 3 and 4 built, but not their shots

FACE = 0.0                      # a person with this yaw looks down the road towards the town (the camera in most shots below); PI looks away from it


def stage_lights(y, key_at, key_power, rim_at, rim_power, red_at=None, red_power=40):
    lit((0, y, 1.4), key_at, key_power, rim_at, rim_power, red=(red_at, red_power) if red_at else None)


# ---- 1: the hundredth lock, taken -----------------------------------------------------------------------------------------------
def hook5(frames, env, cues):
    beyond()
    y = 40.0
    red_prints(y - 14.0, y - 2.0)
    mae, jay = person("MAE"), person("JAY")
    g, name = hanging_lock("100", (0, y - 0.66, 1.07), scale=0.62, shut=True, turn=0.0)
    stage_lights(y, (-1.7, y - 3.4, 3.0), 280, (1.4, y + 3.0, 3.3), 520, (0.0, y - 1.0, 1.0), 45)
    red = light("POINT", (0, y - 1.05, 1.2), 10, (1.0, 0.12, 0.16), shadow_soft_size=0.2)
    red.data.use_shadow = False
    sparkles(frames, ((-2.5, 2.5), (y - 6, y), (0.1, 2.4)), n=16, colour=(255, 120, 130), power=2.0)
    post(glow=1.0, size=0.6, threshold=0.72)
    cam = pull(lens(2.6), 40)
    take, dur = cues[1], frames / FPS
    for f in posed(frames):
        t = f / FPS
        reach = ramp(t, take - 0.3, take + 0.8)
        move(mae, f, 0.0, y, face=FACE, t=t, mood=0.1, arms={1: (-1.1, -0.3, -0.25), -1: (-1.1, 0.3, -0.25)})
        face_real(mae, f, t, sad=0.8, glad=0.0)
        move(jay, f, 0.5, y - 1.7, face=PI, t=t, mood=0.7, arms={1: mix(REST3[1], (-1.2, -0.1, -0.4), reach)}, lean=0.04 * reach)
        face_real(jay, f, t)
        key(g, f, loc=(mix(0.0, 0.28, ramp(t, take + 0.4, take + 1.4)), y - mix(0.66, 1.18, ramp(t, take + 0.4, take + 1.4)), 1.07 - 0.07 * ramp(t, take + 0.4, take + 1.4)),
            rot=(0, 0, 0.05 * math.sin(1.7 * t)))
        shine(name, f, 4.5 + 2.5 * math.sin(4.0 * t))
        u = ramp(t, 0.0, dur)
        shoot(cam, f, (mix(-0.9, -0.45, u), y - mix(4.6, 3.8, u), mix(1.5, 1.42, u)), (0.22, y - 0.5, 1.25), t, roll=mix(0.03, -0.02, u), shake=0.01, seed=21.0)


# ---- 2: they walk him home --------------------------------------------------------------------------------------------------------
def walk5(frames, env, cues):
    beyond()
    red_prints(0.6, 30.0)
    jay = person("JAY")
    folks = [(person(n), dx, dy) for n, dx, dy in (("MAE", -1.3, 0.9), ("OTTO", 1.35, 1.0), ("LIV", -2.35, 2.4), ("BRAM", 0.0, 2.7), ("SUNNY", 2.35, 2.6), ("ROSA", -1.2, 4.2))]
    lit((0, 21, 1.3), (1.4, 15.0, 3.2), 1400, (-2.0, 28.0, 4.0), 900, red=((-1.5, 16.0, 0.6), 120))
    post(glow=1.0, size=0.6, threshold=0.72)
    cam = pull(lens(2.4), 36)
    dur = frames / FPS
    v = 0.95
    for f in posed(frames):
        t = f / FPS
        jy = 24.0 - v * t
        move(jay, f, 0.0, jy, face=FACE, t=t, dist=v * t, gait="walk", mood=0.6)
        face_real(jay, f, t, scared=0.7, wide=0.5, gaze=0.0)
        for i, (c, dx, dy) in enumerate(folks):
            move(c, f, dx, jy + dy, face=FACE, t=t, dist=v * t, gait="walk", phase=i * 0.9, mood=0.1)
            face_real(c, f, t, glad=0.9)
        u = ramp(t, 0.0, dur)
        shoot(cam, f, (mix(0.5, -0.3, u), jy - mix(3.4, 3.0, u), mix(1.0, 1.35, u)), (0.0, jy, 1.25), t, roll=mix(0.02, -0.02, u), shake=0.012, seed=22.0)


# ---- 3 and 4: the line of neighbours, each with a brass key -----------------------------------------------------------------------
def lineup(frames, env, cues, close, seed):
    beyond()
    y = 24.0
    line = [(person(n), x) for n, x in CROWD]
    for c, _ in line:
        key_prop(hand_of(c, 1)).scale = (2.3, 2.3, 2.3)
    stage_lights(y, (0.0, y - 4.2, 3.2), 700, (0.0, y + 4.0, 3.4), 500, (0.0, y - 1.2, 0.6), 60)
    light("AREA", (-1.5, y - 2.0, 2.6), 260, (1.0, 0.8, 0.6), size=2.0, target=(0, y, 1.3))
    post(glow=0.9, size=0.55, threshold=0.75)
    cam = pull(lens(2.2), 38)
    dur = frames / FPS
    raise_at = cues[1] if len(cues) > 1 else 0.5
    for f in posed(frames):
        t = f / FPS
        for i, (c, x) in enumerate(line):
            up = ramp(t, raise_at + 0.12 * i, raise_at + 0.12 * i + 0.8)
            move(c, f, x, y + 0.2 * (i % 2), face=FACE, t=t, phase=i * 1.7, mood=0.1, arms={1: mix(REST3[1], (-0.95, 0.1, -1.45), up)}, fingers={1: 0.9 * up + 0.3 * (1 - up)})
            face_real(c, f, t, glad=0.95, wide=0.2)
        u = ramp(t, 0.0, dur)
        if close:
            shoot(cam, f, (mix(-1.7, 0.6, u), y - mix(1.9, 1.6, u), 1.45), (mix(-1.0, 0.9, u), y, 1.42), t, roll=mix(0.02, -0.02, u), shake=0.008, seed=seed)
        else:
            shoot(cam, f, (mix(-2.2, 2.0, u), y - 3.6, 1.2), (mix(-1.6, 1.6, u), y, 1.2), t, roll=mix(-0.02, 0.02, u), shake=0.01, seed=seed)


def keys5(frames, env, cues):
    lineup(frames, env, cues, False, 23.0)


def reason5(frames, env, cues):
    lineup(frames, env, cues, True, 24.0)


# ---- 5: Mae's whisper -----------------------------------------------------------------------------------------------------------------
def whisper5(frames, env, cues):
    beyond()
    y = 40.0
    jay, mae = person("JAY"), person("MAE")
    g, name = hanging_lock("100", (0.0, y - 0.8, 1.08), scale=0.55, shut=True, turn=0.0)
    red_prints(y - 12.0, y - 1.5)
    stage_lights(y, (-1.5, y - 3.0, 3.0), 260, (1.5, y + 3.0, 3.2), 560, (0.2, y - 1.0, 1.0), 50)
    post(glow=0.9, size=0.55, threshold=0.75)
    cam = pull(lens(2.4), 44)
    speaks, dur = cues[1], frames / FPS
    for f in posed(frames):
        t = f / FPS
        move(jay, f, 0.12, y, face=FACE, t=t, mood=0.8, look=-0.25 * ramp(t, speaks, speaks + 0.6))
        face_real(jay, f, t, scared=0.8, wide=0.6, gaze=0.3)
        move(mae, f, -0.52, y + 0.18, face=FACE + 0.35, t=t, mood=0.1, lean=0.14 * ramp(t, 0.0, speaks))
        face_real(mae, f, t, openness=lip(env, f) if t >= speaks else 0.0, sad=0.8)
        key(g, f, loc=(0.0, y - 0.8, 1.08 + 0.01 * math.sin(2.0 * t)))
        shine(name, f, 4.5 + 2.5 * math.sin(4.0 * t))
        u = ramp(t, 0.0, dur)
        shoot(cam, f, (mix(0.55, 0.3, u), y - mix(2.7, 2.1, u), 1.5), (-0.15, y, 1.42), t, roll=mix(0.03, -0.01, u), shake=0.008, seed=25.0)


# ---- 6: his own mouth ----------------------------------------------------------------------------------------------------------------
def smile5(frames, env, cues):
    beyond()
    y = 40.0
    jay = person("JAY")
    stage_lights(y, (-1.0, y - 2.6, 2.8), 230, (1.3, y + 3.0, 3.0), 450, (0.6, y - 1.2, 1.3), 24)
    post(glow=0.9, size=0.55, threshold=0.75)
    cam = pull(lens(1.9), 52)
    felt, dur = cues[1], frames / FPS
    for f in posed(frames):
        t = f / FPS
        grin = ramp(t, felt, cues[2] + 1.4)
        move(jay, f, 0.0, y, face=FACE, t=t, mood=0.8)
        face_real(jay, f, t, openness=lip(env, f) * (1 - 0.6 * grin), scared=0.9 * (1 - grin), wide=0.8, glad=1.0 * grin)
        u = ramp(t, 0.0, dur)
        shoot(cam, f, (mix(0.3, 0.08, u), y - mix(1.8, 1.25, u), mix(1.55, 1.52, u)), (0.0, y, 1.5), t, roll=mix(0.03, -0.03, u), shake=0.012, seed=26.0)


# ---- 7: fight it, or let it -----------------------------------------------------------------------------------------------------------
def end5(frames, env, cues):
    beyond()
    y = 40.0
    jay = person("JAY")
    g, name = hanging_lock("100", (0.0, y + 0.62, 1.07), scale=0.6, shut=True, turn=PI)
    crowd = [(person(n), x, dy) for n, x, dy in (("OTTO", -1.9, -3.8), ("MAE", -0.95, -3.2), ("LIV", 0.95, -3.2), ("ROSA", 1.9, -3.8), ("BRAM", 0.0, -5.0))]
    red_prints(y - 12.0, y - 0.6)
    lit((0, y, 1.4), (1.6, y + 3.0, 2.9), 230, (0.6, y - 5.0, 3.6), 900)
    light("AREA", (0, y - 0.6, 3.6), 260, (0.62, 0.72, 1.0), size=3.0, target=(0, y - 2.8, 1.1))
    red = light("POINT", (0, y + 1.05, 1.2), 10, (1.0, 0.12, 0.16), shadow_soft_size=0.2)
    red.data.use_shadow = False
    sparkles(frames, ((-3, 3), (y - 8, y + 1), (0.1, 2.6)), n=22, colour=(255, 120, 130))
    post(glow=1.1, size=0.65, threshold=0.7)
    cam = pull(lens(2.6), 40)
    dur, ask = frames / FPS, cues[0]
    for f in posed(frames):
        t = f / FPS
        move(jay, f, 0.0, y, face=PI, t=t, mood=0.7)
        face_real(jay, f, t, openness=lip(env, f), scared=0.0, wide=0.8, glad=1.0)
        key(g, f, loc=(0.0, y + 0.62, 1.07 + 0.008 * math.sin(2.1 * t)), rot=(0, 0, PI + 0.05 * math.sin(1.3 * t)))
        shine(name, f, 4.5 + 2.5 * math.sin(4.0 * t))
        for i, (c, x, dy) in enumerate(crowd):
            move(c, f, x, y + dy, face=PI, t=t, phase=i * 1.7, mood=0.1)
            face_real(c, f, t, glad=0.95)
        u = ramp(t, 0.0, dur)
        shoot(cam, f, (mix(0.3, -0.05, u), y + mix(2.5, 3.2, u), mix(1.55, 1.45, u)), (0.0, y, mix(1.34, 1.24, u)), t, roll=mix(0.03, -0.02, u), shake=0.01, seed=27.0)


SHOTS = {"hook": hook5, "walk": walk5, "keys": keys5, "reason": reason5, "whisper": whisper5, "smile": smile5, "end": end5}


run()
