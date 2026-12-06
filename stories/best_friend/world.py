"""Runs inside Blender (loaded by each part): the cast and the places of "My best friend quit 2 years ago".
Same blocky avatars as the other stories."""
import os
import sys

ENGINE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "app", "blender", "story", "base.py")
exec(compile(open(ENGINE, encoding="utf-8").read(), ENGINE, "exec"))   # toys, avatars, lights, cameras and run()

KAI = dict(shirt=(132, 84, 214), pants=(34, 34, 46), hair=(24, 20, 26), style="spiky", outfit="hoodie", sleeves=True)
CAST.update({
    "JAY": dict(shirt=(54, 168, 96), pants=(44, 58, 96), hair=(92, 56, 34), style="cap"),
    "KAI": KAI,
    "FAKE": dict(KAI),
})
GREEN, RED, WHITE, YELLOW, GREY = (70, 220, 120), (255, 60, 60), (255, 255, 255), (255, 220, 70), (170, 176, 200)


def kai(name="KAI"):
    """Kai: purple hoodie and big blue headphones. The copy is built exactly the same."""
    c = toy(name)
    blue = mat("phones", (40, 200, 235), rough=0.25)
    for side in (-1, 1):
        drum((side * (R + 0.05), 0.02, HZ + 0.02), 0.115, 0.085, blue, c["neck"], bevel=0.035).rotation_euler = (0, PI / 2, 0)
        part((side * (R + 0.05), 0.02, HZ + 0.22), (0.045, 0.07, 0.34), blue, c["neck"], 0.015)
    part((0, 0.02, HZ + 0.4), (2 * R + 0.15, 0.07, 0.05), blue, c["neck"], 0.015)
    return c


def red_eyes(c):
    glow = mat("evil", (255, 24, 24), emit=6.0)
    for e in c["eyes"]:
        for o in bpy.data.objects:
            if o.parent == e:
                o.data.materials[0] = glow


def grin(c, f, amount):
    sx, sz = 1 + 0.5 * amount, 1 + 0.8 * amount
    key(c["smile"], f, loc=(0, 0, (HZ - 0.095) * (1 - sz)), scale=(sx, 1, sz))      # stretched about the mouth, not the neck
    key(c["mouth"], f, scale=(0.001,) * 3)


def card(rows, pos, width):
    """A game notification: a dark rounded panel with rows of (text, size, colour)."""
    g = empty(pos)
    height = sum(size * 1.55 for _, size, _ in rows) + 0.16
    box((0, 0.012, 0), (width + 0.05, 0.05, height + 0.05), mat("rim", (96, 110, 170), rough=0.3), 0.025, g)
    box((0, 0, 0), (width, 0.09, height), mat("panel", (18, 20, 34), rough=0.55, coat=0), 0.04, g)
    z = height / 2 - 0.08
    for body, size, colour in rows:
        z -= size * 1.55 / 2
        text3d(body, size, colour, 1.2, g, (0, -0.062, z))
        z -= size * 1.55 / 2
    return g


def pop(o, f, t, start, stop=None, base=1.0):
    u = ramp(t, start, start + 0.25)
    size = u * (1 + 0.25 * math.sin(PI * u)) * (1 - (ramp(t, stop, stop + 0.15) if stop else 0.0))
    key(o, f, scale=(max(size * base, 0.001),) * 3)


def tag(segments, width):
    """The name over a head. segments: [(text, x, size, colour)]"""
    g = empty()
    box((0, 0, 0), (width, 0.06, 0.27), mat("tagback", (16, 18, 30), rough=0.6, coat=0), 0.02, g)
    words = []
    for body, x, size, colour in segments:
        words.append(text3d(body, size, colour, 1.1, g, (x, -0.045, 0)))
    return g, words


def screen_dark(cam, f, amount):
    """A black cover right in front of the lens: the screen going dark."""
    o = bpy.data.objects.get("cover")
    if not o:
        black = mat("black", (0, 0, 0), rough=1.0, coat=0.0)
        black.node_tree.nodes.get("Principled BSDF").inputs["Specular IOR Level"].default_value = 0.0
        o = box((0, 0, -0.5), (1.6, 2.4, 0.004), black, 0, cam)
        o.name = "cover"
    key(o, f, scale=(1, 1, 1) if amount else (0.001,) * 3)


