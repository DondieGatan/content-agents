"""Runs inside Blender (loaded by each part): the cast and the places of "In this town, nobody is locked in".
Openbrook: a town at night where every door stands open. Cinematic look (blue fog, bloom, wet ground, glowing footprints) and the
second-generation avatars (app/blender/story/avatar2.py)."""
import os
import sys

from mathutils import Quaternion

HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE = os.path.join(HERE, "..", "..", "app", "blender", "story", "base.py")
exec(compile(open(ENGINE, encoding="utf-8").read(), ENGINE, "exec"))   # toys, lights, cameras and run()
for _file in ("avatar2.py", "cinema.py"):
    _path = os.path.join(ENGINE_DIR, _file)
    exec(compile(open(_path, encoding="utf-8").read(), _path, "exec"))   # better avatars, fog, bloom, footprints

CAST.update({
    "JAY": dict(shirt=(238, 128, 44), pants=(40, 62, 104), hair=(104, 66, 40), style="spiky", outfit="hoodie", sleeves=True, shoes=(236, 236, 232),
                eyes=(70, 130, 190), extra="backpack", pack=(62, 112, 196)),
    "MOM": dict(shirt=(186, 70, 110), pants=(60, 60, 96), hair=(110, 64, 38), style="long", outfit="jacket", sleeves=True, skin=(240, 196, 156),
                eyes=(96, 62, 36)),
    "MAE": dict(shirt=(96, 184, 196), pants=(84, 66, 126), hair=(34, 24, 34), style="long", outfit="stripe", bow=(250, 210, 80), skin=(222, 170, 128)),
    "OTTO": dict(shirt=(176, 84, 76), pants=(64, 68, 88), hair=(206, 206, 212), style="bald", outfit="vest", sleeves=True, skin=(238, 196, 158),
                 extra="glasses"),
    "LIV": dict(shirt=(238, 198, 78), pants=(58, 78, 118), hair=(116, 66, 38), style="bob", outfit="dress", skin=(188, 136, 98), eyes=(50, 36, 24)),
    "BRAM": dict(shirt=(64, 124, 86), pants=(58, 54, 50), hair=(28, 22, 20), style="curly", outfit="jacket", sleeves=True, skin=(148, 100, 70),
                 extra="headphones"),
    "SUNNY": dict(shirt=(246, 232, 226), pants=(196, 76, 88), hair=(146, 88, 48), style="beanie", cap=(218, 98, 58), outfit="scarf"),
    "ROSA": dict(shirt=(120, 90, 190), pants=(48, 52, 78), hair=(40, 28, 24), style="bun", outfit="overall", skin=(214, 160, 118)),
})
BLUE, RED, WARM, WHITE = (70, 215, 255), (255, 46, 56), (255, 176, 84), (255, 255, 255)
RZ = 1.25                                    # Jay's room is upstairs: its floor is this high above the street
BACK = 3.4                                   # the room's back wall (the window wall) stands at this y
DOORY = (0.9, 1.8)                           # the bedroom door is in the left wall (x = -2.8), between these y
WINX = (0.45, 1.95)                          # and the window
SILL, HEAD = 0.45, 2.2                       # the window's bottom and top above the room floor


def face_to(x0, y0, x1, y1):
    """The turn that makes a toy at (x0, y0) look at (x1, y1)."""
    return math.atan2(x1 - x0, -(y1 - y0))


def talk(t, a, b):
    return 0.5 * abs(math.sin(13 * t)) if a <= t < b else 0.0


def jit(t, amp=0.012, seed=0.0):
    """A hand-held camera's small drift."""
    return (amp * (math.sin(2.3 * t + seed) + 0.5 * math.sin(5.1 * t + 2 * seed)), amp * math.sin(1.7 * t + 1.3 * seed),
            amp * (math.sin(2.9 * t + 0.7 * seed) + 0.4 * math.sin(6.3 * t)))


def shoot(cam, f, loc, target, t=0.0, roll=0.0, shake=0.0, seed=0.0):
    """Aim the camera, with a tilt (roll) and a hand-held drift."""
    dx, dy, dz = jit(t, shake, seed) if shake else (0, 0, 0)
    loc = (loc[0] + dx, loc[1] + dy, loc[2] + dz)
    target = (target[0] - dx * 0.5, target[1], target[2] - dz * 0.5)
    q = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y")
    if roll:
        q = q @ Quaternion((0, 0, 1), roll)
    key(cam, f, loc=loc, rot=q.to_euler())
    cam.data.dof.focus_distance = (Vector(target) - Vector(loc)).length
    cam.data.dof.keyframe_insert("focus_distance", frame=f)


