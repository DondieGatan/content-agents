"""Runs inside Blender: the eight shots of part 9, "In this town, nobody can hide... except me" (the reflection steps out of the puddle, Mae frowns for the first time).
blender -b --factory-startup --python part9.py -- job.json"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
_path = os.path.join(HERE, "part8.py")
_src = open(_path, encoding="utf-8").read()
exec(compile(_src[:_src.index("\nSHOTS = {")], _path, "exec"))   # everything parts 3 to 8 built, but not their shots


# ---- 1: the reflection steps out ---------------------------------------------------------------------------------------------------
def hook9(frames, env, cues):
    beyond()
    y = 40.0
    jay, twin = person("JAY"), person("JAY")
    stage_lights(y, (-1.0, y - 2.8, 2.8), 260, (1.3, y + 3.0, 3.0), 450, (0.6, y - 1.2, 1.3), 28)
    post(glow=0.9, size=0.55, threshold=0.75)
    cam = pull(lens(2.2), 42)
    dur = frames / FPS
    for f in posed(frames):
        t = f / FPS
        u = ramp(t, 0.0, dur)
        move(jay, f, -0.6, y - 0.8, face=FACE, t=t, mood=0.8)
        face_real(jay, f, t, scared=0.9, wide=0.9)
        move(twin, f, 0.7, y + 0.2 - 0.3 * ramp(t, 0.5, 3.0), face=PI, t=t, mood=0.2)
        face_real(twin, f, t, glad=0.95)
        shoot(cam, f, (mix(0.0, 0.1, u), y - mix(6.6, 5.8, u), 1.5), (0.05, y, 1.3), t, roll=mix(-0.03, 0.03, u), shake=0.02, seed=61.0)


# ---- 2: the pieces of the key --------------------------------------------------------------------------------------------------------
def pieces9(frames, env, cues):
    beyond()
    y = 40.0
    jay = person("JAY")
    stage_lights(y, (-1.0, y - 2.6, 2.8), 230, (1.3, y + 3.0, 3.0), 450, (0.0, y - 0.6, 0.5), 40)
    post(glow=0.9, size=0.55, threshold=0.75)
    cam = pull(lens(2.3), 40)
    dur = frames / FPS
    for f in posed(frames):
        t = f / FPS
        u = ramp(t, 0.0, dur)
        move(jay, f, 0.0, y, face=FACE, t=t, mood=0.8)
        face_real(jay, f, t, scared=0.85, wide=0.9)
        shoot(cam, f, (mix(0.8, 0.3, u), y - mix(3.2, 2.4, u), mix(1.9, 1.0, u)), (0.0, y - 0.4, 0.8), t, roll=mix(0.03, -0.02, u), shake=0.012, seed=62.0)


# ---- 3 and 4: the twin speaks, then Mae frowns ------------------------------------------------------------------------------
def twin9(frames, env, cues):
    beyond()
    y = 40.0
    jay, twin = person("JAY"), person("JAY")
    stage_lights(y, (-1.5, y - 3.0, 3.0), 260, (1.5, y + 3.0, 3.2), 520, (0.2, y - 1.0, 1.0), 40)
    post(glow=0.9, size=0.55, threshold=0.75)
    cam = pull(lens(2.4), 42)
    dur = frames / FPS
    for f in posed(frames):
        t = f / FPS
        u = ramp(t, 0.0, dur)
        move(jay, f, -0.6, y - 1.0, face=FACE, t=t, mood=0.8)
        face_real(jay, f, t, scared=0.9, wide=0.85)
        move(twin, f, 0.8, y + 0.3, face=PI + 0.3, t=t, mood=0.2)
        face_real(twin, f, t, openness=lip(env, f), glad=0.95)
        shoot(cam, f, (mix(0.1, 0.3, u), y - mix(6.4, 5.6, u), 1.5), (0.1, y - 0.3, 1.25), t, roll=mix(-0.02, 0.03, u), shake=0.01, seed=63.0)


def mae9(frames, env, cues):
    beyond()
    y = 40.0
    jay, mae = person("JAY"), person("MAE")
    stage_lights(y, (-1.5, y - 3.0, 3.0), 260, (1.5, y + 3.0, 3.2), 520, (0.2, y - 1.0, 1.0), 40)
    post(glow=0.9, size=0.55, threshold=0.75)
    cam = pull(lens(2.4), 42)
    dur = frames / FPS
    for f in posed(frames):
        t = f / FPS
        u = ramp(t, 0.0, dur)
        move(jay, f, -0.6, y - 1.0, face=FACE, t=t, mood=0.8)
        face_real(jay, f, t, scared=0.85, wide=0.9)
        move(mae, f, 0.8, y + 0.3, face=PI + 0.3, t=t, mood=0.4)
        face_real(mae, f, t, openness=lip(env, f), glad=0.95 - 0.9 * ramp(t, 0.8, 1.8))
        shoot(cam, f, (mix(0.1, 0.3, u), y - mix(6.4, 5.6, u), 1.5), (0.1, y - 0.3, 1.25), t, roll=mix(0.02, -0.03, u), shake=0.01, seed=64.0)


# ---- 5: every door opens -----------------------------------------------------------------------------------------------------------------
def doors9(frames, env, cues):
    beyond()
    y = 40.0
    jay = person("JAY")
    crowd = [(person(n), x, dy) for n, x, dy in (("OTTO", -2.0, 4.0), ("LIV", 0.0, 4.8), ("ROSA", 2.0, 4.2))]
    red_prints(y - 12.0, y - 0.6)
    lit((0, y, 1.4), (1.6, y + 3.0, 2.9), 230, (0.6, y - 5.0, 3.6), 900)
    post(glow=1.0, size=0.6, threshold=0.72)
    cam = pull(lens(2.5), 40)
    dur = frames / FPS
    for f in posed(frames):
        t = f / FPS
        u = ramp(t, 0.0, dur)
        move(jay, f, 0.0, y - 1.0, face=FACE, t=t, mood=0.8)
        face_real(jay, f, t, scared=0.9, wide=0.9)
        for i, (c, x, dy) in enumerate(crowd):
            move(c, f, x, y + dy, face=PI, t=t, phase=i * 1.7, mood=0.1)
            face_real(c, f, t, glad=0.95)
        shoot(cam, f, (mix(0.6, 0.1, u), y - mix(4.6, 3.8, u), 1.5), (0.0, y + 1.0, 1.3), t, roll=mix(0.03, -0.03, u), shake=0.015, seed=65.0)


# ---- 6: Jay runs, the twin follows ---------------------------------------------------------------------------------------------------
def run9(frames, env, cues):
    beyond()
    y = 40.0
    jay, twin = person("JAY"), person("JAY")
    stage_lights(y, (-1.0, y - 2.6, 2.8), 230, (1.3, y + 6.0, 3.0), 450, (0.6, y - 1.2, 1.3), 24)
    post(glow=0.9, size=0.55, threshold=0.75)
    cam = pull(lens(2.2), 44)
    dur = frames / FPS
    for f in posed(frames):
        t = f / FPS
        u = ramp(t, 0.0, dur)
        move(jay, f, -0.5, y - 1.0 + 3.0 * u, face=0.0, t=t, mood=0.9)
        face_real(jay, f, t, scared=0.95, wide=0.9)
        move(twin, f, 0.6, y - 1.3 + 3.0 * u, face=0.0, t=t, mood=0.9)
        face_real(twin, f, t, glad=0.95)
        shoot(cam, f, (0.05, y - 6.5 + 3.0 * u, 1.5), (0.05, y - 1.0 + 3.0 * u, 1.2), t, roll=mix(0.04, -0.04, u), shake=0.03, seed=66.0)


# ---- 7: the whole key --------------------------------------------------------------------------------------------------------------------
def whole9(frames, env, cues):
    beyond()
    y = 40.0
    jay, twin = person("JAY"), person("JAY")
    stage_lights(y, (-1.0, y - 3.0, 2.8), 200, (1.3, y + 3.0, 3.0), 350, (0.0, y - 1.0, 0.8), 30)
    post(glow=0.9, size=0.55, threshold=0.75)
    cam = pull(lens(2.4), 40)
    dur = frames / FPS
    for f in posed(frames):
        t = f / FPS
        u = ramp(t, 0.0, dur)
        move(jay, f, -0.6, y - 0.8, face=FACE, t=t, mood=0.8)
        face_real(jay, f, t, scared=0.85, wide=0.85)
        move(twin, f, 0.7, y, face=PI + 0.3, t=t, mood=0.2, arms={1: mix(REST3[1], (-1.2, 0.1, -0.35), ramp(t, 0.5, 1.3))})
        face_real(twin, f, t, glad=0.95)
        shoot(cam, f, (mix(0.2, 0.1, u), y - mix(6.6, 5.8, u), 1.5), (0.05, y - 0.3, 1.3), t, roll=mix(0.02, -0.02, u), shake=0.01, seed=67.0)


# ---- 8: the choice -------------------------------------------------------------------------------------------------------------------------
def end9(frames, env, cues):
    beyond()
    y = 40.0
    jay, twin, mae = person("JAY"), person("JAY"), person("MAE")
    red_prints(y - 12.0, y - 0.6)
    lit((0, y, 1.4), (1.6, y + 3.0, 2.9), 230, (0.6, y - 5.0, 3.6), 900)
    post(glow=1.0, size=0.6, threshold=0.72)
    cam = pull(lens(2.6), 40)
    dur = frames / FPS
    for f in posed(frames):
        t = f / FPS
        u = ramp(t, 0.0, dur)
        move(jay, f, 0.6, y, face=PI, t=t, mood=0.8)
        face_real(jay, f, t, openness=lip(env, f), scared=0.8, wide=0.9)
        move(twin, f, -0.6, y, face=PI, t=t, mood=0.2)
        face_real(twin, f, t, glad=0.95)
        move(mae, f, 0.0, y - 2.8, face=PI, t=t, mood=0.1)
        face_real(mae, f, t, glad=0.1)
        shoot(cam, f, (mix(0.1, 0.0, u), y + mix(5.8, 5.0, u), 1.5), (0.0, y - 0.5, mix(1.34, 1.24, u)), t, roll=mix(0.03, -0.02, u), shake=0.01, seed=68.0)


SHOTS = {"hook": hook9, "pieces": pieces9, "twin": twin9, "mae": mae9, "doors": doors9, "run": run9, "whole": whole9, "end": end9}


run()
