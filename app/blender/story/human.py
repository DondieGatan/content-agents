"""Runs inside Blender (loaded by a story's world after base.py): third-generation, realistic people.

Real proportions (about 7.5 heads tall), lofted organic bodies (torso, thighs, calves, arms, neck, fingers), a sculpted head with a
nose, lips, ears, brow ridge and cheekbones, real eyes (a sclera / iris / pupil shader, a glossy cornea and moving eyelids), brows,
strand-style hair, skin that scatters light, fabric with weave and folds, and a walk and run that are driven by the distance the person
travels so the feet do not slide. Original designs; no logos.

    CAST["JAY"] = dict(shirt=.., pants=.., hair=.., style="crop", outfit="hoodie", skin=.., eyes=.., shoes=.., build="teen", height=0.95)
    c = person("JAY");  move(c, f, x, y, face, t, dist=s, gait="walk");  face_real(c, f, t, openness=.3, glad=.5)
"""

import bmesh

H_LEG, H_THIGH, H_SHIN, H_ANKLE = 0.88, 0.41, 0.40, 0.07          # hip height, thigh, shin and ankle height
TORSO_TOP = 0.56                                                    # neck pivot above the pelvis
HEAD_Z = 0.065                                                      # the chin above the neck pivot
UPPER, FORE, HAND = 0.29, 0.26, 0.17

# the head's front surface (head frame: z up from the chin): z, half width, front y, back y
HEAD = [(0.000, 0.030, -0.066, -0.022), (0.012, 0.046, -0.078, -0.004), (0.035, 0.066, -0.085, 0.036), (0.065, 0.077, -0.087, 0.072),
        (0.100, 0.081, -0.088, 0.096), (0.140, 0.082, -0.089, 0.107), (0.180, 0.080, -0.091, 0.108), (0.208, 0.071, -0.084, 0.101),
        (0.229, 0.054, -0.064, 0.084), (0.241, 0.030, -0.038, 0.056), (0.246, 0.010, -0.015, 0.030)]


def fs(z):
    """The head's front surface y at height z (head frame)."""
    for (z0, _, y0, _), (z1, _, y1, _) in zip(HEAD, HEAD[1:]):
        if z0 <= z <= z1:
            u = (z - z0) / (z1 - z0)
            return y0 + (y1 - y0) * u
    return HEAD[-1][2]


def hw(z):
    for (z0, w0, _, _), (z1, w1, _, _) in zip(HEAD, HEAD[1:]):
        if z0 <= z <= z1:
            return w0 + (w1 - w0) * (z - z0) / (z1 - z0)
    return 0.0


# ---- materials -------------------------------------------------------------------------------------------------------------------
def fab(name, rgb, rough=0.7, bump=0.0, scale=60.0, sheen=0.0, sss=0.0, metal=0.0, coat=0.0, var=0.0, stretch=(1, 1, 1), sss_rgb=None):
    """A physically based material with a procedural bump (weave, grain, pores) and a little colour variation."""
    if name in MATS:
        return MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes.get("Principled BSDF")
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    p.inputs["Coat Weight"].default_value = coat
    if sheen:
        p.inputs["Sheen Weight"].default_value = sheen
        p.inputs["Sheen Roughness"].default_value = 0.5
    if sss:
        p.inputs["Subsurface Weight"].default_value = sss
        p.inputs["Subsurface Scale"].default_value = 0.012
        p.inputs["Subsurface Radius"].default_value = sss_rgb or (1.0, 0.32, 0.18)
    base = (*lin(rgb), 1.0)
    p.inputs["Base Color"].default_value = base
    try:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = stretch
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
        if bump:
            nz = nt.nodes.new("ShaderNodeTexNoise")
            nz.inputs["Scale"].default_value = scale
            nz.inputs["Detail"].default_value = 5.0
            nz.inputs["Roughness"].default_value = 0.6
            nt.links.new(mp.outputs["Vector"], nz.inputs["Vector"])
            bp = nt.nodes.new("ShaderNodeBump")
            bp.inputs["Strength"].default_value = bump
            bp.inputs["Distance"].default_value = 0.01
            nt.links.new(nz.outputs["Fac"], bp.inputs["Height"])
            nt.links.new(bp.outputs["Normal"], p.inputs["Normal"])
        if var:
            nz2 = nt.nodes.new("ShaderNodeTexNoise")
            nz2.inputs["Scale"].default_value = 7.0
            nz2.inputs["Detail"].default_value = 3.0
            nt.links.new(tc.outputs["Object"], nz2.inputs["Vector"])
            mx = nt.nodes.new("ShaderNodeMix")
            mx.data_type = "RGBA"
            mx.blend_type = "MULTIPLY"
            mx.inputs["Factor"].default_value = var
            mx.inputs["A"].default_value = base
            nt.links.new(nz2.outputs["Color"], mx.inputs["B"])
            nt.links.new(mx.outputs["Result"], p.inputs["Base Color"])
    except Exception as exc:
        print("material detail skipped:", exc)
    MATS[name] = m
    return m


def eye_mat(iris):
    """A real eye: white sclera with faint veins, a dark limbal ring, an iris that is darker at the rim and lighter in the middle, a
    pupil; glossy like a wet cornea. Works in the eyeball's own space, so it turns with the eye."""
    name = "eye%d_%d_%d" % iris
    if name in MATS:
        return MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes.get("Principled BSDF")
    p.inputs["Roughness"].default_value = 0.12
    p.inputs["Coat Weight"].default_value = 1.0
    p.inputs["Coat Roughness"].default_value = 0.02
    geo = nt.nodes.new("ShaderNodeTexCoord")
    nrm = nt.nodes.new("ShaderNodeVectorMath")
    nrm.operation = "NORMALIZE"
    nt.links.new(geo.outputs["Object"], nrm.inputs[0])
    dot = nt.nodes.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    dot.inputs[1].default_value = (0, -1, 0)
    nt.links.new(nrm.outputs["Vector"], dot.inputs[0])
    ramp_n = nt.nodes.new("ShaderNodeValToRGB")
    cr = ramp_n.color_ramp
    stops = [(0.0, (238, 232, 228)), (0.80, (240, 232, 228)), (0.835, tone(iris, 0.30)), (0.86, tone(iris, 0.62)), (0.90, tone(iris, 1.0)),
             (0.945, tone(iris, 1.35)), (0.962, tone(iris, 0.8)), (0.972, (6, 5, 7)), (1.0, (4, 4, 6))]
    cr.elements[0].position, cr.elements[0].color = stops[0][0], (*lin(stops[0][1]), 1.0)
    cr.elements[1].position, cr.elements[1].color = stops[-1][0], (*lin(stops[-1][1]), 1.0)
    for pos, rgb in stops[1:-1]:
        el = cr.elements.new(pos)
        el.color = (*lin(rgb), 1.0)
    nt.links.new(dot.outputs["Value"], ramp_n.inputs["Fac"])
    nt.links.new(ramp_n.outputs["Color"], p.inputs["Base Color"])
    MATS[name] = m
    return m


