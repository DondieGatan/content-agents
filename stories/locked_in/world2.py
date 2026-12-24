"""Runs inside Blender (loaded by part 2 and later): the realistic look of "In this town, nobody is locked in".
Real people (app/blender/story/human.py), a night street with wet asphalt, brick houses with lit windows, trees, sodium lamps, fog, and the
iron gate at the edge of Openbrook with its glowing red lock. Original designs; no logos."""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
_path = os.path.join(HERE, "world.py")
exec(compile(open(_path, encoding="utf-8").read(), _path, "exec"))          # base, cinema, the old helpers (shoot, pull, moon_fill ...)
_path = os.path.join(ENGINE_DIR, "human.py")
exec(compile(open(_path, encoding="utf-8").read(), _path, "exec"))          # the motion rig and the realistic bodies
_path = os.path.join(ENGINE_DIR, "roblox.py")
exec(compile(open(_path, encoding="utf-8").read(), _path, "exec"))          # Roblox avatars on that rig (person, face_real)

CAST.update({
    "JAY": dict(shirt=(232, 120, 44), pants=(46, 66, 108), hair=(70, 46, 32), style="crop", outfit="hoodie", sleeves=True, shoes=(228, 228, 224),
                eyes=(70, 118, 168), extra="backpack", pack=(58, 104, 186), build="teen", height=0.96, skin=(234, 190, 152)),
    "MAE": dict(shirt=(90, 176, 190), pants=(64, 68, 108), hair=(42, 28, 30), style="long", outfit="stripe", sleeves=True, skin=(214, 164, 124),
                build="woman", height=0.93, eyes=(84, 58, 36), shoes=(210, 210, 206)),
    "OTTO": dict(shirt=(170, 86, 76), pants=(60, 64, 82), hair=(204, 204, 210), style="bald", outfit="vest", sleeves=True, skin=(236, 190, 152),
                 extra="glasses", build="elder", height=1.0, shoes=(50, 44, 40)),
    "LIV": dict(shirt=(232, 192, 76), pants=(56, 74, 112), hair=(112, 64, 38), style="bob", outfit="dress", skin=(190, 138, 100), build="woman",
                height=0.94, eyes=(50, 36, 24), shoes=(120, 70, 60)),
    "BRAM": dict(shirt=(64, 120, 86), pants=(56, 52, 48), hair=(26, 20, 18), style="curly", outfit="jacket", sleeves=True, skin=(140, 96, 66),
                 extra="headphones", build="man", height=1.05, shoes=(30, 30, 34)),
    "SUNNY": dict(shirt=(240, 228, 222), pants=(190, 76, 88), hair=(146, 88, 48), style="beanie", cap=(214, 96, 58), outfit="scarf", sleeves=True,
                  build="kid", height=0.78, shoes=(230, 230, 226)),
    "ROSA": dict(shirt=(116, 88, 184), pants=(46, 50, 76), hair=(40, 28, 24), style="bun", outfit="overall", sleeves=True, skin=(214, 160, 118),
                 build="woman", height=0.95, shoes=(60, 50, 50)),
    "MOM": dict(shirt=(176, 66, 104), pants=(56, 56, 92), hair=(108, 62, 36), style="long", outfit="jacket", sleeves=True, skin=(236, 192, 154),
                eyes=(96, 62, 36), build="woman", height=0.97, shoes=(60, 40, 44)),
})
NEIGHBOURS = ("OTTO", "MAE", "LIV", "BRAM", "SUNNY", "ROSA")
GATE_Y = 0.0                                  # the gate stands across the road here; the town is at y < 0
LOCK_AT = (0.0, -0.22, 1.55)                  # where the big lock hangs


# ---- materials -------------------------------------------------------------------------------------------------------------------
def _ramp(nt, stops):
    n = nt.nodes.new("ShaderNodeValToRGB")
    cr = n.color_ramp
    cr.elements[0].position, cr.elements[0].color = stops[0][0], (*lin(stops[0][1]), 1.0)
    cr.elements[1].position, cr.elements[1].color = stops[-1][0], (*lin(stops[-1][1]), 1.0)
    for pos, rgb in stops[1:-1]:
        e = cr.elements.new(pos)
        e.color = (*lin(rgb), 1.0)
    return n


