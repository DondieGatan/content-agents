"""Runs inside Blender: jointed toy characters that really move (walk, sit, look, point, jump). Test of two Huss shots.
blender -b --factory-startup --python toy_scene.py -- job.json   (job: shot, frames, envelope, out_dir, only_frames)"""
import json
import math
import os
import random
import sys

import bpy
from mathutils import Vector

JOB = json.load(open(sys.argv[sys.argv.index("--") + 1], encoding="utf-8"))
FPS = 30
rnd = random.Random(7)
PI = math.pi


def lin(c):
    """sRGB 0..255 to Blender's linear colour."""
    return tuple(((v / 255) / 12.92) if v / 255 <= 0.04045 else (((v / 255) + 0.055) / 1.055) ** 2.4 for v in c)


MATS = {}


def mat(name, rgb, rough=0.42, emit=0.0, alpha=1.0, coat=0.15):
    if name in MATS:
        return MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes.get("Principled BSDF")
    col = (*lin(rgb), 1.0)
    p.inputs["Base Color"].default_value = col
    p.inputs["Roughness"].default_value = rough
    p.inputs["Coat Weight"].default_value = coat
    if emit:
        p.inputs["Emission Color"].default_value = col
        p.inputs["Emission Strength"].default_value = emit
    if alpha < 1:
        p.inputs["Alpha"].default_value = alpha
        m.surface_render_method = "BLENDED"
    MATS[name] = m
    return m


def link(o, material, parent):
    o.data.materials.append(material)
    if parent:
        o.parent = parent
    return o


def empty(loc=(0, 0, 0), parent=None):
    o = bpy.data.objects.new("e", None)
    bpy.context.collection.objects.link(o)
    o.location = loc
    if parent:
        o.parent = parent
    return o


def box(loc, size, material, bevel=0.03, parent=None, segs=4):
    bpy.ops.mesh.primitive_cube_add(location=loc)
    o = bpy.context.active_object
    o.scale = (size[0] / 2, size[1] / 2, size[2] / 2)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel:
        b = o.modifiers.new("b", "BEVEL")
        b.width, b.segments = bevel, segs
    for p in o.data.polygons:
        p.use_smooth = True
    return link(o, material, parent)


def sphere(loc, scale, material, parent=None, segs=20):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segs, ring_count=max(8, segs // 2), location=loc)
    o = bpy.context.active_object
    o.scale = scale
    for p in o.data.polygons:
        p.use_smooth = True
    return link(o, material, parent)


def cone(loc, r1, r2, depth, material, rot=(0, 0, 0), parent=None, verts=24, smooth=True):
    bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r1, radius2=r2, depth=depth, location=loc, rotation=rot)
    o = bpy.context.active_object
    for p in o.data.polygons:
        p.use_smooth = smooth and len(p.vertices) == 4
    return link(o, material, parent)


def cyl(loc, r, depth, material, rot=(0, 0, 0), parent=None, verts=20):
    return cone(loc, r, r, depth, material, rot, parent, verts)


CAST = {
    "BLOCKY": dict(shirt=(214, 40, 40), pants=(34, 44, 84), hair=(30, 24, 22), style="cap"),
    "PIXEL": dict(shirt=(246, 160, 190), pants=(140, 86, 178), hair=(104, 62, 38), style="long"),
    "NUGGET": dict(shirt=(80, 168, 54), pants=(112, 72, 44), hair=(240, 124, 24), style="spiky"),
    "GLITCH": dict(shirt=(130, 80, 190), pants=(22, 22, 26), hair=(20, 18, 20), style="shades"),
}


def toy(name):
    """A jointed toy: hips and knees, shoulders and elbows, a neck, eyes that blink, a mouth that talks. Faces -y."""
    s = CAST[name]
    skin = mat("skin", (255, 206, 168), rough=0.5)
    shirt, pants = mat(name + "s", s["shirt"]), mat(name + "p", s["pants"])
    hair, ink = mat(name + "h", s["hair"], rough=0.35), mat("ink", (18, 14, 16), rough=0.12, coat=1.0)
    root = empty()
    body = empty((0, 0, 0.62), root)                                         # the hips: everything bobs here
    legs, arms = [], []
    for side in (-1, 1):
        hip = empty((side * 0.125, 0, 0), body)
        box((0, 0, -0.14), (0.2, 0.22, 0.32), pants, 0.06, hip)
        knee = empty((0, 0, -0.28), hip)
        box((0, 0, -0.12), (0.19, 0.21, 0.28), pants, 0.05, knee)
        box((0, -0.04, -0.29), (0.22, 0.31, 0.13), mat(name + "shoe", tuple(int(v * 0.6) for v in s["pants"])), 0.06, knee)
        legs.append((hip, knee, side))
    chest = empty((0, 0, 0), body)
    box((0, 0, 0.27), (0.52, 0.31, 0.52), shirt, 0.11, chest)
    for side in (-1, 1):
        sh = empty((side * 0.31, 0, 0.45), chest)
        sphere((0, 0, 0), (0.095, 0.095, 0.095), shirt, sh)
        box((side * 0.02, 0, -0.11), (0.14, 0.15, 0.24), shirt, 0.06, sh)
        el = empty((side * 0.03, 0, -0.22), sh)
        box((0, 0, -0.09), (0.115, 0.12, 0.22), skin, 0.05, el)
        hand = empty((0, 0, -0.23), el)
        sphere((0, 0, 0), (0.085, 0.08, 0.09), skin, hand)
        arms.append((sh, el, hand, side))
    neck = empty((0, 0, 0.55), chest)
    cyl((0, 0, 0.02), 0.09, 0.1, skin, parent=neck)
    hz = 0.37
    box((0, 0, hz), (0.66, 0.56, 0.6), skin, 0.2, neck, segs=8)
    for side in (-1, 1):
        sphere((side * 0.335, 0.02, hz - 0.03), (0.05, 0.06, 0.08), skin, neck)
    face = -0.282
    eyes, brows = [], []
    for side in (-1, 1):
        e = empty((side * 0.14, face + 0.01, hz - 0.01), neck)
        sphere((0, 0, 0), (0.07, 0.03, 0.085), ink, e)
        sphere((0.022, -0.028, 0.03), (0.021, 0.008, 0.023), mat("shine", (255, 255, 255), emit=2.5), e, 10)
        eyes.append(e)
        brows.append(box((side * 0.14, face - 0.004, hz + 0.13), (0.12, 0.02, 0.025), hair, 0.01, neck))
        sphere((side * 0.22, face + 0.02, hz - 0.11), (0.05, 0.012, 0.032), mat("cheek", (255, 140, 140), rough=0.7), neck, 12)
    sphere((0, face - 0.005, hz - 0.08), (0.035, 0.03, 0.03), skin, neck, 12)
    smile = empty((0, face - 0.006, hz - 0.15), neck)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.07, minor_radius=0.011, major_segments=32, minor_segments=8, rotation=(PI / 2, 0, 0))
    t = bpy.context.active_object
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    for v in t.data.vertices:
        if v.co.z > -0.025:
            v.co.z = -0.025
            v.co.x *= 0.92
    t.location = (0, 0, 0.045)
    link(t, mat("lip", (150, 52, 52)), smile)
    mouth = empty((0, face - 0.002, hz - 0.17), neck)
    sphere((0, 0, 0), (0.07, 0.02, 0.055), mat("mouth", (90, 14, 24)), mouth, 16)
    sphere((0, -0.012, -0.025), (0.042, 0.012, 0.022), mat("tongue", (240, 100, 110)), mouth, 12)
    style = s["style"]
    if style in ("cap", "spiky"):
        box((0, 0.21, hz + 0.01), (0.69, 0.18, 0.44), hair, 0.085, neck, segs=6)
    if style == "cap":
        red = mat("cap", (214, 36, 36))
        box((0, 0.05, hz + 0.2), (0.7, 0.54, 0.2), hair, 0.09, neck)
        sphere((0, 0.01, hz + 0.25), (0.37, 0.32, 0.24), red, neck, 32)
        sphere((0, -0.31, hz + 0.255), (0.23, 0.17, 0.028), red, neck, 24)
        sphere((0, 0.01, hz + 0.49), (0.04, 0.04, 0.025), red, neck, 10)
    elif style == "long":
        sphere((0, 0.06, hz + 0.2), (0.39, 0.34, 0.24), hair, neck, 32)
        box((0, 0.23, hz - 0.16), (0.7, 0.24, 0.8), hair, 0.12, neck, segs=8)
        for side in (-1, 1):
            sphere((side * 0.34, 0.04, hz - 0.1), (0.085, 0.2, 0.42), hair, neck, 24)
        fringe = sphere((0.08, -0.24, hz + 0.24), (0.27, 0.07, 0.085), hair, neck, 24)
        fringe.rotation_euler = (0, 0.2, 0)
    elif style == "spiky":
        box((0, 0.05, hz + 0.23), (0.7, 0.55, 0.19), hair, 0.085, neck)
        for i in range(28):
            x, y = rnd.uniform(-0.27, 0.27), rnd.uniform(-0.2, 0.22)
            cone((x, y, hz + 0.38), 0.09, 0.0, rnd.uniform(0.2, 0.3), hair, rot=(-y * 1.3 - 0.15, x * 1.6, 0), parent=neck, verts=8, smooth=False)
    else:
        box((0, 0.035, hz + 0.25), (0.7, 0.58, 0.2), hair, 0.095, neck, segs=8)
        box((0, 0.2, hz + 0.05), (0.7, 0.2, 0.4), hair, 0.08, neck)
        glass = mat("shades", (8, 8, 12), rough=0.05, coat=1.0)
        for side in (-1, 1):
            box((side * 0.145, face - 0.035, hz + 0.005), (0.23, 0.035, 0.15), glass, 0.05, neck)
            box((side * 0.31, face + 0.12, hz + 0.045), (0.025, 0.28, 0.03), glass, 0.008, neck)
        box((0, face - 0.04, hz + 0.045), (0.1, 0.02, 0.025), glass, 0.008, neck)
    return {"root": root, "body": body, "chest": chest, "neck": neck, "legs": legs, "arms": arms, "eyes": eyes, "brows": brows,
            "smile": smile, "mouth": mouth, "blink": [rnd.uniform(0.4, 2.0) + k * rnd.uniform(2.2, 3.4) for k in range(5)]}


