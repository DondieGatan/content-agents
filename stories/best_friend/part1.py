"""Runs inside Blender: the nine shots of part 1, "My best friend quit 2 years ago".
blender -b --factory-startup --python part1.py -- job.json"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
WORLD = os.path.join(HERE, "world.py")
exec(compile(open(WORLD, encoding="utf-8").read(), WORLD, "exec"))   # the cast, the places and run()

# ---- 1: the invite --------------------------------------------------------------------------------------------------------
def invite(frames, env, cues):
    bedroom()
    jay = toy("JAY")
    phone_in_hand(jay)
    text3d("3:00 AM", 0.26, (255, 80, 80), 2.2, None, (1.05, 2.12, 3.25))
    note = card([("GAME INVITE", 0.13, GREY), ("Kai", 0.3, WHITE), ("last online:", 0.14, GREY), ("2 YEARS AGO", 0.2, RED)],
                (-0.42, -0.55, 2.5), 1.55)
    join = card([("JOIN", 0.2, GREEN)], (-0.42, -0.55, 1.52), 0.8)
    sent = cues[1]
    light("POINT", (0.55, -1.0, 1.15), 14, (0.55, 0.75, 1.0), shadow_soft_size=0.2)
    cam = lens(4.0)
    for f in range(1, frames + 1):
        t = f / FPS
        wow = ramp(t, sent, sent + 0.3)
        stand(jay, f, 0.58, -0.35, face=-0.2, t=t, arms=HOLD, nod=0.28 - 0.3 * wow, look=-0.2 * wow, hop=0.07 * math.sin(PI * ramp(t, sent + 1.6, sent + 1.95)))
        face_anim(jay, f, t, 0.0, wide=0.2 + 0.8 * wow, scared=0.4 + 0.5 * wow)
        pop(note, f, t, 0.05, base=1.0 + 0.04 * math.sin(7 * t) * (1 if sent < t < sent + 2 else 0))
        pop(join, f, t, sent + 1.6, base=1.0 + 0.07 * math.sin(8 * t))
        push = ramp(t, 0.0, frames / FPS)
        aim(cam, f, (0.2 - 0.2 * push, -8.2 + 1.0 * push, 2.35), (0.0, -0.3, 1.75))


# ---- 2: how it used to be -------------------------------------------------------------------------------------------------
def memory(frames, env, cues):
    field(True)
    pieces = treehouse(0.35, 2.4, False)
    jay, friend = toy("JAY"), kai()
    name, _ = tag([("Kai", 0.0, 0.18, GREEN)], 0.56)
    built, away, never = cues[1], cues[2], cues[3]
    offline = card([("Kai", 0.17, WHITE), ("OFFLINE", 0.22, GREY)], (0.95, -0.5, 1.75), 1.1)
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        for i, p in enumerate(pieces):
            at = built + 0.07 * i - 0.2
            u = ramp(t, at, at + 0.2)
            key(p, f, scale=tuple(max(u, 0.001) * s for s in (1, 1, 1)))
        going = ramp(t, away, never)
        party = 1 - ramp(t, away - 0.2, away + 0.1)
        jump = abs(math.sin(6.5 * t)) * 0.16 * party
        wave = ramp(t, away + 0.1, away + 0.4)
        stand(jay, f, -0.7, -0.5, face=0.3 + 0.7 * wave, t=t, hop=jump, look=0.2,
              arms={1: mix((-0.3, -2.0 * party, -0.2), (-0.3, -2.4, -0.4 + 0.4 * math.sin(11 * t)), wave), -1: mix((-0.3, 2.0 * party, -0.2), REST[-1], wave)})
        face_anim(jay, f, t, 0.3 * party, wide=0.3 * party, scared=0.7 * ramp(t, never, never + 0.3))
        kx, ky = 0.45 + 1.0 * going, -0.5 + 1.6 * going
        gone = 1 - ramp(t, never, never + 0.25)
        stand(friend, f, kx, ky, face=-0.3 + 2.8 * ramp(t, away, away + 0.35), t=t, hop=abs(math.sin(6.5 * t + 1.2)) * 0.16 * party,
              step=0.8 if away + 0.3 < t < never else 0.0,
              arms={1: (-0.3, -2.0 * party, -0.2), -1: (-0.3, 2.0 * party, -0.2)} if party > 0.5 else None)
        face_anim(friend, f, t, 0.3 * party)
        key(friend["root"], f, scale=(max(SIZE * gone, 0.001),) * 3)
        key(name, f, loc=(kx, ky, 2.05), scale=(max(gone, 0.001),) * 3)
        pop(offline, f, t, never + 0.1)
        push = ramp(t, 0.0, frames / FPS)
        aim(cam, f, (0.25 - 0.25 * push, -11.6 + 1.2 * push, 3.3), (0.1, 0.6, 1.75))


# ---- 3: join --------------------------------------------------------------------------------------------------------------
def join(frames, env, cues):
    field(False)
    treehouse(0.1, 2.4, True)
    jay = toy("JAY")
    button = card([("JOIN", 0.34, GREEN)], (0.0, -1.5, 2.2), 1.2)
    pressed, dark = cues[1] + 0.35, cues[2]
    cam = lens(3.2)
    for f in range(1, frames + 1):
        t = f / FPS
        walking = ramp(t, dark - 0.2, dark + 0.1) * (1 - ramp(t, dark + 2.6, dark + 3.0))
        go = ramp(t, dark - 0.2, dark + 2.9)
        y = -1.3 + 2.2 * go
        stare = ramp(t, dark + 2.9, dark + 3.3)
        stand(jay, f, -0.55 + 0.1 * go, y, face=PI - 0.45, t=t, step=walking, nod=-0.3 * stare, look=0.5 * (1 - ramp(t, 0.2, 1.2)) * math.sin(5 * t))
        face_anim(jay, f, t, 0.0, scared=0.6)
        squish = 1 - 0.2 * math.sin(PI * ramp(t, pressed, pressed + 0.25))
        pop(button, f, t, 0.1, stop=pressed + 0.5, base=squish)
        u = ramp(t, dark, dark + 3.6)
        aim(cam, f, mix((-0.2, -10.8, 2.6), (0.05, -8.4, 2.2), u), mix((-0.1, 0.3, 1.8), (0.0, 2.2, 2.6), u))


# ---- 4: facing the wall ---------------------------------------------------------------------------------------------------
def figure(frames, env, cues):
    lamp = inside()
    jay, friend = toy("JAY"), kai("FAKE")
    red_eyes(friend)
    hoodie, phones, still = cues[1], cues[2], cues[3]
    cam = lens(3.2)
    for f in range(1, frames + 1):
        t = f / FPS
        stand(jay, f, -0.8, -0.7, face=2.35, t=t, nod=0.04)
        face_anim(jay, f, t, 0.0, wide=0.5, scared=0.5)
        stand(friend, f, 0.35, 1.15, face=PI, t=0.0)
        lamp.data.energy = 85 * (1.0 if int(t * 7) % 11 else 0.45)
        lamp.data.keyframe_insert("energy", frame=f)
        push = ramp(t, 0.0, hoodie)
        if t < hoodie:
            loc, to = (-0.2, -8.2 + 0.6 * push, 2.7), (-0.15, 0.4, 1.45)
        elif t < phones:
            loc, to = (0.5, -3.4, 1.4), (0.35, 1.15, 0.95)
        elif t < still:
            loc, to = (0.7, -2.6, 2.1), (0.35, 1.15, 1.55)
        else:
            u = ramp(t, still, frames / FPS)
            loc, to = (0.1, -7.2 + 1.1 * u, 2.5), (0.05, 0.7, 1.45)
        aim(cam, f, loc, to)


# ---- 5: the secret move ---------------------------------------------------------------------------------------------------
def secret(frames, env, cues):
    inside()
    jay, friend = toy("JAY"), kai("FAKE")
    red_eyes(friend)
    answer, move, nobody, closer = cues[1], cues[2], cues[3], cues[4]
    ask = card([("is that you?", 0.17, WHITE)], (-0.62, -0.85, 2.22), 1.25)
    one, two, spin = move + 0.05, move + 0.45, move + 0.85
    for body, x, z, at, colour in (("JUMP!", -0.15, 2.45, one, YELLOW), ("JUMP!", 0.75, 2.75, two, YELLOW), ("SPIN!", 0.3, 3.15, spin, GREEN)):
        word(body, (x, 0.7, z), at, frames, 0.3, colour, stop=nobody + 0.5, drift=0.02)
    cam = lens(3.2)
    for f in range(1, frames + 1):
        t = f / FPS
        hope = ramp(t, nobody, nobody + 0.4)
        walk = ramp(t, closer, closer + 0.3) * (1 - ramp(t, frames / FPS - 0.2, frames / FPS))
        go = ramp(t, closer, frames / FPS)
        stand(jay, f, -0.78 + 0.45 * go, -0.6 + 0.7 * go, face=2.35, t=t, step=walk,
              arms=HOLD if answer > t else None, hop=0.05 * math.sin(PI * ramp(t, spin + 0.5, spin + 0.8)))
        face_anim(jay, f, t, 0.0, wide=0.5, scared=0.6 * (1 - hope))
        hop = 0.28 * (math.sin(PI * ramp(t, one, one + 0.36)) + math.sin(PI * ramp(t, two, two + 0.36)) + 0.6 * math.sin(PI * ramp(t, spin, spin + 0.6)))
        stand(friend, f, 0.4, 1.15, face=PI + 2 * PI * ramp(t, spin, spin + 0.6), t=0.0, hop=hop)
        pop(ask, f, t, 0.15, stop=move - 0.1)
        push = ramp(t, 0.0, frames / FPS)
        aim(cam, f, (-0.1, -7.6 + 1.2 * push, 2.6), (-0.05, 0.4, 1.55))


# ---- 6: the name ----------------------------------------------------------------------------------------------------------
def name(frames, env, cues):
    lamp = inside()
    jay, friend = toy("JAY"), kai("FAKE")
    red_eyes(friend)
    not_kai, one = cues[1], cues[2]
    board, words = tag([("Ka", -0.055, 0.2, WHITE), ("1", 0.145, 0.2, WHITE)], 0.58)
    red_one = text3d("1", 0.2, RED, 3.0, board, (0.145, -0.047, 0))
    alarm = light("POINT", (0.4, -0.2, 2.5), 0, (1.0, 0.05, 0.05), shadow_soft_size=0.3)
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        stand(jay, f, -0.55, -0.1, face=2.35, t=t)
        face_anim(jay, f, t, 0.0, wide=0.8, scared=1.0)
        stand(friend, f, 0.4, 1.15, face=PI, t=0.0)
        bang = ramp(t, one, one + 0.2)
        key(board, f, loc=(0.4, 1.0, 2.08), scale=(max(ramp(t, 0.7, 0.95), 0.001) * (1 + 0.1 * bang),) * 3)
        key(words[1], f, scale=(0.001,) * 3 if bang > 0.5 else (1, 1, 1))
        pulse = 1.55 + 0.25 * math.sin(10 * t)
        key(red_one, f, scale=(pulse,) * 3 if bang > 0.5 else (0.001,) * 3)
        alarm.data.energy = 110 * bang * (0.6 + 0.4 * math.sin(14 * t))
        alarm.data.keyframe_insert("energy", frame=f)
        lamp.data.energy = 85 * (1 - 0.7 * bang)
        lamp.data.keyframe_insert("energy", frame=f)
        u = ramp(t, 0.4, not_kai + 0.4)
        v = ramp(t, one - 0.1, one + 0.25)
        loc = mix((0.0, -7.0, 2.5), (0.3, -3.9, 2.3), u)
        loc = mix(loc, (0.45, -2.2, 2.2), v)
        to = mix((0.1, 0.8, 1.55), (0.4, 1.0, 1.92), u)
        aim(cam, f, loc, to)


# ---- 7: the real Kai ------------------------------------------------------------------------------------------------------
def phone(frames, env, cues):
    bedroom()
    jay = toy("JAY")
    phone_in_hand(jay)
    real, never, leave, face = cues[1], cues[2], cues[3], cues[4]
    head = card([("Kai  (the real one)", 0.13, GREEN)], (-0.5, -0.55, 3.0), 1.52)
    first = card([("I never invited you.", 0.14, WHITE)], (-0.5, -0.55, 2.55), 1.52)
    second = card([("LEAVE. NOW.", 0.2, RED)], (-0.5, -0.55, 2.08), 1.52)
    third = card([("don't let it", 0.14, WHITE), ("see your face", 0.14, WHITE)], (-0.5, -0.55, 1.46), 1.52)
    light("POINT", (0.6, -1.0, 1.15), 14, (0.55, 0.75, 1.0), shadow_soft_size=0.2)
    cam = lens(4.0)
    for f in range(1, frames + 1):
        t = f / FPS
        buzz = 0.012 * math.sin(70 * t) if t < real else 0.0
        fear = ramp(t, never, never + 0.3)
        stand(jay, f, 0.75, -0.35, face=-0.28, t=t, arms=HOLD, nod=0.25 - 0.2 * fear, shake=buzz + 0.008 * math.sin(40 * t) * ramp(t, face, face + 0.4))
        face_anim(jay, f, t, 0.45 * ramp(t, face, face + 0.3), wide=0.4 + 0.6 * fear, scared=1.0)
        pop(head, f, t, real)
        pop(first, f, t, never)
        pop(second, f, t, leave, base=1.0 + 0.06 * math.sin(16 * t))
        pop(third, f, t, face)
        push = ramp(t, 0.0, frames / FPS)
        aim(cam, f, (0.2, -8.6 + 0.7 * push, 2.35), (0.1, -0.3, 1.85))


# ---- 8: it turns around ---------------------------------------------------------------------------------------------------
def turn(frames, env, cues):
    lamp = inside()
    friend = kai("FAKE")
    red_eyes(friend)
    slow, smiling, smash = cues[1], cues[2], cues[3]
    alarm = light("POINT", (-0.9, -0.8, 1.0), 25, (1.0, 0.05, 0.05), shadow_soft_size=0.3)
    leave = card([("LEAVE", 0.2, RED)], (0.4, -0.1, 1.0), 0.9)
    end = frames / FPS
    black = min(smash + 1.35, end - 0.35)
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        u = ramp(t, slow, smiling - 0.1)
        wide = ramp(t, smiling, smiling + 0.35)
        stand(friend, f, 0.4, 1.15, face=PI * (1 - u), t=0.0, nod=0.12 * wide)
        face_anim(friend, f, t, 0.0, wide=0.35 * wide, scared=-0.9)
        grin(friend, f, wide)
        lamp.data.energy = 85 * (0.25 if (u > 0.2 and int(t * 11) % 4 == 0) else 0.7)
        lamp.data.keyframe_insert("energy", frame=f)
        alarm.data.energy = 25 + 70 * wide
        alarm.data.keyframe_insert("energy", frame=f)
        hit = abs(math.sin(14 * (t - smash))) if smash + 0.2 < t < black else 0.0
        pop(leave, f, t, smash, base=1.0 - 0.22 * hit)
        push = ramp(t, smiling, smash)
        back = ramp(t, smash - 0.1, smash + 0.2)
        loc = mix(mix((0.3, -5.6, 2.0), (0.4, -2.6, 1.75), push), (0.4, -4.6, 1.8), back)
        to = mix(mix((0.4, 1.15, 1.35), (0.4, 1.15, 1.45), push), (0.4, 1.0, 1.2), back)
        aim(cam, f, loc, to)
        screen_dark(cam, f, t >= black)


# ---- 9: it followed ------------------------------------------------------------------------------------------------------
def follow(frames, env, cues):
    hinge = bedroom()
    jay = toy("JAY")
    phone_in_hand(jay)
    visitor = kai("FAKE")
    red_eyes(visitor)
    says, would, part_two = cues[1], cues[2], cues[3]
    note = card([("your new friend", 0.16, WHITE), ("is following you", 0.16, RED)], (0.05, -0.55, 2.65), 1.7)
    for body, z, size, colour, wait in (("FOLLOW", 3.05, 0.38, YELLOW, 0.0), ("FOR PART 2", 2.58, 0.34, WHITE, 0.2)):
        word(body, (-0.12, -0.9, z), part_two + wait, frames, size, colour, drift=0.015, tilt=0.04)
    light("POINT", (0.6, -1.0, 1.15), 14, (0.55, 0.75, 1.0), shadow_soft_size=0.2)
    eyes_light = light("POINT", (-0.95, 1.9, 1.9), 0, (1.0, 0.1, 0.1), shadow_soft_size=0.3)
    cam = lens(4.5)
    for f in range(1, frames + 1):
        t = f / FPS
        heard = ramp(t, would - 0.5, would - 0.1)
        opens = ramp(t, would, would + 1.0)
        stand(jay, f, 0.75, -0.5, face=-0.25 - 1.5 * heard, t=t, arms=HOLD, nod=0.22 * (1 - heard), shake=0.006 * math.sin(38 * t) * heard)
        face_anim(jay, f, t, 0.4 * heard, wide=0.9, scared=1.0)
        key(hinge, f, rot=(0, 0, 1.7 * opens))
        stand(visitor, f, -0.95, 2.85, face=0.1, t=0.0, nod=0.12)
        face_anim(visitor, f, t, 0.0, scared=-0.9)
        grin(visitor, f, 1.0)
        eyes_light.data.energy = 30 * opens
        eyes_light.data.keyframe_insert("energy", frame=f)
        pop(note, f, t, says, stop=part_two - 0.2)
        u = ramp(t, says + 1.6, would + 0.9)
        aim(cam, f, mix((0.2, -8.4, 2.35), (-0.15, -8.0, 2.2), u), mix((0.1, -0.2, 1.75), (-0.3, 0.6, 1.7), u))
        screen_dark(cam, f, t < 0.35)


SHOTS = {"invite": invite, "memory": memory, "join": join, "figure": figure, "secret": secret, "name": name, "phone": phone,
         "turn": turn, "follow": follow}


run()