def pull(cam, lens_mm):
    cam.data.lens = lens_mm
    return cam


def sky_and_moon(strength=0.45, fog=0.005):
    night_world((8, 14, 46), strength, fog)
    for attr, val in (("taa_render_samples", 18),):
        try:
            setattr(bpy.context.scene.eevee, attr, val)
        except (AttributeError, TypeError):
            pass
    sun = light("SUN", (-6, -9, 11), 3.2, (0.55, 0.68, 1.0), target=(0, 10, 0))      # cool moonlight on everything outdoors
    sun.data.angle = 0.25
    sphere((9, 52, 16), (2.2, 0.5, 2.2), mat("moonlight", (255, 246, 216), emit=3.0, coat=0))
    star = mat("starlight", (255, 255, 255), emit=5.0, coat=0)
    for _ in range(110):
        sphere((rnd.uniform(-30, 30), rnd.uniform(45, 60), rnd.uniform(6, 30)), (0.07,) * 3, star, segs=6)


# ---- Jay's room (upstairs) -------------------------------------------------------------------------------------------------------
def room():
    """The bedroom: wood floor, warm walls, a window onto the street, a red curtain, a bed, boxes, and the door with its red lock.
    Everything stands on R, an empty RZ above the street. Returns R, the door's hinge and the lock's parts."""
    R = empty((0, 0, RZ))
    P = lambda o: (setattr(o, "parent", R), o)[1]
    floor = mat("rfloor", (126, 84, 54), rough=0.45, coat=0.3)
    plaster = mat("rwall", (176, 124, 92), rough=0.85, coat=0)
    trim = mat("rtrim", (236, 224, 206), rough=0.6, coat=0)
    box((0, 0.7, -0.07), (5.6, 5.4, 0.14), floor, 0.01, R)
    for x in (-1.9, -1.0, -0.1, 0.8, 1.7):                                            # floorboard joints
        box((x, 0.7, 0.002), (0.012, 5.4, 0.006), mat("rjoint", (74, 46, 30), rough=0.6, coat=0), 0, R)
    T, TOP = 0.2, 3.3

    def wall(x0, x1, z0, z1):
        box(((x0 + x1) / 2, BACK, (z0 + z1) / 2), (x1 - x0, T, z1 - z0), plaster, 0.01, R)

    dz = 2.15
    wall(-2.8, WINX[0], 0, TOP)
    wall(WINX[1], 2.8, 0, TOP)
    wall(WINX[0], WINX[1], 0, SILL)
    wall(WINX[0], WINX[1], HEAD, TOP)
    box((2.8, 0.7, TOP / 2), (T, 5.4, TOP), plaster, 0.01, R)                           # the right wall
    for y0, y1, z0, z1 in ((-2.0, DOORY[0], 0, TOP), (DOORY[1], BACK, 0, TOP), (DOORY[0], DOORY[1], dz, TOP)):                  # the left wall, with the door's gap
        box((-2.8, (y0 + y1) / 2, (z0 + z1) / 2), (T, y1 - y0, z1 - z0), plaster, 0.01, R)
    box((0, BACK - 0.11, 0.07), (5.6, 0.03, 0.14), trim, 0.01, R)                      # skirting board
    wx = (WINX[0] + WINX[1]) / 2
    for x in (WINX[0], WINX[1]):                                                       # the window frame
        box((x, BACK - 0.12, (SILL + HEAD) / 2), (0.08, 0.1, HEAD - SILL), trim, 0.01, R)
    for z in (SILL, HEAD):
        box((wx, BACK - 0.12, z), (WINX[1] - WINX[0] + 0.08, 0.1, 0.08), trim, 0.01, R)
    curtain = mat("curtain", (150, 30, 42), rough=0.9, coat=0)
    for x, w in ((WINX[0] - 0.22, 0.36), (WINX[1] + 0.22, 0.36)):                      # the red curtains
        for k in range(3):
            box((x + (k - 1) * w / 3.2, BACK - 0.25, 1.35), (w / 3.0, 0.09, 2.3), curtain, 0.035, R)
    box((wx, BACK - 0.25, 2.55), (2.4, 0.06, 0.06), mat("rod", (60, 40, 30), rough=0.5), 0.02, R)
    # the door (in the left wall) and its lock
    hinge = empty((-2.72, DOORY[0], 0), R)
    hinge.rotation_euler = (0, 0, PI / 2)
    width = DOORY[1] - DOORY[0]
    leaf = mat("rdoor", (112, 66, 40), rough=0.55, coat=0.2)
    box((width / 2, 0, dz / 2 + 0.015), (width - 0.02, 0.07, dz - 0.07), leaf, 0.012, hinge)
    for zz in (0.55, 1.55):
        box((width / 2, -0.042, zz), (0.62, 0.02, 0.72), mat("rpanel", (96, 56, 34), rough=0.6), 0.012, hinge)
    sphere((width - 0.12, -0.08, 1.0), (0.04, 0.04, 0.04), mat("brass", (226, 180, 84), rough=0.25, coat=0.5), hinge, 12)
    box((width / 2, 0, dz + 0.03), (width + 0.1, 0.1, 0.08), trim, 0.01, hinge)
    glow = mat("redlock", RED, emit=5.0, rough=0.3, coat=0)
    lock = empty((width - 0.12, -0.11, 0.78), hinge)
    box((0, 0, 0), (0.17, 0.07, 0.15), glow, 0.02, lock)
    shackle = empty((0, 0, 0.07), lock)
    torus((0, 0, 0.045), 0.052, 0.014, mat("steel", (170, 176, 190), rough=0.25, coat=0.4), rot=(PI / 2, 0, 0), parent=shackle)
    rl = light("POINT", (-2.2, 1.68, RZ + 0.85), 28, (1.0, 0.16, 0.2), shadow_soft_size=0.15)
    # the furniture
    bed = mat("bedwood", (120, 78, 50), rough=0.5)
    box((1.85, -0.1, 0.19), (1.15, 2.1, 0.32), bed, 0.03, R)
    box((1.85, -0.1, 0.4), (1.05, 2.0, 0.2), mat("mattress", (236, 228, 214), rough=0.8, coat=0), 0.07, R)
    box((1.85, 0.62, 0.55), (0.85, 0.42, 0.14), mat("pillow", (250, 248, 244), rough=0.8, coat=0), 0.07, R)
    box((1.85, -0.35, 0.52), (1.08, 1.2, 0.1), mat("blanket", (60, 92, 176), rough=0.85, coat=0), 0.05, R)
    box((1.85, 1.0, 0.7), (1.15, 0.1, 0.8), bed, 0.03, R)
    box((1.25, 1.9, 0.22), (0.46, 0.4, 0.44), bed, 0.03, R)                            # the bedside table
    lamp = mat("rlamp", WARM, emit=3.0, coat=0)
    box((1.25, 1.9, 0.6), (0.2, 0.2, 0.26), lamp, 0.06, R)
    light("POINT", (1.25, 1.7, RZ + 0.75), 90, (1.0, 0.68, 0.38), shadow_soft_size=0.2)
    cyl((-0.3, 0.5, 0.008), 1.0, 0.016, mat("rug", (50, 98, 112), rough=0.95, coat=0), parent=R)
    cardboard = mat("cardboard", (196, 152, 100), rough=0.8, coat=0)
    for x, y, z, w in ((-2.1, 2.8, 0.27, 0.62), (-1.45, 2.9, 0.22, 0.52), (-2.05, 2.75, 0.74, 0.46)):
        box((x, y, z), (w, w, w * (0.9 if z > 0.5 else 1.0)), cardboard, 0.02, R)
        box((x, y, z + w * 0.5 + 0.002), (0.06, w, 0.006), mat("tape", (230, 216, 170), rough=0.5, coat=0), 0, R)
    box((2.74, 0.2, 1.7), (0.04, 0.8, 0.6), mat("frame", (230, 222, 205), rough=0.6), 0.015, R)
    box((0, BACK, -RZ / 2), (5.6, T, RZ), plaster, 0.01, R)                           # the ground floor, seen from the street
    box((-1.2, BACK + 0.11, -RZ + 0.6), (0.7, 0.03, 1.2), mat("hdark", (10, 8, 12), rough=0.9, coat=0), 0.01, R)
    box((-1.2, BACK + 0.125, -RZ + 0.6), (0.58, 0.02, 1.08), mat("hglow", WARM, emit=2.4, coat=0), 0.01, R)
    cone((0, 1.0, TOP + 0.55), 4.6, 0.0, 1.1, mat("hr60_40_90", (60, 40, 90), rough=0.7, coat=0), rot=(0, 0, PI / 4), verts=4, smooth=False, parent=R)
    # the light of the night outside
    light("AREA", (WINX[0] + 0.8, BACK + 2.5, RZ + 2.6), 420, (0.5, 0.66, 1.0), size=2.5, target=(0.2, 0.8, RZ + 0.6))
    light("AREA", (-0.3, -3.5, RZ + 2.6), 320, (1.0, 0.82, 0.66), size=4.0, target=(0, 1.5, RZ + 1.0))
    return {"R": R, "hinge": hinge, "lock": lock, "glow": glow, "shackle": shackle, "red": rl}


