"""Runs inside Blender: the nine shots of part 9, "The number one".
blender -b --factory-startup --python part9.py -- job.json"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
WORLD = os.path.join(HERE, "world.py")
exec(compile(open(WORLD, encoding="utf-8").read(), WORLD, "exec"))   # the cast, the places and run()
CAST.update({"JAYC": dict(CAST["JAY"])})                             # the copy of Jay
NIGHT_FILE = os.path.join(HERE, "night.py")
exec(compile(open(NIGHT_FILE, encoding="utf-8").read(), NIGHT_FILE, "exec"))   # the hall and the tools the later parts share

TABLE_AT = (0.3, 0.55)         # the old table inside the tree house
THIRD = (0.3, 1.45)            # the third chair, pulled out behind the table
KAI_AT = (0.1, -1.05)          # where Kai stands at the start of the part
JAY_X = -1.45                  # where Jay stands at the start of the part


# ---- the room (same as the end of part 8) -----------------------------------------------------------------------------------------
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


def room(dim=0.3):
    """The tree house at night with the lights turned down."""
    inside()
    table_set()
    make_chair(*THIRD, tall=True).rotation_euler = (0, 0, PI)
    dim_lights(dim)


# ---- part 9 helpers -----------------------------------------------------------------------------------------------------------------------
def cu(cues, i):
    """The i-th cue (the last one if there are fewer)."""
    return cues[min(i, len(cues) - 1)]


def dim_lights(to):
    """Every light made so far is turned down to `to` of its strength (later lights are not touched)."""
    for o in bpy.data.objects:
        if o.type == "LIGHT":
            o.data.energy *= to


def set_energy(l, f, energy):
    l.data.energy = energy
    l.data.keyframe_insert("energy", frame=f)


def set_colour(l, f, rgb):
    l.data.color = rgb
    l.data.keyframe_insert("color", frame=f)


def red_marble(pos, size=0.11, glow=30.0):
    """The red marble, with its own red light. Returns (marble, light)."""
    m = sphere(pos, (size,) * 3, mat("redmarble", (255, 40, 40), rough=0.1, emit=0.9, coat=1.0))
    l = light("POINT", (pos[0], pos[1] - 0.3, pos[2] + 0.1), glow, (1.0, 0.12, 0.1), shadow_soft_size=0.15)
    return m, l


def marble_pos(jx, jy, lift=0.0):
    """Where the marble floats: in Jay's hand, a little towards us."""
    return (jx + 0.5, jy - 0.5, 1.05 + lift)


def beat(t, rate=1.6):
    return 0.5 + 0.5 * math.sin(2 * PI * rate * t) ** 8


def wash_light():
    """A red light in front of the room that can be turned up, as the red takes over."""
    return light("POINT", (0.0, -3.4, 2.4), 0, (1.0, 0.1, 0.08), shadow_soft_size=0.5)


def kai_tag():
    """The name over Kai's head: K A I, which can flip to K A 1. Returns (tag, the I, the 1)."""
    g, words = tag([("KA", -0.07, 0.15, WHITE), ("I", 0.1, 0.15, WHITE), ("1", 0.1, 0.15, RED)], 0.62)
    return g, words[1], words[2]


def tag_at(tg, f, t, kx, ky, show_at, flip_at=None, flicker_from=None):
    """Put the name over Kai at (kx, ky); it flickers from flicker_from and stays K A 1 from flip_at."""
    g, i_, one = tg
    size = 1.7 * ramp(t, show_at, show_at + 0.25)
    is_one = flip_at is not None and t >= flip_at
    flick = flicker_from is not None and t >= flicker_from and not is_one and int(t * 14) % 2 == 0
    key(g, f, loc=(kx, ky, 2.15), scale=(max(size, 0.001),) * 3)
    show_one = is_one or flick
    key(i_, f, scale=(0.001,) * 3 if show_one else (1, 1, 1))
    key(one, f, scale=(1, 1, 1) if show_one else (0.001,) * 3)


