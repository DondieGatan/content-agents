"""Runs inside Blender: the nine shots of part 2, "Do not answer the door".
blender -b --factory-startup --python part2.py -- job.json"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
WORLD = os.path.join(HERE, "world.py")
exec(compile(open(WORLD, encoding="utf-8").read(), WORLD, "exec"))   # the cast, the places and run()


CAST.update({
    "MOM": dict(shirt=(232, 120, 150), pants=(80, 70, 118), hair=(70, 40, 28), style="long", outfit="stripe"),
    "SHADOW": dict(shirt=(10, 8, 14), pants=(8, 6, 12), hair=(6, 4, 8), skin=(12, 10, 16), style="spiky"),
})
PURPLE = (200, 160, 255)


def underlight():
    """The red light seen under the bedroom door, with its glow on the floor."""
    strip = box((-0.95, 2.1, 0.05), (0.86, 0.05, 0.07), mat("under", (255, 30, 30), emit=7.0), 0.01)
    glow = light("POINT", (-0.95, 1.7, 0.2), 22, (1.0, 0.08, 0.08), shadow_soft_size=0.25)
    return strip, glow


def red_on(under, f, amount):
    strip, glow = under
    key(strip, f, scale=(1, 1, 1) if amount > 0.5 else (0.001,) * 3)
    glow.data.energy = 22 * amount
    glow.data.keyframe_insert("energy", frame=f)


def rattle(hinge, f, t, hits):
    """The door jumping with each knock."""
    shake = sum(math.sin(PI * ramp(t, h, h + 0.16)) for h in hits)
    key(hinge, f, rot=(0, 0, 0.06 * shake))


def knocks(frames, hits, spots):
    for h, (x, z) in zip(hits, spots):
        word("KNOCK", (x, 1.7, z), h, frames, 0.26, RED, stop=h + 0.75, drift=0.02)


# ---- 1: rule one ------------------------------------------------------------------------------------------------------------
def knock(frames, env, cues):
    hinge = bedroom()
    under = underlight()
    jay = toy("JAY")
    rule, answer, last, then = cues[0], cues[1], cues[2], cues[3]
    head = card([("RULE #1", 0.32, YELLOW)], (-0.2, -0.7, 3.2), 1.7)
    body = card([("if your best friend", 0.14, WHITE), ("knocks at night,", 0.14, WHITE), ("DON'T ANSWER", 0.2, RED)], (-0.35, -0.7, 2.4), 1.75)
    followed = card([("your new friend", 0.14, WHITE), ("followed you home", 0.14, RED)], (-0.35, -0.7, 2.7), 1.75)
    hits = (then + 0.15, then + 0.6, then + 1.05)
    knocks(frames, hits, ((-1.3, 3.0), (-0.6, 2.4), (-1.2, 1.8)))
    cam = lens(4.0)
    for f in range(1, frames + 1):
        t = f / FPS
        turned = ramp(t, then + 0.2, then + 0.55)
        stand(jay, f, 0.75, -0.35, face=-0.25 - 1.05 * turned, t=t, hop=0.1 * math.sin(PI * ramp(t, then + 0.15, then + 0.5)))
        face_anim(jay, f, t, 0.0, wide=0.3 + 0.7 * turned, scared=0.6 + 0.4 * turned)
        pop(head, f, t, rule, stop=last - 0.15)
        pop(body, f, t, answer, stop=last - 0.15)
        pop(followed, f, t, last, stop=then - 0.1)
        rattle(hinge, f, t, hits)
        red_on(under, f, ramp(t, hits[0], hits[0] + 0.1))
        u = ramp(t, then - 0.2, frames / FPS)
        aim(cam, f, mix((0.2, -8.2, 2.35), (-0.35, -7.0, 2.2), u), mix((0.1, -0.3, 1.8), (-0.55, 0.8, 1.7), u))


# ---- 2: Kai's voice ----------------------------------------------------------------------------------------------------------
def voice(frames, env, cues):
    hinge = bedroom()
    under = underlight()
    jay = toy("JAY")
    me, up, exact, away = cues[0], cues[1], cues[2], cues[3]
    first = card([("Jay, it's me.", 0.2, PURPLE)], (-0.7, 1.2, 3.3), 1.55)
    second = card([("open up...", 0.2, PURPLE)], (-0.35, 1.2, 2.75), 1.25)
    real = card([("REAL KAI", 0.18, GREEN), ("9 HOURS AWAY", 0.2, YELLOW)], (0.1, -0.7, 3.15), 1.75)
    hits = (me + 0.05, up + 0.1, exact + 0.9)
    cam = lens(3.8)
    for f in range(1, frames + 1):
        t = f / FPS
        back = ramp(t, exact, exact + 1.2)
        stand(jay, f, 0.45 + 0.3 * back, 0.1 - 0.7 * back, face=-1.3 + 1.0 * ramp(t, away, away + 0.4), t=t,
              step=0.6 if exact < t < exact + 1.2 else 0.0, shake=0.005 * math.sin(40 * t))
        face_anim(jay, f, t, 0.0, wide=0.7, scared=0.9)
        pop(first, f, t, me, stop=away - 0.1)
        pop(second, f, t, up, stop=away - 0.1)
        pop(real, f, t, away + 0.2)
        rattle(hinge, f, t, hits)
        red_on(under, f, 1.0)
        u = ramp(t, 0.0, away)
        v = ramp(t, away - 0.1, away + 0.5)
        aim(cam, f, mix(mix((0.1, -7.6, 2.3), (-0.4, -6.2, 2.1), u), (0.15, -7.6, 2.35), v),
            mix(mix((-0.3, 0.8, 1.75), (-0.7, 1.6, 1.75), u), (0.1, -0.2, 1.9), v))


# ---- 3: the real Kai -----------------------------------------------------------------------------------------------------------
def far_room(x):
    """Kai's room, nine hours away: bright daytime, built beside the bedroom so the camera can cut to it."""
    box((x, 3, -0.15), (9, 9, 0.3), mat("farfloor", (196, 150, 100), rough=0.7, coat=0), 0)
    box((x, 2.3, 3.5), (9, 0.2, 7.2), mat("farwall", (250, 206, 128), rough=0.9, coat=0), 0)
    box((x + 0.85, 2.17, 2.5), (1.25, 0.06, 1.2), mat("fartrim", (250, 250, 244), rough=0.5), 0.02)
    box((x + 0.85, 2.13, 2.5), (1.1, 0.02, 1.05), mat("daypane", (140, 206, 255), emit=1.6), 0.01)
    sphere((x + 1.1, 2.1, 2.75), (0.17, 0.02, 0.17), mat("farsun", (255, 224, 90), emit=4.0))
    light("AREA", (x - 2.0, -4.0, 3.6), 170, (1.0, 0.93, 0.82), target=(x, 0, 1.2))
    light("AREA", (x + 2.0, -1.0, 3.0), 60, (0.9, 0.95, 1.0), target=(x, 0.5, 1.2))