def lock_glow(parts, f, amount):
    """The red lock's glow and the red light it throws: 1 strong, 0 off."""
    p = parts["glow"].node_tree.nodes.get("Principled BSDF")
    p.inputs["Emission Strength"].default_value = 5.0 * amount
    p.inputs["Emission Strength"].keyframe_insert("default_value", frame=f)
    parts["red"].data.energy = 28 * amount
    parts["red"].data.keyframe_insert("energy", frame=f)


def lock_open(parts, f, amount):
    """The shackle pops up and out: 0 shut, 1 open."""
    key(parts["shackle"], f, loc=(0, 0, 0.07 * amount * 0.7), rot=(0, 0.9 * amount, 0))


def door_swing(parts, f, amount, jolt=0.0):
    key(parts["hinge"], f, rot=(0, 0, PI / 2 - 1.35 * amount + jolt))


def put(c, parent):
    """Put a toy on a parent (the room's floor, which is a floor above the street)."""
    c["root"].parent = parent
    return c


# ---- the town -------------------------------------------------------------------------------------------------------------------------
def house(x, y, w, h, wall, roof, door_at=0.0, parent=None, lit=True):
    """A house facing -y with its front door wide open (warm light spills out) and glowing windows."""
    g = empty((x, y, 0), parent)
    box((0, 0, h / 2), (w, 1.7, h), mat("hw%d_%d_%d" % wall, wall, rough=0.8, coat=0), 0.05, g)
    cone((0, 0, h + 0.45), w * 0.82, 0.0, 0.9, mat("hr%d_%d_%d" % roof, roof, rough=0.7, coat=0), rot=(0, 0, PI / 4), verts=4, smooth=False, parent=g)
    box((door_at, -0.86, 0.6), (0.62, 0.06, 1.2), mat("hdark", (10, 8, 12), rough=0.9, coat=0), 0.02, g)                     # the doorway
    box((door_at, -0.835, 0.6), (0.5, 0.03, 1.08), mat("hglow", WARM, emit=2.4, coat=0), 0.01, g)                            # light inside
    leaf = empty((door_at - 0.31, -0.9, 0), g)
    leaf.rotation_euler = (0, 0, -1.25)                                                                                 # the door, swung open
    box((0.28, 0, 0.58), (0.56, 0.05, 1.16), mat("hdoor", (100, 62, 40), rough=0.6, coat=0), 0.012, leaf)
    for wx in (-0.3, 0.3):
        if abs(wx * w - door_at) > 0.45 and h > 1.6:
            box((wx * w, -0.86, h * 0.7), (0.4, 0.05, 0.4), mat("hwin", WARM, emit=1.8, coat=0), 0.02, g)
    if lit:
        light("POINT", (x + door_at, y - 1.2, 0.8), 70, (1.0, 0.66, 0.34), shadow_soft_size=0.4).data.use_shadow = False
    return g


