"""Runs inside Blender: the ten shots of part 7, "The third chair".
blender -b --factory-startup --python part7.py -- job.json"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
WORLD = os.path.join(HERE, "world.py")
exec(compile(open(WORLD, encoding="utf-8").read(), WORLD, "exec"))   # the cast, the places and run()
CAST.update({"JAYC": dict(CAST["JAY"])})                             # the copy of Jay waiting in the chair
NIGHT_FILE = os.path.join(HERE, "night.py")
exec(compile(open(NIGHT_FILE, encoding="utf-8").read(), NIGHT_FILE, "exec"))   # the hall and the tools the later parts share

TREE_AT = (0.1, 2.4)           # the tree house in the field
TABLE_AT = (0.3, 0.55)         # the old table inside it
THIRD = (0.3, 1.45)            # the third chair, pulled out behind the table
GIFT_AT = (0.55, 0.4)          # the gift under the tree house


# ---- the Christmas tree house ---------------------------------------------------------------------------------------------------------
def string_of_lights(a, b, n, sag=0.12):
    """A string of coloured bulbs from a to b. Returns the bulbs, so they can twinkle (and go out)."""
    shades = [mat("bulb%d" % i, c, emit=7.0) for i, c in enumerate(((255, 40, 40), (70, 255, 100), (255, 210, 60), (90, 160, 255)))]
    bulbs = []
    for i in range(n):
        u = i / (n - 1)
        pos = (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u, a[2] + (b[2] - a[2]) * u - sag * math.sin(PI * u))
        bulbs.append(sphere(pos, (0.07,) * 3, shades[i % 4], segs=8))
    return bulbs


def christmas_house():
    """The tree house wrapped in Christmas lights. Returns every bulb."""
    x, y = TREE_AT
    treehouse(x, y, True)
    bulbs = string_of_lights((x - 1.25, y - 0.78, 2.12), (x + 1.25, y - 0.78, 2.12), 14)
    bulbs += string_of_lights((x - 1.0, y - 0.96, 3.4), (x + 1.0, y - 0.96, 3.4), 11, 0.08)
    bulbs += string_of_lights((x - 1.05, y - 0.55, 3.55), (x - 1.05, y - 0.55, 2.3), 6, 0.0)
    bulbs += string_of_lights((x + 1.05, y - 0.55, 3.55), (x + 1.05, y - 0.55, 2.3), 6, 0.0)
    bulbs += string_of_lights((x - 0.62, y - 0.2, 0.3), (x - 0.62, y - 0.2, 1.9), 7, 0.0)
    return bulbs


def twinkle(bulbs, f, t, out_at=None):
    """The bulbs shimmer; from out_at on they are dark."""
    dark = ramp(t, out_at, out_at + 0.08) if out_at is not None else 0.0
    for i, b in enumerate(bulbs):
        s = (0.9 + 0.3 * math.sin(5.0 * t + i * 1.7)) * (1.0 - dark)
        key(b, f, scale=(max(0.07 * s, 0.001),) * 3)


def snow(frames, n=44):
    """Little white flakes drifting down in front of the tree house."""
    flake = mat("flake", (255, 255, 255), emit=1.6)
    for i in range(n):
        x0, y0 = -4.0 + 8.0 * ((i * 0.618) % 1.0), -3.5 + 7.5 * ((i * 0.381) % 1.0)
        o = sphere((x0, y0, 3.0), (0.035,) * 3, flake, segs=6)
        speed, drift = 0.5 + 0.6 * ((i * 0.77) % 1.0), 0.4 + 0.4 * ((i * 0.43) % 1.0)
        for f in range(1, frames + 1):
            t = f / FPS
            z = 6.0 - ((6.0 - 0.1) * 0.0) - (speed * t + 6.0 * ((i * 0.29) % 1.0)) % 6.0
            key(o, f, loc=(x0 + drift * math.sin(1.3 * t + i), y0, z))


def make_gift(x, y):
    """A red gift with a gold ribbon. Returns (the box, its lid)."""
    red, gold = mat("giftred", (205, 34, 44), rough=0.5), mat("giftgold", (250, 196, 60), rough=0.3, emit=0.25)
    g = empty((x, y, 0.0))
    box((0, 0, 0.3), (0.62, 0.62, 0.6), red, 0.03, g)
    box((0, 0, 0.3), (0.12, 0.64, 0.62), gold, 0.01, g)
    box((0, 0, 0.3), (0.64, 0.12, 0.62), gold, 0.01, g)
    lid = empty((0, 0, 0.6), g)
    box((0, 0, 0.06), (0.68, 0.68, 0.12), red, 0.03, lid)
    box((0, 0, 0.065), (0.12, 0.7, 0.13), gold, 0.01, lid)
    box((0, 0, 0.065), (0.7, 0.12, 0.13), gold, 0.01, lid)
    for side in (-1, 1):
        sphere((side * 0.1, 0, 0.17), (0.11, 0.07, 0.07), gold, lid, segs=10)
    return g, lid


# ---- the tree house inside ------------------------------------------------------------------------------------------------------------------
def make_chair(x, y, tall=False):
    """A chair whose sitter faces -y at rest; turn the returned empty about z to turn it. A tall chair hides whoever sits in it."""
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
    """The old table with a mug on it and two chairs. Returns the mug's position, for the steam."""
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
    cyl((mug[0] + 0.1, mug[1], mug[2] + 0.08), 0.03, 0.12, mat("mugwhite", (240, 240, 240), rough=0.3), rot=(PI / 2, 0, 0))
    return mug


