"""Runs inside Blender (loaded after world.py): the night hall and the little tools the later parts share - a glowing-eyed toy, the front door,
the red light under it, a rattling hinge and the copy breaking into blocks."""
PURPLE = (200, 160, 255)
NIGHT = (14, 20, 52)


def face_to(x0, y0, x1, y1):
    """The turn that makes a toy at (x0, y0) look at (x1, y1) (a toy with face=0 looks towards the camera, along -y)."""
    return math.atan2(x1 - x0, -(y1 - y0))


def eye_glow(c, f, amount):
    """Eyes that can go from dark to glowing red, frame by frame (this toy only)."""
    if "_glow" not in c:
        m = mat("eyeglow%d" % id(c), (18, 14, 16), rough=0.12, coat=1.0)
        p = m.node_tree.nodes.get("Principled BSDF")
        p.inputs["Emission Color"].default_value = (*lin((255, 0, 0)), 1.0)
        for e in c["eyes"]:
            for o in bpy.data.objects:
                if o.parent == e:
                    o.data.materials[0] = m
        c["_glow"] = p.inputs["Emission Strength"]
    c["_glow"].default_value = 6.0 * amount
    c["_glow"].keyframe_insert("default_value", frame=f)


def hall(sky_colour=NIGHT, warm=1.0, opened=-1.9):
    """Downstairs at night, the front door in the back wall (returns its hinge). warm dims the lamps."""
    sky(sky_colour, 0.7)
    box((0, 4, -0.15), (30, 20, 0.3), mat("hallfloor", (150, 100, 66), rough=0.65), 0)
    wall = mat("hallwall", (196, 140, 112), rough=0.9, coat=0)
    box((-2.85, 2.2, 3.6), (3.4, 0.2, 7.2), wall, 0)
    box((2.2, 2.2, 3.6), (3.9, 0.2, 7.2), wall, 0)
    box((-0.45, 2.2, 5.15), (1.5, 0.2, 4.2), wall, 0)
    trim = mat("halltrim", (240, 234, 224), rough=0.55)
    for x in (-1.2, 0.3):
        box((x, 2.08, 1.52), (0.12, 0.08, 3.05), trim, 0.02)
    box((-0.45, 2.08, 3.1), (1.62, 0.08, 0.12), trim, 0.02)
    hinge = empty((-1.15, 2.05, 0))
    box((0.7, 0, 1.5), (1.4, 0.09, 3.0), mat("frontdoor", (160, 60, 56), rough=0.55), 0.03, hinge)
    sphere((1.22, -0.08, 1.4), (0.07,) * 3, mat("brass", (240, 190, 60), rough=0.2), hinge)
    hinge.rotation_euler = (0, 0, opened)
    sphere((0.0, 7.0, 3.4), (0.3, 0.05, 0.3), mat("moon", (255, 246, 216), emit=4.0))
    box((1.35, 2.07, 2.45), (0.8, 0.05, 0.65), trim, 0.02)
    box((1.35, 2.03, 2.45), (0.68, 0.02, 0.53), mat("photo", (120, 170, 220), rough=0.5), 0.01)
    light("AREA", (2.0, -3.5, 3.4), 120 * warm, (1.0, 0.78, 0.55))
    light("AREA", (-2.2, -2.0, 3.0), 40 * warm + 12, (0.7, 0.75, 1.0))
    light("POINT", (1.2, 0.6, 3.2), 55 * warm, (1.0, 0.72, 0.4), shadow_soft_size=0.4)
    return hinge


def under_front():
    """The red light seen under the front door, with its glow on the floor."""
    strip = box((-0.45, 2.0, 0.05), (1.35, 0.05, 0.07), mat("under", (255, 30, 30), emit=7.0), 0.01)
    glow = light("POINT", (-0.45, 1.5, 0.25), 20, (1.0, 0.08, 0.08), shadow_soft_size=0.25)
    return strip, glow


def red_under(under, f, amount):
    strip, glow = under
    key(strip, f, scale=(1, 1, 1) if amount > 0.05 else (0.001,) * 3)
    glow.data.energy = 45 * amount
    glow.data.keyframe_insert("energy", frame=f)


