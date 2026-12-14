"""Runs inside Blender: the nine shots of part 12, "No letter I".
blender -b --factory-startup --python part12.py -- job.json"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
WORLD = os.path.join(HERE, "world.py")
exec(compile(open(WORLD, encoding="utf-8").read(), WORLD, "exec"))   # the cast, the places and run()
CAST.update({"JAYC": dict(CAST["JAY"])})                             # the copy of Jay
NIGHT_FILE = os.path.join(HERE, "night.py")
exec(compile(open(NIGHT_FILE, encoding="utf-8").read(), NIGHT_FILE, "exec"))   # the hall and the tools the later parts share

TABLE_AT = (0.3, 0.55)         # the old table inside the tree house
THIRD = (0.3, 1.45)            # the third chair
JAY_AT = (-0.7, -1.0)          # where Jay stands
KAI_AT = (0.7, -1.0)           # where Kai stands


# ---- the room (same as the end of part 11) ------------------------------------------------------------------------------------------
def make_chair(x, y, tall=False):
    """A chair whose sitter faces -y at rest; turn the returned empty about z to turn it."""
    wood = mat("chairwood", (170, 112, 64), rough=0.7, coat=0)
    c = empty((x, y, 0.0))
    box((0, 0, 0.34), (0.7, 0.7, 0.1), wood, 0.03, c)
    for dx in (-0.29, 0.29):
        for dy in (-0.29, 0.29):
            box((dx, dy, 0.15), (0.08, 0.08, 0.3), wood, 0.01, c)
    height = 1.5 if tall else 0.7
    box((0, 0.3, 0.39 + height / 2), (0.95 if tall else 0.7, 0.1, height), mat("chairback", (150, 70, 70) if tall else (170, 112, 64), rough=0.7, coat=0),
        0.03, c)
    return c


def table_set():
    """The old table with a mug on it and two chairs."""
    wood = mat("tablewood", (150, 100, 60), rough=0.7, coat=0)
    x, y = TABLE_AT
    box((x, y, 0.82), (2.0, 1.0, 0.1), wood, 0.03)
    for dx in (-0.9, 0.9):
        for dy in (-0.4, 0.4):
            box((x + dx, y + dy, 0.4), (0.1, 0.1, 0.8), wood, 0.01)
    make_chair(x - 1.45, y).rotation_euler = (0, 0, PI / 2)
    make_chair(x + 1.45, y).rotation_euler = (0, 0, -PI / 2)
    mug = (x - 0.55, y + 0.3, 0.87)
    cyl((mug[0], mug[1], mug[2] + 0.08), 0.1, 0.16, mat("mugwhite", (240, 240, 240), rough=0.3))
    cyl((mug[0], mug[1], mug[2] + 0.165), 0.085, 0.012, mat("cocoa", (96, 54, 34), rough=0.5))


def dim_lights(to):
    """Every light made so far is turned down to `to` of its strength (later lights are not touched)."""
    for o in bpy.data.objects:
        if o.type == "LIGHT":
            o.data.energy *= to


def room(dim=0.3):
    """The tree house at night with the lights turned down."""
    inside()
    table_set()
    make_chair(*THIRD, tall=True).rotation_euler = (0, 0, PI)
    dim_lights(dim)


# ---- part 12 helpers ----------------------------------------------------------------------------------------------------------------------
def cu(cues, i):
    """The i-th cue (the last one if there are fewer)."""
    return cues[min(i, len(cues) - 1)]


def set_energy(l, f, energy):
    l.data.energy = energy
    l.data.keyframe_insert("energy", frame=f)


def set_colour(l, f, rgb):
    l.data.color = rgb
    l.data.keyframe_insert("color", frame=f)


def red_marble(pos, size=0.11, glow=30.0):
    """The red marble, with its own light. Returns (marble, light)."""
    m = sphere(pos, (size,) * 3, mat("redmarble", (255, 40, 40), rough=0.1, emit=0.9, coat=1.0))
    l = light("POINT", (pos[0], pos[1] - 0.3, pos[2] + 0.1), glow, (1.0, 0.12, 0.1), shadow_soft_size=0.15)
    return m, l


def marble_pos(jx, jy, lift=0.0):
    """Where the marble floats: in Jay's hand, a little towards us."""
    return (jx + 0.5, jy - 0.5, 1.05 + lift)