# ---- places ---------------------------------------------------------------------------------------------------------------
def bedroom():
    """Night, three in the morning. A door in the back wall (returns its hinge)."""
    sky((10, 14, 36), 0.6)
    box((0, 4, -0.15), (30, 20, 0.3), mat("floor", (118, 78, 54), rough=0.65), 0)
    wall = mat("wall", (62, 74, 124), rough=0.9, coat=0)
    box((-3.05, 2.3, 3.6), (3.3, 0.2, 7.2), wall, 0)
    box((1.75, 2.3, 3.6), (4.5, 0.2, 7.2), wall, 0)
    box((-0.95, 2.3, 5.0), (0.9, 0.2, 4.4), wall, 0)
    trim = mat("trim", (214, 214, 224), rough=0.55)
    for x in (-1.45, -0.45):
        box((x, 2.18, 1.4), (0.1, 0.08, 2.85), trim, 0.02)
    box((-0.95, 2.18, 2.86), (1.1, 0.08, 0.1), trim, 0.02)
    box((-0.95, 3.6, 1.6), (2.6, 0.1, 3.4), mat("hall", (12, 8, 20), rough=1.0, coat=0), 0)
    hinge = empty((-1.4, 2.2, 0))
    box((0.45, 0, 1.4), (0.9, 0.09, 2.8), mat("front", (150, 96, 70), rough=0.6), 0.03, hinge)
    sphere((0.76, -0.08, 1.3), (0.06,) * 3, mat("brass", (240, 190, 60), rough=0.2), hinge)
    box((1.25, 2.18, 2.35), (1.2, 0.06, 1.2), trim, 0.02)
    box((1.25, 2.14, 2.35), (1.06, 0.02, 1.06), mat("nightpane", (26, 46, 100), emit=0.7), 0.01)
    sphere((1.5, 2.11, 2.62), (0.16, 0.02, 0.16), mat("moon", (255, 246, 216), emit=4.0))
    box((1.25, 2.12, 2.35), (0.05, 0.02, 1.06), trim, 0.005)
    box((1.25, 2.12, 2.35), (1.06, 0.02, 0.05), trim, 0.005)
    box((1.75, 1.45, 0.34), (1.4, 1.2, 0.42), mat("bed", (196, 70, 88), rough=0.85), 0.14)
    box((2.15, 1.5, 0.63), (0.45, 0.85, 0.18), mat("pillow", (240, 236, 232), rough=0.85), 0.09)
    light("AREA", (-2.5, -4.5, 3.5), 110, (0.55, 0.65, 1.0))
    light("AREA", (2.2, 0.0, 3.0), 45, (0.6, 0.7, 1.0), size=1.5)
    light("POINT", (-0.9, 2.9, 2.2), 25, (0.9, 0.15, 0.2), shadow_soft_size=0.4)
    return hinge


def phone_in_hand(c):
    """A phone held up in one hand: its back to us, the lit screen towards its owner."""
    hand = [h for _, _, h, side in c["arms"] if side == 1][0]
    case = part((0, 0, -0.13), (0.22, 0.04, 0.34), mat("case", (26, 28, 40), rough=0.3), hand, 0.012)
    case.rotation_euler = (-(HOLD[1][0] + HOLD[1][2]), 0, 0)
    part((0, 0.024, 0), (0.25, 0.012, 0.37), mat("glow", (150, 205, 255), emit=3.0), case, 0.004)


HOLD = {1: (-0.8, -0.12, -1.15)}


def treehouse(x, y, lit):
    """A tree house on a thick trunk. Returns its pieces from the bottom up, so it can be built block by block."""
    trunk = mat("trunk", (112, 72, 44), rough=0.75, coat=0)
    wood = mat("thwood", (186, 124, 70), rough=0.7, coat=0)
    roof = mat("throof", (206, 70, 60), rough=0.55)
    leaves = mat("leaves", (62, 146, 76), rough=0.7, coat=0)
    pane = mat("thlit", (255, 206, 104), emit=3.2) if lit else mat("thpane", (150, 208, 245), rough=0.1, coat=1.0)
    pieces = [box((x, y + 0.25, 0.95), (0.6, 0.6, 1.9), trunk, 0.05)]
    pieces += [box((x - 0.62, y - 0.2, 0.3 + 0.34 * i), (0.42, 0.08, 0.07), wood, 0.015) for i in range(5)]
    pieces += [box((x, y, 1.98), (2.5, 1.5, 0.18), wood, 0.03)]
    pieces += [box((x, y + 0.15, 2.72), (1.9, 1.1, 1.3), wood, 0.04)]
    pieces += [box((x + dx, y - 0.42, 2.8), (0.45, 0.04, 0.45), pane, 0.015) for dx in (-0.5, 0.5)]
    pieces += [box((x, y - 0.42, 2.5), (0.36, 0.05, 0.84), mat("thdoor", (112, 66, 40), rough=0.7), 0.02)]
    pieces += [cone((x, y + 0.15, 3.78), 1.55, 0.0, 0.85, roof, rot=(0, 0, PI / 4), verts=4, smooth=False)]
    for dx, dz, w in ((-1.5, 2.3, 1.0), (1.5, 2.55, 1.1), (-0.9, 3.7, 0.9), (1.0, 3.9, 0.8), (0.0, 4.4, 0.9)):
        pieces.append(box((x + dx, y + 0.75, dz), (w, 0.8, w * 0.7), leaves, 0.06))
    if lit:
        light("POINT", (x, y - 1.0, 2.7), 60, (1.0, 0.7, 0.3), shadow_soft_size=0.4)
    return pieces