def _scalar_ramp(nt, lo, hi, a=0.35, b=0.65):
    n = nt.nodes.new("ShaderNodeMapRange")
    n.inputs["From Min"].default_value, n.inputs["From Max"].default_value = a, b
    n.inputs["To Min"].default_value, n.inputs["To Max"].default_value = lo, hi
    return n


def asphalt():
    if "asphalt" in MATS:
        return MATS["asphalt"]
    m = bpy.data.materials.new("asphalt")
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes.get("Principled BSDF")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n1 = nt.nodes.new("ShaderNodeTexNoise")
    n1.inputs["Scale"].default_value, n1.inputs["Detail"].default_value = 14.0, 7.0
    nt.links.new(tc.outputs["Object"], n1.inputs["Vector"])
    col = _ramp(nt, [(0.3, (16, 17, 22)), (0.7, (34, 36, 44))])
    nt.links.new(n1.outputs["Fac"], col.inputs["Fac"])
    nt.links.new(col.outputs["Color"], p.inputs["Base Color"])
    n2 = nt.nodes.new("ShaderNodeTexNoise")                                     # wet patches
    n2.inputs["Scale"].default_value, n2.inputs["Detail"].default_value = 0.55, 3.0
    nt.links.new(tc.outputs["Object"], n2.inputs["Vector"])
    wet = _scalar_ramp(nt, 0.16, 0.72, 0.4, 0.6)
    nt.links.new(n2.outputs["Fac"], wet.inputs["Value"])
    nt.links.new(wet.outputs["Result"], p.inputs["Roughness"])
    vo = nt.nodes.new("ShaderNodeTexVoronoi")                                   # aggregate
    vo.inputs["Scale"].default_value = 260.0
    nt.links.new(tc.outputs["Object"], vo.inputs["Vector"])
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value, bp.inputs["Distance"].default_value = 0.18, 0.01
    nt.links.new(vo.outputs["Distance"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], p.inputs["Normal"])
    MATS["asphalt"] = m
    return m


def brick_mat(name, c1, c2, mortar=(70, 66, 64), scale=2.3, rough=0.85):
    if name in MATS:
        return MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes.get("Principled BSDF")
    p.inputs["Roughness"].default_value = rough
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Rotation"].default_value = (PI / 2, 0, 0)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    bk = nt.nodes.new("ShaderNodeTexBrick")
    bk.inputs["Color1"].default_value, bk.inputs["Color2"].default_value = (*lin(c1), 1), (*lin(c2), 1)
    bk.inputs["Mortar"].default_value = (*lin(mortar), 1)
    bk.inputs["Scale"].default_value = scale
    bk.inputs["Mortar Size"].default_value = 0.012
    bk.inputs["Brick Width"].default_value, bk.inputs["Row Height"].default_value = 0.5, 0.15
    nt.links.new(mp.outputs["Vector"], bk.inputs["Vector"])
    nt.links.new(bk.outputs["Color"], p.inputs["Base Color"])
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value, bp.inputs["Distance"].default_value = 0.6, 0.01
    nt.links.new(bk.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], p.inputs["Normal"])
    MATS[name] = m
    return m


def paving():
    return brick_mat("paving", (92, 92, 100), (74, 76, 84), mortar=(30, 30, 36), scale=1.0, rough=0.5)


def grass_mat():
    return fab("grass", (22, 38, 30), rough=0.95, bump=0.8, scale=700.0, var=0.35)


def glow_window(name="winglow", rgb=(255, 184, 96), power=3.0):
    return mat(name, rgb, emit=power, coat=0)


# ---- the town --------------------------------------------------------------------------------------------------------------------
def prism_roof(w, d, h, rise, material, parent):
    """A gabled roof (ridge along x) over a w by d house whose walls end at height h."""
    ox, oy = 0.18, 0.22
    v = [(-w / 2 - ox, -d / 2 - oy, h), (w / 2 + ox, -d / 2 - oy, h), (w / 2 + ox, d / 2 + oy, h), (-w / 2 - ox, d / 2 + oy, h),
         (-w / 2 - ox, 0, h + rise), (w / 2 + ox, 0, h + rise)]
    f = [(0, 1, 5, 4), (2, 3, 4, 5), (0, 4, 3), (1, 2, 5)]
    me = bpy.data.meshes.new("roof")
    me.from_pydata(v, [], f)
    me.update()
    o = bpy.data.objects.new("roof", me)
    bpy.context.collection.objects.link(o)
    sol = o.modifiers.new("sol", "SOLIDIFY")
    sol.thickness = 0.12
    link(o, material, parent)
    return o