def rattle(hinge, f, t, hits, base=0.0):
    shake = sum(math.sin(PI * ramp(t, h, h + 0.16)) for h in hits)
    key(hinge, f, rot=(0, 0, base + 0.05 * shake))


def burst(origin, start, frames, n=18, power=2.6):
    """The copy breaking into blocks: they fly out, fall and shrink away."""
    shades = ((232, 120, 150), (255, 206, 168), (70, 40, 28), (80, 70, 118), (255, 60, 60))
    for i in range(n):
        shade = shades[i % len(shades)]
        o = box(origin, (0.17, 0.17, 0.17), mat("chunk%d" % (i % len(shades)), shade, emit=1.2 if shade[0] == 255 and shade[1] == 60 else 0.0), 0.02)
        a, b = i * 2.399, math.sin(i * 12.9898) * 0.5 + 0.5
        vx, vy, vz = math.cos(a) * power * (0.5 + b), -0.7 * (0.3 + b) + 0.5 * math.sin(a), 1.5 + 2.2 * b
        spin = 4 + 6 * b
        for f in range(1, frames + 1):
            u = f / FPS - start
            if u < 0:
                key(o, f, loc=origin, scale=(0.001,) * 3)
                continue
            key(o, f, loc=(origin[0] + vx * u, origin[1] + vy * u, max(origin[2] + vz * u - 4.4 * u * u, 0.1)),
                rot=(spin * u, spin * 0.7 * u, spin * 0.4 * u), scale=(max(1.0 - ramp(u, 1.0, 1.9), 0.001),) * 3)


# ---- Jay, his phone and the camera (parts 5 and on) ---------------------------------------------------------------------
BLUE = (90, 180, 255)
JAY_AT = (0.55, -0.4)


def jay_holds(jay, f, t, x=JAY_AT[0], y=JAY_AT[1], face=-1.1, **extra):
    """Jay in the hall with the phone in his hand."""
    stand(jay, f, x, y, face=face, t=t, arms=HOLD, **extra)


def jay_with_phone():
    jay = toy("JAY")
    phone_in_hand(jay)
    return jay


def phone_colour(f, evil):
    """The phone screen: its own blue light, or red once the copy is looking out of it."""
    p = bpy.data.materials["glow"].node_tree.nodes.get("Principled BSDF")
    colour = mix((150, 205, 255), (255, 20, 20), evil)
    p.inputs["Emission Color"].default_value = (*lin(tuple(int(v) for v in colour)), 1.0)
    p.inputs["Emission Color"].keyframe_insert("default_value", frame=f)


def camera_move(cam, f, t, frames, start, stop, look_from, look_to):
    u = ramp(t, 0.0, frames / FPS)
    aim(cam, f, mix(start, stop, u), mix(look_from, look_to, u))


def view(focal=38):
    cam = lens(3.8)
    cam.data.lens = focal
    return cam


def big_phone():
    """The phone seen close: a cracked dark screen with two red eyes looking out of it."""
    g = empty((-0.5, -0.7, 2.75))
    box((0, 0.02, 0), (1.04, 0.08, 1.56), mat("bigrim", (60, 66, 88), rough=0.3), 0.07, g)
    box((0, -0.01, 0), (0.92, 0.08, 1.42), mat("bigscreen", (22, 4, 8), rough=0.25), 0.04, g)
    crack = mat("crack", (230, 235, 255), emit=1.4)
    for x, z, length, turn in ((0.12, 0.3, 0.75, 0.7), (-0.1, 0.12, 0.6, -0.9), (0.2, -0.2, 0.7, -0.35), (-0.18, -0.35, 0.55, 0.5),
                               (0.02, 0.5, 0.4, -0.2)):
        box((x, -0.058, z), (0.014, 0.01, length), crack, 0, g).rotation_euler = (0, turn, 0)
    ember = mat("bigeye", (235, 0, 0), emit=0.9)
    eyes = [sphere((x, -0.07, 0.08), (0.16, 0.03, 0.1), ember, g) for x in (-0.22, 0.22)]
    return g, eyes