def beat(t, rate=1.6):
    return 0.5 + 0.5 * math.sin(2 * PI * rate * t) ** 8


def wash_light():
    """A light in front of the room whose colour and strength can change."""
    return light("POINT", (0.0, -3.4, 2.4), 0, (1.0, 0.1, 0.08), shadow_soft_size=0.5)


def jay_stands(jay, f, t, jx, jy, look_x, look_y, moving=False, nod=0.2, shake=0.0, face_extra=0.0):
    """Jay holding the marble, facing (look_x, look_y)."""
    stand(jay, f, jx, jy, face=face_to(jx, jy, look_x, look_y) + face_extra, t=t, arms=HOLD, nod=nod, step=1.0 if moving else 0.0, shake=shake)


def marble_fx(marble, glow, f, t, jx, jy, lift=0.0, base=30.0, swing=50.0, rate=1.8):
    key(marble, f, loc=marble_pos(jx, jy, lift), scale=(0.11 * (1 + 0.3 * beat(t, rate)),) * 3)
    set_energy(glow, f, base + swing * beat(t, rate))


def smoke(origin, start, frames, n=14, power=1.6):
    """Red smoke puffs that pour out of Jay's mouth and drift to the marble's side, then fade."""
    for i in range(n):
        b = math.sin(i * 12.9898) * 0.5 + 0.5
        o = sphere(origin, (0.001,) * 3, mat("smoke%d" % (i % 3), (255, 50, 50), rough=0.9, emit=0.6))
        delay = start + 0.05 * i
        for f in range(1, frames + 1):
            u = f / FPS - delay
            if u < 0:
                key(o, f, loc=origin, scale=(0.001,) * 3)
                continue
            size = 0.09 + 0.09 * b
            key(o, f, loc=(origin[0] + power * u * (0.3 + b) * (1 if i % 2 else -1) * 0.5, origin[1] - 0.5 * u,
                           origin[2] + 0.5 * u + 0.25 * b * u),
                scale=(size * min(u * 5, 1.0) * (1 - ramp(u, 0.8, 1.4)) + 0.001,) * 3)


# ---- 1: my mouth kept talking -----------------------------------------------------------------------------------------------------------
def mouth_shot(frames, env, cues):
    room(0.15)
    jay, friend = toy("JAY"), kai()
    kept, relax, iam, scream = (cu(cues, i) for i in range(4))
    wash = wash_light()
    jx, jy = JAY_AT
    marble, glow = red_marble(marble_pos(jx, jy), 0.11, 40.0)
    a = card([("MY MOUTH KEPT", 0.17, WHITE), ("TALKING", 0.24, RED)], (0.0, -0.6, 2.6), 1.6)
    b = card([("I AM JAY", 0.28, WHITE)], (0.0, -0.6, 2.6), 1.6)
    c = card([("I COULD NOT", 0.17, WHITE), ("SCREAM", 0.24, YELLOW)], (0.0, -0.6, 2.6), 1.6)
    cam = view(40)
    for f in range(1, frames + 1):
        t = f / FPS
        back = ramp(t, relax, iam)
        kx = KAI_AT[0] + 0.5 * back
        set_energy(wash, f, 50)
        marble_fx(marble, glow, f, t, jx, jy, base=40.0, swing=40.0)
        jay_stands(jay, f, t, jx, jy, kx, KAI_AT[1], nod=0.05)
        face_anim(jay, f, t, env[f - 1] if kept <= t < scream else 0.0, wide=0.5, scared=0.1)
        grin(jay, f, ramp(t, kept, kept + 0.4))
        stand(friend, f, kx, KAI_AT[1], face=face_to(kx, KAI_AT[1], jx, jy), t=t, step=1.0 if 0 < back < 1 else 0.0, nod=0.05)
        face_anim(friend, f, t, 0.0, wide=0.7, scared=0.8)
        pop(a, f, t, 0.3, stop=iam - 0.05)
        pop(b, f, t, iam, stop=scream - 0.05)
        pop(c, f, t, scream)
        camera_move(cam, f, t, frames, (0.0, -7.0, 1.9), (0.0, -6.0, 1.8), (0.0, 0.0, 1.4), (0.0, -1.0, 1.5))