def house_real(x, y, w, d, h, wall1, wall2, roof, face=0.0, lit=2, door_x=0.0, name="h", lights=True):
    """A brick house with a pitched roof, a chimney, a panelled door with a porch lamp, and lit windows. Faces -y (rotate with face)."""
    g = empty((x, y, 0))
    g.rotation_euler = (0, 0, face)
    brick = brick_mat("brick_%s" % name, wall1, wall2)
    box((0, 0, h / 2), (w, d, h), brick, 0.01, g)
    box((0, -d / 2 - 0.02, 0.18), (w + 0.1, 0.1, 0.36), fab("plinth", (84, 84, 92), rough=0.85, bump=0.3), 0.01, g)          # the stone base
    roof_m = fab("roofslate%d" % roof[0], roof, rough=0.7, bump=0.5, scale=260.0, stretch=(1, 4, 1))
    prism_roof(w, d, h, 0.55 * w * 0.5 + 0.3, roof_m, g)
    box((w * 0.28, d * 0.1, h + 0.7), (0.4, 0.4, 0.9), brick, 0.01, g)                                                      # the chimney
    trim = fab("trim", (190, 188, 182), rough=0.6)
    # the door
    dw = 0.95
    door = fab("door%d" % wall1[0], tone(wall1, 0.55), rough=0.55, bump=0.2, coat=0.2)
    box((door_x, -d / 2 - 0.04, 1.05), (dw + 0.16, 0.08, 2.15), trim, 0.012, g)
    box((door_x, -d / 2 - 0.08, 1.02), (dw, 0.05, 2.04), door, 0.012, g)
    for dz in (0.55, 1.5):
        box((door_x, -d / 2 - 0.11, dz), (dw - 0.3, 0.02, 0.62), fab("panel%d" % wall1[0], tone(wall1, 0.45), rough=0.6), 0.01, g)
    sphere((door_x + dw / 2 - 0.12, -d / 2 - 0.13, 1.0), (0.035, 0.03, 0.035), fab("brass", (214, 170, 80), rough=0.25, metal=1.0), g, 10)
    box((door_x, -d / 2 - 0.4, 0.07), (dw + 0.5, 0.7, 0.14), fab("step", (96, 96, 104), rough=0.8, bump=0.3), 0.01, g)
    lamp = mat("porch", (255, 196, 120), emit=6.0, coat=0)
    box((door_x + dw / 2 + 0.4, -d / 2 - 0.12, 2.0), (0.14, 0.12, 0.2), lamp, 0.03, g)
    if lights:
        light("POINT", (x + 0, y - d / 2 - 0.5, 1.9), 20, (1.0, 0.72, 0.42), shadow_soft_size=0.25).data.use_shadow = False
    # windows
    win = glow_window("winglow%d" % (lit % 3), (255, 190 - 14 * (lit % 3), 100 + 10 * (lit % 3)), 2.2)
    for wx in (-w * 0.3, w * 0.3):
        if abs(wx - door_x) < 1.0:
            continue
        for wz in (1.2, h - 1.0) if h > 3.0 else (1.25,):
            box((wx, -d / 2 - 0.03, wz), (0.95, 0.08, 1.25), trim, 0.012, g)
            box((wx, -d / 2 - 0.07, wz), (0.8, 0.03, 1.1), win, 0.01, g)
            box((wx, -d / 2 - 0.1, wz), (0.03, 0.02, 1.1), trim, 0.004, g)
            box((wx, -d / 2 - 0.1, wz), (0.8, 0.02, 0.03), trim, 0.004, g)
            if lit % 2:
                box((wx - 0.28, -d / 2 - 0.095, wz), (0.2, 0.02, 1.08), fab("curt%d" % lit, (140, 40, 50), rough=0.9), 0.01, g)
    return g


