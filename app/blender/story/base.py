"""Runs inside Blender (loaded by each story part): the jointed toys, the blocky avatars, the lights and cameras, and the render settings.
The job file is the argument after "--"."""
import os
import sys

ENGINE_DIR = os.path.dirname(os.path.abspath(ENGINE))   # ENGINE is this file's path, set by the part that loads it
TOYS = os.path.join(ENGINE_DIR, "toys.py")
JOB_PATH = sys.argv[sys.argv.index("--") + 1]
exec(compile(open(TOYS, encoding="utf-8").read().split("\ndef main():")[0], TOYS, "exec"))   # helpers only, not its shots

AVATAR = os.path.join(ENGINE_DIR, "avatar.py")
exec(compile(open(AVATAR, encoding="utf-8").read(), AVATAR, "exec"))

CAST.update({
    "MILO": dict(shirt=(246, 188, 36), pants=(42, 66, 110), hair=(78, 48, 30), style="spiky", outfit="hoodie", sleeves=True),
    "RIN": dict(shirt=(36, 172, 170), pants=(72, 58, 104), hair=(34, 22, 22), style="long", outfit="stripe", bow=(255, 92, 150)),
    "SHOP": dict(shirt=(236, 236, 230), pants=(96, 70, 48), hair=(40, 30, 26), style="cap", outfit="apron"),
    "BEE": dict(shirt=(232, 100, 60), pants=(50, 90, 70), hair=(180, 120, 50), style="long", outfit="overall"),
    "GRANDPA": dict(shirt=(150, 118, 86), pants=(70, 66, 62), hair=(206, 206, 210), style="spiky", outfit="vest", sleeves=True),
    "MAYOR": dict(shirt=(30, 30, 42), pants=(20, 20, 28), hair=(24, 20, 22), style="shades", outfit="suit", sleeves=True),
})

FONT = r"C:\Windows\Fonts\ariblk.ttf"


def text3d(body, size, colour, emit, parent=None, loc=(0, 0, 0)):
    cu = bpy.data.curves.new("n", "FONT")
    cu.body, cu.size, cu.align_x, cu.align_y, cu.extrude = body, size, "CENTER", "CENTER", 0.012
    if os.path.exists(FONT):
        cu.font = bpy.data.fonts.load(FONT, check_existing=True)
    o = bpy.data.objects.new("n", cu)
    bpy.context.collection.objects.link(o)
    cu.materials.append(mat("txt%d_%d_%d_%d" % (*colour, int(emit * 10)), colour, emit=emit))
    o.location, o.rotation_euler = loc, (PI / 2, 0, 0)
    if parent:
        o.parent = parent
    return o


def badge(frames, pos, steps, size=1.0):
    """The number over a head. steps: [(seconds, number)]; pos(t) -> where. Red at zero, gold above ten."""
    root, groups = empty(), {}
    for _, n in steps:
        if n in groups:
            continue
        g = empty((0, 0, 0), root)
        if n == 0:
            back, ink = mat("bred", (220, 30, 40), emit=0.9), (255, 255, 255)
        elif n > 10:
            back, ink = mat("bgold", (255, 204, 40), emit=0.12), (40, 24, 0)
        else:
            back, ink = mat("bdark", (22, 26, 44), rough=0.3), (255, 255, 255)
        box((0, 0, 0), (0.27 + 0.19 * len(str(n)), 0.09, 0.4), back, 0.13, g)
        text3d(str(n), 0.28, ink, 1.3 if n <= 10 else 0.0, g, (0, -0.062, 0))
        groups[n] = g
    for f in range(1, frames + 1):
        t = f / FPS
        now, since = steps[0][1], 9.0
        for k, (at, n) in enumerate(steps):
            if t >= at:
                now, since = n, (t - at if k else 9.0)
        pop = 1 + 0.45 * math.sin(PI * min(since / 0.28, 1.0))
        x, y, z = pos(t)
        key(root, f, loc=(x, y, z + 0.03 * math.sin(3 * t + x * 4)), scale=(size * pop,) * 3)
        for n, g in groups.items():
            key(g, f, scale=(1, 1, 1) if n == now else (0.001,) * 3)


def still_pos(x, y, z=2.0):
    return lambda t: (x, y, z)


def shut_eyes(c, f):
    for e in c["eyes"]:
        key(e, f, scale=(1.05, 1, 0.1))


