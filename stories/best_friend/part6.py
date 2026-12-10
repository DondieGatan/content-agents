"""Runs inside Blender: the ten shots of part 6, "Take back the yes".
blender -b --factory-startup --python part6.py -- job.json"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
WORLD = os.path.join(HERE, "world.py")
exec(compile(open(WORLD, encoding="utf-8").read(), WORLD, "exec"))   # the cast, the places and run()

MOM_LOOK = dict(shirt=(232, 120, 150), pants=(80, 70, 118), hair=(70, 40, 28), style="long", outfit="stripe")
CAST.update({"MOM": dict(MOM_LOOK)})
NIGHT_FILE = os.path.join(HERE, "night.py")
exec(compile(open(NIGHT_FILE, encoding="utf-8").read(), NIGHT_FILE, "exec"))   # the hall and the tools the later parts share

KNOB = (0.07, 1.95)
DOOR_AT = (-0.2, 0.95)         # where someone stands to open the front door
KAI_AT = (-0.35, -0.3)
RAISED = {1: (-1.5, -0.1, -0.55)}       # the phone lifted up to look into


def phone_off(f, amount):
    """The phone screen going dark (1 = dark)."""
    p = bpy.data.materials["glow"].node_tree.nodes.get("Principled BSDF")
    p.inputs["Emission Strength"].default_value = 3.0 * (1.0 - amount)
    p.inputs["Emission Strength"].keyframe_insert("default_value", frame=f)


def smoke(start_at, frames, origin, goal, n=26, size=0.15):
    """Red smoke pouring from the screen to the door and out into the night."""
    glow = mat("redsmoke", (235, 0, 0), emit=0.9)
    for i in range(n):
        o = box(origin, (size,) * 3, glow, 0.04)
        delay, wob = start_at + i * 0.055, (i * 2.399) % 6.28
        for f in range(1, frames + 1):
            u = (f / FPS - delay) / 1.5
            if u < 0 or u > 1.0:
                key(o, f, loc=origin, scale=(0.001,) * 3)
                continue
            k = ramp(u, 0.0, 1.0)
            key(o, f, loc=(origin[0] + (goal[0] - origin[0]) * k + 0.18 * math.sin(7 * u + wob),
                           origin[1] + (goal[1] - origin[1]) * k, origin[2] + (goal[2] - origin[2]) * k + 0.2 * math.sin(5 * u + wob)),
                rot=(6 * u, 4 * u, 5 * u), scale=(max(math.sin(PI * u), 0.01) * (1.0 + 0.5 * math.sin(i)),) * 3)


# ---- 1: do not drop it ---------------------------------------------------------------------------------------------------------
def keep(frames, env, cues):
    hall(warm=0.5, opened=0.0)
    jay, friend = jay_with_phone(), kai()
    smiled, grabbed, drop, breaks = cues[0], cues[1], cues[2], cues[3]
    first = card([("DO NOT", 0.17, WHITE), ("DROP IT", 0.28, RED)], (0.1, -0.4, 2.6), 1.4)
    second = card([("IF IT BREAKS", 0.15, WHITE), ("IT GETS OUT", 0.2, RED)], (0.1, -0.4, 2.6), 1.6)
    glow = light("POINT", (0.7, -0.9, 1.8), 30, (1.0, 0.05, 0.05), shadow_soft_size=0.2)
    cam = view()
    for f in range(1, frames + 1):
        t = f / FPS
        grab = ramp(t, grabbed, grabbed + 0.4)
        stand(friend, f, KAI_AT[0] + 0.2 * grab, KAI_AT[1], face=face_to(*KAI_AT, 0.75, -0.3) , t=t,
              arms={1: (-1.2 * grab, 0.15, -0.25 * grab)} if grab else None)
        face_anim(friend, f, t, env[f - 1] if drop <= t < breaks - 0.05 else 0.0, wide=0.6, scared=0.8)
        jay_holds(jay, f, t, x=0.8, y=-0.3, face=-0.9, shake=0.005 * math.sin(40 * t))
        face_anim(jay, f, t, env[f - 1] if t < drop else 0.0, wide=0.7, scared=0.8)
        phone_colour(f, 1.0)
        glow.data.energy = 30 + 10 * math.sin(6 * t)
        glow.data.keyframe_insert("energy", frame=f)
        pop(first, f, t, drop, stop=breaks - 0.05)
        pop(second, f, t, breaks)
        camera_move(cam, f, t, frames, (1.0, -7.4, 2.1), (0.6, -5.8, 2.0), (-0.2, 0.9, 1.7), (0.2, 0.7, 1.75))


# ---- 2: only you can take it back ---------------------------------------------------------------------------------------------------
def fault(frames, env, cues):
    hall(warm=0.45, opened=0.0)
    jay, friend = jay_with_phone(), kai()
    mine, yes_, shook, only = cues[0], cues[1], cues[2], cues[3]
    a = card([("I SAID YES", 0.3, RED)], (0.1, -0.4, 3.4), 1.6)
    b = card([("ONLY THE ONE WHO", 0.15, WHITE), ("SAID YES CAN TAKE", 0.15, WHITE), ("IT BACK", 0.26, GREEN)], (0.1, -0.4, 3.45), 1.8)
    cam = view()
    for f in range(1, frames + 1):
        t = f / FPS
        stand(friend, f, KAI_AT[0], KAI_AT[1], face=face_to(*KAI_AT, 0.8, -0.3), t=t, look=0.5 * math.sin(7 * t) * ramp(t, shook, shook + 0.3)
              * (1 - ramp(t, shook + 1.0, shook + 1.3)))
        face_anim(friend, f, t, env[f - 1] if t >= only else 0.0, wide=0.2, scared=0.3)
        jay_holds(jay, f, t, x=0.8, y=-0.3, face=-0.7, nod=0.25)
        face_anim(jay, f, t, env[f - 1] if t < shook else 0.0, wide=0.3, scared=0.7)
        phone_colour(f, 1.0)
        pop(a, f, t, yes_, stop=shook)
        pop(b, f, t, only)
        camera_move(cam, f, t, frames, (0.9, -6.8, 2.2), (0.5, -5.6, 2.1), (0.2, 0.6, 1.8), (0.2, 0.5, 1.85))


# ---- 3: to its face ----------------------------------------------------------------------------------------------------------------------
def face(frames, env, cues):
    hall(warm=0.4, opened=0.0)
    jay, friend = jay_with_phone(), kai()
    asked, lifted, no, welcome = cues[0], cues[1], cues[2], cues[3]
    stop = word("NO.", (0.3, -0.5, 3.35), no, frames, 0.5, YELLOW, stop=welcome - 0.05, drift=0.03)
    law = card([("YOU ARE", 0.17, WHITE), ("NOT WELCOME", 0.22, RED), ("HERE", 0.17, WHITE)], (0.3, -0.5, 3.4), 1.6)
    glow = light("POINT", (0.7, -1.0, 1.9), 40, (1.0, 0.05, 0.05), shadow_soft_size=0.2)
    cam = view()
    for f in range(1, frames + 1):
        t = f / FPS
        up = ramp(t, lifted, lifted + 0.7)
        stand(friend, f, KAI_AT[0], KAI_AT[1], face=face_to(*KAI_AT, 0.8, -0.3), t=t)
        face_anim(friend, f, t, env[f - 1] if t < lifted - 0.1 else 0.0, wide=0.4, scared=0.5)
        stand(jay, f, 0.8, -0.3, face=-0.5 - 0.6 * up, t=t, arms={1: mix(HOLD[1], RAISED[1], up)})
        face_anim(jay, f, t, env[f - 1] if t >= no else 0.0, wide=0.2, scared=0.1)
        phone_colour(f, 1.0)
        glow.data.energy = 40 + 25 * up
        glow.data.keyframe_insert("energy", frame=f)
        pop(law, f, t, welcome)
        camera_move(cam, f, t, frames, (1.1, -6.4, 2.1), (0.8, -4.6, 2.2), (0.0, 0.6, 1.8), (0.6, -0.4, 2.1))


# ---- 4: the eyes laugh ----------------------------------------------------------------------------------------------------------------
def laugh(frames, env, cues):
    hall(warm=0.3, opened=0.0)
    jay, friend = jay_with_phone(), kai()
    laughed, voice_, itsme, noonly, inside = cues[0], cues[1], cues[2], cues[3], cues[4]
    screen, eyes = big_phone()
    screen.location = (0.1, -0.8, 4.0)
    a = card([("JAY, IT'S ME", 0.2, RED)], (0.1, -0.5, 2.85), 1.5)
    b = card([("A NO ONLY WORKS", 0.14, WHITE), ("ON A DOOR", 0.2, RED)], (0.1, -0.5, 2.85), 1.6)
    c = card([("AND I AM", 0.17, WHITE), ("ALREADY INSIDE", 0.2, RED)], (0.1, -0.5, 2.85), 1.6)
    glow = light("POINT", (0.6, -1.0, 2.2), 45, (1.0, 0.05, 0.05), shadow_soft_size=0.25)
    cam = view()
    for f in range(1, frames + 1):
        t = f / FPS
        stand(friend, f, -1.0, -0.2, face=face_to(-1.0, -0.2, 0.6, -0.4), t=t)
        face_anim(friend, f, t, 0.0, wide=0.8, scared=0.9)
        jay_holds(jay, f, t, x=0.7, y=-0.3, face=-0.5, shake=0.006 * math.sin(33 * t), nod=0.1)
        face_anim(jay, f, t, 0.0, wide=0.9, scared=0.9)
        phone_colour(f, 1.0)
        pop(screen, f, t, laughed, base=0.9)
        for eye in eyes:
            key(eye, f, scale=tuple(v * (1.0 + 0.12 * math.sin(14 * t) * ramp(t, laughed, laughed + 0.3)) for v in (0.16, 0.03, 0.1)))
        glow.data.energy = 45 + 20 * math.sin(9 * t)
        glow.data.keyframe_insert("energy", frame=f)
        pop(a, f, t, itsme, stop=noonly - 0.05)
        pop(b, f, t, noonly, stop=inside - 0.05)
        pop(c, f, t, inside)
        camera_move(cam, f, t, frames, (0.9, -7.6, 2.5), (0.5, -6.4, 2.45), (-0.2, 0.2, 2.3), (0.0, 0.2, 2.45))


# ---- 5: Mom comes down -----------------------------------------------------------------------------------------------------------------
def mom(frames, env, cues):
    hall(warm=0.55, opened=0.0)
    jay, friend, mum = jay_with_phone(), kai(), toy("MOM")
    came, who, hungry, voice_, here = cues[0], cues[1], cues[2], cues[3], cues[4]
    a = card([("who are you", 0.16, WHITE), ("talking to?", 0.16, WHITE)], (-0.8, -0.5, 3.4), 1.5)
    b = card([("Mom, I'm hungry", 0.15, RED)], (0.45, -0.5, 3.1), 1.6)
    c = card([("COME HERE", 0.22, RED)], (0.5, -0.5, 3.1), 1.4)
    cam = view()
    for f in range(1, frames + 1):
        t = f / FPS
        walk = ramp(t, came, who + 0.4)
        x = -2.8 + 1.7 * walk + 0.2 * ramp(t, hungry, here + 1.0)
        stand(mum, f, x, -0.8, face=0.9 - 0.4 * walk, t=t, step=1.0 if 0 < walk < 1 else 0.0)
        face_anim(mum, f, t, env[f - 1] if who <= t < hungry - 0.05 else 0.0, wide=0.1, scared=-0.4)
        stand(friend, f, -0.05, 0.3, face=face_to(-0.05, 0.3, 0.7, -0.3), t=t)
        face_anim(friend, f, t, 0.0, wide=0.7, scared=0.9)
        jay_holds(jay, f, t, x=0.9, y=-0.3, face=-0.8, nod=0.1)
        face_anim(jay, f, t, 0.0, wide=0.6, scared=0.8)
        phone_colour(f, 1.0)
        pop(a, f, t, who, stop=hungry - 0.05)
        pop(b, f, t, hungry, stop=here - 0.05)
        pop(c, f, t, here)
        camera_move(cam, f, t, frames, (0.4, -8.4, 2.3), (0.2, -7.0, 2.2), (-0.3, 0.3, 1.7), (-0.1, 0.4, 1.75))


# ---- 6: one idea left ---------------------------------------------------------------------------------------------------------------------
def idea(frames, env, cues):
    hall(warm=0.5, opened=0.0)
    jay, friend, mum = jay_with_phone(), kai(), toy("MOM")
    stepped, left, door_, open_ = cues[0], cues[1], cues[2], cues[3]
    a = card([("ONE IDEA", 0.2, YELLOW), ("LEFT", 0.3, YELLOW)], (0.3, -0.5, 3.4), 1.4)
    b = card([("IF IT NEEDS A DOOR", 0.14, WHITE), ("GIVE IT ONE", 0.22, GREEN)], (0.3, -0.5, 3.4), 1.8)
    cam = view()
    for f in range(1, frames + 1):
        t = f / FPS
        run = ramp(t, open_, open_ + 0.9)
        x, y = -0.2 + (DOOR_AT[0] + 0.2) * run, -0.2 + (DOOR_AT[1] + 0.2) * run
        stand(friend, f, x, y, face=face_to(x, y, *KNOB) if run else face_to(x, y, 0.9, -0.3), t=t, step=1.0 if 0 < run < 1 else 0.0)
        face_anim(friend, f, t, 0.0, wide=0.4, scared=0.5)
        walk = ramp(t, stepped, stepped + 1.2)
        stand(mum, f, -2.0 + 1.0 * walk, -0.5, face=0.6, t=t, step=1.0 if 0 < walk < 1 else 0.0, arms={-1: (-1.0 * walk, 0.12, -0.3 * walk)})
        face_anim(mum, f, t, 0.0, wide=0.1)
        jay_holds(jay, f, t, x=0.9, y=-0.3, face=-0.8 + 0.4 * ramp(t, left, left + 0.4), nod=0.1)
        face_anim(jay, f, t, env[f - 1] if t >= door_ else 0.0, wide=0.5, scared=0.7 - 0.5 * ramp(t, left, left + 0.4))
        phone_colour(f, 1.0)
        pop(a, f, t, left, stop=door_ - 0.05)
        pop(b, f, t, door_)
        camera_move(cam, f, t, frames, (0.6, -8.2, 2.3), (0.3, -7.0, 2.2), (-0.2, 0.5, 1.7), (0.0, 0.6, 1.75))


# ---- 7: the door opens -------------------------------------------------------------------------------------------------------------------
def open_door(frames, env, cues):
    hinge = hall(warm=0.5, opened=0.0)
    jay, friend, mum = jay_with_phone(), kai(), toy("MOM")
    threw, cold, flicker = cues[0], cues[1], cues[2]
    a = card([("THE DOOR", 0.17, WHITE), ("IS OPEN", 0.22, GREEN)], (0.1, -0.4, 3.4), 1.5)
    glow = light("POINT", (0.9, -0.9, 1.8), 40, (1.0, 0.05, 0.05), shadow_soft_size=0.2)
    cam = view()
    for f in range(1, frames + 1):
        t = f / FPS
        key(hinge, f, rot=(0, 0, -1.9 * ramp(t, threw + 0.1, threw + 0.6)))
        stand(friend, f, DOOR_AT[0], DOOR_AT[1], face=face_to(*DOOR_AT, *KNOB), t=t, arms={-1: (-1.7 * ramp(t, threw, threw + 0.3), 0.12, -0.3)})
        face_anim(friend, f, t, 0.0, wide=0.4, scared=0.4)
        stand(mum, f, -1.1, -0.5, face=0.6, t=t, arms={-1: (-1.0, 0.12, -0.3)})
        face_anim(mum, f, t, 0.0, wide=0.1)
        jay_holds(jay, f, t, x=0.9, y=-0.3, face=-0.6, shake=0.01 * math.sin(45 * t) * ramp(t, flicker, flicker + 0.4))
        face_anim(jay, f, t, 0.0, wide=0.9, scared=0.8)
        phone_colour(f, 1.0 if math.sin(30 * t) > -0.4 or t < flicker else 0.35)
        glow.data.energy = 40 + 40 * math.sin(30 * t) * ramp(t, flicker, flicker + 0.2)
        glow.data.keyframe_insert("energy", frame=f)
        pop(a, f, t, threw + 0.6)
        camera_move(cam, f, t, frames, (0.8, -7.8, 2.3), (0.5, -6.6, 2.2), (-0.1, 0.6, 1.7), (0.0, 0.7, 1.8))


# ---- 8: leave ---------------------------------------------------------------------------------------------------------------------------------
def leave(frames, env, cues):
    hall(warm=0.45, opened=-1.9)
    jay, friend, mum = jay_with_phone(), kai(), toy("MOM")
    said, open_, nobody, screamed, poured = cues[0], cues[1], cues[2], cues[3], cues[4]
    word("LEAVE!", (0.3, -0.5, 3.4), said, frames, 0.5, YELLOW, stop=nobody - 0.05, drift=0.03)
    a = card([("NOBODY HERE", 0.17, WHITE), ("SAYS YES", 0.22, RED), ("TO YOU", 0.17, WHITE)], (0.3, -0.5, 3.4), 1.6)
    smoke(poured, frames, (0.55, -0.9, 1.7), (-0.45, 2.6, 1.5))
    glow = light("POINT", (0.6, -1.0, 1.9), 60, (1.0, 0.05, 0.05), shadow_soft_size=0.25)
    cam = view()
    for f in range(1, frames + 1):
        t = f / FPS
        aim_door = face_to(0.8, -0.3, -0.45, 2.4)
        up = ramp(t, said, said + 0.5)
        stand(jay, f, 0.8, -0.3, face=mix((-0.8,), (aim_door,), up)[0], t=t, arms={1: mix(HOLD[1], (-1.45, -0.1, -0.4), up)},
              shake=0.008 * math.sin(40 * t) * ramp(t, screamed, poured))
        face_anim(jay, f, t, env[f - 1] if t < screamed - 0.05 else 0.0, wide=0.4, scared=0.1)
        stand(friend, f, DOOR_AT[0], DOOR_AT[1], face=face_to(*DOOR_AT, 0.8, -0.3), t=t)
        face_anim(friend, f, t, 0.0, wide=0.6, scared=0.5)
        stand(mum, f, -1.1, -0.5, face=0.6, t=t)
        face_anim(mum, f, t, 0.0, wide=0.1)
        phone_colour(f, 1.0)
        glow.data.energy = 60 + 40 * math.sin(26 * t) * ramp(t, screamed, poured) - 55 * ramp(t, poured + 1.2, poured + 2.0)
        glow.data.keyframe_insert("energy", frame=f)
        pop(a, f, t, nobody, stop=screamed - 0.05)
        camera_move(cam, f, t, frames, (0.9, -7.2, 2.3), (0.4, -5.8, 2.2), (-0.1, 0.8, 1.8), (-0.1, 1.0, 1.9))


# ---- 9: it is gone ----------------------------------------------------------------------------------------------------------------------------
def gone(frames, env, cues):
    hall(warm=0.5, opened=-1.9)
    jay, friend, mum = jay_with_phone(), kai(), toy("MOM")
    flew, black, hugged, did = cues[0], cues[1], cues[2], cues[3]
    a = card([("WE DID IT", 0.28, GREEN)], (0.1, -0.5, 3.4), 1.6)
    smoke(0.0, frames, (0.1, -0.2, 1.7), (-0.45, 3.0, 1.9), n=12)
    cam = view()
    for f in range(1, frames + 1):
        t = f / FPS
        hug_ = ramp(t, hugged, hugged + 0.7)
        stand(mum, f, -1.1 + 1.4 * hug_, -0.5 + 0.2 * hug_, face=face_to(-1.1 + 1.4 * hug_, -0.5 + 0.2 * hug_, 0.8, -0.3), t=t,
              step=1.0 if 0 < hug_ < 1 else 0.0, arms={-1: (-1.2 * hug_, -0.2, -0.5 * hug_), 1: (-1.2 * hug_, 0.2, -0.5 * hug_)} if hug_ else None)
        face_anim(mum, f, t, 0.0, wide=0.0, scared=-0.4)
        stand(friend, f, DOOR_AT[0], DOOR_AT[1], face=face_to(*DOOR_AT, 0.8, -0.3), t=t)
        face_anim(friend, f, t, env[f - 1] if t >= did else 0.0, wide=0.1, scared=-0.5)
        jay_holds(jay, f, t, x=0.8, y=-0.3, face=-0.7 - 0.2 * hug_, nod=0.1)
        face_anim(jay, f, t, env[f - 1] if t < did - 0.05 else 0.0, wide=0.3, scared=0.4 - 0.9 * hug_)
        phone_colour(f, 1.0 - ramp(t, black - 0.2, black))
        phone_off(f, ramp(t, black, black + 0.3))
        pop(a, f, t, did)
        camera_move(cam, f, t, frames, (0.8, -7.8, 2.3), (0.4, -6.6, 2.2), (-0.1, 0.8, 1.7), (0.0, 0.5, 1.75))


# ---- 10: a new invite ---------------------------------------------------------------------------------------------------------------------
def tree_far(x, y):
    """The tree house far out in the dark, seen through the open door."""
    root = empty((0, 0, 0))
    root.scale = (0.55,) * 3
    for piece in treehouse(x / 0.55, y / 0.55, True):
        piece.parent = root


def end(frames, env, cues):
    hall(warm=0.3, opened=-1.9)
    jay = jay_with_phone()
    buzzed, invite, server, lights, join, follow_ = cues[0], cues[1], cues[2], cues[3], cues[4], cues[5]
    tree_far(-0.75, 9.6)
    a = card([("NEW INVITE", 0.2, YELLOW), ("FORT PICKLE", 0.28, GREEN)], (0.5, -0.5, 3.2), 1.6)
    b = card([("the tree house", 0.15, WHITE), ("lights are ON", 0.2, YELLOW)], (0.5, -0.5, 3.2), 1.6)
    for body, z, size, colour, wait in (("FOLLOW", 3.5, 0.34, YELLOW, 0.0), ("FOR PART 7", 3.05, 0.27, WHITE, 0.2)):
        word(body, (0.5, -0.5, z), follow_ + wait, frames, size, colour, drift=0.012, tilt=0.04)
    cam = view(36)
    for f in range(1, frames + 1):
        t = f / FPS
        jay_holds(jay, f, t, x=0.9, y=-0.3, face=-0.9, shake=0.006 * math.sin(40 * t) * (1 - ramp(t, buzzed + 0.5, buzzed + 0.7)),
                  nod=0.1 + 0.15 * ramp(t, lights, lights + 0.6))
        face_anim(jay, f, t, env[f - 1] if t >= join else 0.0, wide=0.6 + 0.4 * ramp(t, lights, lights + 0.5), scared=0.2 + 0.7 * ramp(t, lights, lights + 0.5))
        phone_colour(f, 0.0)
        phone_off(f, 0.0)
        pop(a, f, t, invite, stop=lights - 0.05)
        pop(b, f, t, lights, stop=follow_ - 0.05)
        camera_move(cam, f, t, frames, (0.6, -7.6, 2.2), (0.3, -6.4, 2.1), (-0.3, 1.0, 1.9), (-0.2, 1.4, 2.0))
        screen_dark(cam, f, t >= frames / FPS - 0.12)


SHOTS = {"keep": keep, "fault": fault, "face": face, "laugh": laugh, "mom": mom, "idea": idea, "open": open_door, "leave": leave,
         "gone": gone, "end": end}


run()
