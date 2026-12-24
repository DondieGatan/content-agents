"""Runs inside Blender (loaded by a story's world.py after base.py): second-generation avatars.

Same joints as avatar.py (root, body, chest, neck, legs, arms, eyes, brows, smile, frown, mouth), so stand / sit / walk / aim and every
older helper keep working, but they look and act better: soft rounded limbs, a round head with real eyes (white, iris, pupil, shine)
that look around, thick expressive brows, blush, nose, ears, a mouth with teeth and tongue, richer hair, clothes with collars, cuffs and
soles, and extras (backpack, scarf, glasses, headphones). Original designs, no logos.

    CAST["JAY"] = dict(shirt=.., pants=.., hair=.., style="spiky", outfit="hoodie", skin=.., eyes=.., shoes=.., extra="backpack")
"""

S = 0.31
SIZE = 0.92
HRX, HRY, HRZ = 0.285, 0.255, 0.275            # the head: a soft cube (half sizes)
HZ = 0.30                                       # its middle above the neck
R = HRX                                         # (older helpers read these)
BEV = 0.115                                     # how round the cube's edges are
FLAT_X, FLAT_Z = HRX - BEV, HRZ - BEV           # the flat part of the face


def fy(x, z, out=0.0):
    """How far forward the head's surface is at this x and height z (neck frame)."""
    dx, dz = max(0.0, abs(x) - FLAT_X), max(0.0, abs(z - HZ) - FLAT_Z)
    return -(HRY - BEV + math.sqrt(max(BEV * BEV - dx * dx - dz * dz, 0.0004))) - out


def tilt(x):
    """The turn of a face feature at x, so it follows the rounded side of the head."""
    d = abs(x) - FLAT_X
    return 0.0 if d <= 0 else math.copysign(math.asin(min(d / BEV, 0.95)), x)


def front(x, out=0.003):
    return fy(x, HZ, out)


def soft(loc, size, material, parent=None, bevel=0.05, segs=5):
    o = box(loc, size, material, bevel, parent, segs=segs)
    for p in o.data.polygons:
        p.use_smooth = True
    return o


def ball(loc, scale, material, parent=None, segs=24):
    return sphere(loc, scale, material, parent, segs)


def torus(loc, major, minor, material, rot=(0, 0, 0), parent=None):
    bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor, location=loc, rotation=rot, major_segments=28, minor_segments=8)
    o = bpy.context.active_object
    for p in o.data.polygons:
        p.use_smooth = True
    return link(o, material, parent)


def tone(rgb, k):
    return tuple(max(0, min(255, int(v * k))) for v in rgb)


