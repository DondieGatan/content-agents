"""Runs INSIDE Blender (blender -b --factory-startup --python scene3d.py -- job.json): builds one scene of a 3D cartoon and renders
its frames as JPEGs. Agent HQ (app/studio3d.py) writes the job and joins the frames with the voice, captions and music.

Everything is made from Blender's own shapes and materials: soft, glossy, rounded characters (fruit, a robot, a blob) with big
shiny eyes that blink, eyebrows, a mouth that opens with the loudness of the real voice, little arms with round hands that
gesture, and a bright kitchen (or studio, garden, beach, space) with soft lights and depth of field. No downloaded assets."""
import json
import math
import os
import random
import sys

import bpy
from mathutils import Vector

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
JOB = json.load(open(ARGS[0], encoding="utf-8"))
FPS = JOB.get("fps", 30)
W, H = JOB.get("width", 720), JOB.get("height", 1280)
rnd = random.Random(JOB.get("seed", 1))


# ---- materials -------------------------------------------------------------------------------------------------------------
def _set(node, name, value):
    if name in node.inputs:
        try:
            node.inputs[name].default_value = value
        except (TypeError, ValueError):
            pass


def mat(name, color, rough=0.45, sss=0.0, coat=0.0, emit=0.0, metal=0.0, noise=0.0, noise_color=None, scale=8.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes.get("Principled BSDF")
    rgba = (*color, 1.0)
    _set(p, "Base Color", rgba)
    _set(p, "Roughness", rough)
    _set(p, "Metallic", metal)
    _set(p, "Subsurface Weight", sss)
    _set(p, "Subsurface Radius", (0.4, 0.15, 0.1))
    _set(p, "Coat Weight", coat)
    _set(p, "Coat Roughness", 0.15)
    if emit:
        _set(p, "Emission Color", rgba)
        _set(p, "Emission Strength", emit)
    if noise:   # a little natural variation in the colour (fruit skin, wood, tiles)
        tex = nt.nodes.new("ShaderNodeTexNoise")
        _set(tex, "Scale", scale)
        _set(tex, "Detail", 3.0)
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].color = rgba
        ramp.color_ramp.elements[1].color = (*(noise_color or tuple(max(0, c * (1 - noise)) for c in color)), 1.0)
        nt.links.new(tex.outputs["Fac"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], p.inputs["Base Color"])
    return m


def smooth(obj, levels=2):
    for poly in obj.data.polygons:
        poly.use_smooth = True
    mod = obj.modifiers.new("subd", "SUBSURF")
    mod.levels = levels
    mod.render_levels = levels
    return obj


def sphere(name, loc, scale, material, segs=32, rings=16, parent=None, sub=1):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segs, ring_count=rings, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = scale
    o.data.materials.append(material)
    smooth(o, sub)
    if parent:
        o.parent = parent
    return o


