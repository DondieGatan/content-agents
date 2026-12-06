"""Blocky game-style avatars and parts, replacing the round toys. Exec'd inside scene.py after the toy helpers, so the same
stand / sit / aim code moves them. Original outfits and faces, no logos."""

S = 0.31          # one stud, in metres: legs 1x2x1, torso 2x2x1, arms 1x2x1, like a classic blocky avatar
SIZE = 0.92       # the whole avatar a little smaller, so four fit across a phone screen
R = 0.235         # head radius
HZ = 0.215        # middle of the head above the neck

REST = {-1: (0.0, 0.015, 0.0), 1: (0.0, -0.015, 0.0)}      # arms straight down against the body


def part(loc, size, material, parent=None, bevel=0.016):
    """A flat-sided plastic part with just a little edge softening."""
    o = box(loc, size, material, bevel, parent, segs=2)
    for p in o.data.polygons:
        p.use_smooth = False
    return o


def drum(loc, r, depth, material, parent=None, bevel=0.1, verts=48):
    """A cylinder with rounded rims: the head shape, also used for hair tops."""
    o = cyl(loc, r, depth, material, parent=parent, verts=verts)
    b = o.modifiers.new("b", "BEVEL")
    b.width, b.segments, b.limit_method, b.angle_limit = bevel, 6, "ANGLE", 1.0
    for p in o.data.polygons:
        p.use_smooth = True
    return o


def front(x, out=0.003):
    """How far forward the round face is at this x."""
    return -math.sqrt(R * R - x * x) - out