def tree_real(x, y, h=4.5, lean=0.0, dead=False):
    bark = fab("bark", (44, 34, 30), rough=0.95, bump=0.8, scale=60.0, stretch=(1, 1, 0.2))
    g = empty((x, y, 0))
    cone((0, 0, h * 0.4), 0.22, 0.1, h * 0.8, bark, parent=g, verts=10)
    if dead:
        for k in range(6):
            a = rnd.uniform(0, 2 * PI)
            br = empty((0, 0, h * rnd.uniform(0.45, 0.8)), g)
            br.rotation_euler = (0, rnd.uniform(0.6, 1.1), a)
            cone((0, 0, 0.9), 0.07, 0.015, 1.8, bark, parent=br, verts=6)
        return g
    leaf = fab("foliage", (16, 44, 40), rough=0.9, bump=0.7, scale=40.0, var=0.4)
    for k in range(7):
        a = rnd.uniform(0, 2 * PI)
        r = rnd.uniform(0.3, 1.2)
        sphere((r * math.cos(a), r * math.sin(a), h * 0.8 + rnd.uniform(-0.2, 1.4)), (rnd.uniform(0.9, 1.5),) * 2 + (rnd.uniform(0.7, 1.1),), leaf, g, 10)
    return g


def hedge(x, y, w, d=0.7, h=0.8):
    box((x, y, h / 2), (w, d, h), fab("hedge", (18, 46, 34), rough=0.95, bump=0.9, scale=90.0, var=0.4), 0.18)


def road(y0, y1, width=7.0):
    """Asphalt, kerbs, pavements, and grass on both sides."""
    mid = (y0 + y1) / 2
    box((0, mid, -0.03), (width, y1 - y0, 0.06), asphalt(), 0)
    kerb = fab("kerb", (96, 96, 104), rough=0.7, bump=0.3)
    for s in (-1, 1):
        box((s * (width / 2 + 0.08), mid, 0.06), (0.16, y1 - y0, 0.18), kerb, 0.02)
        box((s * (width / 2 + 1.35), mid, 0.03), (2.4, y1 - y0, 0.12), paving(), 0)
        box((s * 25, mid, -0.12), (40, y1 - y0, 0.2), grass_mat(), 0)
    for k in range(int((y1 - y0) / 4.5) + 1):                                         # the dashed centre line
        yy = y0 + 2.0 + k * 4.5
        if yy < y1:
            box((0, yy, 0.002), (0.12, 2.2, 0.01), mat("paint", (200, 180, 90), rough=0.6, coat=0), 0)


def lamp_real(x, y, side=1, power=1500, shadow=False, height=3.6):
    """A street lamp with a curved arm, a warm sodium bulb and a spot light on the road."""
    pole = fab("pole", (24, 26, 34), rough=0.45, metal=0.7)
    cyl((x, y, height / 2), 0.045, height, pole)
    arm = box((x - side * 0.5, y, height + 0.03), (1.1, 0.07, 0.07), pole, 0.02)
    box((x - side * 1.0, y, height - 0.03), (0.42, 0.2, 0.09), pole, 0.03)
    bulb = mat("sodium%d" % len(LAMPS), (255, 190, 104), emit=9.0, coat=0)
    box((x - side * 1.0, y, height - 0.1), (0.34, 0.16, 0.05), bulb, 0.02)
    lt = light("SPOT", (x - side * 1.0, y, height - 0.12), power, (1.0, 0.72, 0.4), target=(x - side * 1.0, y, 0.0), spot_size=2.0, spot_blend=0.9,
               shadow_soft_size=0.15)
    lt.data.use_shadow = shadow
    lamp = {"bulb": bulb, "light": lt, "power": power}
    LAMPS.append(lamp)
    return lamp


def moon_light(power=1000):
    """The moon: a big pale disc and a cool light that rakes the whole street from the left and above."""
    sphere((-14, 80, 36), (3.2, 0.6, 3.2), mat("moondisc", (238, 242, 255), emit=4.0, coat=0))
    star = mat("starlight", (255, 255, 255), emit=5.0, coat=0)
    for _ in range(140):
        sphere((rnd.uniform(-70, 70), rnd.uniform(70, 100), rnd.uniform(8, 60)), (0.12,) * 3, star, segs=6)
    light("AREA", (-9, 6, 14), power, (0.56, 0.68, 1.0), size=14.0, target=(0, 0, 0))