def street_across(y0=-10.0, y1=22.0, houses=True):
    """Looking out of Jay's window: the street across, wet tiles, the row of houses with open doors, lamps and trees."""
    wet_tiles(-26, 26, y0, y1, step=1.6)
    spots = ((-9.2, 2.2, (92, 78, 140), (60, 40, 90)), (-5.6, 2.8, (176, 132, 96), (50, 74, 120)), (-2.0, 2.3, (96, 138, 170), (130, 60, 70)),
             (1.8, 3.0, (130, 110, 176), (60, 50, 100)), (5.6, 2.4, (170, 98, 90), (70, 54, 100)), (9.2, 2.9, (100, 150, 140), (110, 60, 60)))
    if houses:
        for i, (x, h, wall, roof) in enumerate(spots):
            house(x, 17.0, 3.0, h, wall, roof, door_at=-0.5 + 0.2 * (i % 3))
    lamps = [lamp_post(x, 11.0, power=1100) for x in (-8, -3.6, 0.8, 5.2, 9.6)]
    for x, y in ((-12, 12), (12, 11), (-6.5, 24), (7, 25)):
        tree(x, y)
    return lamps


def moon_fill(target, key_at=(-2.0, 0.0, 3.6), power=900, rim_power=1400):
    """Cool light on people outdoors: a soft key from the camera side and a rim from behind, so faces read and edges glow."""
    light("AREA", key_at, power, (0.62, 0.74, 1.0), size=5.0, target=target)
    light("AREA", (target[0] + 1.0, target[1] + 6.0, 4.5), rim_power, (0.55, 0.7, 1.0), size=4.0, target=(target[0], target[1], 1.2))