def jay_stands(jay, f, t, jx, jy, look_x, look_y, moving=False, nod=0.2, shake=0.0, face_extra=0.0):
    """Jay holding the marble, facing (look_x, look_y)."""
    stand(jay, f, jx, jy, face=face_to(jx, jy, look_x, look_y) + face_extra, t=t, arms=HOLD, nod=nod, step=1.0 if moving else 0.0, shake=shake)


# ---- 1: give me the marble ------------------------------------------------------------------------------------------------------------
def hand_shot(frames, env, cues):
    room()
    jay, friend = toy("JAY"), kai()
    open_, give, back, hot, why = (cu(cues, i) for i in range(5))
    marble, glow = red_marble(marble_pos(JAY_X, -1.0), 0.11, 20.0)
    a = card([("GIVE ME", 0.2, WHITE), ("THE MARBLE", 0.2, RED)], (-0.3, -0.6, 2.6), 1.8)
    b = card([("WHY DO YOU", 0.16, WHITE), ("NOT TRUST ME?", 0.2, YELLOW)], (-0.3, -0.6, 2.6), 1.8)
    cam = view(36)
    for f in range(1, frames + 1):
        t = f / FPS
        step = ramp(t, back, back + 0.5)
        jx = JAY_X - 0.45 * step
        heat = ramp(t, hot, hot + 0.6)
        key(marble, f, loc=marble_pos(jx, -1.0), scale=(0.11 * (1 + 0.2 * heat * beat(t)),) * 3)
        set_energy(glow, f, 20 + 40 * heat * (0.7 + 0.3 * beat(t)))
        jay_stands(jay, f, t, jx, -1.0, jx + 0.5, -1.5, moving=0 < step < 1, nod=0.2)
        kai_talks = give <= t < back or t >= why
        face_anim(jay, f, t, env[f - 1] if not kai_talks else 0.0, wide=0.4, scared=0.4 + 0.5 * ramp(t, back, back + 0.5))
        out = ramp(t, give, give + 0.5)
        stand(friend, f, KAI_AT[0], KAI_AT[1], face=face_to(KAI_AT[0], KAI_AT[1], jx, -1.0), t=t, arms={-1: (-1.5 * out, 0.1, -0.1 * out)})
        face_anim(friend, f, t, env[f - 1] if kai_talks else 0.0, wide=0.3, scared=0.0)
        pop(a, f, t, give, stop=back + 0.4)
        pop(b, f, t, why)
        camera_move(cam, f, t, frames, (-0.9, -6.6, 1.8), (-0.9, -5.8, 1.7), (-1.0, 0.0, 1.3), (-1.0, -0.5, 1.2))


# ---- 2: look at his name ------------------------------------------------------------------------------------------------------------
def warn_shot(frames, env, cues):
    room()
    jay, friend = toy("JAY"), kai()
    pulsed, whisper_, look, lifted = (cu(cues, i) for i in range(4))
    jx = JAY_X - 0.45
    marble, glow = red_marble(marble_pos(jx, -1.0), 0.11, 30.0)
    wash = wash_light()
    tg = kai_tag()
    a = card([("LOOK AT", 0.2, WHITE), ("HIS NAME", 0.26, YELLOW)], (-0.3, -0.6, 3.25), 1.6)
    cam = view(36)
    for f in range(1, frames + 1):
        t = f / FPS
        lift = ramp(t, lifted, lifted + 0.6)
        key(marble, f, loc=marble_pos(jx, -1.0, 0.45 * lift), scale=(0.11 * (1 + 0.3 * beat(t, 1.8)),) * 3)
        set_energy(glow, f, 30 + 50 * beat(t, 1.8))
        set_energy(wash, f, 60 * lift)
        jay_stands(jay, f, t, jx, -1.0, jx + 0.5, -1.5, nod=0.2)
        face_anim(jay, f, t, env[f - 1], wide=0.4, scared=0.8)
        stand(friend, f, KAI_AT[0], KAI_AT[1], face=face_to(KAI_AT[0], KAI_AT[1], jx, -1.0), t=t)
        face_anim(friend, f, t, 0.0, wide=0.2, scared=0.0)
        tag_at(tg, f, t, KAI_AT[0], KAI_AT[1], look)
        pop(a, f, t, look, stop=lifted + 1.2)
        camera_move(cam, f, t, frames, (-0.9, -6.6, 1.8), (-0.8, -5.8, 1.8), (-0.9, 0.0, 1.4), (-0.8, -1.0, 1.7))