def call(frames, env, cues):
    bedroom()
    under = underlight()
    far = 14.0
    far_room(far)
    jay, friend = toy("JAY"), kai()
    phone_in_hand(jay)
    phone_in_hand(friend)
    so, dont, copies = cues[0], cues[1], cues[2]
    ringing = card([("CALLING...", 0.16, GREY), ("Kai", 0.3, GREEN)], (-0.5, -0.55, 2.6), 1.4)
    stop_card = card([("DON'T OPEN", 0.22, RED), ("THAT DOOR", 0.22, RED)], (far - 0.45, -0.6, 2.85), 1.75)
    copy = card([("it copies the face of", 0.135, WHITE), ("WHOEVER", 0.24, RED), ("lets it in", 0.15, WHITE)], (-0.35, -0.6, 2.75), 1.75)
    cam = lens(3.8)
    for f in range(1, frames + 1):
        t = f / FPS
        talk = env[f - 1]
        stand(jay, f, 0.65, -0.35, face=-0.28, t=t, arms=HOLD, nod=0.18, shake=0.004 * math.sin(40 * t))
        face_anim(jay, f, t, 0.0, wide=0.5, scared=0.9)
        stand(friend, f, far + 0.45, -0.35, face=-0.25, t=t, arms=HOLD, shake=0.006 * math.sin(33 * t))
        face_anim(friend, f, t, talk, wide=0.7, scared=0.9)
        pop(ringing, f, t, so + 0.1, stop=dont - 0.15, base=1.0 + 0.05 * math.sin(14 * t))
        pop(stop_card, f, t, dont + 0.2)
        pop(copy, f, t, copies + 0.2)
        red_on(under, f, 1.0)
        if dont <= t < copies:
            u = ramp(t, dont, copies)
            aim(cam, f, (far + 0.15, -7.6 + 0.9 * u, 2.3), (far, -0.3, 1.8))
        else:
            u = ramp(t, 0.0 if t < dont else copies, dont if t < dont else frames / FPS)
            aim(cam, f, (0.2, -8.2 + 0.7 * u, 2.35), (0.0, -0.3, 1.8))