def tone(rgb, k):
    return tuple(max(0, min(255, int(v * k))) for v in rgb)


# ---- shapes ----------------------------------------------------------------------------------------------------------------------
def loft(rings, material, parent=None, n=22, power=2.0, subsurf=1, caps=(True, True), displace=0.0, scale=0.1, name="loft"):
    """A smooth organic solid through rings: (z, half width x, half depth y, centre x, centre y)."""
    verts, faces = [], []
    e = 2.0 / power
    for (z, rx, ry, cx, cy) in rings:
        for j in range(n):
            a = 2 * PI * j / n
            c, s = math.cos(a), math.sin(a)
            verts.append((cx + rx * math.copysign(abs(c) ** e, c), cy + ry * math.copysign(abs(s) ** e, s), z))
    for i in range(len(rings) - 1):
        for j in range(n):
            a, b = i * n + j, i * n + (j + 1) % n
            faces.append((a, b, b + n, a + n))
    if caps[0]:
        verts.append((rings[0][3], rings[0][4], rings[0][0]))
        k = len(verts) - 1
        faces += [(k, (j + 1) % n, j) for j in range(n)]
    if caps[1]:
        verts.append((rings[-1][3], rings[-1][4], rings[-1][0]))
        k = len(verts) - 1
        last = (len(rings) - 1) * n
        faces += [(k, last + j, last + (j + 1) % n) for j in range(n)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    for p in me.polygons:
        p.use_smooth = True
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    if subsurf:
        sm = o.modifiers.new("s", "SUBSURF")
        sm.levels, sm.render_levels = 1, subsurf
    if displace:
        tex = bpy.data.textures.new("fold", "CLOUDS")
        tex.noise_scale = scale
        d = o.modifiers.new("d", "DISPLACE")
        d.texture, d.strength, d.mid_level = tex, displace, 0.5
    return link(o, material, parent)


def tube(a, b, ra, rb, material, parent=None, n=14, mid=None):
    """A tapered limb from point a to point b (parent frame), as a loft along the z axis; the caller points it with the parent."""
    L = (Vector(b) - Vector(a)).length
    return loft([(0, ra, ra, 0, 0), (-L * 0.5, (ra + rb) / 2 * (mid or 1.0), (ra + rb) / 2 * (mid or 1.0), 0, 0), (-L, rb, rb, 0, 0)], material, parent, n=n)


def blob(loc, scale, material, parent=None, rot=(0, 0, 0), segs=20):
    o = sphere(loc, scale, material, parent, segs)
    o.rotation_euler = rot
    return o


def slab(loc, size, material, parent=None, bevel=0.01, rot=(0, 0, 0)):
    o = box(loc, size, material, bevel, parent, segs=3)
    o.rotation_euler = rot
    return o


def ring(loc, major, minor, material, rot=(0, 0, 0), parent=None):
    bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor, location=loc, rotation=rot, major_segments=32, minor_segments=10)
    o = bpy.context.active_object
    for p in o.data.polygons:
        p.use_smooth = True
    return link(o, material, parent)