# ---- 2: trapped in my own body --------------------------------------------------------------------------------------------------------
def trapped_shot(frames, env, cues):
    room(0.15)
    jay = toy("JAY")
    inside_, saw, heard, lips, hand = (cu(cues, i) for i in range(5))
    jx, jy = -1.6, -0.8
    marble, glow = red_marble(marble_pos(jx, jy), 0.11, 40.0)
    a = card([("TRAPPED INSIDE", 0.17, WHITE), ("MY OWN BODY", 0.2, RED)], (-1.4, -0.6, 2.6), 1.2)
    b = card([("MY LIPS WERE", 0.17, WHITE), ("NOT MINE", 0.22, RED)], (-1.4, -0.6, 2.6), 1.2)
    c = card([("ONLY MY HAND", 0.17, WHITE), ("WAS MINE", 0.22, YELLOW)], (-1.4, -0.6, 2.6), 1.2)
    cam = view(38)
    for f in range(1, frames + 1):
        t = f / FPS
        stir = ramp(t, hand, hand + 0.6)
        marble_fx(marble, glow, f, t, jx, jy, base=40.0, swing=50.0, lift=0.1 * math.sin(14 * t) * stir)
        jay_stands(jay, f, t, jx, jy, jx + 0.5, jy - 0.5, nod=0.1, shake=0.012 * math.sin(40 * t) * stir)
        face_anim(jay, f, t, 0.0, wide=0.6, scared=0.9)
        pop(a, f, t, inside_, stop=lips - 0.05)
        pop(b, f, t, lips, stop=hand - 0.05)
        pop(c, f, t, hand)
        camera_move(cam, f, t, frames, (-1.2, -5.2, 1.7), (-1.3, -4.2, 1.6), (-1.2, -0.6, 1.4), (-1.5, -0.8, 1.4))


# ---- 3: the one who can say it ------------------------------------------------------------------------------------------------------------
def clue_shot(frames, env, cues):
    room(0.3)
    jay, friend = toy("JAY"), kai()
    stared, whisper, cannot, notjay = (cu(cues, i) for i in range(4))
    jx, jy = JAY_AT
    kx, ky = KAI_AT
    marble, glow = red_marble(marble_pos(jx, jy), 0.11, 30.0)
    a = card([("IT SAID THE", 0.17, WHITE), ("LETTER PERFECTLY", 0.18, RED)], (0.0, -0.6, 3.0), 1.6)
    b = card([("JAY CANNOT SAY", 0.17, WHITE), ("IT ANYMORE", 0.2, YELLOW)], (0.0, -0.6, 3.0), 1.6)
    c = card([("WHOEVER CAN", 0.17, WHITE), ("IS NOT JAY", 0.22, RED)], (0.0, -0.6, 3.0), 1.6)
    cam = view(40)
    for f in range(1, frames + 1):
        t = f / FPS
        marble_fx(marble, glow, f, t, jx, jy, base=30.0, swing=40.0)
        jay_stands(jay, f, t, jx, jy, kx, ky, nod=0.05)
        face_anim(jay, f, t, 0.0, wide=0.4, scared=0.2)
        grin(jay, f, 1.0)
        stand(friend, f, kx, ky, face=face_to(kx, ky, jx, jy), t=t, nod=0.2 + 0.1 * math.sin(5 * t))
        face_anim(friend, f, t, env[f - 1] if whisper <= t < cannot else 0.0, wide=0.5, scared=0.6)
        pop(a, f, t, whisper, stop=cannot - 0.05)
        pop(b, f, t, cannot, stop=notjay - 0.05)
        pop(c, f, t, notjay)
        camera_move(cam, f, t, frames, (0.0, -7.0, 1.9), (0.0, -6.0, 1.8), (0.0, 0.0, 1.4), (0.0, -1.0, 1.5))


