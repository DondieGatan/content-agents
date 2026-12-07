"""Runs inside Blender: the ten shots of part 5, "Who was on the phone?".
blender -b --factory-startup --python part5.py -- job.json"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
WORLD = os.path.join(HERE, "world.py")
exec(compile(open(WORLD, encoding="utf-8").read(), WORLD, "exec"))   # the cast, the places and run()

MOM_LOOK = dict(shirt=(232, 120, 150), pants=(80, 70, 118), hair=(70, 40, 28), style="long", outfit="stripe")
CAST.update({"MOM": dict(MOM_LOOK)})
NIGHT_FILE = os.path.join(HERE, "night.py")
exec(compile(open(NIGHT_FILE, encoding="utf-8").read(), NIGHT_FILE, "exec"))   # the hall and the tools the later parts share

BLUE = (90, 180, 255)
JAY_AT = (0.55, -0.4)


def jay_holds(jay, f, t, x=JAY_AT[0], y=JAY_AT[1], face=-1.1, **extra):
    """Jay in the hall with the phone in his hand."""
    stand(jay, f, x, y, face=face, t=t, arms=HOLD, **extra)


def jay_with_phone():
    jay = toy("JAY")
    phone_in_hand(jay)
    return jay


def phone_colour(f, evil):
    """The phone screen: its own blue light, or red once the copy is looking out of it."""
    p = bpy.data.materials["glow"].node_tree.nodes.get("Principled BSDF")
    colour = mix((150, 205, 255), (255, 20, 20), evil)
    p.inputs["Emission Color"].default_value = (*lin(tuple(int(v) for v in colour)), 1.0)
    p.inputs["Emission Color"].keyframe_insert("default_value", frame=f)


def camera_move(cam, f, t, frames, start, stop, look_from, look_to):
    u = ramp(t, 0.0, frames / FPS)
    aim(cam, f, mix(start, stop, u), mix(look_from, look_to, u))


def view(focal=38):
    cam = lens(3.8)
    cam.data.lens = focal
    return cam


# ---- 1: the lie ------------------------------------------------------------------------------------------------------------------
def lie(frames, env, cues):
    hall(warm=0.5, opened=0.0)
    jay = jay_with_phone()
    learns_, gave = cues[0], cues[1]
    first = card([("IT LEARNS FROM", 0.15, WHITE), ("EVERY ANSWER", 0.2, RED)], (0.1, -0.4, 2.6), 1.6)
    second = card([("SO I GAVE IT", 0.16, WHITE), ("A LIE", 0.32, YELLOW)], (0.1, -0.4, 2.6), 1.5)
    under = under_front()
    cam = view()
    for f in range(1, frames + 1):
        t = f / FPS
        plan = ramp(t, gave, gave + 0.5)
        jay_holds(jay, f, t, face=-0.9 + 0.5 * plan, nod=0.1 - 0.1 * plan)
        face_anim(jay, f, t, env[f - 1], wide=0.5 - 0.4 * plan, scared=0.7 - 0.9 * plan)
        red_under(under, f, 0.8)
        pop(first, f, t, learns_ + 0.1, stop=gave - 0.05)
        pop(second, f, t, gave)
        camera_move(cam, f, t, frames, (1.2, -7.0, 2.1), (0.8, -5.6, 2.0), (-0.3, 1.0, 1.7), (0.0, 0.8, 1.75))


# ---- 2: the bait -------------------------------------------------------------------------------------------------------------------
def bait(frames, env, cues):
    hall(warm=0.55, opened=0.0)
    jay, mum = jay_with_phone(), toy("MOM")
    loud, asked = cues[0], cues[1]
    hear = card([("SO BOTH COULD HEAR", 0.14, GREY)], (0.1, -0.4, 3.35), 1.7)
    ask_card = card([("you still have the", 0.15, WHITE), ("BLUE MARBLE", 0.24, BLUE), ("right?", 0.15, WHITE)], (0.1, -0.4, 3.4), 1.7)
    ball = sphere((0.1, -0.4, 2.65), (0.13,) * 3, mat("bluemarble", (20, 90, 255), rough=0.1, emit=0.9))
    under = under_front()
    cam = view()
    for f in range(1, frames + 1):
        t = f / FPS
        stand(mum, f, -0.95, 0.2, face=face_to(-0.95, 0.2, *JAY_AT), t=t)
        face_anim(mum, f, t, 0.0, wide=0.3, scared=0.3)
        jay_holds(jay, f, t, face=-0.35, hop=0.05 * math.sin(PI * ramp(t, asked, asked + 0.4)))
        face_anim(jay, f, t, env[f - 1] if t >= asked else 0.0, wide=0.2, scared=0.1)
        red_under(under, f, 0.8)
        key(ball, f, loc=(0.75, -0.4, 2.55 + 0.05 * math.sin(4 * t)), scale=(0.13 * max(ramp(t, asked + 0.3, asked + 0.6), 0.01),) * 3)
        pop(hear, f, t, loud, stop=asked - 0.05)
        pop(ask_card, f, t, asked)
        camera_move(cam, f, t, frames, (0.8, -8.0, 2.3), (0.4, -6.8, 2.2), (-0.2, 0.4, 1.7), (0.0, 0.5, 1.8))


# ---- 3: the phone answers -----------------------------------------------------------------------------------------------------
def answer(frames, env, cues):
    hall(warm=0.55, opened=0.0)
    jay = jay_with_phone()
    first, course, love = cues[0], cues[1], cues[2]
    who = card([("THE PHONE", 0.19, GREEN), ("answered first", 0.14, WHITE)], (0.15, -0.4, 3.35), 1.5)
    a = card([("of course!", 0.21, GREEN)], (0.15, -0.4, 3.35), 1.5)
    b = card([("I love that", 0.16, GREEN), ("BLUE MARBLE", 0.23, BLUE)], (0.15, -0.4, 3.4), 1.7)
    under = under_front()
    cam = view()
    for f in range(1, frames + 1):
        t = f / FPS
        jay_holds(jay, f, t, face=-0.8, nod=0.15)
        face_anim(jay, f, t, 0.0, wide=0.2 + 0.4 * ramp(t, love, love + 0.5), scared=0.2 + 0.4 * ramp(t, love, love + 0.5))
        red_under(under, f, 0.4)
        pop(who, f, t, first, stop=course - 0.05)
        pop(a, f, t, course, stop=love - 0.05)
        pop(b, f, t, love)
        camera_move(cam, f, t, frames, (1.0, -6.2, 2.1), (0.8, -4.8, 2.0), (0.1, 0.8, 1.75), (0.2, 0.7, 1.8))


# ---- 4: the door answers ---------------------------------------------------------------------------------------------------------
def red(frames, env, cues):
    hinge = hall(warm=0.5, opened=0.0)
    jay = jay_with_phone()
    spoke, blue, was, cried = cues[0], cues[1], cues[2], cues[3]
    who = card([("THEN THE DOOR", 0.16, WHITE), ("SPOKE", 0.24, PURPLE)], (-0.5, 1.2, 3.4), 1.6)
    a = card([("BLUE?", 0.34, PURPLE)], (-0.5, 1.2, 3.4), 1.4)
    b = card([("Jay, it was", 0.16, PURPLE), ("RED", 0.36, RED)], (-0.5, 1.2, 3.35), 1.5)
    c = card([("you cried when", 0.15, WHITE), ("you gave it to me", 0.15, WHITE)], (-0.4, 1.2, 3.4), 1.7)
    ball = sphere((0, 0, 0), (0.15,) * 3, mat("redmarble", (235, 0, 0), rough=0.1, emit=0.9))
    under = under_front()
    cam = view()
    for f in range(1, frames + 1):
        t = f / FPS
        turn = ramp(t, spoke, spoke + 0.5)
        jay_holds(jay, f, t, face=-0.8 - 1.2 * turn, nod=0.05)
        face_anim(jay, f, t, 0.0, wide=0.4 + 0.6 * ramp(t, was, was + 0.3), scared=0.5 + 0.4 * ramp(t, was, was + 0.3))
        rattle(hinge, f, t, (spoke + 0.1, was + 0.05))
        red_under(under, f, 1.0)
        key(ball, f, loc=(0.45, 1.2, 2.7 + 0.05 * math.sin(4 * t)), scale=(0.15 * max(ramp(t, was + 0.2, was + 0.5), 0.01),) * 3)
        pop(who, f, t, spoke, stop=blue - 0.05)
        pop(a, f, t, blue, stop=was - 0.05)
        pop(b, f, t, was, stop=cried - 0.05)
        pop(c, f, t, cried)
        camera_move(cam, f, t, frames, (1.1, -7.2, 2.2), (0.6, -5.8, 2.1), (-0.2, 0.9, 1.8), (-0.2, 1.1, 1.85))


# ---- 5: who was it ------------------------------------------------------------------------------------------------------------------
def truth(frames, env, cues):
    hall(warm=0.45, opened=0.0)
    jay = jay_with_phone()
    drop, outside, who = cues[0], cues[1], cues[2]
    a = card([("THE REAL KAI", 0.18, PURPLE), ("WAS OUTSIDE", 0.22, WHITE)], (0.15, -0.4, 3.25), 1.6)
    b = card([("SO WHO WAS", 0.17, WHITE), ("ON THE PHONE?", 0.18, RED)], (0.15, -0.4, 3.2), 1.7)
    under = under_front()
    cam = view()
    for f in range(1, frames + 1):
        t = f / FPS
        jay_holds(jay, f, t, face=-0.8, nod=0.1 + 0.15 * ramp(t, who, who + 0.5), shake=0.006 * math.sin(38 * t) * ramp(t, who, who + 0.4))
        face_anim(jay, f, t, env[f - 1] if t >= who else 0.0, wide=0.9, scared=0.9)
        phone_colour(f, 0.35 * ramp(t, who, who + 1.0))
        red_under(under, f, 0.3)
        pop(a, f, t, outside, stop=who - 0.05)
        pop(b, f, t, who)
        camera_move(cam, f, t, frames, (1.0, -6.4, 2.1), (0.8, -5.2, 2.0), (0.1, 0.8, 1.8), (0.25, 0.6, 1.9))


# ---- 6: the name --------------------------------------------------------------------------------------------------------------------
def name_shot(frames, env, cues):
    hall(warm=0.35, opened=0.0)
    jay = jay_with_phone()
    looked, said, one = cues[0], cues[1], cues[2]
    shows = card([("on a call with", 0.14, GREY), ("KAI", 0.45, GREEN)], (0.1, -0.5, 3.3), 1.6)
    real = card([("on a call with", 0.14, GREY), ("KA1", 0.45, RED), ("a number ONE", 0.16, YELLOW)], (0.1, -0.5, 3.25), 1.6)
    under = under_front()
    cam = view()
    for f in range(1, frames + 1):
        t = f / FPS
        jay_holds(jay, f, t, face=-0.7, nod=0.22)
        face_anim(jay, f, t, 0.0, wide=0.5 + 0.5 * ramp(t, one, one + 0.3), scared=0.5 + 0.5 * ramp(t, one, one + 0.3))
        phone_colour(f, ramp(t, one, one + 0.4))
        red_under(under, f, 0.0)
        pop(shows, f, t, said, stop=one - 0.05)
        pop(real, f, t, one)
        camera_move(cam, f, t, frames, (1.1, -6.4, 2.2), (0.6, -5.0, 2.15), (0.2, 0.5, 1.8), (0.15, 0.3, 2.2))


# ---- 7: yes -------------------------------------------------------------------------------------------------------------------------------
def yes(frames, env, cues):
    hinge = hall(warm=0.65, opened=0.0)
    jay, mum = jay_with_phone(), toy("MOM")
    mom_, shouted, come = cues[0], cues[1], cues[2]
    a = card([("MOM, THAT'S HIM", 0.17, WHITE), ("OUT THERE!", 0.2, YELLOW)], (0.1, -0.4, 3.4), 1.8)
    for body, z, size, at in (("YES!", 3.5, 0.5, shouted), ("COME IN!", 3.0, 0.36, come)):
        word(body, (0.1, -0.5, z), at, frames, size, YELLOW, drift=0.02, tilt=0.06)
    under = under_front()
    cam = view()
    for f in range(1, frames + 1):
        t = f / FPS
        reach = ramp(t, shouted, shouted + 0.8)
        x, y = -1.0 + 0.8 * reach, 0.1 + 0.85 * reach
        stand(mum, f, x, y, face=face_to(x, y, 0.07, 1.95), t=t, step=1.0 if 0 < reach < 1 else 0.0, arms={-1: (-1.7 * reach, 0.12, -0.3 * reach)})
        face_anim(mum, f, t, 0.0, wide=0.4)
        jay_holds(jay, f, t, x=0.9, y=-0.4, face=-0.8, hop=0.18 * math.sin(PI * ramp(t, come, come + 0.45)))
        face_anim(jay, f, t, env[f - 1], wide=0.7, scared=0.2)
        phone_colour(f, 0.25 + 0.25 * math.sin(9 * t) * ramp(t, come, come + 0.3))
        rattle(hinge, f, t, (come + 0.5,))
        red_under(under, f, 0.0)
        pop(a, f, t, mom_, stop=shouted - 0.05)
        camera_move(cam, f, t, frames, (0.7, -8.0, 2.3), (0.3, -6.6, 2.2), (-0.1, 0.5, 1.7), (0.0, 0.8, 1.75))


# ---- 8: Kai comes in -----------------------------------------------------------------------------------------------------------------
def suitcase():
    g = empty()
    box((0, 0, 0.34), (0.5, 0.24, 0.6), mat("case_body", (52, 120, 190), rough=0.45), 0.07, g)
    box((0, 0, 0.74), (0.22, 0.06, 0.05), mat("case_grip", (30, 34, 44), rough=0.4), 0.02, g)
    for x in (-0.09, 0.09):
        box((x, 0, 0.69), (0.04, 0.05, 0.1), mat("case_grip", (30, 34, 44), rough=0.4), 0.01, g)
    return g


def hug(frames, env, cues):
    hinge = hall(warm=0.7, opened=0.0)
    jay, friend = jay_with_phone(), kai()
    bag = suitcase()
    swung, there, did = cues[0], cues[1], cues[2]
    light("AREA", (-0.5, 3.6, 3.0), 90, (0.55, 0.68, 1.0), target=(-0.45, 1.5, 1.4))
    a = card([("IT'S KAI", 0.26, PURPLE), ("freezing, with a suitcase", 0.11, WHITE)], (0.1, -0.4, 3.4), 1.7)
    b = card([("WE DID IT", 0.28, GREEN)], (0.1, -0.4, 3.4), 1.6)
    cam = view(36)
    for f in range(1, frames + 1):
        t = f / FPS
        key(hinge, f, rot=(0, 0, -1.9 * ramp(t, swung, swung + 0.7)))
        walk = ramp(t, there, did + 0.2)
        x, y = -0.45 + 0.35 * walk, 2.7 - 2.9 * walk
        close = ramp(t, did, did + 0.5)
        stand(friend, f, x, y, face=0.9 * close, t=t, step=1.0 if 0 < walk < 1 else 0.0, shake=0.007 * math.sin(42 * t) * (1 - close),
              arms={-1: (-1.2 * close, -0.2, -0.5 * close), 1: (-1.2 * close, 0.2, -0.5 * close)} if close > 0 else None)
        face_anim(friend, f, t, 0.0, wide=0.1, scared=0.5 - 0.9 * close)
        key(bag, f, loc=(-0.85 + 0.2 * walk, 2.8 - 2.8 * walk, 0.0))
        jay_holds(jay, f, t, x=0.75, y=-0.3, face=-0.9 * close - 0.35 * (1 - close))
        face_anim(jay, f, t, env[f - 1] if t >= did else 0.0, wide=0.4, scared=0.3 - 0.9 * close)
        pop(a, f, t, there + 0.2, stop=did - 0.05)
        pop(b, f, t, did)
        camera_move(cam, f, t, frames, (0.8, -7.8, 2.3), (0.4, -6.6, 2.15), (-0.2, 1.0, 1.65), (0.1, 0.1, 1.7))


# ---- 9: thank you ---------------------------------------------------------------------------------------------------------------------
def thanks(frames, env, cues):
    hall(warm=0.3, opened=-1.9)
    jay, friend = jay_with_phone(), kai()
    whispered, thank, never = cues[0], cues[1], cues[2]
    a = card([("THANK YOU", 0.28, RED), ("JAY", 0.22, WHITE)], (0.1, -0.5, 3.35), 1.6)
    b = card([("you never said", 0.17, WHITE), ("WHO", 0.34, RED), ("could come in", 0.17, WHITE)], (0.1, -0.5, 3.35), 1.7)
    glow = light("POINT", (0.6, -0.8, 1.8), 0, (1.0, 0.05, 0.05), shadow_soft_size=0.2)
    cam = view()
    for f in range(1, frames + 1):
        t = f / FPS
        evil = ramp(t, whispered, thank)
        stand(friend, f, -0.7, 0.2, face=face_to(-0.7, 0.2, *JAY_AT), t=t)
        face_anim(friend, f, t, 0.0, wide=0.8 * evil, scared=0.8 * evil)
        jay_holds(jay, f, t, face=-0.6, nod=0.2)
        face_anim(jay, f, t, 0.0, wide=0.5 + 0.5 * evil, scared=0.9 * evil)
        phone_colour(f, evil)
        glow.data.energy = 30 * evil
        glow.data.keyframe_insert("energy", frame=f)
        pop(a, f, t, thank, stop=never - 0.05)
        pop(b, f, t, never)
        camera_move(cam, f, t, frames, (0.8, -7.2, 2.2), (0.6, -5.4, 2.1), (-0.1, 0.2, 1.7), (0.15, 0.0, 1.85))


# ---- 10: eyes in the screen -------------------------------------------------------------------------------------------------------
def big_phone():
    """The phone seen close: a cracked dark screen with two red eyes looking out of it."""
    g = empty((-0.5, -0.7, 2.75))
    box((0, 0.02, 0), (1.04, 0.08, 1.56), mat("bigrim", (60, 66, 88), rough=0.3), 0.07, g)
    box((0, -0.01, 0), (0.92, 0.08, 1.42), mat("bigscreen", (22, 4, 8), rough=0.25), 0.04, g)
    crack = mat("crack", (230, 235, 255), emit=1.4)
    for x, z, length, turn in ((0.12, 0.3, 0.75, 0.7), (-0.1, 0.12, 0.6, -0.9), (0.2, -0.2, 0.7, -0.35), (-0.18, -0.35, 0.55, 0.5),
                               (0.02, 0.5, 0.4, -0.2)):
        box((x, -0.058, z), (0.014, 0.01, length), crack, 0, g).rotation_euler = (0, turn, 0)
    ember = mat("bigeye", (235, 0, 0), emit=0.9)
    eyes = [sphere((x, -0.07, 0.08), (0.16, 0.03, 0.1), ember, g) for x in (-0.22, 0.22)]
    return g, eyes


def end(frames, env, cues):
    hall(warm=0.28, opened=-1.9)
    jay = jay_with_phone()
    cracked, looked, would, follow_ = cues[0], cues[1], cues[2], cues[3]
    screen, eyes = big_phone()
    ask_card = card([("WOULD YOU", 0.17, WHITE), ("DROP IT?", 0.28, YELLOW)], (0.8, -0.7, 3.35), 1.15)
    for body, z, size, colour, wait in (("FOLLOW", 3.5, 0.34, YELLOW, 0.0), ("FOR PART 6", 3.05, 0.27, WHITE, 0.2)):
        word(body, (0.1, -0.5, z), follow_ + wait, frames, size, colour, drift=0.012, tilt=0.04)
    glow = light("POINT", (0.4, -1.0, 2.0), 25, (1.0, 0.05, 0.05), shadow_soft_size=0.25)
    cam = view(36)
    for f in range(1, frames + 1):
        t = f / FPS
        jay_holds(jay, f, t, x=0.6, face=-0.5, nod=0.15, shake=0.007 * math.sin(36 * t))
        face_anim(jay, f, t, env[f - 1] if would <= t < follow_ - 0.05 else 0.0, wide=0.9, scared=0.9)
        phone_colour(f, 1.0)
        pop(screen, f, t, cracked + 0.1, stop=follow_ - 0.1, base=1.3)
        for eye in eyes:
            key(eye, f, scale=tuple(v * max(ramp(t, looked, looked + 0.35), 0.01) for v in (0.16, 0.03, 0.1)))
        pop(ask_card, f, t, would, stop=follow_ - 0.05)
        glow.data.energy = 25 + 20 * math.sin(7 * t)
        glow.data.keyframe_insert("energy", frame=f)
        camera_move(cam, f, t, frames, (0.4, -8.0, 2.4), (0.2, -6.8, 2.25), (-0.1, 0.2, 2.0), (0.0, 0.3, 2.05))
        screen_dark(cam, f, t >= frames / FPS - 0.12)


SHOTS = {"lie": lie, "bait": bait, "answer": answer, "red": red, "truth": truth, "name": name_shot, "yes": yes, "hug": hug,
         "thanks": thanks, "end": end}


run()