def lock(points, radius, material, parent):
    """One strand-like lock of hair: a tapered tube through control points (head frame)."""
    cu = bpy.data.curves.new("hl", "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth, cu.bevel_resolution, cu.resolution_u = radius, 1, 4
    cu.use_fill_caps = True
    sp = cu.splines.new("NURBS")
    sp.points.add(len(points) - 1)
    n = len(points)
    for i, (p, co) in enumerate(zip(sp.points, points)):
        p.co = (co[0], co[1], co[2], 1.0)
        p.radius = 1.0 - 0.8 * i / max(n - 1, 1)
    sp.order_u = min(4, n)
    sp.use_endpoint_u = True
    o = bpy.data.objects.new("hl", cu)
    bpy.context.collection.objects.link(o)
    cu.materials.append(material)
    o.parent = parent
    return o


# ---- the person ------------------------------------------------------------------------------------------------------------------
BUILDS = {   # shoulder, waist, hip, limb thickness, chest depth
    "teen": (1.0, 0.94, 0.98, 0.92, 0.95), "man": (1.1, 1.05, 1.0, 1.08, 1.05), "woman": (0.9, 0.86, 1.08, 0.9, 0.92),
    "elder": (1.0, 1.12, 1.0, 0.98, 1.05), "kid": (0.82, 0.9, 0.85, 0.8, 0.9)}


def person(name):
    s = CAST[name]
    sh_k, wa_k, hi_k, lm_k, ch_k = BUILDS[s.get("build", "man")]
    skin_rgb = s.get("skin", (236, 190, 150))
    skin = fab("skin%d_%d_%d" % skin_rgb, skin_rgb, rough=0.48, bump=0.12, scale=420.0, sss=0.35, var=0.18, coat=0.04)
    lip = fab("lip%d" % skin_rgb[0], (min(255, skin_rgb[0] - 12), int(skin_rgb[1] * 0.74), int(skin_rgb[2] * 0.74)), rough=0.38, sss=0.2, coat=0.15)
    shade = fab("sh%d_%d_%d" % skin_rgb, tone(skin_rgb, 0.8), rough=0.6)
    shirt_rgb, pants_rgb = s["shirt"], s["pants"]
    cloth = lambda n, rgb, **k: fab("%s%s_%d_%d_%d" % (name, n, *rgb), rgb, rough=k.pop("rough", 0.8), bump=k.pop("bump", 0.12),
                                    scale=k.pop("scale", 900.0), sheen=k.pop("sheen", 0.4), var=k.pop("var", 0.1), **k)
    shirt, shirt_d = cloth("s", shirt_rgb), cloth("sd", tone(shirt_rgb, 0.72))
    pants = cloth("p", pants_rgb, bump=0.18, scale=700.0, stretch=(1, 1, 2.4))
    pants_d = cloth("pd", tone(pants_rgb, 0.7))
    shoe = fab(name + "shoe", s.get("shoes", tone(pants_rgb, 0.45)), rough=0.5, bump=0.1, scale=300.0, coat=0.2)
    sole = fab("sole", (232, 230, 224), rough=0.6, bump=0.05, scale=200.0)
    white = fab("white", (240, 240, 236), rough=0.4)
    hair_rgb = s["hair"]
    hair = fab(name + "hair%d_%d_%d" % hair_rgb, hair_rgb, rough=0.5, bump=0.25, scale=900.0, stretch=(1, 1, 0.1), sheen=0.15, coat=0.04, var=0.35)
    ink = fab("ink", (20, 18, 20), rough=0.3, coat=0.4)
    root = empty()
    root.scale = (s.get("height", 1.0),) * 3
    body = empty((0, 0, H_LEG), root)

    # legs
    legs = []
    lt = lm_k
    for side in (-1, 1):
        hip = empty((side * 0.088 * hi_k, 0, 0), body)
        loft([(0.04, 0.092 * lt, 0.098 * lt, 0, 0.004), (-0.05, 0.095 * lt, 0.1 * lt, 0, 0.006), (-0.2, 0.078 * lt, 0.083 * lt, 0, 0.004),
              (-H_THIGH, 0.056 * lt, 0.058 * lt, 0, 0)], pants, hip, displace=0.006, scale=0.1)
        knee = empty((0, 0, -H_THIGH), hip)
        blob((0, 0, 0), (0.057 * lt,) * 3, pants, knee, segs=16)
        loft([(0, 0.056 * lt, 0.058 * lt, 0, 0), (-0.1, 0.06 * lt, 0.066 * lt, 0, 0.012), (-0.28, 0.048 * lt, 0.05 * lt, 0, 0.004),
              (-H_SHIN + 0.02, 0.043 * lt, 0.045 * lt, 0, 0)], pants, knee, displace=0.006, scale=0.1)
        loft([(-H_SHIN + 0.035, 0.05 * lt, 0.052 * lt, 0, 0), (-H_SHIN + 0.0, 0.052 * lt, 0.055 * lt, 0, 0)], pants_d, knee, subsurf=0)
        ankle = empty((0, 0, -H_SHIN), knee)
        loft([(0.06, 0.044, 0.048, 0, 0.008), (0.0, 0.046, 0.05, 0, 0.012), (-0.035, 0.046, 0.054, 0, 0.0)], shoe, ankle)                    # the ankle and shoe collar
        slab((0, -0.045, -0.03), (0.092, 0.25, 0.06), shoe, ankle, 0.025)                                                                      # the sneaker body
        blob((0, -0.15, -0.028), (0.048, 0.062, 0.036), shoe, ankle, segs=14)                                                                   # the toe box
        slab((0, -0.04, -0.062), (0.098, 0.275, 0.018), sole, ankle, 0.008)                                                                    # the white sole
        blob((0, -0.168, -0.04), (0.042, 0.028, 0.02), white, ankle, segs=10)                                                                   # the toe cap
        for k in range(3):                                                                                                                      # laces
            slab((0, -0.065 - 0.028 * k, 0.003), (0.05, 0.007, 0.006), white, ankle, 0.002)
        legs.append((hip, knee, ankle, side))

    # torso
    chest = empty((0, 0, 0), body)
    dress = s.get("outfit") == "dress"
    sw, ww, cd = 0.178 * sh_k, 0.128 * wa_k, ch_k
    long_sleeve = bool(s.get("sleeves"))
    loft([(-0.085, 0.118 * hi_k, 0.088, 0, 0), (-0.02, 0.15 * hi_k, 0.1, 0, 0), (0.07, 0.15 * hi_k, 0.098, 0, 0), (0.115, 0.146 * hi_k, 0.095, 0, 0)], pants, body, power=2.2, displace=0.004, scale=0.1)
    loft([(0.085, 0.15 * hi_k, 0.098 * cd, 0, 0), (0.13, 0.147 * hi_k, 0.094 * cd, 0, 0), (0.22, ww, 0.084 * cd, 0, 0), (0.37, 0.148 * sh_k, 0.097 * cd, 0, -0.004),
          (0.48, sw, 0.098 * cd, 0, -0.002), (0.535, sw - 0.012, 0.085 * cd, 0, 0.004), (0.572, 0.085, 0.062, 0, 0.006), (0.592, 0.055, 0.052, 0, 0.004)],
         shirt, chest, power=2.2, displace=0.006, scale=0.12, subsurf=2, caps=(False, True))
    neck = empty((0, 0, TORSO_TOP), chest)
    loft([(-0.03, 0.05, 0.05, 0, 0.004), (0.045, 0.043, 0.044, 0, 0.0), (0.09, 0.042, 0.046, 0, -0.006)], skin, neck)
    arms = []
    for side in (-1, 1):
        shd = empty((side * (sw - 0.012), 0, 0.485), chest)
        blob((0, 0, 0), (0.062 * lm_k,) * 3, shirt, shd, segs=18)
        loft([(0, 0.056 * lm_k, 0.056 * lm_k, 0, 0), (-0.1, 0.05 * lm_k, 0.05 * lm_k, 0, 0), (-UPPER, 0.041 * lm_k, 0.042 * lm_k, 0, 0)],
             shirt if long_sleeve else shirt, shd, displace=0.005, scale=0.09)
        el = empty((0, 0, -UPPER), shd)
        blob((0, 0, 0), (0.043 * lm_k,) * 3, shirt if long_sleeve else skin, el, segs=14)
        loft([(0, 0.041 * lm_k, 0.042 * lm_k, 0, 0), (-0.09, 0.043 * lm_k, 0.045 * lm_k, 0, 0.004), (-FORE, 0.03, 0.032, 0, 0)],
             shirt if long_sleeve else skin, el, displace=0.004 if long_sleeve else 0.0, scale=0.09)
        if long_sleeve:
            loft([(-FORE + 0.045, 0.034, 0.036, 0, 0), (-FORE + 0.0, 0.036, 0.038, 0, 0)], shirt_d, el, subsurf=0)                            # the cuff
        hand = empty((0, 0, -FORE), el)
        slab((0, -0.004, -0.045), (0.03, 0.078, 0.088), skin, hand, 0.012)                                                                     # the palm
        for fy_, flen in ((-0.028, 0.068), (-0.0095, 0.074), (0.0095, 0.07), (0.028, 0.056)):                                                   # index .. little finger
            fj = empty((0, fy_ - 0.004, -0.088), hand)
            loft([(0, 0.0095, 0.0095, 0, 0), (-flen * 0.5, 0.0088, 0.0088, 0, 0), (-flen, 0.0075, 0.0075, 0, 0)], skin, fj, n=10, subsurf=1)
        thumb = empty((0, -0.04, -0.03), hand)
        thumb.rotation_euler = (-0.35, 0, 0)
        loft([(0, 0.011, 0.011, 0, 0), (-0.03, 0.0095, 0.0095, 0, 0), (-0.058, 0.0082, 0.0082, 0, 0)], skin, thumb, n=10)
        shd.rotation_mode = "ZXY"
        arms.append((shd, el, hand, side))

    # clothes on top
    outfit = s.get("outfit")
    fy = -0.095 * cd
    if outfit == "hoodie":
        loft([(0.5, 0.098, 0.07, 0, 0.045), (0.585, 0.105, 0.075, 0, 0.05), (0.64, 0.085, 0.06, 0, 0.05)], shirt_d, chest, subsurf=1, displace=0.01, scale=0.06)   # the hood
        slab((0, fy - 0.004, 0.14), (0.2, 0.03, 0.1), shirt_d, chest, 0.02)                                                                       # the pouch pocket
        for side in (-1, 1):
            slab((side * 0.04, fy - 0.003, 0.4), (0.008, 0.01, 0.14), white, chest, 0.003)
    elif outfit == "jacket":
        slab((0, fy - 0.003, 0.3), (0.012, 0.008, 0.5), cloth("zip", tone(shirt_rgb, 0.45)), chest, 0.003)
        for side in (-1, 1):
            c = slab((side * 0.06, fy - 0.006, 0.55), (0.085, 0.02, 0.07), shirt_d, chest, 0.012)
            c.rotation_euler = (0, side * 0.5, 0)
            slab((side * 0.1, fy - 0.004, 0.14), (0.07, 0.014, 0.07), shirt_d, chest, 0.01)
    elif outfit == "stripe":
        for z in (0.12, 0.2, 0.28, 0.36, 0.44):
            loft([(z, sw * 0.8 + 0.001 * z, 0.096 * cd, 0, 0), (z + 0.03, sw * 0.8 + 0.001 * z, 0.096 * cd, 0, 0)], white, chest, subsurf=0, caps=(False, False)).scale = (1.012, 1.012, 1)
    elif outfit == "overall":
        denim = cloth("bib", pants_rgb, bump=0.5, scale=520.0)
        slab((0, fy - 0.004, 0.19), (0.2, 0.012, 0.26), denim, chest, 0.01)
        for side in (-1, 1):
            slab((side * 0.075, fy - 0.004, 0.45), (0.025, 0.012, 0.2), denim, chest, 0.006)
    elif outfit == "apron":
        slab((0, fy - 0.004, 0.2), (0.28, 0.012, 0.4), fab("apron", (70, 140, 90), rough=0.8, bump=0.3), chest, 0.01)
    elif outfit == "vest":
        vest = cloth("vest", pants_rgb)
        loft([(0.1, 0.156 * hi_k, 0.103 * cd, 0, 0), (0.22, ww + 0.012, 0.092 * cd, 0, 0), (0.37, 0.158 * sh_k, 0.105 * cd, 0, -0.004), (0.46, sw - 0.012, 0.106 * cd, 0, -0.002),
              (0.5, sw - 0.05, 0.095 * cd, 0, 0.0)], vest, chest, power=2.2, displace=0.005, scale=0.1, subsurf=2, caps=(False, False))
        for z in (0.15, 0.26, 0.37):
            blob((0, fy - 0.014, z), (0.009, 0.005, 0.009), ink, chest, segs=8)
    elif outfit == "suit":
        slab((0, fy - 0.005, 0.38), (0.05, 0.01, 0.3), cloth("tie", (190, 40, 60)), chest, 0.01)
    elif outfit == "dress":
        loft([(0.2, 0.13 * hi_k, 0.092, 0, 0), (-0.04, 0.17 * hi_k, 0.11, 0, 0), (-0.28, 0.22 * hi_k, 0.15, 0, 0)], shirt, body, power=2.1, displace=0.012, scale=0.14,
             subsurf=2, caps=(False, False))
    elif outfit == "scarf":
        ring((0, 0.004, 0.578), 0.065, 0.028, cloth("scarf", (214, 70, 70), bump=0.6), parent=chest)
        slab((0.05, fy - 0.01, 0.46), (0.05, 0.02, 0.22), cloth("scarf", (214, 70, 70), bump=0.6), chest, 0.012)
    extra = s.get("extra")
    if extra == "backpack":
        pk = s.get("pack", (60, 110, 190))
        pack = fab(name + "pack", pk, rough=0.55, bump=0.3, scale=300.0, sheen=0.3)
        slab((0, 0.15, 0.3), (0.26, 0.12, 0.34), pack, chest, 0.04)
        slab((0, 0.2, 0.2), (0.2, 0.04, 0.12), fab(name + "packd", tone(pk, 0.75), rough=0.55), chest, 0.02)
        for side in (-1, 1):
            slab((side * 0.095, -0.0, 0.34), (0.04, 0.2, 0.05), pack, chest, 0.015)
            slab((side * 0.095, -0.098, 0.2), (0.035, 0.014, 0.34), pack, chest, 0.012)

    # the head
    head = empty((0, 0, HEAD_Z), neck)
    rings = []
    for z, w, yf, yb in HEAD:
        rings.append((z, w, (yb - yf) / 2, 0, (yb + yf) / 2))
    skull = loft(rings, skin, head, n=28, power=2.3, subsurf=2)
    blob((0, fs(0.0) + 0.012, 0.012), (0.03, 0.026, 0.026), skin, head, segs=14)                                                  # the chin
    for side in (-1, 1):
        blob((side * 0.079, 0.066, 0.1), (0.0085, 0.016, 0.026), skin, head, rot=(0, 0, -side * 0.3), segs=12)                  # ears
        blob((side * 0.083, 0.066, 0.1), (0.0045, 0.009, 0.014), shade, head, segs=8)
    blob((0, fs(0.147) + 0.013, 0.147), (0.05, 0.013, 0.008), skin, head, segs=18)                                                   # the brow ridge
    nose_y = fs(0.09)
    blob((0, nose_y + 0.006, 0.104), (0.0065, 0.013, 0.022), skin, head, rot=(0.25, 0, 0), segs=12)                                 # the bridge
    blob((0, nose_y - 0.018, 0.077), (0.0125, 0.0135, 0.0115), skin, head, segs=14)                                                 # the tip
    for side in (-1, 1):
        blob((side * 0.0125, nose_y - 0.01, 0.072), (0.0085, 0.01, 0.0085), skin, head, segs=10)                                    # the wings
        blob((side * 0.007, nose_y - 0.026, 0.068), (0.0034, 0.004, 0.0024), ink, head, segs=6)                                     # the nostrils

    eye_rgb = s.get("eyes", (74, 52, 34))
    eye_m = eye_mat(eye_rgb)
    eyes, gazes, uplids, lowlids, brows = [], [], [], [], []
    for side in (-1, 1):
        ex, ez = side * 0.0345, 0.127
        ey = fs(ez) + 0.0075
        e = empty((ex, ey, ez), head)
        e.rotation_euler = (0, 0, -side * 0.06)
        gz = empty((0, 0, 0), e)
        ball = blob((0, 0, 0), (0.0122,) * 3, eye_m, gz, segs=32)
        up = empty((0, 0, 0), e)                                                                                                   # the upper lid hinges on the eye's centre
        lid = bpy.data.meshes.new("lid")
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=14, radius=0.0134)
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, 0), plane_no=(0, 0, 1), clear_outer=False, clear_inner=True)
        bm.to_mesh(lid)
        bm.free()
        for p in lid.polygons:
            p.use_smooth = True
        lo = bpy.data.objects.new("lid", lid)
        bpy.context.collection.objects.link(lo)
        lo.data.materials.append(skin)
        lo.parent = up
        lo.scale = (1.0, 1.0, 1.0)
        lw = bpy.data.objects.new("lid2", lid.copy())
        bpy.context.collection.objects.link(lw)
        lw.data.materials.append(skin)
        lw.rotation_euler = (PI, 0, 0)
        lw.scale = (1.0, 1.0, 1.0)
        low = empty((0, 0, 0), e)
        lw.parent = low
        eyes.append(e)
        gazes.append(gz)
        uplids.append(up)
        lowlids.append(low)
        bx = side * 0.036
        bz = 0.153
        b = empty((bx, fs(bz) + 0.003, bz), head)
        bro = blob((0, 0, 0), (0.024, 0.0065, 0.0058), fab(name + "brow", tone(hair_rgb, 0.8), rough=0.5, bump=0.3, scale=900.0), b, segs=12)
        blob((side * 0.015, 0.0, 0.0012), (0.011, 0.0058, 0.0052), fab(name + "brow", tone(hair_rgb, 0.8), rough=0.5), b, segs=10)
        brows.append(b)

    fm = fs(0.046)
    mouth = empty((0, fm, 0.043), head)
    upper = blob((0, 0.0, 0.007), (0.0235, 0.0085, 0.0062), lip, mouth, segs=18)
    lowerj = empty((0, 0, 0), mouth)
    lower = blob((0, 0.0, -0.0075), (0.021, 0.0085, 0.0072), lip, lowerj, segs=18)
    cavity = blob((0, 0.006, 0.0), (0.0185, 0.004, 0.0015), fab("cavity", (30, 6, 10), rough=0.5), mouth, segs=14)
    teeth = blob((0, 0.0045, 0.0045), (0.0155, 0.0028, 0.0045), fab("teeth", (238, 236, 228), rough=0.35), mouth, segs=12)
    tongue = blob((0, 0.007, -0.006), (0.011, 0.004, 0.003), fab("tongue", (210, 90, 100), rough=0.5), mouth, segs=10)
    corners = []
    for side in (-1, 1):
        cn = empty((side * 0.0235, 0.004, 0.0), mouth)
        blob((0, 0, 0), (0.0026,) * 3, lip, cn, segs=10)
        corners.append(cn)
    hairdo(s, hair, head, skin)
    if extra == "glasses":
        frame = fab("glassframe", (26, 24, 30), rough=0.3, metal=0.5)
        lens_m = bpy.data.materials.new("lensglass")
        lens_m.use_nodes = True
        lp = lens_m.node_tree.nodes.get("Principled BSDF")
        lp.inputs["Alpha"].default_value = 0.12
        lp.inputs["Roughness"].default_value = 0.05
        lens_m.surface_render_method = "BLENDED"
        for side in (-1, 1):
            ring((side * 0.0375, fs(0.127) - 0.012, 0.127), 0.03, 0.0026, frame, rot=(PI / 2, 0, 0), parent=head)
            blob((side * 0.0375, fs(0.127) - 0.012, 0.127), (0.03, 0.001, 0.027), lens_m, head, segs=18)
            slab((side * 0.082, 0.0, 0.125), (0.004, 0.17, 0.004), frame, head, 0.001)
        slab((0, fs(0.13) - 0.012, 0.133), (0.022, 0.004, 0.004), frame, head, 0.001)
    if extra == "headphones":
        pad = fab("pad", (34, 34, 42), rough=0.45, bump=0.1)
        for side in (-1, 1):
            slab((side * 0.095, 0.045, 0.125), (0.034, 0.075, 0.09), pad, head, 0.015)
        ring((0, 0.04, 0.125), 0.098, 0.006, pad, rot=(PI / 2, 0, 0), parent=head)

    return {"root": root, "body": body, "chest": chest, "neck": neck, "head": head, "legs": legs, "arms": arms, "eyes": eyes, "gaze": gazes,
            "uplid": uplids, "lowlid": lowlids, "brows": brows, "mouth": mouth, "jaw": lowerj, "corners": corners, "cavity": cavity, "teeth": teeth,
            "tongue": tongue, "upper": upper, "name": name, "fingers": [h for _, _, h, _ in arms],
            "blink": [rnd.uniform(0.4, 2.0) + k * rnd.uniform(2.2, 3.4) for k in range(8)], "height": s.get("height", 1.0)}


