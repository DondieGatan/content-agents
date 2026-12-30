"""Runs inside Blender: the nine shots of part 10, "In this town, nobody can let go... except me" (Jay touches the whole key, Mae warns him, he throws it away and the reflection catches it).
blender -b --factory-startup --python part10.py -- job.json"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
_path = os.path.join(HERE, "part9.py")
_src = open(_path, encoding="utf-8").read()
exec(compile(_src[:_src.index("\nSHOTS = {")], _path, "exec"))   # everything parts 3 to 9 built, but not their shots


def duo10(frames, env, cues, seed, jx, tx, cam_a, cam_b, look, jay_mood=0.8, scared=0.9, talk=None, tarms=False):
    beyond()
    y = 40.0
    jay, twin = person("JAY"), person("JAY")
    stage_lights(y, (-1.0, y - 2.8, 2.8), 260, (1.3, y + 3.0, 3.0), 450, (0.6, y - 1.2, 1.3), 28)
    post(glow=0.9, size=0.55, threshold=0.75)
    cam = pull(lens(2.3), 42)
    dur = frames / FPS
    for f in posed(frames):
        t = f / FPS
        u = ramp(t, 0.0, dur)
        move(jay, f, jx, y - 0.8, face=FACE, t=t, mood=jay_mood)
        face_real(jay, f, t, scared=scared, wide=0.9)
        if tarms:
            move(twin, f, tx, y, face=PI + 0.3, t=t, mood=0.2, arms={1: mix(REST3[1], (-1.2, 0.1, -0.35), ramp(t, 0.2, 0.9))})
        else:
            move(twin, f, tx, y, face=PI + 0.3, t=t, mood=0.2)
        face_real(twin, f, t, glad=0.95)
        shoot(cam, f, (mix(cam_a[0], cam_b[0], u), y - mix(cam_a[1], cam_b[1], u), mix(cam_a[2], cam_b[2], u)), (look[0], y + look[1], look[2]), t,
              roll=mix(-0.03, 0.03, u), shake=0.015, seed=seed)


# ---- 1: the hand reaches ---------------------------------------------------------------------------------------------------------------
def hook10(frames, env, cues):
    duo10(frames, env, cues, 71.0, -0.6, 0.7, (0.0, 6.6, 1.5), (0.1, 5.4, 1.4), (0.05, 0.0, 1.3))


# ---- 2: the key is warm -------------------------------------------------------------------------------------------------------------------
def warm10(frames, env, cues):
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
        face_real(jay, f, t, scared=0.9, wide=0.95)
        shoot(cam, f, (mix(0.6, 0.2, u), y - mix(3.0, 2.2, u), mix(1.8, 1.2, u)), (0.0, y - 0.4, 0.9), t, roll=mix(0.03, -0.02, u), shake=0.015, seed=72.0)


# ---- 3: Mae warns him -------------------------------------------------------------------------------------------------------------------
def mae10(frames, env, cues):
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
        move(mae, f, 0.8, y + 0.3, face=PI + 0.3, t=t, mood=0.5)
        face_real(mae, f, t, openness=lip(env, f), glad=0.05)
        shoot(cam, f, (mix(0.1, 0.3, u), y - mix(6.4, 5.6, u), 1.5), (0.1, y - 0.3, 1.25), t, roll=mix(0.02, -0.03, u), shake=0.01, seed=73.0)


# ---- 4: the twin laughs ------------------------------------------------------------------------------------------------------------------
def twin10(frames, env, cues):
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
        shoot(cam, f, (mix(0.3, 0.1, u), y - mix(5.6, 6.4, u), 1.5), (0.1, y - 0.3, 1.25), t, roll=mix(-0.02, 0.03, u), shake=0.01, seed=74.0)


# ---- 5: the neighbors form a ring ---------------------------------------------------------------------------------------------------
def ring10(frames, env, cues):
    beyond()
    y = 40.0
    jay = person("JAY")
    crowd = [(person(n), x, dy) for n, x, dy in (("OTTO", -0.3, 4.0), ("LIV", 1.0, 4.8), ("ROSA", 2.3, 4.2))]
    red_prints(y - 12.0, y - 0.6)
    lit((0, y, 1.4), (1.6, y + 3.0, 2.9), 230, (0.6, y - 5.0, 3.6), 900)
    post(glow=1.0, size=0.6, threshold=0.72)
    cam = pull(lens(2.5), 40)
    dur = frames / FPS
    for f in posed(frames):
        t = f / FPS
        u = ramp(t, 0.0, dur)
        move(jay, f, -1.3, y - 1.0, face=FACE, t=t, mood=0.8)
        face_real(jay, f, t, scared=0.9, wide=0.9)
        for i, (c, x, dy) in enumerate(crowd):
            move(c, f, x, y + dy, face=PI, t=t, phase=i * 1.7, mood=0.1)
            face_real(c, f, t, glad=0.95)
        shoot(cam, f, (mix(0.7, 0.4, u), y - mix(4.6, 3.8, u), 1.5), (0.4, y + 1.0, 1.3), t, roll=mix(0.03, -0.03, u), shake=0.015, seed=75.0)


# ---- 6: Otto frowns -------------------------------------------------------------------------------------------------------------------------
def otto10(frames, env, cues):
    beyond()
    y = 40.0
    jay, otto = person("JAY"), person("OTTO")
    stage_lights(y, (-1.5, y - 3.0, 3.0), 260, (1.5, y + 3.0, 3.2), 520, (0.2, y - 1.0, 1.0), 40)
    post(glow=0.9, size=0.55, threshold=0.75)
    cam = pull(lens(2.4), 42)
    dur = frames / FPS
    for f in posed(frames):
        t = f / FPS
        u = ramp(t, 0.0, dur)
        move(jay, f, -0.6, y - 1.0, face=FACE, t=t, mood=0.8)
        face_real(jay, f, t, scared=0.8 - 0.5 * u, wide=0.8)
        move(otto, f, 0.8, y + 0.3, face=PI + 0.3, t=t, mood=0.3)
        face_real(otto, f, t, openness=lip(env, f), glad=0.95 - 0.9 * ramp(t, 0.2, 1.0))
        shoot(cam, f, (mix(0.1, 0.3, u), y - mix(6.4, 5.6, u), 1.5), (0.1, y - 0.3, 1.25), t, roll=mix(0.03, -0.02, u), shake=0.01, seed=76.0)


# ---- 7: the throw ---------------------------------------------------------------------------------------------------------------------------
def toss10(frames, env, cues):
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
        move(jay, f, -0.7, y - 0.8, face=FACE, t=t, mood=0.9, arms={1: mix(REST3[1], (-2.6, 0.1, -0.2), ramp(t, 0.2, 0.9))})
        face_real(jay, f, t, scared=0.9, wide=0.9)
        move(twin, f, 0.8, y + 0.4 - 0.5 * ramp(t, 1.5, 3.0), face=PI + 0.3, t=t, mood=0.6)
        face_real(twin, f, t, glad=0.95)
        shoot(cam, f, (mix(0.0, 0.2, u), y - mix(6.6, 5.4, u), mix(1.2, 1.7, u)), (0.05, y - 0.3, mix(1.3, 2.0, u)), t, roll=mix(0.02, -0.03, u), shake=0.02, seed=77.0)


# ---- 8: the lock on Jay -----------------------------------------------------------------------------------------------------------------------
def lock10(frames, env, cues):
    beyond()
    y = 40.0
    jay, twin = person("JAY"), person("JAY")
    stage_lights(y, (-1.0, y - 2.6, 2.8), 230, (1.3, y + 3.0, 3.0), 450, (0.0, y - 0.8, 1.0), 45)
    post(glow=0.9, size=0.55, threshold=0.75)
    cam = pull(lens(2.5), 40)
    dur = frames / FPS
    for f in posed(frames):
        t = f / FPS
        u = ramp(t, 0.0, dur)
        move(jay, f, -0.5, y - 0.6, face=FACE, t=t, mood=0.7)
        face_real(jay, f, t, scared=0.95, wide=0.95)
        move(twin, f, 0.8, y + 0.4, face=PI + 0.3, t=t, mood=0.2)
        face_real(twin, f, t, openness=lip(env, f), glad=0.95)
        shoot(cam, f, (mix(0.1, 0.2, u), y - mix(6.6, 5.4, u), 1.5), (0.1, y - 0.3, 1.25), t, roll=mix(0.03, -0.03, u), shake=0.02, seed=78.0)


# ---- 9: the choice -----------------------------------------------------------------------------------------------------------------------------
def end10(frames, env, cues):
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
        face_real(jay, f, t, openness=lip(env, f), scared=0.85, wide=0.9)
        move(twin, f, -0.6, y, face=PI, t=t, mood=0.2)
        face_real(twin, f, t, glad=0.95)
        move(mae, f, 0.0, y - 2.8, face=PI, t=t, mood=0.1)
        face_real(mae, f, t, glad=0.1)
        shoot(cam, f, (mix(-0.1, 0.0, u), y + mix(5.8, 5.0, u), 1.5), (0.0, y - 0.5, mix(1.34, 1.24, u)), t, roll=mix(-0.03, 0.02, u), shake=0.01, seed=79.0)


SHOTS = {"hook": hook10, "warm": warm10, "mae": mae10, "twin": twin10, "ring": ring10, "otto": otto10, "toss": toss10, "lock": lock10, "end": end10}


run()
