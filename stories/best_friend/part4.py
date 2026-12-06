"""Runs inside Blender: the ten shots of part 4, "Which Kai is real?".
blender -b --factory-startup --python part4.py -- job.json"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
WORLD = os.path.join(HERE, "world.py")
exec(compile(open(WORLD, encoding="utf-8").read(), WORLD, "exec"))   # the cast, the places and run()

MOM_LOOK = dict(shirt=(232, 120, 150), pants=(80, 70, 118), hair=(70, 40, 28), style="long", outfit="stripe")
CAST.update({"MOM": dict(MOM_LOOK)})
NIGHT_FILE = os.path.join(HERE, "night.py")
exec(compile(open(NIGHT_FILE, encoding="utf-8").read(), NIGHT_FILE, "exec"))   # the hall and the tools parts 3 and 4 share

JAY_AT, MOM_AT, KNOB = (0.55, -0.4), (-0.7, -0.5), (0.07, 1.95)


def jay_stands(jay, f, t, x=JAY_AT[0], y=JAY_AT[1], face=-1.1, phone_at=None, **extra):
    """Jay in the hall; the phone is in his hand from the moment phone_at."""
    arms = HOLD if phone_at is not None and t >= phone_at else None
    stand(jay, f, x, y, face=face, t=t, arms=arms, **extra)


# ---- 1: the knocking stops ------------------------------------------------------------------------------------------------------
def freeze(frames, env, cues):
    hall(warm=0.55, opened=0.0)
    jay = toy("JAY")
    phone_in_hand(jay)
    under = under_front()
    never, stopped, rang, itwas = cues[0], cues[1], cues[2], cues[3]
    quiet = card([("THE KNOCKING", 0.15, WHITE), ("STOPPED", 0.26, RED)], (0.1, -0.4, 3.4), 1.6)
    calling = card([("KAI", 0.22, GREEN), ("is calling...", 0.15, WHITE)], (0.15, -0.4, 3.4), 1.5)
    cam = lens(3.8)
    cam.data.lens = 38
    for f in range(1, frames + 1):
        t = f / FPS
        jay_stands(jay, f, t, face=-1.1, phone_at=rang, shake=0.004 * math.sin(40 * t) * (1 - ramp(t, rang, rang + 0.4)))
        face_anim(jay, f, t, env[f - 1] if t < stopped - 0.05 else 0.0, wide=0.5 + 0.3 * ramp(t, stopped, rang), scared=0.8)
        red_under(under, f, 1.0 - ramp(t, stopped, stopped + 0.2))
        pop(quiet, f, t, stopped + 0.1, stop=rang - 0.1)
        pop(calling, f, t, rang)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((1.2, -7.0, 2.1), (0.9, -6.0, 2.0), u), mix((-0.3, 1.0, 1.7), (-0.1, 0.9, 1.7), u))


# ---- 2: Kai asks ---------------------------------------------------------------------------------------------------------------------
def call(frames, env, cues):
    hall(warm=0.55, opened=0.0)
    jay = toy("JAY")
    phone_in_hand(jay)
    ask_, yes, silent, listened = cues[0], cues[1], cues[2], cues[3]
    question = card([("did you say", 0.15, GREEN), ("FORT PICKLE", 0.22, YELLOW), ("out loud?", 0.15, GREEN)], (0.2, -0.4, 3.45), 1.7)
    answer = card([("through the door", 0.17, WHITE)], (0.2, -0.4, 3.2), 1.6)
    heard = card([("IT", 0.2, WHITE), ("LISTENED", 0.3, RED)], (0.15, -0.4, 3.35), 1.5)
    under = under_front()
    cam = lens(3.8)
    cam.data.lens = 38
    for f in range(1, frames + 1):
        t = f / FPS
        pale = ramp(t, silent, listened)
        jay_stands(jay, f, t, face=-0.9, phone_at=0.0, nod=0.1)
        face_anim(jay, f, t, env[f - 1] if yes <= t < silent - 0.05 else 0.0, wide=0.5 + 0.4 * pale, scared=0.6 + 0.4 * pale)
        red_under(under, f, ramp(t, listened - 0.3, listened))
        pop(question, f, t, ask_, stop=yes - 0.05)
        pop(answer, f, t, yes + 0.1, stop=silent - 0.05)
        pop(heard, f, t, listened)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((1.1, -6.6, 2.1), (0.8, -5.4, 2.0), u), mix((-0.2, 1.0, 1.7), (0.0, 0.9, 1.7), u))


# ---- 3: it learns ---------------------------------------------------------------------------------------------------------------------
def learns(frames, env, cues):
    hall(warm=0.5, opened=0.0)
    jay = toy("JAY")
    phone_in_hand(jay)
    rule, move, house, taught = cues[0], cues[1], cues[2], cues[3]
    top = card([("IT LEARNS", 0.2, RED), ("FROM EVERY ANSWER", 0.15, WHITE)], (0.15, -0.4, 3.5), 1.8)
    one = card([("SECRET MOVE", 0.16, WHITE), ("LEARNED", 0.22, GREEN)], (0.15, -0.4, 3.35), 1.6)
    two = card([("FORT PICKLE", 0.16, WHITE), ("LEARNED", 0.22, GREEN)], (0.15, -0.4, 3.35), 1.6)
    three = card([("EVERY ANSWER", 0.16, WHITE), ("TAUGHT IT", 0.24, RED)], (0.15, -0.4, 3.35), 1.7)
    under = under_front()
    cam = lens(3.8)
    cam.data.lens = 38
    for f in range(1, frames + 1):
        t = f / FPS
        jay_stands(jay, f, t, face=-0.7, phone_at=0.0, nod=0.1)
        face_anim(jay, f, t, 0.0, wide=0.8, scared=0.9)
        red_under(under, f, 0.4 + 0.6 * ramp(t, taught, taught + 0.5))
        pop(top, f, t, rule, stop=move - 0.05)
        pop(one, f, t, move, stop=house - 0.05)
        pop(two, f, t, house, stop=taught - 0.05)
        pop(three, f, t, taught)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.9, -6.4, 2.1), (0.6, -5.2, 2.0), u), mix((0.0, 1.0, 1.7), (0.1, 0.9, 1.7), u))


# ---- 4: Mom comes down ---------------------------------------------------------------------------------------------------------------
def mom_down(frames, env, cues):
    hall(warm=0.7, opened=0.0)
    jay, mum = toy("JAY"), toy("MOM")
    slippers, yawn, who = cues[0], cues[1], cues[2]
    stairs = card([("SLIPPERS", 0.13, GREY), ("on the stairs", 0.13, GREY)], (-1.3, -0.4, 3.5), 1.4)
    quote = card([("who is knocking", 0.16, WHITE), ("at this hour?", 0.16, WHITE)], (-0.7, -0.4, 3.4), 1.7)
    under = under_front()
    cam = lens(3.8)
    cam.data.lens = 38
    for f in range(1, frames + 1):
        t = f / FPS
        walk = ramp(t, slippers + 0.2, yawn + 0.6)
        stand(mum, f, -2.4 + (MOM_AT[0] + 2.4) * walk, -1.4 + (MOM_AT[1] + 1.4) * walk, face=0.9 - 0.5 * walk, t=t, step=1.0 if 0 < walk < 1 else 0.0,
              nod=0.1 * ramp(t, yawn, yawn + 0.3))
        face_anim(mum, f, t, env[f - 1] if t >= who else 0.0, wide=0.0, scared=-0.6 * ramp(t, yawn, yawn + 0.4))
        jay_stands(jay, f, t, face=-1.0, phone_at=0.0, nod=0.1)
        face_anim(jay, f, t, 0.0, wide=0.7, scared=0.8)
        red_under(under, f, 0.5)
        pop(stairs, f, t, slippers, stop=yawn - 0.05)
        pop(quote, f, t, who)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.5, -8.4, 2.3), (0.0, -7.2, 2.2), u), mix((-0.4, 0.4, 1.6), (-0.2, 0.6, 1.65), u))


# ---- 5: the handle -------------------------------------------------------------------------------------------------------------------
def handle(frames, env, cues):
    hinge = hall(warm=0.55, opened=0.0)
    jay, mum = toy("JAY"), toy("MOM")
    its, please, reach, poor = cues[0], cues[1], cues[2], cues[3]
    a = card([("Mom, it's Kai!", 0.19, PURPLE)], (-0.5, 1.2, 3.45), 1.6)
    b = card([("please, I'm freezing!", 0.17, PURPLE)], (-0.4, 1.2, 3.0), 1.6)
    under = under_front()
    cam = lens(3.8)
    cam.data.lens = 38
    for f in range(1, frames + 1):
        t = f / FPS
        go = ramp(t, reach, reach + 0.9)
        x, y = MOM_AT[0] + (-0.1 - MOM_AT[0]) * go, MOM_AT[1] + (0.95 - MOM_AT[1]) * go
        stand(mum, f, x, y, face=face_to(x, y, *KNOB), t=t, step=1.0 if 0 < go < 1 else 0.0, arms={-1: (-1.7 * go, 0.12, -0.3 * go)})
        face_anim(mum, f, t, env[f - 1] if t >= poor else 0.0, wide=0.1)
        jay_stands(jay, f, t, face=-1.0, phone_at=0.0, nod=0.1)
        face_anim(jay, f, t, 0.0, wide=0.9, scared=0.9)
        rattle(hinge, f, t, (its + 0.05, its + 0.5, please + 0.1))
        red_under(under, f, 1.0)
        pop(a, f, t, its, stop=please - 0.05)
        pop(b, f, t, please, stop=reach - 0.05)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.9, -7.8, 2.3), (0.4, -6.2, 2.1), u), mix((-0.2, 0.8, 1.7), (-0.1, 1.0, 1.7), u))


# ---- 6: the question under the door ----------------------------------------------------------------------------------------
def question(frames, env, cues):
    hall(warm=0.55, opened=0.0)
    jay, mum = toy("JAY"), toy("MOM")
    no, rule, idea, wrote, asked = cues[0], cues[1], cues[2], cues[3], cues[4]
    stop = word("MOM, NO!", (-0.1, -0.4, 3.4), no, frames, 0.32, YELLOW, stop=rule - 0.05, drift=0.03)
    law = card([("SAY YES", 0.19, WHITE), ("IT COMES IN", 0.22, RED)], (0.1, -0.4, 3.4), 1.6)
    bulb = card([("I HAD AN IDEA", 0.17, YELLOW)], (0.1, -0.4, 3.35), 1.6)
    ask_card = card([("what did I give you", 0.14, WHITE), ("the day you moved?", 0.16, GREEN)], (0.1, -0.4, 3.4), 1.8)
    note = box((0, 0, 0), (0.42, 0.3, 0.025), mat("note", (240, 236, 214), rough=0.9, coat=0), 0.01)
    under = under_front()
    cam = lens(3.8)
    cam.data.lens = 38
    for f in range(1, frames + 1):
        t = f / FPS
        slide = ramp(t, wrote + 0.3, wrote + 1.1)
        stand(mum, f, -0.05, 0.55, face=face_to(-0.05, 0.55, 0.45, -0.4) * ramp(t, no, no + 0.4), t=t)
        face_anim(mum, f, t, 0.0, wide=0.2)
        stand(jay, f, 0.55, 0.0, face=-0.5 + 1.0 * ramp(t, no, no + 0.3), t=t, hop=0.1 * math.sin(PI * ramp(t, no, no + 0.4)))
        face_anim(jay, f, t, env[f - 1] if t < idea else 0.0, wide=0.8, scared=0.9 - 0.4 * ramp(t, idea, idea + 0.4))
        key(note, f, loc=(0.4 - 0.9 * slide, 0.3 + 1.7 * slide, 0.03), scale=(1, 1, 1) if t >= wrote else (0.001,) * 3)
        red_under(under, f, 1.0)
        pop(law, f, t, rule, stop=idea - 0.05)
        pop(bulb, f, t, idea, stop=wrote - 0.05)
        pop(ask_card, f, t, asked)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.5, -7.8, 2.4), (0.2, -6.4, 2.2), u), mix((-0.1, 0.8, 1.2), (-0.1, 1.2, 1.0), u))


# ---- 7: the answer ----------------------------------------------------------------------------------------------------------------------------
def marble(frames, env, cues):
    hall(warm=0.55, opened=0.0)
    jay = toy("JAY")
    came, writing, red, right = cues[0], cues[1], cues[2], cues[3]
    note = box((0, 0, 0), (0.5, 0.36, 0.025), mat("note", (240, 236, 214), rough=0.9, coat=0), 0.01)
    ball = sphere((0, 0, 0), (0.07,) * 3, mat("marble", (255, 40, 40), rough=0.1, emit=2.0))
    hand = card([("perfect handwriting", 0.15, WHITE)], (0.1, -0.4, 3.2), 1.7)
    answer = card([("A RED MARBLE", 0.24, RED)], (0.1, -0.4, 3.4), 1.7)
    verdict = card([("IT WAS", 0.18, WHITE), ("RIGHT", 0.34, RED)], (0.1, -0.4, 3.3), 1.5)
    under = under_front()
    cam = lens(3.8)
    cam.data.lens = 40
    for f in range(1, frames + 1):
        t = f / FPS
        slide = ramp(t, came, came + 0.8)
        key(note, f, loc=(-0.2 + 0.7 * slide, 1.9 - 1.5 * slide, 0.03 + 0.0 * slide), rot=(0, 0, 0.3 * slide), scale=(1, 1, 1) if t >= came else (0.001,) * 3)
        key(ball, f, loc=(0.35, 0.55, 0.09), scale=(1, 1, 1) if t >= red else (0.001,) * 3)
        jay_stands(jay, f, t, x=0.9, y=-0.4, face=-0.3, nod=0.1)
        face_anim(jay, f, t, 0.0, wide=0.4 + 0.6 * ramp(t, red, right), scared=0.7)
        red_under(under, f, 1.0)
        pop(hand, f, t, writing, stop=red - 0.05)
        pop(answer, f, t, red, stop=right - 0.05)
        pop(verdict, f, t, right)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((1.6, -5.6, 2.3), (0.9, -3.8, 1.5), u), mix((0.4, 0.6, 0.6), (0.4, 0.5, 0.35), u))


# ---- 8: only two people knew ----------------------------------------------------------------------------------------------------
def secret(frames, env, cues):
    hall(warm=0.5, opened=0.0)
    jay = toy("JAY")
    phone_in_hand(jay)
    whisper, never, one, how = cues[0], cues[1], cues[2], cues[3]
    a = card([("I NEVER TOLD", 0.17, GREEN), ("ANYONE", 0.24, GREEN), ("about the marble", 0.13, WHITE)], (0.2, -0.4, 3.5), 1.7)
    b = card([("NOT ONE", 0.2, RED), ("PERSON", 0.26, RED)], (0.2, -0.4, 3.35), 1.5)
    c = card([("HOW DOES", 0.17, WHITE), ("IT KNOW?", 0.28, RED)], (0.2, -0.4, 3.35), 1.6)
    under = under_front()
    cam = lens(3.8)
    cam.data.lens = 38
    for f in range(1, frames + 1):
        t = f / FPS
        jay_stands(jay, f, t, face=-0.8, phone_at=0.0, nod=0.1)
        face_anim(jay, f, t, env[f - 1] if t >= how else 0.0, wide=0.5 + 0.5 * ramp(t, never, how), scared=0.9)
        red_under(under, f, 1.0)
        pop(a, f, t, never, stop=one - 0.05)
        pop(b, f, t, one, stop=how - 0.05)
        pop(c, f, t, how)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.8, -6.0, 2.0), (0.6, -4.6, 1.9), u), mix((0.1, 0.9, 1.7), (0.2, 0.8, 1.75), u))


# ---- 9: two voices -----------------------------------------------------------------------------------------------------------------------
def both(frames, env, cues):
    hinge = hall(warm=0.45, opened=0.0)
    jay = toy("JAY")
    phone_in_hand(jay)
    phone_, door_, same, words, time_ = cues[0], cues[1], cues[2], cues[3], cues[4]
    from_phone = card([("Jay, it's me", 0.2, GREEN)], (1.15, -0.5, 2.55), 1.4)
    from_door = card([("Jay, it's me", 0.2, PURPLE)], (-0.7, 1.2, 3.4), 1.5)
    same_card = card([("SAME VOICE", 0.2, WHITE), ("SAME WORDS", 0.2, WHITE)], (0.1, -0.5, 3.45), 1.6)
    now = card([("AT THE", 0.17, WHITE), ("SAME TIME", 0.28, RED)], (0.1, -0.5, 3.4), 1.6)
    under = under_front()
    cam = lens(3.8)
    cam.data.lens = 38
    for f in range(1, frames + 1):
        t = f / FPS
        look = math.sin(2.4 * t) * ramp(t, door_, same)
        jay_stands(jay, f, t, face=-0.9 + 0.7 * ramp(t, door_, door_ + 0.4) + 0.2 * look, phone_at=0.0, nod=0.1)
        face_anim(jay, f, t, 0.0, wide=0.8, scared=0.9)
        rattle(hinge, f, t, (door_ + 0.1, time_ + 0.1))
        red_under(under, f, ramp(t, door_ - 0.2, door_))
        pop(from_phone, f, t, phone_, stop=same - 0.05)
        pop(from_door, f, t, door_, stop=same - 0.05)
        pop(same_card, f, t, same, stop=time_ - 0.05)
        pop(now, f, t, time_)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.9, -7.2, 2.2), (0.5, -6.0, 2.1), u), mix((-0.1, 0.9, 1.7), (0.0, 0.9, 1.7), u))


# ---- 10: which one -----------------------------------------------------------------------------------------------------------------------
def end(frames, env, cues):
    hinge = hall(warm=0.4, opened=0.0)
    jay, mum = toy("JAY"), toy("MOM")
    phone_in_hand(jay)
    looked, two, tell, which, follow_ = cues[0], cues[1], cues[2], cues[3], cues[4]
    line = card([("TWO KAIS", 0.2, WHITE), ("ONE IS LYING", 0.2, RED)], (0.1, -0.5, 3.45), 1.6)
    under = under_front()
    for body, x, z, at in (("KAI?", -0.7, 3.3, which), ("KAI?", 0.35, 3.0, which + 0.45)):
        word(body, (x, 1.7, z), at, frames, 0.34, PURPLE, stop=follow_ - 0.05, drift=0.02)
    for body, z, size, colour, wait in (("FOLLOW", 3.5, 0.34, YELLOW, 0.0), ("FOR PART 5", 3.05, 0.27, WHITE, 0.2)):
        word(body, (0.1, -0.5, z), follow_ + wait, frames, size, colour, drift=0.012, tilt=0.04)
    cam = lens(3.8)
    cam.data.lens = 36
    for f in range(1, frames + 1):
        t = f / FPS
        turn = ramp(t, looked, looked + 0.6)
        stand(mum, f, -0.7, -0.5, face=mix((face_to(-0.7, -0.5, *KNOB),), (0.55,), turn)[0], t=t)
        face_anim(mum, f, t, 0.0, wide=0.4, scared=0.4)
        jay_stands(jay, f, t, x=0.45, y=-0.5, face=-0.5 + 0.2 * math.sin(1.6 * t), phone_at=0.0, nod=0.1)
        face_anim(jay, f, t, env[f - 1] if tell <= t < which - 0.05 else 0.0, wide=0.8, scared=0.9)
        rattle(hinge, f, t, (which + 0.05, which + 0.5))
        red_under(under, f, ramp(t, two - 0.5, two))
        pop(line, f, t, two, stop=which - 0.05)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.5, -8.0, 2.3), (0.2, -6.8, 2.1), u), mix((-0.1, 0.4, 1.6), (-0.1, 0.8, 1.7), u))
        screen_dark(cam, f, t >= frames / FPS - 0.12)


SHOTS = {"freeze": freeze, "call": call, "learns": learns, "mom": mom_down, "handle": handle, "paper": question, "marble": marble,
         "secret": secret, "both": both, "end": end}


run()