# ---- 4: two years ago ------------------------------------------------------------------------------------------------------------
def past(frames, env, cues):
    field(False)
    treehouse(0.35, 2.6, True)
    friend, shadow, copy = kai(), toy("SHADOW"), kai("FAKE")
    red_eyes(shadow)
    red_eyes(copy)
    two, yes, why = cues[0], cues[1], cues[2]
    ago = card([("2 YEARS AGO", 0.24, YELLOW)], (0.0, -0.9, 3.35), 1.85)
    said = card([("YES", 0.42, GREEN)], (-0.6, -0.9, 2.55), 1.2)
    offline = card([("Kai", 0.17, WHITE), ("OFFLINE", 0.22, GREY)], (-0.6, -0.9, 2.55), 1.25)
    took = yes + 1.55
    face_card = card([("it took", 0.16, WHITE), ("MY FACE", 0.3, RED)], (-0.6, -0.9, 2.55), 1.3)
    flash = light("POINT", (0.5, -1.0, 1.8), 0, (1.0, 0.1, 0.1), shadow_soft_size=0.4)
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        near = ramp(t, two, yes)
        gone = ramp(t, why, why + 0.9)
        stand(friend, f, -0.62, -0.3, face=0.9 - 1.2 * ramp(t, why - 0.2, why + 0.3), t=t)
        face_anim(friend, f, t, 0.4 if yes < t < yes + 0.6 else 0.0, wide=0.5 * ramp(t, took, took + 0.2), scared=0.8 * ramp(t, took, took + 0.3))
        key(friend["root"], f, scale=(max(SIZE * (1 - gone), 0.001),) * 3)
        before = t < took
        stand(shadow, f, 1.15 - 0.55 * near, 0.5 - 0.6 * near, face=-0.8, t=t, step=0.5 if two < t < yes else 0.0)
        face_anim(shadow, f, t)
        key(shadow["root"], f, scale=(SIZE,) * 3 if before else (0.001,) * 3)
        stand(copy, f, 0.6, -0.1, face=-0.35, t=0.0)
        face_anim(copy, f, t, 0.0, scared=-0.9)
        grin(copy, f, ramp(t, took + 0.2, took + 0.6))
        key(copy["root"], f, scale=(0.001,) * 3 if before else (SIZE,) * 3)
        flash.data.energy = 260 * math.sin(PI * ramp(t, took - 0.12, took + 0.35))
        flash.data.keyframe_insert("energy", frame=f)
        pop(ago, f, t, two + 0.05, stop=yes - 0.15)
        pop(said, f, t, yes + 0.1, stop=took - 0.1)
        pop(offline, f, t, why + 0.3)
        pop(face_card, f, t, took, stop=why - 0.1)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, (0.2 - 0.2 * u, -9.6 + 1.4 * u, 2.9), (0.05, 0.2, 1.7))