def steam(origin, frames, n=7):
    """White puffs curling up from the mug."""
    puff = mat("steam", (255, 255, 255), emit=0.7)
    for i in range(n):
        o = box(origin, (0.07,) * 3, puff, 0.02)
        for f in range(1, frames + 1):
            u = ((f / FPS) * 0.55 + i / n) % 1.0
            key(o, f, loc=(origin[0] + 0.07 * math.sin(7 * u + i * 2), origin[1], origin[2] + 0.2 + 0.85 * u),
                rot=(u * 3, u * 2, u * 4), scale=(max(math.sin(PI * u), 0.01) * 1.3,) * 3)


def front_pair(jay, friend, f, t, x=-1.25, face_at=THIRD, scared=0.6, arms_friend=None, back=0.0):
    """Jay and Kai standing in front of the table, looking at the third chair."""
    stand(jay, f, x - 0.1 * back, -1.0 - 0.3 * back, face=face_to(x - 0.1 * back, -1.0 - 0.3 * back, *face_at), t=t)
    face_anim(jay, f, t, 0.0, wide=0.5, scared=scared)
    stand(friend, f, x + 0.9 - 0.1 * back, -1.2 - 0.3 * back, face=face_to(x + 0.9, -1.2, *face_at), t=t, arms=arms_friend)
    face_anim(friend, f, t, 0.0, wide=0.5, scared=scared)


# ---- 1: an invite from Kai -------------------------------------------------------------------------------------------------------
def cocoa(frames, env, cues):
    hall(warm=0.75, opened=0.0)
    jay, friend = jay_with_phone(), kai()
    later, buzz, invite, right = cues[0], cues[1], cues[2], cues[3]
    a = card([("3 NIGHTS LATER", 0.17, GREY)], (0.1, -0.4, 3.35), 1.6)
    b = card([("NEW INVITE", 0.2, YELLOW), ("from Kai", 0.2, WHITE)], (0.5, -0.4, 3.3), 1.6)
    c = card([("KAI IS", 0.2, WHITE), ("RIGHT HERE", 0.22, GREEN)], (0.1, -0.4, 3.3), 1.6)
    cam = view()
    for f in range(1, frames + 1):
        t = f / FPS
        buzzing = ramp(t, buzz, buzz + 0.1) * (1 - ramp(t, buzz + 0.8, buzz + 0.9))
        stand(friend, f, -0.45, -0.3, face=face_to(-0.45, -0.3, 0.1, -0.5), t=t, nod=0.06)
        face_anim(friend, f, t, 0.0, wide=0.2 * ramp(t, right, right + 0.3), scared=0.5 * ramp(t, right, right + 0.3))
        jay_holds(jay, f, t, x=0.8, y=-0.3, face=-0.8, shake=0.012 * math.sin(60 * t) * buzzing)
        face_anim(jay, f, t, env[f - 1] if t < right else 0.0, wide=0.3 + 0.4 * ramp(t, invite, invite + 0.3), scared=0.3 + 0.4 * ramp(t, invite, invite + 0.3))
        phone_colour(f, 0.0)
        pop(a, f, t, later, stop=buzz - 0.05)
        pop(b, f, t, invite, stop=right - 0.05)
        pop(c, f, t, right)
        camera_move(cam, f, t, frames, (0.7, -7.8, 2.2), (0.3, -6.6, 2.15), (-0.1, 0.6, 1.7), (0.1, 0.6, 1.75))


