"""Runs inside Blender (loaded after world.py): the hall of Jay's new house at night, its front door, the lantern light under it
and a rattling hinge. The little tools the later parts share."""


def hall(opened=-1.9):
    """Downstairs at night, the front door in the back wall (returns its hinge). opened: 0 is shut, -1.9 is wide open."""
    sky((14, 20, 52), 0.7)
    box((0, 4, -0.15), (30, 20, 0.3), mat("hallfloor", (140, 98, 70), rough=0.65), 0)
    wall = mat("hallwall", (120, 150, 140), rough=0.9, coat=0)
    box((-2.85, 2.2, 3.6), (3.4, 0.2, 7.2), wall, 0)
    box((2.2, 2.2, 3.6), (3.9, 0.2, 7.2), wall, 0)
    box((-0.45, 2.2, 5.15), (1.5, 0.2, 4.2), wall, 0)
    trim = mat("halltrim", (240, 234, 224), rough=0.55)
    for x in (-1.2, 0.3):
        box((x, 2.08, 1.52), (0.12, 0.08, 3.05), trim, 0.02)
    box((-0.45, 2.08, 3.1), (1.62, 0.08, 0.12), trim, 0.02)
    hinge = empty((-1.15, 2.05, 0))
    box((0.7, 0, 1.5), (1.4, 0.09, 3.0), mat("frontdoor", (40, 72, 124), rough=0.55), 0.03, hinge)
    sphere((1.22, -0.08, 1.4), (0.07,) * 3, mat("brass", (240, 190, 60), rough=0.2), hinge)
    hinge.rotation_euler = (0, 0, opened)
    cyl((-1.9, 2.06, 3.7), 0.42, 0.06, mat("hclock", (236, 232, 214), rough=0.6), rot=(PI / 2, 0, 0))   # the wall clock says nine
    ink = mat("hhand", (20, 22, 30), rough=0.5)
    box((-2.1, 2.01, 3.7), (0.28, 0.03, 0.045), ink, 0.01)
    box((-1.9, 2.01, 3.9), (0.045, 0.03, 0.38), ink, 0.01)
    light("AREA", (2.0, -3.5, 3.4), 120, (1.0, 0.78, 0.55))
    light("AREA", (-2.2, -2.0, 3.0), 52, (0.7, 0.75, 1.0))
    light("POINT", (1.2, 0.6, 3.2), 55, (1.0, 0.72, 0.4), shadow_soft_size=0.4)
    return hinge


def under_front():
    """The lantern light seen under the front door, with its glow on the floor."""
    strip = box((-0.45, 2.0, 0.05), (1.35, 0.05, 0.07), mat("under", (255, 190, 70), emit=GLOW), 0.01)
    glow = light("POINT", (-0.45, 1.5, 0.25), 20, (1.0, 0.7, 0.25), shadow_soft_size=0.25)
    return strip, glow


def glow_under(under, f, amount):
    strip, glow = under
    key(strip, f, scale=(1, 1, 1) if amount > 0.05 else (0.001,) * 3)
    glow.data.energy = 45 * amount
    glow.data.keyframe_insert("energy", frame=f)


def rattle(hinge, f, t, hits, base=0.0, amp=0.09):
    shake = sum(math.sin(PI * ramp(t, h, h + 0.18)) for h in hits)
    key(hinge, f, rot=(0, 0, base + amp * shake))


# ---- part 2: sleepwalkers and the little door in the clock tower ------------------------------------------------------------
SLEEP = {1: (-1.45, -0.12, -0.1), -1: (-1.45, 0.12, -0.1)}      # both arms held out in front, like a sleepwalker


def asleep(c, f, t, openness=0.0):
    """A sleepwalker's face: eyes shut tight."""
    face_anim(c, f, t, openness)
    shut_eyes(c, f)