# ---- 5: the rules ------------------------------------------------------------------------------------------------------------------
def rules(frames, env, cues):
    bedroom()
    under = underlight()
    jay = toy("JAY")
    phone_in_hand(jay)
    listen, needs, always = cues[0], cues[1], cues[2]
    one = card([("1.  it can't come in", 0.12, WHITE), ("UNLESS SOMEONE", 0.135, YELLOW), ("SAYS YES", 0.22, GREEN)], (-0.55, -0.6, 3.15), 1.5)
    two = card([("2.  it always gets", 0.12, WHITE), ("ONE THING", 0.21, RED), ("WRONG", 0.21, RED)], (-0.55, -0.6, 2.2), 1.5)
    cam = lens(4.0)
    for f in range(1, frames + 1):
        t = f / FPS
        got = ramp(t, always + 0.8, always + 1.2)
        stand(jay, f, 0.82, -0.3, face=-0.3 - 0.35 * got, t=t, arms=HOLD, nod=0.2 - 0.15 * got)
        face_anim(jay, f, t, 0.0, wide=0.45, scared=0.6 * (1 - 0.7 * got))
        pop(one, f, t, needs, base=1.0 + 0.03 * math.sin(9 * t) * (1 if t < always else 0))
        pop(two, f, t, always, base=1.0 + 0.03 * math.sin(9 * t) * (1 if t > always else 0))
        red_on(under, f, 1.0)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, (0.15, -8.5 + 0.6 * u, 2.35), (0.1, -0.3, 1.85))


# ---- 6: the test -------------------------------------------------------------------------------------------------------------------
def test(frames, env, cues):
    hinge = bedroom()
    under = underlight()
    jay = toy("JAY")
    so, ask, jumps, drop = cues[0], cues[1], cues[2], cues[3]
    question = card([("what's our", 0.17, WHITE), ("secret move?", 0.19, GREEN)], (0.35, -0.2, 2.75), 1.55)
    hits = (jumps + 0.05, jumps + 0.45, jumps + 0.85)
    for body, x, z, at in (("JUMP!", -1.3, 2.55, hits[0]), ("JUMP!", -0.55, 2.95, hits[1]), ("SPIN!", -0.95, 3.4, hits[2])):
        word(body, (x, 1.6, z), at, frames, 0.3, RED, stop=drop + 0.15, drift=0.02)
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        go = ramp(t, 0.1, ask)
        turn_back = ramp(t, drop, drop + 0.35)
        stand(jay, f, 0.55 - 0.7 * go, -0.4 + 0.8 * go, face=-1.35 * (1 - turn_back), t=t, step=0.6 if 0.1 < t < ask else 0.0,
              shake=0.007 * math.sin(40 * t) * turn_back)
        face_anim(jay, f, t, env[f - 1] if ask <= t < jumps else 0.0, wide=0.4 + 0.6 * turn_back, scared=0.7 + 0.3 * turn_back)
        pop(question, f, t, ask, stop=jumps - 0.1)
        rattle(hinge, f, t, hits)
        red_on(under, f, 1.0)
        u = ramp(t, 0.0, drop - 0.2)
        v = ramp(t, drop, drop + 0.4)
        aim(cam, f, mix(mix((0.1, -7.8, 2.35), (-0.3, -6.8, 2.25), u), (-0.15, -3.6, 1.65), v),
            mix(mix((-0.3, 0.6, 1.7), (-0.55, 1.4, 1.85), u), (-0.15, 0.4, 1.4), v))


