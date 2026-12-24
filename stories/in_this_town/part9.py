"""Runs inside Blender: the eight shots of part 9, "Thirteen".
blender -b --factory-startup --python part9.py -- job.json"""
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
ORANGE = (240, 132, 48)
HAMMER_UP = (-1.4, 0.0, -0.2)


def quake(t, at):
    """The camera shake of one hit."""
    return 0.04 * math.sin(50 * t) * ramp(t, at, at + 0.1) * (1 - ramp(t, at + 0.5, at + 0.9))


# ---- 1: the hook ----------------------------------------------------------------------------------------------------------
def hook(frames, env, cues):
    street()
    jay, mum = toy("JAY"), toy("MOM")
    tool = hammer()
    lift = cues[2]
    title = card([("PART 9", 0.3, YELLOW), ("THIRTEEN", 0.24, GREY)], (0.0, -2.0, 2.6), 1.8)
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        up = ramp(t, lift, lift + 0.5)
        stand(jay, f, -0.9, -0.4, face=0.0, t=t, arms={-1: REST[-1], 1: mix(REST[1], HAMMER_UP, up)},
              shake=0.005 * math.sin(40 * t) * up)
        face_anim(jay, f, t, 0.0, wide=1.0, scared=0.8)
        key(tool, f, loc=mix((-0.25, -1.1, 0.08), (-0.58, -0.95, 0.9), up), rot=(0, mix(1.57, 0.25, up), 0), scale=(1.3,) * 3)
        stand(mum, f, 1.4, 1.5, face=-0.3, t=t, phase=1.0, arms=SLEEP, nod=0.2)
        asleep(mum, f, t)
        pop(title, f, t, 0.1, stop=cues[1] - 0.1)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -9.6, 2.6), (-0.1, -8.6, 2.5), u), (0.0, 0.2, 1.45))


# ---- 2: the open door -----------------------------------------------------------------------------------------------------
def door(frames, env, cues):
    street(houses=False)
    tw = tower(0.0, 5.0)
    tower_door(0.0, 5.0)
    jay, fake = toy("JAY"), toy("THEO")
    tool = hammer()
    say, near = cues[2], cues[3]
    words = card([("TAKE IT", 0.24, RED)], (0.0, -1.0, 2.7), 1.9)
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        step = ramp(t, near, near + 0.8)
        stand(jay, f, -0.9, mix(-1.0, 0.2, step), face=face_to(-0.9, 0.0, 0.0, 3.4), t=t, arms={-1: REST[-1], 1: HAMMER_UP})
        face_anim(jay, f, t, 0.0, wide=1.0, scared=0.9)
        key(tool, f, loc=(-1.33, mix(-1.0, 0.2, step) - 0.55, 0.9), rot=(0, 0.25, 0), scale=(1.3,) * 3)
        clock_hands(tw, f)
        stand(fake, f, 0.3, 3.4, face=face_to(0.3, 3.4, -1.4, 0.0), t=t, phase=2.0,
              arms={-1: REST[-1], 1: mix(REST[1], (-1.45, 0.3, -0.1), ramp(t, say, say + 0.4))})
        asleep(fake, f, t, talk(t, say, near - 0.1) * 1.6)
        pop(words, f, t, say)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -9.6, 3.0), (0.0, -8.8, 2.9), u), (0.0, 1.4, 1.5))


# ---- 3: the swing ---------------------------------------------------------------------------------------------------------
def swing(frames, env, cues):
    street(houses=False)
    tw = tower(0.0, 5.0)
    tower_door(0.0, 5.0)
    jay, fake = toy("JAY"), toy("THEO")
    tool = hammer()
    bits = shards((0.0, 2.2, 0.05))
    hit, crack, fly = cues[0], cues[1], cues[2]
    words = headline("CRACK", 0.34, RED, (0.0, -1.4, 2.9))
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        down = ramp(t, hit, hit + 0.25)
        stand(jay, f, -0.7, 0.6, face=face_to(-0.7, 0.6, 0.0, 3.0), t=t, lean=0.25 * down,
              arms={-1: REST[-1], 1: mix(HAMMER_UP, (-0.6, 0.0, -0.2), down)})
        face_anim(jay, f, t, 0.0, wide=1.0, scared=0.6)
        key(tool, f, loc=mix((-1.13, 0.05, 0.9), (-0.6, 0.6, 0.5), down), rot=(0, mix(0.25, 1.2, down), 0), scale=(1.3,) * 3)
        clock_hands(tw, f)
        back = ramp(t, crack, crack + 0.6)
        stand(fake, f, 0.0, mix(2.6, 3.3, back), face=face_to(0.0, 3.0, -1.0, 0.6), t=t, phase=2.0, lean=-0.3 * back,
              shake=0.02 * math.sin(45 * t) * back)
        asleep(fake, f, t, 0.8 * back)
        shatter(bits, f, t, fly)
        pop(words, f, t, crack)
        q = quake(t, hit + 0.2)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -9.0, 2.6), (0.0, -8.4, 2.5), u), (q, 0.8, 1.4 + q))


