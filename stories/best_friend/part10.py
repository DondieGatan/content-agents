"""Runs inside Blender: the nine shots of part 10, "The spelling test".
blender -b --factory-startup --python part10.py -- job.json"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
WORLD = os.path.join(HERE, "world.py")
exec(compile(open(WORLD, encoding="utf-8").read(), WORLD, "exec"))   # the cast, the places and run()
CAST.update({"JAYC": dict(CAST["JAY"])})                             # the copy of Jay
NIGHT_FILE = os.path.join(HERE, "night.py")
exec(compile(open(NIGHT_FILE, encoding="utf-8").read(), NIGHT_FILE, "exec"))   # the hall and the tools the later parts share

TABLE_AT = (0.3, 0.55)         # the old table inside the tree house
THIRD = (0.3, 1.45)            # the third chair, pulled out behind the table
KAI_AT = (0.2, -1.05)          # where the fake Kai stands at the start of the part
JAY_AT = (-1.7, -1.0)          # where Jay stands at the start of the part


# ---- the room (same as the end of part 9) -------------------------------------------------------------------------------------------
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


# ---- part 10 helpers ----------------------------------------------------------------------------------------------------------------------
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


def kai_tag():
    """The name over the fake Kai: K A I, which can flip to K A 1. Returns (tag, the I, the 1)."""
    g, words = tag([("KA", -0.07, 0.15, WHITE), ("I", 0.1, 0.15, WHITE), ("1", 0.1, 0.15, RED)], 0.62)
    return g, words[1], words[2]


def tag_at(tg, f, t, kx, ky, show_at, flip_at=None, flicker_from=None):
    """Put the name over the fake Kai at (kx, ky); it stays K A 1 from flip_at."""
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


def marble_fx(marble, glow, f, t, jx, jy, lift=0.0, base=30.0, swing=50.0, rate=1.8):
    key(marble, f, loc=marble_pos(jx, jy, lift), scale=(0.11 * (1 + 0.3 * beat(t, rate)),) * 3)
    set_energy(glow, f, base + swing * beat(t, rate))


# ---- 1: I chose a test --------------------------------------------------------------------------------------------------------------------
def test_shot(frames, env, cues):
    room(0.15)
    jay, friend = toy("JAY"), kai()
    side, chose, spell, first = (cu(cues, i) for i in range(4))
    wash = wash_light()
    marble, glow = red_marble(marble_pos(*JAY_AT), 0.11, 30.0)
    tg = kai_tag()
    a = card([("NOT A SIDE", 0.18, WHITE), ("A TEST", 0.28, YELLOW)], (-0.7, -0.6, 2.6), 1.7)
    b = card([("SPELL YOUR", 0.17, WHITE), ("NAME", 0.28, RED)], (-0.7, -0.6, 2.6), 1.7)
    cam = view(36)
    for f in range(1, frames + 1):
        t = f / FPS
        set_energy(wash, f, 70)
        marble_fx(marble, glow, f, t, *JAY_AT)
        jay_stands(jay, f, t, JAY_AT[0], JAY_AT[1], KAI_AT[0], KAI_AT[1], nod=0.2)
        face_anim(jay, f, t, env[f - 1] if t < first else 0.0, wide=0.4, scared=0.7)
        stand(friend, f, KAI_AT[0], KAI_AT[1], face=face_to(KAI_AT[0], KAI_AT[1], *JAY_AT), t=t, nod=0.04)
        face_anim(friend, f, t, 0.0, wide=0.2, scared=0.0)
        grin(friend, f, 0.5)
        tag_at(tg, f, t, KAI_AT[0], KAI_AT[1], 0.0, flip_at=0.0)
        pop(a, f, t, 0.3, stop=spell - 0.05)
        pop(b, f, t, spell)
        camera_move(cam, f, t, frames, (-0.7, -6.8, 1.9), (-0.7, -5.8, 1.8), (-0.8, 0.0, 1.4), (-0.8, -0.6, 1.5))


# ---- 2: K A 1 ------------------------------------------------------------------------------------------------------------------------------------
def slip_shot(frames, env, cues):
    room(0.15)
    jay, friend = toy("JAY"), kai()
    said, twitch, number, turned = (cu(cues, i) for i in range(4))
    wash = wash_light()
    marble, glow = red_marble(marble_pos(*JAY_AT), 0.11, 30.0)
    tg = kai_tag()
    a = card([("K  A  ONE", 0.22, RED)], (0.0, -0.6, 3.0), 1.6)
    b = card([("IT CAN NOT SAY", 0.15, WHITE), ("THE LETTER I", 0.2, YELLOW)], (0.0, -0.6, 3.0), 1.7)
    cam = view(34)
    for f in range(1, frames + 1):
        t = f / FPS
        set_energy(wash, f, 70 + 25 * ramp(t, twitch, twitch + 0.4))
        marble_fx(marble, glow, f, t, *JAY_AT)
        jay_stands(jay, f, t, JAY_AT[0], JAY_AT[1], KAI_AT[0], KAI_AT[1], nod=0.15)
        face_anim(jay, f, t, 0.0, wide=0.5, scared=0.7)
        stand(friend, f, KAI_AT[0], KAI_AT[1], face=face_to(KAI_AT[0], KAI_AT[1], *JAY_AT), t=t, nod=0.06 * math.sin(30 * t) * ramp(t, twitch, twitch + 0.2))
        face_anim(friend, f, t, env[f - 1] if t < twitch else 0.0, wide=0.3, scared=-0.3 * ramp(t, twitch, twitch + 0.3))
        grin(friend, f, 0.5)
        tag_at(tg, f, t, KAI_AT[0], KAI_AT[1], 0.0, flip_at=0.0)
        pop(a, f, t, said, stop=number - 0.05)
        pop(b, f, t, number)
        camera_move(cam, f, t, frames, (0.1, -4.8, 2.0), (0.15, -4.0, 2.0), (0.0, -0.5, 1.8), (0.1, -1.0, 1.8))


# ---- 3: the marble spells it right ------------------------------------------------------------------------------------------------
def pass_shot(frames, env, cues):
    room(0.15)
    jay = toy("JAY")
    glowed, spelled, perfect, knew, real = (cu(cues, i) for i in range(5))
    jx, jy = -2.2, -0.6
    marble, glow = red_marble(marble_pos(jx, jy), 0.11, 40.0)
    a = card([("K  A  I", 0.3, PURPLE)], (-2.0, -1.2, 1.95), 0.7)
    b = card([("THE REAL", 0.15, WHITE), ("KAI", 0.26, PURPLE)], (-2.0, -1.2, 1.95), 0.7)
    cam = view(42)
    for f in range(1, frames + 1):
        t = f / FPS
        purple = ramp(t, glowed, glowed + 0.4)
        set_colour(glow, f, mix((1.0, 0.12, 0.1), (0.62, 0.38, 1.0), purple))
        marble_fx(marble, glow, f, t, jx, jy, base=40.0, swing=70.0)
        jay_stands(jay, f, t, jx, jy, jx + 0.5, jy - 0.5, nod=0.25)
        face_anim(jay, f, t, env[f - 1] if t >= knew else 0.0, wide=0.5, scared=0.6 - 0.4 * ramp(t, perfect, perfect + 0.6))
        pop(a, f, t, spelled, stop=knew - 0.05)
        pop(b, f, t, real)
        camera_move(cam, f, t, frames, (-2.0, -4.3, 1.4), (-2.0, -3.6, 1.35), (-2.0, -0.9, 1.3), (-2.0, -0.9, 1.25))


# ---- 4: the fake Kai screams and charges ---------------------------------------------------------------------------------------
def rage_shot(frames, env, cues):
    room(0.15)
    jay, friend = toy("JAY"), kai()
    scream, give, ran, shook = (cu(cues, i) for i in range(4))
    wash = wash_light()
    jx, jy = JAY_AT
    marble, glow = red_marble(marble_pos(jx, jy), 0.11, 30.0)
    tg = kai_tag()
    a = card([("GIVE IT", 0.2, RED), ("TO ME!", 0.28, RED)], (-0.7, -0.6, 3.0), 1.7)
    cam = view(34)
    for f in range(1, frames + 1):
        t = f / FPS
        set_energy(wash, f, 90 + 60 * ramp(t, scream, scream + 0.3))
        marble_fx(marble, glow, f, t, jx, jy)
        run = ramp(t, ran, ran + 1.4)
        kx = KAI_AT[0] - 0.9 * run
        stand(friend, f, kx, KAI_AT[1], face=face_to(kx, KAI_AT[1], jx, jy), t=t, step=1.0 if 0 < run < 1 else 0.0,
              arms={-1: (-1.5 * ramp(t, give, give + 0.4), 0.1, 0.0)})
        face_anim(friend, f, t, env[f - 1] if t < ran else 0.0, wide=0.8, scared=-0.8)
        grin(friend, f, 0.9)
        tag_at(tg, f, t, kx, KAI_AT[1], 0.0, flip_at=0.0)
        sh = 0.02 * math.sin(50 * t) * ramp(t, ran, ran + 0.3)
        jay_stands(jay, f, t, jx, jy, kx, KAI_AT[1], nod=0.1, shake=sh)
        face_anim(jay, f, t, 0.0, wide=0.7, scared=1.0)
        pop(a, f, t, give, stop=shook)
        camera_move(cam, f, t, frames, (-0.7, -6.6, 1.9), (-0.7, -5.4, 1.8), (-0.8, 0.0, 1.5), (-0.9, -0.8, 1.5))


# ---- 5: no, you are not welcome here --------------------------------------------------------------------------------------------
def no_shot(frames, env, cues):
    room(0.15)
    jay, friend = toy("JAY"), kai()
    touch, takes, looked, no_, welcome = (cu(cues, i) for i in range(5))
    wash = wash_light()
    jx, jy = JAY_AT
    kx, ky = -0.6, -1.05
    marble, glow = red_marble(marble_pos(jx, jy), 0.11, 30.0)
    tg = kai_tag()
    a = card([("HE ONLY TAKES", 0.14, WHITE), ("WHAT YOU GIVE", 0.16, YELLOW)], (-0.8, -0.6, 3.0), 1.6)
    b = card([("NO.", 0.3, WHITE), ("NOT WELCOME", 0.2, RED)], (-0.8, -0.6, 3.0), 1.6)
    cam = view(34)
    for f in range(1, frames + 1):
        t = f / FPS
        set_energy(wash, f, 150)
        marble_fx(marble, glow, f, t, jx, jy)
        stand(friend, f, kx, ky, face=face_to(kx, ky, jx, jy), t=t, nod=0.05, arms={-1: (-1.4, 0.1, 0.0)})
        face_anim(friend, f, t, 0.0, wide=0.8, scared=-0.6)
        grin(friend, f, 0.9)
        tag_at(tg, f, t, kx, ky, 0.0, flip_at=0.0)
        jay_stands(jay, f, t, jx, jy, kx, ky, nod=0.15 - 0.1 * ramp(t, looked, looked + 0.4))
        face_anim(jay, f, t, env[f - 1] if t >= no_ else 0.0, wide=0.4, scared=0.7 - 0.4 * ramp(t, no_, no_ + 0.5))
        pop(a, f, t, takes, stop=no_ - 0.05)
        pop(b, f, t, no_)
        camera_move(cam, f, t, frames, (-1.0, -6.2, 1.8), (-1.0, -5.0, 1.7), (-1.2, 0.0, 1.5), (-1.2, -1.0, 1.55))


# ---- 6: the fake Kai is blown away -----------------------------------------------------------------------------------------------
def gone_shot(frames, env, cues):
    room(0.15)
    jay, friend = toy("JAY"), kai()
    burst, wind, cracked, ladder = (cu(cues, i) for i in range(4))
    wash = wash_light()
    jx, jy = JAY_AT
    marble, glow = red_marble(marble_pos(jx, jy), 0.11, 30.0)
    tg = kai_tag()
    a = card([("NOT WELCOME", 0.17, WHITE), ("GONE", 0.3, RED)], (-0.7, -0.6, 3.0), 1.7)
    cam = view(34)
    for f in range(1, frames + 1):
        t = f / FPS
        away = ramp(t, cracked, cracked + 1.3)
        set_energy(wash, f, 150 * (1 - 0.7 * ramp(t, wind, cracked + 1.0)))
        marble_fx(marble, glow, f, t, jx, jy)
        kx = -0.6 + 7.0 * away * away
        stand(friend, f, kx, -1.05, face=face_to(kx, -1.05, jx, jy), t=t, step=0.0, nod=0.1 * math.sin(40 * t) * ramp(t, wind, cracked))
        face_anim(friend, f, t, 0.0, wide=0.8, scared=-0.6)
        grin(friend, f, 0.6)
        tag_at(tg, f, t, kx, -1.05, 0.0, flip_at=0.0)
        jay_stands(jay, f, t, jx, jy, -0.6, -1.05, nod=0.1, shake=0.01 * math.sin(40 * t))
        face_anim(jay, f, t, 0.0, wide=0.6, scared=0.8)
        pop(a, f, t, cracked, stop=ladder + 1.0)
        camera_move(cam, f, t, frames, (-0.8, -6.4, 1.9), (-0.8, -5.2, 1.8), (-1.0, 0.0, 1.5), (-1.1, -0.8, 1.5))


# ---- 7: quiet --------------------------------------------------------------------------------------------------------------------------------------
def quiet_shot(frames, env, cues):
    room(0.3)
    jay = toy("JAY")
    silence, green, breath, ask = (cu(cues, i) for i in range(4))
    wash = wash_light()
    jx, jy = -1.2, -0.6
    marble, glow = red_marble(marble_pos(jx, jy), 0.11, 30.0)
    a = card([("SILENCE", 0.26, WHITE)], (-0.8, -0.4, 2.8), 1.3)
    b = card([("KAI, ARE YOU", 0.15, WHITE), ("OKAY?", 0.26, PURPLE)], (-0.8, -0.4, 2.8), 1.5)
    cam = view(36)
    for f in range(1, frames + 1):
        t = f / FPS
        g = ramp(t, green, green + 1.0)
        set_colour(wash, f, mix((1.0, 0.1, 0.08), (0.3, 1.0, 0.35), g))
        set_energy(wash, f, 60 * (1 - ramp(t, silence, silence + 0.5)) + 50 * g)
        marble_fx(marble, glow, f, t, jx, jy, base=20.0, swing=30.0, rate=1.2)
        jay_stands(jay, f, t, jx, jy, jx + 0.5, jy - 0.5, nod=0.1 + 0.1 * math.sin(2 * PI * 0.3 * t))
        face_anim(jay, f, t, env[f - 1] if t >= ask else 0.0, wide=0.2, scared=0.5 - 0.4 * ramp(t, breath, breath + 1.0))
        pop(a, f, t, silence, stop=green + 1.0)
        pop(b, f, t, ask)
        camera_move(cam, f, t, frames, (-1.0, -5.6, 1.7), (-1.0, -4.6, 1.6), (-1.1, 0.0, 1.4), (-1.1, -0.7, 1.4))


# ---- 8: a crack --------------------------------------------------------------------------------------------------------------------------------------
def crack_shot(frames, env, cues):
    room(0.3)
    jay = toy("JAY")
    split, thanks, scared_, strange = (cu(cues, i) for i in range(4))
    jx, jy = -1.6, -0.6
    marble, glow = red_marble(marble_pos(jx, jy), 0.11, 40.0)
    a = card([("A TINY", 0.2, WHITE), ("CRACK", 0.3, RED)], (-1.45, -1.2, 2.0), 0.65)
    b = card([("THANK YOU", 0.2, PURPLE), ("JAY", 0.28, WHITE)], (-1.45, -1.2, 2.0), 0.65)
    cam = view(46)
    for f in range(1, frames + 1):
        t = f / FPS
        talk = ramp(t, thanks, thanks + 0.3)
        set_colour(glow, f, mix((1.0, 0.12, 0.1), (0.62, 0.38, 1.0), talk * (0.5 + 0.5 * math.sin(2 * PI * 1.1 * t))))
        marble_fx(marble, glow, f, t, jx, jy, base=40.0, swing=80.0, rate=2.2)
        jay_stands(jay, f, t, jx, jy, jx + 0.5, jy - 0.5, nod=0.3)
        face_anim(jay, f, t, 0.0, wide=0.6, scared=0.5)
        pop(a, f, t, split, stop=thanks - 0.05)
        pop(b, f, t, thanks, stop=strange)
        camera_move(cam, f, t, frames, (-1.5, -4.0, 1.4), (-1.5, -3.2, 1.35), (-1.45, -1.0, 1.3), (-1.45, -1.0, 1.25))


# ---- 9: the letter, learned from you -----------------------------------------------------------------------------------------------
def end_shot(frames, env, cues):
    room(0.15)
    jay = toy("JAY")
    say, letter, learned, hot, lake, follow_ = (cu(cues, i) for i in range(6))
    jx, jy = -1.7, -0.8
    wash = wash_light()
    marble, glow = red_marble(marble_pos(jx, jy), 0.11, 40.0)
    a = card([("I LEARNED", 0.18, WHITE), ("IT FROM YOU", 0.2, RED)], (-1.0, -0.6, 2.9), 1.6)
    b = card([("THROW IT IN", 0.17, WHITE), ("THE LAKE?", 0.26, YELLOW)], (-1.0, -0.6, 2.9), 1.6)
    for body, z, size, colour, wait in (("FOLLOW", 2.75, 0.26, YELLOW, 0.0), ("FOR PART 11", 2.4, 0.19, WHITE, 0.2)):
        word(body, (-1.3, -0.5, z), follow_ + wait, frames, size, colour, drift=0.012, tilt=0.04)
    cam = view(38)
    for f in range(1, frames + 1):
        t = f / FPS
        heat = ramp(t, hot, hot + 0.8)
        set_energy(wash, f, 60 * heat)
        set_colour(glow, f, mix((0.62, 0.38, 1.0), (1.0, 0.12, 0.1), ramp(t, letter, learned)))
        marble_fx(marble, glow, f, t, jx, jy, base=40.0, swing=40.0 + 60 * heat)
        jay_stands(jay, f, t, jx, jy, jx + 0.5, jy - 0.5, nod=0.2, shake=0.01 * math.sin(45 * t) * heat)
        face_anim(jay, f, t, env[f - 1] if t < letter else 0.0, wide=0.5, scared=0.4 + 0.6 * heat)
        pop(a, f, t, learned, stop=lake - 0.05)
        pop(b, f, t, lake, stop=follow_ - 0.05)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((-1.0, -6.6, 2.0), (-1.2, -5.0, 1.8), u), mix((-1.2, 0.0, 1.4), (-1.5, -0.9, 1.35), u))
        screen_dark(cam, f, t >= frames / FPS - 0.12)


SHOTS = {"test": test_shot, "slip": slip_shot, "pass": pass_shot, "rage": rage_shot, "no": no_shot, "gone": gone_shot,
         "quiet": quiet_shot, "crack": crack_shot, "end": end_shot}


run()