def key(o, frame, loc=None, rot=None, scale=None):
    if loc is not None:
        o.location = loc
        o.keyframe_insert("location", frame=frame)
    if rot is not None:
        o.rotation_euler = rot
        o.keyframe_insert("rotation_euler", frame=frame)
    if scale is not None:
        o.scale = scale
        o.keyframe_insert("scale", frame=frame)


def ramp(t, a, b):
    u = min(max((t - a) / (b - a), 0.0), 1.0)
    return u * u * (3 - 2 * u)


def face_anim(c, f, t, openness=0.0, wide=0.0, scared=0.0):
    blink = any(0 <= t - b < 0.13 for b in c["blink"])
    for e in c["eyes"]:
        key(e, f, scale=(1 + 0.25 * wide, 1, 0.12 if blink else 1 + 0.3 * wide))
    for i, b in enumerate(c["brows"]):
        side = (-1, 1)[i]
        key(b, f, loc=(side * 0.14, -0.286, 0.5 + 0.045 * wide + 0.012 * openness), rot=(0, side * 0.3 * scared, 0))
    talking = openness > 0.12
    key(c["mouth"], f, scale=(1 + 0.2 * openness, 1, 0.3 + 1.1 * openness) if talking else (0.001,) * 3)
    key(c["smile"], f, scale=(0.001,) * 3 if talking else (1, 1, 1))


# ---- the place: a toy playground at night -----------------------------------------------------------------------------------
def playground():
    sc = bpy.context.scene
    world = bpy.data.worlds.new("w")
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (*lin((24, 36, 80)), 1)
    bg.inputs["Strength"].default_value = 0.9
    box((0, 8, -0.15), (60, 60, 0.3), mat("grass", (34, 84, 58), rough=0.85, coat=0), 0)
    for i in range(500):
        sphere((rnd.uniform(-8, 8), rnd.uniform(-6, 14), 0.0), (0.05, 0.05, 0.03), mat("tuft", (46, 112, 70), rough=0.9), segs=6)
    for x, y in ((-3.2, 4.5), (3.3, 5.5), (-4.6, 8.5), (4.4, 9.5), (-1.7, 11), (2.0, 12.5), (-3.6, 0.5), (3.7, -0.5), (-3.9, -4), (3.6, -4.5)):
        cyl((x, y, 0.7), 0.17, 1.4, mat("trunk", (92, 58, 36), rough=0.8))
        for dx, dz, r in ((0, 1.9, 0.9), (-0.5, 1.55, 0.6), (0.55, 1.6, 0.6), (0.05, 2.55, 0.6)):
            sphere((x + dx, y, dz), (r, r, r * 0.9), mat("leaves", (30, 88, 62), rough=0.75, coat=0))
    red, blue, yellow = mat("pred", (204, 62, 52)), mat("pblue", (50, 104, 190)), mat("pyellow", (232, 180, 40))
    for x in (-1.75, -0.75):                                                    # a slide tower
        for y in (7.0, 8.0):
            cyl((x, y, 0.9), 0.07, 1.8, blue)
    box((-1.25, 7.5, 1.55), (1.2, 1.2, 0.14), yellow)
    cone((-1.25, 7.5, 2.55), 0.95, 0.0, 0.75, red, verts=4, smooth=False)
    s = box((-0.2, 7.2, 0.8), (1.9, 0.55, 0.09), red)
    s.rotation_euler = (0, 0.72, 0)
    for x in (0.9, 2.7):                                                        # a swing frame
        cyl((x, 7.8, 0.9), 0.07, 1.85, yellow)
    cyl((1.8, 7.8, 1.82), 0.06, 1.9, yellow, rot=(0, PI / 2, 0))
    for x in (1.4, 2.2):
        cyl((x - 0.12, 7.8, 1.25), 0.012, 1.1, blue)
        cyl((x + 0.12, 7.8, 1.25), 0.012, 1.1, blue)
        box((x, 7.8, 0.68), (0.34, 0.18, 0.06), red)
    sphere((2.7, 17, 7.6), (0.75, 0.2, 0.75), mat("moon", (255, 246, 216), emit=4.0))
    for i in range(140):
        sphere((rnd.uniform(-12, 12), rnd.uniform(15, 22), rnd.uniform(3, 15)), (0.028,) * 3, mat("star", (255, 255, 255), emit=5.0), segs=6)


def light(kind, loc, energy, color, size=3.0, target=(0, 0, 0.8), **extra):
    d = bpy.data.lights.new("l", kind)
    d.energy, d.color = energy, color
    if kind == "AREA":
        d.size = size
    for k, v in extra.items():
        setattr(d, k, v)
    o = bpy.data.objects.new("l", d)
    bpy.context.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return o


def camera():
    d = bpy.data.cameras.new("c")
    d.lens = 52
    d.dof.use_dof = True
    d.dof.aperture_fstop = 1.8
    o = bpy.data.objects.new("c", d)
    bpy.context.collection.objects.link(o)
    bpy.context.scene.camera = o
    return o


