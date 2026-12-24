"""Runs inside Blender (loaded after human.py): Roblox-style avatars with the realistic motion rig.

Same joints and animation as human.py (move(), wave_pose(), path_at() keep working) but the bodies are Roblox characters: a rounded
square head with a simple black-eyed face, blocky torso, upper and lower arms and legs with square hands and feet, chunky accessory
hair, clothes that are colours with a few details. They are lit and rendered realistically (soft shadows, bloom, reflections) so it
still looks like Roblox, only at its best. Replaces person() and face_real().
"""

person_realistic, face_realistic = person, face_real


def plastic(name, rgb, rough=0.42, coat=0.25, bump=0.0, scale=300.0):
    return fab(name, rgb, rough=rough, coat=coat, bump=bump, scale=scale, sheen=0.1)


def person(name):
    s = CAST[name]
    kid = s.get("build") == "kid"
    wide = {"teen": 1.0, "man": 1.08, "woman": 0.94, "elder": 1.04, "kid": 0.9}[s.get("build", "man")]
    skin_rgb = s.get("skin", (236, 190, 150))
    skin = plastic("rbskin%d_%d_%d" % skin_rgb, skin_rgb, rough=0.5, coat=0.12)
    shirt_rgb, pants_rgb = s["shirt"], s["pants"]
    shirt = plastic(name + "rs%d" % shirt_rgb[0], shirt_rgb, rough=0.6, coat=0.08, bump=0.12, scale=600.0)
    shirt_d = plastic(name + "rsd%d" % shirt_rgb[0], tone(shirt_rgb, 0.72), rough=0.6, coat=0.08, bump=0.12, scale=600.0)
    pants = plastic(name + "rp%d" % pants_rgb[0], pants_rgb, rough=0.6, coat=0.06, bump=0.12, scale=600.0)
    pants_d = plastic(name + "rpd%d" % pants_rgb[0], tone(pants_rgb, 0.7), rough=0.6, coat=0.06)
    shoe = plastic(name + "rshoe", s.get("shoes", tone(pants_rgb, 0.5)), rough=0.5, coat=0.2)
    sole = plastic("rsole", (236, 234, 228), rough=0.55, coat=0.1)
    white = plastic("rwhite", (244, 244, 240), rough=0.4)
    ink = plastic("rink", (14, 14, 18), rough=0.2, coat=0.8)
    hair_rgb = s["hair"]
    hair = plastic(name + "rhair%d" % hair_rgb[0], hair_rgb, rough=0.45, coat=0.3)
    root = empty()
    root.scale = (s.get("height", 1.0),) * 3
    body = empty((0, 0, H_LEG), root)

    legs = []
    for side in (-1, 1):
        hip = empty((side * 0.1 * wide, 0, 0), body)
        slab((0, 0, -0.2), (0.17 * wide, 0.17, 0.41), pants, hip, 0.03)
        knee = empty((0, 0, -H_THIGH), hip)
        blob((0, 0, 0.0), (0.075 * wide, 0.075, 0.05), pants, knee, segs=12)
        slab((0, 0, -0.2), (0.155 * wide, 0.155, 0.4), pants, knee, 0.03)
        slab((0, 0, -0.355), (0.16 * wide, 0.16, 0.05), pants_d, knee, 0.015)
        ankle = empty((0, 0, -H_SHIN), knee)
        slab((0, -0.045, -0.03), (0.16 * wide, 0.28, 0.07), shoe, ankle, 0.03)
        slab((0, -0.04, -0.066), (0.165 * wide, 0.29, 0.022), sole, ankle, 0.01)
        slab((0, -0.14, -0.035), (0.12 * wide, 0.07, 0.05), white, ankle, 0.02)
        legs.append((hip, knee, ankle, side))

    chest = empty((0, 0, 0), body)
    slab((0, 0, 0.0), (0.37 * wide, 0.2, 0.2), pants, chest, 0.04)                    # the hips
    slab((0, 0, 0.3), (0.4 * wide, 0.205, 0.46), shirt, chest, 0.045, )                 # the torso
    slab((0, 0, 0.115), (0.405 * wide, 0.21, 0.03), shirt_d, chest, 0.012)            # the hem
    neck = empty((0, 0, TORSO_TOP), chest)
    cyl((0, 0, 0.02), 0.045, 0.06, skin, parent=neck)
    long_sleeve = bool(s.get("sleeves"))
    arms = []
    for side in (-1, 1):
        shd = empty((side * (0.26 * wide + 0.005), 0, 0.46), chest)
        blob((0, 0, 0.0), (0.085, 0.085, 0.085), shirt, shd, segs=14)
        slab((0, 0, -0.14), (0.145, 0.145, 0.29), shirt, shd, 0.035)
        el = empty((0, 0, -UPPER), shd)
        blob((0, 0, 0), (0.075, 0.075, 0.075), shirt if long_sleeve else skin, el, segs=12)
        slab((0, 0, -0.13), (0.13, 0.13, 0.26), shirt if long_sleeve else skin, el, 0.03)
        if long_sleeve:
            slab((0, 0, -0.235), (0.135, 0.135, 0.035), shirt_d, el, 0.012)
        hand = empty((0, 0, -FORE), el)
        slab((0, 0, -0.065), (0.115, 0.075, 0.13), skin, hand, 0.03)
        slab((-side * 0.052, -0.03, -0.05), (0.03, 0.04, 0.07), skin, hand, 0.012)           # the thumb
        shd.rotation_mode = "ZXY"
        arms.append((shd, el, hand, side))

    outfit = s.get("outfit")
    fy = -0.103
    if outfit == "hoodie":
        slab((0, 0.085, 0.55), (0.24, 0.13, 0.1), shirt_d, chest, 0.05)
        slab((0, fy - 0.006, 0.17), (0.25, 0.02, 0.12), shirt_d, chest, 0.015)
        for side in (-1, 1):
            slab((side * 0.05, fy - 0.004, 0.4), (0.012, 0.012, 0.15), white, chest, 0.004)
    elif outfit == "jacket":
        slab((0, fy - 0.004, 0.3), (0.016, 0.01, 0.46), plastic(name + "zip", tone(shirt_rgb, 0.45)), chest, 0.004)
        for side in (-1, 1):
            c = slab((side * 0.075, fy - 0.01, 0.52), (0.12, 0.03, 0.08), shirt_d, chest, 0.015)
            c.rotation_euler = (0, side * 0.5, 0)
            slab((side * 0.12, fy - 0.006, 0.16), (0.1, 0.02, 0.09), shirt_d, chest, 0.012)
    elif outfit == "stripe":
        for z in (0.14, 0.22, 0.3, 0.38, 0.46):
            slab((0, 0, z), (0.406 * wide, 0.21, 0.035), white, chest, 0.008)
    elif outfit == "overall":
        slab((0, fy - 0.004, 0.19), (0.26, 0.02, 0.3), pants, chest, 0.015)
        for side in (-1, 1):
            slab((side * 0.1, fy - 0.004, 0.45), (0.04, 0.02, 0.2), pants, chest, 0.01)
    elif outfit == "apron":
        slab((0, fy - 0.004, 0.2), (0.3, 0.02, 0.4), plastic("rapron", (70, 140, 90)), chest, 0.015)
    elif outfit == "vest":
        vest = plastic(name + "rvest", pants_rgb, rough=0.6)
        for side in (-1, 1):
            slab((side * 0.1, fy - 0.004, 0.3), (0.19, 0.02, 0.44), vest, chest, 0.015)
        for z in (0.15, 0.26, 0.37):
            blob((0, fy - 0.014, z), (0.011, 0.006, 0.011), ink, chest, segs=8)
    elif outfit == "suit":
        slab((0, fy - 0.006, 0.38), (0.06, 0.012, 0.3), plastic("rtie", (190, 40, 60)), chest, 0.01)
    elif outfit == "dress":
        slab((0, 0, 0.0), (0.46 * wide, 0.26, 0.3), shirt, chest, 0.06).location = (0, 0, -0.1)
    elif outfit == "scarf":
        ring((0, 0.004, 0.57), 0.085, 0.034, plastic("rscarf", (214, 70, 70), rough=0.8), parent=chest)
        slab((0.06, fy - 0.012, 0.46), (0.07, 0.025, 0.24), plastic("rscarf", (214, 70, 70), rough=0.8), chest, 0.012)
    extra = s.get("extra")
    if extra == "backpack":
        pk = s.get("pack", (60, 110, 190))
        pack = plastic(name + "rpack", pk, rough=0.55, coat=0.1, bump=0.15)
        slab((0, 0.17, 0.32), (0.3, 0.14, 0.38), pack, chest, 0.05)
        slab((0, 0.245, 0.2), (0.22, 0.04, 0.14), plastic(name + "rpackd", tone(pk, 0.75)), chest, 0.02)
        for side in (-1, 1):
            slab((side * 0.12, -0.0, 0.42), (0.05, 0.22, 0.05), pack, chest, 0.015)
            slab((side * 0.12, -0.108, 0.25), (0.045, 0.016, 0.34), pack, chest, 0.012)

    # the head: a rounded square, with the face on its flat front
    head = empty((0, 0, HEAD_Z), neck)
    HW, HD, HH = 0.28, 0.255, 0.28
    slab((0, 0, HH / 2), (HW, HD, HH), skin, head, 0.075).data.update()
    FY = -HD / 2 - 0.001                                                    # the face plane
    eyes, gazes, brows = [], [], []
    for side in (-1, 1):
        e = empty((side * 0.058, FY, 0.145), head)
        gz = empty((0, 0, 0), e)
        blob((0, -0.002, 0), (0.0185, 0.006, 0.027), ink, gz, segs=18)
        blob((0.006 * side * 0 + 0.006, -0.009, 0.011), (0.0062, 0.003, 0.0075), white, gz, segs=8)
        blob((-0.005, -0.008, -0.012), (0.0032, 0.002, 0.0038), white, gz, segs=6)
        eyes.append(e)
        gazes.append(gz)
        b = empty((side * 0.058, FY - 0.001, 0.188), head)
        slab((0, 0, 0), (0.058, 0.012, 0.013), hair, b, 0.005)
        brows.append(b)
        blob((side * 0.088, FY + 0.002, 0.095), (0.026, 0.004, 0.017), plastic("rblush", (240, 140, 130), rough=0.9, coat=0), head, segs=10)
    smile = empty((0, FY, 0.07), head)
    pts = []
    for i in range(9):
        u = i / 4 - 1
        pts.append((0.058 * u, -0.003, 0.018 - 0.03 * (1 - u * u)))
    lock(pts, 0.0075, ink, smile)
    frown = empty((0, FY, 0.07), head)
    pts = []
    for i in range(9):
        u = i / 4 - 1
        pts.append((0.044 * u, -0.003, -0.008 + 0.026 * (1 - u * u)))
    lock(pts, 0.0072, ink, frown)
    frown.scale = (0.001,) * 3
    mouth = empty((0, FY - 0.001, 0.07), head)
    blob((0, 0, 0), (0.044, 0.006, 0.03), plastic("rmouth", (70, 12, 20), rough=0.6, coat=0.1), mouth, segs=18)
    blob((0, -0.005, 0.021), (0.036, 0.003, 0.009), white, mouth, segs=10)
    blob((0, -0.004, -0.017), (0.026, 0.003, 0.011), plastic("rtongue", (226, 96, 108), rough=0.6, coat=0.1), mouth, segs=10)
    for side in (-1, 1):
        blob((side * (HW / 2 + 0.003), 0.0, 0.14), (0.01, 0.03, 0.05), skin, head, segs=10)           # ears
    hairdo_blocky(s, hair, head, HW, HD, HH)
    if extra == "glasses":
        frame = plastic("rglassframe", (24, 22, 28), rough=0.3, coat=0.3)
        for side in (-1, 1):
            ring((side * 0.058, FY - 0.012, 0.145), 0.036, 0.0035, frame, rot=(PI / 2, 0, 0), parent=head)
        slab((0, FY - 0.012, 0.15), (0.03, 0.006, 0.006), frame, head, 0.002)
    if extra == "headphones":
        pad = plastic("rpad", (34, 34, 42), rough=0.45)
        for side in (-1, 1):
            slab((side * (HW / 2 + 0.02), 0.0, 0.14), (0.05, 0.1, 0.12), pad, head, 0.02)
        ring((0, 0.0, 0.14), 0.128, 0.008, pad, rot=(PI / 2, 0, 0), parent=head)

    return {"root": root, "body": body, "chest": chest, "neck": neck, "head": head, "legs": legs, "arms": arms, "eyes": eyes, "gaze": gazes,
            "brows": brows, "smile": smile, "frown": frown, "mouth": mouth, "name": name, "fingers": [],
            "blink": [rnd.uniform(0.4, 2.0) + k * rnd.uniform(2.2, 3.4) for k in range(8)], "height": s.get("height", 1.0), "blocky": True}