def box(name, loc, size, material, bevel=0.05, parent=None):
    bpy.ops.mesh.primitive_cube_add(location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = (size[0] / 2, size[1] / 2, size[2] / 2)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel:
        b = o.modifiers.new("bevel", "BEVEL")
        b.width = bevel
        b.segments = 3
    o.data.materials.append(material)
    for poly in o.data.polygons:
        poly.use_smooth = True
    if parent:
        o.parent = parent
    return o


def cylinder(name, loc, radius, depth, material, rot=(0, 0, 0), parent=None, verts=24):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.data.materials.append(material)
    for poly in o.data.polygons:
        poly.use_smooth = True
    if parent:
        o.parent = parent
    return o


def cone(name, loc, r1, r2, depth, material, rot=(0, 0, 0), parent=None):
    bpy.ops.mesh.primitive_cone_add(vertices=24, radius1=r1, radius2=r2, depth=depth, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.data.materials.append(material)
    smooth(o, 1)
    if parent:
        o.parent = parent
    return o


def empty(name, loc=(0, 0, 0), parent=None):
    o = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(o)
    o.location = loc
    if parent:
        o.parent = parent
    return o


# ---- the characters ---------------------------------------------------------------------------------------------------------
FRUIT = {   # body colour, body shape (x, y, z scale), extra
    "strawberry": ((0.80, 0.02, 0.05), (0.95, 0.88, 1.05), "seeds_leaves"),
    "apple": ((0.80, 0.07, 0.10), (1.0, 0.95, 0.92), "stem_leaf"),
    "green_apple": ((0.45, 0.78, 0.18), (1.0, 0.95, 0.92), "stem_leaf"),
    "orange": ((1.0, 0.45, 0.03), (1.0, 1.0, 0.97), "dimples"),
    "lemon": ((1.0, 0.86, 0.10), (0.9, 0.88, 1.15), "tips"),
    "banana": ((1.0, 0.85, 0.18), (0.62, 0.6, 1.35), "banana"),
    "avocado": ((0.22, 0.42, 0.12), (0.92, 0.88, 1.18), "avocado"),
    "watermelon": ((0.18, 0.55, 0.20), (1.08, 1.0, 0.98), "stripes"),
    "blueberry": ((0.20, 0.25, 0.62), (1.0, 1.0, 0.95), "crown"),
    "peach": ((1.0, 0.62, 0.42), (1.0, 0.96, 0.98), "stem_leaf"),
    "tomato": ((0.92, 0.16, 0.08), (1.05, 1.0, 0.88), "crown"),
    "pineapple": ((0.92, 0.66, 0.15), (0.88, 0.85, 1.25), "pineapple"),
    "broccoli": ((0.55, 0.78, 0.28), (0.62, 0.56, 1.0), "broccoli"),
    "cauliflower": ((0.90, 0.88, 0.78), (0.62, 0.56, 1.0), "cauliflower"),
    "carrot": ((1.0, 0.42, 0.04), (0.62, 0.58, 1.3), "carrot"),
    "beet": ((0.55, 0.05, 0.24), (0.95, 0.9, 0.95), "beet"),
    "garlic": ((0.97, 0.94, 0.86), (0.95, 0.9, 1.0), "garlic"),
    "cucumber": ((0.22, 0.60, 0.20), (0.56, 0.5, 1.35), "cucumber"),
    "cabbage": ((0.50, 0.78, 0.36), (1.0, 0.95, 0.95), "cabbage"),
    "cat": ((0.95, 0.58, 0.22), (0.9, 0.82, 1.0), "cat"),
    "robot": ((0.55, 0.70, 0.88), (0.95, 0.85, 1.05), "robot"),
    "blob": ((0.45, 0.80, 0.95), (1.0, 0.95, 0.95), "none"),
}

WHITE = None


def blocky_character(spec, x):
    """A blocky avatar (a rounded cube head, a box torso, arms and legs of boxes), in the spirit of block-world games: an original design.
    Same parts as the round characters, so the same animation drives it."""
    size = spec.get("size", 1.0)
    shirt_c = tuple(spec.get("color") or (0.2, 0.45, 0.9))
    pants_c = tuple(spec.get("pants") or (0.25, 0.3, 0.35))
    skin_c = tuple(spec.get("skin") or (1.0, 0.80, 0.28))
    plastic = lambda n, c: mat(n, c, rough=0.45, coat=0.25)
    skin, shirt, pants = plastic("b_skin", skin_c), plastic("b_shirt", shirt_c), plastic("b_pants", pants_c)
    root = empty(f"{spec['name']}_root", (x, 0, 0))
    pivot = empty(f"{spec['name']}_pivot", (0, 0, 0), root)
    S = size
    for side in (-1, 1):
        box("leg", (side * 0.13 * S, 0, 0.27 * S), (0.24 * S, 0.24 * S, 0.54 * S), pants, bevel=0.015, parent=root)
    box("torso", (0, 0, 0.82 * S), (0.56 * S, 0.3 * S, 0.58 * S), shirt, bevel=0.02, parent=pivot)
    head_z = 1.42 * S
    box("head", (0, 0, head_z), (0.5 * S, 0.46 * S, 0.46 * S), skin, bevel=0.04, parent=pivot)
    ink = mat("b_ink", (0.03, 0.03, 0.04), rough=0.4)
    face_y = -0.235 * S
    eyes, lids = [], []
    for side in (-1, 1):
        e = empty(f"eye{side}", (side * 0.1 * S, face_y, head_z + 0.05 * S), pivot)
        box("eye", (0, -0.005 * S, 0), (0.07 * S, 0.02 * S, 0.1 * S), ink, bevel=0, parent=e)
        brow = empty("brow", (side * 0.1 * S, face_y, head_z + 0.15 * S), pivot)
        lid = empty("lid", (0, 0, 0), e)
        lids.append(lid)
        eyes.append((e, brow, side))
    mouth = empty("mouth", (0, face_y - 0.004 * S, head_z - 0.1 * S), pivot)
    box("mouth_in", (0, 0, 0), (0.16 * S, 0.02 * S, 0.1 * S), mat("b_mouth", (0.35, 0.05, 0.08), rough=0.5), bevel=0, parent=mouth)
    smile = empty("smile", (0, face_y - 0.004 * S, head_z - 0.08 * S), pivot)
    box("smile_bar", (0, 0, 0), (0.18 * S, 0.02 * S, 0.025 * S), ink, bevel=0, parent=smile)
    for side in (-1, 1):
        box("smile_end", (side * 0.1 * S, 0, 0.03 * S), (0.025 * S, 0.02 * S, 0.05 * S), ink, bevel=0, parent=smile)
    acc = spec.get("accessory", "none")
    if acc == "cap":
        capm = mat("b_cap", (0.85, 0.15, 0.15), rough=0.5, coat=0.2)
        box("cap", (0, 0, head_z + 0.27 * S), (0.54 * S, 0.5 * S, 0.1 * S), capm, bevel=0.02, parent=pivot)
        box("brim", (0, -0.3 * S, head_z + 0.23 * S), (0.4 * S, 0.22 * S, 0.03 * S), capm, bevel=0.01, parent=pivot)
    elif acc == "hair":
        hair = mat("b_hair", (0.35, 0.2, 0.1), rough=0.6)
        box("hair", (0, 0.02 * S, head_z + 0.27 * S), (0.54 * S, 0.5 * S, 0.12 * S), hair, bevel=0.03, parent=pivot)
    elif acc == "sunglasses":
        dark = mat("b_shades", (0.02, 0.02, 0.03), rough=0.1, coat=1.0)
        box("shades", (0, face_y - 0.02 * S, head_z + 0.05 * S), (0.4 * S, 0.03 * S, 0.1 * S), dark, bevel=0.01, parent=pivot)
    arms = []
    for side in (-1, 1):
        sh = empty(f"shoulder{side}", (side * 0.3 * S, 0, 1.0 * S), pivot)
        box("arm", (side * 0.24 * S, 0, 0), (0.46 * S, 0.17 * S, 0.17 * S), skin, bevel=0.015, parent=sh)
        arms.append((sh, side))
    return {"root": root, "pivot": pivot, "eyes": eyes, "lids": lids, "mouth": mouth, "smile": smile, "arms": arms, "size": S, "tail": None,
            "er": 0.1 * S, "head_z": head_z, "spec": spec}


def character(spec, x):
    """Build one character at x. Returns a dict of the parts that move."""
    global WHITE
    if spec.get("kind") == "blocky":
        return blocky_character(spec, x)
    kind = spec.get("kind") if spec.get("kind") in FRUIT else "blob"
    color, shape, extra = FRUIT[kind]
    if spec.get("color"):
        color = tuple(spec["color"])
    size = spec.get("size", 1.0)
    root = empty(f"{spec['name']}_root", (x, 0, 0))
    body_pivot = empty(f"{spec['name']}_pivot", (0, 0, 0.32 * size), root)       # the body bounces and sways around here
    skin = mat(f"{kind}_skin", color, rough=0.3 if kind != "orange" else 0.5, sss=0.06 if kind not in ("robot",) else 0.0,
               coat=0.7 if kind != "robot" else 0.2, metal=0.6 if kind == "robot" else 0.0, noise=0.22, scale=6.0)
    r = 0.55 * size
    body = sphere(f"{spec['name']}_body", (0, 0, r * shape[2]), (r * shape[0], r * shape[1], r * shape[2]), skin, parent=body_pivot, sub=2)
    taper = {"strawberry": lambda zn: 0.38 + 0.62 * zn ** 0.55, "avocado": lambda zn: 1.0 - 0.32 * zn ** 1.6,
             "lemon": lambda zn: 1.0 - 0.12 * abs(2 * zn - 1) ** 3, "peach": lambda zn: 1.0,
             "carrot": lambda zn: 0.2 + 0.8 * zn ** 0.75, "beet": lambda zn: 0.5 + 0.5 * min(1.0, zn * 1.7) ** 0.5,
             "garlic": lambda zn: 1.0 - 0.8 * max(0.0, zn - 0.5) ** 1.4 * 1.6, "broccoli": lambda zn: 0.78 + 0.22 * zn,
             "cauliflower": lambda zn: 0.78 + 0.22 * zn, "cucumber": lambda zn: 1.0 - 0.18 * abs(2 * zn - 1) ** 2}.get(kind)
    if taper:   # the fruit's real shape: a strawberry narrows to a point, an avocado to its neck
        for v in body.data.vertices:
            zn = (v.co.z + 1) / 2
            k = taper(zn)
            v.co.x *= k
            v.co.y *= k
        if kind == "strawberry":
            for v in body.data.vertices:
                if v.co.z > 0.75:
                    v.co.z -= 0.18 * (v.co.z - 0.75) / 0.25   # a softer, flatter top under the leaves
    top = r * shape[2] * 2
    if extra == "seeds_leaves":
        seed = mat("seed", (1.0, 0.78, 0.22), rough=0.3, coat=0.5)
        for i in range(120):
            u, v = rnd.uniform(0.12, 0.7), rnd.uniform(0, 2 * math.pi)
            if abs(math.sin(v)) < 0.62 and math.cos(v) < -0.05 and 0.3 < u < 0.75:
                continue   # keep the face clear
            zl = -math.cos(math.pi * u)                      # the seed sits on the tapered surface
            k = 0.38 + 0.62 * ((zl + 1) / 2) ** 0.55
            z = r * shape[2] * (1 + zl)
            rad = math.sin(math.pi * u) * r * k * 1.01
            s = sphere("seed", (rad * shape[0] * math.sin(v), -rad * shape[1] * math.cos(v), z), (0.014 * size, 0.014 * size, 0.022 * size),
                       seed, segs=8, rings=6, parent=body_pivot, sub=0)
        leaf = mat("leaf", (0.12, 0.55, 0.15), rough=0.4, sss=0.2, coat=0.3)
        for k in range(6):
            a = k * math.pi / 3
            lf = sphere("leaf", (0.17 * size * math.cos(a), 0.17 * size * math.sin(a), top - 0.07 * size), (0.19 * size, 0.075 * size, 0.025 * size),
                        leaf, segs=16, rings=8, parent=body_pivot)
            lf.rotation_euler = (0, -0.28, a)
        cylinder("stem", (0, 0, top - 0.02), 0.03 * size, 0.14 * size, leaf, parent=body_pivot)
    elif extra in ("stem_leaf", "crown"):
        stem = mat("stem", (0.35, 0.22, 0.10), rough=0.7)
        leaf = mat("leaf", (0.18, 0.6, 0.18), rough=0.4, sss=0.2, coat=0.3)
        cylinder("stem", (0, 0, top + 0.06), 0.03 * size, 0.18 * size, stem, rot=(0, 0.25, 0), parent=body_pivot)
        if extra == "crown":
            for k in range(5):
                a = k * 2 * math.pi / 5
                lf = sphere("leaf", (0.12 * size * math.cos(a), 0.12 * size * math.sin(a), top - 0.01), (0.14 * size, 0.05 * size, 0.02 * size),
                            leaf, segs=12, rings=6, parent=body_pivot)
                lf.rotation_euler = (0, -0.2, a)
        else:
            lf = sphere("leaf", (0.12 * size, 0, top + 0.1), (0.18 * size, 0.07 * size, 0.02 * size), leaf, segs=16, rings=8, parent=body_pivot)
            lf.rotation_euler = (0.3, -0.5, 0.4)
    elif extra == "pineapple":
        leaf = mat("leaf", (0.15, 0.55, 0.2), rough=0.4)
        for k in range(9):
            a = k * 2 * math.pi / 9
            lf = cone("leaf", (0.08 * size * math.cos(a), 0.08 * size * math.sin(a), top + 0.18 * size), 0.07 * size, 0.0, 0.5 * size, leaf,
                      rot=(0.35 * math.sin(a), -0.35 * math.cos(a), 0), parent=body_pivot)
    elif extra == "robot":
        antenna = mat("metal", (0.8, 0.82, 0.86), rough=0.25, metal=0.9)
        light = mat("antenna_light", (1.0, 0.3, 0.3), emit=4.0)
        cylinder("antenna", (0, 0, top + 0.12), 0.02 * size, 0.25 * size, antenna, parent=body_pivot)
        sphere("antenna_ball", (0, 0, top + 0.27), (0.06 * size,) * 3, light, parent=body_pivot)
    elif extra == "stripes":
        stripe = mat("stripe", (0.08, 0.32, 0.1), rough=0.35, coat=0.5)
        for k in range(8):
            a = k * math.pi / 4
            s = sphere("stripe", (0, 0, r * shape[2]), (r * shape[0] * 1.005, 0.06 * size, r * shape[2] * 1.005), stripe, segs=24, rings=12,
                       parent=body_pivot)
            s.rotation_euler = (0, 0, a)
    elif extra == "banana":
        tip = mat("tip", (0.3, 0.2, 0.08), rough=0.6)
        sphere("tip", (0, 0, top + 0.02), (0.06 * size, 0.06 * size, 0.08 * size), tip, parent=body_pivot)
        sphere("tip2", (0, 0, 0.02), (0.06 * size, 0.06 * size, 0.05 * size), tip, parent=body_pivot)
    elif extra == "tips":
        sphere("tip", (0, 0, top), (0.08 * size, 0.08 * size, 0.08 * size), skin, parent=body_pivot)
    elif extra in ("broccoli", "cauliflower"):
        crown_c = (0.10, 0.42, 0.14) if extra == "broccoli" else (0.96, 0.94, 0.86)
        crown = mat(f"{extra}_crown", crown_c, rough=0.7, sss=0.15, noise=0.2, scale=40)
        ring = [(0, 0, 0.30, 0.30)]
        for k in range(8):
            a = k * math.pi / 4
            ring.append((0.30 * math.cos(a), 0.30 * math.sin(a), 0.14, 0.2 + 0.03 * (k % 3)))
        for k in range(5):
            a = k * 2 * math.pi / 5 + 0.4
            ring.append((0.16 * math.cos(a), 0.16 * math.sin(a), 0.38, 0.17))
        for dx, dy, dz, rr in ring:
            sphere("floret", (dx * size, dy * size, top + dz * size - 0.04), (rr * size,) * 3, crown, segs=20, rings=12, parent=body_pivot, sub=2)
    elif extra == "carrot":
        leaf = mat("carrot_leaf", (0.18, 0.62, 0.20), rough=0.45, sss=0.2)
        for k in range(6):
            a = k * math.pi / 3
            lf = sphere("leaf", (0.08 * size * math.cos(a), 0.08 * size * math.sin(a), top + 0.2 * size), (0.035 * size, 0.012 * size, 0.24 * size),
                        leaf, segs=12, rings=8, parent=body_pivot)
            lf.rotation_euler = (0.4 * math.sin(a), -0.4 * math.cos(a), 0)
    elif extra == "beet":
        leaf = mat("beet_leaf", (0.22, 0.55, 0.22), rough=0.45, sss=0.2)
        stem = mat("beet_stem", (0.75, 0.1, 0.25), rough=0.5)
        for k in range(4):
            a = k * math.pi / 2 + 0.4
            lf = sphere("leaf", (0.14 * size * math.cos(a), 0.14 * size * math.sin(a), top + 0.18 * size), (0.09 * size, 0.03 * size, 0.24 * size),
                        leaf, segs=12, rings=8, parent=body_pivot)
            lf.rotation_euler = (0.55 * math.sin(a), -0.55 * math.cos(a), 0)
            cylinder("vein", (0.1 * size * math.cos(a), 0.1 * size * math.sin(a), top + 0.05 * size), 0.012 * size, 0.2 * size, stem, parent=body_pivot)
        cone("root", (0, 0, -0.05 * size), 0.05 * size, 0.0, 0.25 * size, skin, rot=(math.pi, 0, 0), parent=body_pivot)
    elif extra == "garlic":
        tip = mat("garlic_tip", (0.93, 0.9, 0.80), rough=0.5)
        sphere("tip", (0, 0, top + 0.02), (0.07 * size, 0.07 * size, 0.2 * size), tip, parent=body_pivot)
        for k in range(8):
            a = k * math.pi / 4
            cylinder("fiber", (0.07 * size * math.cos(a), 0.07 * size * math.sin(a), 0.0), 0.006 * size, 0.1 * size,
                     mat("fiber", (0.8, 0.75, 0.65), rough=0.8), parent=body_pivot)
    elif extra == "cucumber":
        bump = mat("cuke_bump", (0.12, 0.42, 0.12), rough=0.5)
        for i in range(60):
            u, v = rnd.uniform(0.05, 0.95), rnd.uniform(0, 2 * math.pi)
            if abs(math.sin(v)) < 0.6 and math.cos(v) < -0.05 and 0.25 < u < 0.8:
                continue
            zl = -math.cos(math.pi * u)
            kk = 1.0 - 0.18 * abs(zl) ** 2
            rad = math.sin(math.pi * u) * r * kk * 1.01
            sphere("bump", (rad * shape[0] * math.sin(v), -rad * shape[1] * math.cos(v), r * shape[2] * (1 + zl)),
                   (0.015 * size, 0.015 * size, 0.015 * size), bump, segs=8, rings=6, parent=body_pivot, sub=0)
        stem = mat("cuke_stem", (0.35, 0.5, 0.2), rough=0.6)
        cylinder("stem", (0, 0, top + 0.03), 0.04 * size, 0.1 * size, stem, parent=body_pivot)
    elif extra == "cabbage":
        edge = mat("cabbage_leaf", (0.78, 0.92, 0.6), rough=0.45, sss=0.2, noise=0.3, scale=10)
        for k in range(6):
            a = k * math.pi / 3
            lf = sphere("leaf", (0.3 * size * math.cos(a), 0.3 * size * math.sin(a), r * shape[2] * 1.05), (0.28 * size, 0.2 * size, 0.42 * size),
                        edge, segs=16, rings=10, parent=body_pivot, sub=1)
            lf.rotation_euler = (0, 0, a)
    elif extra == "cat":
        inner = mat("inner_ear", (1.0, 0.62, 0.68), rough=0.5)
        for side in (-1, 1):
            cone("ear", (side * 0.27 * size, 0.0, top - 0.06 * size), 0.17 * size, 0.03 * size, 0.3 * size, skin, rot=(0, side * 0.32, 0), parent=body_pivot)
            cone("ear_in", (side * 0.265 * size, -0.05 * size, top - 0.07 * size), 0.1 * size, 0.02 * size, 0.2 * size, inner,
                 rot=(0.1, side * 0.32, 0), parent=body_pivot)
        tail_pivot = empty("tail_pivot", (0, 0.4 * size, 0.3 * size), body_pivot)
        for k in range(7):                       # a curled tail: a chain of soft spheres
            sphere("tail", (0, 0.1 * size * k * 0.6, 0.12 * size * k + 0.03 * size * k * k * 0.3), (0.07 * size,) * 3, skin, segs=14, rings=8,
                   parent=tail_pivot)
        tail_hold = tail_pivot
    elif extra == "avocado":
        pass
    # ---- the face (on the front of the body, towards the camera at -y)
    face_z = r * shape[2] * 1.12
    face_y = -r * shape[1] * 0.93
    if WHITE is None:
        WHITE = mat("eye_white", (0.97, 0.97, 0.97), rough=0.12, coat=1.0)
    black = mat("pupil", (0.02, 0.02, 0.03), rough=0.1, coat=1.0)
    iris_c = mat("iris", tuple(spec.get("eyes", (0.25, 0.16, 0.08))), rough=0.15, coat=1.0)
    shine = mat("shine", (1, 1, 1), emit=6.0)
    lid = mat(f"{kind}_lid", color, rough=0.35, sss=0.2, coat=0.6)
    eyes, lids = [], []
    for side in (-1, 1):
        ex = side * 0.17 * size
        er = 0.13 * size
        e = empty(f"eye{side}", (ex, face_y - 0.02, face_z + 0.06 * size), body_pivot)
        sphere("eyeball", (0, 0, 0), (er, er * 0.8, er * 1.12), WHITE, parent=e)
        sphere("iris", (0, -er * 0.7, -0.01), (er * 0.6, er * 0.22, er * 0.66), iris_c, parent=e)
        sphere("pupil", (0, -er * 0.88, -0.01), (er * 0.36, er * 0.12, er * 0.4), black, parent=e)
        sphere("shine", (er * 0.22, -er * 0.98, er * 0.3), (er * 0.16, er * 0.05, er * 0.16), shine, segs=12, rings=8, parent=e)
        lp = empty("lid_pivot", (0, -er * 0.05, 0), e)      # the eyelid: a thin edge on top, it covers the eye to blink
        l = sphere("lid", (0, 0, er * 1.05), (er * 1.08, er * 0.9, er * 0.06), lid, parent=lp)
        lids.append(l)
        brow = sphere("brow", (ex, face_y - 0.02, face_z + 0.06 * size + er * 1.6), (er * 0.75, er * 0.18, er * 0.16), black,
                      segs=16, rings=8, parent=body_pivot)
        eyes.append((e, brow, side))
    mouth_dark = mat("mouth", (0.12, 0.01, 0.03), rough=0.5)
    tongue = mat("tongue", (0.95, 0.35, 0.40), rough=0.4, sss=0.3)
    mouth = empty("mouth", (0, face_y + 0.035, face_z - 0.2 * size), body_pivot)
    sphere("mouth_in", (0, 0, 0), (0.105 * size, 0.035 * size, 0.05 * size), mouth_dark, parent=mouth)
    sphere("tongue", (0, -0.012, -0.028 * size), (0.06 * size, 0.03 * size, 0.022 * size), tongue, parent=mouth)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.085 * size, minor_radius=0.012 * size, major_segments=32, minor_segments=8,
                                     location=(0, face_y + 0.02, face_z - 0.16 * size), rotation=(math.pi / 2, 0, 0))
    smile = bpy.context.active_object
    smile.name = "smile"
    for v in smile.data.vertices:            # keep only the lower half of the ring: a smile
        if v.co.y > 0.0:
            v.co.y = 0.0
    smile.data.materials.append(mouth_dark)
    smile.parent = body_pivot
    cheek = mat("cheek", (1.0, 0.45, 0.5), rough=0.5, emit=0.0)
    for side in (-1, 1):
        sphere("cheek", (side * 0.3 * size, face_y + 0.05, face_z - 0.1 * size), (0.07 * size, 0.02 * size, 0.045 * size), cheek,
               segs=12, rings=8, parent=body_pivot)
    tail_node = locals().get("tail_hold")
    if kind == "cat":
        nose = mat("nose", (1.0, 0.55, 0.62), rough=0.35, coat=0.6)
        sphere("nose", (0, face_y - 0.015, face_z - 0.085 * size), (0.03 * size, 0.022 * size, 0.022 * size), nose, segs=12, rings=8, parent=body_pivot)
        whisker = mat("whisker", (0.96, 0.96, 0.96), rough=0.4)
        for side in (-1, 1):
            for k, tilt in enumerate((-0.25, 0.0, 0.25)):
                w = cylinder("whisker", (side * 0.3 * size, face_y - 0.01, face_z - 0.1 * size + 0.03 * size * (k - 1)), 0.0045 * size, 0.3 * size,
                             whisker, rot=(0, math.pi / 2 + tilt * side, 0), parent=body_pivot, verts=8)
    acc = spec.get("accessory", "none")
    if acc == "sunglasses":
        dark = mat("shades", (0.02, 0.02, 0.03), rough=0.1, coat=1.0)
        for side in (-1, 1):
            sphere("lens", (side * 0.17 * size, face_y - 0.1 * size, face_z + 0.06 * size), (0.15 * size, 0.04 * size, 0.1 * size), dark, parent=body_pivot)
        cylinder("bridge", (0, face_y - 0.1 * size, face_z + 0.07 * size), 0.012 * size, 0.1 * size, dark, rot=(0, math.pi / 2, 0), parent=body_pivot, verts=8)
    elif acc == "glasses":
        rim = mat("rim", (0.1, 0.1, 0.12), rough=0.3, metal=0.8)
        for side in (-1, 1):
            t = bpy.ops.mesh.primitive_torus_add(major_radius=0.14 * size, minor_radius=0.012 * size, major_segments=24, minor_segments=8,
                                                 location=(side * 0.17 * size, face_y - 0.1 * size, face_z + 0.06 * size), rotation=(math.pi / 2, 0, 0))
            g = bpy.context.active_object
            g.data.materials.append(rim)
            g.parent = body_pivot
    elif acc == "bow":
        pink = mat("bow", (1.0, 0.4, 0.62), rough=0.35, coat=0.5)
        for side in (-1, 1):
            b = sphere("bow", (-0.27 * size + side * 0.07 * size, -0.02 * size, top + 0.03 * size), (0.07 * size, 0.04 * size, 0.045 * size), pink,
                       segs=12, rings=8, parent=body_pivot)
        sphere("bow_knot", (-0.27 * size, -0.02 * size, top + 0.03 * size), (0.03 * size,) * 3, pink, segs=10, rings=6, parent=body_pivot)
    elif acc == "cap":
        capm = mat("cap", (0.2, 0.35, 0.85), rough=0.5, coat=0.3)
        sphere("cap", (0, 0, top - 0.07 * size), (r * shape[0] * 0.78, r * shape[1] * 0.78, 0.2 * size), capm, parent=body_pivot)
        sphere("brim", (0, face_y - 0.12 * size, top - 0.17 * size), (0.2 * size, 0.16 * size, 0.025 * size), capm, parent=body_pivot)
    # ---- arms and legs: little tubes with round white hands and shoes
    limb = mat("limb", tuple(spec.get("limbs", (0.12, 0.10, 0.10))), rough=0.4, coat=0.3)
    glove = mat("glove", (0.98, 0.98, 0.98), rough=0.3, coat=0.5)
    shoe = mat("shoe", tuple(spec.get("shoes", (0.95, 0.35, 0.25))), rough=0.35, coat=0.6)
    arms = []
    for side in (-1, 1):
        sh = empty(f"shoulder{side}", (side * r * shape[0] * 0.96, -0.02, r * shape[2] * 0.95), body_pivot)
        cylinder("arm", (side * 0.17 * size, 0, 0), 0.025 * size, 0.34 * size, limb, rot=(0, math.pi / 2, 0), parent=sh)
        sphere("hand", (side * 0.36 * size, 0, 0), (0.07 * size,) * 3, glove, parent=sh)
        arms.append((sh, side))
    leg_x = 0.08 if kind in ("strawberry", "carrot", "broccoli", "cauliflower", "cucumber", "beet", "garlic") else 0.14
    for side in (-1, 1):
        cylinder("leg", (side * leg_x * size, 0, 0.21 * size), 0.028 * size, 0.42 * size, limb, parent=root)
        sphere("shoe", (side * leg_x * size * 1.3, -0.05 * size, 0.04 * size), (0.08 * size, 0.12 * size, 0.055 * size), shoe, parent=root)
    return {"root": root, "pivot": body_pivot, "eyes": eyes, "lids": lids, "mouth": mouth, "smile": smile, "arms": arms, "size": size,
            "tail": tail_node, "er": 0.13 * size,
            "head_z": 0.32 * size + face_z, "spec": spec}


# ---- the places ------------------------------------------------------------------------------------------------------------
def place(setting):
    world = bpy.context.scene.world or bpy.data.worlds.new("World")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    sky = {"baseplate": (0.42, 0.68, 1.0), "night_plate": (0.03, 0.05, 0.14), "dancehall": (0.18, 0.16, 0.2), "gut": (0.35, 0.08, 0.1), "kitchen": (0.95, 0.92, 0.86), "studio": (0.55, 0.62, 0.95), "garden": (0.65, 0.82, 1.0), "beach": (0.6, 0.85, 1.0),
           "space": (0.02, 0.02, 0.06), "bedroom": (0.9, 0.85, 0.95)}.get(setting, (0.95, 0.92, 0.86))
    _set(bg, "Color", (*sky, 1))
    _set(bg, "Strength", {"space": 0.2, "baseplate": 1.6, "night_plate": 0.5}.get(setting, 0.6))
    if setting in ("kitchen", "bedroom"):
        wall = mat("wall", (0.98, 0.88, 0.72) if setting == "kitchen" else (0.85, 0.80, 0.95), rough=0.8, noise=0.04, scale=3)
        tile = mat("tile", (0.70, 0.88, 0.86), rough=0.25, coat=0.4, noise=0.06, scale=40)
        wood = mat("wood", (0.72, 0.48, 0.28), rough=0.45, coat=0.3, noise=0.25, noise_color=(0.55, 0.34, 0.18), scale=12)
        counter = mat("counter", (0.97, 0.97, 0.95), rough=0.2, coat=0.6, noise=0.03, scale=20)
        cab = mat("cabinet", (0.40, 0.66, 0.62), rough=0.4, coat=0.3)
        box("wall", (0, 3.2, 3), (14, 0.2, 8), wall, bevel=0)
        box("backsplash", (0, 3.05, 1.6), (14, 0.08, 1.4), tile, bevel=0)
        box("counter_top", (0, 0.6, 0.45), (12, 4.2, 0.12), counter, bevel=0.03)
        box("counter_body", (0, 0.75, -0.2), (12, 3.9, 1.2), cab, bevel=0.03)
        box("floor", (0, 0, -0.85), (30, 30, 0.1), wood, bevel=0)
        for k in range(-2, 3):
            box("cab", (k * 1.6, 2.95, 3.4), (1.5, 0.5, 1.4), cab, bevel=0.04)
            sphere("knob", (k * 1.6 + 0.5, 2.68, 3.0), (0.04, 0.03, 0.04), mat("brass", (0.9, 0.7, 0.3), rough=0.2, metal=1.0), segs=12, rings=8)
        glow = mat("window", (1.0, 0.97, 0.88), emit=3.0)
        box("window", (2.6, 3.08, 1.9), (1.8, 0.05, 1.2), glow, bevel=0)
        pot = mat("pot", (0.95, 0.5, 0.35), rough=0.3, coat=0.6)
        plant = mat("plant", (0.2, 0.6, 0.25), rough=0.4, sss=0.2)
        cylinder("pot", (-2.6, 2.4, 0.7), 0.25, 0.42, pot)
        for k in range(7):
            sphere("plant", (-2.6 + rnd.uniform(-0.25, 0.25), 2.4 + rnd.uniform(-0.2, 0.2), 1.05 + rnd.uniform(0, 0.4)),
                   (0.2, 0.2, 0.2), plant, segs=12, rings=8)
        bowl = mat("bowl", (0.98, 0.98, 1.0), rough=0.15, coat=1.0)
        sphere("bowl", (2.2, 1.8, 0.55), (0.45, 0.45, 0.18), bowl)
        for k, c in enumerate([(0.9, 0.1, 0.1), (1, 0.5, 0.05), (0.95, 0.85, 0.2)]):
            sphere("bowl_fruit", (2.0 + k * 0.2, 1.8, 0.75), (0.13, 0.13, 0.13), mat(f"bf{k}", c, rough=0.3, coat=0.6))
        return 0.51   # the counter top: characters stand on it
    if setting in ("baseplate", "night_plate"):
        night = setting == "night_plate"
        grass = mat("baseplate", (0.18, 0.55, 0.22) if not night else (0.08, 0.2, 0.14), rough=0.8, noise=0.1, scale=20)
        box("baseplate", (0, 3, -0.1), (60, 60, 0.2), grass, bevel=0)
        tile = mat("plate_line", (0.12, 0.42, 0.16) if not night else (0.05, 0.14, 0.1), rough=0.9)
        for k in range(-14, 15):
            box("line_x", (k * 1.0, 3, 0.0), (0.03, 60, 0.005), tile, bevel=0)
            box("line_y", (0, 3 + k * 1.0, 0.0), (60, 0.03, 0.005), tile, bevel=0)
        trunk = mat("b_trunk", (0.4, 0.26, 0.14), rough=0.8)
        leaf = mat("b_leaf", (0.15, 0.6, 0.2) if not night else (0.06, 0.25, 0.12), rough=0.7)
        for tx, ty in ((-3.6, 5.5), (3.8, 6.5), (-5.5, 9), (5.8, 10), (0.5, 12)):
            box("trunk", (tx, ty, 0.9), (0.5, 0.5, 1.8), trunk, bevel=0.02)
            box("leaves", (tx, ty, 2.3), (1.7, 1.7, 1.5), leaf, bevel=0.05)
        cols = [(0.9, 0.25, 0.2), (0.25, 0.5, 0.95), (0.98, 0.8, 0.2), (0.6, 0.35, 0.85)]
        for k in range(7):
            box("block", (-3 + k * 1.1, 7.5 + (k % 3) * 0.8, 0.35 + 0.35 * (k % 2)), (0.9, 0.9, 0.7 + 0.7 * (k % 2)),
                mat(f"blk{k}", cols[k % 4], rough=0.5, coat=0.2), bevel=0.04)
        pad = mat("spawn", (0.85, 0.85, 0.9) if not night else (0.5, 0.55, 0.7), rough=0.4, coat=0.3)
        box("spawn_pad", (0, 0.4, 0.04), (2.4, 2.4, 0.08), pad, bevel=0.02)
        if night:
            moon = mat("moon", (1.0, 0.97, 0.85), emit=6.0)
            box("moon", (3.5, 16, 7.5), (1.6, 0.4, 1.6), moon, bevel=0.1)
            star = mat("star", (1, 1, 1), emit=8.0)
            for k in range(90):
                sphere("star", (rnd.uniform(-14, 14), rnd.uniform(10, 22), rnd.uniform(2, 12)), (0.03,) * 3, star, segs=6, rings=4, sub=0)
        return 0.08
    if setting == "dancehall":
        wood = mat("hall_floor", (0.78, 0.52, 0.30), rough=0.18, coat=0.9, noise=0.3, noise_color=(0.6, 0.38, 0.2), scale=10)
        box("hall_floor", (0, 2, -0.05), (40, 40, 0.1), wood, bevel=0)
        for k in range(24):
            box("plank_line", (-9 + k * 0.8, 2, 0.0), (0.02, 40, 0.01), mat(f"pl{k}", (0.45, 0.27, 0.14), rough=0.5), bevel=0)
        curtain = mat("curtain", (0.04, 0.04, 0.07), rough=0.9)
        fold = mat("curtain_fold", (0.10, 0.10, 0.16), rough=0.9)
        box("curtain_wall", (0, 4.2, 2.4), (24, 0.2, 7), curtain, bevel=0)
        for k in range(-14, 15):
            cylinder("fold", (k * 0.8, 4.0, 2.4), 0.2, 6.8, fold if k % 2 else curtain)
        lamp = mat("lamp", (1.0, 0.95, 0.8), emit=8.0)
        for k in range(-4, 5):
            sphere("ceiling_light", (k * 1.4, 1.5, 5.2), (0.12, 0.12, 0.05), lamp, segs=12, rings=6, sub=0)
        mirror = mat("mirror", (0.8, 0.85, 0.9), rough=0.05, metal=1.0)
        box("mirror_strip", (-6, 1.5, 1.4), (0.1, 6, 2.2), mirror, bevel=0)
        return 0.0
    if setting == "gut":
        wall = mat("gut_wall", (0.95, 0.36, 0.34), rough=0.35, sss=0.5, coat=0.4, noise=0.35, noise_color=(0.62, 0.14, 0.18), scale=6, emit=0.35)
        chamber = sphere("chamber", (0, 7, 1.6), (5.2, 16, 4.2), wall, segs=64, rings=32, sub=0)
        chamber.modifiers.new("subd", "SUBSURF").levels = 2
        tex = bpy.data.textures.new("folds", "CLOUDS")
        tex.noise_scale = 0.9
        disp = chamber.modifiers.new("folds", "DISPLACE")
        disp.texture, disp.strength, disp.mid_level = tex, 0.55, 0.5
        floor = mat("gut_floor", (0.62, 0.20, 0.22), rough=0.3, sss=0.4, coat=0.5, noise=0.5, noise_color=(0.45, 0.62, 0.22), scale=2.2)
        box("gut_floor", (0, 6, -0.06), (9, 30, 0.1), floor, bevel=0)
        villi = mat("villi", (1.0, 0.55, 0.55), rough=0.3, sss=0.4, coat=0.5)
        for k in range(90):
            side = rnd.choice([-1, 1])
            x = side * rnd.uniform(1.6, 4.2)
            y = rnd.uniform(0.5, 16)
            h = rnd.uniform(0.15, 0.45)
            sphere("villus", (x, y, h * 0.5), (0.07, 0.07, h), villi, segs=10, rings=6)
        orb = mat("orb", (1.0, 0.85, 0.5), emit=6.0)
        glass = mat("bubble", (1.0, 0.8, 0.8), rough=0.05, coat=1.0)
        for k in range(46):
            sphere("orb", (rnd.uniform(-3.5, 3.5), rnd.uniform(1, 14), rnd.uniform(0.6, 3.4)), (0.035,) * 3, orb, segs=8, rings=6, sub=0)
        for k in range(14):
            sphere("bubble", (rnd.uniform(-3, 3), rnd.uniform(0.5, 6), rnd.uniform(0.3, 3.0)), (0.12,) * 3, glass, segs=14, rings=8)
        sphere("tunnel_end", (0, 21, 1.8), (3.0, 0.6, 2.4), mat("end_glow", (1.0, 0.8, 0.6), emit=5.0), segs=24, rings=12, sub=0)
        return 0.0
    if setting == "garden":
        grass = mat("grass", (0.3, 0.65, 0.25), rough=0.8, noise=0.2, scale=30)
        box("ground", (0, 0, -0.05), (40, 40, 0.1), grass, bevel=0)
        leaf = mat("tree", (0.2, 0.55, 0.22), rough=0.5, sss=0.2)
        trunk = mat("trunk", (0.45, 0.3, 0.18), rough=0.8)
        for x in (-3.5, 3.8, -1.5, 1.8):
            cylinder("trunk", (x, 5 + rnd.uniform(0, 2), 1), 0.18, 2.0, trunk)
            sphere("crown", (x, 5 + rnd.uniform(0, 2), 2.6), (1.2, 1.2, 1.1), leaf)
        for k in range(16):
            sphere("flower", (rnd.uniform(-4, 4), rnd.uniform(0.6, 3), 0.08), (0.08, 0.08, 0.06),
                   mat(f"fl{k}", rnd.choice([(1, 0.4, 0.6), (1, 0.9, 0.3), (0.7, 0.5, 1)]), rough=0.4), segs=10, rings=6)
        return 0.0
    if setting == "beach":
        sand = mat("sand", (0.96, 0.86, 0.62), rough=0.9, noise=0.08, scale=50)
        sea = mat("sea", (0.1, 0.55, 0.8), rough=0.1, coat=1.0)
        box("ground", (0, 0, -0.05), (40, 40, 0.1), sand, bevel=0)
        box("sea", (0, 9, 0.0), (60, 10, 0.1), sea, bevel=0)
        sphere("sun", (4, 25, 7), (1.6, 1.6, 1.6), mat("sun", (1, 0.85, 0.4), emit=8.0))
        return 0.0
    if setting == "space":
        star = mat("star", (1, 1, 1), emit=10.0)
        for k in range(150):
            sphere("star", (rnd.uniform(-15, 15), rnd.uniform(8, 20), rnd.uniform(-5, 12)), (0.03,) * 3, star, segs=6, rings=4, sub=0)
        sphere("planet", (-4, 14, 6), (2.5, 2.5, 2.5), mat("planet", (0.9, 0.5, 0.3), rough=0.6, noise=0.3, scale=4))
        moon = mat("moon", (0.7, 0.7, 0.75), rough=0.9, noise=0.2, scale=8)
        box("ground", (0, 0, -0.05), (40, 40, 0.1), moon, bevel=0)
        return 0.0
    # studio: a soft gradient backdrop and a round stage
    back = mat("backdrop", (0.55, 0.62, 0.98), rough=0.8)
    stage = mat("stage", (0.98, 0.85, 0.55), rough=0.3, coat=0.6)
    box("backdrop", (0, 4, 3), (20, 0.2, 10), back, bevel=0)
    box("floor", (0, 0, -0.05), (20, 20, 0.1), back, bevel=0)
    cylinder("stage", (0, 0.6, 0.06), 2.2, 0.12, stage, verts=64)
    return 0.12


def lights(setting):
    def area(name, loc, energy, size, color=(1, 1, 1), target=(0, 0.5, 1)):
        d = bpy.data.lights.new(name, "AREA")
        d.energy, d.size, d.color = energy, size, color
        o = bpy.data.objects.new(name, d)
        bpy.context.collection.objects.link(o)
        o.location = loc
        direction = Vector(target) - Vector(loc)
        o.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    if setting == "night_plate":
        area("key", (-2.0, -3.5, 4.0), 260, 4.0, (0.7, 0.8, 1.0))
        area("fill", (3.0, -2.5, 2.0), 140, 5.0, (0.6, 0.7, 1.0))
        area("rim", (0.0, 2.5, 4.0), 420, 3.0, (0.8, 0.85, 1.0))
    elif setting == "baseplate":
        area("key", (-2.5, -3.5, 4.5), 620, 4.0, (1.0, 0.96, 0.88))
        area("fill", (3.0, -3.0, 2.5), 240, 5.0, (0.85, 0.92, 1.0))
        area("rim", (0.5, 2.5, 4.0), 600, 3.0, (1.0, 0.95, 0.85))
    elif setting == "dancehall":
        area("key", (-2.0, -3.5, 4.5), 480, 4.0, (1.0, 0.92, 0.8))
        area("fill", (3.0, -2.5, 2.5), 200, 5.0, (0.85, 0.9, 1.0))
        area("rim", (0.0, 2.5, 4.0), 500, 3.0, (1.0, 0.85, 0.7))
    elif setting == "gut":
        area("key", (-2.0, -2.5, 3.0), 330, 3.0, (1.0, 0.85, 0.72))
        area("fill", (2.5, -2.0, 1.5), 150, 4.0, (1.0, 0.7, 0.72))
        area("rim", (0.0, 3.0, 3.0), 450, 3.0, (1.0, 0.85, 0.7))
    else:
        area("key", (-2.5, -3.5, 4.0), 650, 3.0, (1.0, 0.95, 0.88))
        area("fill", (3.0, -3.0, 2.0), 220, 4.0, (0.85, 0.92, 1.0))
        area("rim", (0.5, 2.5, 3.5), 700, 2.0, (1.0, 0.9, 0.8))
    if setting == "space":
        area("rim2", (-2, 2, 2), 400, 2.0, (0.5, 0.6, 1.0))


def setup_render():
    sc = bpy.context.scene
    for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try:
            sc.render.engine = eng
            break
        except TypeError:
            continue
    sc.render.resolution_x, sc.render.resolution_y = W, H
    sc.render.resolution_percentage = 100
    sc.render.fps = FPS
    try:
        sc.view_settings.view_transform = "AgX"
        sc.view_settings.look = "AgX - Punchy"
    except TypeError:
        try:
            sc.view_settings.look = "Medium High Contrast"
        except TypeError:
            pass
    ee = sc.eevee
    for attr, val in (("taa_render_samples", JOB.get("samples", 24)), ("use_shadows", True), ("use_raytracing", True),
                      ("use_gtao", True), ("use_soft_shadows", True)):
        if hasattr(ee, attr):
            try:
                setattr(ee, attr, val)
            except (TypeError, AttributeError):
                pass
    sc.render.image_settings.file_format = "JPEG"
    sc.render.image_settings.quality = 92
    sc.render.film_transparent = False


# ---- poses over time -------------------------------------------------------------------------------------------------------
def ease(u):
    u = min(max(u, 0.0), 1.0)
    return u * u * (3 - 2 * u)


def animate(c, actor, frames, env, talk, stand_z):
    """Keyframe one character for the whole scene. env: the voice's loudness per frame (0..1); talk: whether it speaks."""
    action = actor.get("action", "talk")
    x0, x1 = actor.get("x0", 0.0), actor.get("x1", 0.0)
    face = actor.get("face", "happy")
    blink_at = set()
    t = rnd.uniform(0.6, 1.6)
    while t * FPS < frames:
        blink_at.update(range(int(t * FPS), int(t * FPS) + 4))
        t += rnd.uniform(2.0, 3.8)
    for f in range(frames):
        t = f / FPS
        root, pivot = c["root"], c["pivot"]
        u = ease(t / max(frames / FPS * 0.6, 0.1))
        moving = x0 != x1 and t < frames / FPS * 0.6
        x = x0 + (x1 - x0) * u
        bob = 0.02 * math.sin(2 * math.pi * 1.2 * t)
        z = stand_z
        sx = sz = 1.0
        rot_y = 0.03 * math.sin(2 * math.pi * 0.6 * t)
        rot_z = 0.0
        if moving:
            hop = abs(math.sin(2 * math.pi * 2.2 * t))
            z += 0.12 * hop
            rot_y = 0.12 * math.sin(2 * math.pi * 2.2 * t)
        if action == "jump" or action == "cheer":
            k = (t % 1.0)
            h = max(0.0, math.sin(math.pi * min(k / 0.6, 1.0))) if k < 0.6 else 0.0
            z += (0.5 if action == "jump" else 0.25) * h
            squash = 1 - 0.12 * max(0.0, math.cos(math.pi * min(k / 0.6, 1.0))) if k < 0.12 or k > 0.55 else 1.0
            sz, sx = squash, 1 / max(squash, 0.5) ** 0.5
        elif action == "dance":
            st = actor.get("style", "cool")
            amp = {"cool": 0.8, "neat": 0.55, "chaos": 1.5}.get(st, 1.0)
            fr = JOB.get("bpm", 120) / 120.0 * (1.35 if st == "chaos" else 1.0)     # one sway every two beats at 120 bpm
            ph = 0.0 if st == "neat" else actor.get("who", 0) * 1.1
            rot_y = 0.25 * amp * math.sin(2 * math.pi * fr * t + ph)
            z += 0.06 * amp * abs(math.sin(2 * math.pi * fr * 2 * t + ph))
            if st == "chaos":
                rot_z = 0.9 * math.sin(2 * math.pi * fr * 0.5 * t + ph)
        elif action == "spin":
            rot_z = 2 * math.pi * ease((t % 1.5) / 1.0)
        elif action == "think":
            rot_y = 0.12
        root.location = (x, actor.get("y", 0.0), z + bob * (0 if moving else 1) + (c.get("stand", stand_z) - stand_z))
        root.keyframe_insert("location", frame=f + 1)
        pivot.rotation_euler = (0, rot_y, rot_z)
        pivot.scale = (sx, sx, sz)
        pivot.keyframe_insert("rotation_euler", frame=f + 1)
        pivot.keyframe_insert("scale", frame=f + 1)
        # the arms
        for sh, side in c["arms"]:
            # (raise, forward): raise lifts the arm (0 = straight out, -1 = hanging, 1.6 = up), forward swings it to the camera
            if action == "wave" and side == 1:
                ang = (1.6, 0.25 + 0.35 * math.sin(2 * math.pi * 2.2 * t))
            elif action == "cheer" or (action == "jump" and z > stand_z + 0.15):
                ang = (1.5 + 0.2 * math.sin(2 * math.pi * 3 * t), 0.15)
            elif action == "point" and side == 1:
                ang = (0.15, 0.95)
            elif action == "think" and side == 1:
                ang = (1.1, 1.35)
            elif action == "dance":
                st = actor.get("style", "cool")
                fr = JOB.get("bpm", 120) / 120.0 * (1.35 if st == "chaos" else 1.0)
                ph = 0.0 if st == "neat" else actor.get("who", 0) * 1.1
                big = {"cool": 0.8, "neat": 0.5, "chaos": 1.3}.get(st, 1.0)
                ang = (0.3 + 0.9 * big * math.sin(2 * math.pi * fr * 1.5 * t + ph + (0 if side > 0 else math.pi)), 0.3)
            elif talk and env[f] > 0.05 and action in ("talk", "idle"):
                g = max(0.0, math.sin(2 * math.pi * 0.9 * t + (0 if side > 0 else 1.7)))
                ang = (-0.6 + 0.8 * g, 0.2 + 0.7 * g)
            elif moving:
                ang = (-0.7, 0.5 * math.sin(2 * math.pi * 2.2 * t + (0 if side > 0 else math.pi)))
            else:
                ang = (-0.95 + 0.05 * math.sin(2 * math.pi * 0.8 * t), 0.1)
            raise_, forward = ang
            sh.rotation_euler = (0, -side * raise_, -side * forward)
            sh.keyframe_insert("rotation_euler", frame=f + 1)
        if c.get("tail") is not None:     # a cat's tail sways
            c["tail"].rotation_euler = (0.2 * math.sin(2 * math.pi * 0.8 * t + 1), 0, 0.55 * math.sin(2 * math.pi * 1.1 * t))
            c["tail"].keyframe_insert("rotation_euler", frame=f + 1)
        # blink, eyebrows and the mouth
        er = c["er"]
        for lid in c["lids"]:
            closed = f in blink_at
            lid.location = (0, 0, 0.0 if closed else er * 1.05)
            lid.scale = (er * 1.12, er * 0.95, er * 1.14) if closed else (er * 1.08, er * 0.9, er * 0.06)
            lid.keyframe_insert("location", frame=f + 1)
            lid.keyframe_insert("scale", frame=f + 1)
        for e, brow, side in c["eyes"]:
            lift = {"surprised": 0.06, "excited": 0.04, "sad": 0.0, "angry": -0.02, "thinking": 0.03}.get(face, 0.015)
            tilt = {"sad": -0.35, "angry": 0.4, "thinking": 0.25 if side > 0 else -0.1}.get(face, 0.0) * side
            if f == 0:
                c.setdefault("brow_z", {})[side] = brow.location.z
            brow.location.z = c["brow_z"][side] + lift * c["size"] + (0.015 * env[f] if talk else 0)
            brow.rotation_euler = (0, tilt, 0)
            brow.keyframe_insert("location", frame=f + 1)
            brow.keyframe_insert("rotation_euler", frame=f + 1)
        m = c["mouth"]
        openness = env[f] if talk else (0.0 if face != "surprised" else 0.5)
        shown = openness > 0.12
        m.scale = (1.0 + 0.15 * openness, 1.0, (0.35 + 1.5 * openness) if shown else 0.001)
        m.keyframe_insert("scale", frame=f + 1)
        happy = face in ("happy", "excited", "thinking")
        c["smile"].scale = (1.0, 1.0, 1.0) if (not shown and happy) else (0.6, 1.0, 0.001) if not shown else (0.001, 0.001, 0.001)
        c["smile"].keyframe_insert("scale", frame=f + 1)


# ---- effects ---------------------------------------------------------------------------------------------------------------
def effect(kind, frames, stand_z):
    if kind == "sparkle":
        star = mat("sparkle", (1.0, 0.9, 0.5), emit=12.0)
        for k in range(26):
            s = sphere("sparkle", (rnd.uniform(-1.6, 1.6), rnd.uniform(-0.6, 0.8), stand_z + rnd.uniform(0.3, 2.4)), (0.025,) * 3, star,
                       segs=8, rings=6, sub=0)
            ph = rnd.uniform(0, 6.28)
            for f in range(0, frames, 3):
                k2 = max(0.0, math.sin(f / FPS * 4 + ph))
                s.scale = (0.03 * k2 + 0.001,) * 3
                s.keyframe_insert("scale", frame=f + 1)
    elif kind == "confetti":
        cols = [(1, 0.3, 0.4), (0.3, 0.7, 1), (1, 0.85, 0.2), (0.4, 0.9, 0.5), (0.85, 0.4, 1)]
        mats = [mat(f"conf{i}", c, rough=0.4, emit=0.5) for i, c in enumerate(cols)]
        for k in range(70):
            bpy.ops.mesh.primitive_plane_add(size=0.06)
            p = bpy.context.active_object
            p.data.materials.append(rnd.choice(mats))
            x, y, z0, sp = rnd.uniform(-1.8, 1.8), rnd.uniform(-0.8, 1.0), rnd.uniform(2.5, 5), rnd.uniform(0.6, 1.2)
            spin = rnd.uniform(3, 8)
            for f in range(0, frames, 2):
                t = f / FPS
                p.location = (x + 0.1 * math.sin(t * 2 + k), y, z0 - sp * t)
                p.rotation_euler = (t * spin, t * spin * 0.7, t)
                p.keyframe_insert("location", frame=f + 1)
                p.keyframe_insert("rotation_euler", frame=f + 1)


# ---- the scene -------------------------------------------------------------------------------------------------------------
def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    setup_render()
    scene = JOB["scene"]
    frames = int(JOB["frames"])
    stand_z = place(scene.get("setting", "kitchen"))
    lights(scene.get("setting", "kitchen"))
    cast = JOB["characters"]
    actors = scene["actors"]
    spots = {"left": -0.85, "center": 0.0, "right": 0.85, "offleft": -2.6, "offright": 2.6}
    made = []
    for a in actors:
        x0 = a["x"] if "x" in a else spots.get(a.get("from", "center"), 0.0)
        x1 = a["x"] if "x" in a else spots.get(a.get("to", a.get("from", "center")), 0.0)
        c = character(cast[a["who"]], x0)
        if "y" in a:                        # a second row, or a raised platform at the back for the teacher
            c["root"].location.y = a["y"]
            if a.get("platform"):
                box("platform", (x0, a["y"], stand_z + 0.12), (1.1, 1.0, 0.24), mat("platform", (0.5, 0.33, 0.2), rough=0.5, coat=0.3), bevel=0.03)
                c["stand"] = stand_z + 0.24
        a["x0"], a["x1"] = x0, x1
        a["y"] = a.get("y", 0.0)
        made.append((c, a))
    env = JOB.get("envelope") or [0.0] * frames
    env = (env + [0.0] * frames)[:frames]
    for c, a in made:
        animate(c, a, frames, env, scene.get("speaker", -1) == a["who"] or (scene.get("speaker", -1) == -1 and len(made) == 1), stand_z)
    effect(scene.get("effect", "none"), frames, stand_z)
    # the camera: wide, close-up on the speaker, a slow push in, or a gentle orbit
    cam_data = bpy.data.cameras.new("cam")
    cam_data.lens = 50
    cam = bpy.data.objects.new("cam", cam_data)
    bpy.context.collection.objects.link(cam)
    bpy.context.scene.camera = cam
    speaker = next((c for c, a in made if a["who"] == scene.get("speaker", -1)), made[0][0])
    focus = speaker["root"]
    cam_data.dof.use_dof = True
    cam_data.dof.focus_object = speaker["pivot"]
    cam_data.dof.aperture_fstop = 2.2
    kind = scene.get("camera", "push_in")
    for f in range(0, frames, 2):
        t = f / max(frames - 1, 1)
        fx = focus.location.x if kind == "closeup" else sum(c["root"].location.x for c, _ in made) / len(made)
        fz = stand_z + (1.55 if scene.get("setting") == "dancehall" and kind in ("wide", "push_in") else 0.85 if scene.get("setting") in ("baseplate", "night_plate") else 0.78)
        if kind == "closeup":
            dist, height = 3.4, 0.12      # close, but the whole head (a broccoli's crown, a beet's leaves) stays in the frame
        elif kind == "wide":
            dist, height = 4.4 + 1.5 * min(len(made) - 1, 3), 0.35
        elif kind == "orbit":
            dist, height = 3.4 + 1.4 * (len(made) - 1), 0.3
        else:   # push_in
            dist, height = 3.6 + 1.5 * (len(made) - 1) - 0.9 * ease(t), 0.3 - 0.1 * ease(t)
        ang = (0.35 * math.sin(math.pi * t) if kind == "orbit" else 0.0)
        cam.location = (fx + dist * math.sin(ang), -dist * math.cos(ang), fz + height)
        target = Vector((fx, 0.0, fz))
        cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
        cam.keyframe_insert("location", frame=f + 1)
        cam.keyframe_insert("rotation_euler", frame=f + 1)
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = 1, frames
    out = JOB["out_dir"]
    os.makedirs(out, exist_ok=True)
    only = JOB.get("only_frame")
    if only:
        sc.frame_set(int(only))
        sc.render.filepath = os.path.join(out, "still.jpg")
        bpy.ops.render.render(write_still=True)
    else:
        sc.render.filepath = os.path.join(out, "f_")
        bpy.ops.render.render(animation=True)


main()