def toy(name):
    s = CAST[name]
    skin_rgb = s.get("skin", (246, 206, 162))
    skin = mat("sk%d_%d_%d" % skin_rgb, skin_rgb, rough=0.45, coat=0.1)
    shirt_rgb, pants_rgb = s["shirt"], s["pants"]
    shirt, pants = mat(name + "s", shirt_rgb, rough=0.55, coat=0.05), mat(name + "p", pants_rgb, rough=0.6, coat=0.05)
    shirt_dark = mat(name + "sd", tone(shirt_rgb, 0.78), rough=0.6, coat=0.05)
    pants_dark = mat(name + "pd", tone(pants_rgb, 0.8), rough=0.6, coat=0.05)
    shoe_rgb = s.get("shoes", tone(pants_rgb, 0.5))
    shoe = mat(name + "shoe", shoe_rgb, rough=0.45)
    sole = mat("sole", (240, 238, 232), rough=0.5)
    white = mat("white", (244, 244, 240), rough=0.4)
    hair = mat(name + "h", s["hair"], rough=0.42, coat=0.3)
    ink = mat("ink", (22, 18, 20), rough=0.25, coat=0.5)
    root = empty()
    root.scale = (SIZE,) * 3
    body = empty((0, 0, 2 * S), root)

    # legs: thigh, shin, cuff, sneaker with a white sole
    legs = []
    for side in (-1, 1):
        hip = empty((side * 0.15, 0, 0), body)
        soft((0, 0, -0.15), (0.27, 0.27, 0.36), pants, hip, 0.075)
        knee = empty((0, 0, -S), hip)
        soft((0, 0, -0.115), (0.245, 0.25, 0.30), pants, knee, 0.07)
        soft((0, 0, -0.235), (0.26, 0.265, 0.05), pants_dark, knee, 0.02)
        soft((0, -0.045, -0.27), (0.245, 0.37, 0.12), shoe, knee, 0.055)
        soft((0, -0.045, -0.31), (0.25, 0.375, 0.04), sole, knee, 0.018)
        soft((0, -0.12, -0.255), (0.15, 0.06, 0.07), white, knee, 0.025)            # the toe cap
        legs.append((hip, knee, side))

    # torso
    chest = empty((0, 0, 0), body)
    dress = s.get("outfit") == "dress"
    soft((0, 0, S), (0.60, 0.31, 0.60), shirt, chest, 0.105, 6)
    soft((0, 0, 0.03), (0.615, 0.325, 0.065), shirt_dark if not dress else shirt, chest, 0.03)            # the hem
    ball((0, 0, 0.56), (0.17, 0.12, 0.06), shirt, chest, 16)                                                # the shoulder line, a little softer
    collar = mat(name + "col", tone(shirt_rgb, 1.12), rough=0.5)
    torus((0, -0.005, 0.605), 0.115, 0.03, collar, parent=chest)
    arms = []
    long_sleeve = bool(s.get("sleeves"))
    for side in (-1, 1):
        sh = empty((side * 0.40, 0, 0.52), chest)
        ball((0, 0, 0), (0.115, 0.115, 0.115), shirt, sh, 18)
        soft((0, 0, -0.095), (0.195, 0.205, 0.285), shirt, sh, 0.07)
        el = empty((0, 0, -0.215), sh)
        soft((0, 0, -0.125), (0.172, 0.18, 0.27), shirt if long_sleeve else skin, el, 0.065)
        soft((0, 0, -0.02), (0.205, 0.215, 0.07), shirt_dark, el, 0.03) if not long_sleeve else None            # the short sleeve's hem
        if long_sleeve:
            soft((0, 0, -0.245), (0.2, 0.21, 0.045), shirt_dark, el, 0.02)
        hand = empty((0, 0, -0.275), el)
        soft((0, 0, -0.045), (0.125, 0.105, 0.15), skin, hand, 0.05)
        ball((-side * 0.07, -0.03, -0.02), (0.035, 0.04, 0.06), skin, hand, 12)                                # a thumb
        arms.append((sh, el, hand, side))

    # clothes on top
    face_y = -0.155
    outfit = s.get("outfit")
    if outfit == "hoodie":
        soft((0, 0.1, 0.62), (0.34, 0.15, 0.14), shirt_dark, chest, 0.06)                                     # the hood, behind the neck
        soft((0, face_y, 0.16), (0.36, 0.035, 0.15), shirt_dark, chest, 0.03)                                  # the pocket
        for side in (-1, 1):
            soft((side * 0.07, face_y - 0.004, 0.5), (0.02, 0.02, 0.2), white, chest, 0.008)                   # drawstrings
            ball((side * 0.07, face_y - 0.008, 0.395), (0.018, 0.018, 0.018), white, chest, 8)
    elif outfit == "stripe":
        for z in (0.2, 0.34, 0.48):
            soft((0, 0, z), (0.612, 0.318, 0.05), white, chest, 0.02)
    elif outfit == "jacket":
        soft((0, face_y - 0.003, S), (0.022, 0.01, 0.6), mat(name + "zip", tone(shirt_rgb, 0.5), rough=0.4), chest, 0.004)                   # the zip
        for side in (-1, 1):
            c = soft((side * 0.1, face_y - 0.01, 0.585), (0.12, 0.03, 0.09), shirt_dark, chest, 0.02)
            c.rotation_euler = (0, side * 0.45, 0)
            soft((side * 0.2, face_y - 0.01, 0.15), (0.12, 0.03, 0.12), shirt_dark, chest, 0.03)             # pockets
    elif outfit == "overall":
        denim = mat(name + "bib", pants_rgb, rough=0.6)
        soft((0, face_y - 0.004, 0.2), (0.38, 0.03, 0.34), denim, chest, 0.03)
        for side in (-1, 1):
            soft((side * 0.15, face_y - 0.004, 0.5), (0.06, 0.03, 0.3), denim, chest, 0.02)
            ball((side * 0.15, face_y - 0.022, 0.36), (0.025, 0.012, 0.025), mat("button", (240, 196, 60), rough=0.3), chest, 10)
    elif outfit == "apron":
        apron = mat("apron", (60, 136, 84), rough=0.55)
        soft((0, face_y - 0.004, 0.22), (0.42, 0.03, 0.42), apron, chest, 0.035)
        for side in (-1, 1):
            soft((side * 0.15, face_y - 0.004, 0.52), (0.055, 0.028, 0.26), apron, chest, 0.02)
    elif outfit == "vest":
        vest = mat(name + "vest", tone(pants_rgb, 1.0), rough=0.55)
        for side in (-1, 1):
            soft((side * 0.15, face_y - 0.004, S), (0.26, 0.03, 0.56), vest, chest, 0.04)
        for z in (0.17, 0.3, 0.43):
            ball((0, face_y - 0.02, z), (0.02, 0.012, 0.02), ink, chest, 10)
    elif outfit == "suit":
        soft((0, face_y - 0.004, 0.4), (0.09, 0.03, 0.34), mat("tie", (190, 40, 60), rough=0.4), chest, 0.02)
        for side in (-1, 1):
            c = soft((side * 0.1, face_y - 0.008, 0.56), (0.13, 0.03, 0.12), pants_dark, chest, 0.02)
            c.rotation_euler = (0, side * 0.5, 0)
    elif outfit == "dress":
        k = cone((0, 0, -0.04), 0.4, 0.27, 0.34, shirt, parent=body, verts=40)
        soft((0, 0, 0.0), (0.58, 0.31, 0.05), shirt_dark, chest, 0.02)
    elif outfit == "scarf":
        torus((0, 0, 0.6), 0.14, 0.055, mat(name + "scarf", (222, 70, 70), rough=0.7), parent=chest)
        soft((0.1, face_y - 0.04, 0.46), (0.07, 0.03, 0.26), mat(name + "scarf", (222, 70, 70), rough=0.7), chest, 0.02)
    soft((0, 0, 0.065), (0.62, 0.32, 0.03), mat("belt", (44, 38, 40), rough=0.5), chest, 0.01) if outfit in ("suit", "jacket", "overall") else None
    extra = s.get("extra")
    if extra == "backpack":
        pack = mat(name + "pack", s.get("pack", (60, 110, 190)), rough=0.5)
        soft((0, 0.26, 0.34), (0.4, 0.2, 0.48), pack, chest, 0.07)
        soft((0, 0.34, 0.22), (0.3, 0.04, 0.16), mat(name + "packd", tone(s.get("pack", (60, 110, 190)), 0.8), rough=0.5), chest, 0.02)
        for side in (-1, 1):
            soft((side * 0.19, -0.02, 0.4), (0.07, 0.34, 0.07), pack, chest, 0.02)

    # head
    neck = empty((0, 0, 2 * S), chest)
    cyl((0, 0, 0.03), 0.085, 0.1, skin, parent=neck)
    soft((0, 0, HZ), (2 * HRX, 2 * HRY, 2 * HRZ), skin, neck, BEV, 8)
    for side in (-1, 1):
        soft((side * (HRX + 0.005), 0.02, HZ - 0.01), (0.035, 0.07, 0.11), skin, neck, 0.016)
    soft((0, fy(0, HZ - 0.045) - 0.012, HZ - 0.045), (0.05, 0.035, 0.045), mat("nose%d" % skin_rgb[0], tone(skin_rgb, 0.94), rough=0.5), neck, 0.015)

    eye_rgb = s.get("eyes", (70, 46, 30))
    iris_m, pupil_m = mat("iris%d_%d_%d" % eye_rgb, eye_rgb, rough=0.2, coat=0.9), mat("pupil", (8, 6, 8), rough=0.15, coat=0.9)
    shine = mat("shine", (255, 255, 255), emit=2.0)
    cheek = mat("cheek", tone((244, 150, 138), 1.0), rough=0.9, coat=0)
    eyes, gazes, brows = [], [], []
    for side in (-1, 1):
        x = side * 0.105
        z = HZ + 0.02
        e = empty((x, fy(x, z), z), neck)
        e.rotation_euler = (0, 0, tilt(x))
        ball((0, 0.012, 0), (0.06, 0.026, 0.074), mat("eyewhite", (250, 250, 248), rough=0.25, coat=0.6), e, 20)
        gz = empty((0, 0, 0), e)
        ball((0, -0.007, -0.002), (0.041, 0.012, 0.052), iris_m, gz, 20)
        ball((0, -0.014, -0.002), (0.021, 0.008, 0.028), pupil_m, gz, 14)
        ball((0.017, -0.02, 0.02), (0.012, 0.006, 0.014), shine, gz, 10)
        ball((-0.012, -0.019, -0.022), (0.006, 0.004, 0.007), shine, gz, 8)
        eyes.append(e)
        gazes.append(gz)
        bz = HZ + 0.115
        b = soft((x, fy(x, bz, 0.004), bz), (0.095, 0.022, 0.026), hair if s["style"] != "cap" else hair, neck, 0.011)
        brows.append(b)
        cx, cz = side * 0.165, HZ - 0.06
        c = ball((cx, fy(cx, cz) - 0.001, cz), (0.044, 0.011, 0.028), cheek, neck, 10)
        c.rotation_euler = (0, 0, tilt(cx))
    smile = empty((0, 0, 0), neck)
    pts = []
    for i in range(21):
        u = i / 10 - 1
        x = 0.085 * u
        z = HZ - 0.088 - 0.04 * (1 - u * u)
        pts.append((x, fy(x, z, 0.002), z))
    line(pts, 0.0105, ink, smile)
    frown = empty((0, 0, 0), neck)
    pts = []
    for i in range(15):
        u = i / 7 - 1
        x = 0.065 * u
        z = HZ - 0.128 + 0.034 * (1 - u * u)
        pts.append((x, fy(x, z, 0.002), z))
    line(pts, 0.0095, ink, frown)
    frown.scale = (0.001,) * 3
    mouth = empty((0, fy(0, HZ - 0.105, 0.0), HZ - 0.105), neck)
    ball((0, 0, 0), (0.058, 0.018, 0.05), mat("mouth", (84, 16, 26), rough=0.6), mouth, 20)
    ball((0, -0.012, 0.03), (0.042, 0.008, 0.013), white, mouth, 12)
    ball((0, -0.011, -0.026), (0.034, 0.008, 0.02), mat("tongue", (236, 100, 112), rough=0.6), mouth, 12)
    hairdo(s["style"], hair, neck, s)
    glasses = s.get("extra") == "glasses"
    if glasses:
        frame = mat("glassframe", (28, 26, 34), rough=0.3)
        for side in (-1, 1):
            x, z = side * 0.105, HZ + 0.02
            torus((x, fy(x, z, 0.03), z), 0.075, 0.009, frame, rot=(PI / 2, 0, 0), parent=neck)
        soft((0, fy(0, HZ + 0.025, 0.035), HZ + 0.025), (0.06, 0.012, 0.012), frame, neck, 0.004)
    if s.get("extra") == "headphones":
        pad = mat("pad", (38, 38, 48), rough=0.4)
        for side in (-1, 1):
            soft((side * (HRX + 0.02), 0.02, HZ), (0.06, 0.12, 0.16), pad, neck, 0.03)
        torus((0, 0.02, HZ + 0.02), 0.285, 0.016, pad, rot=(PI / 2, 0, 0), parent=neck)
    return {"root": root, "body": body, "chest": chest, "neck": neck, "legs": legs, "arms": arms, "eyes": eyes, "gaze": gazes, "brows": brows,
            "smile": smile, "frown": frown, "mouth": mouth, "name": name, "blink": [rnd.uniform(0.4, 2.0) + k * rnd.uniform(2.2, 3.4) for k in range(6)]}