# ---- hair ------------------------------------------------------------------------------------------------------------------------
HC = (0.0, 0.012, 0.128)          # the middle of the skull (head frame)
HA = (0.088, 0.112, 0.126)        # its half sizes


def scalp(phi, theta, out=1.0):
    """A point on the skull: phi round from the front (0 front, +pi/2 the +x side, pi back), theta up from the horizon."""
    c = math.cos(theta)
    u = (math.sin(phi) * c, -math.cos(phi) * c, math.sin(theta))
    return (HC[0] + HA[0] * u[0] * out, HC[1] + HA[1] * u[1] * out, HC[2] + HA[2] * u[2] * out), u


def hairdo(s, hair, head, skin):
    style = s["style"]
    hair_rgb = s["hair"]
    cap_to = {"crop": 0.55, "spiky": 0.6, "long": 0.45, "bob": 0.4, "bun": 0.5, "curly": 0.7, "beanie": 9.9, "bald": 9.9, "side": 0.5}.get(style, 0.5)
    if style in ("bald",):
        for side in (-1, 1):                                              # grey tufts above the ears
            blob((side * 0.075, 0.05, 0.12), (0.016, 0.03, 0.04), hair, head, segs=10)
        return
    rr = random.Random(hash(s["shirt"]) & 0xffff)
    # a cap of hair over the skull, from the hairline up
    rings = []
    for k in range(9):
        th = math.radians(12 + k * 9.6)
        back = 0.055 * max(0.0, 1 - (th - math.radians(12)) / math.radians(50))
        z = HC[2] + HA[2] * math.sin(th) * 1.12
        w = HA[0] * math.cos(th) * 1.13
        d = HA[1] * math.cos(th) * 1.12 - back / 2
        rings.append((z, w, d, 0, HC[1] + back / 2))
    rings.append((HC[2] + HA[2] * 1.13, 0.012, 0.014, 0, HC[1]))
    if style == "beanie":
        cap_m = fab(s["shirt"] and "beanie%d" % s["cap"][0], s.get("cap", (210, 90, 60)), rough=0.9, bump=0.7, scale=380.0, sheen=0.7)
        rr_ = [(HC[2] + 0.0 + HA[2] * math.sin(math.radians(a)) * 1.12, HA[0] * math.cos(math.radians(a)) * 1.12, HA[1] * math.cos(math.radians(a)) * 1.12, 0, HC[1])
               for a in (20, 38, 56, 72, 84)]
        rr_.append((HC[2] + HA[2] * 1.14, 0.012, 0.012, 0, HC[1]))
        loft(rr_, cap_m, head, n=28, subsurf=2, displace=0.004, scale=0.03)
        ring((0, HC[1], HC[2] + HA[2] * math.sin(math.radians(20)) * 1.12), 0.1, 0.014, cap_m, parent=head).scale = (1, 1.1, 1)
        blob((0, HC[1], HC[2] + HA[2] * 1.18), (0.026, 0.026, 0.026), cap_m, head, segs=12)
        for side in (-1, 1):
            blob((side * 0.07, 0.0, 0.14), (0.02, 0.04, 0.05), hair, head, segs=10)
        return
    loft(rings[1:] if style in ("long", "bob") else rings, hair, head, n=28, power=2.3, subsurf=2, displace=0.002, scale=0.03)
    front_hair = style in ("crop", "spiky", "side", "bun", "long", "bob", "curly")
    if style in ("crop", "spiky", "side"):
        for _ in range(40):
            phi = rr.uniform(-2.5, 2.5)
            theta = rr.uniform(math.radians(45 if abs(phi) < 1.2 else 30), math.radians(86))
            p0, u = scalp(phi, theta, 1.07)
            up = 1.0 if style == "spiky" else 0.05
            L = rr.uniform(0.018, 0.032) if style != "spiky" else rr.uniform(0.05, 0.08)
            d = Vector((u[0] * 0.9, u[1] * 0.9, u[2] * 0.9 + up))
            d.normalize()
            pts = [p0, tuple(Vector(p0) + d * L * 0.4), tuple(Vector(p0) + d * L * 0.8 + Vector((0, 0, -0.008))), tuple(Vector(p0) + d * L + Vector((0, 0, -0.02)))]
            lock(pts, rr.uniform(0.014, 0.019), hair, head)
        if style != "spiky":
            for _ in range(14):                                                                 # a fringe that falls over the forehead
                phi = rr.uniform(-0.75, 0.75)
                p0, u = scalp(phi, math.radians(rr.uniform(52, 72)), 1.03)
                z_end = 0.208 - rr.uniform(0.0, 0.016) - abs(phi) * 0.02
                pts = [p0, (p0[0] * 1.02, p0[1] - 0.03, p0[2] + 0.004), (p0[0] * 1.06, fs(0.2) - 0.004, z_end + 0.02), (p0[0] * 1.08 + 0.008 * math.sin(phi * 3), fs(0.2) - 0.002, z_end)]
                lock(pts, rr.uniform(0.012, 0.016), hair, head)
    elif style == "curly":
        for _ in range(110):
            phi = rr.uniform(-3.1, 3.1)
            theta = rr.uniform(math.radians(15), math.radians(88))
            p0, u = scalp(phi, theta, 1.04)
            blob(p0, (rr.uniform(0.016, 0.024),) * 3, hair, head, segs=8)
    elif style in ("long", "bob", "bun"):
        L_end = {"long": -0.2, "bob": 0.03, "bun": 0.12}[style]
        if style != "bun":
            back = [(0.06, 0.095, 0.0, 0.017), (0.02, 0.105, 0.0, 0.026), (L_end + 0.03, 0.115, 0.0, 0.031), (L_end, 0.108, 0.0, 0.026)]
            rg = [(z, w if style == "long" else w - 0.005, 0.045, 0, 0.032) for z, w, _, _ in [(0.17, 0.088, 0, 0), (0.1, 0.098, 0, 0), (0.03, 0.098, 0, 0), (L_end + 0.02, 0.092, 0, 0), (L_end, 0.08, 0, 0)]]
            rg = [(0.17, 0.088, 0.085, 0, 0.026), (0.1, 0.098, 0.09, 0, 0.03), (0.03, 0.097, 0.082, 0, 0.034), (L_end + 0.04, 0.095, 0.07, 0, 0.04), (L_end, 0.085, 0.052, 0, 0.044)]
            loft(rg, hair, head, n=28, subsurf=2, caps=(True, False), displace=0.006, scale=0.06)
            for side in (-1, 1):                                                          # the hair that frames the face
                for q in range(6):
                    z0 = 0.2 - q * 0.004
                    pts = [(side * 0.07 + side * 0.004 * q, fs(0.17) + 0.015 - q * 0.003, z0), (side * 0.083 + side * 0.003 * q, fs(0.13) + 0.025, 0.12),
                           (side * 0.088, fs(0.08) + 0.04, 0.04), (side * (0.085 if style == "long" else 0.075), 0.03, (L_end + 0.04 if style == "long" else 0.02))]
                    lock(pts, 0.012, hair, head)
        else:
            blob((0, 0.07, 0.235), (0.05, 0.05, 0.045), hair, head, segs=16)
            ring((0, 0.07, 0.208), 0.045, 0.01, fab("bunband", (200, 70, 90), rough=0.6), parent=head)
        for _ in range(16):                                                              # a fringe
            phi = rr.uniform(-0.8, 0.8)
            p0, u = scalp(phi, math.radians(rr.uniform(48, 68)), 0.99)
            pts = [p0, (p0[0] + 0.01 * math.sin(phi) * 2, p0[1] - 0.04, p0[2] - 0.0), (p0[0] + 0.02 * math.sin(phi) * 3, fs(0.19) + 0.01, 0.2 - abs(phi) * 0.03),
                   (p0[0] + 0.03 * math.sin(phi) * 3, fs(0.17) + 0.012, 0.176 - abs(phi) * 0.03)]
            lock(pts, 0.011, hair, head)