# ---- 3: K A 1 -----------------------------------------------------------------------------------------------------------------------------------
def tag_shot(frames, env, cues):
    room()
    jay, friend = toy("JAY"), kai()
    shake, ka, never, cold = (cu(cues, i) for i in range(4))
    jx = JAY_X - 0.45
    marble, glow = red_marble(marble_pos(jx, -1.0, 0.45), 0.11, 30.0)
    wash = wash_light()
    tg = kai_tag()
    a = card([("NOT", 0.2, WHITE), ("KAI", 0.3, RED)], (0.0, -0.6, 3.2), 1.3)
    cam = view(34)
    for f in range(1, frames + 1):
        t = f / FPS
        key(marble, f, loc=marble_pos(jx, -1.0, 0.45), scale=(0.11 * (1 + 0.3 * beat(t, 1.8)),) * 3)
        set_energy(glow, f, 30 + 50 * beat(t, 1.8))
        set_energy(wash, f, 60 + 15 * ramp(t, ka, ka + 0.3))
        jay_stands(jay, f, t, jx, -1.0, jx + 0.5, -1.5, nod=0.2)
        face_anim(jay, f, t, 0.0, wide=0.5, scared=0.9)
        stand(friend, f, KAI_AT[0], KAI_AT[1], face=face_to(KAI_AT[0], KAI_AT[1], jx, -1.0), t=t, nod=0.04)
        face_anim(friend, f, t, 0.0, wide=0.2, scared=0.0)
        grin(friend, f, ramp(t, cold, cold + 0.8))
        tag_at(tg, f, t, KAI_AT[0], KAI_AT[1], 0.0, flip_at=ka, flicker_from=shake)
        pop(a, f, t, never)
        camera_move(cam, f, t, frames, (0.0, -4.6, 2.1), (0.05, -3.9, 2.1), (-0.2, -0.5, 1.9), (0.1, -1.0, 1.9))
        # the voice of the part is Jay's: his mouth is closed here, so the track shows in the narration only


# ---- 4: the puppet ---------------------------------------------------------------------------------------------------------------------------
def smile_shot(frames, env, cues):
    room()
    jay, friend = toy("JAY"), kai()
    stopped, wide, clever, puppet, carry = (cu(cues, i) for i in range(5))
    jx = JAY_X - 0.45
    marble, glow = red_marble(marble_pos(jx, -1.0), 0.11, 30.0)
    wash = wash_light()
    tg = kai_tag()
    a = card([("JUST A", 0.2, WHITE), ("PUPPET", 0.28, RED)], (-0.3, -0.6, 3.1), 1.6)
    b = card([("I NEEDED", 0.18, WHITE), ("THE MARBLE", 0.22, RED)], (-0.3, -0.6, 3.1), 1.6)
    cam = view(34)
    for f in range(1, frames + 1):
        t = f / FPS
        key(marble, f, loc=marble_pos(jx, -1.0), scale=(0.11 * (1 + 0.3 * beat(t, 1.8)),) * 3)
        set_energy(glow, f, 30 + 50 * beat(t, 1.8))
        set_energy(wash, f, 25 + 35 * ramp(t, wide, wide + 1.0))
        jay_stands(jay, f, t, jx, -1.0, jx + 0.5, -1.5, nod=0.1, shake=0.008 * math.sin(40 * t))
        face_anim(jay, f, t, 0.0, wide=0.5, scared=0.9)
        come = ramp(t, puppet, puppet + 1.5)
        kx = KAI_AT[0] - 0.3 * come
        stand(friend, f, kx, KAI_AT[1], face=face_to(kx, KAI_AT[1], jx, -1.0), t=t, step=1.0 if 0 < come < 1 else 0.0)
        face_anim(friend, f, t, env[f - 1] if t >= clever else 0.0, wide=0.3, scared=-0.6 * ramp(t, wide, wide + 0.3))
        grin(friend, f, ramp(t, wide, wide + 0.6))
        tag_at(tg, f, t, kx, KAI_AT[1], 0.0, flip_at=0.0)
        pop(a, f, t, puppet, stop=carry - 0.05)
        pop(b, f, t, carry)
        camera_move(cam, f, t, frames, (-0.8, -6.6, 1.9), (-0.6, -5.6, 1.9), (-0.9, 0.0, 1.5), (-0.7, -1.0, 1.6))