# ---- 4: the voice comes home ----------------------------------------------------------------------------------------------
def voice(frames, env, cues):
    street()
    jay = toy("JAY")
    glow = wisp(ORANGE)
    fly, slide, say, mine = cues[0], cues[1], cues[2], cues[3]
    words = card([("MY VOICE", 0.24, YELLOW)], (0.0, -1.0, 2.6), 1.8)
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        come = ramp(t, fly, slide)
        into = ramp(t, slide, slide + 0.6)
        a = 6.0 * t
        far = (1.6 + 0.3 * math.cos(a), 2.4, 2.0 + 0.3 * math.sin(a))
        near = (0.0, -0.3, 1.1)
        pos = mix(far, near, max(come, into)) if t >= fly else far
        wisp_at(glow, f, pos, ramp(t, fly - 0.1, fly) * (1 - into))
        stand(jay, f, 0.0, 0.5, face=0.0, t=t, arms={-1: REST[-1], 1: REST[1]}, nod=-0.2 * into)
        face_anim(jay, f, t, talk(t, say, mine + 1.5), wide=0.8 + 0.2 * into, scared=0.7 * (1 - into))
        pop(words, f, t, say, stop=mine + 1.0)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -8.0, 2.2), (0.0, -6.6, 1.9), u), (0.0, 0.5, 1.45))


# ---- 5: Mom wakes ---------------------------------------------------------------------------------------------------------
def wake(frames, env, cues):
    street()
    jay, mum, wren, theo = toy("JAY"), toy("MOM"), toy("WREN"), toy("THEO")
    eyes, hold, run_ = cues[0], cues[1], cues[2]
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        up = ramp(t, eyes, eyes + 0.5)
        near = ramp(t, hold, hold + 0.8)
        reach = both(-1.2, 0.3, -0.3)
        stand(mum, f, mix(0.9, 0.52, near), -0.1, face=-0.8, t=t, phase=1.0, nod=0.2 * (1 - up) + 0.15 * near,
              arms={s: mix(mix(SLEEP[s], REST[s], up), reach[s], near) for s in (-1, 1)})
        if t < eyes:
            asleep(mum, f, t)
        else:
            face_anim(mum, f, t, 0.0, wide=1.0)
        stand(jay, f, mix(-0.8, -0.52, near), -0.1, face=0.8, t=t, arms={s: mix(REST[s], reach[s], near) for s in (-1, 1)})
        face_anim(jay, f, t, 0.0, wide=0.4)
        come = ramp(t, run_, run_ + 1.0)
        hop = 0.12 * abs(math.sin(8 * t)) * come * (1 - come)
        stand(wren, f, mix(-3.6, -1.7, come), 2.4, face=0.3, t=t, phase=2.0, hop=hop, step=come * (1 - come) * 4)
        face_anim(wren, f, t, 0.0)
        stand(theo, f, mix(3.6, 1.7, come), 2.4, face=-0.3, t=t, phase=3.0, hop=hop, step=come * (1 - come) * 4)
        face_anim(theo, f, t, 0.0)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -9.4, 2.5), (0.0, -8.6, 2.3), u), (0.0, 0.3, 1.35))


