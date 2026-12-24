"""Runs inside Blender: the nine shots of part 13, "The Last Goodnight" (the ending).
blender -b --factory-startup --python part13.py -- job.json"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
for _file in ("world.py", "night.py"):
    _path = os.path.join(HERE, _file)
    exec(compile(open(_path, encoding="utf-8").read(), _path, "exec"))   # the cast, the places and run()

CAST.update({
    "THEO": dict(shirt=(200, 200, 230), pants=(50, 50, 70), hair=(60, 50, 40), style="cap", outfit="overall"),
    "MOM": dict(shirt=(190, 100, 150), pants=(70, 70, 110), hair=(120, 70, 40), style="long", outfit="stripe", bow=(250, 230, 120)),
    "TOCK": dict(shirt=(120, 160, 230), pants=(90, 110, 180), hair=(150, 100, 60), style="spiky", outfit="stripe"),
    "TICK": dict(shirt=(230, 150, 90), pants=(170, 100, 70), hair=(150, 100, 60), style="spiky", outfit="stripe"),
    "SHADE": dict(shirt=(70, 50, 110), pants=(70, 50, 110), hair=(70, 50, 110), style="spiky"),
})

BRASS = (230, 190, 90)
SILVER = (200, 220, 255)
SMALL = SIZE * 0.72                          # Tick and Tock are little
# who stands where: name, x, y, phase (nobody overlaps, nobody near the tower wall)
FOUR = [("JAY", -1.7, -0.9, 0.0), ("MOM", -0.62, 0.3, 1.0), ("WREN", 0.62, 0.3, 2.0), ("THEO", 1.8, 0.3, 3.0)]
JAY_AT_DOOR = (-1.3, -3.1)
TOCK_AT = (1.05, -4.0)                       # well in front, so Tock hides nobody behind
DOOR = (0.0, -3.35)


def bed(sleepers=False):
    """The tiny bed in front of the friends; with sleepers, two little heads share the pillow."""
    y = -2.4
    wood = mat("bwood", (150, 100, 60), rough=0.7)
    box((0, y, 0.14), (1.4, 0.6, 0.24), wood, 0.03)
    box((-0.7, y, 0.3), (0.1, 0.64, 0.6), wood, 0.02)
    box((-0.45, y, 0.31), (0.36, 0.5, 0.12), mat("bpillow", (245, 245, 250), rough=0.8), 0.04)
    box((0.12, y, 0.35), (0.76, 0.62, 0.18), mat("bblanket", (90, 120, 210), rough=0.8), 0.06)
    if sleepers:
        skin = mat("bskin", (240, 196, 150), rough=0.7)
        hair = mat("bhair", (150, 100, 60), rough=0.7)
        for x, dy in ((-0.5, -0.14), (-0.36, 0.14)):
            sphere((x, y + dy, 0.48), (0.13,) * 3, skin)
            sphere((x - 0.04, y + dy, 0.56), (0.12, 0.12, 0.08), hair)


def cellar():
    """The second door, before the bed, with a red light round it. Returns the hinge of its lid (-1.9 is open)."""
    x, y = DOOR
    box((x, y, 0.02), (1.7, 1.0, 0.03), mat("crim", (255, 60, 60), emit=GLOW), 0.01)
    box((x, y, 0.045), (1.45, 0.78, 0.02), mat("chole", (2, 2, 6), rough=0.9, coat=0), 0)
    hinge = empty((x, y + 0.39, 0.08))
    box((0, -0.39, 0), (1.45, 0.78, 0.05), mat("cdoor", (40, 26, 20), rough=0.8, coat=0), 0.01, hinge)
    box((0.45, -0.39, 0.05), (0.16, 0.16, 0.06), mat("cknob", BRASS, rough=0.3), 0.02, hinge)
    return hinge


def little(name, eyes=None):
    """A small child of the tower; eyes paints them brass or silver."""
    c = toy(name)
    c["root"].scale = (SMALL,) * 3
    if eyes:
        paint = mat("eye%d_%d_%d" % eyes, eyes, rough=0.2, emit=0.4)
        for e in c["eyes"]:
            e.children[0].data.materials[0] = paint
    return c


def shadow():
    c = toy("SHADE")
    c["root"].scale = (SMALL,) * 3
    faceless(c, (70, 50, 110))
    light("POINT", (0.0, -4.0, 1.0), 14, (0.65, 0.5, 1.0), shadow_soft_size=0.3)
    return c


def show(c, f, amount):
    key(c["root"], f, scale=(max(SMALL * amount, 0.001),) * 3)


def quake(t, at):
    """The camera shake of one hit."""
    return 0.04 * math.sin(50 * t) * ramp(t, at, at + 0.1) * (1 - ramp(t, at + 0.5, at + 0.9))


def friend(c, f, t, x, y, ph, scare=0.0, openness=0.0, arms=None, crouch=0.0, at=(0.0, -3.0)):
    stand(c, f, x, y, face=face_to(x, y, *at), t=t, phase=ph, arms=arms, crouch=crouch, shake=0.006 * scare * math.sin(40 * t))
    face_anim(c, f, t, openness, wide=0.8 * scare, scared=scare)


def scene(frames, sign=None, sign_at=0, sign_stop=None, jay_door=False, opened=None, knock=(), shade_at=None, tick_at=None,
          scare=0.0, bang=None, cam_a=(0.0, -13.6, 3.6), cam_b=(0.0, -12.8, 3.6), look=(0.0, -0.5, 1.4)):
    """One shot by the little door. opened: when the lid swings up (0 is already open). shade_at: when the shadow climbs out.
    tick_at: when the shadow becomes Tick."""
    street(houses=False)
    tw = tower(0.0, 5.0)
    tower_door(0.0, 5.0)
    if shade_at is not None or tick_at is None:      # no bed once Tick is up and about: Tick would seem to stand in it
        bed()
    lid = cellar()
    toys = [(toy(n), n, x, y, ph) for n, x, y, ph in FOUR]
    tock_kid = little("TOCK", BRASS)
    shade = shadow() if shade_at is not None else None
    tick_kid = little("TICK", SILVER) if tick_at is not None else None
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        clock_hands(tw, f)
        swing = -1.9 * ramp(t, opened, opened + 0.5) if opened else (-1.9 if opened == 0 else 0.0)
        swing -= 0.16 * sum(math.sin(PI * ramp(t, k, k + 0.2)) for k in knock)
        key(lid, f, rot=(swing, 0, 0))
        for c, n, x, y, ph in toys:
            if n == "JAY" and jay_door:
                friend(c, f, t, *JAY_AT_DOOR, ph, scare=scare, crouch=0.7, at=DOOR)
            else:
                friend(c, f, t, x, y, ph, scare=scare)
        friend(tock_kid, f, t, *TOCK_AT, 4.0, scare=0.5 * scare, at=(0.0, -5.0))
        if shade is not None:
            up = ramp(t, shade_at, shade_at + 1.2)
            stand(shade, f, *DOOR, t=t, phase=5.0)
            key(shade["root"], f, loc=(DOOR[0], DOOR[1], -1.3 * (1 - up)))
            gone = ramp(t, tick_at, tick_at + 0.2) if tick_kid is not None else 0.0
            show(shade, f, 1.0 - gone)
        if tick_kid is not None:
            friend(tick_kid, f, t, *DOOR, 5.0, at=(0.0, -9.0))
            show(tick_kid, f, ramp(t, tick_at, tick_at + 0.25))
        if sign is not None:
            pop(sign, f, t, sign_at, stop=sign_stop)
        q = quake(t, bang) if bang is not None else 0.0
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix(cam_a, cam_b, u), (look[0] + q, look[1], look[2] + q))


# ---- 1: the hook ----------------------------------------------------------------------------------------------------------
def hook(frames, env, cues):
    title = card([("PART 13", 0.3, YELLOW), ("THE END", 0.3, WHITE)], (0.0, -2.0, 2.6), 1.8)
    scene(frames, sign=title, sign_at=0.1, sign_stop=cues[1] - 0.1, knock=(cues[2], cues[2] + 0.4), scare=0.8)


# ---- 2: the secret goodnight ----------------------------------------------------------------------------------------------
def test(frames, env, cues):
    words = headline("GOODNIGHT!", 0.3, RED, (0.0, -2.0, 2.7))
    scene(frames, sign=words, sign_at=cues[2], jay_door=True, knock=(0.2, 0.55, cues[2]), bang=cues[2], scare=0.6,
          cam_a=(0.0, -13.2, 3.4), cam_b=(0.0, -12.6, 3.2))


# ---- 3: opening the door --------------------------------------------------------------------------------------------------
def open_door(frames, env, cues):
    words = card([("NOT ME", 0.3, WHITE)], (0.0, -1.0, 2.7), 1.8)
    scene(frames, sign=words, sign_at=cues[0], sign_stop=cues[3] - 0.1, jay_door=True, opened=cues[3], bang=cues[3], scare=0.4,
          cam_a=(0.0, -13.0, 3.8), cam_b=(0.0, -12.2, 4.0), look=(0.0, -1.0, 1.0))


# ---- 4: the shadow --------------------------------------------------------------------------------------------------------
def shadow_out(frames, env, cues):
    words = card([("NO FACE", 0.3, WHITE)], (0.0, -1.0, 2.7), 1.8)
    scene(frames, sign=words, sign_at=cues[1], jay_door=True, opened=0, shade_at=0.2, scare=0.7,
          cam_a=(0.0, -12.8, 3.2), cam_b=(0.0, -12.0, 3.0), look=(0.0, -1.5, 1.2))


# ---- 5: its name ----------------------------------------------------------------------------------------------------------
def name(frames, env, cues):
    words = card([("TICK", 0.34, SILVER)], (0.0, -1.0, 2.7), 1.8)
    scene(frames, sign=words, sign_at=cues[3], jay_door=True, opened=0, shade_at=-2.0, tick_at=cues[3],
          cam_a=(0.0, -12.8, 3.0), cam_b=(0.0, -11.8, 2.8), look=(0.0, -1.5, 1.2))


# ---- 6: every clock -------------------------------------------------------------------------------------------------------
def clock(frames, env, cues):
    words = headline("TICK + TOCK", 0.3, YELLOW, (0.0, -2.0, 2.7))
    scene(frames, sign=words, sign_at=cues[1], tick_at=-1.0,cam_a=(0.0, -13.8, 3.4), cam_b=(0.0, -14.4, 3.6),
          look=(0.0, 1.0, 2.6))


# ---- 7, 8, 9: morning, bedtime and the goodnight ---------------------------------------------------------------------------
def together(frames, env, cues):
    tick_word = headline("TICK", 0.34, SILVER, (-0.75, -2.0, 2.7))
    tock_word = headline("TOCK", 0.34, BRASS, (0.75, -2.0, 2.7))
    street(houses=False)
    tw = tower(0.0, 5.0)
    tower_door(0.0, 5.0)
    cellar()
    sun = empty((-2.6, 16.0, -1.0))
    sphere((0, 0, 0), (0.9, 0.2, 0.9), mat("msun", (255, 200, 80), emit=GLOW), sun)
    warm = light("AREA", (-3.0, -4.0, 3.0), 0, (1.0, 0.72, 0.42))
    toys = [(toy(n), x, y, ph) for n, x, y, ph in FOUR]
    tick_kid, tock_kid = little("TICK", SILVER), little("TOCK", BRASS)
    bg = bpy.context.scene.world.node_tree.nodes.get("Background")
    cam = lens(3.5)
    morning = cues[4]
    for f in range(1, frames + 1):
        t = f / FPS
        turns = ramp(t, cues[1], cues[2]) + ramp(t, cues[2], cues[2] + 0.2) + ramp(t, cues[3], cues[3] + 0.2) + 2 * ramp(t, morning, morning + 1.5)
        clock_hands(tw, f, minute=PI / 2 * turns, hour=-PI / 2 + PI / 3 * ramp(t, morning, morning + 1.5))
        day = ramp(t, morning, morning + 1.6)
        bg.inputs["Color"].default_value = (*lin(tuple(int(v) for v in mix((16, 22, 56), (255, 170, 130), day))), 1)
        bg.inputs["Color"].keyframe_insert("default_value", frame=f)
        warm.data.energy = 220 * day
        warm.data.keyframe_insert("energy", frame=f)
        key(sun, f, loc=(-2.6, 16.0, mix(-1.5, 6.0, day)))
        for c, x, y, ph in toys:
            friend(c, f, t, x, y, ph)
        # Tick walks over to Tock and reaches out a hand
        go = ramp(t, 0.0, cues[1])
        hold = ramp(t, cues[1] - 0.4, cues[1])
        stand(tick_kid, f, mix(DOOR[0], 0.15, go), mix(DOOR[1], TOCK_AT[1], go),t=t, step=ramp(t, 0.0, 0.2) * (1 - ramp(t, cues[1] - 0.2, cues[1])),
              arms={1: mix((0.0, -0.09, -0.1), (0.0, -0.9, -0.1), hold)})
        stand(tock_kid, f, *TOCK_AT, t=t, phase=2.0, arms={-1: mix((0.0, 0.09, -0.1), (0.0, 0.9, -0.1), hold)})
        face_anim(tick_kid, f, t, 0.0)
        face_anim(tock_kid, f, t, 0.0)
        pop(tick_word, f, t, cues[2])
        pop(tock_word, f, t, cues[3])
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -13.2, 3.2), (0.0, -14.2, 3.6), u), (0.0 + quake(t, cues[2]), 0.0, mix(1.6, 2.4, u)))


def sleep(frames, env, cues):
    words = card([("9 PM", 0.34, YELLOW)], (0.0, -1.0, 2.7), 1.8)
    street()
    tw = tower(0.0, 8.0)
    bed(sleepers=True)
    toys = [(toy(n), x, y, ph) for n, x, y, ph in FOUR]
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        clock_hands(tw, f)
        windows(f, 1.0 - 0.85 * ramp(t, cues[2], frames / FPS))
        for c, x, y, ph in toys:
            stand(c, f, x, y, face=face_to(x, y, 0.0, -3.0), t=t, phase=ph, nod=0.18 * ramp(t, cues[2], cues[2] + 0.8))
            if t >= cues[2]:
                asleep(c, f, t)
            else:
                face_anim(c, f, t, 0.0)
        pop(words, f, t, cues[0])
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -13.8, 3.8), (0.0, -12.4, 3.4), u), (0.0, -0.5, 1.3))


def end(frames, env, cues):
    fin, ask, loop = cues[1], cues[2], cues[3]
    the_end = headline("THE END", 0.4, YELLOW, (0.0, -2.0, 2.7))
    yes = card([("YES", 0.26, YELLOW)], (-0.55, -2.0, 2.7), 0.85)
    no = card([("NO", 0.26, WHITE)], (0.55, -2.0, 2.7), 0.85)
    street(houses=False)
    tw = tower(0.0, 5.0)
    tower_door(0.0, 5.0)
    bed(sleepers=True)
    toys = [(toy(n), n, x, y, ph) for n, x, y, ph in FOUR]
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        clock_hands(tw, f)
        tap = math.sin(PI * ramp(t, 0.3, 0.7)) + math.sin(PI * ramp(t, 0.8, 1.2))
        point = ramp(t, 1.5, 1.9) * (1 - ramp(t, ask, ask + 0.4))
        for c, n, x, y, ph in toys:
            arms = None
            if n == "MOM":
                chest = (-0.7 - 0.25 * tap, 0.45, -1.7)
                arms = {1: (-2.5, -0.2, -0.1) if point > 0.5 else (chest[0], -chest[1], chest[2])}
            stand(c, f, x, y, face=face_to(x, y, 0.0, -9.0), t=t, phase=ph, arms=arms)
            face_anim(c, f, t, 0.0)
        pop(the_end, f, t, fin, stop=ask - 0.1)
        pop(yes, f, t, ask, stop=loop - 0.1)
        pop(no, f, t, ask + 0.3, stop=loop - 0.1)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -12.8, 3.0), (0.0, -13.6, 3.4), u), (0.0, -0.3, 1.5))


SHOTS = {"hook": hook, "test": test, "open": open_door, "shadow": shadow_out, "name": name, "clock": clock,
         "together": together, "sleep": sleep, "end": end}


run()