def tree(x, y, z=0.0):
    box((x, y, z + 0.9), (0.4, 0.4, 1.8), mat("trunk", (60, 40, 40), rough=0.9, coat=0), 0.04)
    leaves = mat("leafnight", (28, 62, 86), rough=0.9, coat=0)
    for dz, w, h in ((2.2, 2.0, 1.0), (3.0, 1.5, 0.8), (3.6, 0.9, 0.6)):
        box((x, y, z + dz), (w, w, h), leaves, 0.2)


def avenue(length=46.0, lamp_gap=6.0):
    """The main street from Jay's door to the edge of town: it runs away along +y, houses on both sides with their doors open to it."""
    wet_tiles(-2.7, 2.7, -8, length, step=1.35)
    box((0, length / 2, -0.03), (60, length + 20, 0.06), mat("verge", (16, 24, 40), rough=0.9, coat=0), 0)
    lamps = []
    n = 0
    y = 1.0
    while y < length:
        for side in (-1, 1):
            lamps.append(lamp_post(side * 3.1, y + (lamp_gap / 2 if side > 0 else 0), height=2.5, power=900, shadow=False))
        y += lamp_gap
        n += 1
    k = 0
    y = 2.0
    while y < length - 2:
        for side in (-1, 1):
            g = empty((side * 6.0, y + (3.0 if side > 0 else 0.0), 0))
            g.rotation_euler = (0, 0, -side * PI / 2)                    # the doors face the street
            wall = ((92, 78, 140), (176, 132, 96), (96, 138, 170), (130, 110, 176), (170, 98, 90), (100, 150, 140))[k % 6]
            roof = ((60, 40, 90), (50, 74, 120), (130, 60, 70), (60, 50, 100), (70, 54, 100), (110, 60, 60))[k % 6]
            house(0, 0, 3.0, 2.2 + 0.5 * (k % 3), wall, roof, door_at=-0.4 + 0.2 * (k % 3), parent=g, lit=(y < 22))
            k += 1
        y += 5.2
    for y in range(4, int(length), 7):
        tree(-9.5, y + 3)
        tree(9.8, y + 1)
    return lamps


def gate(y):
    """The edge of town: an arch over the road with nothing in it (no gate, no lock, only a sign)."""
    stone = mat("arch", (46, 50, 76), rough=0.7, coat=0)
    for x in (-3.0, 3.0):
        box((x, y, 1.9), (0.8, 0.8, 3.8), stone, 0.1)
    box((0, y, 3.95), (6.8, 0.9, 0.7), stone, 0.12)
    text3d("OPENBROOK", 0.42, (190, 230, 255), 1.4, None, (0, y - 0.5, 3.95))
    for x in (-3.0, 3.0):
        lamp_post(x * 1.12, y - 0.6, height=2.0)


def red_lock(pos, size=1.0):
    """The big red lock hanging in the air across the road."""
    g = empty(pos)
    g.scale = (size,) * 3
    box((0, 0, 0), (0.62, 0.2, 0.52), mat("bigredlock", RED, emit=2.2, rough=0.3, coat=0), 0.07, g)
    torus((0, 0, 0.3), 0.19, 0.05, mat("steel", (170, 176, 190), rough=0.25, coat=0.4), rot=(PI / 2, 0, 0), parent=g)
    light("POINT", (pos[0], pos[1] - 1.2, pos[2]), 110, (1.0, 0.15, 0.2), shadow_soft_size=0.3)
    return g


def trails(frames, points_list, power=5.0, z=0.0, scale=1.0, colour=BLUE):
    out = []
    for pts in points_list:
        out += trail(pts, colour, power, scale, z=z)
    return out


def footprint_light(f, amount, power=5.0, colour=BLUE):
    """All the glowing footprints of one colour at once: 1 glowing, 0 dark."""
    name = "glow%d_%d_%d_%d" % (*colour, int(power * 10))
    if name in MATS:
        p = MATS[name].node_tree.nodes.get("Principled BSDF")
        p.inputs["Emission Strength"].default_value = power * amount
        p.inputs["Emission Strength"].keyframe_insert("default_value", frame=f)
