"""Runs inside Blender: the nine shots of part 8, "The secret goodnight".
blender -b --factory-startup --python part8.py -- job.json"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
for _file in ("world.py", "night.py"):
    _path = os.path.join(HERE, _file)
    exec(compile(open(_path, encoding="utf-8").read(), _path, "exec"))   # the cast, the places and run()

CAST.update({
    "THEO": dict(shirt=(200, 200, 230), pants=(50, 50, 70), hair=(60, 50, 40), style="cap", outfit="overall"),
    "MOM": dict(shirt=(190, 100, 150), pants=(70, 70, 110), hair=(120, 70, 40), style="long", outfit="stripe", bow=(250, 230, 120)),
})

OPEN = both(-1.3, 0.7, -0.2)         # arms open for a hug
PINK, ORANGE, BLUE = (255, 120, 180), (240, 132, 48), (150, 190, 255)


def quake(t, at):
    """The camera shake of one ring of the bell."""
    return 0.035 * math.sin(50 * t) * ramp(t, at, at + 0.1) * (1 - ramp(t, at + 0.5, at + 0.9))


def note():
    """The chalk note on the road."""
    return road_words("MOM", 0.0, 1.25, 0.56), road_words("NOT ME", 0.0, 0.55, 0.5)


# ---- 1: the chalk ---------------------------------------------------------------------------------------------------------
def choice(frames, env, cues):
    street()
    jay, mum, fake = toy("JAY"), toy("MOM"), toy("THEO")
    stick = chalk()
    grab = cues[2]
    title = card([("PART 8", 0.3, YELLOW), ("THE SECRET", 0.21, GREY)], (0.0, -2.0, 2.6), 1.8)
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        down = ramp(t, grab, grab + 0.5)
        stand(jay, f, -0.8, -0.5, face=0.0, t=t, crouch=down, arms={-1: REST[-1], 1: mix(REST[1], (-1.0, 0.0, -0.3), down)})
        face_anim(jay, f, t, 0.0, wide=1.0, scared=0.8 * (1 - down))
        key(stick, f, loc=mix((-0.45, -1.15, 0.07), (-0.47, -1.05, 0.5), down))
        stand(mum, f, 0.25, 1.9, face=1.2, t=t, phase=1.0, arms=OPEN)
        face_anim(mum, f, t, 0.0)
        stand(fake, f, 1.6, 1.8, face=-1.2, t=t, phase=2.0)
        asleep(fake, f, t)
        pop(title, f, t, 0.1, stop=cues[1] - 0.1)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -9.6, 2.6), (-0.1, -8.6, 2.5), u), (0.0, 0.2, 1.45))


# ---- 2: the note on the road ----------------------------------------------------------------------------------------------
def write(frames, env, cues):
    street()
    jay, mum, fake = toy("JAY"), toy("MOM"), toy("THEO")
    stick = chalk()
    top, bottom = note()
    words, stare = cues[1], cues[2]
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        busy = 1 - ramp(t, stare - 0.3, stare)
        stroke = math.sin(9 * t) * busy
        stand(jay, f, 0.0, 2.2, face=0.0, t=t, crouch=1.0, arms={-1: REST[-1], 1: (-1.0, 0.15 * stroke, -0.3)},
              nod=-0.2 * (1 - busy))
        face_anim(jay, f, t, 0.0, wide=0.6, scared=0.6)
        key(stick, f, loc=(0.3 + 0.1 * stroke, 1.68, 0.45))
        pop(top, f, t, words - 0.3)
        pop(bottom, f, t, words + 0.3)
        see = ramp(t, stare, stare + 0.4)
        stand(mum, f, -1.4, 2.3, face=0.5, t=t, phase=1.0, nod=0.3 * see)
        face_anim(mum, f, t, 0.0, wide=see, scared=0.4 * see)
        stand(fake, f, 1.4, 2.3, face=-0.5, t=t, phase=2.0)
        asleep(fake, f, t)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -7.8, 6.0), (0.0, -7.3, 5.6), u), (0.0, 1.2, 1.3))


# ---- 3: the Bell calls it a lie -------------------------------------------------------------------------------------------
def lie(frames, env, cues):
    street()
    jay, mum, fake = toy("JAY"), toy("MOM"), toy("THEO")
    note()
    say, like, away = cues[0], cues[1], cues[2]
    words = card([("IN MY VOICE", 0.21, RED)], (0.3, -0.6, 2.6), 1.8)
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        step = ramp(t, away, away + 0.8)
        stand(jay, f, -1.5, 2.0, face=0.5, t=t, lean=0.1, shake=0.006 * math.sin(40 * t))
        face_anim(jay, f, t, 0.0, wide=1.0, scared=1.0)
        x = mix(-0.25, 0.2, step)
        stand(mum, f, x, 2.2, face=mix(-0.5, -0.9, step), t=t, phase=1.0, step=step * (1 - step) * 4)
        face_anim(mum, f, t, 0.0, wide=0.6, scared=0.7)
        stand(fake, f, 1.5, 1.6, face=-0.6, t=t, phase=2.0,
              arms={-1: REST[-1], 1: mix(REST[1], (-1.45, 0.3, -0.1), ramp(t, say, say + 0.4))})
        asleep(fake, f, t, talk(t, say, like - 0.1) * 1.6)
        pop(words, f, t, like)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -8.8, 3.8), (0.0, -8.0, 3.5), u), (0.0, 1.4, 1.1))


# ---- 4: show me our goodnight ---------------------------------------------------------------------------------------------
def test(frames, env, cues):
    street()
    jay, mum, fake = toy("JAY"), toy("MOM"), toy("THEO")
    ask, never = cues[1], cues[2]
    words = card([("OUR SECRET", 0.23, YELLOW)], (0.0, -1.2, 2.7), 1.9)
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        stand(mum, f, 0.0, 0.9, face=0.0, t=t, phase=1.0, look=0.5 * math.sin(2.0 * t) * ramp(t, never, never + 0.4),
              arms={-1: REST[-1], 1: mix(REST[1], (-1.0, 0.1, -0.6), ramp(t, ask, ask + 0.4))})
        face_anim(mum, f, t, talk(t, ask, never - 0.2), wide=0.5, scared=0.3)
        stand(jay, f, -1.3, -0.2, face=0.7, t=t)
        face_anim(jay, f, t, 0.0, wide=0.8, scared=0.5)
        stand(fake, f, 1.3, -0.2, face=-0.7, t=t, phase=2.0)
        asleep(fake, f, t)
        pop(words, f, t, never)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -9.8, 2.7), (0.0, -9.0, 2.5), u), (0.0, 0.2, 1.35))


# ---- 5: two taps and the moon ---------------------------------------------------------------------------------------------
def secret(frames, env, cues):
    street()
    jay, mum, fake = toy("JAY"), toy("MOM"), toy("THEO")
    taps, moon, froze = cues[0], cues[1], cues[2]
    words = headline("TAP TAP", 0.3, YELLOW, (-0.2, -1.2, 2.6))
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        tap = sum(math.sin(PI * ramp(t, a, a + 0.3)) for a in (taps + 0.4, taps + 0.8))
        heart = (-0.6, 0.35, -1.9 + 0.3 * tap)
        up = ramp(t, moon, moon + 0.4)
        stand(jay, f, -1.05, -0.4, face=0.2, t=t, arms={-1: REST[-1], 1: mix(heart, (-0.1, -2.7, -0.05), up)}, nod=-0.2 * up)
        face_anim(jay, f, t, 0.0, wide=0.8, scared=0.3)
        know = ramp(t, moon + 0.5, moon + 1.0)
        stand(mum, f, 0.3, 0.9, face=-0.6, t=t, phase=1.0, arms={s: mix(REST[s], OPEN[s], know * 0.3) for s in (-1, 1)})
        face_anim(mum, f, t, 0.0, wide=know)
        stiff = min(t, froze)                                                # the Bell stops moving
        stand(fake, f, 1.65, 2.2, face=-0.5, t=stiff, phase=2.0)
        asleep(fake, f, stiff)
        pop(words, f, t, taps + 0.4, stop=moon - 0.1)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -9.6, 2.4), (0.0, -9.0, 2.2), u), (0.0, 0.2, 1.6))


# ---- 6: she knows her boy -------------------------------------------------------------------------------------------------
def hug(frames, env, cues):
    street()
    jay, mum, wren, theo = toy("JAY"), toy("MOM"), toy("WREN"), toy("THEO")
    pull, whisper, cheer = cues[0], cues[1], cues[2]
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        near = ramp(t, pull, pull + 0.8)
        reach = both(-1.2, 0.3, -0.3)
        arms = {s: mix(REST[s], reach[s], near) for s in (-1, 1)}
        stand(jay, f, mix(-0.8, -0.52, near), -0.1, face=0.8, t=t, arms=arms)
        face_anim(jay, f, t, 0.0, wide=0.3)
        stand(mum, f, mix(0.8, 0.52, near), -0.1, face=-0.8, t=t, phase=1.0, arms=arms, nod=0.15 * near)
        face_anim(mum, f, t, talk(t, whisper, cheer - 0.2))
        joy = ramp(t, cheer, cheer + 0.3)
        stand(wren, f, -1.6, 2.4, face=0.3, t=t, phase=2.0, hop=0.18 * abs(math.sin(6 * t)) * joy,
              arms={s: mix(REST[s], (-0.1, -s * 2.4, -0.3), joy) for s in (-1, 1)})
        face_anim(wren, f, t, talk(t, cheer, frames / FPS))
        stand(theo, f, 1.6, 2.4, face=-0.3, t=t, phase=3.0)
        face_anim(theo, f, t, 0.0)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -9.4, 2.5), (0.0, -8.6, 2.3), u), (0.0, 0.3, 1.35))


# ---- 7: the Bell runs to ring again ---------------------------------------------------------------------------------------
def rage(frames, env, cues):
    street(houses=False)
    tw = tower(0.0, 5.0)
    tower_door(0.0, 5.0)
    jay, mum, fake = toy("JAY"), toy("MOM"), toy("THEO")
    voices = [wisp(c) for c in (PINK, ORANGE, BLUE)]
    scream, run_, tenth = cues[0], cues[1], cues[2]
    words = headline("RING 10", 0.34, RED, (0.0, -1.4, 2.9))
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        clock_hands(tw, f)
        if t < run_:
            stand(fake, f, 0.0, 0.5, face=0.0, t=t, arms=both(-0.2, 2.2, -0.3), shake=0.02 * math.sin(45 * t))
        else:
            walk_in(fake, f, t, run_, max(tenth - run_, 1.0), (0.0, 0.5), (0.0, 3.9))
        asleep(fake, f, t, (0.9 + 0.3 * math.sin(17 * t)) * (1 - ramp(t, run_ - 0.2, run_)))
        loud = ramp(t, scream, scream + 0.3) * (1 - ramp(t, run_ - 0.2, run_ + 0.2))
        for i, voice in enumerate(voices):
            a = 4.0 * t + i * 2 * PI / 3
            wisp_at(voice, f, (0.8 * math.cos(a), 0.5 + 0.5 * math.sin(a), 1.8 + 0.25 * math.sin(a * 2)), loud)
        for c, x, phase in ((jay, -1.4, 0.0), (mum, 1.4, 1.0)):
            stand(c, f, x, -0.2, face=face_to(x, -0.2, 0.0, 3.0), t=t, phase=phase)
            face_anim(c, f, t, 0.0, wide=1.0, scared=0.9)
        pop(words, f, t, tenth)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -10.4, 3.2), (0.0, -9.8, 3.4), u), (0.0, 1.5, 2.2))


# ---- 8: goodnight, Mom ----------------------------------------------------------------------------------------------------
def sleepy(frames, env, cues):
    street()
    jay, mum = toy("JAY"), toy("MOM")
    tool = hammer()
    boom, say, shut, take = cues[0], cues[1], cues[2], cues[3]
    words = card([("GOODNIGHT, MOM", 0.19, RED)], (0.0, -1.0, 2.7), 2.35)
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        drowsy = ramp(t, shut, shut + 0.8)
        stand(mum, f, 1.0, 0.5, face=-0.2, t=t, phase=1.0, nod=0.2 * drowsy,
              arms={s: mix(REST[s], SLEEP[s], drowsy) for s in (-1, 1)})
        if t < shut + 0.4:
            face_anim(mum, f, t, 0.0, wide=0.4, scared=0.6)
        else:
            asleep(mum, f, t)
        got = ramp(t, take + 0.1, take + 0.6)
        stand(jay, f, -0.7, -0.4, face=0.0, t=t, phase=0.5, crouch=math.sin(PI * ramp(t, take, take + 0.8)),
              arms={-1: REST[-1], 1: mix(REST[1], (-1.4, 0.0, -0.2), got)}, look=0.6 * (1 - got) * ramp(t, say, say + 0.4))
        face_anim(jay, f, t, 0.0, wide=1.0, scared=1.0 - 0.5 * got)
        key(tool, f, loc=mix((-0.15, -1.1, 0.08), (-0.32, -0.95, 0.9), got), rot=(0, mix(1.57, 0.25, got), 0), scale=(1.3,) * 3)
        pop(words, f, t, say)
        u = ramp(t, 0.0, frames / FPS)
        q = quake(t, boom)
        aim(cam, f, mix((0.0, -9.2, 2.6), (-0.1, -8.4, 2.4), u), (q, 0.0, 1.45 + q))


# ---- 9: smash it or wait --------------------------------------------------------------------------------------------------
def end(frames, env, cues):
    street(houses=False)
    tw = tower(0.3, 5.0)
    tower_door(0.3, 5.0)
    jay, mum, theo = toy("JAY"), toy("MOM"), toy("THEO")
    tool = hammer()
    block, say, ask, follow, loop = cues[0], cues[1], cues[2], cues[3], cues[4]
    sign_a = card([("SMASH", 0.2, WHITE)], (-0.6, -1.7, 0.3), 0.85)
    sign_b = card([("WAIT", 0.22, YELLOW)], (0.6, -1.7, 0.3), 0.85)
    banners = [(headline(body, size, colour, (0.0, -2.0, z)), wait)
               for body, z, size, colour, wait in (("FOLLOW", 2.85, 0.36, YELLOW, 0.0), ("PART 9", 2.38, 0.3, WHITE, 0.2))]
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        clock_hands(tw, f)
        stand(jay, f, -1.05, -0.4, face=0.0, t=t, arms={-1: REST[-1], 1: (-1.4, 0.0, -0.2)},
              look=0.4 * math.sin(2.2 * t) * ramp(t, ask, ask + 0.4))
        face_anim(jay, f, t, 0.0, wide=1.0, scared=0.8)
        key(tool, f, loc=(-0.68, -0.95, 0.9), rot=(0, 0.25, 0), scale=(1.3,) * 3)
        wide_ = ramp(t, block, block + 0.4)
        stand(theo, f, 0.3, 1.7, face=-0.2, t=t, phase=2.0, arms={s: mix(REST[s], (-0.1, -s * 1.5, -0.1), wide_) for s in (-1, 1)})
        face_anim(theo, f, t, talk(t, say, ask - 0.2), wide=0.6, scared=0.7)
        stand(mum, f, 1.4, 0.3, face=-0.15, t=t, phase=1.0, arms=SLEEP, nod=0.2)
        asleep(mum, f, t)
        pop(sign_a, f, t, ask)
        pop(sign_b, f, t, ask + 0.3)
        for banner, wait in banners:
            pop(banner, f, t, follow + wait, stop=loop - 0.1)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -9.4, 2.3), (0.0, -8.8, 2.5), u), (0.0, 0.0, 1.6))


SHOTS = {"choice": choice, "write": write, "lie": lie, "test": test, "secret": secret, "hug": hug, "rage": rage, "sleepy": sleepy,
         "end": end}


run()