def town(length=44.0):
    """The whole of Openbrook's last street: from y = -length up to the gate at y = 0, with the dark road beyond it."""
    night_world((8, 14, 44), 0.55, 0.0 if os.environ.get("DBG_NOFOG") else 0.0042, (22, 32, 72))
    for attr, val in (("taa_render_samples", 24), ("volumetric_samples", 40), ("volumetric_end", 110.0)):
        try:
            setattr(bpy.context.scene.eevee, attr, val)
        except (AttributeError, TypeError):
            pass
    moon_light()
    road(-length, 80.0)
    lamps = []
    for k in range(7):
        y = -4.5 - k * 6.5
        lamps.append(lamp_real(-3.9, y, side=-1))
        lamps.append(lamp_real(3.9, y - 3.2, side=1))
    walls = (((150, 70, 56), (128, 58, 48), (60, 62, 74)), ((176, 150, 120), (150, 126, 100), (70, 74, 96)), ((120, 62, 52), (96, 50, 44), (54, 56, 66)),
             ((182, 120, 84), (154, 100, 70), (66, 62, 80)), ((140, 144, 150), (118, 122, 130), (74, 54, 60)))
    k = 0
    y = -6.0
    while y > -length:
        for side in (-1, 1):
            w1, w2, rf = walls[k % 5]
            yy = y - (3.0 if side > 0 else 0.0)
            house_real(side * 10.4, yy, 6.0 + 0.8 * (k % 3), 5.5, 3.4 + 0.5 * (k % 2), w1, w2, rf, face=PI / 2 if side < 0 else -PI / 2, lit=k + (side > 0),
                       door_x=-1.0 + 0.5 * (k % 3), name="w%d" % (k % 5), lights=y > -26)
            hedge(side * 6.9, yy + 1.6, 3.0)
            k += 1
        y -= 6.5
    for yy in (-5, -13, -21, -30, -38):
        tree_real(-7.2, yy - 2.5, 5.0)
        tree_real(7.4, yy - 5.5, 5.4)
    for yy in (() if os.environ.get("DBG_NOTREE") else (8, 16, 27, 38, 52)):                                                      # beyond the gate: nothing but bare trees and the dark
        tree_real(-8.5, yy, 5.5, dead=True)
        tree_real(9.5, yy + 4, 5.0, dead=True)
    for _ in range(0):
        pass
    return lamps