def brows_up(c, f, amount):
    for i, b in enumerate(c["brows"]):
        side = (-1, 1)[i]
        x = side * 0.078
        key(b, f, loc=(x, front(x, 0.004), HZ + 0.1 + 0.055 * amount), rot=(0, -side * 0.18 * amount, math.asin(x / R)))


def sky(colour, strength):
    world = bpy.data.worlds.new("w")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (*lin(colour), 1)
    bg.inputs["Strength"].default_value = strength


def stars():
    sphere((2.4, 17, 8.4), (0.75, 0.2, 0.75), mat("moon", (255, 246, 216), emit=4.0))
    for _ in range(150):
        sphere((rnd.uniform(-12, 12), rnd.uniform(15, 22), rnd.uniform(1, 15)), (0.028,) * 3, mat("star", (255, 255, 255), emit=5.0), segs=6)


def tree(x, y):
    part((x, y, 0.7), (0.31, 0.31, 1.4), mat("trunk", (110, 70, 42), rough=0.6))
    leaves = mat("leaves", (70, 160, 80), rough=0.55, coat=0)
    for dx, dz, w, h in ((0, 1.75, 1.5, 0.75), (0, 2.35, 1.1, 0.5), (0, 2.75, 0.65, 0.35)):
        part((x + dx, y, dz), (w, min(w, 1.2), h), leaves, bevel=0.04)


def house(x, y, w, h, wall, roof, name, lit=False):
    box((x, y, h / 2), (w, 1.1, h), mat(name + "w", wall, rough=0.65), 0.05)
    cone((x, y, h + 0.42), w * 0.8, 0.0, 0.85, mat(name + "r", roof, rough=0.5), rot=(0, 0, PI / 4), verts=4, smooth=False)
    pane = mat("lit", (255, 208, 110), emit=2.4) if lit else mat("pane", (150, 208, 245), rough=0.1, coat=1.0)
    frame = mat("frame", (250, 250, 246), rough=0.5)
    box((x - w * 0.18, y - 0.57, 0.5), (0.42, 0.06, 1.0), mat("door", (120, 72, 44), rough=0.6), 0.03)
    for wx, wz in ((0.24, 0.62), (-0.2, 1.45), (0.24, 1.45)):
        if wz < h - 0.25:
            box((x + w * wx, y - 0.56, wz), (0.4, 0.04, 0.4), frame, 0.02)
            box((x + w * wx, y - 0.585, wz), (0.32, 0.02, 0.32), pane, 0.01)


def town():
    sky((140, 198, 255), 0.68)
    box((0, 8, -0.15), (60, 60, 0.3), mat("lawn", (116, 188, 92), rough=0.85, coat=0), 0)
    box((0, 0.6, 0.004), (14, 4.6, 0.02), mat("plaza", (214, 200, 176), rough=0.8, coat=0), 0)
    studs(-5.0, 5.0, -4.0, -1.85, 0.0, mat("lawn", (116, 188, 92)))
    studs(-5.0, 5.0, -1.55, 2.75, 0.014, mat("plaza", (214, 200, 176)))
    studs(-5.0, 5.0, 3.1, 4.0, 0.0, mat("lawn", (116, 188, 92)))
    for i, (x, w, h, wall, roof) in enumerate((
            (-2.9, 1.6, 2.0, (250, 150, 120), (150, 60, 60)), (-1.05, 1.7, 2.6, (255, 214, 110), (70, 110, 170)),
            (0.85, 1.6, 2.1, (140, 205, 240), (190, 80, 60)), (2.7, 1.7, 2.7, (190, 160, 235), (80, 70, 130)))):
        house(x, 5.0, w, h, wall, roof, "h%d" % i)
    for x, y in ((-3.9, 3.2), (3.9, 3.4), (-2.0, 8.5), (2.2, 9.0), (-5, 7), (5, 7.5)):
        tree(x, y)
    for x, y, z, r in ((-2.6, 14, 6.4, 0.9), (1.8, 15, 7.6, 1.1), (-0.4, 16, 9.2, 0.8)):
        for dx in (-0.8, 0, 0.8):
            sphere((x + dx * r, y, z + (0.25 * r if dx == 0 else 0)), (r * 0.8, 0.3, r * 0.5), mat("cloud", (255, 255, 255), emit=0.8))
    sun = light("SUN", (-4, -6, 8), 1.8, (1.0, 0.95, 0.85))
    sun.data.angle = 0.2
    light("AREA", (2.5, -4.0, 3.0), 60, (0.85, 0.9, 1.0))