# ---- 2: my old account -------------------------------------------------------------------------------------------------------------------
def mine(frames, env, cues):
    hall(warm=0.6, opened=0.0)
    jay, friend = jay_with_phone(), kai()
    whisper, password, name = cues[0], cues[1], cues[2]
    a = card([("MY OLD", 0.18, WHITE), ("ACCOUNT", 0.24, YELLOW)], (-0.2, -0.4, 3.3), 1.6)
    b = card([("PASSWORD LOST", 0.15, WHITE), ("2 YEARS AGO", 0.2, RED)], (-0.2, -0.4, 3.3), 1.7)
    c = card([("SOMEBODY IS", 0.17, WHITE), ("WEARING MY NAME", 0.19, RED)], (-0.2, -0.4, 3.3), 1.9)
    cam = view()
    for f in range(1, frames + 1):
        t = f / FPS
        stand(friend, f, -0.5, -0.3, face=face_to(-0.5, -0.3, 0.7, -0.4), t=t, look=-0.2 * math.sin(2 * t))
        face_anim(friend, f, t, env[f - 1], wide=0.5, scared=0.8)
        jay_holds(jay, f, t, x=0.8, y=-0.3, face=-0.8, nod=0.12)
        face_anim(jay, f, t, 0.0, wide=0.4, scared=0.6)
        phone_colour(f, 0.15 * ramp(t, name, name + 1.0))
        pop(a, f, t, whisper, stop=password - 0.05)
        pop(b, f, t, password, stop=name - 0.05)
        pop(c, f, t, name)
        camera_move(cam, f, t, frames, (0.1, -7.6, 2.2), (-0.2, -5.6, 2.1), (0.0, 0.6, 1.7), (-0.35, 0.5, 1.8))


# ---- 3: we join together -------------------------------------------------------------------------------------------------------------------
def join(frames, env, cues):
    hall(warm=0.6, opened=0.0)
    jay, friend = jay_with_phone(), kai()
    delete, place, joined = cues[0], cues[1], cues[2]
    a = card([("DELETE", 0.3, RED)], (0.2, -0.4, 3.3), 1.3)
    b = card([("OUR PLACE", 0.24, GREEN)], (0.2, -0.4, 3.3), 1.5)
    button = card([("JOIN", 0.34, GREEN)], (0.2, -0.4, 3.2), 1.2)
    cam = view()
    for f in range(1, frames + 1):
        t = f / FPS
        close = ramp(t, joined - 0.4, joined + 0.2)
        stand(friend, f, -0.15 + 0.15 * close, -0.4, face=face_to(-0.15, -0.4, 0.75, -0.3), t=t, nod=0.1)
        face_anim(friend, f, t, 0.0, wide=0.3, scared=0.4)
        jay_holds(jay, f, t, x=0.75, y=-0.3, face=-0.8, nod=0.1)
        face_anim(jay, f, t, env[f - 1] if t < place else 0.0, wide=0.3, scared=0.4)
        phone_colour(f, 0.0)
        squish = 1 - 0.2 * math.sin(PI * ramp(t, joined + 0.9, joined + 1.15))
        pop(a, f, t, delete, stop=place - 0.05)
        pop(b, f, t, place, stop=joined - 0.05)
        pop(button, f, t, joined, base=squish)
        camera_move(cam, f, t, frames, (0.7, -7.6, 2.2), (0.35, -5.6, 2.0), (0.1, 0.6, 1.7), (0.3, -0.3, 1.8))
        screen_dark(cam, f, t >= frames / FPS - 0.1)