def hairdo_blocky(s, hair, head, HW, HD, HH):
    """Roblox-style accessory hair: a few chunky rounded blocks."""
    style = s["style"]
    rr = random.Random(hash(s["shirt"]) & 0xffff)
    top = HH
    if style == "bald":
        for side in (-1, 1):
            slab((side * (HW / 2 + 0.004), 0.04, 0.15), (0.02, 0.07, 0.08), hair, head, 0.008)
        return
    if style == "beanie":
        cap = plastic("rbeanie%d" % s["cap"][0], s.get("cap", (210, 90, 60)), rough=0.85, coat=0.0, bump=0.4, scale=200.0)
        slab((0, 0.0, top - 0.02), (HW + 0.03, HD + 0.03, 0.12), cap, head, 0.05)
        slab((0, 0.0, top - 0.075), (HW + 0.04, HD + 0.04, 0.035), plastic("rbeaniebrim", tone(s.get("cap", (210, 90, 60)), 0.8), rough=0.85, coat=0.0), head, 0.015)
        blob((0, 0, top + 0.055), (0.03, 0.03, 0.03), cap, head, segs=10)
        return
    slab((0, 0.012, top - 0.025), (HW + 0.02, HD + 0.025, 0.085), hair, head, 0.04)                    # the cap of hair
    for side in (-1, 1):
        slab((side * (HW / 2 + 0.005), 0.025, top - 0.11), (0.03, HD - 0.07, 0.17), hair, head, 0.012)  # the sides
    slab((0, HD / 2 - 0.005, top - 0.09), (HW + 0.02, 0.05, 0.2), hair, head, 0.02)                    # the back
    if style in ("crop", "spiky", "side"):
        for k in range(4 if style != "spiky" else 6):
            x = (k - 1.5) * 0.058 if style != "spiky" else (k - 2.5) * 0.045
            h = 0.045 if style != "spiky" else 0.08 + 0.015 * (k % 2)
            slab((x, -HD / 2 + 0.01, top - 0.03 if style != "spiky" else top + 0.02), (0.06, 0.05, h if style == "spiky" else 0.06), hair, head, 0.02)
        if style != "spiky":
            slab((0.02, -HD / 2 - 0.003, top - 0.045), (HW - 0.04, 0.03, 0.035), hair, head, 0.015)
            slab((0.07, -HD / 2 - 0.003, top - 0.07), (0.08, 0.03, 0.025), hair, head, 0.012)
    elif style == "curly":
        for _ in range(40):
            a, b = rr.uniform(0, 2 * PI), rr.uniform(0.0, 1.0)
            blob((0.12 * math.cos(a) * (1 - 0.4 * b), 0.115 * math.sin(a) * (1 - 0.4 * b), top - 0.04 + 0.09 * b), (rr.uniform(0.028, 0.04),) * 3, hair, head, segs=8)
    elif style in ("long", "bob", "bun"):
        drop = {"long": 0.3, "bob": 0.12, "bun": 0.0}[style]
        if style != "bun":
            slab((0, 0.06, top - 0.09 - drop / 2), (HW + 0.03, 0.09, 0.2 + drop), hair, head, 0.03)
            for side in (-1, 1):
                slab((side * (HW / 2 + 0.015), -0.01, top - 0.12 - drop / 2), (0.04, 0.13, 0.17 + drop), hair, head, 0.015)
        else:
            blob((0, 0.09, top + 0.03), (0.07, 0.07, 0.06), hair, head, segs=14)
            ring((0, 0.09, top - 0.01), 0.06, 0.012, plastic("rbunband", (200, 70, 90)), parent=head)
        slab((0.0, -HD / 2 - 0.004, top - 0.05), (HW - 0.01, 0.025, 0.05), hair, head, 0.012)
        slab((-0.07, -HD / 2 - 0.004, top - 0.09), (0.08, 0.025, 0.05), hair, head, 0.012)