def hairdo(style, hair, neck, s):
    """Chunky, soft-edged hair pieces on the cube head (same look as the blocky game avatars, with better shapes)."""
    top = HZ + HRZ
    def slab(loc, size, mat_=None, bevel=0.05, rot=None):
        o = soft(loc, size, mat_ or hair, neck, bevel)
        if rot:
            o.rotation_euler = rot
        return o
    def base(thick=0.085, back=0.17):
        slab((0, 0.02, top + thick / 2 - 0.02), (2 * HRX + 0.04, 2 * HRY + 0.05, thick + 0.04), bevel=0.06)         # the top
        slab((0, HRY - 0.01, HZ + 0.1), (2 * HRX + 0.04, 0.1, 2 * HRZ - 0.17), bevel=0.05)                      # the back
        for side in (-1, 1):
            slab((side * (HRX + 0.004), 0.07, HZ + 0.17), (0.07, 2 * HRY - 0.12, 0.17), bevel=0.03)                 # above the ears
    if style == "cap":
        red = mat("capred", s.get("cap", (214, 36, 36)), rough=0.45, coat=0.25)
        slab((0, 0.02, top + 0.04), (2 * HRX + 0.06, 2 * HRY + 0.06, 0.13), red, 0.06)
        slab((0, HRY - 0.02, HZ + 0.1), (2 * HRX + 0.05, 0.1, 0.3), red, 0.04)
        slab((0, -HRY - 0.07, top - 0.005), (0.4, 0.22, 0.035), red, 0.015, rot=(-0.1, 0, 0))
        slab((0, HRY - 0.01, HZ - 0.07), (2 * HRX - 0.02, 0.07, 0.14), hair, 0.03)
        return
    if style == "beanie":
        knit = mat("beanie", s.get("cap", (214, 90, 60)), rough=0.85, coat=0)
        slab((0, 0.0, top + 0.06), (2 * HRX + 0.07, 2 * HRY + 0.07, 0.2), knit, 0.07)
        slab((0, 0.0, top - 0.03), (2 * HRX + 0.09, 2 * HRY + 0.09, 0.07), mat("beaniecuff", tone(s.get("cap", (214, 90, 60)), 0.8), rough=0.85, coat=0), 0.03)
        ball((0, 0.0, top + 0.2), (0.07, 0.07, 0.07), mat("pom", (245, 240, 230), rough=0.9, coat=0), neck, 12)
        slab((0, HRY - 0.01, HZ - 0.03), (2 * HRX - 0.02, 0.07, 0.17), hair, 0.03)
        return
    if style == "bald":
        return
    base()
    fringe_z = top - 0.02
    if style in ("spiky", "shades"):
        for x, y, tall, lean in ((-0.18, -0.08, 0.14, -0.5), (-0.06, -0.14, 0.19, -0.2), (0.07, -0.13, 0.18, 0.25), (0.18, -0.05, 0.14, 0.55),
                                 (-0.13, 0.06, 0.17, -0.35), (0.03, 0.04, 0.2, 0.1), (0.13, 0.1, 0.16, 0.45)):
            cone((x, y, top + 0.08), 0.1, 0.0, tall, hair, rot=(-y * 1.5, lean, 0), parent=neck, verts=4, smooth=False)
        slab((0.05, -HRY + 0.0, fringe_z - 0.005), (0.4, 0.1, 0.1), bevel=0.04, rot=(0, 0.12, 0))
        slab((-0.19, -HRY + 0.02, fringe_z - 0.06), (0.14, 0.09, 0.14), bevel=0.04)
        if style == "shades":
            glass = mat("shades", (8, 8, 12), rough=0.05, coat=1.0)
            for side in (-1, 1):
                x, z = side * 0.105, HZ + 0.02
                slab((x, fy(x, z, 0.03), z), (0.16, 0.03, 0.1), glass, 0.02)
            slab((0, fy(0, HZ + 0.03, 0.035), HZ + 0.03), (0.06, 0.014, 0.014), glass, 0.004)
    elif style == "long":
        slab((0, HRY + 0.03, HZ - 0.12), (2 * HRX + 0.06, 0.13, 0.62), bevel=0.05)
        for side in (-1, 1):
            slab((side * (HRX + 0.01), 0.07, HZ - 0.09), (0.085, 2 * HRY - 0.04, 0.5), bevel=0.035)
        slab((0.06, -HRY + 0.0, fringe_z - 0.02), (0.44, 0.1, 0.12), bevel=0.05, rot=(0, 0.14, 0))
        slab((-0.2, -HRY + 0.02, fringe_z - 0.1), (0.12, 0.09, 0.16), bevel=0.04)
        if s.get("bow"):
            pink = mat("bow", s["bow"], rough=0.4)
            for side in (-1, 1):
                slab((0.18 + side * 0.06, -0.05, top + 0.08), (0.11, 0.06, 0.09), pink, 0.025, rot=(0, side * 0.4, 0))
            ball((0.18, -0.06, top + 0.08), (0.03, 0.03, 0.03), pink, neck, 10)
    elif style == "bob":
        slab((0, HRY + 0.02, HZ - 0.06), (2 * HRX + 0.07, 0.12, 0.46), bevel=0.05)
        for side in (-1, 1):
            slab((side * (HRX + 0.01), 0.04, HZ - 0.08), (0.085, 2 * HRY, 0.4), bevel=0.035)
        slab((0.0, -HRY + 0.0, fringe_z - 0.03), (0.5, 0.1, 0.13), bevel=0.05)
    elif style == "curly":
        for k in range(12):
            a = k / 12 * 2 * PI
            ball((0.2 * math.cos(a), 0.21 * math.sin(a) + 0.02, top + 0.02), (0.1, 0.1, 0.1), hair, neck, 12)
        for x, y in ((0, 0), (0.1, 0.07), (-0.1, 0.07), (0, 0.14), (0.1, -0.08), (-0.1, -0.08)):
            ball((x, y, top + 0.09), (0.11, 0.11, 0.1), hair, neck, 12)
    elif style == "bun":
        ball((0, 0.02, top + 0.17), (0.12, 0.12, 0.11), hair, neck, 16)
        slab((0.04, -HRY + 0.0, fringe_z - 0.02), (0.42, 0.1, 0.1), bevel=0.04, rot=(0, 0.1, 0))
    elif style == "side":
        slab((0.0, -HRY + 0.0, fringe_z - 0.03), (0.5, 0.1, 0.14), bevel=0.05)
        slab((-0.2, -HRY + 0.03, fringe_z - 0.15), (0.12, 0.09, 0.3), bevel=0.04)