# ---- 4: Fort Pickle in lights --------------------------------------------------------------------------------------------------------------
def lights(frames, env, cues):
    field(False)
    bulbs = christmas_house()
    snow(frames)
    box_, lid = make_gift(*GIFT_AT)
    jay, friend = toy("JAY"), kai()
    fort, red, under, tag_ = cues[0], cues[1], cues[2], cues[3]
    a = card([("FORT PICKLE", 0.24, GREEN)], (-0.9, -1.3, 3.4), 1.7)
    b = card([("ONE GIFT", 0.22, YELLOW)], (0.9, -0.3, 2.4), 1.3)
    c = card([("FOR JAY", 0.34, WHITE)], (0.4, -0.3, 2.5), 1.3)
    cam = lens(3.2)
    cam.data.lens = 34
    for f in range(1, frames + 1):
        t = f / FPS
        go = ramp(t, 0.0, tag_ + 1.8)
        walking = 1.0 if go < 1.0 else 0.0
        for who, x0, dx in ((jay, -0.8, 0.0), (friend, 0.2, 0.0)):
            stand(who, f, x0 + 0.25 * go, -3.4 + 2.1 * go, face=PI - 0.05, t=t, step=walking * 0.9, phase=0.5 * (who is friend))
            face_anim(who, f, t, 0.0, wide=0.4, scared=0.2)
        twinkle(bulbs, f, t)
        key(lid, f, rot=(0, 0, 0))
        pop(a, f, t, fort, stop=under - 0.05)
        pop(b, f, t, under, stop=tag_ - 0.05)
        pop(c, f, t, tag_)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.2, -9.6, 2.5), (0.3, -7.2, 1.9), u), mix((0.0, 1.5, 2.2), (0.4, 1.4, 1.2), u))


# ---- 5: the red marble ---------------------------------------------------------------------------------------------------------------------------
def gift(frames, env, cues):
    field(False)
    bulbs = christmas_house()
    snow(frames)
    box_, lid = make_gift(*GIFT_AT)
    marble = sphere((GIFT_AT[0], GIFT_AT[1], 0.6), (0.13,) * 3, mat("redmarble", (255, 40, 40), rough=0.1, emit=1.5, coat=1.0))
    glow = light("POINT", (GIFT_AT[0], GIFT_AT[1] - 0.4, 1.0), 0, (1.0, 0.1, 0.1), shadow_soft_size=0.2)
    jay, friend = toy("JAY"), kai()
    marble_at, cried, note, welcome, seat = cues[0], cues[1], cues[2], cues[3], cues[4]
    a = card([("A RED", 0.2, WHITE), ("MARBLE", 0.26, RED)], (0.55, -0.6, 2.6), 1.3)
    b = card([("A NOTE", 0.24, YELLOW)], (0.55, -0.6, 2.6), 1.3)
    c = card([("WELCOME HOME,", 0.14, WHITE), ("JAY", 0.28, YELLOW), ("I kept your seat warm", 0.11, GREY)], (0.55, -0.6, 2.7), 1.9)
    cam = lens(3.2)
    for f in range(1, frames + 1):
        t = f / FPS
        open_ = ramp(t, 0.15, 0.7)
        up = ramp(t, 0.5, 1.4)
        key(lid, f, loc=(0.0, 0.0, 0.6 + 0.4 * open_), rot=(0.0, -0.9 * open_, 0.0))
        key(marble, f, loc=(GIFT_AT[0], GIFT_AT[1], 0.55 + 0.5 * up + 0.04 * math.sin(3 * t)), scale=(0.13 * max(up, 0.01),) * 3)
        glow.data.energy = 40 * up
        glow.data.keyframe_insert("energy", frame=f)
        for who, x, ph in ((jay, -0.25, 0.0), (friend, 1.35, 0.5)):
            stand(who, f, x, 1.6, face=face_to(x, 1.6, *GIFT_AT) + 0.15 * (1 if x < 0.5 else -1), t=t, phase=ph, nod=0.35)
            face_anim(who, f, t, env[f - 1] if (who is jay and t < note) else 0.0, wide=0.5, scared=0.5)
        twinkle(bulbs, f, t)
        pop(a, f, t, marble_at, stop=note - 0.05)
        pop(b, f, t, note, stop=welcome - 0.05)
        pop(c, f, t, welcome)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.55, -2.9, 1.3), (0.55, -1.9, 1.15), u), mix((0.55, 1.0, 1.0), (0.55, 0.8, 1.0), u))