def aim(cam, f, loc, target):
    key(cam, f, loc=loc, rot=(Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler())
    cam.data.dof.focus_distance = (Vector(target) - Vector(loc)).length
    cam.data.dof.keyframe_insert("focus_distance", frame=f)


def huss_word(loc, start, frames, size, colour):
    cu = bpy.data.curves.new("t", "FONT")
    cu.body, cu.size, cu.align_x, cu.align_y, cu.extrude = "HUSS", size, "CENTER", "CENTER", 0.04
    font = r"C:\Windows\Fonts\ariblk.ttf"
    if os.path.exists(font):
        cu.font = bpy.data.fonts.load(font, check_existing=True)
    o = bpy.data.objects.new("t", cu)
    bpy.context.collection.objects.link(o)
    cu.materials.append(mat("huss%d" % colour[0], colour, emit=1.4))
    for f in range(1, frames + 1):
        t = f / FPS
        u = ramp(t, start, start + 0.35)
        pop = u * (1 + 0.35 * math.sin(PI * u))
        key(o, f, loc=(loc[0] + 0.07 * math.sin(7 * t + start), loc[1], loc[2] + 0.04 * math.sin(2.5 * t + start)),
            rot=(PI / 2, 0.12 * math.sin(3 * t + start), 0), scale=(max(pop, 0.001),) * 3)


# ---- shot 1: round the campfire, then they hear it ----------------------------------------------------------------------------
def campfire(frames, env):
    playground()
    fx, fy = 0.0, -0.2
    for a in range(10):
        ang = a * 2 * PI / 10
        sphere((fx + 0.4 * math.cos(ang), fy + 0.4 * math.sin(ang), 0.07), (0.12, 0.12, 0.09), mat("stone", (110, 112, 122), rough=0.8), segs=10)
    for a in range(4):
        ang = a * PI / 4
        cyl((fx, fy, 0.13), 0.065, 0.66, mat("log", (110, 66, 36), rough=0.8), rot=(PI / 2 - 0.12, 0, ang))
    flames = []
    for i, (r, h, col, e) in enumerate(((0.2, 0.62, (255, 64, 0), 1.0), (0.14, 0.52, (255, 130, 0), 1.5), (0.08, 0.36, (255, 214, 60), 2.6))):
        for k in range(3):
            holder = empty((fx + (k - 1) * 0.12 * (1 - i * 0.3), fy - i * 0.06, 0.14))
            cone((0, 0, h / 2), r * (1 if k == 1 else 0.7), 0.0, h, mat("flame%d" % i, col, emit=e, alpha=0.85), parent=holder, verts=12)
            flames.append((holder, rnd.uniform(0, 6), 1.0 if k == 1 else 0.7))
    glow = light("POINT", (fx, fy - 0.1, 0.65), 90, (1.0, 0.52, 0.18), shadow_soft_size=0.35)
    sparks = [(sphere((fx, fy, 0.5), (0.012,) * 3, mat("spark", (255, 170, 60), emit=9.0), segs=6), rnd.uniform(0, 1.4), rnd.uniform(-0.3, 0.3))
              for _ in range(22)]
    light("AREA", (-3.0, -4.0, 4.0), 110, (0.55, 0.68, 1.0))
    light("AREA", (2.5, 3.0, 3.5), 260, (0.5, 0.65, 1.0))
    # (name, x, y, facing: rotation about z, positive turns towards +x)
    seats = [("PIXEL", -1.12, -0.05, 0.62), ("BLOCKY", -0.5, 0.78, 0.2), ("NUGGET", 0.5, 0.78, -0.2), ("GLITCH", 1.12, -0.05, -0.62)]
    cast = []
    for name, x, y, face in seats:
        c = toy(name)
        seat = box((x, y + 0.05, 0.15), (0.66, 0.34, 0.3), mat("seat", (128, 80, 46), rough=0.8), 0.13)
        seat.rotation_euler = (0, 0, face)
        cast.append((name, c, x, y, face))
    heard = 1.7                                                              # "Then we heard it."
    scream = 4.3
    cam = camera()
    for f in range(1, frames + 1):
        t = f / FPS
        flick = 1 + 0.18 * math.sin(23 * t) + 0.12 * math.sin(41 * t + 2)
        glow.data.energy = 90 * flick
        glow.data.keyframe_insert("energy", frame=f)
        for holder, ph, w in flames:
            key(holder, f, scale=(1 + 0.12 * math.sin(17 * t + ph), 1, w * (1 + 0.22 * math.sin(13 * t + ph * 2) + 0.1 * math.sin(31 * t + ph))),
                rot=(0, 0.14 * math.sin(9 * t + ph), 0))
        for s, ph, dx in sparks:
            u = ((t + ph) % 1.4) / 1.4
            key(s, f, loc=(fx + dx * u + 0.06 * math.sin(9 * t + ph * 5), fy, 0.45 + 1.3 * u), scale=(0.012 * (1 - u) + 0.001,) * 3)
        for i, (name, c, x, y, face) in enumerate(cast):
            alert = ramp(t, heard + 0.12 * i, heard + 0.45 + 0.12 * i)
            fear = ramp(t, scream, scream + 0.25)
            jolt = math.sin(PI * ramp(t, scream, scream + 0.55))
            breathe = math.sin(2.3 * t + i * 1.7)
            idle_turn = 0.28 * math.sin(1.4 * t + i * 2.1) * (1 - alert)
            hop = 0.34 * jolt if name in ("PIXEL", "GLITCH") else 0.07 * jolt
            shake = (0.018 * math.sin(48 * t + i) if t > scream + 0.5 else 0.0)
            key(c["root"], f, loc=(x + shake, y, 0.0), rot=(0, 0, face * (1 - 0.45 * fear)))
            key(c["body"], f, loc=(0, 0, 0.44 + 0.008 * breathe + hop))
            key(c["chest"], f, rot=(0.1 - 0.22 * fear + 0.015 * breathe, 0, 0))
            # heads: chatting, then all turn to the dark on the left, then the screamer looks straight at us
            look = idle_turn + (-0.85 - face * 0.5) * alert * (1 - fear)
            key(c["neck"], f, rot=(-0.12 * fear + 0.04 * breathe * (1 - alert), 0.05 * math.sin(1.1 * t + i), look))
            for hip, knee, side in c["legs"]:
                kick = 0.5 * jolt if hop > 0.1 else 0.0
                key(hip, f, rot=(-1.52 + 0.04 * math.sin(2 * t + side + i) - kick, 0, side * 0.04))
                key(knee, f, rot=(1.42 + 0.14 * math.sin(2.6 * t + side * 2 + i) * (1 - alert) - kick, 0, 0))
            for sh, el, hand, side in c["arms"]:
                rest_x, rest_y, rest_el = -0.55, -side * 0.08, -0.75
                x_rot, y_rot, el_rot = rest_x, rest_y, rest_el
                if name == "BLOCKY" and side == 1 and t < heard:                   # telling the story with a hand
                    w = 0.5 + 0.5 * math.sin(5.5 * t)
                    x_rot, el_rot = -0.55 - 0.6 * w, -1.1 - 0.3 * w
                if name == "PIXEL" and side == 1:                                   # points into the dark
                    p = alert * (1 - fear)
                    x_rot += (-1.45 - x_rot) * p
                    y_rot += (0.95 - y_rot) * p
                    el_rot += (-0.1 - el_rot) * p
                if name in ("PIXEL", "GLITCH"):                                     # screams: both arms up
                    x_rot += (-0.35 + 0.18 * math.sin(26 * t + side) - x_rot) * fear
                    y_rot += (-side * 2.55 - y_rot) * fear
                    el_rot += (-0.35 - el_rot) * fear
                else:                                                               # hands to the cheeks
                    x_rot += (-1.35 - x_rot) * fear
                    y_rot += (side * 0.1 - y_rot) * fear
                    el_rot += (-1.9 - el_rot) * fear
                key(sh, f, rot=(x_rot, y_rot, 0))
                key(el, f, rot=(el_rot, 0, 0))
            mouth = max(env[f - 1] if name == "BLOCKY" else 0.0, (0.95 if name in ("PIXEL", "GLITCH") else 0.55) * fear)
            face_anim(c, f, t, mouth, wide=max(0.5 * alert, fear), scared=alert)
        shake = 0.035 * math.sin(60 * t) * max(0.0, 1 - abs(t - scream - 0.2) / 0.35)
        push = ramp(t, 0.0, frames / FPS)
        aim(cam, f, (0.25 - 0.5 * push + shake, -8.9 + 0.9 * push, 3.0 - 0.3 * push + shake), (0, 0.25, 1.85 + 0.1 * ramp(t, heard, heard + 1)))
    for loc, start, size, col in (((-0.8, 0.4, 2.12), heard + 0.1, 0.34, (150, 255, 190)), ((0.3, 1.2, 4.3), heard + 0.75, 0.46, (255, 120, 220)),
                                  ((-0.45, 1.4, 4.75), heard + 1.4, 0.52, (255, 226, 90))):
        huss_word(loc, start, frames, size, col)


# ---- shot 2: walking into the dark with a flashlight ---------------------------------------------------------------------------
def walk(frames, env):
    playground()
    box((0, 3, 0.005), (2.9, 40, 0.02), mat("path", (88, 92, 110), rough=0.55, coat=0), 0)
    for i in range(34):
        for x in (-1.55, 1.55):
            box((x, -9 + i * 0.7, 0.05), (0.2, 0.55, 0.1), mat("curb", (150, 152, 166), rough=0.7), 0.03)
    light("AREA", (-3.0, -5.0, 4.5), 190, (0.6, 0.72, 1.0))
    key_light = light("AREA", (1.5, -3.0, 2.2), 70, (1.0, 0.85, 0.65), size=2.0)
    light("AREA", (2.0, 6.0, 3.5), 520, (0.5, 0.65, 1.0))
    order = [("BLOCKY", -0.62, 0.0), ("PIXEL", 0.62, 0.5), ("NUGGET", -0.5, 2.5), ("GLITCH", 0.55, 3.2)]
    cast = [(name, toy(name), x, y) for name, x, y in order]
    leader = cast[0][1]
    hand = leader["arms"][1][2]                                              # the torch is in the right-hand side of the picture
    torch = empty((0, 0, 0), hand)
    cyl((0, 0, -0.1), 0.055, 0.24, mat("torch", (60, 62, 72), rough=0.3), parent=torch)
    cyl((0, 0, -0.24), 0.085, 0.09, mat("torchhead", (200, 204, 214), rough=0.25), parent=torch)
    sphere((0, 0, -0.285), (0.07, 0.07, 0.02), mat("lens", (255, 244, 200), emit=14.0), torch)
    cone((0, 0, -1.05), 0.36, 0.06, 1.5, mat("beam", (255, 240, 190), emit=0.45, alpha=0.028), parent=torch, verts=40)
    spot = light("SPOT", (0, 0, 0), 420, (1.0, 0.93, 0.72), spot_size=0.75, spot_blend=0.5, shadow_soft_size=0.08)
    spot.parent = torch
    spot.location, spot.rotation_euler = (0, 0, -0.3), (0, 0, 0)
    cam = camera()
    speed, stride = 0.62, 1.45                                               # metres a second, steps (cycles) a second
    for f in range(1, frames + 1):
        t = f / FPS
        gone = speed * t
        for i, (name, c, x, y) in enumerate(cast):
            ph = 2 * PI * stride * t + i * 1.9
            glance = math.sin(1.25 * t + i * 2.4)
            nervous = 1.0 if i else 0.35
            key(c["root"], f, loc=(x + 0.04 * math.sin(ph / 2), y - gone, 0.0), rot=(0, 0, -0.1 if x > 0 else 0.1))
            key(c["body"], f, loc=(0, 0, 0.60 + 0.035 * abs(math.cos(ph))), rot=(0, 0.045 * math.sin(ph), 0.07 * math.sin(ph)))
            key(c["chest"], f, rot=(0.09, 0, -0.12 * math.sin(ph)))
            key(c["neck"], f, rot=(0.03 * math.cos(2 * ph), 0.04 * math.sin(ph), nervous * 0.75 * max(-1, min(1, glance * 1.8))))
            for hip, knee, side in c["legs"]:
                p = ph + (0 if side > 0 else PI)
                key(hip, f, rot=(-0.55 * math.sin(p), 0, 0))
                key(knee, f, rot=(0.85 * max(0.0, math.cos(p)) + 0.06, 0, 0))
            for sh, el, h, side in c["arms"]:
                p = ph + (PI if side > 0 else 0)
                if i == 0 and side == 1:                                    # holds the torch out and sweeps it
                    key(sh, f, rot=(-0.95 + 0.07 * math.sin(2 * ph), -0.28, 0.3 * math.sin(1.8 * t)))
                    key(el, f, rot=(-0.45, 0, 0))
                else:
                    key(sh, f, rot=(-0.5 * math.sin(p), -side * 0.09, 0))
                    key(el, f, rot=(-0.35 - 0.25 * max(0.0, math.sin(p)), 0, 0))
            face_anim(c, f, t, env[f - 1] if i == 0 else 0.0, wide=0.45 if i else 0.0, scared=0.8 if i else 0.0)
        key(key_light, f, loc=(1.5, -3.0 - gone, 2.2))
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, (1.3 - 1.7 * u, -8.2 - gone + 0.8 * u, 3.7 - 0.4 * u + 0.035 * abs(math.sin(2 * PI * stride * t))), (0.0, 1.15 - gone, 1.75))


