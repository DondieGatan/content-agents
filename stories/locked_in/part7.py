"""Runs inside Blender: the nine shots of part 7, "In this town, nobody gets out" (Jay runs the dark road, finds Otto's lock and a gate that is a loop).
blender -b --factory-startup --python part7.py -- job.json"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
_path = os.path.join(HERE, "part6.py")
_src = open(_path, encoding="utf-8").read()
exec(compile(_src[:_src.index("\nSHOTS = {")], _path, "exec"))   # everything parts 3 to 6 built, but not their shots


# ---- 1: running into the dark ---------------------------------------------------------------------------------------------------
def hook7(frames, env, cues):
    beyond()
    y = 40.0
    jay = person("JAY")
    stage_lights(y, (-1.0, y - 2.6, 2.8), 230, (1.3, y + 3.0, 3.0), 450, (0.6, y - 1.2, 1.3), 24)
    post(glow=0.9, size=0.55, threshold=0.75)
    cam = pull(lens(2.1), 50)
    dur = frames / FPS
    for f in posed(frames):
        t = f / FPS
        move(jay, f, 0.0, y + 0.8 * ramp(t, 0.0, dur), face=PI, t=t, mood=0.9)
        face_real(jay, f, t, scared=0.8, wide=0.8)
        u = ramp(t, 0.0, dur)
        shoot(cam, f, (mix(0.4, 0.1, u), y - mix(2.6, 2.0, u), 1.6), (0.0, y + 0.6, 1.4), t, roll=mix(0.03, -0.03, u), shake=0.02, seed=41.0)


# ---- 2: the town follows --------------------------------------------------------------------------------------------------------
def chase7(frames, env, cues):
    beyond()
    y = 40.0
    jay = person("JAY")
    crowd = [(person(n), x, dy) for n, x, dy in (("OTTO", -2.7, -4.2), ("MAE", -1.5, -3.4), ("LIV", 1.5, -3.4), ("ROSA", 2.7, -4.2), ("BRAM", -3.6, -5.4))]
    stage_lights(y, (-1.0, y - 3.4, 3.0), 500, (0.0, y + 5.0, 3.6), 600, (0.0, y - 1.0, 0.6), 36)
    post(glow=0.9, size=0.55, threshold=0.75)
    cam = pull(lens(2.3), 40)
    dur = frames / FPS
    for f in posed(frames):
        t = f / FPS
        move(jay, f, 0.0, y + 1.2, face=FACE, t=t, mood=0.8)
        face_real(jay, f, t, scared=0.8, wide=0.7)
        for i, (c, x, dy) in enumerate(crowd):
            move(c, f, x, y + dy + 0.5 * ramp(t, 0.0, dur), face=PI, t=t, phase=i * 1.7, mood=0.1,
                 arms={1: mix(REST3[1], FIST, ramp(t, cues[-1], cues[-1] + 0.8))})
            face_real(c, f, t, glad=0.95)
        u = ramp(t, 0.0, dur)
        shoot(cam, f, (mix(-0.4, 0.4, u), y + mix(4.2, 3.6, u), 1.5), (0.0, y - 1.5, 1.3), t, roll=mix(-0.02, 0.02, u), shake=0.012, seed=42.0)


# ---- 3 and 4: Otto's lock on the road -----------------------------------------------------------------------------------
def otto_lock(frames, env, cues, close, seed):
    beyond()
    y = 40.0
    jay = person("JAY")
    g, name = hanging_lock("OTTO", (0.0, y + 0.9, 1.07), scale=0.62, shut=False, turn=PI, glow=0.9)
    red_prints(y - 12.0, y - 0.6)
    lit((0, y, 1.4), (1.6, y + 3.0, 2.9), 230, (0.6, y - 5.0, 3.6), 900)
    red = light("POINT", (0, y + 1.3, 1.2), 10, (1.0, 0.12, 0.16), shadow_soft_size=0.2)
    red.data.use_shadow = False
    sparkles(frames, ((-3, 3), (y - 8, y + 1), (0.1, 2.6)), n=14, colour=(255, 120, 130))
    post(glow=1.0, size=0.6, threshold=0.72)
    cam = pull(lens(2.7), 38)
    dur = frames / FPS
    for f in posed(frames):
        t = f / FPS
        move(jay, f, -1.1, y - 0.4 + (0.4 * ramp(t, 0.0, dur) if close else 0.0), face=PI, t=t, mood=0.7,
             arms={1: mix(REST3[1], (-1.1, 0.1, -0.3), ramp(t, 0.0, 1.0))} if close else None)
        face_real(jay, f, t, scared=0.8, wide=0.8)
        key(g, f, loc=(0.0, y + 0.9, 1.07 + 0.015 * math.sin(2.4 * t)), rot=(0, 0, PI + 0.1 * math.sin(1.9 * t)))
        shine(name, f, 4.5 + 2.5 * math.sin(3.0 * t))
        u = ramp(t, 0.0, dur)
        shoot(cam, f, (mix(1.2, 0.8, u), y + mix(3.6, 2.8, u), 1.3), (-0.4, y + 0.4, 1.15), t, roll=mix(0.03, -0.02, u), shake=0.01, seed=seed)


def lock7(frames, env, cues):
    otto_lock(frames, env, cues, False, 43.0)


def whisper7(frames, env, cues):
    otto_lock(frames, env, cues, True, 44.0)


# ---- 5: the gate again ----------------------------------------------------------------------------------------------------------------
def gate7(frames, env, cues):
    beyond()
    y = 40.0
    jay = person("JAY")
    g, name = hanging_lock("101", (0.0, y + 0.62, 1.07), scale=0.62, shut=True, turn=PI)
    red_prints(y - 12.0, y - 0.6)
    lit((0, y, 1.4), (1.6, y + 3.0, 2.9), 230, (0.6, y - 5.0, 3.6), 900)
    sparkles(frames, ((-3, 3), (y - 8, y + 1), (0.1, 2.6)), n=16, colour=(255, 120, 130))
    post(glow=1.0, size=0.6, threshold=0.72)
    cam = pull(lens(2.6), 38)
    dur = frames / FPS
    for f in posed(frames):
        t = f / FPS
        move(jay, f, -1.2, y - 0.3, face=PI, t=t, mood=0.7)
        face_real(jay, f, t, scared=0.8, wide=0.8)
        key(g, f, loc=(0.0, y + 0.62, 1.07 + 0.01 * math.sin(2.1 * t)), rot=(0, 0, PI + 0.06 * math.sin(1.7 * t)))
        shine(name, f, 3.0 + 2.5 * ramp(t, cues[-1], cues[-1] + 0.6))
        u = ramp(t, 0.0, dur)
        shoot(cam, f, (mix(1.0, 0.7, u), y + mix(3.6, 3.0, u), 1.3), (-0.4, y + 0.3, 1.15), t, roll=mix(-0.02, 0.03, u), shake=0.01, seed=45.0)


# ---- 6: Mae is already there ----------------------------------------------------------------------------------------------------
def mae7(frames, env, cues):
    beyond()
    y = 40.0
    jay, mae = person("JAY"), person("MAE")
    stage_lights(y, (-1.5, y - 3.0, 3.0), 260, (1.5, y + 3.0, 3.2), 560, (0.2, y - 1.0, 1.0), 50)
    post(glow=0.9, size=0.55, threshold=0.75)
    cam = pull(lens(2.3), 42)
    hand, dur = cues[-1], frames / FPS
    for f in posed(frames):
        t = f / FPS
        move(jay, f, -0.2, y - 1.0, face=FACE, t=t, mood=0.8)
        face_real(jay, f, t, scared=0.85, wide=0.8, gaze=0.3)
        move(mae, f, 1.0, y + 0.8, face=PI + 0.3, t=t, mood=0.1, arms={1: mix(REST3[1], (-1.2, 0.1, -0.35), ramp(t, hand, hand + 0.8))})
        face_real(mae, f, t, openness=lip(env, f), glad=0.9)
        u = ramp(t, 0.0, dur)
        shoot(cam, f, (mix(0.0, 0.3, u), y - mix(5.6, 4.8, u), 1.5), (0.0, y - 0.4, 1.25), t, roll=mix(-0.02, 0.03, u), shake=0.01, seed=46.0)


# ---- 7: the key counts by itself ------------------------------------------------------------------------------------------------
def count7(frames, env, cues):
    beyond()
    y = 40.0
    jay = person("JAY")
    stage_lights(y, (-1.0, y - 2.6, 2.8), 230, (1.3, y + 3.0, 3.0), 450, (0.6, y - 1.2, 1.3), 24)
    post(glow=1.0, size=0.6, threshold=0.72)
    cam = pull(lens(2.2), 44)
    dur = frames / FPS
    for f in posed(frames):
        t = f / FPS
        shake = 0.03 * math.sin(30.0 * t) * ramp(t, 0.5, 2.0)
        move(jay, f, 0.0, y, face=FACE, t=t, mood=0.9, arms={1: mix(REST3[1], FIST, ramp(t, 0.3, 1.2))})
        face_real(jay, f, t, scared=0.9 + shake, wide=0.9, glad=0.1)
        u = ramp(t, 0.0, dur)
        shoot(cam, f, (mix(0.3, 0.0, u), y - mix(2.0, 1.4, u), 1.55), (-0.2, y, 1.45), t, roll=mix(0.03, -0.03, u), shake=0.016, seed=47.0)


# ---- 8: the gate opens ------------------------------------------------------------------------------------------------------------
def open7(frames, env, cues):
    beyond()
    y = 40.0
    jay = person("JAY")
    g, name = hanging_lock("101", (0.0, y - 0.66, 1.07), scale=0.62, shut=False, turn=0.0, glow=1.0)
    red_prints(y - 14.0, y - 2.0)
    stage_lights(y, (-1.7, y - 3.4, 3.0), 280, (1.4, y + 3.0, 3.3), 520, (0.0, y - 1.0, 1.0), 45)
    red = light("POINT", (0, y - 1.05, 1.2), 10, (1.0, 0.12, 0.16), shadow_soft_size=0.2)
    red.data.use_shadow = False
    sparkles(frames, ((-2.5, 2.5), (y - 6, y), (0.1, 2.4)), n=16, colour=(255, 120, 130), power=2.0)
    post(glow=1.0, size=0.6, threshold=0.72)
    cam = pull(lens(2.5), 40)
    click, dur = cues[0], frames / FPS
    for f in posed(frames):
        t = f / FPS
        move(jay, f, 1.3, y - 2.2, face=PI, t=t, mood=0.7)
        face_real(jay, f, t, scared=0.7, wide=0.9)
        key(g, f, loc=(0.0, y - 0.66, 1.07 + 0.02 * math.sin(3.0 * t)), rot=(0, 0, 0.1 * math.sin(2.5 * t)))
        shine(name, f, 4.5 + 3.5 * ramp(t, click, click + 0.5))
        u = ramp(t, 0.0, dur)
        shoot(cam, f, (mix(-0.9, -0.5, u), y - mix(4.8, 4.0, u), mix(1.5, 1.42, u)), (0.2, y - 0.5, 1.25), t, roll=mix(0.03, -0.02, u), shake=0.012, seed=48.0)


# ---- 9: through the gate, or back for Otto -------------------------------------------------------------------------------
def end7(frames, env, cues):
    beyond()
    y = 40.0
    jay, mae = person("JAY"), person("MAE")
    crowd = [(person(n), x, dy) for n, x, dy in (("OTTO", -1.9, -4.2), ("LIV", 0.95, -3.6), ("ROSA", 1.9, -4.4), ("BRAM", -0.95, -5.2))]
    red_prints(y - 12.0, y - 0.6)
    lit((0, y, 1.4), (1.6, y + 3.0, 2.9), 230, (0.6, y - 5.0, 3.6), 900)
    light("AREA", (0, y - 0.6, 3.6), 260, (0.62, 0.72, 1.0), size=3.0, target=(0, y - 2.8, 1.1))
    post(glow=1.0, size=0.6, threshold=0.72)
    cam = pull(lens(2.6), 40)
    dur = frames / FPS
    for f in posed(frames):
        t = f / FPS
        move(jay, f, 0.0, y, face=PI, t=t, mood=0.8)
        face_real(jay, f, t, openness=lip(env, f), scared=0.8, wide=0.9, glad=0.3)
        move(mae, f, 1.2, y - 1.4, face=PI, t=t, mood=0.1)
        face_real(mae, f, t, glad=0.95)
        for i, (c, x, dy) in enumerate(crowd):
            move(c, f, x - 0.4, y + dy, face=PI, t=t, phase=i * 1.7, mood=0.1)
            face_real(c, f, t, glad=0.95)
        u = ramp(t, 0.0, dur)
        shoot(cam, f, (mix(0.3, -0.05, u), y + mix(2.7, 3.4, u), mix(1.55, 1.45, u)), (0.0, y, mix(1.34, 1.24, u)), t, roll=mix(0.03, -0.02, u), shake=0.01, seed=49.0)


SHOTS = {"hook": hook7, "chase": chase7, "lock": lock7, "whisper": whisper7, "gate": gate7, "mae": mae7, "count": count7, "open": open7, "end": end7}


run()