# ---- 6: the Bell falls to pieces ------------------------------------------------------------------------------------------
def pieces(frames, env, cues):
    street(houses=False)
    tw = tower(0.0, 5.0)
    tower_door(0.0, 5.0)
    jay, fake = toy("JAY"), toy("THEO")
    bits = shards((0.0, 1.4, 0.05))
    voices = [wisp(c) for c in ((255, 120, 180), ORANGE, (150, 190, 255))]
    fall, laugh, thank, big = cues[0], cues[1], cues[2], cues[3]
    words = card([("NOW I CAN BE BIG", 0.17, RED)], (0.0, -0.8, 2.8), 2.2)
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        down = ramp(t, fall, fall + 0.7)
        stand(fake, f, 0.0, 1.4, face=0.0, t=t, phase=2.0, crouch=down, lean=0.4 * down,
              shake=0.02 * math.sin(45 * t) * (1 - down))
        asleep(fake, f, t, (0.9 + 0.3 * math.sin(17 * t)) * ramp(t, laugh, laugh + 0.2))
        shatter(bits, f, t, fall + 0.4)
        loud = ramp(t, laugh, laugh + 0.3)
        for i, w in enumerate(voices):
            a = 4.0 * t + i * 2 * PI / 3
            wisp_at(w, f, (0.8 * math.cos(a), 1.4 + 0.5 * math.sin(a), 1.8 + 0.25 * math.sin(2 * a)), loud)
        clock_hands(tw, f)
        stand(jay, f, -0.9, -0.6, face=face_to(-0.9, -0.6, 0.0, 1.4), t=t)
        face_anim(jay, f, t, 0.0, wide=1.0, scared=0.8)
        pop(words, f, t, big)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -9.8, 3.0), (0.0, -9.0, 3.2), u), (0.0, 1.2, 1.6))


# ---- 7: thirteen ----------------------------------------------------------------------------------------------------------
def thirteen(frames, env, cues):
    street(houses=False)
    tw = tower(0.0, 5.0)
    tower_door(0.0, 5.0)
    cast = [(toy("JAY"), -1.5, -0.9, 0.0), (toy("MOM"), -0.55, 0.2, 1.0), (toy("WREN"), 0.55, 0.2, 2.0),
            (toy("THEO"), 1.5, -0.9, 3.0)]
    strike, windows, stand_up, stare = cues[0], cues[1], cues[2], cues[3]
    words = headline("13", 0.6, RED, (0.0, -1.4, 2.9))
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        clock_hands(tw, f)
        for c, x, y, phase in cast:
            stand(c, f, x, y, face=face_to(x, y, 0.0, 3.0), t=t, phase=phase, shake=0.006 * math.sin(40 * t))
            face_anim(c, f, t, 0.0, wide=1.0, scared=1.0)
        pop(words, f, t, strike)
        q = quake(t, strike)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -11.0, 3.4), (0.0, -10.4, 3.5), u), (q, 1.5, 1.9 + q))


# ---- 8: run or hide -------------------------------------------------------------------------------------------------------
def end(frames, env, cues):
    street(houses=False)
    tw = tower(0.3, 5.0)
    tower_door(0.3, 5.0)
    jay, mum, theo, wren = toy("JAY"), toy("MOM"), toy("THEO"), toy("WREN")
    move, whisper, ask, follow, loop = cues[0], cues[1], cues[2], cues[3], cues[4]
    sign_a = card([("RUN", 0.22, WHITE)], (-0.6, -1.7, 0.3), 0.85)
    sign_b = card([("HIDE", 0.22, YELLOW)], (0.6, -1.7, 0.3), 0.85)
    banners = [(headline(body, size, colour, (0.0, -2.0, z)), wait)
               for body, z, size, colour, wait in (("FOLLOW", 2.85, 0.36, YELLOW, 0.0), ("PART 10", 2.38, 0.3, WHITE, 0.2))]
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        clock_hands(tw, f)
        for c, x, y, phase in ((jay, -1.4, -0.8, 0.0), (mum, -0.5, 0.2, 1.0), (theo, 0.6, 0.2, 2.0), (wren, 1.5, -0.8, 3.0)):
            stand(c, f, x, y, face=face_to(x, y, 0.3, 3.0), t=t, phase=phase,
                  shake=0.006 * math.sin(40 * t) * ramp(t, move, move + 0.3))
            face_anim(c, f, t, 0.0, wide=1.0, scared=1.0)
        pop(sign_a, f, t, ask)
        pop(sign_b, f, t, ask + 0.3)
        for banner, wait in banners:
            pop(banner, f, t, follow + wait, stop=loop - 0.1)
        q = quake(t, whisper) * 0.5
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -10.6, 2.6), (0.0, -10.0, 2.7), u), (q, 0.0, 1.4 + q))


SHOTS = {"hook": hook, "door": door, "swing": swing, "voice": voice, "wake": wake, "pieces": pieces, "thirteen": thirteen,
         "end": end}


run()