def face_real(c, f, t, openness=0.0, wide=0.0, scared=0.0, gaze=0.0, glad=0.0, angry=0.0, sad=0.0, lids=0.0, gazey=0.0, smirk=0.0):
    """One frame of a Roblox face: big black eyes that blink, brows, a smile or frown, a talking mouth."""
    blink = any(0 <= t - b < 0.14 for b in c["blink"])
    shut = 1.0 if blink else 0.0
    for e in c["eyes"]:
        z = max(0.08, (1 + 0.28 * wide + 0.06 * scared - 0.5 * glad - 0.35 * lids - 0.15 * angry) * (1 - 0.92 * shut))
        key(e, f, scale=(1 + 0.12 * wide, 1, z))
    for g in c["gaze"]:
        key(g, f, loc=(0.008 * gaze, 0, 0.006 * gazey))
    FY = -0.1185
    for i, b in enumerate(c["brows"]):
        side = (-1, 1)[i]
        bz = 0.188 + 0.018 * wide + 0.004 * openness + 0.012 * (scared + sad) - 0.016 * angry - 0.006 * lids + 0.004 * glad
        key(b, f, loc=(side * 0.058, FY, bz), rot=(0, side * (0.45 * (scared + sad) - 0.5 * angry), 0))
    talking = openness > 0.1
    key(c["mouth"], f, scale=(1 + 0.2 * openness + 0.25 * glad, 1, 0.25 + 1.0 * openness) if talking else (0.001,) * 3)
    down = (scared > 0.4 or sad > 0.4 or angry > 0.5) and not talking
    key(c["smile"], f, scale=(1 + 0.3 * glad + 0.1 * smirk,) * 3 if (not talking and not down) else (0.001,) * 3)
    key(c["frown"], f, scale=(1, 1, 1) if down else (0.001,) * 3)
