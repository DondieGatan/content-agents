"""Runs inside Blender: the nine shots of part 6, "In this town, nobody fights" (Jay fights the smile, Otto frowns and vanishes).
blender -b --factory-startup --python part6.py -- job.json"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
_path = os.path.join(HERE, "part5.py")
_src = open(_path, encoding="utf-8").read()
exec(compile(_src[:_src.index("\nSHOTS = {")], _path, "exec"))   # everything parts 3, 4 and 5 built, but not their shots

FIST = (-0.95, 0.1, -1.45)      # a raised hand, the same pose the neighbours use for their keys


# ---- 1: pulling the smile down ---------------------------------------------------------------------------------------------------
def hook6(frames, env, cues):
    beyond()
    y = 40.0
    jay = person("JAY")
    stage_lights(y, (-1.0, y - 2.6, 2.8), 230, (1.3, y + 3.0, 3.0), 450, (0.6, y - 1.2, 1.3), 24)
    post(glow=0.9, size=0.55, threshold=0.75)
    cam = pull(lens(1.9), 52)
    dur = frames / FPS
    for f in posed(frames):
        t = f / FPS
        pull_down = ramp(t, 0.0, cues[0] + 1.0)
        fight = 0.5 + 0.5 * math.sin(3.0 * t)
        move(jay, f, 0.0, y, face=FACE, t=t, mood=0.8, arms={1: mix(REST3[1], FIST, pull_down)})
        face_real(jay, f, t, openness=lip(env, f) * 0.6, scared=0.7, wide=0.8, glad=0.55 * fight * (1 - 0.3 * pull_down))
        u = ramp(t, 0.0, dur)
        shoot(cam, f, (mix(0.3, 0.1, u), y - mix(1.8, 1.3, u), 1.55), (0.0, y, 1.5), t, roll=mix(0.03, -0.03, u), shake=0.014, seed=31.0)


# ---- 2: the town waits ----------------------------------------------------------------------------------------------------------------
def stare6(frames, env, cues):
    beyond()
    y = 40.0
    jay = person("JAY")
    crowd = [(person(n), x, dy) for n, x, dy in (("OTTO", -2.0, 2.4), ("MAE", -0.9, 3.2), ("LIV", 0.9, 3.2), ("ROSA", 2.0, 2.4), ("BRAM", 1.5, 4.8))]
    stage_lights(y, (-1.0, y - 3.4, 3.0), 600, (0.0, y + 5.0, 3.6), 700, (0.0, y - 1.0, 0.6), 40)
    post(glow=0.9, size=0.55, threshold=0.75)
    cam = pull(lens(2.3), 40)
    dur = frames / FPS
    for f in posed(frames):
        t = f / FPS
        move(jay, f, 0.0, y - 0.8, face=PI, t=t, mood=0.8)
        face_real(jay, f, t, scared=0.8, wide=0.7)
        for i, (c, x, dy) in enumerate(crowd):
            move(c, f, x, y + dy, face=FACE, t=t, phase=i * 1.7, mood=0.1)
            face_real(c, f, t, glad=0.95)
        u = ramp(t, 0.0, dur)
        shoot(cam, f, (mix(-0.3, 0.3, u), y - mix(4.2, 3.6, u), 1.5), (0.0, y + 2.4, 1.3), t, roll=mix(-0.02, 0.02, u), shake=0.01, seed=32.0)


# ---- 3 and 4: Otto and his cracking smile ---------------------------------------------------------------------------------
def otto_pair(frames, env, cues, broken, seed):
    beyond()
    y = 40.0
    jay, otto = person("JAY"), person("OTTO")
    stage_lights(y, (-1.5, y - 3.0, 3.0), 260, (1.5, y + 3.0, 3.2), 520, (0.2, y - 1.0, 1.0), 30)
    post(glow=0.9, size=0.55, threshold=0.75)
    cam = pull(lens(2.4), 44)
    speaks, dur = cues[1] if len(cues) > 1 else 0.5, frames / FPS
    for f in posed(frames):
        t = f / FPS
        crack = ramp(t, speaks, speaks + 1.5) if broken else 0.0
        move(jay, f, 0.5, y, face=FACE, t=t, mood=0.8)
        face_real(jay, f, t, scared=0.8, wide=0.7, gaze=-0.2)
        move(otto, f, -0.5, y + 0.1, face=FACE - 0.3, t=t, mood=0.1, lean=0.08 * ramp(t, 0.0, speaks))
        shake = 0.04 * math.sin(40.0 * t) * (1 - crack)
        face_real(otto, f, t, openness=lip(env, f) if (not broken and t >= speaks) else 0.0, glad=0.95 * (1 - crack) + shake, sad=0.9 * crack, scared=0.5 * crack)
        u = ramp(t, 0.0, dur)
        shoot(cam, f, (mix(0.2, 0.0, u), y - mix(4.8, 4.0, u), 1.45), (0.0, y, 1.25), t, roll=mix(0.03, -0.02, u), shake=0.01, seed=seed)


def otto6(frames, env, cues):
    otto_pair(frames, env, cues, False, 33.0)


def crack6(frames, env, cues):
    otto_pair(frames, env, cues, True, 34.0)


# ---- 5: every key flashes ---------------------------------------------------------------------------------------------------------
def keys6(frames, env, cues):
    lineup(frames, env, cues, False, 35.0)


# ---- 6: Mae's offer -------------------------------------------------------------------------------------------------------------------
def offer6(frames, env, cues):
    beyond()
    y = 40.0
    jay, mae = person("JAY"), person("MAE")
    stage_lights(y, (-1.5, y - 3.0, 3.0), 260, (1.5, y + 3.0, 3.2), 560, (0.2, y - 1.0, 1.0), 50)
    post(glow=0.9, size=0.55, threshold=0.75)
    cam = pull(lens(2.3), 42)
    speaks, dur = cues[1], frames / FPS
    for f in posed(frames):
        t = f / FPS
        move(jay, f, 0.65, y, face=FACE, t=t, mood=0.8)
        face_real(jay, f, t, scared=0.8, wide=0.6, gaze=-0.3)
        move(mae, f, -0.65, y + 0.15, face=FACE + 0.3, t=t, mood=0.1, arms={1: mix(REST3[1], (-1.2, 0.1, -0.35), ramp(t, speaks, speaks + 1.0))})
        face_real(mae, f, t, openness=lip(env, f) if t >= 0.0 else 0.0, glad=0.9)
        u = ramp(t, 0.0, dur)
        shoot(cam, f, (mix(0.0, -0.2, u), y - mix(4.8, 4.0, u), 1.45), (0.0, y, 1.25), t, roll=mix(-0.02, 0.03, u), shake=0.01, seed=36.0)


# ---- 7: the back of the lock ---------------------------------------------------------------------------------------------------
def back6(frames, env, cues):
    beyond()
    y = 40.0
    jay = person("JAY")
    g, name = hanging_lock("100", (0.0, y + 0.62, 1.07), scale=0.62, shut=True, turn=PI)
    red_prints(y - 12.0, y - 0.6)
    lit((0, y, 1.4), (1.6, y + 3.0, 2.9), 230, (0.6, y - 5.0, 3.6), 900)
    red = light("POINT", (0, y + 1.05, 1.2), 10, (1.0, 0.12, 0.16), shadow_soft_size=0.2)
    red.data.use_shadow = False
    sparkles(frames, ((-3, 3), (y - 8, y + 1), (0.1, 2.6)), n=18, colour=(255, 120, 130))
    post(glow=1.1, size=0.65, threshold=0.7)
    cam = pull(lens(2.8), 38)
    dur = frames / FPS
    for f in posed(frames):
        t = f / FPS
        move(jay, f, -1.1, y - 0.2, face=PI, t=t, mood=0.7)
        face_real(jay, f, t, scared=0.8, wide=0.8)
        key(g, f, loc=(0.0, y + 0.62, 1.07 + 0.01 * math.sin(2.1 * t)), rot=(0, 0, PI + 0.08 * math.sin(1.7 * t)))
        shine(name, f, 4.5 + 2.5 * math.sin(4.0 * t))
        u = ramp(t, 0.0, dur)
        shoot(cam, f, (mix(1.1, 0.8, u), y + mix(3.4, 2.8, u), 1.3), (-0.45, y + 0.3, 1.15), t, roll=mix(0.03, -0.02, u), shake=0.01, seed=37.0)


# ---- 8: the lock opens by itself ----------------------------------------------------------------------------------------------
def open6(frames, env, cues):
    beyond()
    y = 40.0
    jay, mae = person("JAY"), person("MAE")
    g, name = hanging_lock("100", (0.0, y - 0.66, 1.07), scale=0.62, shut=False, turn=0.0, glow=1.0)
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
        reach = ramp(t, cues[2] if len(cues) > 2 else 1.0, (cues[2] if len(cues) > 2 else 1.0) + 0.8)
        move(mae, f, 0.9, y - 0.3, face=FACE, t=t, mood=0.1, arms={1: mix(REST3[1], (-1.1, -0.3, -0.25), reach)})
        face_real(mae, f, t, glad=0.9)
        move(jay, f, -0.3, y - 2.0, face=PI, t=t, mood=0.7)
        face_real(jay, f, t)
        key(g, f, loc=(0.0, y - 0.66, 1.07 + 0.02 * math.sin(3.0 * t)), rot=(0, 0, 0.1 * math.sin(2.5 * t)))
        shine(name, f, 4.5 + 3.5 * ramp(t, click, click + 0.5))
        u = ramp(t, 0.0, dur)
        shoot(cam, f, (mix(-0.9, -0.5, u), y - mix(4.6, 3.8, u), mix(1.5, 1.42, u)), (0.2, y - 0.5, 1.25), t, roll=mix(0.03, -0.02, u), shake=0.012, seed=38.0)


# ---- 9: take her hand, or run -------------------------------------------------------------------------------------------------
def end6(frames, env, cues):
    beyond()
    y = 40.0
    jay = person("JAY")
    crowd = [(person(n), x, dy) for n, x, dy in (("OTTO", -1.9, -3.8), ("MAE", -0.95, -3.2), ("LIV", 0.95, -3.2), ("ROSA", 1.9, -3.8), ("BRAM", 0.0, -5.0))]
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
        for i, (c, x, dy) in enumerate(crowd):
            move(c, f, x, y + dy, face=PI, t=t, phase=i * 1.7, mood=0.1)
            face_real(c, f, t, glad=0.95)
        u = ramp(t, 0.0, dur)
        shoot(cam, f, (mix(0.3, -0.05, u), y + mix(2.5, 3.2, u), mix(1.55, 1.45, u)), (0.0, y, mix(1.34, 1.24, u)), t, roll=mix(0.03, -0.02, u), shake=0.01, seed=39.0)


SHOTS = {"hook": hook6, "stare": stare6, "otto": otto6, "crack": crack6, "keys": keys6, "offer": offer6, "back": back6, "open": open6, "end": end6}


run()
