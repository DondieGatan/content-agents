"""Runs inside Blender: the eight shots of part 8, "In this town, nobody can break... except me" (Jay is inside Openbrook, alone, and tries to break his key).
blender -b --factory-startup --python part8.py -- job.json"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
_path = os.path.join(HERE, "part7.py")
_src = open(_path, encoding="utf-8").read()
exec(compile(_src[:_src.index("\nSHOTS = {")], _path, "exec"))   # everything parts 3 to 7 built, but not their shots


# ---- 1: through the gate ----------------------------------------------------------------------------------------------------------
def hook8(frames, env, cues):
    beyond()
    y = 40.0
    jay = person("JAY")
    stage_lights(y, (-1.0, y - 2.6, 2.8), 230, (1.3, y + 3.0, 3.0), 450, (0.6, y - 1.2, 1.3), 24)
    post(glow=0.9, size=0.55, threshold=0.75)
    cam = pull(lens(2.1), 50)
    dur = frames / FPS
    for f in posed(frames):
        t = f / FPS
        move(jay, f, 0.0, y + 0.6 * ramp(t, 0.0, dur), face=FACE, t=t, mood=0.8)
        face_real(jay, f, t, scared=0.7, wide=0.8)
        u = ramp(t, 0.0, dur)
        shoot(cam, f, (mix(-0.3, 0.2, u), y - mix(2.6, 2.0, u), 1.6), (0.0, y + 0.4, 1.4), t, roll=mix(-0.03, 0.03, u), shake=0.02, seed=51.0)


# ---- 2: the empty street ----------------------------------------------------------------------------------------------------------
def street8(frames, env, cues):
    beyond()
    y = 40.0
    jay = person("JAY")
    stage_lights(y, (-1.0, y - 3.4, 3.0), 400, (0.0, y + 5.0, 3.6), 500, (0.0, y - 1.0, 0.6), 30)
    post(glow=0.9, size=0.55, threshold=0.75)
    cam = pull(lens(2.3), 40)
    dur = frames / FPS
    for f in posed(frames):
        t = f / FPS
        move(jay, f, 0.0, y - 0.5 + 1.2 * ramp(t, 0.0, dur), face=PI, t=t, mood=0.8)
        face_real(jay, f, t, scared=0.7, wide=0.7)
        u = ramp(t, 0.0, dur)
        shoot(cam, f, (mix(1.0, 0.4, u), y - mix(4.8, 4.0, u), 1.5), (0.0, y + 0.4, 1.3), t, roll=mix(0.02, -0.02, u), shake=0.012, seed=52.0)


# ---- 3 and 4: Otto's lock on Jay's door ---------------------------------------------------------------------------------
def door_lock(frames, env, cues, close, seed):
    beyond()
    y = 40.0
    jay = person("JAY")
    g, name = hanging_lock("OTTO", (0.0, y + 0.9, 1.07), scale=0.62, shut=False, turn=PI, glow=0.9)
    red_prints(y - 12.0, y - 0.6)
    lit((0, y, 1.4), (1.6, y + 3.0, 2.9), 230, (0.6, y - 5.0, 3.6), 900)
    sparkles(frames, ((-3, 3), (y - 8, y + 1), (0.1, 2.6)), n=12, colour=(255, 120, 130))
    post(glow=1.0, size=0.6, threshold=0.72)
    cam = pull(lens(2.7), 38)
    dur = frames / FPS
    for f in posed(frames):
        t = f / FPS
        move(jay, f, -1.2, y - 0.4 + (0.3 * ramp(t, 0.0, dur) if close else 0.0), face=PI, t=t, mood=0.7)
        face_real(jay, f, t, scared=0.8, wide=0.8)
        key(g, f, loc=(0.0, y + 0.9, 1.07 + 0.015 * math.sin(2.4 * t)), rot=(0, 0, PI + 0.1 * math.sin(1.9 * t)))
        shine(name, f, 4.0 + 2.5 * math.sin(3.0 * t))
        u = ramp(t, 0.0, dur)
        shoot(cam, f, (mix(1.2, 0.8, u), y + mix(3.6, 2.8, u), 1.3), (-0.4, y + 0.4, 1.15), t, roll=mix(0.03, -0.02, u), shake=0.01, seed=seed)


def door8(frames, env, cues):
    door_lock(frames, env, cues, False, 53.0)


def otto8(frames, env, cues):
    door_lock(frames, env, cues, True, 54.0)


# ---- 5: Mae with the next lock -----------------------------------------------------------------------------------------------------
def mae8(frames, env, cues):
    beyond()
    y = 40.0
    jay, mae = person("JAY"), person("MAE")
    stage_lights(y, (-1.5, y - 3.0, 3.0), 260, (1.5, y + 3.0, 3.2), 560, (0.2, y - 1.0, 1.0), 50)
    post(glow=0.9, size=0.55, threshold=0.75)
    cam = pull(lens(2.3), 42)
    hand, dur = cues[-1], frames / FPS
    for f in posed(frames):
        t = f / FPS
        move(jay, f, -0.6, y - 1.0, face=FACE, t=t, mood=0.8)
        face_real(jay, f, t, scared=0.85, wide=0.8, gaze=0.3)
        move(mae, f, 0.9, y + 0.3, face=PI + 0.3, t=t, mood=0.1, arms={1: mix(REST3[1], (-1.2, 0.1, -0.35), ramp(t, hand, hand + 0.8))})
        face_real(mae, f, t, openness=lip(env, f), glad=0.9)
        u = ramp(t, 0.0, dur)
        shoot(cam, f, (mix(0.1, 0.3, u), y - mix(6.4, 5.6, u), 1.5), (0.15, y - 0.3, 1.25), t, roll=mix(-0.02, 0.03, u), shake=0.01, seed=55.0)


# ---- 6: the key is smashed ---------------------------------------------------------------------------------------------------------
def snap8(frames, env, cues):
    beyond()
    y = 40.0
    jay = person("JAY")
    stage_lights(y, (-1.0, y - 2.6, 2.8), 230, (1.3, y + 3.0, 3.0), 450, (0.6, y - 1.2, 1.3), 24)
    post(glow=1.0, size=0.6, threshold=0.72)
    cam = pull(lens(2.2), 44)
    dur = frames / FPS
    for f in posed(frames):
        t = f / FPS
        shake = 0.03 * math.sin(30.0 * t) * ramp(t, 1.0, 3.0)
        move(jay, f, 0.0, y, face=FACE, t=t, mood=0.9, arms={1: mix(REST3[1], FIST, ramp(t, 0.3, 1.2))})
        face_real(jay, f, t, scared=0.9 + shake, wide=0.9, glad=0.05)
        u = ramp(t, 0.0, dur)
        shoot(cam, f, (mix(0.3, 0.0, u), y - mix(2.0, 1.4, u), 1.55), (-0.2, y, 1.45), t, roll=mix(0.04, -0.04, u), shake=0.02, seed=56.0)


# ---- 7: the reflection ---------------------------------------------------------------------------------------------------------------
def mirror8(frames, env, cues):
    beyond()
    y = 40.0
    jay = person("JAY")
    stage_lights(y, (-1.0, y - 3.0, 2.8), 200, (1.3, y + 3.0, 3.0), 350, (0.0, y - 1.0, 0.8), 20)
    post(glow=0.9, size=0.55, threshold=0.75)
    cam = pull(lens(2.4), 40)
    dur = frames / FPS
    for f in posed(frames):
        t = f / FPS
        move(jay, f, 0.0, y, face=FACE, t=t, mood=0.7)
        face_real(jay, f, t, scared=0.8, wide=0.8)
        u = ramp(t, 0.0, dur)
        shoot(cam, f, (mix(0.8, 0.3, u), y - mix(3.4, 2.6, u), mix(2.0, 1.2, u)), (0.0, y, 1.1), t, roll=mix(0.02, -0.02, u), shake=0.01, seed=57.0)


# ---- 8: the reflection smiles ------------------------------------------------------------------------------------------------------
def end8(frames, env, cues):
    beyond()
    y = 40.0
    jay, mae = person("JAY"), person("MAE")
    crowd = [(person(n), x, dy) for n, x, dy in (("OTTO", -1.9, -4.2), ("LIV", 0.95, -3.6), ("ROSA", 1.9, -4.4), ("BRAM", -0.95, -5.2))]
    red_prints(y - 12.0, y - 0.6)
    lit((0, y, 1.4), (1.6, y + 3.0, 2.9), 230, (0.6, y - 5.0, 3.6), 900)
    post(glow=1.0, size=0.6, threshold=0.72)
    cam = pull(lens(2.6), 40)
    dur = frames / FPS
    for f in posed(frames):
        t = f / FPS
        move(jay, f, 0.0, y, face=PI, t=t, mood=0.8)
        face_real(jay, f, t, openness=lip(env, f), scared=0.8, wide=0.9, glad=0.2 + 0.5 * ramp(t, cues[-1], dur))
        move(mae, f, 1.2, y - 1.4, face=PI, t=t, mood=0.1)
        face_real(mae, f, t, glad=0.95)
        for i, (c, x, dy) in enumerate(crowd):
            move(c, f, x - 0.4, y + dy, face=PI, t=t, phase=i * 1.7, mood=0.1)
            face_real(c, f, t, glad=0.95)
        u = ramp(t, 0.0, dur)
        shoot(cam, f, (mix(0.3, -0.05, u), y + mix(2.7, 3.4, u), mix(1.55, 1.45, u)), (0.0, y, mix(1.34, 1.24, u)), t, roll=mix(0.03, -0.02, u), shake=0.01, seed=58.0)


SHOTS = {"hook": hook8, "street": street8, "door": door8, "otto": otto8, "mae": mae8, "snap": snap8, "mirror": mirror8, "end": end8}


run()