# ---- 6: the third chair ----------------------------------------------------------------------------------------------------------------------
def ladder(frames, env, cues):
    inside()
    mug = table_set()
    steam(mug, frames)
    third = make_chair(*THIRD, tall=True)
    jay, friend = toy("JAY"), kai()
    climbed, two, pulled = cues[0], cues[1], cues[2]
    a = card([("OUR OLD TABLE", 0.17, WHITE)], (-0.4, -0.4, 3.5), 1.7)
    b = card([("A THIRD CHAIR", 0.2, YELLOW), ("STILL STEAMING", 0.18, RED)], (0.4, -0.4, 3.5), 1.9)
    cam = view(30)
    for f in range(1, frames + 1):
        t = f / FPS
        key(third, f, rot=(0, 0, PI))
        stand(jay, f, -2.4 + 0.8 * ramp(t, 0.0, climbed + 0.6), -1.0, face=face_to(-2.4, -1.0, *THIRD), t=t, step=1.0 if t < climbed + 0.6 else 0.0)
        face_anim(jay, f, t, env[f - 1] if t < two else 0.0, wide=0.4, scared=0.4)
        stand(friend, f, -1.4 + 0.8 * ramp(t, 0.0, climbed + 0.6), -1.3, face=face_to(-1.4, -1.3, *THIRD), t=t, step=1.0 if t < climbed + 0.6 else 0.0, phase=0.5)
        face_anim(friend, f, t, 0.0, wide=0.4, scared=0.4)
        pop(a, f, t, two, stop=pulled - 0.05)
        pop(b, f, t, pulled)
        camera_move(cam, f, t, frames, (0.8, -6.8, 2.4), (0.5, -5.2, 2.2), (0.3, 0.9, 1.3), (0.3, 1.1, 1.2))


# ---- 7: Kai is typing ------------------------------------------------------------------------------------------------------------------------------
def typing(frames, env, cues):
    lamp = inside()
    mug = table_set()
    steam(mug, frames)
    third = make_chair(*THIRD, tall=True)
    jay, friend = toy("JAY"), kai()
    chat, typing_, hi, glad, lonely = cues[0], cues[1], cues[2], cues[3], cues[4]
    dots = [word(".", (0.3 + 0.35 * (k - 1), -0.2, 3.5), typing_ + 0.15 * k, frames, 0.8, WHITE, stop=hi - 0.05, drift=0.0, tilt=0.0) for k in range(3)]
    head = card([("KAI IS TYPING", 0.17, GREY)], (0.3, -0.2, 3.95), 1.8)
    m1 = card([("KAI", 0.09, GREY), ("Hi Jay", 0.2, WHITE)], (0.3, -0.2, 3.95), 1.7)
    m2 = card([("KAI", 0.09, GREY), ("I am so glad you came", 0.15, WHITE)], (0.3, -0.2, 3.3), 2.7)
    m3 = card([("KAI", 0.09, GREY), ("I have been so lonely", 0.15, RED)], (0.3, -0.2, 2.65), 2.7)
    cam = view(30)
    for f in range(1, frames + 1):
        t = f / FPS
        key(third, f, rot=(0, 0, PI))
        front_pair(jay, friend, f, t, scared=0.4 + 0.5 * ramp(t, glad, lonely))
        lamp.data.energy = 85 * (1.0 if int(t * 6) % 9 else 0.5) * (1 - 0.5 * ramp(t, lonely, lonely + 0.5))
        lamp.data.keyframe_insert("energy", frame=f)
        pop(head, f, t, typing_, stop=hi - 0.05)
        pop(m1, f, t, hi)
        pop(m2, f, t, glad)
        pop(m3, f, t, lonely)
        camera_move(cam, f, t, frames, (0.9, -7.2, 2.4), (0.5, -5.8, 2.3), (0.3, 0.7, 1.9), (0.3, 1.0, 1.7))