def tower_door(x, y):
    """A small dark door at the foot of the clock tower (the tower stands at x, y)."""
    box((x, y - 0.88, 0.72), (0.98, 0.04, 1.5), mat("tdframe", (236, 232, 214), rough=0.55), 0.02)
    box((x, y - 0.9, 0.7), (0.8, 0.04, 1.4), mat("tdoor2", (6, 6, 12), rough=0.6, coat=0), 0.02)


# ---- part 3: inside the clock tower ---------------------------------------------------------------------------------------
def inside():
    """The round room inside the clock tower (no front wall, the camera looks in). Returns the crank, the big gear and the
    orange pair of shoes that has Jay's name."""
    sky((8, 10, 24), 0.5)
    stone = mat("istone", (96, 102, 140), rough=0.85, coat=0)
    box((0, 2.0, -0.15), (12, 12, 0.3), mat("ifloor", (70, 64, 84), rough=0.8, coat=0), 0)
    box((0, 4.2, 2.6), (9, 0.3, 5.2), stone, 0)
    box((-4.2, 1.0, 2.6), (0.3, 8, 5.2), stone, 0)
    box((4.2, 1.0, 2.6), (0.3, 8, 5.2), stone, 0)
    brass = mat("ibrass", (200, 150, 60), rough=0.35)
    gear = empty((3.2, 4.0, 3.6))
    for k in range(6):
        box((0, 0, 0), (2.3, 0.14, 0.22), brass, 0.02, gear).rotation_euler = (0, k * PI / 6, 0)
    crank = empty((-2.6, 2.4, 1.3))
    box((0, 0, -0.6), (0.2, 0.2, 1.2), brass, 0.03, crank)
    box((0.6, 0, 0.0), (1.3, 0.14, 0.16), brass, 0.03, crank)
    sphere((1.25, 0, 0.0), (0.16,) * 3, mat("iknob", (230, 80, 70), rough=0.4), crank)
    shoe_cols = ((200, 90, 90), (90, 150, 210), (230, 200, 90), (120, 190, 120), (170, 120, 200), (220, 150, 90))
    ink = mat("itag", (236, 228, 204), rough=0.9, coat=0)
    mine = None
    for row, z in enumerate((0.15, 1.15)):
        box((0, 3.95, z - 0.1), (8.0, 0.5, 0.1), mat("ishelf", (80, 56, 40), rough=0.7), 0.02)
        for i in range(10):
            x = -3.6 + 0.8 * i
            if row == 0 and i == 8:
                col = mat("ijay", (240, 132, 48), rough=0.5)
                mine = box((x, 3.85, z + 0.12), (0.4, 0.6, 0.24), col, 0.05)
                continue
            box((x, 3.85, z + 0.12), (0.4, 0.6, 0.24), mat("ishoe%d" % ((i + row) % 6), shoe_cols[(i + row) % 6], rough=0.5), 0.05)
            box((x, 3.55, z + 0.05), (0.2, 0.02, 0.1), ink, 0.005)
    light("POINT", (0, 0.5, 3.4), 90, (1.0, 0.72, 0.4), shadow_soft_size=0.5)
    light("AREA", (-2.0, -3.0, 3.0), 60, (0.6, 0.7, 1.0))
    light("POINT", (0, 3.0, 1.6), 30, (1.0, 0.78, 0.5), shadow_soft_size=0.4)
    light("POINT", (2.8, 2.6, 1.0), 28, (1.0, 0.7, 0.4), shadow_soft_size=0.3)      # on the orange shoes
    return crank, gear, mine


# ---- part 4: a trapdoor in the tower floor ----------------------------------------------------------------------------------
def hatch():
    """A trapdoor in the floor of the tower room, shut at first. Returns its hinge (turn it to -1.9 to open it)."""
    box((-1.0, 1.0, 0.01), (1.2, 1.2, 0.02), mat("hhole", (2, 2, 6), rough=0.9, coat=0), 0)
    hinge = empty((-1.0, 1.6, 0.03))
    box((0, -0.6, 0.0), (1.2, 1.2, 0.06), mat("hlid", (110, 76, 50), rough=0.7, coat=0), 0.01, hinge)
    return hinge