# ---- 7: the wrong answer ---------------------------------------------------------------------------------------------------------------
def wrong(frames, env, cues):
    bedroom()
    under = underlight()
    jay = toy("JAY")
    so, ask, silence, home, no, fort = cues[0], cues[1], cues[2], cues[3], cues[4], cues[5]
    question = card([("what did we call", 0.15, WHITE), ("the tree house?", 0.18, GREEN)], (0.25, -0.2, 3.05), 1.75)
    dots = card([(". . .", 0.34, GREY)], (-0.95, 1.2, 2.6), 1.1)
    answer = card([("home.", 0.3, RED)], (-0.95, 1.2, 2.6), 1.25)
    right = card([("it was", 0.15, WHITE), ("FORT PICKLE", 0.27, GREEN)], (0.1, -0.5, 2.95), 1.9)
    word("WRONG.", (-0.4, -0.2, 3.0), no, frames, 0.42, RED, stop=fort - 0.05, drift=0.01)
    cam = lens(3.8)
    for f in range(1, frames + 1):
        t = f / FPS
        sure = ramp(t, no, no + 0.25)
        stand(jay, f, 0.5, 0.05, face=-1.3 + 0.9 * ramp(t, fort, fort + 0.4), t=t)
        face_anim(jay, f, t, env[f - 1] if ask <= t < silence else 0.0, wide=0.6, scared=0.8 * (1 - sure))
        pop(question, f, t, ask, stop=silence + 0.1)
        pop(dots, f, t, silence, stop=home - 0.05)
        pop(answer, f, t, home, stop=fort - 0.05)
        pop(right, f, t, fort + 0.05)
        red_on(under, f, 1.0)
        u = ramp(t, silence - 0.2, home + 0.3)
        v = ramp(t, no - 0.1, no + 0.3)
        aim(cam, f, mix(mix((0.1, -7.6, 2.35), (-0.45, -5.8, 2.15), u), (0.1, -7.4, 2.35), v),
            mix(mix((-0.1, 0.4, 1.85), (-0.7, 1.4, 1.9), u), (-0.05, 0.1, 1.9), v))


# ---- 8: it leaves ---------------------------------------------------------------------------------------------------------------------
def gone(frames, env, cues):
    hinge = bedroom()
    under = underlight()
    jay = toy("JAY")
    phone_in_hand(jay)
    shout, stopped, dark, did, never = cues[0], cues[1], cues[2], cues[3], cues[4]
    word("GO AWAY!", (-0.1, -0.3, 3.1), shout, frames, 0.38, YELLOW, stop=stopped + 0.2, drift=0.02)
    hits = (stopped - 0.75, stopped - 0.4)
    safe = card([("it's gone.", 0.18, WHITE)], (-0.5, -0.55, 2.9), 1.5)
    yes = card([("I never said", 0.17, WHITE), ("YES", 0.34, GREEN)], (-0.5, -0.55, 2.2), 1.5)
    cam = lens(4.0)
    for f in range(1, frames + 1):
        t = f / FPS
        calm = ramp(t, dark + 0.3, did)
        front_on = ramp(t, did - 0.3, did + 0.2)
        stand(jay, f, 0.65, -0.3, face=-1.3 + 1.0 * front_on, t=t, arms=HOLD,
              hop=0.09 * math.sin(PI * ramp(t, shout, shout + 0.35)))
        face_anim(jay, f, t, env[f - 1] if t < stopped else 0.0, wide=0.6 * (1 - calm), scared=0.9 * (1 - calm))
        pop(safe, f, t, did + 0.1)
        pop(yes, f, t, never)
        rattle(hinge, f, t, hits)
        red_on(under, f, 1.0 - ramp(t, dark, dark + 0.1))
        u = ramp(t, did - 0.3, frames / FPS)
        aim(cam, f, mix((0.0, -7.8, 2.35), (0.15, -8.0, 2.35), u), mix((-0.35, 0.6, 1.75), (0.05, -0.3, 1.8), u))