# ---- 5: every light turns red -------------------------------------------------------------------------------------------------------
def red_shot(frames, env, cues):
    room(0.15)
    jay, friend = toy("JAY"), kai()
    bulbs, until, ladder, gone, dark_ = (cu(cues, i) for i in range(5))
    kx = KAI_AT[0] - 0.3
    wash = wash_light()
    marble, glow = red_marble(marble_pos(JAY_X - 0.45, -1.0), 0.11, 25.0)
    tg = kai_tag()
    a = card([("EVERY LIGHT", 0.16, WHITE), ("TURNS RED", 0.22, RED)], (-0.6, -0.6, 3.2), 1.7)
    b = card([("NO WAY", 0.2, WHITE), ("OUT", 0.3, RED)], (-0.6, -0.6, 3.2), 1.3)
    cam = view(32)
    for f in range(1, frames + 1):
        t = f / FPS
        set_energy(wash, f, 60 + 90 * ramp(t, bulbs, until + 1.0))
        run = ramp(t, ladder, ladder + 1.0)
        jx, jy = JAY_X - 0.45 - 0.6 * run, -1.0 + 0.5 * run
        look = (-2.8, 1.6) if run > 0 else (kx, KAI_AT[1])
        stand(jay, f, jx, jy, face=face_to(jx, jy, *look), t=t, arms=HOLD, step=1.0 if 0 < run < 1 else 0.0, nod=0.1)
        face_anim(jay, f, t, 0.0, wide=0.6, scared=0.9)
        key(marble, f, loc=marble_pos(jx, jy), scale=(0.11 * (1 + 0.3 * beat(t, 1.8)),) * 3)
        set_energy(glow, f, 25 + 50 * beat(t, 1.8))
        stand(friend, f, kx, KAI_AT[1], face=face_to(kx, KAI_AT[1], jx, jy), t=t)
        face_anim(friend, f, t, 0.0, wide=0.3, scared=-0.4)
        grin(friend, f, 0.7)
        tag_at(tg, f, t, kx, KAI_AT[1], 0.0, flip_at=0.0)
        pop(a, f, t, bulbs, stop=ladder - 0.05)
        pop(b, f, t, gone)
        camera_move(cam, f, t, frames, (-0.8, -6.6, 2.2), (-0.9, -5.3, 2.0), (-1.0, 0.0, 1.5), (-1.1, 0.0, 1.4))