def river():
    """Night over a river. A bank in front on the left (top at 0) and a wooden bridge at y=1.2 that breaks off at x=0.55."""
    sky((22, 34, 78), 0.9)
    stars()
    box((0, 8, -1.05), (60, 60, 0.3), mat("water", (20, 66, 120), rough=0.42, coat=0.2), 0)
    for _ in range(90):
        box((rnd.uniform(-4, 4), rnd.uniform(-3, 9), -0.89), (rnd.uniform(0.15, 0.5), 0.025, 0.01),
            mat("ripple", (120, 190, 250), emit=0.7), 0)
    bank = mat("bank", (44, 98, 66), rough=0.85, coat=0)
    box((-2.6, -1.4, -0.55), (3.2, 2.4, 1.1), bank, 0.12)
    box((-3.6, 1.2, -0.55), (2.4, 2.6, 1.1), bank, 0.12)
    box((0, 10.5, -0.6), (30, 3.0, 1.4), bank, 0.2)
    studs(-4.05, -1.15, -2.45, -0.35, 0.0, bank)
    studs(-4.65, -2.55, 0.05, 2.35, 0.0, bank)
    wood, dark = mat("plank", (160, 104, 60), rough=0.75, coat=0), mat("post", (104, 66, 40), rough=0.8, coat=0)
    x = -2.4
    while x < 0.5:
        box((x, 1.2, -0.07), (0.27, 1.15, 0.13), wood, 0.025)
        x += 0.3
    for x, tilt in ((0.78, 0.7), (1.05, 1.15)):                                  # planks hanging off the break
        o = box((x, 1.2 + (x - 0.9), -0.45 - (x - 0.7)), (0.27, 0.9, 0.1), wood, 0.025)
        o.rotation_euler = (0, tilt, 0.15)
    x = 2.0
    while x < 3.6:
        box((x, 1.2, -0.07), (0.27, 1.15, 0.13), wood, 0.025)
        x += 0.3
    for x in (-2.2, -1.2, -0.2, 0.45, 2.05, 3.0):
        for y in (0.68, 1.74):
            cyl((x, y, -0.35), 0.07, 1.25 if y > 1 else 0.75, dark)
    for x, w in ((-1.05, 2.5), (2.55, 1.2)):
        box((x, 1.76, 0.3), (w, 0.07, 0.08), dark, 0.02)
    for x, y in ((-3.8, 2.4), (3.4, 10.0), (-2.6, 10.4), (0.2, 10.8)):
        tree(x, y)
    light("AREA", (-3.0, -5.0, 4.5), 200, (0.6, 0.72, 1.0))
    light("AREA", (2.0, -3.5, 2.4), 70, (1.0, 0.86, 0.68), size=2.0)
    light("AREA", (2.0, 5.0, 4.0), 420, (0.5, 0.65, 1.0))


def lens(stop=2.8):
    cam = camera()
    cam.data.dof.aperture_fstop = stop
    return cam


def run():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try:
            sc.render.engine = eng
            break
        except TypeError:
            pass
    sc.render.resolution_x, sc.render.resolution_y = 720, 1280
    sc.render.fps = FPS
    try:
        sc.view_settings.view_transform, sc.view_settings.look = "AgX", "AgX - Medium High Contrast"
    except TypeError:
        pass
    for attr, val in (("taa_render_samples", 20), ("use_shadows", True), ("use_raytracing", True)):
        try:
            setattr(sc.eevee, attr, val)
        except (AttributeError, TypeError):
            pass
    sc.render.image_settings.file_format = "JPEG"
    sc.render.image_settings.quality = 93
    frames = int(JOB["frames"])
    env = (JOB.get("envelope") or []) + [0.0] * frames
    SHOTS[JOB["shot"]](frames, env[:frames], JOB["cues"])
    sc.frame_start, sc.frame_end = 1, frames
    os.makedirs(JOB["out_dir"], exist_ok=True)
    stills = JOB.get("only_frames")
    if stills:
        for n in stills:
            sc.frame_set(n)
            sc.render.filepath = os.path.join(JOB["out_dir"], "still_%04d.jpg" % n)
            bpy.ops.render.render(write_still=True)
    else:
        sc.render.filepath = os.path.join(JOB["out_dir"], "f_")
        bpy.ops.render.render(animation=True)
