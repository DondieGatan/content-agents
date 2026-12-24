"""Runs inside Blender: the nine shots of part 5, "In this town, even a voice can be locked in a jar".
blender -b --factory-startup --python part5.py -- job.json"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
for _file in ("world.py", "night.py"):
    _path = os.path.join(HERE, _file)
    exec(compile(open(_path, encoding="utf-8").read(), _path, "exec"))   # the cast, the places and run()

CAST.update({
    "THEO": dict(shirt=(200, 200, 230), pants=(50, 50, 70), hair=(60, 50, 40), style="cap", outfit="overall"),
})

CARRY = both(-1.4, -0.35, -0.1)      # both hands together in front, holding one jar


def held(jar, f, x, y, face=0.0, reach=0.54, z=0.6):
    """Keep a jar in front of a toy that stands at (x, y) and looks towards face."""
    key(jar["root"], f, loc=(x + reach * math.sin(face), y - reach * math.cos(face), z))


# ---- 1: door B ------------------------------------------------------------------------------------------------------------
def choice(frames, env, cues):
    vault(False)
    box((-1.1, 1.6, 1.1), (1.0, 0.1, 2.2), mat("doorA", (60, 120, 200), rough=0.5), 0.03)
    box((1.0, 1.66, 1.1), (1.0, 0.02, 2.2), mat("vdark", (3, 3, 8), rough=0.9, coat=0), 0)
    hinge = empty((1.5, 1.6, 0))
    box((-0.5, 0, 1.1), (1.0, 0.08, 2.2), mat("doorB", (120, 40, 50), rough=0.5), 0.03, hinge)
    headline("A", 0.45, GREEN, (-1.1, 1.5, 2.5))
    headline("B", 0.45, RED, (1.0, 1.5, 2.5))
    jay, boy = toy("JAY"), toy("THEO")
    title = card([("PART 5", 0.3, YELLOW), ("THE JARS", 0.22, GREY)], (0.0, -2.0, 2.6), 1.8)
    go = cues[2]
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        walk = ramp(t, go, go + 1.0)
        moving = ramp(t, go, go + 0.15) * (1 - ramp(t, go + 0.85, go + 1.0))
        x, y = mix(0.4, 1.0, walk), mix(-0.8, 0.6, walk)
        stand(jay, f, x, y, face=face_to(0.4, -0.8, 1.0, 0.6) * ramp(t, go - 0.3, go), t=t, step=moving)
        face_anim(jay, f, t, 0.0, wide=0.8, scared=0.8)
        stand(boy, f, -0.9, -0.1, face=0.4, t=t, phase=1.0)
        face_anim(boy, f, t, 0.0, wide=0.2, scared=0.3)
        key(hinge, f, rot=(0, 0, -1.7 * ramp(t, go + 0.2, go + 1.0)))
        pop(title, f, t, 0.1, stop=cues[1] - 0.1)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -8.4, 2.4), (0.3, -7.2, 2.3), u), (0.1, 0.8, 1.6))


# ---- 2: the room of jars --------------------------------------------------------------------------------------------------
def jars_room(frames, env, cues):
    jars = vault()
    dim(jars["wren"])
    jay, boy = toy("JAY"), toy("THEO")
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        stand(jay, f, -0.7, -0.4, face=PI, t=t, look=0.6 * math.sin(1.4 * t))
        face_anim(jay, f, t, 0.0, wide=0.8, scared=0.4)
        stand(boy, f, 0.8, -0.2, face=PI, t=t, phase=1.5)
        face_anim(boy, f, t, 0.0)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((-0.8, -8.0, 3.0), (0.6, -7.0, 2.6), u), (0.0, 2.6, 1.6))


# ---- 3: my own jar --------------------------------------------------------------------------------------------------------
def mine_shot(frames, env, cues):
    jars = vault()
    dim(jars["wren"])
    jay = toy("JAY")
    hum, reach = cues[2], cues[2] + 1.0
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        up = ramp(t, reach, reach + 0.6)
        stand(jay, f, -0.5, 0.2, face=PI - 0.35, t=t,
              arms={-1: mix(REST[-1], (-1.7, 0.1, -0.1), up), 1: REST[1]})
        face_anim(jay, f, t, 0.0, wide=0.8, scared=0.5)
        beat = 0.25 * math.sin(10 * t) * ramp(t, hum, hum + 0.3)
        key(jars["jay"]["core"], f, scale=(1 + beat,) * 3)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -7.0, 2.4), (0.1, -5.4, 2.1), u), (0.05, 2.7, 1.5))


# ---- 4: Theo stops me -----------------------------------------------------------------------------------------------------
def stop_me(frames, env, cues):
    jars = vault()
    dim(jars["wren"])
    jay, boy = toy("JAY"), toy("THEO")
    grab, said = cues[0], cues[1]
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        catch = ramp(t, grab, grab + 0.3)
        stand(jay, f, 0.65, -0.3, face=0.0, t=t, look=-0.5 * catch,
              arms={-1: mix(REST[-1], (0.0, 1.4, -0.05), ramp(t, 0.0, grab)), 1: REST[1]},      # his arm, out towards Theo
              shake=0.008 * math.sin(40 * t) * catch * (1 - ramp(t, said, said + 0.3)))
        face_anim(jay, f, t, 0.0, wide=0.9, scared=0.7)
        stand(boy, f, -0.7, -0.5, face=face_to(-0.7, -0.5, 0.65, -0.3) * 0.65, t=t, phase=1.0,
              arms={1: mix(REST[1], (-1.5, -0.1, -0.1), catch), -1: REST[-1]})
        face_anim(boy, f, t, talk(t, said, said + 1.4) or talk(t, cues[2], cues[2] + 1.0), wide=0.4, scared=0.6)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -8.2, 2.3), (0.0, -7.0, 2.1), u), (0.0, 0.4, 1.4))


# ---- 5: I take Theo's jar -------------------------------------------------------------------------------------------------
def lift(frames, env, cues):
    jars = vault()
    dim(jars["wren"])
    jay = toy("JAY")
    jar = jars["theo"]
    take, slam = cues[0], cues[1]
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        down = ramp(t, take + 0.2, take + 1.2)
        turn = ramp(t, take + 0.9, take + 1.6)
        face = PI * (1 - turn)
        stand(jay, f, -0.4, -0.3, face=face, t=t, arms=CARRY)
        face_anim(jay, f, t, 0.0, wide=0.9, scared=0.6 * ramp(t, slam, slam + 0.3))
        front_of = (-0.4 + 0.54 * math.sin(face), -0.3 - 0.54 * math.cos(face), 0.6)
        key(jar["root"], f, loc=mix((-0.7, 2.7, 2.3), front_of, down))
        hit = ramp(t, slam, slam + 0.2)
        key(jar["core"], f, loc=(0.07 * math.sin(30 * t) * hit, 0, 0.31), scale=(1 + 0.3 * hit,) * 3)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -8.6, 2.6), (-0.3, -6.4, 1.9), u), (-0.4, 0.4, 1.4))


# ---- 6: the jar talks -----------------------------------------------------------------------------------------------------
def warn(frames, env, cues):
    jars = vault()
    dim(jars["wren"])
    jay, boy = toy("JAY"), toy("THEO")
    jar = jars["theo"]
    glow = light("POINT", (-0.5, -1.4, 1.2), 0, (0.6, 0.75, 1.0), shadow_soft_size=0.3)
    last = cues[2]
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        stand(jay, f, -0.5, -0.6, face=0.0, t=t, arms=CARRY, shake=0.005 * math.sin(40 * t) * ramp(t, last, last + 0.3))
        face_anim(jay, f, t, 0.0, wide=1.0, scared=ramp(t, cues[1], cues[1] + 0.3))
        stand(boy, f, 1.0, 0.9, face=-0.2, t=t, phase=1.0)
        face_anim(boy, f, t, 0.0)
        held(jar, f, -0.5, -0.6)
        loud = env[f - 1]
        key(jar["core"], f, scale=(1 + 0.6 * loud,) * 3)
        glow.data.energy = 8 + 30 * loud
        glow.data.keyframe_insert("energy", frame=f)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -7.8, 2.0), (-0.1, -6.8, 1.9), u), (0.0, 0.2, 1.3))


# ---- 7: the boy smiles ----------------------------------------------------------------------------------------------------
def smile(frames, env, cues):
    jars = vault()
    dim(jars["wren"])
    jay, boy = toy("JAY"), toy("THEO")
    jar = jars["theo"]
    reach, said = cues[2], cues[3]
    words = card([("WREN'S VOICE", 0.2, RED)], (0.0, -1.2, 2.5), 1.8)
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        face = face_to(0.75, -0.7, -0.75, 0.1) * 0.55 * ramp(t, cues[0], cues[0] + 1.2)
        stand(jay, f, 0.75, -0.7, face=face, t=t, arms=CARRY, shake=0.005 * math.sin(40 * t) * ramp(t, said, said + 0.3))
        face_anim(jay, f, t, 0.0, wide=1.0, scared=1.0)
        held(jar, f, 0.75, -0.7, face)
        out = ramp(t, reach, reach + 0.5)
        stand(boy, f, -0.75, 0.1, face=face_to(-0.75, 0.1, 0.75, -0.7) * 0.6, t=t, phase=1.0,
              arms={s: mix(REST[s], SLEEP[s], out) for s in (-1, 1)})
        asleep(boy, f, t, talk(t, reach, frames / FPS - 0.3))
        pop(words, f, t, said)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -8.4, 2.3), (-0.2, -7.0, 2.0), u), (0.0, 0.2, 1.5))


# ---- 8: a new jar, and the bell -------------------------------------------------------------------------------------------
def new_jar(frames, env, cues):
    jars = vault()
    jar = jars["wren"]
    jay = toy("JAY")
    glow = light("POINT", (0.7, 2.2, 2.6), 0, (0.3, 0.9, 1.0), shadow_soft_size=0.25)
    wake, name, bell = cues[0], cues[1], cues[2]
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        lit = ramp(t, wake, wake + 0.5)
        key(jar["core"], f, scale=(max(lit * (1 + 0.15 * math.sin(9 * t)), 0.001),) * 3)
        key(jar["tag"], f, scale=(max(ramp(t, name, name + 0.3), 0.001),) * 3)
        glow.data.energy = 30 * lit
        glow.data.keyframe_insert("energy", frame=f)
        ring = ramp(t, bell, bell + 0.2)
        stand(jay, f, -0.55, -0.2, face=PI - 0.4, t=t, look=0.0, nod=-0.25 * ring)
        face_anim(jay, f, t, 0.0, wide=1.0, scared=1.0)
        shake = 0.03 * math.sin(50 * t) * ring * max(0.0, math.sin(5 * (t - bell)))
        push = ramp(t, 0.0, bell)
        aim(cam, f, mix((0.0, -7.6, 2.4), (0.1, -6.2, 2.6), push), (0.2 + shake, 2.7, 1.8 + shake))


# ---- 9: only one ----------------------------------------------------------------------------------------------------------
def end(frames, env, cues):
    jars = vault()
    jay = toy("JAY")
    mine, theirs = jars["jay"], jars["theo"]
    sign_a = card([("MINE", 0.24, YELLOW)], (-0.5, -1.5, 0.3), 0.85)      # dark panels under the jars, clear of the shelves
    sign_b = card([("THEO", 0.24, WHITE)], (0.5, -1.5, 0.3), 0.85)
    banners = [(headline(body, size, colour, (0.0, -2.0, z)), wait)
               for body, z, size, colour, wait in (("FOLLOW", 3.1, 0.36, YELLOW, 0.0), ("FOR PART 6", 2.62, 0.3, WHITE, 0.2))]
    ask, follow, loop = cues[2], cues[3], cues[4]
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        stand(jay, f, 0.0, -0.8, face=0.0, t=t, arms=both(-1.4, 0.02, -0.1), shake=0.006 * math.sin(38 * t),
              look=0.35 * math.sin(2.4 * t))
        face_anim(jay, f, t, 0.0, wide=1.0, scared=1.0)
        key(mine["root"], f, loc=(-0.43, -1.32, 0.66))
        key(theirs["root"], f, loc=(0.43, -1.32, 0.66))
        pop(sign_a, f, t, ask)
        pop(sign_b, f, t, ask + 0.3)
        for banner, wait in banners:
            pop(banner, f, t, follow + wait, stop=loop - 0.1)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -8.6, 2.1), (0.0, -7.8, 2.4), u), (0.0, 0.0, 1.6))


SHOTS = {"choice": choice, "jars": jars_room, "mine": mine_shot, "stop": stop_me, "lift": lift, "warn": warn, "smile": smile,
         "wren": new_jar, "end": end}


run()