# ---- faces -----------------------------------------------------------------------------------------------------------------------
def face_real(c, f, t, openness=0.0, wide=0.0, scared=0.0, gaze=0.0, glad=0.0, angry=0.0, sad=0.0, lids=0.0, gazey=0.0, smirk=0.0):
    """One frame of a face. openness: the mouth (talking); wide: surprised eyes; scared / sad: brows up in the middle; angry: brows down;
    glad: a smile and squinting cheeks; gaze: eyes left (-1) / right (+1); gazey: down (-1) / up (+1); lids: heavy-eyed (0..1)."""
    blink = any(0 <= t - b < 0.15 for b in c["blink"])
    shut = 1.0 if blink else 0.0
    openf = min(0.8, max(0.03, 0.46 + 0.3 * wide - 0.2 * glad - 0.3 * lids - 0.08 * angry + 0.05 * scared))
    for up, low in zip(c["uplid"], c["lowlid"]):
        key(up, f, rot=(-openf * (1 - shut), 0, 0))
        key(low, f, rot=(0.3 * (1 - shut) * (1 - 0.6 * glad) * (1 + 0.4 * wide), 0, 0))
    for i, g in enumerate(c["gaze"]):
        key(g, f, rot=(-0.28 * gazey, 0, 0.42 * gaze))
    for i, b in enumerate(c["brows"]):
        side = (-1, 1)[i]
        bz = 0.153 + 0.014 * wide + 0.004 * openness + 0.006 * (scared + sad) - 0.01 * angry - 0.004 * lids + 0.003 * glad
        key(b, f, loc=(side * 0.036, fs(bz) + 0.003, bz), rot=(0, side * (0.45 * (scared + sad) - 0.5 * angry), -side * (0.05 + 0.1 * (scared + sad) - 0.1 * angry)))
    talk = openness
    key(c["jaw"], f, loc=(0, 0, -0.016 * talk - 0.003 * wide - 0.002 * scared))
    key(c["cavity"], f, scale=(0.0185 * (1 + 0.15 * glad), 0.004, 0.0015 * (0.2 + 12.0 * talk + 0.6 * (wide + scared))))
    key(c["tongue"], f, loc=(0, 0.007, -0.005 - 0.008 * talk))
    key(c["upper"], f, loc=(0, 0.0, 0.007 + 0.001 * glad))
    for i, cn in enumerate(c["corners"]):
        side = (-1, 1)[i]
        lift = 0.0065 * glad + 0.0035 * smirk * (1 if side > 0 else 0.3) - 0.0045 * (sad + scared * 0.6 + angry * 0.3)
        key(cn, f, loc=(side * (0.0235 + 0.0035 * glad - 0.0025 * scared), 0.004, lift))