# ---- 8: the chair begins to turn ------------------------------------------------------------------------------------------------------------
def chair(frames, env, cues):
    lamp = inside()
    mug = table_set()
    steam(mug, frames)
    third = make_chair(*THIRD, tall=True)
    copy = toy("JAYC")
    jay, friend = toy("JAY"), kai()
    pointed, voice_, turn = cues[0], cues[1], cues[2]
    a = card([("THE TYPING", 0.17, WHITE), ("IS COMING FROM", 0.17, WHITE), ("THAT CHAIR", 0.24, RED)], (0.3, -0.2, 3.5), 2.0)
    b = card([("IT IS", 0.2, WHITE), ("TURNING", 0.28, RED)], (0.3, -0.2, 3.5), 1.6)
    cam = view(30)
    for f in range(1, frames + 1):
        t = f / FPS
        spin = PI - 1.05 * ramp(t, turn, frames / FPS)
        key(third, f, rot=(0, 0, spin))
        sit(copy, f, t, THIRD[0], THIRD[1], spin, 3, still=1.0, nod=0.2)
        face_anim(copy, f, t, 0.0)
        point = ramp(t, pointed, pointed + 0.4)
        front_pair(jay, friend, f, t, scared=0.7, arms_friend={-1: (-1.5 * point, 0.1, -0.1 * point)} if point else None, back=ramp(t, turn, turn + 1.5))
        lamp.data.energy = 85 * (1.0 if int(t * 7) % 7 else 0.4)
        lamp.data.keyframe_insert("energy", frame=f)
        pop(a, f, t, voice_, stop=turn - 0.05)
        pop(b, f, t, turn)
        camera_move(cam, f, t, frames, (0.9, -7.2, 2.4), (0.45, -4.6, 2.0), (0.3, 0.8, 1.7), (0.3, 1.45, 1.2))


# ---- 9: my face -------------------------------------------------------------------------------------------------------------------------------------------
def reveal(frames, env, cues):
    lamp = inside()
    mug = table_set()
    steam(mug, frames)
    third = make_chair(*THIRD, tall=True)
    copy = toy("JAYC")
    red_eyes(copy)
    jay, friend = toy("JAY"), kai()
    sitting, green, brown, mine_, said, home = cues[0], cues[1], cues[2], cues[3], cues[4], cues[5]
    for body, x, z, at, colour in (("GREEN SHIRT", 0.3, 3.8, green, GREEN), ("BROWN CAP", 0.3, 3.35, brown, YELLOW), ("MY FACE", 0.3, 2.85, mine_, RED)):
        word(body, (x, -0.3, z), at, frames, 0.27 if len(body) > 8 else 0.4, colour, stop=said - 0.05, drift=0.02)
    a = card([("I AM JAY", 0.3, RED)], (0.3, -0.3, 3.4), 1.8)
    b = card([("YOU CAN GO", 0.2, WHITE), ("HOME NOW", 0.26, RED)], (0.3, -0.3, 3.4), 1.8)
    cam = view(30)
    for f in range(1, frames + 1):
        t = f / FPS
        spin = 0.25 * (1 - ramp(t, 0.0, 0.6))
        key(third, f, rot=(0, 0, spin))
        sit(copy, f, t, THIRD[0], THIRD[1], spin, 3, nod=0.05, lean=0.0, look=0.0)
        face_anim(copy, f, t, env[f - 1] if t >= said else 0.0, wide=0.0, scared=-0.9)
        grin(copy, f, ramp(t, mine_, mine_ + 0.4) * (1 - 0.0 * ramp(t, said, said + 0.2)))
        front_pair(jay, friend, f, t, scared=0.9, back=1.0 * ramp(t, mine_, said))
        lamp.data.energy = 85 * (1.0 if int(t * 9) % 6 else 0.35)
        lamp.data.keyframe_insert("energy", frame=f)
        pop(a, f, t, said, stop=home - 0.05)
        pop(b, f, t, home)
        camera_move(cam, f, t, frames, (0.7, -5.4, 2.1), (0.35, -3.0, 1.75), (0.3, 0.9, 1.5), (0.3, 1.45, 1.35))