# ---- 4: the smile drops -------------------------------------------------------------------------------------------------------------------
def caught_shot(frames, env, cues):
    room(0.15)
    jay, friend = toy("JAY"), kai()
    froze, smart, run, mine = (cu(cues, i) for i in range(4))
    wash = wash_light()
    jx, jy = JAY_AT
    kx, ky = KAI_AT
    marble, glow = red_marble(marble_pos(jx, jy), 0.11, 40.0)
    a = card([("CLEVER,", 0.17, WHITE), ("KAI", 0.28, RED)], (0.0, -0.6, 2.9), 1.6)
    b = card([("A SMART FRIEND", 0.17, WHITE), ("SHOULD RUN", 0.22, YELLOW)], (0.0, -0.6, 2.9), 1.6)
    c = card([("THIS BODY", 0.17, WHITE), ("IS MINE NOW", 0.22, RED)], (0.0, -0.6, 2.9), 1.6)
    cam = view(40)
    for f in range(1, frames + 1):
        t = f / FPS
        s = ramp(t, froze, mine)
        set_energy(wash, f, 90 * s)
        marble_fx(marble, glow, f, t, jx, jy, base=40.0, swing=50.0)
        jay_stands(jay, f, t, jx, jy, kx, ky, nod=0.05, shake=0.01 * math.sin(30 * t) * s)
        face_anim(jay, f, t, env[f - 1] if smart <= t else 0.0, wide=0.6, scared=0.0)
        grin(jay, f, 1.0)
        stand(friend, f, kx, ky, face=face_to(kx, ky, jx, jy), t=t, nod=0.05)
        face_anim(friend, f, t, 0.0, wide=0.7, scared=1.0)
        pop(a, f, t, froze, stop=run - 0.05)
        pop(b, f, t, run, stop=mine - 0.05)
        pop(c, f, t, mine)
        camera_move(cam, f, t, frames, (0.0, -7.2, 2.0), (0.0, -6.0, 1.9), (0.0, 0.0, 1.4), (0.0, -1.0, 1.5))


# ---- 5: a trade needs two yeses ---------------------------------------------------------------------------------------------------
def yes_shot(frames, env, cues):
    room(0.3)
    jay, friend = toy("JAY"), kai()
    closer, two, ever, never, once = (cu(cues, i) for i in range(5))
    jx, jy = JAY_AT
    marble, glow = red_marble(marble_pos(jx, jy), 0.11, 30.0)
    a = card([("A TRADE NEEDS", 0.17, WHITE), ("TWO YESES", 0.24, YELLOW)], (0.0, -0.6, 3.0), 1.6)
    b = card([("DID YOU EVER", 0.17, WHITE), ("SAY YES?", 0.24, WHITE)], (0.0, -0.6, 3.0), 1.6)
    c = card([("I NEVER", 0.2, WHITE), ("DID", 0.3, RED)], (0.0, -0.6, 3.0), 1.6)
    cam = view(40)
    for f in range(1, frames + 1):
        t = f / FPS
        walk = ramp(t, closer, two)
        kx = KAI_AT[0] - 0.3 * walk
        marble_fx(marble, glow, f, t, jx, jy, base=30.0, swing=50.0)
        jay_stands(jay, f, t, jx, jy, kx, KAI_AT[1], nod=0.1)
        face_anim(jay, f, t, 0.0, wide=0.4, scared=0.3 + 0.5 * ramp(t, ever, never))
        grin(jay, f, 1.0 - ramp(t, ever, never))
        stand(friend, f, kx, KAI_AT[1], face=face_to(kx, KAI_AT[1], jx, jy), t=t, step=1.0 if 0 < walk < 1 else 0.0, nod=0.1)
        face_anim(friend, f, t, env[f - 1] if two <= t < ever else 0.0, wide=0.5, scared=0.5)
        pop(a, f, t, two, stop=ever - 0.05)
        pop(b, f, t, ever, stop=never - 0.05)
        pop(c, f, t, never)
        camera_move(cam, f, t, frames, (0.0, -7.0, 1.9), (0.0, -6.0, 1.8), (0.0, 0.0, 1.4), (0.0, -1.0, 1.5))