# ---- the gate and the lock -------------------------------------------------------------------------------------------------------
def gate_real():
    """Two iron gates meeting at the middle of the road, with stone pillars and a sign. Returns the hinges, the chain and the lock parts."""
    stone = brick_mat("pillarbrick", (120, 112, 106), (100, 94, 90), mortar=(60, 58, 58), scale=3.0)
    iron = fab("iron", (14, 14, 18), rough=0.42, metal=0.85, bump=0.25, scale=200.0)
    for x in (-3.75, 3.75):
        box((x, 0, 1.9), (0.9, 0.9, 3.8), stone, 0.02)
        box((x, 0, 3.9), (1.1, 1.1, 0.2), fab("cap", (110, 108, 114), rough=0.7, bump=0.3), 0.02)
        box((x, 0, 4.15), (0.5, 0.5, 0.3), mat("pillarlamp", (255, 190, 110), emit=4.0, coat=0), 0.05)
        light("POINT", (x, -0.9, 3.9), 120, (1.0, 0.72, 0.42), shadow_soft_size=0.2).data.use_shadow = False
    box((0, 0, 4.0), (6.6, 0.55, 0.5), fab("beam", (104, 102, 108), rough=0.7, bump=0.3), 0.02)
    text3d("OPENBROOK", 0.36, (236, 226, 200), 0.6, None, (0, -0.3, 4.0))
    hinges = []
    for side in (-1, 1):
        hinge = empty((side * 3.35, 0, 0))
        wsign = -side                                                                        # the leaf reaches toward the middle
        for z in (0.2, 1.3, 2.9):
            box((wsign * 1.62, 0, z), (3.24, 0.07, 0.09), iron, 0.01, hinge)
        for i in range(17):
            bx = wsign * (0.1 + i * 0.195)
            cyl((bx, 0, 1.55), 0.016, 3.1, iron, parent=hinge, verts=8)
            cone((bx, 0, 3.15), 0.034, 0.0, 0.14, iron, parent=hinge, verts=8)
        box((wsign * 3.22, 0, 1.55), (0.1, 0.09, 3.1), iron, 0.01, hinge)
        for k in range(3):
            ring((wsign * (1.0 + 1.0 * k), 0, 2.0), 0.28, 0.012, iron, rot=(PI / 2, 0, 0), parent=hinge)                    # a scroll of iron
        hinges.append((hinge, side))
    # the chain and the lock
    lock = empty(LOCK_AT)
    glow = mat("lockglow", RED, emit=3.2, rough=0.3, coat=0)
    steel = fab("steel", (150, 154, 164), rough=0.32, metal=1.0, bump=0.06, scale=500.0)
    body = box((0, 0, 0), (0.5, 0.2, 0.44), steel, 0.07, lock, segs=5)
    box((0, -0.105, 0), (0.42, 0.02, 0.36), fab("plate", (60, 62, 70), rough=0.4, metal=0.9), 0.04, lock)
    key_hole = sphere((0, -0.122, 0.04), (0.035, 0.012, 0.035), glow, lock, 14)
    cyl((0, -0.122, -0.04), 0.012, 0.09, glow, rot=(PI / 2, 0, 0), parent=lock, verts=8)
    name_txt = text3d("JAY", 0.12, RED, 3.0, lock, (0, -0.128, -0.14))
    name_txt.rotation_euler = (PI / 2, 0, 0)
    shackle = empty((0.15, 0, 0.21), lock)                                              # the shackle swings round its right foot
    ring((-0.15, 0, 0.11), 0.15, 0.032, steel, rot=(PI / 2, 0, 0), parent=shackle)
    for x in (0.0, -0.3):
        pass
    links = []
    for k in range(4):
        ring((0.15 * (k + 1) + 0.2, 0, 0), 0.05, 0.012, steel, rot=(PI / 2 * (k % 2), 0, 0), parent=lock)
        ring((-0.15 * (k + 1) - 0.2, 0, 0), 0.05, 0.012, steel, rot=(PI / 2 * (k % 2), 0, 0), parent=lock)
    red = light("POINT", (LOCK_AT[0], LOCK_AT[1] - 0.8, LOCK_AT[2]), 140, (1.0, 0.12, 0.16), shadow_soft_size=0.3)
    red.data.use_shadow = False
    return {"hinges": hinges, "lock": lock, "shackle": shackle, "glow": glow, "red": red, "body": body}


def lock_state(parts, f, glow=1.0, open_=0.0, drop=0.0):
    """Keyframe the lock: glow 0..1, open_ 0 shut .. 1 open (the shackle lifts and swings), drop 0..1 (the lock falls and swings)."""
    p = parts["glow"].node_tree.nodes.get("Principled BSDF")
    p.inputs["Emission Strength"].default_value = 3.2 * glow
    p.inputs["Emission Strength"].keyframe_insert("default_value", frame=f)
    parts["red"].data.energy = 70 * glow
    parts["red"].data.keyframe_insert("energy", frame=f)
    key(parts["shackle"], f, loc=(0.15, 0, 0.21 + 0.1 * open_), rot=(0, 0, -1.1 * open_))
    key(parts["lock"], f, loc=(LOCK_AT[0], LOCK_AT[1], LOCK_AT[2] - 1.35 * drop * drop), rot=(0.6 * drop, 0, 0.35 * drop))


def gates_open(parts, f, amount):
    """0 shut .. 1 wide open (the leaves swing out, away from the town)."""
    for hinge, side in parts["hinges"]:
        key(hinge, f, rot=(0, 0, -side * 1.5 * amount))


def key_prop(hand):
    """A real key in Jay's hand: a round bow, a long steel blade and teeth."""
    steel = fab("keysteel", (178, 182, 192), rough=0.28, metal=1.0)
    k = empty((0, -0.02, -0.1), hand)
    k.rotation_euler = (0.2, 0, 0)
    ring((0, 0, -0.02), 0.022, 0.006, steel, rot=(0, PI / 2, 0), parent=k)
    box((0, 0, -0.08), (0.008, 0.012, 0.09), steel, 0.002, k)
    for z in (-0.1, -0.12):
        box((0.0, -0.012 if z > -0.11 else 0.012, z), (0.008, 0.016, 0.014), steel, 0.002, k)
    glow = mat("keyglow", (255, 60, 70), emit=2.0, coat=0)
    sphere((0, 0, -0.02), (0.008, 0.008, 0.008), glow, k, 8)
    return k