# ---- helpers for the other six shots --------------------------------------------------------------------------------------
def word(body, loc, start, frames, size, colour, stop=None, drift=0.06, tilt=0.1):
    cu = bpy.data.curves.new("t", "FONT")
    cu.body, cu.size, cu.align_x, cu.align_y, cu.extrude = body, size, "CENTER", "CENTER", 0.03
    font = r"C:\Windows\Fonts\ariblk.ttf"
    if os.path.exists(font):
        cu.font = bpy.data.fonts.load(font, check_existing=True)
    o = bpy.data.objects.new("t", cu)
    bpy.context.collection.objects.link(o)
    cu.materials.append(mat("word%d_%d_%d" % colour, colour, emit=1.4))
    for f in range(1, frames + 1):
        t = f / FPS
        u = ramp(t, start, start + 0.3)
        pop = u * (1 + 0.35 * math.sin(PI * u)) * (1 - (ramp(t, stop, stop + 0.2) if stop else 0.0))
        key(o, f, loc=(loc[0] + drift * math.sin(4 * t + start), loc[1], loc[2] + 0.04 * math.sin(2.5 * t + start)),
            rot=(PI / 2, tilt * math.sin(3 * t + start), 0), scale=(max(pop, 0.001),) * 3)
    return o


REST = {-1: (0.0, 0.09, -0.15), 1: (0.0, -0.09, -0.15)}


def stand(c, f, x, y, face=0.0, t=0.0, hop=0.0, lean=0.0, look=0.0, nod=0.0, arms=None, step=0.0, phase=0.0, shake=0.0, crouch=0.0):
    """One frame of a standing (or stepping, hopping, crouching) toy."""
    breathe = math.sin(2.3 * t + phase)
    key(c["root"], f, loc=(x + shake, y, 0.0), rot=(0, 0, face))
    ph = 2 * PI * 1.5 * t + phase
    key(c["body"], f, loc=(0, 0, 0.625 + hop - 0.16 * crouch + 0.006 * breathe + 0.03 * step * abs(math.cos(ph))), rot=(0, 0.04 * step * math.sin(ph), 0))
    key(c["chest"], f, rot=(lean + 0.35 * crouch, 0, 0))
    key(c["neck"], f, rot=(nod + 0.02 * breathe, 0.03 * math.sin(1.1 * t + phase), look))
    for hip, knee, side in c["legs"]:
        p = ph + (0 if side > 0 else PI)
        tuck = min(1.0, hop * 2.2)
        key(hip, f, rot=(-0.52 * step * math.sin(p) - 0.75 * crouch - 0.5 * tuck, 0, 0))
        key(knee, f, rot=(step * 0.8 * max(0.0, math.cos(p)) + 1.45 * crouch + 0.9 * tuck, 0, 0))
    for sh, el, hand, side in c["arms"]:
        if arms and side in arms:
            rx, ry, er = arms[side]
        else:
            p = ph + (PI if side > 0 else 0)
            rx, ry, er = REST[side]
            rx += -0.45 * step * math.sin(p) + 0.03 * breathe
        key(sh, f, rot=(rx, ry, 0))
        key(el, f, rot=(er, 0, 0))


def mix(a, b, u):
    """Blend two points (or two plain numbers) by u: 0 is a, 1 is b."""
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a + (b - a) * u
    return tuple(x + (y - x) * u for x, y in zip(a, b))