def shut_lids(c, f):
    for up in c["uplid"]:
        key(up, f, rot=(-0.05, 0, 0))


# ---- motion ----------------------------------------------------------------------------------------------------------------------
def wrap(a):
    return (a + PI) % (2 * PI) - PI


def bump(p, centre, width):
    return math.exp(-(wrap(p - centre) / width) ** 2)


REST3 = {1: (0.06, -0.07, -0.16), -1: (0.06, 0.07, -0.16)}      # the arm that hangs relaxed: (forward/back, out, elbow)
GAITS = {"walk": dict(cycle=1.25, hip=0.38, knee=0.62, arm=0.42, bob=0.014, lean=0.03, twist=0.07),
         "run": dict(cycle=2.3, hip=0.72, knee=1.25, arm=0.85, bob=0.04, lean=0.2, twist=0.14),
         "creep": dict(cycle=0.95, hip=0.3, knee=0.7, arm=0.2, bob=0.01, lean=0.12, twist=0.04)}


def move(c, f, x, y, face=0.0, t=0.0, dist=None, gait="walk", look=0.0, nod=0.0, tilt=0.0, arms=None, lean=0.0, mood=0.0, phase=0.0, crouch=0.0,
         shake=0.0, fingers=None, hip_shift=1.0):
    """One frame of a person: standing (dist None) or walking / running (dist = how far they have gone; the stride is tied to it, so the
    feet stay on the ground). arms: {side: (forward-back, out, elbow)} overrides; fingers: {side: curl 0..1}."""
    k = c["height"]
    breathe = math.sin(2.1 * t + phase)
    g = GAITS.get(gait, GAITS["walk"])
    moving = dist is not None
    p = 2 * PI * dist / (g["cycle"] * k) if moving else 0.0
    sway = math.sin(0.55 * t + phase)
    bz = H_LEG - 0.012 - 0.03 * crouch + (g["bob"] * math.cos(2 * p) if moving else 0.0) - (0.0 if moving else 0.003 * (1 + breathe))
    if moving and gait == "run":
        bz += 0.03 * abs(math.sin(p))
    lat = (-0.022 * math.cos(p) * hip_shift) if moving else (0.012 * sway * hip_shift)
    key(c["root"], f, loc=(x, y, 0), rot=(0, 0, face))
    pel = (-g["twist"] * math.sin(p) if moving else 0.015 * sway)
    key(c["body"], f, loc=(lat, 0, bz), rot=(0, (0.03 * math.cos(p) if moving else -0.02 * sway), pel))
    key(c["chest"], f, rot=((lean + g["lean"] * (1 if moving else 0) + 0.02 * breathe + 0.25 * crouch + 0.03 * mood) - 0.0, 0.03 * math.sin(p + 1) if moving else 0.0,
                            (g["twist"] * 1.5 * math.sin(p) if moving else -0.012 * sway)))
    key(c["neck"], f, rot=(nod - 0.5 * (lean + g["lean"] * (1 if moving else 0)) + 0.012 * breathe, tilt * 0.6 + 0.012 * math.sin(0.9 * t + phase), look))
    key(c["head"], f, rot=(0.0, tilt * 0.4, 0.0))
    for hip, knee, ankle, side in c["legs"]:
        ps = p + (0 if side > 0 else PI)
        if moving:
            th = -g["hip"] * math.sin(ps)
            kn = g["knee"] * max(0.0, math.cos(ps)) ** 1.3 + 0.1
            if gait == "run":
                kn += 0.3 * max(0.0, -math.cos(ps)) * 0 + 0.2
            foot = 0.5 * bump(ps, -PI / 2 + 0.1, 0.55) - 0.28 * bump(ps, PI / 2 - 0.05, 0.9) - (th + kn)
        else:
            th, kn = -0.02 + 0.015 * side * sway - 0.6 * crouch * 0 - 0.5 * crouch, 0.04 + 1.0 * crouch
            foot = -(th + kn)
        key(hip, f, rot=(th, 0.0, 0.03 * side))
        key(knee, f, rot=(kn, 0, 0))
        key(ankle, f, rot=(foot, 0, 0))
    for shd, el, hand, side in c["arms"]:
        ps = p + (0 if side > 0 else PI)
        tw = 0.0
        if arms and side in arms:
            rx, ry, er, *rest = arms[side]
            tw = rest[0] if rest else 0.0
        else:
            rx, ry, er = REST3[side]
            if moving:
                rx += g["arm"] * math.sin(ps)
                er += -0.25 - 0.45 * max(0.0, -math.sin(ps)) * (1.6 if gait == "run" else 1.0) - (0.5 if gait == "run" else 0)
            else:
                rx += 0.02 * breathe + 0.02 * sway * side
                er -= 0.05 * mood
        key(shd, f, rot=(rx, ry, tw))
        key(el, f, rot=(er, 0, 0))
        curl = (fingers or {}).get(side, 0.28 + 0.2 * mood)
        for fj in [fg for fg in hand.children if fg.type == "EMPTY"][:4]:
            key(fj, f, rot=(0, side * curl * 1.4, 0))


def arm_to(side, forward=-0.0, out=0.0, elbow=0.0):
    return {side: (forward, out, elbow)}


def hand_of(c, side):
    return [h for _, _, h, s in c["arms"] if s == side][0]


def wave_pose(t, start, stop, speed=8.0, side=1):
    """A friendly wave: the arm pose to pass as arms={side: ...}."""
    up = ease(min(max((t - start) / 0.35, 0.0), 1.0)) * (1 - ease(min(max((t - (stop - 0.3)) / 0.3, 0.0), 1.0)))
    wag = math.sin(speed * t)
    return mix(REST3[side], (-0.35, -side * (1.5 + 0.0), -1.9 + 0.35 * wag), up)


def ease(u):
    return u * u * (3 - 2 * u)


def path_at(points, s):
    """Where a person is after walking s along a polyline [(x, y), ...]: (x, y, heading)."""
    s = max(s, 0.0)
    for a, b in zip(points, points[1:]):
        d = math.hypot(b[0] - a[0], b[1] - a[1])
        if s <= d or (b is points[-1]):
            u = min(s / d, 1.0) if d else 0.0
            return a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u, math.atan2(b[0] - a[0], -(b[1] - a[1]))
        s -= d
    return points[-1][0], points[-1][1], 0.0
