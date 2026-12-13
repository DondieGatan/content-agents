"""Runs inside Blender: the nine shots of part 11, "The missing letter".
blender -b --factory-startup --python part11.py -- job.json"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
WORLD = os.path.join(HERE, "world.py")
exec(compile(open(WORLD, encoding="utf-8").read(), WORLD, "exec"))   # the cast, the places and run()
CAST.update({"JAYC": dict(CAST["JAY"])})                             # the copy of Jay
NIGHT_FILE = os.path.join(HERE, "night.py")
exec(compile(open(NIGHT_FILE, encoding="utf-8").read(), NIGHT_FILE, "exec"))   # the hall and the tools the later parts share

TABLE_AT = (0.3, 0.55)         # the old table inside the tree house
THIRD = (0.3, 1.45)            # the third chair
JAY_AT = (-0.9, -1.0)          # where Jay stands
KAI_AT = (0.9, -1.0)          # where the real Kai stands once he has climbed up


# ---- the room (same as the end of part 10) ------------------------------------------------------------------------------------------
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


# ---- part 11 helpers ----------------------------------------------------------------------------------------------------------------------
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


# ---- 1: the edge of the tree house ---------------------------------------------------------------------------------------------------
def hot_shot(frames, env, cues):
    room(0.15)
    jay = toy("JAY")
    burned, ran, lake, raised = (cu(cues, i) for i in range(4))
    wash = wash_light()
    marble, glow = red_marble(marble_pos(*JAY_AT), 0.11, 40.0)
    a = card([("TOO HOT", 0.22, WHITE), ("TO HOLD", 0.28, RED)], (-0.7, -0.6, 2.6), 1.7)
    b = card([("THROW IT IN", 0.17, WHITE), ("THE LAKE", 0.28, YELLOW)], (-0.7, -0.6, 2.6), 1.7)
    cam = view(36)
    for f in range(1, frames + 1):
        t = f / FPS
        up = ramp(t, raised, raised + 0.8)
        jx = JAY_AT[0] + 0.8 * (1 - ramp(t, ran - 0.8, ran + 0.6))
        set_energy(wash, f, 50 + 40 * up)
        marble_fx(marble, glow, f, t, jx, JAY_AT[1], lift=0.5 * up, base=40.0, swing=60.0, rate=2.0)
        jay_stands(jay, f, t, jx, JAY_AT[1], -4.0, -1.0, moving=0 < ramp(t, ran - 0.8, ran + 0.6) < 1, nod=0.2)
        face_anim(jay, f, t, env[f - 1] if t < burned else 0.0, wide=0.5, scared=0.7)
        pop(a, f, t, 0.3, stop=lake - 0.05)
        pop(b, f, t, lake)
        camera_move(cam, f, t, frames, (-0.7, -6.8, 1.9), (-0.9, -5.8, 1.8), (-0.8, 0.0, 1.4), (-1.2, -0.6, 1.5))


# ---- 2: please do not drop me ---------------------------------------------------------------------------------------------------------
def beg_shot(frames, env, cues):
    room(0.15)
    jay = toy("JAY")
    cried, cannot, iam, over, please = (cu(cues, i) for i in range(5))
    jx, jy = -1.8, -0.8
    marble, glow = red_marble(marble_pos(jx, jy), 0.11, 40.0)
    a = card([("WAIT, JAY!", 0.17, PURPLE)], (-1.5, -1.2, 1.95), 0.7)
    b = card([("I AM KAI", 0.19, PURPLE)], (-1.5, -1.2, 1.95), 0.7)
    c = card([("DO NOT", 0.15, WHITE), ("DROP ME", 0.19, RED)], (-1.5, -1.2, 1.95), 0.7)
    cam = view(44)
    for f in range(1, frames + 1):
        t = f / FPS
        talk = 0.5 + 0.5 * math.sin(2 * PI * 1.3 * t)
        set_colour(glow, f, mix((1.0, 0.12, 0.1), (0.62, 0.38, 1.0), talk))
        marble_fx(marble, glow, f, t, jx, jy, lift=0.3, base=40.0, swing=80.0, rate=2.2)
        jay_stands(jay, f, t, jx, jy, jx + 0.5, jy - 0.5, nod=0.25)
        face_anim(jay, f, t, 0.0, wide=0.6, scared=0.8)
        pop(a, f, t, cried, stop=iam - 0.05)
        pop(b, f, t, iam, stop=please - 0.05)
        pop(c, f, t, please)
        camera_move(cam, f, t, frames, (-1.6, -5.0, 1.5), (-1.6, -4.4, 1.5), (-1.5, -1.0, 1.4), (-1.5, -1.0, 1.4))


# ---- 3: the word will not come out -------------------------------------------------------------------------------------------------
def throat_shot(frames, env, cues):
    room(0.15)
    jay = toy("JAY")
    tried, cracked, word_, one = (cu(cues, i) for i in range(4))
    jx, jy = -1.6, -0.8
    marble, glow = red_marble(marble_pos(jx, jy), 0.11, 40.0)
    a = card([("I AM", 0.2, WHITE), ("THROWING YOU", 0.2, WHITE)], (-1.0, -0.6, 2.6), 1.6)
    b = card([("THE LETTER I", 0.18, WHITE), ("WON'T COME OUT", 0.18, RED)], (-1.0, -0.6, 2.6), 1.6)
    c = card([("ONLY 1", 0.28, RED)], (-1.0, -0.6, 2.6), 1.6)
    cam = view(38)
    for f in range(1, frames + 1):
        t = f / FPS
        sh = 0.015 * math.sin(55 * t) * ramp(t, cracked, cracked + 0.3)
        marble_fx(marble, glow, f, t, jx, jy, base=40.0, swing=50.0)
        jay_stands(jay, f, t, jx, jy, jx + 0.5, jy - 0.5, nod=0.2, shake=sh)
        face_anim(jay, f, t, env[f - 1] if t < cracked else 0.0, wide=0.6, scared=0.5 + 0.4 * ramp(t, cracked, one))
        pop(a, f, t, tried, stop=cracked - 0.05)
        pop(b, f, t, word_, stop=one - 0.05)
        pop(c, f, t, one)
        camera_move(cam, f, t, frames, (-1.2, -5.2, 1.7), (-1.3, -4.2, 1.6), (-1.2, -0.6, 1.4), (-1.5, -0.8, 1.4))


# ---- 4: a fair trade ------------------------------------------------------------------------------------------------------------------------
def swap_shot(frames, env, cues):
    room(0.15)
    jay = toy("JAY")
    giggle, fair, taught, took = (cu(cues, i) for i in range(4))
    wash = wash_light()
    jx, jy = -1.8, -0.8
    marble, glow = red_marble(marble_pos(jx, jy), 0.11, 50.0)
    a = card([("A FAIR", 0.15, WHITE), ("TRADE", 0.19, RED)], (-1.5, -1.2, 1.95), 0.7)
    b = card([("YOU TAUGHT", 0.13, WHITE), ("ME I", 0.19, YELLOW)], (-1.5, -1.2, 1.95), 0.7)
    c = card([("I TOOK", 0.15, WHITE), ("YOURS", 0.19, RED)], (-1.5, -1.2, 1.95), 0.7)
    cam = view(46)
    for f in range(1, frames + 1):
        t = f / FPS
        heat = ramp(t, fair, took)
        set_energy(wash, f, 60 * heat)
        set_colour(glow, f, mix((0.62, 0.38, 1.0), (1.0, 0.12, 0.1), heat))
        marble_fx(marble, glow, f, t, jx, jy, base=50.0, swing=70.0, rate=2.4)
        jay_stands(jay, f, t, jx, jy, jx + 0.5, jy - 0.5, nod=0.25, shake=0.01 * math.sin(45 * t) * heat)
        face_anim(jay, f, t, 0.0, wide=0.6, scared=0.8)
        pop(a, f, t, fair, stop=taught - 0.05)
        pop(b, f, t, taught, stop=took - 0.05)
        pop(c, f, t, took)
        camera_move(cam, f, t, frames, (-1.6, -5.0, 1.5), (-1.6, -4.3, 1.5), (-1.5, -1.0, 1.4), (-1.5, -1.0, 1.4))


# ---- 5: the name that flickers ---------------------------------------------------------------------------------------------------------
def name_shot(frames, env, cues):
    room(0.15)
    jay = toy("JAY")
    floated, letters, smiled, notme = (cu(cues, i) for i in range(4))
    wash = wash_light()
    jx, jy = -1.4, -0.8
    marble, glow = red_marble(marble_pos(jx, jy), 0.11, 30.0)
    a = card([("J  A  Y", 0.3, WHITE)], (jx, jy, 2.55), 1.2)
    a2 = card([("J  A  1", 0.3, RED)], (jx, jy, 2.55), 1.2)
    b = card([("MY REFLECTION", 0.14, WHITE), ("SMILED", 0.22, RED)], (-1.1, -0.6, 3.0), 1.5)
    c = card([("I WAS NOT", 0.16, WHITE), ("SMILING", 0.22, YELLOW)], (-1.1, -0.6, 3.0), 1.5)
    cam = view(36)
    for f in range(1, frames + 1):
        t = f / FPS
        set_energy(wash, f, 60)
        marble_fx(marble, glow, f, t, jx, jy)
        jay_stands(jay, f, t, jx, jy, jx + 0.5, jy - 0.5, nod=0.1)
        face_anim(jay, f, t, 0.0, wide=0.6, scared=0.9)
        pop(a, f, t, floated, stop=letters)
        pop(a2, f, t, letters, stop=smiled - 0.05)
        pop(b, f, t, smiled, stop=notme - 0.05)
        pop(c, f, t, notme)
        camera_move(cam, f, t, frames, (-1.0, -6.2, 1.9), (-1.1, -5.2, 1.8), (-1.1, 0.0, 1.6), (-1.3, -0.7, 1.7))


# ---- 6: someone climbs up ---------------------------------------------------------------------------------------------------------------
def ladder_shot(frames, env, cues):
    room(0.3)
    jay, friend = toy("JAY"), kai()
    creak, climbing, hoodie, phones, name_ = (cu(cues, i) for i in range(5))
    jx, jy = JAY_AT
    marble, glow = red_marble(marble_pos(jx, jy), 0.11, 30.0)
    a = card([("THE LADDER", 0.2, WHITE), ("CREAKED", 0.28, YELLOW)], (0.0, -0.6, 3.0), 1.6)
    b = card([("PURPLE HOODIE", 0.18, PURPLE), ("HEADPHONES", 0.18, WHITE)], (0.0, -0.6, 3.0), 1.7)
    c = card([("KAI", 0.4, PURPLE)], (0.0, -0.6, 3.0), 1.6)
    cam = view(54)
    for f in range(1, frames + 1):
        t = f / FPS
        walk =ramp(t, climbing, name_)
        kx = KAI_AT[0] + 2.6 * (1 - walk)
        marble_fx(marble, glow, f, t, jx, jy)
        jay_stands(jay, f, t, jx, jy, kx, KAI_AT[1], nod=0.1)
        face_anim(jay, f, t, 0.0, wide=0.6, scared=0.8)
        stand(friend, f, kx, KAI_AT[1], face=face_to(kx, KAI_AT[1], jx, jy), t=t, step=1.0 if 0 < walk < 1 else 0.0, nod=0.05)
        face_anim(friend, f, t, 0.0, wide=0.4, scared=0.4)
        pop(a, f, t, creak, stop=hoodie - 0.05)
        pop(b, f, t, hoodie, stop=name_ - 0.05)
        pop(c, f, t, name_)
        camera_move(cam, f, t, frames, (0.0, -7.0, 1.9), (0.0, -6.2, 1.8), (0.0, 0.0, 1.4), (0.0, -1.0, 1.5))


# ---- 7: drop the marble -----------------------------------------------------------------------------------------------------------------------
def real_shot(frames, env, cues):
    room(0.3)
    jay, friend = toy("JAY"), kai()
    listen, flight, drop, now = (cu(cues, i) for i in range(4))
    jx, jy = JAY_AT
    kx, ky = KAI_AT
    marble, glow = red_marble(marble_pos(jx, jy), 0.11, 30.0)
    a = card([("DO NOT LISTEN", 0.17, WHITE), ("TO IT", 0.26, RED)], (0.0, -0.6, 3.0), 1.6)
    b = card([("DROP THE", 0.2, WHITE), ("MARBLE. NOW.", 0.24, YELLOW)], (0.0, -0.6, 3.0), 1.6)
    cam = view(54)
    for f in range(1, frames + 1):
        t = f / FPS
        marble_fx(marble, glow, f, t, jx, jy, base=30.0, swing=60.0, rate=2.0)
        jay_stands(jay, f, t, jx, jy, kx, ky, nod=0.1)
        face_anim(jay, f, t, 0.0, wide=0.6, scared=0.8)
        stand(friend, f, kx, ky, face=face_to(kx, ky, jx, jy), t=t, nod=0.2 + 0.1 * math.sin(6 * t),
              arms={-1: (-1.2 * ramp(t, drop, drop + 0.4), 0.1, 0.0)})
        face_anim(friend, f, t, env[f - 1] if t < drop else 0.0, wide=0.6, scared=0.7)
        pop(a, f, t, listen, stop=drop - 0.05)
        pop(b, f, t, drop)
        camera_move(cam, f, t, frames, (0.0, -7.0, 1.9), (0.0, -6.0, 1.8), (0.0, 0.0, 1.4), (0.0, -1.0, 1.5))


# ---- 8: say your name -----------------------------------------------------------------------------------------------------------------------
def test_shot(frames, env, cues):
    room(0.3)
    jay, friend = toy("JAY"), kai()
    say, slowly, tried, wrong, pale = (cu(cues, i) for i in range(5))
    jx, jy = JAY_AT
    kx, ky = KAI_AT
    marble, glow = red_marble(marble_pos(jx, jy), 0.11, 30.0)
    a = card([("SAY YOUR", 0.2, WHITE), ("NAME", 0.28, YELLOW)], (0.0, -0.6, 3.0), 1.6)
    b = card([("MY NAME IS JAY", 0.18, WHITE)], (0.0, -0.6, 3.0), 1.6)
    c = card([("MY NAME IS", 0.17, WHITE), ("JA 1", 0.32, RED)], (0.0, -0.6, 3.0), 1.6)
    cam = view(54)
    for f in range(1, frames + 1):
        t = f / FPS
        marble_fx(marble, glow, f, t, jx, jy, base=30.0, swing=50.0 + 40 * ramp(t, wrong, wrong + 0.5))
        jay_stands(jay, f, t, jx, jy, kx, ky, nod=0.2, shake=0.01 * math.sin(45 * t) * ramp(t, wrong, wrong + 0.3))
        face_anim(jay, f, t, env[f - 1] if tried <= t < wrong else 0.0, wide=0.5, scared=0.9)
        stand(friend, f, kx, ky, face=face_to(kx, ky, jx, jy), t=t, nod=0.1)
        face_anim(friend, f, t, env[f - 1] if t < slowly else 0.0, wide=0.5, scared=0.4 + 0.5 * ramp(t, pale, pale + 0.6))
        pop(a, f, t, say, stop=tried - 0.05)
        pop(b, f, t, tried, stop=wrong - 0.05)
        pop(c, f, t, wrong)
        camera_move(cam, f, t, frames, (0.0, -6.8, 1.9), (0.0, -5.8, 1.8), (0.0, 0.0, 1.4), (0.0, -1.0, 1.5))


# ---- 9: which Jay is talking ---------------------------------------------------------------------------------------------------------
def end_shot(frames, env, cues):
    room(0.15)
    jay, friend = toy("JAY"), kai()
    smiled, thanks, voice, which, follow_ = (cu(cues, i) for i in range(5))
    wash = wash_light()
    jx, jy = JAY_AT
    kx, ky = KAI_AT
    marble, glow = red_marble(marble_pos(jx, jy), 0.11, 40.0)
    a = card([("MY MOUTH SMILED", 0.17, WHITE), ("ON ITS OWN", 0.2, RED)], (0.0, -0.6, 2.9), 1.6)
    b = card([("WHICH JAY", 0.16, WHITE), ("IS TALKING?", 0.19, YELLOW)], (0.0, -0.6, 2.9), 1.6)
    for body, z, size, colour, wait in (("FOLLOW", 2.75, 0.2, YELLOW, 0.0), ("FOR PART 12", 2.45, 0.15, WHITE, 0.2)):
        word(body, (0.0, -0.5, z), follow_ + wait, frames, size, colour, drift=0.012, tilt=0.04)
    cam = view(54)
    for f in range(1, frames + 1):
        t = f / FPS
        s = ramp(t, smiled, smiled + 0.6)
        set_energy(wash, f, 80 * s)
        marble_fx(marble, glow, f, t, jx, jy, base=40.0, swing=30.0)
        jay_stands(jay, f, t, jx, jy, kx, ky, nod=0.05)
        face_anim(jay, f, t, env[f - 1] if thanks <= t < which else 0.0, wide=0.4, scared=0.9 * (1 - s))
        grin(jay, f, s)
        stand(friend, f, kx, ky, face=face_to(kx, ky, jx, jy), t=t, nod=0.05)
        face_anim(friend, f, t, 0.0, wide=0.7, scared=1.0)
        pop(a, f, t, smiled, stop=which - 0.05)
        pop(b, f, t, which, stop=follow_ - 0.05)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -7.2, 2.0), (0.0, -6.0, 1.9), u), mix((0.0, 0.0, 1.4), (0.0, -1.0, 1.5), u))
        screen_dark(cam, f, t >= frames / FPS - 0.12)


SHOTS = {"hot": hot_shot, "beg": beg_shot, "throat": throat_shot, "swap": swap_shot, "name": name_shot, "ladder": ladder_shot,
         "real": real_shot, "test": test_shot, "end": end_shot}


run()