# ---- 6: I fought for my mouth ----------------------------------------------------------------------------------------------------------
def fight_shot(frames, env, cues):
    room(0.15)
    jay = toy("JAY")
    fought, clamped, needed, found = (cu(cues, i) for i in range(4))
    wash = wash_light()
    jx, jy = -1.6, -0.8
    marble, glow = red_marble(marble_pos(jx, jy), 0.11, 40.0)
    a = card([("I FOUGHT FOR", 0.17, WHITE), ("MY MOUTH", 0.24, YELLOW)], (-1.4, -0.6, 2.6), 1.2)
    b = card([("WORDS WITH NO", 0.17, WHITE), ("LETTER I", 0.24, RED)], (-1.4, -0.6, 2.6), 1.2)
    c = card([("I FOUND", 0.2, WHITE), ("THEM", 0.28, YELLOW)], (-1.4, -0.6, 2.6), 1.2)
    cam = view(38)
    for f in range(1, frames + 1):
        t = f / FPS
        strain = ramp(t, fought, needed)
        set_energy(wash, f, 70 * (1 - ramp(t, found, found + 0.5)))
        marble_fx(marble, glow, f, t, jx, jy, base=40.0, swing=60.0, rate=2.4)
        jay_stands(jay, f, t, jx, jy, jx + 0.5, jy - 0.5, nod=0.2, shake=0.014 * math.sin(50 * t) * strain * (1 - ramp(t, found, found + 0.5)))
        face_anim(jay, f, t, 0.0, wide=0.5, scared=0.9)
        grin(jay, f, 1.0 - ramp(t, fought, found))
        pop(a, f, t, fought, stop=needed - 0.05)
        pop(b, f, t, needed, stop=found - 0.05)
        pop(c, f, t, found)
        camera_move(cam, f, t, frames, (-1.2, -5.2, 1.7), (-1.3, -4.2, 1.6), (-1.2, -0.6, 1.4), (-1.5, -0.8, 1.4))


# ---- 7: no, you are not welcome here --------------------------------------------------------------------------------------------
def scream_shot(frames, env, cues):
    room(0.15)
    jay, friend = toy("JAY"), kai()
    opened, no, welcome, poured, screamed = (cu(cues, i) for i in range(5))
    wash = wash_light()
    jx, jy = JAY_AT
    kx, ky = KAI_AT
    marble, glow = red_marble(marble_pos(jx, jy), 0.11, 40.0)
    smoke((jx, jy - 0.25, 1.55), poured, frames)
    a = card([("NO", 0.4, YELLOW)], (0.0, -0.6, 2.9), 1.6)
    b = card([("YOU ARE NOT", 0.17, WHITE), ("WELCOME HERE", 0.2, RED)], (0.0, -0.6, 2.9), 1.6)
    c = card([("THE COPY", 0.2, WHITE), ("SCREAMED", 0.26, RED)], (0.0, -0.6, 2.9), 1.6)
    cam = view(40)
    for f in range(1, frames + 1):
        t = f / FPS
        set_energy(wash, f, 60 + 60 * beat(t, 3.0) * ramp(t, poured, poured + 0.3))
        marble_fx(marble, glow, f, t, jx, jy, base=40.0, swing=80.0, rate=2.6)
        jay_stands(jay, f, t, jx, jy, kx, ky, nod=0.3, shake=0.012 * math.sin(55 * t) * ramp(t, poured, poured + 0.3))
        face_anim(jay, f, t, env[f - 1] if t >= opened else 0.0, wide=0.9, scared=0.6)
        grin(jay, f, 1.0 - ramp(t, no, welcome))
        stand(friend, f, kx, ky, face=face_to(kx, ky, jx, jy), t=t, nod=0.05)
        face_anim(friend, f, t, 0.0, wide=0.8, scared=0.8)
        pop(a, f, t, no, stop=welcome - 0.05)
        pop(b, f, t, welcome, stop=screamed - 0.05)
        pop(c, f, t, screamed)
        camera_move(cam, f, t, frames, (0.0, -6.8, 1.9), (0.0, -5.8, 1.8), (0.0, 0.0, 1.4), (0.0, -1.0, 1.6))