# ---- 9: someone said yes -------------------------------------------------------------------------------------------------------------------
def front_hall():
    """Downstairs at night: the front door standing open, warm light inside, dark blue outside."""
    sky((14, 20, 52), 0.7)
    box((0, 4, -0.15), (30, 20, 0.3), mat("hallfloor", (150, 100, 66), rough=0.65), 0)
    wall = mat("hallwall", (196, 140, 112), rough=0.9, coat=0)
    box((-2.85, 2.2, 3.6), (3.4, 0.2, 7.2), wall, 0)
    box((2.2, 2.2, 3.6), (3.9, 0.2, 7.2), wall, 0)
    box((-0.45, 2.2, 5.15), (1.5, 0.2, 4.2), wall, 0)
    trim = mat("halltrim", (240, 234, 224), rough=0.55)
    for x in (-1.2, 0.3):
        box((x, 2.08, 1.52), (0.12, 0.08, 3.05), trim, 0.02)
    box((-0.45, 2.08, 3.1), (1.62, 0.08, 0.12), trim, 0.02)
    hinge = empty((-1.15, 2.05, 0))
    box((0.7, 0, 1.5), (1.4, 0.09, 3.0), mat("frontdoor", (160, 60, 56), rough=0.55), 0.03, hinge)
    sphere((1.22, -0.08, 1.4), (0.07,) * 3, mat("brass", (240, 190, 60), rough=0.2), hinge)
    hinge.rotation_euler = (0, 0, -1.9)
    sphere((0.0, 7.0, 3.4), (0.3, 0.05, 0.3), mat("moon", (255, 246, 216), emit=4.0))
    box((1.35, 2.07, 2.45), (0.8, 0.05, 0.65), trim, 0.02)
    box((1.35, 2.03, 2.45), (0.68, 0.02, 0.53), mat("photo", (120, 170, 220), rough=0.5), 0.01)
    light("AREA", (2.0, -3.5, 3.4), 120, (1.0, 0.78, 0.55))
    light("AREA", (-2.2, -2.0, 3.0), 40, (0.7, 0.75, 1.0))
    light("POINT", (1.2, 0.6, 3.2), 55, (1.0, 0.72, 0.4), shadow_soft_size=0.4)


def mom(frames, env, cues):
    front_hall()
    mum, visitor = toy("MOM"), kai("FAKE")
    red_eyes(visitor)
    then, hi, come, what, follow_ = cues[0], cues[1], cues[2], cues[3], cues[4]
    hello = card([("MOM:", 0.13, GREY), ("Oh, hi Kai!", 0.22, WHITE)], (0.5, -0.5, 3.15), 1.7)
    welcome = card([("Come in, honey.", 0.2, YELLOW)], (0.5, -0.5, 2.55), 1.8)
    for body, z, size, colour, wait in (("FOLLOW", 3.12, 0.3, YELLOW, 0.0), ("FOR PART 3", 2.76, 0.23, WHITE, 0.2)):
        word(body, (-0.33, 0.4, z), follow_ + wait, frames, size, colour, drift=0.012, tilt=0.04)
    red = light("POINT", (-0.6, 2.6, 1.9), 40, (1.0, 0.1, 0.1), shadow_soft_size=0.3)
    cam = lens(3.8)
    for f in range(1, frames + 1):
        t = f / FPS
        step_in = ramp(t, come + 0.2, come + 1.4)
        stand(mum, f, 0.75, 0.5, face=-1.9 if t < come + 0.3 else -1.9 + 0.5 * ramp(t, come + 0.3, come + 0.8), t=t)
        face_anim(mum, f, t, env[f - 1] if hi <= t < what else 0.0)
        stand(visitor, f, -0.5 + 0.05 * step_in, 2.75 - 1.35 * step_in, face=0.35 * (1 - ramp(t, what, what + 0.5)), t=t,
              step=0.5 if come + 0.2 < t < come + 1.4 else 0.0, nod=0.1)
        face_anim(visitor, f, t, 0.0, scared=-0.9)
        grin(visitor, f, ramp(t, what - 0.2, what + 0.4))
        red.data.energy = 40 + 30 * ramp(t, what, what + 0.4)
        red.data.keyframe_insert("energy", frame=f)
        pop(hello, f, t, hi, stop=what - 0.15)
        pop(welcome, f, t, come, stop=what - 0.15)
        u = ramp(t, 0.0, what)
        v = ramp(t, what - 0.1, what + 0.9)
        aim(cam, f, mix(mix((0.5, -8.4, 2.4), (0.3, -7.6, 2.3), u), (-0.25, -4.4, 1.85), v),
            mix(mix((0.0, 0.9, 1.65), (-0.05, 1.0, 1.65), u), (-0.4, 1.5, 1.75), v))
        screen_dark(cam, f, t >= frames / FPS - 0.12)


SHOTS = {"knock": knock, "voice": voice, "call": call, "past": past, "rules": rules, "test": test, "wrong": wrong, "gone": gone,
         "mom": mom}


run()