# ---- 6: give me the marble, and your friend comes back ---------------------------------------------------------------------
def deal_shot(frames, env, cues):
    room(0.15)
    jay, friend = toy("JAY"), kai()
    walked, give, real, looked = (cu(cues, i) for i in range(4))
    jx, jy = -2.5, -0.5
    wash = wash_light()
    marble, glow = red_marble(marble_pos(jx, jy), 0.11, 25.0)
    tg = kai_tag()
    a = card([("YOUR REAL", 0.18, WHITE), ("FRIEND", 0.24, YELLOW)], (-1.3, -0.4, 3.0), 1.5)
    cam = view(34)
    for f in range(1, frames + 1):
        t = f / FPS
        set_energy(wash, f, 120)
        w = ramp(t, walked, walked + 3.0)
        kx, ky = mix((KAI_AT[0] - 0.3, KAI_AT[1]), (-0.9, -0.8), w)
        stand(friend, f, kx, ky, face=face_to(kx, ky, jx, jy), t=t, step=1.0 if 0 < w < 1 else 0.0)
        face_anim(friend, f, t, env[f - 1] if give <= t < looked else 0.0, wide=0.3, scared=-0.2)
        grin(friend, f, 0.5)
        down = ramp(t, looked, looked + 0.5)
        jay_stands(jay, f, t, jx, jy, kx, ky, nod=0.1 + 0.3 * down, shake=0.012 * math.sin(45 * t))
        face_anim(jay, f, t, 0.0, wide=0.6, scared=0.9)
        key(marble, f, loc=marble_pos(jx, jy), scale=(0.11 * (1 + 0.3 * beat(t, 1.8)),) * 3)
        set_energy(glow, f, 25 + 50 * beat(t, 1.8))
        tag_at(tg, f, t, kx, ky, 0.0, flip_at=0.0)
        pop(a, f, t, real, stop=looked + 0.2)
        camera_move(cam, f, t, frames, (-1.2, -5.8, 1.8), (-1.2, -4.7, 1.7), (-1.4, -0.3, 1.5), (-1.5, -0.5, 1.3))


# ---- 7: the marble speaks with Kai's voice -------------------------------------------------------------------------------------
def voice_shot(frames, env, cues):
    room(0.15)
    jay = toy("JAY")
    whisper_, like, its_me, locked, letgo = (cu(cues, i) for i in range(5))
    jx, jy = -2.5, -0.5
    marble, glow = red_marble(marble_pos(jx, jy), 0.11, 40.0)
    a = card([("IT SOUNDS", 0.13, WHITE), ("LIKE KAI", 0.2, PURPLE)], (-2.1, -1.3, 2.0), 1.1)
    b = card([("DO NOT", 0.13, WHITE), ("LET GO", 0.22, RED)], (-2.1, -1.3, 2.0), 1.1)
    cam = view(42)
    for f in range(1, frames + 1):
        t = f / FPS
        talk = ramp(t, like, like + 0.3)
        set_colour(glow, f, mix((1.0, 0.12, 0.1), (0.62, 0.38, 1.0), talk))
        key(marble, f, loc=marble_pos(jx, jy), scale=(0.11 * (1 + 0.3 * beat(t, 1.8)),) * 3)
        set_energy(glow, f, 30 + 70 * beat(t, 1.8))
        jay_stands(jay, f, t, jx, jy, jx + 0.5, jy - 0.5, nod=0.25)
        face_anim(jay, f, t, 0.0, wide=0.5, scared=0.9)
        pop(a, f, t, like, stop=letgo - 0.05)
        pop(b, f, t, letgo)
        camera_move(cam, f, t, frames, (-2.1, -4.3, 1.4), (-2.1, -3.6, 1.3), (-2.0, -1.0, 1.3), (-2.0, -1.0, 1.25))


# ---- 8: two voices -----------------------------------------------------------------------------------------------------------------------------
def both_shot(frames, env, cues):
    room(0.15)
    jay, friend = toy("JAY"), kai()
    two, one, said, fort, redm = (cu(cues, i) for i in range(5))
    jx, jy, kx, ky = -1.7, -1.0, 0.1, -1.05
    wash = wash_light()
    marble, glow = red_marble(marble_pos(jx, jy), 0.11, 40.0)
    tg = kai_tag()
    a = card([("TWO VOICES", 0.2, YELLOW)], (-0.8, -0.6, 3.1), 1.7)
    b = card([("BOTH SAY", 0.18, WHITE), ("TRUST ME", 0.26, RED)], (-0.8, -0.6, 3.1), 1.5)
    cam = view(32)
    for f in range(1, frames + 1):
        t = f / FPS
        set_energy(wash, f, 90)
        flip = 0.5 + 0.5 * math.sin(2 * PI * 0.9 * t)
        set_colour(glow, f, mix((1.0, 0.12, 0.1), (0.62, 0.38, 1.0), flip))
        key(marble, f, loc=marble_pos(jx, jy), scale=(0.11 * (1 + 0.3 * beat(t, 1.8)),) * 3)
        set_energy(glow, f, 30 + 60 * beat(t, 1.8))
        jay_stands(jay, f, t, jx, jy, kx, ky, nod=0.15, shake=0.01 * math.sin(45 * t))
        face_anim(jay, f, t, 0.0, wide=0.6, scared=0.9)
        stand(friend, f, kx, ky, face=face_to(kx, ky, jx, jy), t=t, nod=0.05)
        face_anim(friend, f, t, env[f - 1] if said <= t < fort else 0.0, wide=0.3, scared=-0.2)
        grin(friend, f, 0.5)
        tag_at(tg, f, t, kx, ky, 0.0, flip_at=0.0)
        pop(a, f, t, two, stop=said - 0.05)
        pop(b, f, t, said)
        camera_move(cam, f, t, frames, (-0.7, -7.0, 2.1), (-0.7, -5.6, 1.9), (-0.8, 0.0, 1.5), (-0.8, -0.5, 1.4))