def face_anim(c, f, t, openness=0.0, wide=0.0, scared=0.0, gaze=0.0, glad=0.0, angry=0.0, sad=0.0, lids=0.0):
    """One frame of a face. wide: surprised eyes; scared / sad: brows up in the middle; angry: brows down in the middle; glad: a big smile,
    squinting eyes; gaze: eyes left (-1) or right (+1); lids: heavy-eyed (0..1)."""
    blink = any(0 <= t - b < 0.14 for b in c["blink"])
    shut = 1.0 if blink else 0.0
    for i, e in enumerate(c["eyes"]):
        squint = 0.55 * glad + 0.45 * lids + 0.18 * angry
        key(e, f, scale=(1 + 0.12 * wide, 1, max(0.08, (1 + 0.28 * wide - squint) * (1 - 0.92 * shut))))
    for i, g in enumerate(c["gaze"]):
        key(g, f, loc=(0.017 * gaze, 0, 0.004 * wide))
    for i, b in enumerate(c["brows"]):
        side = (-1, 1)[i]
        x = side * 0.105
        bz = HZ + 0.115 + 0.032 * wide + 0.012 * openness + 0.02 * (scared + sad) - 0.03 * angry - 0.012 * lids + 0.01 * glad
        key(b, f, loc=(x, fy(x, bz, 0.004), bz), rot=(0, side * (0.4 * (scared + sad) - 0.4 * angry), tilt(x)))
    talking = openness > 0.12
    key(c["mouth"], f, scale=(1 + 0.25 * openness + 0.25 * glad, 1, 0.3 + 1.1 * openness) if talking else (0.001,) * 3)
    downcast = (scared > 0.4 or sad > 0.4 or angry > 0.5) and not talking
    key(c["smile"], f, scale=(1 + 0.25 * glad,) * 3 if (not talking and not downcast) else (0.001,) * 3)
    key(c["frown"], f, scale=(1, 1, 1) if downcast else (0.001,) * 3)


