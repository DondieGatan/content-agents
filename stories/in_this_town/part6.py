"""Runs inside Blender: the nine shots of part 6, "Nine rings".
blender -b --factory-startup --python part6.py -- job.json"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
for _file in ("world.py", "night.py"):
    _path = os.path.join(HERE, _file)
    exec(compile(open(_path, encoding="utf-8").read(), _path, "exec"))   # the cast, the places and run()

CAST.update({
    "THEO": dict(shirt=(200, 200, 230), pants=(50, 50, 70), hair=(60, 50, 40), style="cap", outfit="overall"),
})

CARRY = both(-1.4, -0.35, -0.1)      # both hands together in front, holding one jar
TWO = both(-1.4, 0.02, -0.1)         # a jar in each hand
UP = (-3.0, 0.0, 0.0)                # one arm straight up, the jar on top of that hand
BLUE, TEAL, PINK = (110, 170, 255), (70, 200, 210), (255, 120, 180)


def held(jar, f, x, y, face=0.0, reach=0.54, z=0.6):
    """Keep a jar in front of a toy that stands at (x, y) and looks towards face."""
    key(jar["root"], f, loc=(x + reach * math.sin(face), y - reach * math.cos(face), z))


def gone(jar, f, broken):
    key(jar["root"], f, scale=(0.001,) * 3 if broken else (1, 1, 1))


def quake(t, at):
    """The camera shake of one ring of the bell."""
    return 0.035 * math.sin(50 * t) * ramp(t, at, at + 0.1) * (1 - ramp(t, at + 0.5, at + 0.9))


def slumped(c, f, t, x, y, face, up, nod=0.0, arms=None, phase=0.0):
    """A toy sitting on the floor with its legs out in front (up = 0), getting to its feet (up = 1)."""
    stand(c, f, x, y, face=face, t=t, nod=nod, arms=arms, phase=phase)
    key(c["body"], f, loc=(0, 0, mix(0.17, 0.625, up)))
    for hip, knee, side in c["legs"]:
        key(hip, f, rot=(-1.52 * (1 - up), 0, side * 0.04))
        key(knee, f, rot=(0.6 * math.sin(PI * up), 0, 0))


# ---- 1: ring five---------------------------------------------------------------------------------------------------------
def ring(frames, env, cues):
    jars = vault()
    jay = toy("JAY")
    bell, five = cues[2], cues[3]
    title = card([("PART 6", 0.3, YELLOW), ("NINE RINGS", 0.22, GREY)], (0.0, -2.0, 2.6), 1.8)
    count = headline("RING 5", 0.34, RED, (0.0, -1.4, 2.6))
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        stand(jay, f, 0.0, -0.6, face=0.0, t=t, arms=TWO, look=0.35 * math.sin(2.4 * t), shake=0.006 * math.sin(38 * t))
        face_anim(jay, f, t, 0.0, wide=1.0, scared=0.9)
        key(jars["jay"]["root"], f, loc=(-0.43, -1.12, 0.66))
        key(jars["theo"]["root"], f, loc=(0.43, -1.12, 0.66))
        pop(title, f, t, 0.1, stop=cues[1] - 0.1)
        pop(count, f, t, five)
        u = ramp(t, 0.0, frames / FPS)
        q = quake(t, bell) + quake(t, five)
        aim(cam, f, mix((0.0, -8.6, 2.3), (0.0, -7.6, 2.3), u), (q, 0.0, 1.6 + q))


# ---- 2: Theo's jar breaks -------------------------------------------------------------------------------------------------
def smash(frames, env, cues):
    jars = vault()
    jay = toy("JAY")
    mine, theirs = jars["jay"], jars["theo"]
    think, throw = cues[1], cues[2] + 0.5
    hit = throw + 0.35
    glass = shards((0.85, -1.1, 0.0))
    free = wisp(BLUE)
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        up = ramp(t, 0.2, 0.9) * (1 - ramp(t, think, think + 0.5))
        swing = ramp(t, throw, throw + 0.25)
        arms = {-1: mix(TWO[-1], UP, up), 1: mix(TWO[1], (-0.5, -0.1, -0.1), swing)}
        stand(jay, f, -0.1, -0.5, face=0.0, t=t, arms=arms)
        face_anim(jay, f, t, 0.0, wide=1.0, scared=0.8)
        key(mine["root"], f, loc=mix((-0.53, -1.02, 0.66), (-0.53, -0.56, 1.47), up))
        fall = ramp(t, throw, hit)
        key(theirs["root"], f, loc=mix((0.33, -1.02, 0.66), (0.85, -1.1, 0.0), fall))
        gone(theirs, f, t >= hit)
        shatter(glass, f, t, hit)
        rise = ramp(t, hit, hit + 0.8)
        wisp_at(free, f, mix((0.85, -1.1, 0.2), (0.85, -0.9, 1.9), rise), ramp(t, hit, hit + 0.15))
        u = ramp(t, 0.0, frames / FPS)
        q = quake(t, hit)
        aim(cam, f, mix((0.0, -8.4, 2.4), (0.1, -7.4, 2.2), u), (q, -0.4, 1.3 + q))


# ---- 3: the real Theo wakes -----------------------------------------------------------------------------------------------
def wake(frames, env, cues):
    jars = vault()
    gone_jar = jars["theo"]
    jay, theo = toy("JAY"), toy("THEO")
    mine = jars["jay"]
    fly, there, opened = cues[1], cues[2], cues[3]
    free = wisp(BLUE)
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        gone(gone_jar, f, True)
        turn = ramp(t, fly, fly + 0.8)
        face = face_to(-0.75, -0.6, 0.8, 0.4) * 0.7 * turn
        stand(jay, f, -0.75, -0.6, face=face, t=t, arms=CARRY)
        face_anim(jay, f, t, 0.0, wide=1.0, scared=0.6)
        held(mine, f, -0.75, -0.6, face)
        slumped(theo, f, t, 0.8, 0.3, -0.3, 0.0, nod=mix(0.2, -0.25, ramp(t, opened, opened + 0.3)), phase=1.0)
        if t < opened:
            asleep(theo, f, t)
        else:
            face_anim(theo, f, t, 0.0, wide=1.0, scared=0.4)
        go = ramp(t, fly, there + 0.4)
        spot = mix((-0.1, -1.0, 1.9), (0.8, 0.1, 1.2), go)
        wisp_at(free, f, (spot[0], spot[1], spot[2] + 0.35 * math.sin(PI * go)), 1 - ramp(t, there + 0.4, there + 0.7))
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -8.4, 2.1), (0.2, -7.2, 1.7), u), (0.1, 0.0, 1.05))


# ---- 4: what the fake boy is ----------------------------------------------------------------------------------------------
def truth(frames, env, cues):
    jars = vault()
    jay, theo, fake = toy("JAY"), toy("THEO"), toy("THEO")
    mine = jars["jay"]
    said, six = cues[1], cues[3]
    count = card([("RING 6", 0.34, RED)], (0.0, -1.0, 2.85), 1.7)
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        gone(jars["theo"], f, True)
        stand(jay, f, -1.2, -0.5, face=0.3, t=t, arms=CARRY)
        face_anim(jay, f, t, 0.0, wide=0.9, scared=0.7)
        held(mine, f, -1.2, -0.5, 0.3)
        slumped(theo, f, t, 1.2, -0.4, -0.3, ramp(t, 0.0, 1.0), phase=1.0,
                arms={-1: mix(REST[-1], (-1.45, 0.1, -0.2), ramp(t, said, said + 0.3)), 1: REST[1]})
        face_anim(theo, f, t, talk(t, said, six - 0.2), wide=0.6, scared=0.5)
        stand(fake, f, 0.0, 1.5, face=0.0, t=t, phase=2.0)
        asleep(fake, f, t)
        pop(count, f, t, six)
        u = ramp(t, 0.0, frames / FPS)
        q = quake(t, six)
        aim(cam, f, mix((0.0, -10.4, 2.9), (0.0, -9.8, 2.7), u), (q, 0.2, 1.4 + q))


# ---- 5: it speaks like Mom ------------------------------------------------------------------------------------------------
def mimic(frames, env, cues):
    jars = vault()
    jay, fake = toy("JAY"), toy("THEO")
    mine = jars["jay"]
    stop, mouth, voice, ask = cues[0], cues[1], cues[2], cues[3]
    words = card([("MOM'S VOICE", 0.2, RED)], (0.0, -1.2, 2.55), 1.8)
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        gone(jars["theo"], f, True)
        face = face_to(0.75, -0.6, -0.65, 0.3) * 0.55
        stand(jay, f, 0.75, -0.6, face=face, t=t, arms=CARRY, shake=0.006 * math.sin(40 * t) * ramp(t, voice, voice + 0.3))
        face_anim(jay, f, t, 0.0, wide=1.0, scared=1.0)
        held(mine, f, 0.75, -0.6, face)
        reach = ramp(t, ask, ask + 0.5)
        stand(fake, f, -0.65, 0.3, face=face_to(-0.65, 0.3, 0.75, -0.6) * 0.5, t=t, phase=1.0,
              arms={s: mix(REST[s], SLEEP[s], reach) for s in (-1, 1)})
        gape = 0.9 * ramp(t, mouth, mouth + 0.4) if t < voice else talk(t, voice, frames / FPS - 0.3) * 1.6
        asleep(fake, f, t, gape)
        pop(words, f, t, voice)
        u = ramp(t, stop, frames / FPS)
        aim(cam, f, mix((0.0, -8.4, 2.3), (-0.2, -7.0, 2.0), u), (0.0, 0.0, 1.5))


# ---- 6: Theo blocks it, I grab Wren's jar ---------------------------------------------------------------------------------
def block(frames, env, cues):
    jars = vault()
    jay, theo, fake = toy("JAY"), toy("THEO"), toy("THEO")
    mine, hers = jars["jay"], jars["wren"]
    jump, shout, grab = cues[0], cues[1], cues[2]
    count = headline("RING 7", 0.34, RED, (0.0, -1.2, 2.8))
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        gone(jars["theo"], f, True)
        key(mine["root"], f, loc=(0.65, -1.2, 0.0))                             # set down on the floor
        stand(fake, f, -1.25, 0.3, face=0.25, t=t, phase=2.0, arms=SLEEP)
        asleep(fake, f, t)
        go = ramp(t, jump, jump + 0.6)                                           # Theo jumps in between it and Jay
        stand(theo, f, 0.0, mix(-1.1, -0.1, go), face=-0.8 * go, t=t, phase=1.0, hop=0.25 * math.sin(PI * go),
              arms={s: mix(REST[s], (-1.4, 0.0, -0.1), go) for s in (-1, 1)})
        face_anim(theo, f, t, talk(t, shout, grab - 0.2), wide=0.8, scared=0.6)
        turn = ramp(t, shout + 0.3, shout + 1.0)
        take = ramp(t, grab, grab + 0.5)
        face = PI * turn * (1 - take)
        stand(jay, f, 1.25, -0.4, face=face, t=t, arms={s: mix(REST[s], CARRY[s], take) for s in (-1, 1)})
        face_anim(jay, f, t, 0.0, wide=1.0, scared=0.8)
        key(hers["root"], f, loc=mix((0.7, 2.7, 2.3), (1.25, -0.94, 0.6), take))
        pop(count, f, t, grab + 0.4)
        u = ramp(t, 0.0, frames / FPS)
        q = quake(t, grab + 0.4)
        aim(cam, f, mix((0.0, -10.4, 2.7), (0.0, -9.8, 2.5), u), (q, 0.1, 1.4 + q))


# ---- 7: Wren's voice goes free --------------------------------------------------------------------------------------------
def free_wren(frames, env, cues):
    jars = vault()
    jay, theo = toy("JAY"), toy("THEO")
    mine, hers = jars["jay"], jars["wren"]
    throw, up, awake = cues[0] + 0.4, cues[1], cues[3]
    hit = throw + 0.35
    glass = shards((0.0, -1.1, 0.0))
    free = wisp(TEAL)
    words = card([("SHE'S AWAKE", 0.2, GREEN)], (0.0, -1.2, 2.7), 1.8)
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        gone(jars["theo"], f, True)
        key(mine["root"], f, loc=(1.2, -1.0, 0.0))
        swing = ramp(t, throw, throw + 0.25)
        stand(jay, f, 0.65, -0.4, face=-0.3, t=t, nod=-0.25 * ramp(t, up, up + 0.5),
              arms={s: mix(CARRY[s], (-0.5, -s * 0.1, -0.1), swing) for s in (-1, 1)})
        face_anim(jay, f, t, 0.0, wide=1.0, scared=0.5)
        stand(theo, f, -0.85, 0.3, face=0.35, t=t, phase=1.0, nod=-0.25 * ramp(t, up, up + 0.5))
        face_anim(theo, f, t, 0.0, wide=0.6, scared=0.3)
        fall = ramp(t, throw, hit)
        key(hers["root"], f, loc=mix((0.49, -0.92, 0.6), (0.0, -1.1, 0.0), fall))
        gone(hers, f, t >= hit)
        shatter(glass, f, t, hit)
        rise = ramp(t, up, up + 3.0)
        low = mix((0.0, -1.1, 0.25), (0.0, -0.6, 1.9), ramp(t, hit, hit + 0.6))
        wisp_at(free, f, mix(low, (0.0, 0.6, 3.4), rise), ramp(t, hit, hit + 0.15) * (1 - ramp(t, up + 2.8, up + 3.0)))
        pop(words, f, t, awake)
        u = ramp(t, 0.0, frames / FPS)
        q = quake(t, hit)
        aim(cam, f, mix((0.0, -8.2, 2.3), (0.0, -7.6, 2.2), u), (q, -0.2, 1.5 + q))


# ---- 8: ring eight --------------------------------------------------------------------------------------------------------
def eight(frames, env, cues):
    jars = vault()
    jay = toy("JAY")
    mine = jars["jay"]
    bell, lift, steps = cues[0], cues[1], cues[2]
    count = headline("RING 8", 0.34, RED, (0.0, -1.2, 2.6))
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        gone(jars["theo"], f, True)
        gone(jars["wren"], f, True)
        up = ramp(t, lift, lift + 0.6)
        stand(jay, f, 0.0, -0.4, face=0.0, t=t, look=0.7 * ramp(t, steps, steps + 0.3),
              arms={-1: mix(CARRY[-1], REST[-1], up), 1: mix(CARRY[1], UP, up)})
        face_anim(jay, f, t, 0.0, wide=1.0, scared=1.0)
        key(mine["root"], f, loc=mix((0.0, -0.94, 0.6), (0.43, -0.46, 1.47), up))
        pop(count, f, t, bell)
        u = ramp(t, 0.0, frames / FPS)
        stomp = sum(quake(t, steps + 0.3 * i) for i in range(3))
        q = quake(t, bell) + 0.6 * stomp
        aim(cam, f, mix((0.0, -8.0, 2.0), (0.0, -6.8, 1.8), u), (q, -0.3, 1.6 + q))


# ---- 9: mine or Mom's -----------------------------------------------------------------------------------------------------
def end(frames, env, cues):
    jars = vault()
    jay, wren = toy("JAY"), toy("WREN")
    mine = jars["jay"]
    moms = voice_jar((2.2, -0.8, 0.6), "MOM", PINK)
    ask, follow, loop = cues[3], cues[4], cues[5]
    sign_a = card([("MINE", 0.24, YELLOW)], (-0.6, -1.7, 0.3), 0.85)
    sign_b = card([("MOM", 0.24, WHITE)], (0.6, -1.7, 0.3), 0.85)
    banners = [(headline(body, size, colour, (0.0, -2.0, z)), wait)
               for body, z, size, colour, wait in (("FOLLOW", 2.85, 0.36, YELLOW, 0.0), ("PART 7", 2.38, 0.3, WHITE, 0.2))]
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        gone(jars["theo"], f, True)
        gone(jars["wren"], f, True)
        stand(jay, f, -0.65, -0.5, face=0.15, t=t, arms=CARRY, look=0.4 * ramp(t, 0.3, 0.9) * (1 - ramp(t, ask, ask + 0.4)),
              shake=0.006 * math.sin(38 * t))
        face_anim(jay, f, t, 0.0, wide=1.0, scared=1.0)
        held(mine, f, -0.65, -0.5, 0.15)
        come = ramp(t, 0.0, 1.3)
        x = mix(2.2, 0.65, come)
        stand(wren, f, x, -0.5, face=-0.15, t=t, phase=1.0, arms=CARRY, step=1.0 - ramp(t, 1.0, 1.3))
        face_anim(wren, f, t, 0.0, wide=0.9, scared=0.8)
        held(moms, f, x, -0.5, -0.15)
        pop(sign_a, f, t, ask)
        pop(sign_b, f, t, ask + 0.3)
        for banner, wait in banners:
            pop(banner, f, t, follow + wait, stop=loop - 0.1)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -8.8, 2.1), (0.0, -8.0, 2.4), u), (0.0, 0.0, 1.6))


SHOTS = {"ring": ring, "smash": smash, "wake": wake, "truth": truth, "mimic": mimic, "block": block, "free": free_wren,
         "eight": eight, "end": end}


run()
