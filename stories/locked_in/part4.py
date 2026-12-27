"""Runs inside Blender: the seven shots of part 4, "In this town, nobody is counting" (the tally marks on the road of locks).
blender -b --factory-startup --python part4.py -- job.json"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
_path = os.path.join(HERE, "part3.py")
_src = open(_path, encoding="utf-8").read()
exec(compile(_src[:_src.index("\nSHOTS = {")], _path, "exec"))   # everything part 3 built (the cast, the road of locks, its helpers), but not its shots


# ---- the scratched plates: four lines and one across, in groups, on a plate bolted to every post --------------------------------
def bar(loc, size, material, parent, rot=(0, 0, 0)):
    def make(bm):
        bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    return _solid("bar", make, loc, material, parent, rot, smooth=lambda p: False)


def glow_mat(name, rgb, strength):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value = p.inputs["Emission Color"].default_value = (*lin(rgb), 1.0)
    p.inputs["Emission Strength"].default_value = strength
    return m, p


def tally_group(cx, cz, material, parent, h=0.2):
    for dx in (-0.03, -0.01, 0.01, 0.03):
        bar((cx + dx, -0.022, cz), (0.007, 0.008, h), material, parent)
    bar((cx, -0.024, cz), (0.007, 0.008, 0.17), material, parent, rot=(0, 0.95, 0))


def tally_plate(x, y, strength=0.6, fresh=False, groups=12):
    """A dark iron plate on the town side of a post, covered in scratches. Returns (glow of the scratches, glow of the one fresh scratch or None)."""
    s = 1 if x > 0 else -1
    g = empty((x + s * 0.2, y + 0.06, 1.25))
    iron = fab("platesteel", (26, 26, 32), rough=0.55, metal=0.8, bump=0.5, scale=140.0)
    box((0, 0, 0), (0.46, 0.04, 1.4), iron, 0.008, g)
    cut, p = glow_mat("scratch", (255, 90, 96), strength)
    last = groups - 1
    new = None
    for k in range(groups):
        cx, cz = (-0.15, 0.0, 0.15)[k % 3], (0.48, 0.16, -0.16, -0.48)[k // 3]
        if fresh and k == last:
            hot, new = glow_mat("freshscratch", (255, 240, 220), 0.0)
            tally_group(cx, cz, hot, g)
        else:
            tally_group(cx, cz, cut, g)
    return p, new


def tally_road(strength=0.6, count=6, fresh=False):
    """The road of locks from part 3, with a scratched plate on every post. Returns every (y, glow) of the scratches, nearest first."""
    lock_road(glow=0.3, count=count)
    out = []
    for k in range(count):
        for s in (-1, 1):
            y = FIRST + GAP * k + (1.7 if s > 0 else 0)
            p, _ = tally_plate(s * 2.3, y, strength)
            out.append((y, p))
    return sorted(out, key=lambda a: a[0])


def lone_post(x, y, fresh=True, strength=1.2):
    iron = fab("postiron", (20, 20, 26), rough=0.5, metal=0.8, bump=0.3, scale=200.0)
    cyl((x, y + 0.14, 1.25), 0.05, 2.5, iron)
    sphere((x, y + 0.14, 2.54), (0.08,) * 3, iron, segs=12)
    return tally_plate(x, y, strength, fresh)


# ---- 1: past Mae ------------------------------------------------------------------------------------------------------------------
def hook4(frames, env, cues):
    beyond()
    red_prints(0.6, 30.0)
    jay = person("JAY")
    crowd = [(person(n), x) for n, x in CROWD]
    lit((0, 8, 1.3), (1.8, 11.0, 3.0), 1500, (-2.0, 1.5, 4.0), 700, red=((-2.2, 2.5, 0.7), 150))
    sparkles(frames, ((-3, 3), (0, 20), (0.1, 2.6)), n=22, colour=(255, 120, 130))
    post(glow=1.0, size=0.65, threshold=0.72)
    cam = pull(lens(2.4), 34)
    dur = frames / FPS
    v = 1.9
    for f in posed(frames):
        t = f / FPS
        jy = 1.6 + v * t
        move(jay, f, 0.35, jy, face=PI, t=t, dist=v * t, gait="run", mood=0.5)
        face_real(jay, f, t, openness=lip(env, f), scared=0.6, wide=0.5)
        for i, (c, x) in enumerate(crowd):
            move(c, f, x, -1.0 + 0.25 * (i % 2), face=PI, t=t, phase=i * 1.7, mood=0.2)
            face_real(c, f, t, glad=0.8)
        u = ramp(t, 0.0, dur)
        shoot(cam, f, (mix(0.9, 0.3, u), jy + mix(3.3, 3.0, u), mix(1.0, 1.2, u)), (0.35, jy, 1.15), t, roll=mix(0.03, -0.02, u), shake=0.03, seed=11.0)


# ---- 2: the first scratches -------------------------------------------------------------------------------------------------------
def scratch(frames, env, cues):
    beyond()
    y = FIRST + 1.7
    lock_road(glow=0.3, count=3)
    p, _ = tally_plate(2.3, y, 0.8)
    jay = person("JAY")
    lit((2.4, y, 1.4), (0.4, y - 3.2, 3.0), 260, (3.8, y - 2.0, 3.0), 380)
    light("AREA", (1.4, y - 1.2, 2.2), 140, (1.0, 0.3, 0.3), size=1.2, target=(2.4, y, 1.4))
    post(glow=1.0, size=0.6, threshold=0.72)
    cam = pull(lens(2.0), 42)
    dur = frames / FPS
    jx, jy = 1.05, y - 1.25
    for f in posed(frames):
        t = f / FPS
        move(jay, f, jx, jy, face=face_to(jx, jy, 2.45, y), t=t, mood=0.7, lean=0.05, look=0.15)
        face_real(jay, f, t, openness=lip(env, f), scared=0.4, wide=0.5, gaze=0.5)
        shine(p, f, 0.8 + 0.5 * math.sin(2.0 * t))
        u = ramp(t, 0.0, dur)
        shoot(cam, f, (mix(-0.1, 0.55, u), mix(y - 3.8, y - 2.5, u), mix(1.4, 1.35, u)), (mix(1.6, 2.1, u), y, 1.35), t, roll=mix(0.03, -0.01, u), shake=0.008, seed=12.0)


# ---- 3: every post --------------------------------------------------------------------------------------------------------------
def tally(frames, env, cues):
    beyond()
    every = tally_road(0.35)
    jay = person("JAY")
    lit((0, FIRST + 2, 1.3), (-1.5, FIRST - 7.0, 4.6), 900, (0.5, FIRST + 14, 4.4), 1500)
    for k in range(3):
        light("AREA", (0, FIRST + 1 + 6 * k, 4.2), 320, (0.6, 0.7, 1.0), size=3.0, target=(0, FIRST + 3 + 6 * k, 1.2))
    post(glow=1.0, size=0.6, threshold=0.72)
    cam = pull(lens(3.2), 32)
    dur = frames / FPS
    v = 0.85
    for f in posed(frames):
        t = f / FPS
        jy = FIRST - 3.0 + v * t
        for at, g in every:
            shine(g, f, 0.35 + 3.0 * ramp(t, cues[1] + 0.1 + 0.05 * (at - FIRST), cues[1] + 0.5 + 0.05 * (at - FIRST)))
        move(jay, f, 0.0, jy, face=PI, t=t, dist=v * t, gait="walk", mood=0.6, look=0.5 * math.sin(1.1 * t))
        face_real(jay, f, t, scared=0.6, wide=0.5)
        u = ramp(t, 0.0, dur)
        shoot(cam, f, (mix(-0.4, 0.2, u), jy - mix(3.0, 3.6, u), mix(0.6, 1.5, u)), (0.0, jy + 3.2, mix(1.45, 1.3, u)), t, roll=mix(-0.03, 0.01, u), shake=0.012, seed=13.0)


# ---- 4: ninety-nine ---------------------------------------------------------------------------------------------------------------
def count(frames, env, cues):
    beyond()
    every = tally_road(0.35, count=8)
    jay = person("JAY")
    lit((0, FIRST + 6, 1.3), (-1.8, FIRST - 4.0, 4.4), 1000, (0.6, FIRST + 22, 4.6), 1700)
    for k in range(5):
        light("AREA", (0, FIRST + 1 + 6 * k, 4.2), 320, (0.6, 0.7, 1.0), size=3.0, target=(0, FIRST + 3 + 6 * k, 1.2))
    post(glow=1.1, size=0.65, threshold=0.7)
    cam = pull(lens(2.8), 34)
    dur = frames / FPS
    v = 2.2
    for f in posed(frames):
        t = f / FPS
        jy = FIRST - 3.4 + v * t
        flare = ramp(t, cues[3], cues[3] + 0.7)
        for at, g in every:
            shine(g, f, 0.35 + 3.2 * ramp(jy, at - 2.0, at + 0.5) + 6.0 * flare)
        move(jay, f, 0.0, jy, face=PI, t=t, dist=v * t, gait="run", mood=0.5, look=0.0)
        face_real(jay, f, t, openness=lip(env, f), scared=0.5, wide=0.4 + 0.4 * flare)
        u = ramp(t, 0.0, dur)
        shoot(cam, f, (mix(-1.1, -0.6, u), jy - mix(2.6, 2.9, u), mix(0.9, 1.3, u)), (0.5, jy + 3.2, 1.25), t, roll=mix(0.02, -0.02, u), shake=0.02, seed=14.0)


# ---- 5: the key, covered in dust -------------------------------------------------------------------------------------------------
def key_dust(frames, env, cues):
    beyond()
    y = 42.0
    p, fresh = lone_post(0.45, y + 1.0, True, 1.3)
    jay = person("JAY")
    kp = key_prop(hand_of(jay, 1))
    kp.scale = (2.6, 2.6, 2.6)                                   # big enough to read as a key from this far
    lit((0, y, 1.4), (-1.2, y - 3.2, 3.0), 260, (1.4, y + 3.0, 3.0), 520, red=((1.0, y - 1.0, 1.0), 40))
    sparkles(frames, ((-0.9, 1.0), (y + 0.3, y + 1.2), (0.6, 2.0)), n=14, colour=(235, 235, 255), power=1.2, rise=-0.2)
    post(glow=0.9, size=0.55, threshold=0.75)
    cam = pull(lens(1.9), 50)
    bright, hand = cues[0], cues[1]
    dur = frames / FPS
    for f in posed(frames):
        t = f / FPS
        up = ramp(t, hand - 0.2, hand + 0.7)
        move(jay, f, -0.1, y, face=0.0, t=t, mood=0.8, arms={1: mix(REST3[1], (-1.4, 0.0, -1.5), up)}, fingers={1: 0.9 * up + 0.3 * (1 - up)})
        face_real(jay, f, t, openness=lip(env, f), scared=0.5, sad=0.3, wide=0.5 * up, gaze=0.3, gazey=-0.4 * up)
        shine(fresh, f, 3.0 + 4.0 * ramp(t, bright - 0.1, bright + 0.5))
        shine(p, f, 1.0)
        u = ramp(t, 0.0, dur)
        shoot(cam, f, (mix(-0.5, -0.2, u), y - mix(2.5, 1.75, u), mix(1.45, 1.45, u)), (mix(0.1, 0.2, up), y - 0.35 * up, mix(1.45, 1.42, up)), t, roll=mix(0.02, -0.02, u), shake=0.008, seed=15.0)


# ---- 6: Mae, not smiling ---------------------------------------------------------------------------------------------------------
def mae4(frames, env, cues):
    beyond()
    y = 40.0
    jay, mae = person("JAY"), person("MAE")
    red_prints(y - 14.0, y - 1.5)
    lit((0, y, 1.4), (1.8, y + 2.8, 2.8), 230, (-1.8, y - 4.8, 3.3), 560, red=((-1.4, y - 3.0, 0.6), 60))
    light("AREA", (-0.3, y - 0.8, 3.0), 110, (0.66, 0.76, 1.0), size=1.6, target=(-0.4, y - 2.2, 1.4))
    post(glow=0.9, size=0.55, threshold=0.75)
    cam = pull(lens(2.4), 44)
    walks, says = cues[0], cues[2]
    dur = frames / FPS
    v = 0.55
    for f in posed(frames):
        t = f / FPS
        gone = min(v * max(0.0, t - walks), 2.3)
        move(jay, f, 0.35, y, face=PI, t=t, mood=0.8, look=0.35 * ramp(t, says, says + 0.5))
        face_real(jay, f, t, openness=lip(env, f) if t < says else 0.0, scared=0.8, wide=0.6 * ramp(t, walks + 0.8, walks + 1.4))
        move(mae, f, -0.4, y - 3.2 + gone, face=PI, t=t, dist=gone if t < says else None, gait="walk", mood=0.1)
        face_real(mae, f, t, openness=lip(env, f) if t >= says else 0.0, sad=0.9, glad=0.0)
        u = ramp(t, 0.0, dur)
        loc = mix((1.2, y + 3.0, 1.45), (0.5, y + 2.5, 1.45), u)
        shoot(cam, f, loc, (-0.1, y - 1.2, 1.2), t, roll=mix(-0.03, 0.02, u), shake=0.008, seed=16.0)


# ---- 7: the hundredth ---------------------------------------------------------------------------------------------------------------
def hundred(frames, env, cues):
    beyond()
    y = 40.0
    mae, jay = person("MAE"), person("JAY")
    crowd = [(person(n), x) for n, x in (("OTTO", -1.75), ("LIV", -0.95), ("BRAM", 0.95), ("ROSA", 1.75))]
    g, name = hanging_lock("100", (0, y + 0.66, 1.2), scale=0.62, shut=True, turn=PI)
    red_prints(y - 12.0, y - 0.6)
    lit((0, y, 1.4), (1.6, y + 3.0, 2.9), 230, (0.6, y - 5.0, 3.6), 900)
    light("AREA", (0, y - 0.6, 3.6), 260, (0.62, 0.72, 1.0), size=3.0, target=(0, y - 2.8, 1.1))
    red = light("POINT", (0, y + 1.05, 1.2), 10, (1.0, 0.12, 0.16), shadow_soft_size=0.2)
    red.data.use_shadow = False
    sparkles(frames, ((-3, 3), (y - 8, y + 1), (0.1, 2.6)), n=22, colour=(255, 120, 130))
    post(glow=1.1, size=0.65, threshold=0.7)
    cam = pull(lens(2.6), 40)
    dur = frames / FPS
    says, ask = cues[0], cues[1]
    for f in posed(frames):
        t = f / FPS
        up = ramp(t, 0.1, 1.1)
        reach = {1: mix(REST3[1], (-1.14, -0.3, -0.25), up), -1: mix(REST3[-1], (-1.14, 0.3, -0.25), up)}
        move(mae, f, 0.0, y, face=PI, t=t, mood=0.1, arms=reach)
        face_real(mae, f, t, openness=lip(env, f) if t < ask else 0.0, sad=0.5 * (1 - ramp(t, ask, ask + 0.5)), glad=0.9 * ramp(t, ask, ask + 0.5))
        move(jay, f, 0.62, y - 1.9, face=PI, t=t, mood=0.8, lean=0.03)
        face_real(jay, f, t, openness=lip(env, f) if t >= ask else 0.0, scared=0.8, wide=0.5)
        key(g, f, loc=(0, y + mix(0.35, 0.62, up), mix(0.8, 1.07, up) + 0.008 * math.sin(2.1 * t)), rot=(0, 0, PI + 0.06 * math.sin(1.3 * t)))
        shine(name, f, 4.5 + 2.5 * math.sin(4.0 * t))
        for i, (c, x) in enumerate(crowd):
            move(c, f, x, y - 5.4 + 0.3 * (i % 2), face=PI, t=t, phase=i * 1.7, mood=0.1)
            face_real(c, f, t, glad=0.7)
        u = ramp(t, 0.0, dur)
        shoot(cam, f, (mix(0.3, -0.05, u), y + mix(2.3, 3.1, u), mix(1.62, 1.45, u)), (0.0, y, mix(1.28, 1.2, u)), t, roll=mix(0.03, -0.02, u), shake=0.01, seed=17.0)


SHOTS = {"hook": hook4, "scratch": scratch, "tally": tally, "count": count, "key": key_dust, "mae": mae4, "end": hundred}


run()
