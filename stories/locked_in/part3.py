"""Runs inside Blender: the eight shots of part 3, "In this town, nobody remembers" (the road beyond the gate and the old locks).
blender -b --factory-startup --python part3.py -- job.json"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
_path = os.path.join(HERE, "world2.py")
exec(compile(open(_path, encoding="utf-8").read(), _path, "exec"))   # the cast, the street, the gate, run()
import bmesh


# ---- the same three shapes as toys.py, made straight from mesh data: a street has thousands, and Blender's own "add" commands take minutes
def _solid(name, make, loc, material, parent, rot=(0, 0, 0), smooth=lambda p: True):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    make(bm)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = smooth(p)
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    o.location, o.rotation_euler = loc, rot
    return link(o, material, parent)


def box(loc, size, material, bevel=0.03, parent=None, segs=4):
    def make(bm):
        bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    o = _solid("box", make, loc, material, parent)
    if bevel:
        b = o.modifiers.new("b", "BEVEL")
        b.width, b.segments = bevel, segs
    return o


def sphere(loc, scale, material, parent=None, segs=20):
    o = _solid("ball", lambda bm: bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=max(8, segs // 2), radius=1.0), loc, material, parent)
    o.scale = scale
    return o


def cone(loc, r1, r2, depth, material, rot=(0, 0, 0), parent=None, verts=24, smooth=True):
    return _solid("cone", lambda bm: bmesh.ops.create_cone(bm, cap_ends=True, segments=verts, radius1=r1, radius2=r2, depth=depth), loc, material, parent, rot,
                  lambda p: smooth and len(p.vertices) == 4)

CROWD = (("OTTO", -2.4), ("MAE", -1.45), ("LIV", -0.5), ("BRAM", 0.5), ("SUNNY", 1.4), ("ROSA", 2.3))
ROWS = (("OTTO", "SUNNY", "MAE"), ("ROSA", "BRAM", "LIV"), ("NINA", "THEO", "IVY"), ("GUS", "WREN", "ABEL"), ("PIA", "HUGO", "FERN"), ("CLEO", "SAUL", "DOT"))
FIRST, GAP = 20.0, 3.4                       # where the row of locks starts beyond the gate, and the step between posts


def posed(frames):
    """The frames to pose: all of them, or only the few that a test picture needs (much quicker)."""
    return JOB.get("only_frames") or range(1, frames + 1)


def lit(target, key_at, key_power, rim_at, rim_power, red=None):
    """A soft cool key, a cold rim, and an optional red kicker (place, power)."""
    light("AREA", key_at, key_power, (0.66, 0.76, 1.0), size=3.0, target=target)
    light("AREA", rim_at, rim_power, (0.6, 0.72, 1.0), size=3.0, target=target)
    if red:
        light("AREA", red[0], red[1], (1.0, 0.14, 0.18), size=1.6, target=target)


def lip(env, f):
    return min(0.55, env[f - 1])


def beyond():
    """The town with its gate standing open and the lock on the ground, as part 2 left it."""
    town()
    parts = gate_real()
    gates_open(parts, 1, 1.0)
    lock_state(parts, 1, 0.0, open_=1.0, drop=1.0)
    star = mat("starlight", (255, 255, 255), emit=5.0, coat=0)
    for _ in range(110):                                                   # stars over the town too, for the shots that look back at it
        sphere((rnd.uniform(-60, 60), rnd.uniform(-90, -60), rnd.uniform(16, 70)), (0.13,) * 3, star, segs=6)


def hanging_lock(name, loc, scale=0.75, old=False, parent=None, shut=False, glow=0.0, turn=0.0):
    """A padlock with a name on its plate. Returns (root, the material of the name) so the name can light up."""
    g = empty(loc, parent)
    g.scale, g.rotation_euler = (scale,) * 3, (0, 0, turn)
    steel = fab("rustred", (112, 54, 30), rough=0.92, bump=0.9, scale=70.0, var=0.5) if old else fab("oldsteel", (120, 122, 130), rough=0.5, metal=0.8, bump=0.3, scale=160.0)
    plate = fab("rustplate", (62, 36, 26), rough=0.9, bump=0.6, scale=90.0) if old else fab("oldplate", (44, 46, 54), rough=0.5, metal=0.7)
    box((0, 0, 0), (0.56, 0.2, 0.44), steel, 0.07, g, segs=5)
    box((0, -0.105, 0), (0.48, 0.02, 0.34), plate, 0.04, g)
    shackle = empty((0.15, 0, 0.21 if shut else 0.29), g)
    shackle.rotation_euler = (0, 0, 0 if shut else -0.9)
    ring((-0.15, 0, 0.11), 0.15, 0.032, steel, rot=(PI / 2, 0, 0), parent=shackle)
    txt = text3d(name, 0.13 if len(name) > 4 else 0.15, RED, 1.0, g, (0, -0.122, 0.0))
    own = bpy.data.materials.new("name_" + name)
    own.use_nodes = True
    p = own.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value = p.inputs["Emission Color"].default_value = (*lin(RED), 1.0)
    p.inputs["Emission Strength"].default_value = glow
    txt.data.materials.clear()
    txt.data.materials.append(own)
    return g, p


def shine(p, f, amount):
    p.inputs["Emission Strength"].default_value = amount
    p.inputs["Emission Strength"].keyframe_insert("default_value", frame=f)


def lock_post(x, y, names, glow=0.5):
    """An iron post by the road with three open locks hanging one under the other. Returns {name: glow input}."""
    iron = fab("postiron", (20, 20, 26), rough=0.5, metal=0.8, bump=0.3, scale=200.0)
    s = 1 if x > 0 else -1
    cyl((x, y + 0.14, 1.25), 0.05, 2.5, iron)
    sphere((x, y + 0.14, 2.54), (0.08,) * 3, iron, segs=12)
    box((x - s * 0.25, y + 0.14, 2.4), (0.6, 0.06, 0.06), iron, 0.01)
    lx, out = x - s * 0.42, {}
    cyl((lx, y + 0.12, 1.55), 0.012, 1.7, iron, verts=8)
    for k, n in enumerate(names):
        _, out[n] = hanging_lock(n, (lx, y, 1.98 - 0.5 * k), old=k == 2, glow=glow, turn=0.12 * (k - 1))
    return out


def lock_road(glow=0.6, count=6):
    """Both rows of posts. Returns {name: glow} of the first two posts, and every (y, glow) for a light that runs down the road."""
    names, every = {}, []
    for k in range(count):
        for s in (-1, 1):
            row = ROWS[(k * 2 + (s > 0)) % len(ROWS)]
            y = FIRST + GAP * k + (1.7 if s > 0 else 0)
            got = lock_post(s * 2.3, y, row, glow)
            every += [(y, p) for p in got.values()]
            if k == 0:
                names.update(got)
    return names, every


def red_prints(y0, y1, step=0.75):
    """The footprints that turned around at the end of part 2, all pointing back at the town."""
    k = 0
    y = y0
    while y < y1:
        foot(0.1 if k % 2 else -0.1, y, k % 2 == 0, RED, 5.0, scale=1.05)
        y, k = y + step, k + 1


# ---- 1: running the other way ----------------------------------------------------------------------------------------------------
def hook(frames, env, cues):
    beyond()
    red_prints(0.6, 30.0)
    jay = person("JAY")
    crowd = [(person(n), x) for n, x in CROWD]
    lit((0, 8, 1.3), (2.6, 24.0, 3.4), 1700, (-1.0, -3.0, 4.0), 900, red=((-2.4, 14.0, 0.5), 160))
    sparkles(frames, ((-3, 3), (0, 24), (0.1, 2.6)), n=26, colour=(255, 120, 130))
    post(glow=1.0, size=0.65, threshold=0.72)
    cam = pull(lens(2.4), 34)
    dur = frames / FPS
    v = 2.3
    for f in posed(frames):
        t = f / FPS
        jy = 1.6 + v * t
        move(jay, f, 0.42, jy, face=PI, t=t, dist=v * t, gait="run", mood=0.5, look=0.0)
        face_real(jay, f, t, openness=lip(env, f), scared=0.6, wide=0.5)
        for i, (c, x) in enumerate(crowd):
            move(c, f, x, -1.2 + 0.25 * (i % 2), face=PI, t=t, phase=i * 1.7, mood=0.2)
            face_real(c, f, t, glad=0.7)
        u = ramp(t, 0.0, dur)
        shoot(cam, f, (mix(-0.5, 0.15, u), jy + mix(3.0, 3.9, u), mix(0.55, 1.15, u)), (0.3, jy, 1.12), t, roll=mix(-0.05, 0.03, u), shake=0.03, seed=1.0)


# ---- 2: the road of locks --------------------------------------------------------------------------------------------------------
def locks(frames, env, cues):
    beyond()
    lock_road(glow=2.2)
    jay = person("JAY")
    lit((0, FIRST + 1, 1.3), (-1.5, FIRST - 8, 4.6), 900, (0.5, FIRST + 14, 4.4), 1500)
    for k in range(3):
        light("AREA", (0, FIRST + 1 + 6 * k, 4.2), 320, (0.6, 0.7, 1.0), size=3.0, target=(0, FIRST + 3 + 6 * k, 1.2))
    post(glow=1.0, size=0.6, threshold=0.72)
    cam = pull(lens(3.2), 32)
    dur = frames / FPS
    v = 0.85
    for f in posed(frames):
        t = f / FPS
        jy = FIRST - 2.8 + v * t
        turn = math.sin(1.15 * t)
        move(jay, f, 0.0, jy, face=PI, t=t, dist=v * t, gait="walk", mood=0.6, look=0.55 * turn)
        face_real(jay, f, t, scared=0.6, wide=0.5)
        u = ramp(t, 0.0, dur)
        shoot(cam, f, (mix(0.5, 0.1, u), jy - mix(3.0, 3.5, u), mix(0.7, 1.75, u)), (0.0, jy + 3.0, mix(1.55, 1.3, u)), t, roll=mix(0.03, -0.01, u), shake=0.012, seed=2.0)


# ---- 3: the names ----------------------------------------------------------------------------------------------------------------
def names(frames, env, cues):
    beyond()
    glow, every = lock_road(glow=0.35)
    lx, y = -1.88, FIRST
    lit((lx, y, 1.5), (0.4, y - 2.6, 2.9), 170, (-3.6, y + 2.4, 3.2), 420)
    light("AREA", (0, y + 1, 4.4), 500, (0.6, 0.7, 1.0), size=3.0, target=(0, y + 4, 1.0))
    light("AREA", (0, y + 9, 4.4), 700, (0.6, 0.7, 1.0), size=3.0, target=(0, y + 13, 1.0))
    first = set(id(glow[n]) for n in ("OTTO", "SUNNY", "MAE"))
    post(glow=1.1, size=0.6, threshold=0.7)
    cam = pull(lens(2.0), 44)
    dur = frames / FPS
    lights = {}
    for n, k in (("OTTO", 0), ("SUNNY", 1), ("MAE", 2)):
        lights[n] = light("POINT", (lx + 0.1, y - 0.5, 1.98 - 0.5 * k), 0, (1.0, 0.12, 0.16), shadow_soft_size=0.15)
    heights = (1.72, 1.6, 1.35, 0.95, 1.35)
    for f in posed(frames):
        t = f / FPS
        for i, n in enumerate(("OTTO", "SUNNY", "MAE")):
            on = ramp(t, cues[i + 1] - 0.05, cues[i + 1] + 0.12)
            shine(glow[n], f, 0.35 + 6.0 * on)
            lights[n].data.energy = 9.0 * on
            lights[n].data.keyframe_insert("energy", frame=f)
        for at, g in every:                                                # then every other name lights up, further and further away
            if id(g) not in first:
                shine(g, f, 0.35 + 5.0 * ramp(t, cues[4] + 0.2 + 0.09 * (at - y), cues[4] + 0.5 + 0.09 * (at - y)))
        z = heights[0]
        for i in range(1, 4):
            z = mix(z, heights[i], ramp(t, cues[i] - 0.2, cues[i] + 0.25))
        out = ramp(t, cues[4] - 0.1, cues[4] + 2.4)
        z = mix(z, 1.35, ramp(t, cues[4], cues[4] + 1.0))
        cam.data.lens = mix(44, 30, out)                                   # wider, so both rows fit; then it drifts on down the road
        cam.data.keyframe_insert("lens", frame=f)
        u = ramp(t, 0.0, cues[1])
        shoot(cam, f, (mix(mix(-1.1, -1.45, u), 0.1, out), mix(mix(y - 2.2, y - 1.75, u), y - 2.6 + 0.35 * max(0.0, t - cues[4]), out), z + 0.12 + 0.35 * out), (mix(lx, 0.0, out), mix(y, y + 5.0, out), z - 0.16 - 0.1 * out),
              t, roll=mix(0.03, -0.02, out), shake=0.008, seed=3.0)


# ---- 4: they all went back -------------------------------------------------------------------------------------------------------
def went_back(frames, env, cues):
    beyond()
    red_prints(1.0, 16.0)
    jay = person("JAY")
    crowd = [(person(n), x) for n, x in CROWD]
    lit((0, 11, 1.3), (-2.4, 17.0, 3.6), 420, (2.2, 6.0, 3.6), 600)
    light("AREA", (0, 5.5, 3.4), 520, (1.0, 0.74, 0.5), size=4.0, target=(0, -0.6, 1.1))
    post(glow=1.0, size=0.65, threshold=0.72)
    cam = pull(lens(3.4), 40)
    dur = frames / FPS
    for f in posed(frames):
        t = f / FPS
        move(jay, f, 0.55, 9.6, face=0.12, t=t, mood=0.8)
        face_real(jay, f, t, sad=0.6)
        for i, (c, x) in enumerate(crowd):
            up = cues[1] + 0.25 + 0.12 * i
            move(c, f, x * 0.92, -0.3 + 0.2 * (i % 2), face=PI, t=t, phase=i * 1.7, mood=0.1, arms={1: mix(REST3[1], (-1.45, 0.0, -0.12), ramp(t, up, up + 0.9))})
            face_real(c, f, t, glad=0.7)
        u = ramp(t, 0.0, dur)
        shoot(cam, f, (mix(-0.35, -0.2, u), mix(13.6, 12.7, u), mix(1.75, 1.65, u)), (mix(0.22, 0.12, u), 2.0, mix(1.05, 1.0, u)), t, roll=mix(-0.02, 0.02, u), shake=0.008, seed=4.0)


# ---- 5: the last lock ------------------------------------------------------------------------------------------------------------
def last_lock(frames, env, cues):
    beyond()
    y = 44.0
    stone = brick_mat("oldpillar", (96, 92, 90), (78, 76, 76), mortar=(40, 40, 42), scale=3.0)
    box((0, y + 0.85, 1.1), (1.0, 0.7, 2.2), stone, 0.03)
    box((0, y + 0.85, 2.27), (1.2, 0.9, 0.16), fab("cap", (110, 108, 114), rough=0.7, bump=0.3), 0.02)
    iron = fab("postiron", (20, 20, 26), rough=0.5, metal=0.8, bump=0.3, scale=200.0)
    cyl((0, y + 0.27, 1.98), 0.03, 0.6, iron, rot=(PI / 2, 0, 0), verts=10)
    for k in range(2):
        ring((0, y + 0.03, 1.92 - 0.07 * k), 0.045, 0.012, iron, rot=(0, PI / 2 * (k % 2), 0))
    _, name = hanging_lock("JAY", (0, y, 1.45), scale=1.05, old=True)
    name.inputs["Base Color"].default_value = (*lin((58, 36, 27)), 1.0)            # the name is under the rust until the voice says it
    jay = person("JAY")
    lit((0, y, 1.5), (1.9, y - 2.4, 3.0), 170, (-2.2, y - 0.6, 3.2), 260)
    red = light("POINT", (0, y - 0.55, 1.45), 0, (1.0, 0.12, 0.16), shadow_soft_size=0.2)
    post(glow=1.1, size=0.65, threshold=0.7)
    cam = pull(lens(2.2), 40)
    dur = frames / FPS
    for f in posed(frames):
        t = f / FPS
        on = ramp(t, cues[2], cues[2] + 0.9)
        shine(name, f, 7.0 * on)
        red.data.energy = 22 * on
        red.data.keyframe_insert("energy", frame=f)
        move(jay, f, 0.62, y - 1.7, face=PI + 0.25, t=t, mood=0.8, lean=0.05)
        face_real(jay, f, t, scared=0.7)
        u = ramp(t, 0.0, dur)
        shoot(cam, f, (mix(-0.7, -0.12, u), mix(y - 3.6, y - 1.55, u), mix(1.75, 1.5, u)), (mix(0.05, 0.0, u), y, mix(1.4, 1.3, u)), t, roll=mix(0.03, 0.0, u), shake=0.007, seed=5.0)


# ---- 6: my own handwriting -------------------------------------------------------------------------------------------------------
def remember(frames, env, cues):
    beyond()
    y = 42.0
    jay = person("JAY")
    lit((0, y, 1.5), (-1.7, y + 2.6, 2.7), 230, (1.4, y - 3.2, 3.2), 700, red=((1.2, y + 1.6, 1.2), 26))
    note = empty((0, -0.03, -0.245), hand_of(jay, 1))                          # the paper, held up between finger and thumb
    note.rotation_euler = (0, 0, 0)
    slab((0, 0, 0), (0.25, 0.006, 0.3), plastic("paper", (238, 230, 206), rough=0.9, coat=0), note, 0.004)
    for z, words in ((-0.105, "RUN"), (-0.045, "WHEN THE"), (0.005, "LAMPS"), (0.055, "GO OUT")):
        line = text3d(words, 0.062 if words == "RUN" else 0.04, (40, 34, 60), 0.0, note, (0, 0.006, z))
        line.rotation_euler = (-PI / 2, 0, 0)                                 # readable once the hand is up and the paper has turned over
        line.data.extrude = 0.0005
    post(glow=0.8, size=0.5, threshold=0.8)
    cam = pull(lens(2.2), 46)
    raise_at, me = max(0.0, cues[1] - 0.2), cues[2]
    dur = frames / FPS
    for f in posed(frames):
        t = f / FPS
        up = ramp(t, raise_at, raise_at + 0.7)
        move(jay, f, 0.0, y, face=PI, t=t, mood=0.7, arms={1: mix(REST3[1], (-1.0, -0.2, -1.95), up)}, fingers={1: 0.0}, look=0.1 * up * (1 - ramp(t, me, me + 0.5)))
        face_real(jay, f, t, openness=lip(env, f), scared=0.5, wide=0.7 * ramp(t, me, me + 0.4), gaze=0.5 * up * (1 - ramp(t, me, me + 0.4)))
        u = ramp(t, 0.0, dur)
        shoot(cam, f, mix((-0.2, y + 2.55, 1.5), (-0.08, y + 2.25, 1.5), u), (mix(0.0, -0.15, up), y, 1.22), t, roll=mix(0.03, -0.02, u), shake=0.008, seed=6.0)


# ---- 7: Mae, outside the gate ----------------------------------------------------------------------------------------------------
def whisper(frames, env, cues):
    beyond()
    y = 42.0
    jay, mae = person("JAY"), person("MAE")
    red_prints(y - 14.0, y - 1.5)
    lit((0, y, 1.5), (1.8, y + 2.7, 2.8), 230, (-1.6, y - 4.6, 3.3), 520, red=((-1.4, y - 3.0, 0.6), 60))
    light("AREA", (-0.4, y - 0.7, 3.0), 90, (0.66, 0.76, 1.0), size=1.6, target=(-0.6, y - 2.2, 1.4))
    post(glow=0.9, size=0.55, threshold=0.75)
    cam = pull(lens(2.4), 44)
    says, seen = cues[1], cues[2]
    dur = frames / FPS
    v = 0.75
    for f in posed(frames):
        t = f / FPS
        gone = v * min(t, seen)
        move(jay, f, 0.36, y, face=PI, t=t, mood=0.8, look=0.45 * ramp(t, seen, seen + 0.5))
        face_real(jay, f, t, openness=lip(env, f) if t < says else 0.0, scared=0.9, wide=0.8 * ramp(t, says, says + 0.3), gaze=-0.8 * ramp(t, says, says + 0.3))
        move(mae, f, -0.42, y - 2.0 - v * seen + gone, face=PI, t=t, dist=gone if t < seen else None, gait="walk", mood=0.1)
        face_real(mae, f, t, openness=lip(env, f) if says <= t < seen else 0.0, glad=0.8)
        u, near = ramp(t, 0.0, dur), ramp(t, says, says + 0.6)
        loc = mix((0.0, y + 2.9, 1.5), (-0.12, y + 2.3, 1.5), u)
        shoot(cam, f, loc, (0.02, y - 0.6, 1.2), t, roll=mix(-0.03, 0.02, u), shake=0.007, seed=7.0)
        cam.data.dof.focus_distance = mix(loc[1] - y, loc[1] - (y - 2.0 - v * seen + gone), near)
        cam.data.dof.keyframe_insert("focus_distance", frame=f)


# ---- 8: the new lock -------------------------------------------------------------------------------------------------------------
def offer(frames, env, cues):
    beyond()
    y = 40.0
    mae = person("MAE")
    crowd = [(person(n), x) for n, x in (("OTTO", -1.75), ("LIV", -0.95), ("BRAM", 0.95), ("ROSA", 1.75))]
    g, name = hanging_lock("JAY", (0, y + 0.66, 1.2), scale=0.62, shut=True, turn=PI)
    red_prints(y - 12.0, y - 0.6)
    lit((0, y, 1.4), (1.6, y + 3.0, 2.9), 230, (0.6, y - 5.0, 3.6), 900)
    light("AREA", (0, y - 0.6, 3.6), 260, (0.62, 0.72, 1.0), size=3.0, target=(0, y - 2.8, 1.1))
    red = light("POINT", (0, y + 1.05, 1.2), 10, (1.0, 0.12, 0.16), shadow_soft_size=0.2)
    red.data.use_shadow = False
    sparkles(frames, ((-3, 3), (y - 8, y + 1), (0.1, 2.6)), n=22, colour=(255, 120, 130))
    post(glow=1.1, size=0.65, threshold=0.7)
    cam = pull(lens(2.6), 40)
    dur = frames / FPS
    ask = cues[1]
    for f in posed(frames):
        t = f / FPS
        up = ramp(t, 0.1, 1.1)
        reach = {1: mix(REST3[1], (-1.14, -0.3, -0.25), up), -1: mix(REST3[-1], (-1.14, 0.3, -0.25), up)}
        move(mae, f, 0.0, y, face=PI, t=t, mood=0.1, arms=reach)
        face_real(mae, f, t, glad=0.8 - 0.8 * ramp(t, ask, ask + 0.6), wide=0.6 * ramp(t, ask, ask + 0.6))
        key(g, f, loc=(0, y + mix(0.35, 0.62, up), mix(0.8, 1.07, up) + 0.008 * math.sin(2.1 * t)), rot=(0, 0, PI + 0.06 * math.sin(1.3 * t)))
        shine(name, f, 4.5 + 2.5 * math.sin(4.0 * t))
        for i, (c, x) in enumerate(crowd):
            gone = 0.55 * max(0.0, t - ask)
            move(c, f, x, y - 5.4 + gone + 0.3 * (i % 2), face=PI, t=t, dist=gone if t > ask else None, phase=i * 1.7, mood=0.1)
            face_real(c, f, t, glad=0.7)
        u = ramp(t, 0.0, dur)
        shoot(cam, f, (mix(0.25, -0.05, u), y + mix(2.3, 3.1, u), mix(1.62, 1.45, u)), (0.0, y, mix(1.28, 1.2, u)), t, roll=mix(0.03, -0.02, u), shake=0.01, seed=8.0)


SHOTS = {"hook": hook, "locks": locks, "names": names, "back": went_back, "last": last_lock, "remember": remember, "whisper": whisper, "end": offer}


run()
