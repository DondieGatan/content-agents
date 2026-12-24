"""Runs inside Blender: the nine shots of part 7, "My voice".
blender -b --factory-startup --python part7.py -- job.json"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
for _file in ("world.py", "night.py"):
    _path = os.path.join(HERE, _file)
    exec(compile(open(_path, encoding="utf-8").read(), _path, "exec"))   # the cast, the places and run()

CAST.update({
    "THEO": dict(shirt=(200, 200, 230), pants=(50, 50, 70), hair=(60, 50, 40), style="cap", outfit="overall"),
    "MOM": dict(shirt=(190, 100, 150), pants=(70, 70, 110), hair=(120, 70, 40), style="long", outfit="stripe", bow=(250, 230, 120)),
})

CARRY = both(-1.4, -0.35, -0.1)      # both hands together in front, holding one jar
TWO = both(-1.4, 0.02, -0.1)         # something in each hand
COVER = both(-1.35, -0.05, -1.8)     # hands to the face
OPEN = both(-1.3, 0.7, -0.2)         # arms open for a hug
PINK, ORANGE = (255, 120, 180), (240, 132, 48)


def held(jar, f, x, y, face=0.0, reach=0.54, z=0.6):
    """Keep a jar in front of a toy that stands at (x, y) and looks towards face."""
    key(jar["root"], f, loc=(x + reach * math.sin(face), y - reach * math.cos(face), z))


def gone(jar, f, hidden):
    key(jar["root"], f, scale=(0.001,) * 3 if hidden else (1, 1, 1))


def quake(t, at):
    """The camera shake of one ring of the bell."""
    return 0.035 * math.sin(50 * t) * ramp(t, at, at + 0.1) * (1 - ramp(t, at + 0.5, at + 0.9))


def room(f_count):
    """The room of jars after part 6: Theo's and Wren's jars are already broken."""
    jars = vault()
    for f in (1, f_count):
        gone(jars["theo"], f, True)
        gone(jars["wren"], f, True)
    return jars


# ---- 1: two jars, one ring left -------------------------------------------------------------------------------------------
def choice(frames, env, cues):
    jars = room(frames)
    jay, wren, theo = toy("JAY"), toy("WREN"), toy("THEO")
    moms = voice_jar((0.43, -1.12, 0.66), "MOM", PINK)
    nine = cues[2]
    title = card([("PART 7", 0.3, YELLOW), ("MY VOICE", 0.22, GREY)], (0.0, -2.0, 2.6), 1.8)
    count = headline("ONE RING LEFT", 0.2, RED, (0.0, -1.4, 2.6))
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        stand(jay, f, 0.0, -0.6, face=0.0, t=t, arms=TWO, look=0.35 * math.sin(2.4 * t), shake=0.006 * math.sin(38 * t))
        face_anim(jay, f, t, 0.0, wide=1.0, scared=0.9)
        stand(wren, f, 1.2, 0.7, face=-0.4, t=t, phase=1.0)
        face_anim(wren, f, t, 0.0, wide=0.9, scared=0.8)
        stand(theo, f, -1.2, 0.7, face=0.4, t=t, phase=2.0)
        face_anim(theo, f, t, 0.0, wide=0.7, scared=0.6)
        key(jars["jay"]["root"], f, loc=(-0.43, -1.12, 0.66))
        key(moms["root"], f, loc=(0.43, -1.12, 0.66))
        pop(title, f, t, 0.1, stop=cues[1] - 0.1)
        pop(count, f, t, nine)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -9.2, 2.4), (0.0, -8.2, 2.3), u), (0.0, 0.0, 1.55))


# ---- 2: Mom's jar breaks --------------------------------------------------------------------------------------------------
def smash(frames, env, cues):
    jars = room(frames)
    jay = toy("JAY")
    mine = jars["jay"]
    moms = voice_jar((0.33, -1.02, 0.66), "MOM", PINK)
    throw, out, up = cues[1] + 0.3, cues[2], cues[3]
    hit = throw + 0.35
    glass = shards((0.85, -1.1, 0.0))
    free = wisp(PINK)
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        swing = ramp(t, throw, throw + 0.25)
        arms = {-1: TWO[-1], 1: mix(TWO[1], (-0.5, -0.1, -0.1), swing)}
        stand(jay, f, -0.1, -0.5, face=0.0, t=t, arms=arms, nod=-0.25 * ramp(t, up, up + 0.4))
        face_anim(jay, f, t, 0.0, wide=1.0, scared=0.8)
        key(mine["root"], f, loc=(-0.53, -1.02, 0.66))
        fall = ramp(t, throw, hit)
        key(moms["root"], f, loc=mix((0.33, -1.02, 0.66), (0.85, -1.1, 0.0), fall))
        gone(moms, f, t >= hit)
        shatter(glass, f, t, hit)
        low = mix((0.85, -1.1, 0.2), (0.85, -0.9, 1.7), ramp(t, hit, max(hit + 0.6, out + 0.6)))
        wisp_at(free, f, mix(low, (0.5, 0.8, 3.8), ramp(t, up, up + 1.4)), ramp(t, hit, hit + 0.15))
        u = ramp(t, 0.0, frames / FPS)
        q = quake(t, hit)
        aim(cam, f, mix((0.0, -8.8, 2.4), (0.1, -8.0, 2.3), u), (q, -0.4, 1.45 + q))


# ---- 3: ring nine locks my jar --------------------------------------------------------------------------------------------
def nine(frames, env, cues):
    jars = room(frames)
    jay = toy("JAY")
    mine = jars["jay"]
    locked = black_jar((0.0, -1.04, 0.6), "JAY")
    bell, click, inside_ = cues[0], cues[1] + 0.5, cues[3]
    count = headline("RING 9", 0.36, RED, (0.0, -1.4, 2.6))
    words = card([("LOCKED", 0.3, RED)], (0.0, -1.4, 2.6), 1.6)
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        stand(jay, f, 0.0, -0.5, face=0.0, t=t, arms=CARRY, nod=0.22 * ramp(t, click, click + 0.3))
        face_anim(jay, f, t, 0.0, wide=1.0, scared=1.0)
        held(mine, f, 0.0, -0.5)
        held(locked, f, 0.0, -0.5)
        gone(mine, f, t >= click)
        gone(locked, f, t < click)
        pop(count, f, t, bell, stop=inside_ - 0.2)
        pop(words, f, t, inside_)
        u = ramp(t, 0.0, frames / FPS)
        q = quake(t, bell) + 0.6 * quake(t, click)
        aim(cam, f, mix((0.0, -8.6, 2.2), (0.0, -6.8, 1.8), u), (q, -0.4, 1.45 + q))


# ---- 4: no voice ----------------------------------------------------------------------------------------------------------
def silent(frames, env, cues):
    room(frames)["jay"]["root"].scale = (0.001,) * 3
    jay, wren, theo = toy("JAY"), toy("WREN"), toy("THEO")
    locked = black_jar((0.0, -1.3, 0.0), "JAY")
    shout, nothing, cry, away = cues[0], cues[1], cues[2], cues[3]
    words = card([(". . .", 0.34, WHITE)], (0.0, -1.0, 2.6), 1.2)
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        stand(jay, f, 0.0, -0.4, face=0.0, t=t, lean=0.2 * ramp(t, shout, shout + 0.3), arms=both(-0.35, 0.05, -0.5),
              shake=0.01 * math.sin(40 * t) * ramp(t, shout, shout + 0.2) * (1 - ramp(t, cry, cry + 0.3)))
        face_anim(jay, f, t, 0.95 * ramp(t, shout, shout + 0.25) * (1 - ramp(t, cry, cry + 0.3)), wide=1.0, scared=1.0)
        sad = ramp(t, cry, cry + 0.5)
        stand(wren, f, 1.3, 0.6, face=-0.4, t=t, phase=1.0, nod=0.3 * sad, arms={s: mix(REST[s], COVER[s], sad) for s in (-1, 1)})
        face_anim(wren, f, t, 0.0, scared=0.9)
        stand(theo, f, -1.3, 0.6, face=0.4, t=t, phase=2.0, look=-0.9 * ramp(t, away, away + 0.5), nod=0.2 * ramp(t, away, away + 0.5))
        face_anim(theo, f, t, 0.0, scared=0.6)
        key(locked["root"], f, loc=(0.0, -1.3, 0.0))
        pop(words, f, t, nothing)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -8.8, 2.3), (0.0, -8.2, 2.1), u), (0.0, 0.0, 1.35))


# ---- 5: the Bell takes my voice -------------------------------------------------------------------------------------------
def steal(frames, env, cues):
    room(frames)["jay"]["root"].scale = (0.001,) * 3
    jay, fake = toy("JAY"), toy("THEO")
    locked = black_jar((0.3, -0.8, 0.6), "JAY")
    touch, say, mine_ = cues[0], cues[1], cues[2]
    voice = wisp(ORANGE)
    words = card([("MY VOICE", 0.24, RED)], (0.0, -1.2, 2.6), 1.8)
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        face = face_to(0.75, -0.5, -0.65, 0.1) * 0.55
        stand(jay, f, 0.75, -0.5, face=face, t=t, arms=CARRY)
        face_anim(jay, f, t, 0.0, wide=1.0, scared=1.0)
        held(locked, f, 0.75, -0.5, face)
        reach = ramp(t, touch, touch + 0.6)
        turn = face_to(-0.65, 0.1, 0.75, -0.5) * 0.65
        stand(fake, f, -0.65, 0.1, face=turn, t=t, phase=1.0, arms={-1: REST[-1], 1: mix(REST[1], SLEEP[1], reach)})
        asleep(fake, f, t, talk(t, say, frames / FPS - 0.3) * 1.6)
        go = ramp(t, touch + 0.6, say)
        spot = mix((0.3, -0.9, 1.0), (-0.4, -0.3, 1.25), go)
        wisp_at(voice, f, (spot[0], spot[1], spot[2] + 0.5 * math.sin(PI * go)), ramp(t, touch + 0.5, touch + 0.8) * (1 - ramp(t, say, say + 0.2)))
        pop(words, f, t, mine_)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -8.6, 2.3), (-0.1, -7.6, 2.0), u), (0.0, 0.0, 1.5))


# ---- 6: up the stairs -----------------------------------------------------------------------------------------------------
def chase(frames, env, cues):
    vault(shelves=False)
    stairs()
    jay, fake, wren, theo = toy("JAY"), toy("THEO"), toy("WREN"), toy("THEO")
    run_, after, behind = cues[0] + 0.3, cues[1], cues[2]
    end_ = frames / FPS
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        for c, a, b, start, stop, phase in ((fake, -0.5, 2.1, run_, end_ - 0.3, 0.0), (jay, -1.5, 0.9, after, end_, 1.5),
                                            (wren, -2.6, -0.15, behind - 0.6, end_, 3.0), (theo, -3.6, -1.2, behind - 0.6, end_, 4.5)):
            x = mix(a, b, ramp(t, start, stop))
            moving = ramp(t, start, start + 0.2) * (1 - ramp(t, stop - 0.2, stop))
            stand(c, f, x, 0.2, face=1.2, t=t, step=moving, phase=phase, lean=0.12 * moving)
            key(c["root"], f, loc=(x, 0.2, stair_height(x)))
        asleep(fake, f, t)
        for c in (jay, wren, theo):
            face_anim(c, f, t, 0.0, wide=1.0, scared=0.7)
        u = ramp(t, 0.0, end_)
        aim(cam, f, mix((0.0, -10.4, 2.9), (0.2, -10.0, 3.0), u), (0.1, 0.3, 1.55))


# ---- 7: Mom is awake ------------------------------------------------------------------------------------------------------
def mom(frames, env, cues):
    street()
    jay, mum, fake = toy("JAY"), toy("MOM"), toy("THEO")
    call, answer, mine_ = cues[1], cues[2], cues[3]
    words = card([("MY VOICE", 0.27, RED)], (0.4, -0.6, 2.55), 1.7)
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        stand(jay, f, -1.15, -0.6, face=0.7, t=t, lean=0.12, shake=0.006 * math.sin(40 * t))
        face_anim(jay, f, t, 0.0, wide=1.0, scared=0.9)
        found = ramp(t, answer + 0.3, answer + 0.9)
        search = 0.7 * math.sin(2.6 * t) * (1 - found)
        stand(mum, f, 0.05, 0.9, face=face_to(0.05, 0.9, 1.3, 0.2) * 0.7 * found, t=t, phase=1.0, look=search)
        face_anim(mum, f, t, talk(t, call, answer - 0.2), wide=0.8, scared=0.5 * (1 - found))
        stand(fake, f, 1.3, 0.2, face=-0.5, t=t, phase=2.0)
        asleep(fake, f, t, talk(t, answer, mine_ - 0.1) * 1.6)
        pop(words, f, t, mine_)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -10.2, 2.9), (0.0, -9.2, 2.6), u), (0.0, 0.2, 1.45))


# ---- 8: she does not know me ----------------------------------------------------------------------------------------------
def hug(frames, env, cues):
    street()
    jay, mum, fake = toy("JAY"), toy("MOM"), toy("THEO")
    wave, looked, opened = cues[0], cues[1], cues[2]
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        high = ramp(t, wave, wave + 0.3) * (1 - 0.8 * ramp(t, opened + 0.4, opened + 1.0))
        stand(jay, f, -1.15, -0.4, face=0.6, t=t, arms={-1: mix(REST[-1], (-0.1, 2.4, -0.4 + 0.55 * math.sin(11 * t)), high), 1: REST[1]},
              hop=0.1 * abs(math.sin(6 * t)) * high)
        face_anim(jay, f, t, 0.0, wide=1.0, scared=1.0)
        see = ramp(t, looked, looked + 0.5) * (1 - ramp(t, opened, opened + 0.5))
        him = ramp(t, opened, opened + 0.5)
        face = mix(mix(0.0, face_to(-0.05, 0.6, -1.15, -0.4), see), face_to(-0.05, 0.6, 1.15, 0.3), him)
        stand(mum, f, -0.05, 0.6, face=face, t=t, phase=1.0, arms={s: mix(REST[s], OPEN[s], him) for s in (-1, 1)})
        face_anim(mum, f, t, 0.0, wide=0.3)
        near = ramp(t, opened + 0.4, opened + 1.6)
        x = mix(1.3, 0.95, near)
        stand(fake, f, x, 0.3, face=-1.0, t=t, phase=2.0, step=near * (1 - near) * 4)
        asleep(fake, f, t)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -10.0, 2.8), (0.1, -9.2, 2.5), u), (0.0, 0.1, 1.35))


# ---- 9: a note or the bell ------------------------------------------------------------------------------------------------
def end(frames, env, cues):
    street(houses=False)
    tw = tower(1.3, 5.0)
    jay, mum, fake = toy("JAY"), toy("MOM"), toy("THEO")
    stick, tool = chalk(), hammer()
    ask, follow, loop = cues[1], cues[2], cues[3]
    sign_a = card([("NOTE", 0.22, YELLOW)], (-0.6, -1.7, 0.3), 0.85)
    sign_b = card([("SMASH", 0.2, WHITE)], (0.6, -1.7, 0.3), 0.85)
    banners = [(headline(body, size, colour, (0.0, -2.0, z)), wait)
               for body, z, size, colour, wait in (("FOLLOW", 2.85, 0.36, YELLOW, 0.0), ("PART 8", 2.38, 0.3, WHITE, 0.2))]
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        clock_hands(tw, f)
        stand(jay, f, -0.35, -0.5, face=0.0, t=t, arms=TWO, look=0.4 * math.sin(2.2 * t) * (1 - ramp(t, ask, ask + 0.4)))
        face_anim(jay, f, t, 0.0, wide=1.0, scared=0.8)
        key(stick, f, loc=(-0.78, -1.02, 0.7))
        key(tool, f, loc=(0.12, -1.2, 0.85), rot=(0, 0.25, 0), scale=(1.3,) * 3)
        stand(mum, f, 0.65, 1.8, face=1.2, t=t, phase=1.0, arms=OPEN)
        face_anim(mum, f, t, 0.0)
        stand(fake, f, 1.6, 1.8, face=-1.2, t=t, phase=2.0)
        asleep(fake, f, t)
        pop(sign_a, f, t, ask)
        pop(sign_b, f, t, ask + 0.3)
        for banner, wait in banners:
            pop(banner, f, t, follow + wait, stop=loop - 0.1)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -9.2, 2.3), (0.0, -8.4, 2.5), u), (0.0, 0.0, 1.6))


SHOTS = {"choice": choice, "smash": smash, "nine": nine, "silent": silent, "steal": steal, "chase": chase, "mom": mom, "hug": hug,
         "end": end}


run()