# ---- part 5: the room of voices under the tower -----------------------------------------------------------------------------
def voice_jar(pos, name, colour):
    """A glass jar with a glowing voice and a name tag (its base is at pos). Move "root" to carry it."""
    root = empty(pos)
    cyl((0, 0, 0.22), 0.17, 0.44, mat("jglass", (170, 210, 230), rough=0.1, alpha=0.22), parent=root)
    cyl((0, 0, 0.47), 0.13, 0.07, mat("jlid", (150, 112, 60), rough=0.4), parent=root)
    core = empty((0, 0, 0.31), root)
    sphere((0, 0, 0), (0.085,) * 3, mat("jcore%d_%d_%d" % colour, colour, emit=0.8), core, 12)
    tag = empty((0, -0.19, 0.12), root)
    box((0, 0, 0), (0.32, 0.02, 0.14), mat("jtag", (236, 228, 204), rough=0.9, coat=0), 0.005, tag)
    text3d(name, 0.09, (20, 16, 20), 0.0, tag, (0, -0.025, 0))
    return {"root": root, "core": core, "tag": tag}


def vault(shelves=True):
    """The stone room at the bottom of the stairs. With shelves it holds the jars; returns the three that matter: "theo" (top
    shelf, left), "jay" (middle, right) and "wren" (top, right: give it a name and a light only when it wakes)."""
    sky((8, 10, 24), 0.5)
    stone = mat("vstone", (80, 86, 122), rough=0.85, coat=0)
    box((0, 1.0, -0.15), (12, 12, 0.3), mat("vfloor", (64, 58, 78), rough=0.8, coat=0), 0)
    box((0, 3.2, 2.6), (9, 0.3, 5.2), stone, 0)
    for x in (-4.2, 4.2):
        box((x, 0.0, 2.6), (0.3, 8, 5.2), stone, 0)
    light("POINT", (0, 0.0, 3.4), 80, (1.0, 0.72, 0.4), shadow_soft_size=0.5)
    light("AREA", (-2.0, -3.5, 3.0), 70, (0.6, 0.7, 1.0))
    light("POINT", (0, 1.8, 2.8), 25, (0.6, 0.75, 1.0), shadow_soft_size=0.4)
    jars = {}
    if not shelves:
        return jars
    colours = ((150, 190, 255), (200, 150, 255), (140, 230, 170), (255, 150, 180), (250, 220, 120))
    names = (("MIA", "SAM", "LEO", "ANA", "BEN"), ("ZOE", "MAX", "IVY", "JAY", "KIT"), ("EVE", "THEO", "GUS", "WREN", "ADA"))
    for row, z in enumerate((0.8, 1.55, 2.3)):
        box((0, 2.75, z - 0.05), (3.9, 0.55, 0.1), mat("vshelf", (80, 56, 40), rough=0.7), 0.02)
        for i, name in enumerate(names[row]):
            colour = {"JAY": (240, 132, 48), "WREN": (70, 200, 210)}.get(name, colours[(i + row) % 5])
            jar = voice_jar((-1.4 + 0.7 * i, 2.7, z), name, colour)
            if name in ("JAY", "THEO", "WREN"):
                jars[name.lower()] = jar
    light("POINT", (0.7, 2.2, 1.85), 8, (1.0, 0.6, 0.25), shadow_soft_size=0.2)         # on Jay's jar
    return jars


def dim(jar):
    """An empty jar with no name yet."""
    for o in (jar["core"], jar["tag"]):
        o.scale = (0.001,) * 3


# ---- part 6: breaking jars and the freed voices -----------------------------------------------------------------------------
def shards(pos):
    """Broken glass lying ready at pos (on the floor), unseen until shatter() says so."""
    glass = mat("shard", (190, 230, 245), rough=0.1, alpha=0.6)
    bits = []
    for i in range(14):
        a = i * 2 * PI / 14 + rnd.uniform(-0.2, 0.2)
        o = box(pos, (rnd.uniform(0.05, 0.11), 0.02, rnd.uniform(0.04, 0.09)), glass, 0.004)
        o.scale = (0.001,) * 3
        bits.append((o, pos, a, rnd.uniform(0.18, 0.55), rnd.uniform(0.1, 0.45)))
    return bits