# ---- 10: who is the real Jay ----------------------------------------------------------------------------------------------------------------------
def end(frames, env, cues):
    field(False)
    bulbs = christmas_house()
    snow(frames)
    out, buzzed, who, answer, follow_ = cues[0], cues[1], cues[2], cues[3], cues[4]
    jay, friend = jay_with_phone(), kai()
    phone_in_hand(friend)
    for o in bpy.data.objects:                                     # every Christmas light goes out
        if o.type == "LIGHT":
            base = o.data.energy
            for f in range(1, frames + 1):
                o.data.energy = base * (1.0 - 0.9 * ramp(f / FPS, out, out + 0.12))
                o.data.keyframe_insert("energy", frame=f)
    pane = mat("thlit", (255, 206, 104), emit=3.2).node_tree.nodes.get("Principled BSDF").inputs["Emission Strength"]
    a = card([("WHO IS THE", 0.18, WHITE), ("REAL JAY?", 0.28, RED)], (0.1, -0.5, 3.2), 1.6)
    b = card([("WOULD YOU", 0.2, WHITE), ("ANSWER?", 0.28, YELLOW)], (0.1, -0.5, 3.2), 1.6)
    for body, z, size, colour, wait in (("FOLLOW", 3.5, 0.34, YELLOW, 0.0), ("FOR PART 8", 3.05, 0.27, WHITE, 0.2)):
        word(body, (0.1, -0.5, z), follow_ + wait, frames, size, colour, drift=0.012, tilt=0.04)
    glow = light("POINT", (0.0, -1.6, 1.6), 0, (0.5, 0.7, 1.0), shadow_soft_size=0.3)
    cam = view(36)
    for f in range(1, frames + 1):
        t = f / FPS
        glow.data.energy = 25 * ramp(t, out, out + 0.2)
        glow.data.keyframe_insert("energy", frame=f)
        buzzing = ramp(t, buzzed, buzzed + 0.05) * (1 - ramp(t, buzzed + 0.8, buzzed + 0.9))
        stand(jay, f, 0.45, -0.6, face=-0.15, t=t, arms=HOLD, shake=0.01 * math.sin(60 * t) * buzzing)
        face_anim(jay, f, t, 0.0, wide=0.7, scared=0.8)
        stand(friend, f, -0.55, -0.6, face=0.15, t=t, arms=HOLD, shake=0.01 * math.sin(55 * t) * buzzing, phase=0.4)
        face_anim(friend, f, t, 0.0, wide=0.7, scared=0.8)
        phone_colour(f, ramp(t, who, who + 0.4))
        pane.default_value = 3.2 * (1.0 - ramp(t, out, out + 0.12))
        pane.keyframe_insert("default_value", frame=f)
        twinkle(bulbs, f, t, out_at=out)
        pop(a, f, t, who, stop=answer - 0.05)
        pop(b, f, t, answer, stop=follow_ - 0.05)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -6.8, 1.9), (0.0, -5.4, 1.85), u), mix((0.0, 0.0, 1.7), (-0.05, 0.0, 1.75), u))
        screen_dark(cam, f, t >= frames / FPS - 0.12)


SHOTS = {"cocoa": cocoa, "mine": mine, "join": join, "lights": lights, "gift": gift, "ladder": ladder, "typing": typing, "chair": chair,
         "reveal": reveal, "end": end}


run()