def line(points, thickness, material, parent):
    cu = bpy.data.curves.new("line", "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution, cu.use_fill_caps = "3D", thickness, 4, True
    sp = cu.splines.new("POLY")
    sp.points.add(len(points) - 1)
    for i, p in enumerate(points):
        sp.points[i].co = (*p, 1.0)
    o = bpy.data.objects.new("line", cu)
    bpy.context.collection.objects.link(o)
    cu.materials.append(material)
    o.parent = parent
    return o


def toy(name):
    s = CAST[name]
    skin = mat("skin", s.get("skin", (246, 206, 150)), rough=0.38)
    shirt, pants = mat(name + "s", s["shirt"], rough=0.36), mat(name + "p", s["pants"], rough=0.4)
    shoe = mat(name + "shoe", tuple(int(v * 0.45) for v in s["pants"]), rough=0.4)
    white = mat("white", (244, 244, 240), rough=0.4)
    hair, ink = mat(name + "h", s["hair"], rough=0.6, coat=0.0), mat("ink", (16, 14, 18), rough=0.2, coat=0.6)
    root = empty()
    root.scale = (SIZE,) * 3
    body = empty((0, 0, 2 * S), root)
    legs, arms = [], []
    for side in (-1, 1):
        hip = empty((side * S / 2, 0, 0), body)
        part((0, 0, -S / 2), (S - 0.008, S, S), pants, hip)
        knee = empty((0, 0, -S), hip)
        part((0, 0, -0.36 * S), (S - 0.008, S, 0.72 * S), pants, knee)
        part((0, -0.006, -0.86 * S), (S - 0.002, S + 0.016, 0.28 * S), shoe, knee)
        legs.append((hip, knee, side))
    chest = empty((0, 0, 0), body)
    part((0, 0, S), (2 * S, S, 2 * S), shirt, chest)
    for side in (-1, 1):
        sh = empty((side * 1.5 * S, 0, 1.62 * S), chest)
        part((0, 0, -0.11 * S), (S - 0.006, S, 0.98 * S), shirt, sh)
        el = empty((0, 0, -0.6 * S), sh)
        part((0, 0, -0.17 * S), (S - 0.008, S - 0.006, 0.34 * S), shirt if s.get("sleeves") else skin, el)
        part((0, 0, -0.68 * S), (S - 0.008, S - 0.006, 0.68 * S), skin, el)
        hand = empty((0, 0, -0.85 * S), el)
        arms.append((sh, el, hand, side))
    # the outfit: flat shapes on the front of the torso
    face_y = -S / 2 - 0.004
    outfit = s.get("outfit")
    if outfit == "hoodie":
        part((0, face_y, 0.17), (0.34, 0.014, 0.16), mat(name + "pocket", tuple(int(v * 0.82) for v in s["shirt"])), chest, 0.004)
        for side in (-1, 1):
            part((side * 0.06, face_y - 0.004, 0.47), (0.022, 0.012, 0.18), white, chest, 0.003)
    elif outfit == "stripe":
        for z in (0.34, 0.45):
            part((0, face_y, z), (2 * S - 0.01, 0.012, 0.045), white, chest, 0.003)
    elif outfit == "apron":
        apron = mat("apron", (52, 128, 74), rough=0.5)
        part((0, face_y, 0.2), (0.4, 0.016, 0.38), apron, chest, 0.004)
        for side in (-1, 1):
            part((side * 0.15, face_y, 0.5), (0.05, 0.014, 0.24), apron, chest, 0.003)
    elif outfit == "overall":
        denim = mat(name + "bib", s["pants"])
        part((0, face_y, 0.2), (0.36, 0.016, 0.3), denim, chest, 0.004)
        for side in (-1, 1):
            part((side * 0.15, face_y, 0.47), (0.055, 0.014, 0.28), denim, chest, 0.003)
            sphere((side * 0.15, face_y - 0.012, 0.33), (0.022, 0.012, 0.022), mat("button", (240, 196, 60)), chest, 10)
    elif outfit == "vest":
        part((0, face_y, S), (0.15, 0.012, 2 * S - 0.01), white, chest, 0.003)
        for z in (0.18, 0.32, 0.46):
            sphere((0, face_y - 0.012, z), (0.018, 0.01, 0.018), ink, chest, 10)
    elif outfit == "suit":
        part((0, face_y, 0.45), (0.19, 0.012, 0.32), white, chest, 0.003)
    part((0, 0, 0.025), (2 * S + 0.006, S + 0.006, 0.055), mat("belt", (40, 34, 36), rough=0.5), chest, 0.006)

    neck = empty((0, 0, 2 * S), chest)
    drum((0, 0, HZ), R, 0.43, skin, neck, bevel=0.11)
    eyes, brows = [], []
    for side in (-1, 1):
        x = side * 0.078
        e = empty((x, front(x, 0.001), HZ + 0.025), neck)
        e.rotation_euler = (0, 0, math.asin(x / R))
        sphere((0, 0, 0), (0.029, 0.011, 0.047), ink, e, 20)
        sphere((0.008, -0.01, 0.018), (0.008, 0.004, 0.01), mat("shine", (255, 255, 255), emit=2.0), e, 10)
        eyes.append(e)
        brows.append(part((x, front(x, 0.004), HZ + 0.1), (0.066, 0.012, 0.015), ink, neck, 0.004))
    smile = empty((0, 0, 0), neck)
    pts = []
    for i in range(17):
        u = i / 8 - 1
        x = 0.095 * u
        pts.append((x, front(x, 0.002), HZ - 0.062 - 0.045 * (1 - u * u)))
    line(pts, 0.0095, ink, smile)
    frown = empty((0, 0, 0), neck)
    line([(0.062 * (i / 6 - 1), front(0.062 * (i / 6 - 1), 0.002), HZ - 0.112 + 0.03 * (1 - (i / 6 - 1) ** 2)) for i in range(13)], 0.009, ink, frown)
    frown.scale = (0.001,) * 3
    mouth = empty((0, front(0, 0.0), HZ - 0.092), neck)
    sphere((0, 0, 0), (0.058, 0.014, 0.047), mat("mouth", (70, 12, 20)), mouth, 20)
    sphere((0, -0.01, -0.022), (0.034, 0.007, 0.018), mat("tongue", (236, 96, 108)), mouth, 12)
    hairdo(s["style"], hair, neck)
    if s.get("bow"):
        pink = mat("bow", s["bow"], rough=0.4)
        for side in (-1, 1):
            part((0.13 + side * 0.065, -0.1, HZ + 0.3), (0.11, 0.07, 0.09), pink, neck, 0.025).rotation_euler = (0, side * 0.35, 0)
        part((0.13, -0.115, HZ + 0.3), (0.055, 0.075, 0.055), pink, neck, 0.015)
    return {"root": root, "body": body, "chest": chest, "neck": neck, "legs": legs, "arms": arms, "eyes": eyes, "brows": brows,
            "smile": smile, "frown": frown, "mouth": mouth, "blink": [rnd.uniform(0.4, 2.0) + k * rnd.uniform(2.2, 3.4) for k in range(5)]}


def hairdo(style, hair, neck):
    """Chunky hat-like hair sitting on the head."""
    top = HZ + 0.19
    if style == "cap":
        red = mat("cap", (214, 36, 36), rough=0.35)
        drum((0, 0.015, top + 0.035), R + 0.022, 0.16, red, neck, bevel=0.075)
        part((0, -R - 0.05, top - 0.025), (0.3, 0.19, 0.035), red, neck, 0.015)
        part((0, 0.17, HZ + 0.02), (0.38, 0.14, 0.24), hair, neck, 0.05)
        sphere((0, 0.015, top + 0.12), (0.035, 0.035, 0.02), red, neck, 10)
        return
    drum((0, 0.025, top + 0.015), R + 0.022, 0.14, hair, neck, bevel=0.06)
    part((0, 0.16, HZ + 0.02), (0.47, 0.17, 0.36), hair, neck, 0.06)
    for side in (-1, 1):
        part((side * (R - 0.005), 0.06, HZ + 0.06), (0.075, 0.24, 0.26), hair, neck, 0.03)
    if style == "spiky":
        for x, y, tall, lean in ((-0.15, -0.1, 0.17, -0.55), (-0.04, -0.13, 0.21, -0.2), (0.09, -0.11, 0.19, 0.3), (0.17, -0.03, 0.15, 0.65),
                                 (-0.12, 0.05, 0.2, -0.35), (0.04, 0.03, 0.23, 0.2), (0.12, 0.12, 0.17, 0.5), (-0.07, 0.15, 0.16, -0.25)):
            cone((x, y, top + 0.115), 0.085, 0.0, tall, hair, rot=(-y * 1.8, lean, 0), parent=neck, verts=4, smooth=False)
        fringe = part((0.05, -R + 0.015, top - 0.01), (0.34, 0.09, 0.08), hair, neck, 0.025)
        fringe.rotation_euler = (0, 0.2, 0)
    elif style == "long":
        part((0, 0.19, HZ - 0.27), (0.52, 0.14, 0.66), hair, neck, 0.05)
        for side in (-1, 1):
            part((side * (R + 0.012), 0.045, HZ - 0.13), (0.075, 0.23, 0.56), hair, neck, 0.03)
        fringe = part((0.065, -R + 0.01, top - 0.005), (0.33, 0.085, 0.09), hair, neck, 0.03)
        fringe.rotation_euler = (0, 0.26, 0)
    elif style == "shades":
        glass = mat("shades", (8, 8, 12), rough=0.05, coat=1.0)
        for side in (-1, 1):
            lens_ = part((side * 0.088, front(0.088, 0.022), HZ + 0.028), (0.15, 0.025, 0.09), glass, neck, 0.02)
            lens_.rotation_euler = (0, 0, side * 0.36)
            part((side * (R + 0.004), -0.07, HZ + 0.055), (0.016, 0.2, 0.022), glass, neck, 0.005)
        part((0, front(0, 0.028), HZ + 0.055), (0.05, 0.016, 0.018), glass, neck, 0.005)


def face_anim(c, f, t, openness=0.0, wide=0.0, scared=0.0):
    blink = any(0 <= t - b < 0.13 for b in c["blink"])
    for i, e in enumerate(c["eyes"]):
        key(e, f, scale=(1 + 0.2 * wide, 1, 0.12 if blink else 1 + 0.25 * wide))
    for i, b in enumerate(c["brows"]):
        side = (-1, 1)[i]
        x = side * 0.078
        key(b, f, loc=(x, front(x, 0.004), HZ + 0.1 + 0.022 * wide + 0.008 * openness), rot=(0, side * 0.32 * scared, math.asin(x / R)))
    talking = openness > 0.12
    key(c["mouth"], f, scale=(1 + 0.2 * openness, 1, 0.3 + 1.0 * openness) if talking else (0.001,) * 3)
    key(c["smile"], f, scale=(0.001,) * 3 if talking or scared > 0.4 else (1, 1, 1))
    key(c["frown"], f, scale=(1, 1, 1) if scared > 0.4 and not talking else (0.001,) * 3)


def studs(x0, x1, y0, y1, z, material, step=S):
    """Rows of baseplate studs. One mesh, shared by every stud."""
    first = cyl((x0, y0, z + 0.017), 0.085, 0.034, material, verts=16)
    for p in first.data.polygons:
        p.use_smooth = False
    nx, ny = int((x1 - x0) / step) + 1, int((y1 - y0) / step) + 1
    for i in range(nx):
        for j in range(ny):
            if i or j:
                o = first.copy()
                o.location = (x0 + i * step, y0 + j * step, z + 0.017)
                bpy.context.collection.objects.link(o)