# ---- 8: the letter is mine again -----------------------------------------------------------------------------------------------------
def free_shot(frames, env, cues):
    room(0.4)
    jay = toy("JAY")
    flew, cracked, knees, whisper, mine = (cu(cues, i) for i in range(5))
    jx, jy = -1.4, -0.8
    marble, glow = red_marble(marble_pos(jx, jy), 0.11, 30.0)
    a = card([("THE MARBLE", 0.17, WHITE), ("CRACKED", 0.26, RED)], (-1.4, -0.6, 2.6), 1.2)
    b = card([("I AM JAY", 0.28, WHITE)], (-1.4, -0.6, 2.6), 1.2)
    c = card([("THE LETTER I", 0.17, WHITE), ("IS MINE AGAIN", 0.2, YELLOW)], (-1.4, -0.6, 2.6), 1.2)
    cam = view(38)
    for f in range(1, frames + 1):
        t = f / FPS
        heat = 1 - ramp(t, cracked, cracked + 0.5)
        down = ramp(t, knees, knees + 0.5)
        set_colour(glow, f, mix((0.62, 0.38, 1.0), (1.0, 0.12, 0.1), heat))
        marble_fx(marble, glow, f, t, jx, jy, lift=-0.1 * down, base=20.0 + 40 * heat, swing=20.0 + 50 * heat)
        jay_stands(jay, f, t, jx, jy, jx + 0.5, jy - 0.5, nod=0.1 + 0.2 * down, shake=0.01 * math.sin(40 * t) * (1 - down))
        face_anim(jay, f, t, env[f - 1] if whisper <= t < mine else 0.0, wide=0.6, scared=0.5 * (1 - ramp(t, whisper, mine)))
        pop(a, f, t, cracked, stop=whisper - 0.05)
        pop(b, f, t, whisper, stop=mine - 0.05)
        pop(c, f, t, mine)
        camera_move(cam, f, t, frames, (-1.2, -5.0, 1.7), (-1.3, -4.2, 1.6), (-1.2, -0.6, 1.4), (-1.4, -0.8, 1.4))


# ---- 9: a message from my own name -----------------------------------------------------------------------------------------------
def end_shot(frames, env, cues):
    room(0.2)
    jay, friend = toy("JAY"), kai()
    hugged, buzzed, account, lake, who, follow_ = (cu(cues, i) for i in range(6))
    wash = wash_light()
    jx, jy = JAY_AT
    kx, ky = KAI_AT
    marble, glow = red_marble(marble_pos(jx, jy, -0.15), 0.1, 20.0)
    a = card([("A MESSAGE FROM", 0.17, WHITE), ("MY OWN NAME", 0.22, RED)], (0.0, -0.6, 2.9), 1.6)
    b = card([("I AM STILL", 0.17, WHITE), ("IN THE LAKE", 0.22, RED)], (0.0, -0.6, 2.9), 1.6)
    c = card([("WHO WAS", 0.2, WHITE), ("DOWN THERE?", 0.22, YELLOW)], (0.0, -0.6, 2.9), 1.6)
    for body, z, size, colour, wait in (("FOLLOW", 2.75, 0.2, YELLOW, 0.0), ("FOR PART 13", 2.45, 0.15, WHITE, 0.2)):
        word(body, (0.0, -0.5, z), follow_ + wait, frames, size, colour, drift=0.012, tilt=0.04)
    cam = view(40)
    for f in range(1, frames + 1):
        t = f / FPS
        s = ramp(t, lake, lake + 0.6)
        set_energy(wash, f, 70 * s)
        marble_fx(marble, glow, f, t, jx, jy, lift=-0.15, base=20.0, swing=30.0)
        jay_stands(jay, f, t, jx, jy, jx + 0.6, jy - 2.5 * ramp(t, lake, lake + 0.5), nod=0.1)
        face_anim(jay, f, t, env[f - 1] if who <= t < follow_ else 0.0, wide=0.5, scared=0.4 + 0.5 * s)
        stand(friend, f, kx, ky, face=face_to(kx, ky, jx, jy) + 0.6 * ramp(t, lake, lake + 0.5), t=t, nod=0.05)
        face_anim(friend, f, t, 0.0, wide=0.6, scared=0.5 + 0.5 * s)
        pop(a, f, t, buzzed, stop=lake - 0.05)
        pop(b, f, t, lake, stop=who - 0.05)
        pop(c, f, t, who, stop=follow_ - 0.05)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -7.2, 2.0), (0.0, -6.0, 1.9), u), mix((0.0, 0.0, 1.4), (0.0, -1.0, 1.5), u))
        screen_dark(cam, f, t >= frames / FPS - 0.12)


SHOTS = {"mouth": mouth_shot, "trapped": trapped_shot, "clue": clue_shot, "caught": caught_shot, "yes": yes_shot, "fight": fight_shot,
         "scream": scream_shot, "free": free_shot, "end": end_shot}


run()