def both(rx, ry, el):
    """The same arm pose on both sides; ry is how far out from the body (negative: in towards the face)."""
    return {-1: (rx, ry, el), 1: (rx, -ry, el)}


def brick_wall(x, y, w, h, base=(78, 52, 78)):
    box((x, y + 0.14, h / 2), (w, 0.2, h), mat("mortar", (34, 24, 40), rough=0.9, coat=0), 0.02)
    bw, bh = 0.52, 0.22
    for r in range(int(h / bh)):
        k = -w / 2 - (bw / 2 if r % 2 else 0)
        while k < w / 2 - 0.05:
            a, b = max(k, -w / 2), min(k + bw, w / 2)
            if b - a > 0.08:
                n = (r + int((k + w) * 3)) % 3
                shade = tuple(v + (0, 9, 18)[n] for v in base)
                box((x + (a + b) / 2, y, r * bh + bh / 2), (b - a - 0.035, 0.12, bh - 0.035),
                    mat("brick%d_%d" % (n, base[0]), shade, rough=0.8, coat=0), 0.02, segs=2)
            k += bw


def night_lights(cool=170, warm=60, back=380):
    light("AREA", (-3.0, -5.0, 4.5), cool, (0.6, 0.72, 1.0))
    light("AREA", (2.0, -3.5, 2.2), warm, (1.0, 0.85, 0.65), size=2.0)
    light("AREA", (2.0, 5.0, 4.0), back, (0.5, 0.65, 1.0))


def kitten():
    fur, dark = mat("fur", (236, 150, 66), rough=0.6, coat=0), mat("furdark", (186, 102, 40), rough=0.6, coat=0)
    white = mat("furwhite", (255, 236, 214), rough=0.6, coat=0)
    ink, pink = mat("ink", (18, 14, 16), rough=0.12, coat=1.0), mat("pink", (255, 130, 150))
    root = empty()
    body = empty((0, 0, 0.2), root)
    box((0.12, 0, 0), (0.58, 0.4, 0.34), fur, 0.14, body, segs=8)
    for dx in (0.02, 0.2):
        box((dx, 0, 0.151), (0.07, 0.36, 0.04), dark, 0.018, body)
    for dx, dy in ((-0.1, -0.17), (0.12, -0.19), (0.34, -0.17)):
        box((dx, dy, -0.15), (0.13, 0.16, 0.1), white, 0.045, body)
    head = empty((-0.26, -0.06, 0.1), body)
    box((0, 0, 0), (0.44, 0.38, 0.36), fur, 0.14, head, segs=8)
    box((0, -0.18, -0.07), (0.24, 0.07, 0.13), white, 0.03, head)
    sphere((0, -0.225, -0.045), (0.035, 0.02, 0.025), pink, head, 10)
    ears = []
    for side in (-1, 1):
        ear = empty((side * 0.14, 0, 0.17), head)
        cone((0, 0, 0.07), 0.1, 0.0, 0.17, fur, parent=ear, verts=4, smooth=False)
        cone((0, -0.03, 0.06), 0.055, 0.0, 0.11, pink, parent=ear, verts=4, smooth=False)
        ears.append((ear, side))
    shut, open_ = [], []
    for side in (-1, 1):
        shut.append(box((side * 0.1, -0.196, 0.04), (0.1, 0.012, 0.018), ink, 0.006, head))
        e = empty((side * 0.1, -0.19, 0.045), head)
        sphere((0, 0, 0), (0.055, 0.022, 0.065), ink, e, 14)
        sphere((0.018, -0.02, 0.022), (0.016, 0.006, 0.018), mat("shine", (255, 255, 255), emit=2.5), e, 8)
        open_.append(e)
    yawn = empty((0, -0.222, -0.11), head)
    sphere((0, 0, 0), (0.05, 0.015, 0.05), mat("mouth", (90, 14, 24)), yawn, 12)
    tail = empty((0.4, 0.02, -0.05), body)
    for i in range(7):
        sphere((0.05 * i, -0.01 * i, 0.007 * i * i), (0.058, 0.058, 0.058), dark if i > 4 else fur, tail, 12)
    return {"root": root, "body": body, "head": head, "shut": shut, "open": open_, "yawn": yawn, "tail": tail, "ears": ears}


def cat_anim(k, f, t, loc, awake=0.0, yawn=0.0, hop=0.0):
    breathe = math.sin(2 * PI * 0.65 * t)
    key(k["root"], f, loc=(loc[0], loc[1], loc[2] + hop))
    key(k["body"], f, scale=(1 + 0.025 * breathe * (1 - awake), 1, 1 + 0.07 * breathe * (1 - awake)))
    key(k["head"], f, loc=(-0.26, -0.06, 0.03 + 0.15 * awake + 0.012 * breathe), rot=(-0.12 * yawn, -0.22 * (1 - awake), 0.15 * math.sin(2 * t) * awake))
    for o in k["shut"]:
        key(o, f, scale=(1, 1, 1) if awake < 0.5 else (0.001,) * 3)
    for o in k["open"]:
        key(o, f, scale=(1, 1, 1) if awake >= 0.5 else (0.001,) * 3)
    key(k["yawn"], f, scale=(max(yawn, 0.001), 1, max(yawn, 0.001)))
    key(k["tail"], f, rot=(0, -0.35 * awake + 0.12 * math.sin(2.2 * t), 0.2 * math.sin(1.4 * t)))
    for ear, side in k["ears"]:
        key(ear, f, rot=(0, side * (0.45 * (1 - awake) + 0.12 * max(0.0, math.sin(5 * t + side)) * (1 - awake)), 0))


def zzz(origin, start, frames):
    for i in range(5):
        cu = bpy.data.curves.new("z", "FONT")
        cu.body, cu.size, cu.align_x, cu.align_y, cu.extrude = "Z", 0.26, "CENTER", "CENTER", 0.02
        font = r"C:\Windows\Fonts\ariblk.ttf"
        if os.path.exists(font):
            cu.font = bpy.data.fonts.load(font, check_existing=True)
        o = bpy.data.objects.new("z", cu)
        bpy.context.collection.objects.link(o)
        cu.materials.append(mat("zed", (170, 220, 255), emit=3.0))
        for f in range(1, frames + 1):
            t = f / FPS
            u = ((t - start - i * 0.42) % 2.1) / 2.1
            size = math.sin(PI * u) * (0.55 + 0.8 * u) if t > start + i * 0.42 else 0.001
            key(o, f, loc=(origin[0] + 0.55 * u + 0.08 * math.sin(7 * u), origin[1], origin[2] + 1.0 * u),
                rot=(PI / 2, 0.25 * math.sin(6 * u), 0), scale=(max(size, 0.001),) * 3)


def boombox(y=0.5):
    case, rim, cone_m = mat("case", (58, 62, 86), rough=0.3), mat("rim", (190, 196, 212), rough=0.2), mat("conem", (24, 24, 32), rough=0.7)
    box((0, y, 0.55), (2.1, 0.7, 1.05), case, 0.14, segs=8)
    pulse = []
    for x in (-0.62, 0.62):
        cyl((x, y - 0.36, 0.48), 0.38, 0.06, rim, rot=(PI / 2, 0, 0), verts=40)
        cyl((x, y - 0.4, 0.48), 0.31, 0.04, cone_m, rot=(PI / 2, 0, 0), verts=40)
        o = empty((x, y - 0.43, 0.48))
        sphere((0, 0, 0), (0.15, 0.06, 0.15), mat("dome", (96, 104, 140), rough=0.3), o)
        pulse.append(o)
    box((0, y - 0.36, 0.74), (0.34, 0.04, 0.16), mat("screen", (80, 255, 190), emit=2.5), 0.02)
    for i, col in enumerate(((240, 80, 80), (250, 200, 60), (80, 170, 250))):
        cyl((-0.12 + i * 0.12, y - 0.37, 0.45), 0.045, 0.05, mat("knob%d" % i, col), rot=(PI / 2, 0, 0))
    for x in (-0.75, 0.75):
        cyl((x, y, 1.2), 0.04, 0.28, rim)
    cyl((0, y, 1.32), 0.05, 1.55, rim, rot=(0, PI / 2, 0))
    return pulse