def shut_eyes(c, f):
    for e in c["eyes"]:
        key(e, f, scale=(1.05, 1, 0.1))


def brows_up(c, f, amount):
    for i, b in enumerate(c["brows"]):
        side = (-1, 1)[i]
        x = side * 0.105
        bz = HZ + 0.115 + 0.06 * amount
        key(b, f, loc=(x, fy(x, bz, 0.004), bz), rot=(0, -side * 0.2 * amount, tilt(x)))


# ---- motion: a livelier stand ----------------------------------------------------------------------------------------------------
_stand_plain = stand


def ease(u):
    return u * u * (3 - 2 * u)


def alive(c, f, x, y, face=0.0, t=0.0, look=0.0, nod=0.0, arms=None, step=0.0, phase=0.0, mood=0.0, sway=1.0, **more):
    """stand() plus the small things that make a person look alive: a weight shift, a counter-turn of the shoulders, a head that lags and
    drifts, arms that swing from the shoulder with a bent elbow. mood: 0 calm .. 1 tense (faster, smaller breaths, a hunch)."""
    drift = sway * math.sin(0.7 * t + phase)
    more.setdefault("lean", 0.0)
    more["lean"] += 0.03 * mood + 0.012 * math.sin(1.6 * t + phase)
    _stand_plain(c, f, x + 0.012 * drift * (1 - step), y, face=face + 0.035 * drift * (1 - step), t=t, look=look + 0.05 * math.sin(0.9 * t + phase + 1.0) * (1 - step),
                 nod=nod + 0.025 * math.sin(1.7 * t + phase), arms=arms, step=step, phase=phase, **more)
    if not arms:
        for sh, el, hand, side in c["arms"]:
            p = 2 * PI * 1.5 * t + phase + (PI if side > 0 else 0)
            key(el, f, rot=(-0.18 - 0.3 * step * max(0.0, math.sin(p)) - 0.05 * mood, 0, 0))
    key(c["chest"], f, rot=(more["lean"] + 0.015 * math.sin(2.3 * t + phase), 0.03 * step * math.sin(2 * PI * 1.5 * t + phase), 0.07 * step * math.sin(2 * PI * 1.5 * t + phase + 1.2)))


def wave_arm(t, start, stop, speed=9.0):
    """A friendly wave of the right arm (side 1): the arm pose to pass as arms={1: ...}."""
    up = ease(min(max((t - start) / 0.3, 0.0), 1.0)) * (1 - ease(min(max((t - (stop - 0.25)) / 0.25, 0.0), 1.0)))
    return mix(REST[1], (-0.2, -2.55 + 0.15 * math.sin(speed * t), -0.6 + 0.5 * math.sin(speed * t + 1.0)), up)


def lights_for_people(key_power=300, rim_power=260):
    """A soft key from the front-left and a rim light behind, so faces read and edges glow."""
    light("AREA", (-2.4, -4.2, 3.2), key_power, (1.0, 0.95, 0.9), size=3.0)
    light("AREA", (2.8, 3.5, 3.6), rim_power, (0.75, 0.85, 1.0), size=2.5)