def shatter(bits, f, t, at):
    u = ramp(t, at, at + 0.5)
    for o, (x, y, z), a, far, high in bits:
        key(o, f, loc=(x + far * u * math.cos(a), y + 0.6 * far * u * math.sin(a), z + 0.03 + high * math.sin(PI * u)),
            rot=(5 * u * far, 7 * u * high, a), scale=(1, 1, 1) if t >= at else (0.001,) * 3)


def wisp(colour):
    """A freed voice: a small glowing ball with its own light."""
    root = empty()
    sphere((0, 0, 0), (0.11,) * 3, mat("wisp%d_%d_%d" % colour, colour, emit=0.9), root, 14)
    glow = light("POINT", (0, 0, 0), 0, tuple(v / 255 for v in colour), shadow_soft_size=0.25)
    glow.parent = root
    return root, glow


def wisp_at(w, f, pos, amount):
    """Put a freed voice at pos; amount 0 hides it."""
    root, glow = w
    key(root, f, loc=pos, scale=(max(amount, 0.001),) * 3)
    glow.data.energy = 35 * amount
    glow.data.keyframe_insert("energy", frame=f)


# ---- part 7: a locked jar, the stairs, chalk and a hammer -------------------------------------------------------------------
def black_jar(pos, name):
    """A jar that has locked for ever: black glass with its name tag still on. Move "root" to carry it."""
    jar = voice_jar(pos, name, (30, 20, 50))
    cyl((0, 0, 0.22), 0.175, 0.44, mat("jblack", (12, 10, 20), rough=0.15), parent=jar["root"])
    return jar


def stairs():
    """Stone steps climbing to the right. Stand a toy at stair_height(x) to be on them."""
    stone = mat("vstep", (104, 100, 134), rough=0.85, coat=0)
    for i in range(12):
        top = 0.18 * i + 0.09
        box((-1.5 + 0.4 * i, 0.3, top / 2), (0.4, 1.2, top), stone, 0.015)


def stair_height(x):
    return min(max((x + 1.5) * 0.45 + 0.09, 0.0), 2.07)


def chalk():
    """A fat stick of chalk. Move the returned root."""
    root = empty()
    cyl((0, 0, 0), 0.055, 0.34, mat("chalk", (248, 248, 240), rough=0.9, coat=0), rot=(0, 0.5, 0), parent=root)
    return root


def hammer():
    """A hammer, head up. Move the returned root (it is at the middle of the handle)."""
    root = empty()
    cyl((0, 0, 0), 0.035, 0.52, mat("hhandle", (150, 100, 60), rough=0.7), parent=root)
    box((0, 0, 0.28), (0.3, 0.13, 0.14), mat("hhead", (170, 176, 190), rough=0.3), 0.025, root)
    return root


# ---- part 8: a note in chalk on the road ------------------------------------------------------------------------------------
def road_words(body, x, y, size):
    """Big chalk letters lying flat on the road, read from the camera's side. Pop them in with pop()."""
    words = text3d(body, size, (248, 248, 240), 0.6, None, (x, y, 0.04))
    words.rotation_euler = (0, 0, 0)
    return words


# ---- part 13: a shadow with no face -----------------------------------------------------------------------------------------
def faceless(c, colour):
    """Turn a toy into a plain shadow of one colour with no face. Do not call face_anim on it."""
    shadow = mat("shadow%d_%d_%d" % colour, colour, rough=0.9, coat=0)
    for o in c["root"].children_recursive:
        if o.type in ("MESH", "CURVE"):
            o.data.materials.clear()
            o.data.materials.append(shadow)
    for o in c["eyes"] + c["brows"] + [c["smile"], c["frown"], c["mouth"]]:
        o.scale = (0.001,) * 3