def fire_set(fx=0.0, fy=-0.2):
    for a in range(10):
        ang = a * 2 * PI / 10
        sphere((fx + 0.4 * math.cos(ang), fy + 0.4 * math.sin(ang), 0.07), (0.12, 0.12, 0.09), mat("stone", (110, 112, 122), rough=0.8), segs=10)
    for a in range(4):
        cyl((fx, fy, 0.13), 0.065, 0.66, mat("log", (110, 66, 36), rough=0.8), rot=(PI / 2 - 0.12, 0, a * PI / 4))
    flames = []
    for i, (r, h, col, e) in enumerate(((0.2, 0.62, (255, 64, 0), 1.0), (0.14, 0.52, (255, 130, 0), 1.5), (0.08, 0.36, (255, 214, 60), 2.6))):
        for k in range(3):
            holder = empty((fx + (k - 1) * 0.12 * (1 - i * 0.3), fy - i * 0.06, 0.14))
            cone((0, 0, h / 2), r * (1 if k == 1 else 0.7), 0.0, h, mat("flame%d" % i, col, emit=e, alpha=0.85), parent=holder, verts=12)
            flames.append((holder, rnd.uniform(0, 6), 1.0 if k == 1 else 0.7))
    glow = light("POINT", (fx, fy - 0.1, 0.65), 90, (1.0, 0.52, 0.18), shadow_soft_size=0.35)

    def burn(f, t, strength=1.0):
        glow.data.energy = 90 * strength * (1 + 0.18 * math.sin(23 * t) + 0.12 * math.sin(41 * t + 2))
        glow.data.keyframe_insert("energy", frame=f)
        for holder, ph, w in flames:
            tall = strength * w * (1 + 0.22 * math.sin(13 * t + ph * 2) + 0.1 * math.sin(31 * t + ph))
            key(holder, f, scale=(1 + 0.12 * math.sin(17 * t + ph), 1, max(0.05, tall)), rot=(0, 0.14 * math.sin(9 * t + ph), 0))
    return burn


SEATS = [("PIXEL", -1.12, -0.05, 0.62), ("BLOCKY", -0.5, 0.78, 0.2), ("NUGGET", 0.5, 0.78, -0.2), ("GLITCH", 1.12, -0.05, -0.62)]


def sit(c, f, t, x, y, face, i, look=0.0, nod=0.0, still=0.0, arms=None, lean=0.1):
    live = 1 - still
    breathe = math.sin(2.3 * t + i * 1.7) * live
    key(c["root"], f, loc=(x, y, 0.0), rot=(0, 0, face))
    key(c["body"], f, loc=(0, 0, 0.44 + 0.008 * breathe))
    key(c["chest"], f, rot=(lean + 0.015 * breathe, 0, 0))
    key(c["neck"], f, rot=(nod + 0.04 * breathe, 0.05 * math.sin(1.1 * t + i) * live, look))
    for hip, knee, side in c["legs"]:
        key(hip, f, rot=(-1.52 + 0.04 * math.sin(2 * t + side + i) * live, 0, side * 0.04))
        key(knee, f, rot=(1.42 + 0.14 * math.sin(2.6 * t + side * 2 + i) * live, 0, 0))
    for sh, el, hand, side in c["arms"]:
        rx, ry, er = (arms or {}).get(side, (-0.55, -side * 0.08, -0.75))
        key(sh, f, rot=(rx, ry, 0))
        key(el, f, rot=(er, 0, 0))


# ---- shot: midnight by the campfire, then the map goes quiet ----------------------------------------------------------------
def intro(frames, env, cues):
    playground()
    burn = fire_set()
    light("AREA", (-3.0, -4.0, 4.0), 110, (0.55, 0.68, 1.0))
    light("AREA", (2.5, 3.0, 3.5), 260, (0.5, 0.65, 1.0))
    cast = []
    for name, x, y, face in SEATS:
        c = toy(name)
        seat = box((x, y + 0.05, 0.15), (0.66, 0.34, 0.3), mat("seat", (128, 80, 46), rough=0.8), 0.13)
        seat.rotation_euler = (0, 0, face)
        cast.append((name, c, x, y, face))
    names = cues[1]
    quiet = cues[1] + (frames / FPS - cues[1]) * 0.55
    hand = cast[2][1]["arms"][0][2]
    stick = empty((0, 0, 0), hand)
    cyl((0, -0.28, 0.0), 0.012, 0.6, mat("stick", (140, 96, 56)), rot=(PI / 2, 0, 0), parent=stick)
    box((0, -0.6, 0.0), (0.1, 0.1, 0.1), mat("mallow", (255, 244, 232), rough=0.6), 0.035, stick)
    for label, x, z, col, order in (("PIXEL", -1.05, 2.05, (255, 170, 210), 1), ("ME", -0.42, 2.45, (255, 120, 110), 0),
                                    ("NUGGET", 0.4, 2.1, (150, 235, 120), 2), ("GLITCH", 1.05, 2.45, (200, 160, 255), 3)):
        word(label, (x, 0.2, z), names + 0.1 + 0.42 * order, frames, 0.2, col, stop=quiet, drift=0.0, tilt=0.03)
    cam = camera()
    for f in range(1, frames + 1):
        t = f / FPS
        hush = ramp(t, quiet, quiet + 0.35)
        burn(f, t, 1.0 - 0.62 * hush)
        for i, (name, c, x, y, face) in enumerate(cast):
            look = 0.35 * math.sin(1.5 * t + i * 2.1) * (1 - hush)
            look += hush * (0.9 if i % 2 else -0.9) * math.sin(2.2 * (t - quiet) + 0.4 * i)
            laugh = max(0.0, math.sin(3.1 * t + i * 2.5)) * (1 - hush) * (0 if name == "BLOCKY" else 1)
            arms = None
            if name == "BLOCKY":
                w = (0.5 + 0.5 * math.sin(5.0 * t)) * (1 - hush)
                arms = {1: (-0.55 - 0.7 * w, -0.1 - 0.2 * w, -1.1)}
            elif name == "NUGGET":
                arms = {-1: (-0.95 + 0.08 * math.sin(2 * t) * (1 - hush), 0.15, -0.5)}
            elif name == "GLITCH":
                w = max(0.0, math.sin(1.8 * t)) * (1 - hush)
                arms = {-1: mix((-0.55, 0.08, -0.75), (-0.7, 1.0, -1.7), w)}
            sit(c, f, t, x, y, face, i, look=look, nod=-0.09 * laugh, still=hush * 0.7, arms=arms)
            face_anim(c, f, t, max(env[f - 1] if name == "BLOCKY" else 0.0, 0.5 * laugh), wide=0.55 * hush, scared=0.6 * hush)
        down = ramp(t, 0.0, 2.2)
        push = ramp(t, 0.0, frames / FPS)
        aim(cam, f, (-0.2 + 0.4 * push, -8.9 + 0.5 * push, 3.0), (0.4 * (1 - down), 0.25 + 1.0 * (1 - down), 1.9 + 1.0 * (1 - down)))