# ---- 9: would you give it to Kai? ---------------------------------------------------------------------------------------------------
def end_shot(frames, env, cues):
    room(0.15)
    jay, friend = toy("JAY"), kai()
    held, dropped, who, would, follow_ = (cu(cues, i) for i in range(5))
    jx, jy, kx, ky = -1.7, -1.0, 0.2, -1.05
    wash = wash_light()
    marble, glow = red_marble((-1.2, -1.8, 1.2), 0.11, 40.0)
    tg = kai_tag()
    a = card([("WHICH ONE", 0.18, WHITE), ("IS GONE?", 0.24, RED)], (-0.7, -0.6, 3.0), 1.6)
    b = card([("GIVE IT TO KAI?", 0.15, WHITE), ("OR LET IT FALL?", 0.15, YELLOW)], (-0.7, -0.6, 3.0), 1.7)
    for body, z, size, colour, wait in (("FOLLOW", 3.25, 0.32, YELLOW, 0.0), ("FOR PART 10", 2.8, 0.24, WHITE, 0.2)):
        word(body, (-0.6, -0.5, z), follow_ + wait, frames, size, colour, drift=0.012, tilt=0.04)
    cam = view(36)
    for f in range(1, frames + 1):
        t = f / FPS
        set_energy(wash, f, 80)
        out = ramp(t, held, held + 0.6)
        flip = 0.5 + 0.5 * math.sin(2 * PI * 0.9 * t)
        set_colour(glow, f, mix((1.0, 0.12, 0.1), (0.62, 0.38, 1.0), flip))
        key(marble, f, loc=(-1.2 + 0.0 * out, -1.8, 1.2), scale=(0.11 * (1 + 0.3 * beat(t, 1.8)),) * 3)
        set_energy(glow, f, 30 + 60 * beat(t, 1.8))
        jay_stands(jay, f, t, jx, jy, -1.2, -1.8, nod=0.2, shake=0.01 * math.sin(45 * t))
        face_anim(jay, f, t, 0.0, wide=0.6, scared=0.9)
        reach = ramp(t, would, would + 0.6)
        stand(friend, f, kx, ky, face=face_to(kx, ky, -1.2, -1.8), t=t, arms={-1: (-1.5 * reach, 0.1, -0.1 * reach)})
        face_anim(friend, f, t, 0.0, wide=0.3, scared=-0.2)
        grin(friend, f, 0.5)
        tag_at(tg, f, t, kx, ky, 0.0, flip_at=0.0)
        pop(a, f, t, who, stop=would - 0.05)
        pop(b, f, t, would, stop=follow_ - 0.05)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((-0.6, -7.0, 2.1), (-0.6, -6.4, 2.0), u), mix((-0.6, 0.0, 1.7), (-0.6, -0.6, 1.6), u))
        screen_dark(cam, f, t >= frames / FPS - 0.12)


SHOTS = {"hand": hand_shot, "warn": warn_shot, "tag": tag_shot, "smile": smile_shot, "red": red_shot, "deal": deal_shot,
         "voice": voice_shot, "both": both_shot, "end": end_shot}


run()
