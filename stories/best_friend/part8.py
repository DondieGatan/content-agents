"""Runs inside Blender: the ten shots of part 8, "The red marble".
blender -b --factory-startup --python part8.py -- job.json"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
WORLD = os.path.join(HERE, "world.py")
exec(compile(open(WORLD, encoding="utf-8").read(), WORLD, "exec"))   # the cast, the places and run()
CAST.update({"JAYC": dict(CAST["JAY"])})                             # the copy of Jay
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


# ---- part 8 helpers ---------------------------------------------------------------------------------------------------------------------
def cu(cues, i):
    """The i-th cue (the last one if there are fewer)."""
    return cues[min(i, len(cues) - 1)]


def dim_lights(frames, at, to, until=None):
    """Every light fades to `to` (a fraction of its strength) from `at`; if `until` is given they climb back to full by then."""
    for o in bpy.data.objects:
        if o.type == "LIGHT":
            base = o.data.energy
            for f in range(1, frames + 1):
                t = f / FPS
                k = 1.0 - (1.0 - to) * ramp(t, at, at + 0.12)
                if until is not None:
                    k = to + (1.0 - to) * ramp(t, at, until)
                o.data.energy = base * k
                o.data.keyframe_insert("energy", frame=f)


def trio_at(f, t, jay, friend, copy, scared=0.7, hold=True, nod=0.0, back=0.0):
    """Jay on the left, Kai in the middle, the copy on the right, all facing us."""
    cam_at = (0.3, -7.0)
    for who, x, y, ph in ((jay, -1.5, -1.0, 0.0), (friend, -0.3, -1.2, 0.4), (copy, 0.95, -1.0, 0.8)):
        arms = HOLD if (hold and who is not friend) else None
        stand(who, f, x, y + back * 0.3, face=face_to(x, y, *cam_at), t=t, arms=arms, phase=ph, nod=nod)
        face_anim(who, f, t, 0.0, wide=0.5, scared=scared)


def red_marble(pos, size=0.13, glow=40.0):
    """The red marble from the gift, with its own red light. Returns (marble, light)."""
    m = sphere(pos, (size,) * 3, mat("redmarble", (255, 40, 40), rough=0.1, emit=1.5, coat=1.0))
    l = light("POINT", (pos[0], pos[1] - 0.3, pos[2] + 0.1), glow, (1.0, 0.12, 0.1), shadow_soft_size=0.15)
    return m, l


# ---- 1: two Jays in the dark ---------------------------------------------------------------------------------------------------------
def dark(frames, env, cues):
    inside()
    mug = table_set()
    make_chair(*THIRD, tall=True).rotation_euler = (0, 0, PI)
    jay, friend, copy = jay_with_phone(), kai(), toy("JAYC")
    phone_in_hand(copy)
    out, two, face, test = cu(cues, 0), cu(cues, 1), cu(cues, 4), cu(cues, 5)
    glow = light("POINT", (-0.3, -3.0, 1.7), 0, (0.5, 0.7, 1.0), shadow_soft_size=0.4)
    a = card([("LIGHTS OUT", 0.2, RED)], (0.3, -0.4, 3.4), 1.7)
    b = card([("TWO JAYS", 0.26, YELLOW), ("ONE TEST", 0.2, WHITE)], (0.3, -0.4, 3.4), 1.8)
    dim_lights(frames, out, 0.12)
    cam = view(30)
    for f in range(1, frames + 1):
        t = f / FPS
        glow.data.energy = 35 * ramp(t, out, out + 0.3)
        glow.data.keyframe_insert("energy", frame=f)
        trio_at(f, t, jay, friend, copy, scared=0.5 + 0.4 * ramp(t, face, test))
        face_anim(jay, f, t, env[f - 1] if t < two else 0.0, wide=0.5, scared=0.6)
        pop(a, f, t, out, stop=two - 0.05)
        pop(b, f, t, two)
        camera_move(cam, f, t, frames, (0.3, -7.6, 2.2), (0.3, -5.6, 2.0), (0.3, 0.6, 1.5), (0.3, 0.6, 1.5))


# ---- 2: type my name -------------------------------------------------------------------------------------------------------------------------
def type_name(frames, env, cues):
    inside()
    mug = table_set()
    make_chair(*THIRD, tall=True).rotation_euler = (0, 0, PI)
    jay, friend, copy = jay_with_phone(), kai(), toy("JAYC")
    phone_in_hand(copy)
    ask, lit, same, mine_ = cu(cues, 0), cu(cues, 1), cu(cues, 2), cu(cues, 4)
    dim_lights(frames, 0.0, 0.12)
    glow = light("POINT", (-0.3, -3.0, 1.7), 35, (0.5, 0.7, 1.0), shadow_soft_size=0.4)
    a = card([("TYPE", 0.22, WHITE), ("MY NAME", 0.28, YELLOW)], (0.3, -0.4, 3.4), 1.6)
    b = card([("K  A  I", 0.34, GREEN)], (0.3, -0.4, 3.4), 1.6)
    cam = view(30)
    for f in range(1, frames + 1):
        t = f / FPS
        trio_at(f, t, jay, friend, copy, scared=0.5)
        stand(friend, f, -0.3, -1.2, face=face_to(-0.3, -1.2, -1.5 if t < mine_ + 1.2 else 0.95, -1.0), t=t, nod=0.05)
        face_anim(jay, f, t, env[f - 1] if t > same else 0.0, wide=0.5, scared=0.5)
        pop(a, f, t, ask, stop=mine_ - 0.05)
        pop(b, f, t, mine_)
        camera_move(cam, f, t, frames, (0.3, -7.2, 2.2), (0.3, -5.4, 2.0), (0.3, 0.6, 1.5), (0.3, 0.6, 1.5))


# ---- 3: Ka1 ------------------------------------------------------------------------------------------------------------------------------------------
def slip(frames, env, cues):
    inside()
    mug = table_set()
    make_chair(*THIRD, tall=True).rotation_euler = (0, 0, PI)
    jay, friend, copy = jay_with_phone(), kai(), toy("JAYC")
    phone_in_hand(copy)
    read, ka, steal, spell = cu(cues, 0), cu(cues, 1), cu(cues, 2), cu(cues, 3)
    dim_lights(frames, 0.0, 0.12)
    glow = light("POINT", (0.3, -3.0, 1.7), 35, (0.5, 0.7, 1.0), shadow_soft_size=0.4)
    a = card([("K  A", 0.3, WHITE), ("1", 0.5, RED)], (0.95, -0.4, 3.3), 1.6)
    b = card([("IT CAN NOT SPELL", 0.15, WHITE), ("THE LETTER I", 0.22, YELLOW)], (0.85, -0.4, 3.4), 2.2)
    cam = view(30)
    for f in range(1, frames + 1):
        t = f / FPS
        trio_at(f, t, jay, friend, copy, scared=0.5)
        stand(friend, f, -0.3, -1.2, face=face_to(-0.3, -1.2, 0.95, -1.0), t=t, nod=0.05)
        stand(copy, f, 0.95, -1.0, face=face_to(0.95, -1.0, 0.3, -7.0), t=t, arms=HOLD, shake=0.01 * math.sin(40 * t) * ramp(t, ka, ka + 0.3))
        face_anim(copy, f, t, 0.0, wide=0.5, scared=0.2 + 0.6 * ramp(t, ka, ka + 0.3))
        pop(a, f, t, ka, stop=spell - 0.05)
        pop(b, f, t, spell)
        camera_move(cam, f, t, frames, (0.5, -6.4, 2.0), (0.7, -4.4, 1.8), (0.7, 0.4, 1.4), (0.95, 0.4, 1.4))


# ---- 4: the copy runs at me -----------------------------------------------------------------------------------------------------------------
def charge(frames, env, cues):
    inside()
    mug = table_set()
    make_chair(*THIRD, tall=True).rotation_euler = (0, 0, PI)
    jay, friend, copy = jay_with_phone(), kai(), toy("JAYC")
    red_eyes(copy)
    stop, crack, seat, ran = cu(cues, 0), cu(cues, 1), cu(cues, 2), cu(cues, 3)
    dim_lights(frames, 0.0, 0.12)
    glow = light("POINT", (-0.3, -3.0, 1.7), 30, (0.5, 0.7, 1.0), shadow_soft_size=0.4)
    a = card([("GIVE ME", 0.22, WHITE), ("MY SEAT", 0.28, RED)], (0.3, -0.4, 3.4), 1.7)
    cam = view(30)
    for f in range(1, frames + 1):
        t = f / FPS
        run = ramp(t, ran, ran + 1.3)
        stand(jay, f, -1.5 - 0.4 * run, -1.0, face=face_to(-1.5, -1.0, 0.3, -7.0), t=t, arms=HOLD, shake=0.012 * math.sin(50 * t) * run)
        face_anim(jay, f, t, 0.0, wide=0.6, scared=0.9)
        stand(friend, f, -0.3, -1.2, face=face_to(-0.3, -1.2, 0.95, -1.0), t=t)
        face_anim(friend, f, t, 0.0, wide=0.6, scared=0.8)
        stand(copy, f, 0.95 - 1.9 * run, -1.0 - 0.1 * run, face=face_to(0.95, -1.0, -1.5, -1.0) if run else face_to(0.95, -1.0, 0.3, -7.0),
              t=t, step=1.0 if 0 < run < 1 else 0.0)
        face_anim(copy, f, t, env[f - 1] if seat <= t < ran else 0.0, wide=0.4, scared=-0.8)
        grin(copy, f, ramp(t, crack, crack + 0.4))
        pop(a, f, t, seat, stop=ran + 0.4)
        camera_move(cam, f, t, frames, (0.3, -7.0, 2.1), (0.0, -5.0, 1.9), (0.3, 0.6, 1.5), (-0.4, 0.4, 1.5))


# ---- 5: the marble burns in my pocket -----------------------------------------------------------------------------------------
def burn(frames, env, cues):
    inside()
    mug = table_set()
    make_chair(*THIRD, tall=True).rotation_euler = (0, 0, PI)
    jay, friend, copy = toy("JAY"), kai(), toy("JAYC")
    red_eyes(copy)
    pocket_at, glowing, wanted = cu(cues, 0), cu(cues, 1), cu(cues, 2)
    marble, glow = red_marble((-1.15, -1.5, 0.85))
    a = card([("THE RED", 0.2, WHITE), ("MARBLE", 0.28, RED)], (-0.9, -1.5, 2.05), 1.1)
    dim_lights(frames, 0.0, 0.12)
    cam = view(34)
    for f in range(1, frames + 1):
        t = f / FPS
        heat = ramp(t, pocket_at, glowing + 0.5)
        key(marble, f, loc=(-1.15, -1.5, 0.85), scale=(0.13 * max(heat, 0.01),) * 3)
        glow.data.energy = 30 * heat * (0.8 + 0.2 * math.sin(9 * t))
        glow.data.keyframe_insert("energy", frame=f)
        stand(jay, f, -1.5, -1.0, face=face_to(-1.5, -1.0, -1.15, -1.5) + 0.3, t=t, nod=0.2)
        face_anim(jay, f, t, env[f - 1] if t < glowing else 0.0, wide=0.6, scared=0.9)
        stand(friend, f, -0.2, -1.4, face=face_to(-0.2, -1.4, 0.8, -1.0), t=t)
        face_anim(friend, f, t, 0.0, wide=0.6, scared=0.8)
        reach = ramp(t, wanted, wanted + 1.2)
        stand(copy, f, 0.8 - 1.2 * reach, -1.0, face=face_to(0.8, -1.0, -1.5, -1.0), t=t, step=1.0 if 0 < reach < 1 else 0.0,
              arms={-1: (-1.4 * reach, 0.1, 0.0), 1: (-1.4 * reach, -0.1, 0.0)})
        face_anim(copy, f, t, 0.0, wide=0.3, scared=-0.8)
        pop(a, f, t, pocket_at, stop=wanted + 0.6)
        camera_move(cam, f, t, frames, (-0.9, -5.4, 1.7), (-1.1, -4.0, 1.5), (-0.7, 0.2, 1.0), (-1.1, -1.2, 1.0))


# ---- 6: the smoke pours into the marble ------------------------------------------------------------------------------------
def smoke(frames, env, cues):
    inside()
    mug = table_set()
    make_chair(*THIRD, tall=True).rotation_euler = (0, 0, PI)
    jay, friend, copy = toy("JAY"), kai(), toy("JAYC")
    red_eyes(copy)
    kicked, melt, poured = cu(cues, 0), cu(cues, 1), cu(cues, 3)
    mx, my, mz = -1.55, -1.45, 0.9                          # the marble, at Jay's side
    marble, glow = red_marble((mx, my, mz))
    puff = mat("redsmoke", (255, 30, 30), emit=3.0)
    start = (0.35, -1.0, 1.0)
    puffs = [sphere(start, (0.001,) * 3, puff, segs=8) for _ in range(16)]
    a = card([("RED SMOKE", 0.22, RED)], (-0.3, -1.3, 2.75), 1.4)
    b = card([("INTO THE", 0.2, WHITE), ("MARBLE", 0.28, RED)], (-0.3, -1.3, 2.75), 1.4)
    dim_lights(frames, 0.0, 0.12)
    cam = view(30)
    for f in range(1, frames + 1):
        t = f / FPS
        take = ramp(t, poured, poured + 1.0)
        glow.data.energy = 30 * (1 + 0.8 * take)
        glow.data.keyframe_insert("energy", frame=f)
        key(marble, f, loc=(mx, my, mz), scale=(0.13 * (1 + 0.5 * take),) * 3)
        shrink = 1 - ramp(t, melt, melt + 1.0)
        stand(jay, f, -2.0, -1.0, face=face_to(-2.0, -1.0, mx, my), t=t, nod=0.1)
        face_anim(jay, f, t, 0.0, wide=0.6, scared=0.9)
        push = ramp(t, kicked, kicked + 0.5)
        stand(friend, f, -0.9 + 0.5 * push, -1.4, face=face_to(-0.9, -1.4, 0.35, -1.0), t=t, arms={-1: (-1.3 * push, 0.1, 0.0), 1: (-1.3 * push, -0.1, 0.0)})
        face_anim(friend, f, t, 0.0, wide=0.6, scared=0.8)
        stand(copy, f, 0.35 + 0.3 * ramp(t, kicked, melt), -1.0, face=face_to(0.35, -1.0, -1.5, -1.0), t=t)
        key(copy["root"], f, scale=(max(shrink, 0.001),) * 3)
        face_anim(copy, f, t, 0.0, wide=0.3, scared=-0.8)
        for i, p in enumerate(puffs):
            u = ramp(t, melt + 0.06 * i, poured + 1.2 + 0.03 * i)
            lift = math.sin(PI * u)
            pos = (start[0] + (mx - start[0]) * u + 0.15 * math.sin(7 * u + i), start[1] + (my - start[1]) * u,
                   start[2] + (mz - start[2]) * u + 0.35 * lift * (1 + 0.3 * math.sin(i)))
            size = 0.12 * math.sin(PI * min(u, 1.0)) * (1 if u > 0 else 0)
            key(p, f, loc=pos, scale=(max(size, 0.001),) * 3)
        pop(a, f, t, kicked, stop=poured - 0.05)
        pop(b, f, t, poured)
        camera_move(cam, f, t, frames, (-0.5, -7.2, 1.9), (-0.7, -5.8, 1.8), (-0.6, 0.0, 1.2), (-0.8, 0.0, 1.2))


# ---- 7: the chair is empty ------------------------------------------------------------------------------------------------------------------
def quiet(frames, env, cues):
    lamp = inside()
    mug = table_set()
    steam(mug, frames)
    make_chair(*THIRD, tall=True).rotation_euler = (0, 0, PI)
    jay, friend = toy("JAY"), kai()
    silent, empty_, back = cu(cues, 0), cu(cues, 1), cu(cues, 2)
    a = card([("THE CHAIR IS", 0.17, WHITE), ("EMPTY", 0.3, YELLOW)], (0.3, -0.4, 3.5), 2.0)
    dim_lights(frames, 0.0, 0.12, until=back + 2.5)
    cam = view(30)
    for f in range(1, frames + 1):
        t = f / FPS
        front_pair(jay, friend, f, t, scared=0.5 - 0.3 * ramp(t, back, back + 1.5))
        pop(a, f, t, empty_, stop=back + 1.6)
        camera_move(cam, f, t, frames, (0.9, -7.2, 2.4), (0.5, -5.6, 2.2), (0.3, 0.7, 1.7), (0.3, 1.0, 1.5))


# ---- 8: warm like a heartbeat ---------------------------------------------------------------------------------------------------------
def warm(frames, env, cues):
    inside()
    mug = table_set()
    make_chair(*THIRD, tall=True).rotation_euler = (0, 0, PI)
    jay, friend = toy("JAY"), kai()
    laughed, lake, warm_at, heart = cu(cues, 0), cu(cues, 2), cu(cues, 3), cu(cues, 4)
    marble, glow = red_marble((-0.95, -1.5, 1.05), 0.11, 20.0)
    a = card([("IT IS", 0.15, WHITE), ("WARM", 0.24, YELLOW)], (-0.8, -1.6, 2.15), 1.1)
    b = card([("LIKE A", 0.15, WHITE), ("HEARTBEAT", 0.2, RED)], (-0.8, -1.6, 2.15), 1.3)
    dim_lights(frames, 0.0, 0.3)
    cam = view(34)
    for f in range(1, frames + 1):
        t = f / FPS
        beat = 0.5 + 0.5 * math.sin(2 * PI * 1.3 * t) ** 8 if t > warm_at else 0.3
        key(marble, f, loc=(-0.95, -1.5, 1.05), scale=(0.11 * (1 + 0.25 * beat * ramp(t, warm_at, warm_at + 0.3)),) * 3)
        glow.data.energy = 20 + 45 * beat * ramp(t, warm_at, warm_at + 0.3)
        glow.data.keyframe_insert("energy", frame=f)
        stand(jay, f, -1.45, -1.0, face=face_to(-1.45, -1.0, -0.95, -1.5) + 0.35, t=t, arms=HOLD, nod=0.2)
        face_anim(jay, f, t, env[f - 1] if t >= lake else 0.0, wide=0.4, scared=0.5)
        stand(friend, f, -0.3, -1.3, face=face_to(-0.3, -1.3, -1.0, -1.3), t=t, nod=0.12 * math.sin(7 * t) * ramp(t, laughed, laughed + 0.2) * (1 - ramp(t, lake, lake + 0.2)))
        face_anim(friend, f, t, 0.0, wide=0.2 * (1 - ramp(t, lake, lake + 0.4)), scared=0.0)
        pop(a, f, t, warm_at, stop=heart - 0.05)
        pop(b, f, t, heart)
        camera_move(cam, f, t, frames, (-0.4, -5.2, 1.6), (-0.8, -4.0, 1.4), (-0.7, 0.2, 1.1), (-0.8, -1.2, 1.1))


# ---- 9: thank you for carrying me in -----------------------------------------------------------------------------------------------
def whisper(frames, env, cues):
    inside()
    jay = toy("JAY")
    marble, glow = red_marble((-0.95, -1.5, 1.05), 0.11, 40.0)
    tiny, thanks, never = cu(cues, 0), cu(cues, 1), cu(cues, 2)
    a = card([("THANK YOU,", 0.13, WHITE), ("JAY", 0.22, RED)], (-0.7, -2.2, 1.85), 1.0)
    b = card([("YOU NEVER SAID", 0.1, WHITE), ("WHO COULD COME IN", 0.11, RED)], (-0.7, -2.2, 1.85), 1.5)
    dim_lights(frames, 0.0, 0.12)
    cam = view(42)
    for f in range(1, frames + 1):
        t = f / FPS
        beat = 0.5 + 0.5 * math.sin(2 * PI * 1.8 * t) ** 8
        key(marble, f, loc=(-0.95, -1.5, 1.05), scale=(0.11 * (1 + 0.3 * beat),) * 3)
        glow.data.energy = 30 + 60 * beat
        glow.data.keyframe_insert("energy", frame=f)
        stand(jay, f, -1.45, -1.0, face=face_to(-1.45, -1.0, -0.95, -1.5) + 0.35, t=t, arms=HOLD, nod=0.25)
        face_anim(jay, f, t, 0.0, wide=0.5, scared=0.9)
        pop(a, f, t, thanks, stop=never - 0.05)
        pop(b, f, t, never)
        camera_move(cam, f, t, frames, (-0.7, -3.2, 1.35), (-0.8, -2.5, 1.25), (-0.95, -1.4, 1.1), (-0.95, -1.4, 1.05))


# ---- 10: would you give Kai the marble? ----------------------------------------------------------------------------------------------
def end(frames, env, cues):
    inside()
    jay, friend = toy("JAY"), kai()
    marble, glow = red_marble((-0.95, -1.5, 1.05), 0.11, 40.0)
    hand, trust, would, follow_ = cu(cues, 0), cu(cues, 2), cu(cues, 3), cu(cues, 4)
    a = card([("DO NOT", 0.2, WHITE), ("TRUST HIM", 0.28, RED)], (-0.3, -0.6, 2.5), 1.6)
    b = card([("GIVE KAI", 0.2, WHITE), ("THE MARBLE?", 0.26, YELLOW)], (-0.3, -0.6, 2.5), 1.8)
    for body, z, size, colour, wait in (("FOLLOW", 2.75, 0.34, YELLOW, 0.0), ("FOR PART 9", 2.3, 0.27, WHITE, 0.2)):
        word(body, (-0.3, -0.5, z), follow_ + wait, frames, size, colour, drift=0.012, tilt=0.04)
    dim_lights(frames, 0.0, 0.15)
    cam = view(36)
    for f in range(1, frames + 1):
        t = f / FPS
        beat = 0.5 + 0.5 * math.sin(2 * PI * 1.8 * t) ** 8
        key(marble, f, loc=(-0.95, -1.5, 1.05), scale=(0.11 * (1 + 0.3 * beat),) * 3)
        glow.data.energy = 30 + 60 * beat
        glow.data.keyframe_insert("energy", frame=f)
        out = ramp(t, hand, hand + 0.5)
        stand(jay, f, -1.45, -1.0, face=face_to(-1.45, -1.0, -0.95, -1.5) + 0.35, t=t, arms=HOLD, nod=0.2)
        face_anim(jay, f, t, 0.0, wide=0.6, scared=0.9)
        stand(friend, f, 0.1, -1.05, face=face_to(0.1, -1.05, -1.0, -1.4), t=t, arms={-1: (-1.5 * out, 0.1, -0.1 * out)})
        face_anim(friend, f, t, env[f - 1] if hand <= t < trust else 0.0, wide=0.4, scared=0.2)
        pop(a, f, t, trust, stop=would - 0.05)
        pop(b, f, t, would, stop=follow_ - 0.05)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((-0.3, -5.6, 1.8), (-0.35, -5.0, 1.7), u), mix((-0.6, 0.0, 1.3), (-0.6, -0.5, 1.2), u))
        screen_dark(cam, f, t >= frames / FPS - 0.12)


SHOTS = {"dark": dark, "type": type_name, "slip": slip, "charge": charge, "burn": burn, "smoke": smoke, "quiet": quiet, "warm": warm,
         "whisper": whisper, "end": end}


run()