# ---- shot: the neon wall behind the trees ------------------------------------------------------------------------------------
def neon(frames, env, cues):
    playground()
    brick_wall(0.0, 2.9, 3.7, 3.1)
    night_lights(220, 70, 160)
    cast = [(n, toy(n), x, y) for n, x, y in (("PIXEL", -1.05, 0.3), ("BLOCKY", -0.36, -0.1), ("NUGGET", 0.36, 0.4), ("GLITCH", 1.05, 0.0))]
    start = cues[1]
    for i, (x, z, size, col) in enumerate(((-0.55, 2.72, 0.46, (255, 40, 170)), (0.5, 2.29, 0.48, (30, 200, 255)), (-0.2, 1.84, 0.52, (255, 196, 0)))):
        word("HUSS", (x, 2.76, z), start + 0.55 * i, frames, size, col, drift=0.0, tilt=0.0)
        glow = light("POINT", (x, 2.3, z), 0, tuple(v / 255 for v in col), shadow_soft_size=0.4)
        for f in range(1, frames + 1):
            t = f / FPS
            on = ramp(t, start + 0.55 * i, start + 0.55 * i + 0.15)
            glow.data.energy = 55 * on * (0.85 + 0.15 * math.sin(19 * t + i * 2))
            glow.data.keyframe_insert("energy", frame=f)
    turn = cues[2] if len(cues) > 2 else frames / FPS - 1.5
    cam = camera()
    for f in range(1, frames + 1):
        t = f / FPS
        walk_u = ramp(t, 0.0, 2.4)
        walking = 1.0 - ramp(t, 2.1, 2.4)
        for i, (name, c, x, y) in enumerate(cast):
            seen = ramp(t, start + 0.1 * i, start + 0.4 + 0.1 * i)
            round_ = ramp(t, turn, turn + 0.55) if name == "BLOCKY" else 0.0
            look, arms = 0.0, None
            if name == "PIXEL":
                look = -0.7 * ramp(t, start + 1.6, start + 2.0)
                arms = {1: mix((0.0, -0.09, -0.15), (-2.1, -0.35, -0.1), seen)}
            elif name == "NUGGET":
                look = 0.5 * math.sin(1.6 * t) * seen
                arms = both(-1.2 * seen, 0.1, -1.9 * seen - 0.1)
            elif name == "GLITCH":
                look = 0.7 * ramp(t, start + 2.2, start + 2.6)
            else:
                look = 0.45 * math.sin(1.9 * t) * seen * (1 - round_)
                if round_:
                    arms = both(-0.45 * round_, 0.09 + 0.75 * round_, -0.15 - 1.0 * round_)
            stand(c, f, x, y - 0.9 - 1.3 * (1 - walk_u), face=PI * (1 - round_), t=t, nod=-0.24 * seen * (1 - round_), look=look, arms=arms,
                  step=walking, phase=i * 1.9)
            face_anim(c, f, t, env[f - 1] if name == "BLOCKY" else 0.2 * seen, wide=0.6 * seen)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, (0.9 - 1.1 * u, -9.9 + 1.2 * u, 3.1), (0.0, 1.4, 1.95))


# ---- shot: two yellow eyes above them -----------------------------------------------------------------------------------------
def eyes_above(frames, env, cues):
    playground()
    brick_wall(0.0, 2.9, 4.4, 1.95, (60, 50, 84))
    night_lights(130, 45, 240)
    lit = 1.0
    eyes = []
    for x in (-0.55, 0.55):
        o = empty((x, 3.05, 2.65))
        sphere((0, 0, 0), (0.34, 0.07, 0.24), mat("yeye", (255, 190, 0), emit=1.5), o, 28)
        sphere((0, -0.07, 0), (0.065, 0.03, 0.2), mat("pupil", (20, 12, 0), rough=0.2), o, 14)
        eyes.append((o, x))
    glow = light("POINT", (0.0, 2.2, 2.7), 0, (1.0, 0.8, 0.2), shadow_soft_size=0.5)
    cast = [(n, toy(n), x, y) for n, x, y in (("PIXEL", -1.14, 0.1), ("BLOCKY", -0.4, -0.35), ("NUGGET", 0.4, 0.15), ("GLITCH", 1.14, -0.2))]
    bye = cues[1]
    froze = cues[2] if len(cues) > 2 else frames / FPS - 1.2
    for i, (x, z, size) in enumerate(((-1.15, 3.05, 0.2), (1.15, 3.2, 0.26), (-1.1, 2.35, 0.3), (1.12, 2.45, 0.34))):
        word("HUSS", (x, 2.4, z), lit + 0.5 + 0.55 * i, frames, size, (255, 226, 90), stop=bye)
    cam = camera()
    for f in range(1, frames + 1):
        t = f / FPS
        up = ramp(t, lit, lit + 0.2)
        blink = 0.1 if abs(t - lit - 1.7) < 0.09 or abs(t - bye - 1.0) < 0.09 else 1.0
        for o, x in eyes:
            key(o, f, loc=(x + 0.08 * math.sin(1.3 * t), 3.05, 2.65), scale=(max(up, 0.001), 1, max(up * blink * (1 + 0.06 * math.sin(6 * t)), 0.001)))
        glow.data.energy = 90 * up * (1 + 0.15 * math.sin(9 * t))
        glow.data.keyframe_insert("energy", frame=f)
        T = min(t, froze)                                                    # "We froze": every movement stops
        scare = ramp(T, lit + 0.1, lit + 0.45)
        waving = ramp(T, bye, bye + 0.3)
        for i, (name, c, x, y) in enumerate(cast):
            tremble = 0.015 * math.sin(46 * T + i * 2) * scare
            squeeze = (0.04 if x < 0 else -0.04) * ramp(T, lit + 0.8, lit + 1.8)
            arms = both(-1.35 * scare, 0.09 - 0.19 * scare, -0.15 - 1.75 * scare)
            if name == "NUGGET":
                arms[1] = mix(arms[1], (-0.15, -2.3, -0.5 + 0.55 * math.sin(11 * T)), waving)
            glance = ramp(T, lit + 0.1, lit + 0.4) * (1 - ramp(T, lit + 1.2, lit + 1.7))
            stand(c, f, x + squeeze, y, t=T, lean=-0.1 * scare, nod=-0.2 * glance, look=(0.5 if x < 0 else -0.5) * glance, arms=arms,
                  shake=tremble, phase=i, hop=0.12 * math.sin(PI * ramp(T, lit + 0.1, lit + 0.5)))
            if name == "NUGGET" and t >= bye:
                talk = env[f - 1]
            elif name == "BLOCKY" and t < bye:
                talk = env[f - 1]
            else:
                talk = 0.45 * scare
            face_anim(c, f, T, talk, wide=scare, scared=scare)
        u = ramp(t, 0.0, froze)
        aim(cam, f, (0.1, -9.6 + 0.9 * u, 2.4), (0.0, 1.0, 2.85))


# ---- shot: counting to three and jumping round the corner ----------------------------------------------------------------------
def jump(frames, env, cues):
    playground()
    box((0, 3, 0.005), (3.2, 40, 0.02), mat("path", (88, 92, 110), rough=0.55, coat=0), 0)
    brick_wall(1.35, 0.35, 1.6, 2.2)
    night_lights(180, 80, 340)
    hero = toy("BLOCKY")
    friends = [(n, toy(n), a, b) for n, a, b in (("PIXEL", (-1.25, 0.9), (-0.82, 0.7)), ("NUGGET", (-0.85, 2.1), (-0.5, 1.9)),
                                                  ("GLITCH", (-0.2, 2.4), (0.3, 1.35)))]
    shout = cues[1] if len(cues) > 1 else frames / FPS * 0.45
    leap = max(1.0, shout - 0.45)
    hide = cues[-1]
    for i, n in enumerate(("1", "2", "3")):
        at = leap * (0.12 + 0.27 * i)
        word(n, (-0.65 + 0.2 * i, 0.0, 2.35), at, frames, 0.55, (255, 255, 255) if i < 2 else (255, 120, 90), stop=at + leap * 0.24)
    word("HA!", (-0.35, -0.5, 2.45), shout, frames, 0.8, (255, 220, 60), stop=shout + 1.5, tilt=0.2)
    cam = camera()
    for f in range(1, frames + 1):
        t = f / FPS
        go = ramp(t, leap, leap + 0.55)
        air = math.sin(PI * ramp(t, leap, leap + 0.65))
        land = math.sin(PI * ramp(t, leap + 0.62, leap + 0.95))
        ready = ramp(t, 0.2, 0.6) * (1 - ramp(t, leap - 0.08, leap + 0.08))
        x = 0.9 + (-0.25 - 0.9) * go
        y = 1.0 + (-0.45 - 1.0) * go
        up = go * (1 - ramp(t, shout + 2.2, shout + 2.8))
        pose = both(-0.7 * ready - 0.4 * up, 0.09 + 2.4 * up + 0.25 * math.sin(14 * t) * up, -0.15 - 0.4 * up - 1.15 * ready)
        stand(hero, f, x, y, face=-0.5 * (1 - go), t=t, hop=0.75 * air, crouch=max(ready * 0.8, land * 0.7), arms=pose,
              look=0.6 * ready * math.sin(3 * t))
        face_anim(hero, f, t, max(env[f - 1], 0.9 if shout < t < shout + 0.5 else 0.0), wide=0.6 * go, scared=-0.7 * go)
        for i, (name, c, a, b) in enumerate(friends):
            run = ramp(t, hide - 0.2 + 0.12 * i, hide + 0.8 + 0.12 * i)
            px, py = a[0] + (b[0] - a[0]) * run, a[1] + (b[1] - a[1]) * run
            moving = 1.0 if 0.02 < run < 0.98 else 0.0
            scare = max(ramp(t, shout, shout + 0.2), 0.45)
            duck = ramp(t, hide + 0.8, hide + 1.2)
            stand(c, f, px, py, face=0.15 - 0.3 * run, t=t, crouch=0.45 * duck, step=moving, phase=i * 2.0,
                  hop=0.18 * math.sin(PI * ramp(t, shout + 0.05 * i, shout + 0.4 + 0.05 * i)), arms=both(-1.35, -0.05, -1.8),
                  shake=0.012 * math.sin(44 * t + i), look=0.4 * math.sin(2.5 * t + i) * (1 - duck))
            face_anim(c, f, t, 0.5 * scare, wide=scare, scared=scare)
        jolt = 0.05 * math.sin(60 * t) * max(0.0, 1 - abs(t - shout - 0.15) / 0.35)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, (-0.5 + 0.7 * u + jolt, -9.2 + 0.7 * u, 2.7 + jolt), (0.0, 0.3, 1.8))


