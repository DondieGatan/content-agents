"""Runs inside Blender: the nine shots of part 15, "A face to borrow".
blender -b --factory-startup --python part15.py -- job.json"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
WORLD = os.path.join(HERE, "world.py")
exec(compile(open(WORLD, encoding="utf-8").read(), WORLD, "exec"))   # the cast, the places and run()
NIGHT_FILE = os.path.join(HERE, "night.py")
exec(compile(open(NIGHT_FILE, encoding="utf-8").read(), NIGHT_FILE, "exec"))   # the hall and the tools the later parts share

CAST.update({"SAM": dict(shirt=(120, 124, 140), pants=(60, 62, 76), hair=(70, 70, 80), style="cap")})   # a small grey kid
TABLE_AT = (0.3, 0.55)         # the old table inside the tree house
THIRD = (0.3, 1.45)            # the third chair
JAY_AT = (-1.1, -1.5)          # where Jay stands
KAI_AT = (1.1, -1.5)           # where Kai stands
SAM_AT = (0.0, -0.5)           # where Sam lands, in the gap between the friends, in front of the table
P2_AT = (0.3, 0.55, 1.5)       # Player Two, a floating light above the table
RED_RGB = (255, 40, 40)
ICE_RGB = (120, 190, 255)
PANEL_X = (-3.0, -2.2, -0.2, 0.6, 2.2, 3.0)   # the glowing windows on the back wall
FAR = 40.0                     # somewhere nobody can see


# ---- the room (same as the end of part 14) ------------------------------------------------------------------------------------------
def make_chair(x, y, tall=False):
    """A chair whose sitter faces -y at rest; turn the returned empty about z to turn it."""
    wood = mat("chairwood", (170, 112, 64), rough=0.7, coat=0)
    c = empty((x, y, 0.0))
    box((0, 0, 0.34), (0.7, 0.7, 0.1), wood, 0.03, c)
    for dx in (-0.29, 0.29):
        for dy in (-0.29, 0.29):
            box((dx, dy, 0.15), (0.08, 0.08, 0.3), wood, 0.01, c)
    height = 1.5 if tall else 0.7
    box((0, 0.3, 0.39 + height / 2), (0.95 if tall else 0.7, 0.1, height), mat("chairback", (150, 70, 70) if tall else (170, 112, 64), rough=0.7, coat=0),
        0.03, c)
    return c


def table_set():
    wood = mat("tablewood", (150, 100, 60), rough=0.7, coat=0)
    x, y = TABLE_AT
    box((x, y, 0.82), (2.0, 1.0, 0.1), wood, 0.03)
    for dx in (-0.9, 0.9):
        for dy in (-0.4, 0.4):
            box((x + dx, y + dy, 0.4), (0.1, 0.1, 0.8), wood, 0.01)
    make_chair(x - 1.45, y).rotation_euler = (0, 0, PI / 2)
    make_chair(x + 1.45, y).rotation_euler = (0, 0, -PI / 2)


def dim_lights(to):
    for o in bpy.data.objects:
        if o.type == "LIGHT":
            o.data.energy *= to


def room(dim=0.3):
    inside()
    table_set()
    make_chair(*THIRD, tall=True).rotation_euler = (0, 0, PI)
    dim_lights(dim)


# ---- part 15 helpers ----------------------------------------------------------------------------------------------------------------------
def cu(cues, i):
    """The i-th cue (the last one if there are fewer)."""
    return cues[min(i, len(cues) - 1)]


def beat(t, rate=1.6):
    return 0.5 + 0.5 * math.sin(2 * PI * rate * t) ** 8


def set_energy(l, f, energy):
    l.data.energy = energy
    l.data.keyframe_insert("energy", frame=f)


def player_two(pos=P2_AT):
    m = mat("player2", ICE_RGB, rough=0.2, emit=0.9, coat=0)
    ball = sphere(pos, (0.001,) * 3, m)
    l = light("POINT", (pos[0], pos[1] - 0.5, pos[2] + 0.1), 0, (0.5, 0.75, 1.0), shadow_soft_size=0.2)
    return ball, l, m.node_tree.nodes.get("Principled BSDF").inputs["Emission Color"]


def p2_fx(b, f, t, size, pos=P2_AT, glow=30.0, rate=1.2, red=0.0):
    ball, l, socket = b
    rgb = mix(ICE_RGB, RED_RGB, red)
    socket.default_value = (*lin(tuple(int(v) for v in rgb)), 1.0)
    socket.keyframe_insert("default_value", frame=f)
    s = max(size * 0.17 * (1 + 0.2 * beat(t, rate)), 0.001)
    key(ball, f, loc=(pos[0], pos[1], pos[2] + 0.06 * math.sin(2 * t)), scale=(s,) * 3)
    l.data.color = tuple(c / 255 for c in rgb)
    l.data.keyframe_insert("color", frame=f)
    set_energy(l, f, size * glow * (0.7 + 0.5 * beat(t, rate)))


def panels():
    out = []
    for i, x in enumerate(PANEL_X):
        m = mat("srv%d" % i, (30, 60, 120), rough=0.4, emit=0.5, coat=0)
        box((x, 1.88, 3.2), (0.7, 0.03, 0.6), m, 0.01)
        out.append(m.node_tree.nodes.get("Principled BSDF").inputs["Emission Color"])
    return out


def panel_fx(sockets, f, t, red_at, count, flick=0.0):
    """From red_at on, `count` panels turn red (one more every 0.25 s)."""
    for i, s in enumerate(sockets):
        r = ramp(t, red_at + 0.25 * i, red_at + 0.25 * i + 0.3) if i < count else 0.0
        v = 0.3 + 0.3 * flick * (0.5 + 0.5 * math.sin(3 * t + i * 1.7))
        rgb = mix((int(30 + 225 * v), int(60 * (1 + v)), 120), RED_RGB, r)
        s.default_value = (*lin(tuple(max(0, min(255, int(c))) for c in rgb)), 1.0)
        s.keyframe_insert("default_value", frame=f)


def say(env, f, t, a, b):
    return env[f - 1] if a <= t < b else 0.0


def cam_in(cam, f, t, frames, a=(0.0, -7.2, 2.0), b=(0.0, -6.0, 1.9), la=(0.0, 0.0, 1.4), lb=(0.0, -0.4, 1.5)):
    camera_move(cam, f, t, frames, a, b, la, lb)


def play(frames, env, cues, cards, dim=0.45, p2=None, sam=None, pan=None, jay_at=JAY_AT, kai_at=KAI_AT, scared=None, look=TABLE_AT,
         cam=((0.0, -7.2, 2.0), (0.0, -6.0, 1.9), (0.0, 0.0, 1.4), (0.0, -0.4, 1.5)), wash=None, gone=None, follow=None, fade=False):
    """One shot. cards: [(rows, cue index, z)]; each card stays until the next one starts.
    p2(t) -> (size, red); sam(t) -> (x, y) or None while he is not there; pan(t) -> (red_at, count, flick); gone: time Kai vanishes."""
    room(min(1.0, dim + 0.2))
    jay, friend, b, pa, kid = toy("JAY"), kai(), player_two(), panels(), toy("SAM")
    glow = light("POINT", (0.0, -3.4, 2.4), 0, (1.0, 0.1, 0.08), shadow_soft_size=0.5) if wash else None
    pops = [(card(rows, (0.0, -0.6, z), 1.6), cu(cues, i)) for rows, i, z in cards]
    for rows, i, z in follow or []:
        word(rows[0][0], (0.0, -0.5, z), cu(cues, i), frames, rows[0][1], rows[0][2], drift=0.012, tilt=0.04)
    c = view(40)
    p2 = p2 or (lambda t: (0.9, 0.0))
    pan = pan or (lambda t: (99.0, 0, 0.3))
    scared = scared or (lambda t: 0.4)
    jx, jy = jay_at
    for f in range(1, frames + 1):
        t = f / FPS
        size, red = p2(t)
        p2_fx(b, f, t, size, glow=25.0, rate=1.0, red=red)
        at, count, flick = pan(t)
        panel_fx(pa, f, t, at, count, flick)
        if glow:
            set_energy(glow, f, wash(t))
        sc = scared(t)
        stand(jay, f, jx, jy, face=face_to(jx, jy, look[0], look[1]), t=t, nod=0.1)
        face_anim(jay, f, t, say(env, f, t, 0.0, frames / FPS), wide=0.4, scared=sc)
        kx = FAR if gone is not None and t >= gone else kai_at[0]
        stand(friend, f, kx, kai_at[1], face=face_to(kx, kai_at[1], look[0], look[1]), t=t, nod=0.05, phase=1.3)
        face_anim(friend, f, t, 0.0, wide=0.5, scared=min(1.0, sc + 0.3))
        s = sam(t) if sam else None
        sx, sy = s if s else (FAR, SAM_AT[1])
        stand(kid, f, sx, sy, face=face_to(sx, sy, jx, jy), t=t, nod=0.05, phase=0.7)
        face_anim(kid, f, t, 0.0, wide=0.3, scared=0.0)
        for k, (g, start) in enumerate(pops):
            stop = pops[k + 1][1] - 0.05 if k + 1 < len(pops) else None
            pop(g, f, t, start, stop=stop)
        a, bb, la, lb = cam
        a, bb = (a[0], a[1] - 1.0, a[2] + 0.1), (bb[0], bb[1] - 1.0, bb[2] + 0.1)   # stand back so both friends and Sam fit
        cam_in(c, f, t, frames, a, bb, la, lb)
        if fade:
            screen_dark(c, f, t >= frames / FPS - 0.12)


# ---- 1: the stare ---------------------------------------------------------------------------------------------------------------------------
def stare_shot(frames, env, cues):
    eyes, last, move, floor = (cu(cues, i) for i in range(4))
    play(frames, env, cues, [([("HUNDREDS OF", 0.17, WHITE), ("RED EYES", 0.24, RED)], 0, 2.6),
                             ([("LAST TIME", 0.2, WHITE), ("THE WINDOWS WOKE", 0.17, YELLOW)], 1, 2.6)],
         dim=0.4, p2=lambda t: (0.8, 0.0), pan=lambda t: (0.0, 6, 0.0), scared=lambda t: 0.6 + 0.3 * ramp(t, move, floor))


# ---- 2: the key -----------------------------------------------------------------------------------------------------------------------------
def key_shot(frames, env, cues):
    thanks, hello, locked, first = (cu(cues, i) for i in range(4))
    play(frames, env, cues, [([("YOUR HELLO", 0.2, WHITE), ("WAS THE KEY", 0.24, YELLOW)], 1, 2.9),
                             ([("EVERY WINDOW", 0.2, WHITE), ("A LOCKED DOOR", 0.22, RED)], 2, 2.9)],
         dim=0.45, p2=lambda t: (0.9, ramp(t, locked, first)), pan=lambda t: (0.0, 6, 0.2), scared=lambda t: 0.5,
         cam=((0.0, -7.0, 2.1), (0.0, -5.8, 2.0), (0.0, 0.0, 1.8), (0.3, 0.5, 1.9)))


# ---- 3: the first window opens --------------------------------------------------------------------------------------------------------------
def climb_shot(frames, env, cues):
    crack, shape, noface, grab = (cu(cues, i) for i in range(4))
    play(frames, env, cues, [([("THE FIRST WINDOW", 0.17, WHITE), ("OPENED", 0.3, RED)], 0, 2.9),
                             ([("A KID WITH", 0.2, WHITE), ("NO FACE", 0.3, RED)], 2, 2.9)],
         dim=0.4, p2=lambda t: (0.8, 1.0), pan=lambda t: (crack, 6, 0.3),
         sam=lambda t: None if t < shape else SAM_AT,
         scared=lambda t: 0.5 + 0.4 * ramp(t, shape, grab),
         cam=((0.0, -7.0, 2.0), (0.0, -5.8, 1.9), (0.0, 0.0, 1.5), (0.3, 0.2, 1.4)))


# ---- 4: Sam ---------------------------------------------------------------------------------------------------------------------------------
def sam_shot(frames, env, cues):
    iam, third, borrow, tonight = (cu(cues, i) for i in range(4))
    play(frames, env, cues, [([("I AM SAM", 0.28, YELLOW), ("THIRD NAME", 0.2, WHITE)], 0, 2.9),
                             ([("CAN I BORROW", 0.2, WHITE), ("A FACE?", 0.3, RED)], 2, 2.9)],
         dim=0.45, p2=lambda t: (0.7, 1.0), pan=lambda t: (0.0, 6, 0.4), sam=lambda t: SAM_AT, scared=lambda t: 0.6,
         cam=((0.0, -7.0, 1.9), (0.0, -5.6, 1.7), (0.3, 0.0, 1.4), (0.3, -0.4, 1.3)))


# ---- 5: Kai steps in ------------------------------------------------------------------------------------------------------------------------
def kai_shot(frames, env, cues):
    step, stay, ignore, face = (cu(cues, i) for i in range(4))
    kx, ky = 0.8, -1.1       # Kai steps toward Sam, still well clear of both
    play(frames, env, cues, [([("STAY BACK", 0.26, YELLOW), ("KAI SHOUTED", 0.2, WHITE)], 1, 2.9),
                             ([("HE ONLY LOOKED", 0.17, WHITE), ("AT MY FACE", 0.24, RED)], 3, 2.9)],
         dim=0.45, p2=lambda t: (0.7, 1.0), pan=lambda t: (0.0, 6, 0.4), sam=lambda t: SAM_AT, scared=lambda t: 0.7,
         jay_at=(-1.3, -1.7), kai_at=(kx, ky), cam=((0.0, -7.0, 1.9), (0.0, -6.2, 1.8), (0.0, -0.4, 1.4), (0.0, -0.6, 1.4)))


# ---- 6: the crowd ---------------------------------------------------------------------------------------------------------------------------
def crowd_shot(frames, env, cues):
    crack, press, ask, quiet = (cu(cues, i) for i in range(4))
    play(frames, env, cues, [([("EVERY WINDOW", 0.17, WHITE), ("CRACKING", 0.26, RED)], 0, 2.9),
                             ([("THEY ALL WANT", 0.2, WHITE), ("A FACE", 0.3, YELLOW)], 2, 2.9)],
         dim=0.35, p2=lambda t: (0.6 * (1 - 0.5 * ramp(t, ask, quiet)), 1.0), pan=lambda t: (crack, 6, 0.6),
         sam=lambda t: SAM_AT, scared=lambda t: 0.8, wash=lambda t: 60 * ramp(t, crack, press),
         cam=((0.0, -7.2, 2.2), (0.0, -6.0, 2.1), (0.0, 0.0, 1.8), (0.0, 0.6, 2.2)))


# ---- 7: the answer --------------------------------------------------------------------------------------------------------------------------
def stay_shot(frames, env, cues):
    ian, noface, stay, said = (cu(cues, i) for i in range(4))
    play(frames, env, cues, [([("IAN NEVER NEEDED", 0.15, WHITE), ("A FACE", 0.3, YELLOW)], 1, 2.9),
                             ([("I WILL STAY", 0.24, YELLOW), ("YOU CANNOT HAVE MINE", 0.15, WHITE)], 3, 2.9)],
         dim=0.45, p2=lambda t: (0.7, 0.8 * (1 - ramp(t, said, said + 1.5))), pan=lambda t: (0.0, 6, 0.3),
         sam=lambda t: SAM_AT, scared=lambda t: 0.5 - 0.2 * ramp(t, stay, said),
         cam=((0.0, -7.0, 1.9), (0.0, -5.6, 1.8), (0.0, 0.0, 1.4), (-0.3, -0.4, 1.5)))


# ---- 8: the new name ------------------------------------------------------------------------------------------------------------------------
def name_shot(frames, env, cues):
    tilt, unroll, ink, kai_ = (cu(cues, i) for i in range(4))
    paper = mat("scroll", (232, 226, 206), rough=0.9, coat=0)
    sc = box((0.3, 0.45, 0.9), (0.9, 0.5, 0.02), paper, 0.01)
    mark = box((0.3, 0.45, 0.915), (0.5, 0.06, 0.01), mat("redink", (200, 20, 20), rough=0.6, coat=0), 0)
    for f in range(1, frames + 1):   # the scroll and the name appear on cue
        t = f / FPS
        key(sc, f, loc=(0.3, 0.45, 0.9 if t >= unroll else -3.0))
        key(mark, f, loc=(0.3, 0.45, 0.915 if t >= ink else -3.0))
    play(frames, env, cues, [([("A NEW NAME", 0.2, WHITE), ("IN RED INK", 0.24, RED)], 2, 2.9),
                             ([("THE NAME", 0.2, WHITE), ("KAI", 0.4, RED)], 3, 2.9)],
         dim=0.4, p2=lambda t: (0.6, 1.0), pan=lambda t: (0.0, 6, 0.5), sam=lambda t: SAM_AT, scared=lambda t: 0.7,
         wash=lambda t: 40 * ramp(t, ink, kai_),
         cam=((0.0, -7.0, 2.0), (0.0, -5.8, 1.9), (0.0, 0.0, 1.4), (0.3, 0.5, 1.2)))


# ---- 9: Kai is gone -------------------------------------------------------------------------------------------------------------------------
def end_shot(frames, env, cues):
    glow, dark, gone_, follow_, would, echo = (cu(cues, i) for i in range(6))
    play(frames, env, cues, [([("KAI WAS", 0.2, WHITE), ("GONE", 0.4, RED)], 2, 3.1),
                             ([("SAVE KAI", 0.22, YELLOW), ("OR TRUST SAM?", 0.22, YELLOW)], 4, 3.1)],
         dim=0.3, p2=lambda t: (0.7 * (1 - ramp(t, dark, gone_)), 1.0), pan=lambda t: (0.0, 6, 0.6), sam=lambda t: SAM_AT,
         scared=lambda t: 0.9, wash=lambda t: 70 * ramp(t, glow, dark) * (1 - 0.8 * ramp(t, dark, gone_)), gone=gone_,
         follow=[([("FOLLOW", 0.2, YELLOW)], 3, 2.3), ([("FOR PART 16", 0.15, WHITE)], 3, 2.05)],
         cam=((0.0, -7.2, 2.1), (0.0, -6.0, 2.0), (0.0, 0.0, 1.8), (0.0, -0.6, 2.0)), fade=True)


SHOTS = {"stare": stare_shot, "key": key_shot, "climb": climb_shot, "sam": sam_shot, "kai": kai_shot, "crowd": crowd_shot,
         "stay": stay_shot, "name": name_shot, "end": end_shot}


run()