def field(day):
    if day:
        sky((150, 204, 255), 0.7)
    else:
        sky((18, 26, 62), 0.75)
        stars()
    lawn = mat("lawn", (116, 188, 92) if day else (40, 96, 70), rough=0.85, coat=0)
    box((0, 8, -0.15), (60, 60, 0.3), lawn, 0)
    studs(-4.6, 4.6, -4.0, 4.4, 0.0, lawn)
    for x, y in ((-3.4, 4.0), (3.8, 5.0), (-5.0, 8.0), (2.0, 10.0), (-1.6, 11.0)):
        tree(x, y)
    if day:
        sun = light("SUN", (-4, -6, 8), 1.9, (1.0, 0.94, 0.82))
        sun.data.angle = 0.2
        light("AREA", (2.5, -4.0, 3.0), 60, (0.85, 0.9, 1.0))
        for x, y, z, r in ((-2.6, 14, 6.4, 0.9), (2.0, 15, 7.6, 1.1)):
            for dx in (-0.8, 0, 0.8):
                sphere((x + dx * r, y, z + (0.25 * r if dx == 0 else 0)), (r * 0.8, 0.3, r * 0.5), mat("cloud", (255, 255, 255), emit=0.8))
    else:
        light("AREA", (-3.0, -5.0, 4.5), 190, (0.55, 0.68, 1.0))
        light("AREA", (2.0, 5.0, 4.0), 350, (0.45, 0.6, 1.0))


def inside():
    """Inside the tree house at night: plank walls, one weak lamp."""
    sky((12, 14, 34), 0.6)
    box((0, 3, -0.15), (14, 10, 0.3), mat("deck", (130, 86, 52), rough=0.7, coat=0), 0)
    for i in range(16):
        box((-3.6 + 0.48 * i, 2.05, 2.4), (0.46, 0.16, 4.8), mat("plank%d" % (i % 3), ((150, 100, 60), (136, 90, 54), (162, 110, 68))[i % 3], rough=0.8, coat=0), 0.02)
    trim = mat("trim", (214, 214, 224), rough=0.55)
    box((-1.35, 1.93, 2.55), (1.0, 0.06, 0.9), trim, 0.02)
    box((-1.35, 1.89, 2.55), (0.88, 0.02, 0.78), mat("nightpane", (28, 50, 108), emit=0.7), 0.01)
    sphere((-1.15, 1.86, 2.72), (0.11, 0.02, 0.11), mat("moon", (255, 246, 216), emit=4.0))
    for i, colour in enumerate(((230, 70, 60), (250, 190, 40), (60, 150, 230), (90, 200, 90))):
        box((1.5 + 0.3 * (i % 2), 1.4, 0.16 + 0.31 * (i // 2)), (0.29, 0.29, 0.29), mat("blk%d" % i, colour), 0.03)
    for dx, dz in ((0, 0), (0.42, 0.1)):
        box((1.2 + dx, 1.94, 2.45 + dz), (0.34, 0.03, 0.42), mat("paper", (232, 226, 206), rough=0.9, coat=0), 0.005).rotation_euler = (0, dx - 0.2, 0)
    lamp = light("POINT", (1.6, -0.2, 2.9), 85, (1.0, 0.7, 0.4), shadow_soft_size=0.4)
    light("AREA", (-2.4, -4.5, 3.4), 90, (0.5, 0.62, 1.0))
    light("AREA", (0.5, -0.5, 4.2), 40, (0.55, 0.6, 1.0), size=2.0, target=(0.4, 1.4, 1.0))
    return lamp