# ---- shot: the kitten asleep on the boombox ------------------------------------------------------------------------------------
def sleeper(frames, env, cues):
    playground()
    pulse = boombox()
    k = kitten()
    k["root"].scale = (1.3, 1.3, 1.3)
    night_lights(170, 90, 300)
    light("POINT", (0.0, -0.6, 2.4), 25, (1.0, 0.85, 0.6), shadow_soft_size=0.6)
    huss = cues[-3:] if len(cues) >= 5 else [frames / FPS * v for v in (0.62, 0.74, 0.86)]
    zzz((-0.35, 0.1, 1.8), 1.0, frames)
    for i, at in enumerate(huss):
        word("HUSS", ((-0.7, 0.72, 0.0)[i], -0.2, (2.35, 2.7, 3.0)[i]), at, frames, 0.26 + 0.05 * i,
             ((150, 255, 190), (255, 120, 220), (255, 226, 90))[i])
    cam = camera()
    for f in range(1, frames + 1):
        t = f / FPS
        cat_anim(k, f, t, (0.05, 0.45, 1.34))
        beat = max([0.0] + [math.sin(PI * ramp(t, a, a + 0.45)) for a in huss])
        snore = max(0.0, math.sin(2 * PI * 0.65 * t)) ** 3
        for o in pulse:
            key(o, f, scale=(1 + 0.18 * snore + 0.55 * beat,) * 3)
        reveal = ramp(t, 0.0, 3.2)
        push = ramp(t, 3.2, frames / FPS)
        aim(cam, f, (1.6 * (1 - reveal) - 0.1, -8.6 + 1.9 * reveal - 0.5 * push, 2.9 - 0.5 * reveal), (0.0, 0.45, 1.35 + 0.5 * reveal))


# ---- shot: laughing, the kitten wakes, and moves to the spawn point --------------------------------------------------------------
def ending(frames, env, cues):
    playground()
    pulse = boombox(1.3)
    night_lights(200, 110, 320)
    box((0, -0.55, 0.03), (1.15, 0.9, 0.05), mat("padbase", (210, 214, 232), rough=0.3), 0.03)
    box((0, -0.55, 0.06), (0.9, 0.68, 0.02), mat("spawn", (90, 220, 255), emit=0.9), 0.02)
    k = kitten()
    k["root"].scale = (1.15, 1.15, 1.15)
    cast = [(n, toy(n), x, y) for n, x, y in (("PIXEL", -1.08, 0.2), ("BLOCKY", -0.62, 0.75), ("NUGGET", 0.62, 0.75), ("GLITCH", 1.08, 0.2))]
    move = cues[1]
    sleep = move + 1.7
    bye = cues[2] if len(cues) > 2 else frames / FPS - 1.8
    wake = max(0.9, move * 0.45)
    zzz((-0.3, -0.7, 0.75), sleep + 0.3, frames)
    word("HUSS...", (0.55, -0.7, 0.95), sleep + 1.0, frames, 0.18, (255, 226, 90), stop=bye)
    cols = [(255, 77, 102), (77, 178, 255), (255, 217, 51), (102, 230, 128), (216, 102, 255)]
    bits = []
    for i in range(110):
        b = box((0, 0, -3), (0.06, 0.01, 0.06), mat("conf%d" % (i % 5), cols[i % 5], emit=0.6), 0)
        bits.append((b, rnd.uniform(-2.0, 2.0), rnd.uniform(-1.2, 1.2), rnd.uniform(3.2, 6.0), rnd.uniform(0.8, 1.5), rnd.uniform(3, 8)))
    cam = camera()
    for f in range(1, frames + 1):
        t = f / FPS
        awake = ramp(t, wake, wake + 0.12) * (1 - ramp(t, sleep, sleep + 0.2))
        fly = ramp(t, move + 0.2, move + 1.2)
        arc = math.sin(PI * fly)
        cat_anim(k, f, t, (0.0, 1.25 + (-0.55 - 1.25) * fly, 1.34 + (0.06 - 1.34) * fly), awake=awake,
                 yawn=math.sin(PI * ramp(t, wake + 0.5, wake + 1.6)), hop=0.9 * arc + 0.22 * math.sin(PI * ramp(t, wake, wake + 0.35)))
        for o in pulse:
            key(o, f, scale=(1 + 0.06 * math.sin(6 * t),) * 3)
        calm = ramp(t, move, move + 0.5)
        hello = ramp(t, bye, bye + 0.35)
        for i, (name, c, x, y) in enumerate(cast):
            laugh = 1 - calm
            bounce = abs(math.sin(2 * PI * 2.1 * t + i * 1.3))
            arms = both(-0.9 * laugh, 0.09, -0.15 - 1.5 * laugh)
            side = 1 if x > 0 else -1
            arms[side] = mix(arms[side], (-0.1, -side * 2.4, -0.4 + 0.55 * math.sin(10 * t + i)), hello)
            watch = calm * (1 - hello)
            stand(c, f, x, y, face=(-0.22 if x > 0 else 0.22), t=t, hop=0.09 * bounce * laugh + 0.12 * bounce * hello,
                  lean=0.14 * laugh * math.sin(7 * t + i), nod=-0.14 * laugh * bounce + 0.28 * watch, look=-x * 0.45 * watch, arms=arms, phase=i)
            talk = max(env[f - 1] if name == "BLOCKY" else 0.0, 0.75 * laugh * bounce, 0.45 * hello)
            face_anim(c, f, t, talk, wide=0.1)
            if laugh > 0.5 and math.sin(2.2 * t + i) > 0.2:                      # eyes squeezed shut while laughing
                for e in c["eyes"]:
                    key(e, f, scale=(1.05, 1, 0.15))
        for b, x, y, z, speed, spin in bits:
            dt = t - bye
            key(b, f, loc=(x + 0.1 * math.sin(2 * t + spin), y, z - speed * dt) if dt > 0 else (0, 0, -3), rot=(t * spin, t * spin * 0.7, t))
        u = ramp(t, move - 0.2, move + 1.4)
        aim(cam, f, (-0.2 + 0.2 * u, -9.0 + 0.2 * u, 3.0 + 0.3 * u), (0.0, 0.4, 1.85 - 0.35 * u))
