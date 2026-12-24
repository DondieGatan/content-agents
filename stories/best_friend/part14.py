"""Runs inside Blender: the nine shots of part 14, "The hundred windows".
blender -b --factory-startup --python part14.py -- job.json"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
WORLD = os.path.join(HERE, "world.py")
exec(compile(open(WORLD, encoding="utf-8").read(), WORLD, "exec"))   # the cast, the places and run()
NIGHT_FILE = os.path.join(HERE, "night.py")
exec(compile(open(NIGHT_FILE, encoding="utf-8").read(), NIGHT_FILE, "exec"))   # the hall and the tools the later parts share

TABLE_AT = (0.3, 0.55)         # the old table inside the tree house
THIRD = (0.3, 1.45)            # the third chair
JAY_AT = (-0.75, -1.4)         # where Jay stands
KAI_AT = (0.75, -1.4)          # where Kai stands
P2_AT = (0.3, 0.55, 1.5)       # Player Two, a floating light above the table
RED_RGB = (255, 40, 40)
ICE_RGB = (120, 190, 255)
PANEL_X = (-3.0, -2.2, -0.2, 0.6, 2.2, 3.0)   # the glowing windows on the back wall (clear of the real window and the papers)


# ---- the room (same as the end of part 13) ------------------------------------------------------------------------------------------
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
    """The old table with a mug on it and two chairs."""
    wood = mat("tablewood", (150, 100, 60), rough=0.7, coat=0)
    x, y = TABLE_AT
    box((x, y, 0.82), (2.0, 1.0, 0.1), wood, 0.03)
    for dx in (-0.9, 0.9):
        for dy in (-0.4, 0.4):
            box((x + dx, y + dy, 0.4), (0.1, 0.1, 0.8), wood, 0.01)
    make_chair(x - 1.45, y).rotation_euler = (0, 0, PI / 2)
    make_chair(x + 1.45, y).rotation_euler = (0, 0, -PI / 2)
    mug = (x - 0.55, y + 0.3, 0.87)
    cyl((mug[0], mug[1], mug[2] + 0.08), 0.1, 0.16, mat("mugwhite", (240, 240, 240), rough=0.3))
    cyl((mug[0], mug[1], mug[2] + 0.165), 0.085, 0.012, mat("cocoa", (96, 54, 34), rough=0.5))


def dim_lights(to):
    """Every light made so far is turned down to `to` of its strength (later lights are not touched)."""
    for o in bpy.data.objects:
        if o.type == "LIGHT":
            o.data.energy *= to


def room(dim=0.3):
    """The tree house at night with the lights turned down."""
    inside()
    table_set()
    make_chair(*THIRD, tall=True).rotation_euler = (0, 0, PI)
    dim_lights(dim)


# ---- part 14 helpers ----------------------------------------------------------------------------------------------------------------------
def cu(cues, i):
    """The i-th cue (the last one if there are fewer)."""
    return cues[min(i, len(cues) - 1)]


def beat(t, rate=1.6):
    return 0.5 + 0.5 * math.sin(2 * PI * rate * t) ** 8


def set_energy(l, f, energy):
    l.data.energy = energy
    l.data.keyframe_insert("energy", frame=f)


def player_two(pos=P2_AT):
    """Player Two: a small icy-blue floating light. Returns (ball, its light, its emission socket)."""
    m = mat("player2", ICE_RGB, rough=0.2, emit=0.9, coat=0)
    ball = sphere(pos, (0.001,) * 3, m)
    l = light("POINT", (pos[0], pos[1] - 0.5, pos[2] + 0.1), 0, (0.5, 0.75, 1.0), shadow_soft_size=0.2)
    return ball, l, m.node_tree.nodes.get("Principled BSDF").inputs["Emission Color"]


def p2_fx(b, f, t, size, pos=P2_AT, glow=30.0, rate=1.2, red=0.0):
    """size 0 hides it; red 1 turns it from blue to red."""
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
    """Six dark-blue windows on the back wall. Returns their emission sockets."""
    out = []
    for i, x in enumerate(PANEL_X):
        m = mat("srv%d" % i, (30, 60, 120), rough=0.4, emit=0.5, coat=0)
        box((x, 1.88, 3.2), (0.7, 0.03, 0.6), m, 0.01)
        out.append(m.node_tree.nodes.get("Principled BSDF").inputs["Emission Color"])
    return out


def panel_fx(sockets, f, t, red_at, count, flick=0.0):
    """From red_at on, `count` panels turn red (one more every 0.25 s). flick makes the blue ones twitch."""
    for i, s in enumerate(sockets):
        r = ramp(t, red_at + 0.25 * i, red_at + 0.25 * i + 0.3) if i < count else 0.0
        v = 0.3 + 0.3 * flick * (0.5 + 0.5 * math.sin(3 * t + i * 1.7))
        rgb = mix((int(30 + 225 * v), int(60 * (1 + v)), 120), RED_RGB, r)
        s.default_value = (*lin(tuple(max(0, min(255, int(c))) for c in rgb)), 1.0)
        s.keyframe_insert("default_value", frame=f)


def duo(jay, friend, f, t, jx, jy, kx, ky, at, scared=0.3, talk=0.0, nod=0.1, kai_scared=None):
    """Jay and Kai standing apart, both looking at `at` (x, y). Jay is the narrator, so his mouth moves with `talk`."""
    stand(jay, f, jx, jy, face=face_to(jx, jy, at[0], at[1]), t=t, nod=nod)
    face_anim(jay, f, t, talk, wide=0.4, scared=scared)
    stand(friend, f, kx, ky, face=face_to(kx, ky, at[0], at[1]), t=t, nod=nod * 0.5, phase=1.3)
    face_anim(friend, f, t, 0.0, wide=0.4, scared=scared if kai_scared is None else kai_scared)


def say(env, f, t, a, b):
    """The voice level while the sentence from a to b is spoken."""
    return env[f - 1] if a <= t < b else 0.0


def cam_in(cam, f, t, frames, a=(0.0, -7.2, 2.0), b=(0.0, -6.0, 1.9), la=(0.0, 0.0, 1.4), lb=(0.0, -0.4, 1.5)):
    camera_move(cam, f, t, frames, a, b, la, lb)


def setup(dim=0.5):
    """The room, the two friends, Player Two and the windows."""
    room(dim)
    return toy("JAY"), kai(), player_two(), panels()


# ---- 1: the invite ------------------------------------------------------------------------------------------------------------------------
def join_shot(frames, env, cues):
    room(0.5)
    jay, friend = toy("JAY"), kai()
    sat, two, breath, press = (cu(cues, i) for i in range(4))
    jx, jy = JAY_AT
    kx, ky = KAI_AT
    wash = light("POINT", (0.0, -3.4, 2.4), 0, (0.4, 0.7, 1.0), shadow_soft_size=0.5)
    a1 = card([("ONE NEW", 0.2, WHITE), ("INVITE", 0.3, YELLOW)], (0.0, -0.6, 2.6), 1.6)
    a2 = card([("FROM", 0.2, WHITE), ("PLAYER TWO", 0.26, YELLOW)], (0.0, -0.6, 2.6), 1.6)
    a3 = card([("WE PRESSED", 0.2, WHITE), ("JOIN", 0.3, YELLOW)], (0.0, -0.6, 2.6), 1.6)
    cam = view(40)
    for f in range(1, frames + 1):
        t = f / FPS
        set_energy(wash, f, 70 * ramp(t, two, press))
        duo(jay, friend, f, t, jx, jy, kx, ky, (0.0, 0.0), scared=0.3 + 0.3 * ramp(t, two, press), talk=say(env, f, t, 0.0, frames / FPS))
        pop(a1, f, t, 0.3, stop=two - 0.05)
        pop(a2, f, t, two, stop=press - 0.05)
        pop(a3, f, t, press)
        cam_in(cam, f, t, frames)


# ---- 2: every window shows another server --------------------------------------------------------------------------------------------
def windows_shot(frames, env, cues):
    jay, friend, b, pan = setup(0.5)
    same, windows, dozens, dark, closed = (cu(cues, i) for i in range(5))
    jx, jy = JAY_AT
    kx, ky = KAI_AT
    a1 = card([("EVERY WINDOW", 0.17, WHITE), ("NEW SERVER", 0.22, YELLOW)], (0.0, -0.6, 2.9), 1.6)
    a2 = card([("ALL EMPTY", 0.2, WHITE), ("AND DARK", 0.26, RED)], (0.0, -0.6, 2.9), 1.6)
    cam = view(40)
    for f in range(1, frames + 1):
        t = f / FPS
        p2_fx(b, f, t, 0.0)
        panel_fx(pan, f, t, 99.0, 0, flick=ramp(t, windows, dozens))
        duo(jay, friend, f, t, jx, jy, kx, ky, (0.3, 0.55), scared=0.4, talk=say(env, f, t, 0.0, frames / FPS))
        pop(a1, f, t, windows, stop=dark - 0.05)
        pop(a2, f, t, dark)
        cam_in(cam, f, t, frames, (0.0, -7.2, 2.2), (0.0, -6.2, 2.1), (0.0, 0.0, 1.8), (0.0, 0.4, 2.0))


# ---- 3: the blue light --------------------------------------------------------------------------------------------------------------------
def blue_shot(frames, env, cues):
    jay, friend, b, pan = setup(0.45)
    on, hello, scared_, brother, two = (cu(cues, i) for i in range(5))
    jx, jy = JAY_AT
    kx, ky = KAI_AT
    a1 = card([("A BLUE LIGHT", 0.17, WHITE), ("SWITCHED ON", 0.2, YELLOW)], (0.0, -0.6, 2.9), 1.6)
    a2 = card([("IAN WAS MY", 0.2, WHITE), ("BIG BROTHER", 0.24, YELLOW)], (0.0, -0.6, 2.9), 1.6)
    a3 = card([("I AM", 0.22, WHITE), ("PLAYER TWO", 0.26, YELLOW)], (0.0, -0.6, 2.9), 1.6)
    cam = view(40)
    for f in range(1, frames + 1):
        t = f / FPS
        p2_fx(b, f, t, 0.9 * ramp(t, on, on + 0.5), glow=30.0)
        panel_fx(pan, f, t, 99.0, 0, flick=0.3)
        duo(jay, friend, f, t, jx, jy, kx, ky, (0.3, 0.55), scared=0.4 - 0.2 * ramp(t, hello, brother), talk=say(env, f, t, 0.0, frames / FPS))
        pop(a1, f, t, on, stop=brother - 0.05)
        pop(a2, f, t, brother, stop=two - 0.05)
        pop(a3, f, t, two)
        cam_in(cam, f, t, frames, (0.0, -7.0, 1.9), (0.0, -5.8, 1.8), (0.0, 0.0, 1.4), (0.3, 0.5, 1.5))


# ---- 4: thank you -------------------------------------------------------------------------------------------------------------------------
def thanks_shot(frames, env, cues):
    jay, friend, b, pan = setup(0.5)
    kind, hello, thanks, quiet = (cu(cues, i) for i in range(4))
    jx, jy = JAY_AT
    kx, ky = KAI_AT
    a1 = card([("HE SAID", 0.2, WHITE), ("YOU WERE KIND", 0.24, YELLOW)], (0.0, -0.6, 2.9), 1.6)
    a2 = card([("I WAITED", 0.2, WHITE), ("THANK YOU", 0.26, YELLOW)], (0.0, -0.6, 2.9), 1.6)
    cam = view(40)
    for f in range(1, frames + 1):
        t = f / FPS
        p2_fx(b, f, t, 0.9 * (1 - 0.5 * ramp(t, quiet, quiet + 1.0)), glow=25.0, rate=0.9)
        panel_fx(pan, f, t, 99.0, 0, flick=0.2)
        duo(jay, friend, f, t, jx, jy, kx, ky, (0.3, 0.55), scared=0.1, talk=say(env, f, t, 0.0, frames / FPS), nod=0.15)
        pop(a1, f, t, kind, stop=thanks - 0.05)
        pop(a2, f, t, thanks, stop=quiet - 0.05)
        cam_in(cam, f, t, frames, (0.0, -7.2, 2.0), (0.0, -6.2, 1.9), (0.0, 0.0, 1.4), (0.2, 0.4, 1.4))


# ---- 5: the scroll of names ---------------------------------------------------------------------------------------------------------------
def scroll_shot(frames, env, cues):
    jay, friend, b, pan = setup(0.55)
    lay, crossed, hundreds, waiting = (cu(cues, i) for i in range(4))
    jx, jy = JAY_AT
    kx, ky = KAI_AT
    paper = mat("scroll", (232, 226, 206), rough=0.9, coat=0)
    sc = box((0.3, 0.45, 0.9), (0.9, 0.5, 0.02), paper, 0.01)
    lines = [box((0.3 + dx, 0.45, 0.915), (0.5, 0.02, 0.01), mat("ink", (60, 40, 40), rough=0.8, coat=0), 0) for dx in (-0.12, 0.12)]
    a1 = card([("EVERY NAME", 0.2, WHITE), ("CROSSED OUT", 0.24, RED)], (0.0, -0.6, 2.9), 1.6)
    a2 = card([("HUNDREDS", 0.2, WHITE), ("FORGOTTEN", 0.26, YELLOW)], (0.0, -0.6, 2.9), 1.6)
    a3 = card([("THEY ARE", 0.2, WHITE), ("STILL WAITING", 0.22, YELLOW)], (0.0, -0.6, 2.9), 1.6)
    cam = view(40)
    for f in range(1, frames + 1):
        t = f / FPS
        key(sc, f, loc=(0.3, 0.45, 0.9 + 0.15 * ramp(t, lay, lay + 0.6) - 0.15 if t >= lay else -3.0))
        for i, ln in enumerate(lines):
            key(ln, f, loc=(0.3 + (-0.12, 0.12)[i], 0.45, 0.915 if t >= crossed else -3.0))
        p2_fx(b, f, t, 0.9, glow=30.0)
        panel_fx(pan, f, t, 99.0, 0, flick=0.4 * ramp(t, hundreds, waiting))
        duo(jay, friend, f, t, jx, jy, kx, ky, (0.3, 0.45), scared=0.4, talk=say(env, f, t, 0.0, frames / FPS))
        pop(a1, f, t, crossed, stop=hundreds - 0.05)
        pop(a2, f, t, hundreds, stop=waiting - 0.05)
        pop(a3, f, t, waiting)
        cam_in(cam, f, t, frames, (0.0, -7.0, 1.9), (0.0, -5.8, 1.8), (0.0, 0.0, 1.4), (0.3, 0.5, 1.4))


# ---- 6: one more favor --------------------------------------------------------------------------------------------------------------------
def ask_shot(frames, env, cues):
    jay, friend, b, pan = setup(0.5)
    rest, favor, hello, once = (cu(cues, i) for i in range(4))
    jx, jy = JAY_AT
    kx, ky = KAI_AT
    a1 = card([("ONE MORE", 0.2, WHITE), ("FAVOR", 0.3, YELLOW)], (0.0, -0.6, 2.9), 1.6)
    a2 = card([("SAY HELLO TO", 0.2, WHITE), ("EVERY WINDOW", 0.22, YELLOW)], (0.0, -0.6, 2.9), 1.6)
    cam = view(40)
    for f in range(1, frames + 1):
        t = f / FPS
        p2_fx(b, f, t, 0.9, glow=30.0, rate=1.0)
        panel_fx(pan, f, t, 99.0, 0, flick=0.5 * ramp(t, favor, hello))
        duo(jay, friend, f, t, jx, jy, kx, ky, (0.3, 0.55), scared=0.3, talk=say(env, f, t, 0.0, frames / FPS))
        pop(a1, f, t, favor, stop=hello - 0.05)
        pop(a2, f, t, hello)
        cam_in(cam, f, t, frames, (0.0, -7.2, 2.1), (0.0, -6.0, 2.0), (0.0, 0.0, 1.6), (0.0, 0.4, 1.8))


# ---- 7: Kai doubts ------------------------------------------------------------------------------------------------------------------------
def doubt_shot(frames, env, cues):
    jay, friend, b, pan = setup(0.45)
    grab, lonely, gentle, willthey, silent = (cu(cues, i) for i in range(5))
    jx, jy = -0.6, -1.3
    kx, ky = 0.9, -1.3
    a1 = card([("HUNDREDS OF", 0.2, WHITE), ("LONELY THINGS", 0.22, RED)], (0.0, -0.6, 2.9), 1.6)
    a2 = card([("WILL THEY", 0.2, WHITE), ("ALL BE GENTLE?", 0.2, YELLOW)], (0.0, -0.6, 2.9), 1.6)
    cam = view(40)
    for f in range(1, frames + 1):
        t = f / FPS
        p2_fx(b, f, t, 0.9 * (1 - 0.4 * ramp(t, willthey, silent)), glow=25.0, rate=0.8)
        panel_fx(pan, f, t, 99.0, 0, flick=0.7 * ramp(t, lonely, silent))
        stand(jay, f, jx, jy, face=face_to(jx, jy, kx, ky), t=t, nod=0.1)
        face_anim(jay, f, t, say(env, f, t, 0.0, frames / FPS), wide=0.4, scared=0.4)
        stand(friend, f, kx, ky, face=face_to(kx, ky, jx, jy), t=t, nod=0.1, phase=1.3)
        face_anim(friend, f, t, 0.0, wide=0.5, scared=0.8)
        pop(a1, f, t, lonely, stop=willthey - 0.05)
        pop(a2, f, t, willthey)
        cam_in(cam, f, t, frames, (0.0, -6.8, 1.9), (0.0, -5.6, 1.8), (0.0, -0.8, 1.4), (0.1, -1.0, 1.5))


# ---- 8: the first window ------------------------------------------------------------------------------------------------------------------
def eye_shot(frames, env, cues):
    jay, friend, b, pan = setup(0.4)
    step, hello, crack, whisper, waiting = (cu(cues, i) for i in range(5))
    jx, jy = -0.6, -0.6
    kx, ky = KAI_AT
    a1 = card([("HELLO,", 0.2, WHITE), ("I WHISPERED", 0.26, YELLOW)], (0.0, -0.6, 2.9), 1.6)
    a2 = card([("A RED EYE", 0.2, WHITE), ("OPENED", 0.3, RED)], (0.0, -0.6, 2.9), 1.6)
    a3 = card([("HELLO, JAY", 0.2, WHITE), ("WAITING", 0.26, RED)], (0.0, -0.6, 2.9), 1.6)
    cam = view(40)
    for f in range(1, frames + 1):
        t = f / FPS
        walk = ramp(t, step, hello)
        x = mix((JAY_AT[0],), (jx,), walk)[0]
        y = mix((JAY_AT[1],), (jy,), walk)[0]
        p2_fx(b, f, t, 0.8, glow=22.0, rate=1.0)
        panel_fx(pan, f, t, crack, 2, flick=0.5)
        stand(jay, f, x, y, face=face_to(x, y, -0.2, 1.8), t=t, nod=0.1, step=1.0 if 0 < walk < 1 else 0.0)
        face_anim(jay, f, t, say(env, f, t, 0.0, frames / FPS), wide=0.4, scared=0.4 + 0.5 * ramp(t, crack, whisper))
        stand(friend, f, kx, ky, face=face_to(kx, ky, -0.2, 1.8), t=t, nod=0.05, phase=1.3)
        face_anim(friend, f, t, 0.0, wide=0.5, scared=0.8)
        pop(a1, f, t, hello, stop=crack - 0.05)
        pop(a2, f, t, crack, stop=whisper - 0.05)
        pop(a3, f, t, whisper)
        cam_in(cam, f, t, frames, (0.0, -7.0, 2.1), (0.0, -5.6, 2.0), (0.0, 0.0, 1.8), (-0.2, 0.6, 2.2))


# ---- 9: every window opens ----------------------------------------------------------------------------------------------------------------
def end_shot(frames, env, cues):
    jay, friend, b, pan = setup(0.4)
    opened, eyes, sorry, yes, would, follow_ = (cu(cues, i) for i in range(6))
    jx, jy = JAY_AT
    kx, ky = KAI_AT
    wash = light("POINT", (0.0, -3.4, 2.4), 0, (1.0, 0.1, 0.08), shadow_soft_size=0.5)
    a = card([("EVERY WINDOW", 0.17, WHITE), ("OPENED", 0.3, RED)], (0.0, -0.6, 2.9), 1.6)
    c = card([("I NEEDED YOU", 0.17, WHITE), ("TO SAY YES", 0.24, RED)], (0.0, -0.6, 2.9), 1.6)
    d = card([("WOULD YOU SAY", 0.17, WHITE), ("HELLO?", 0.3, YELLOW)], (0.0, -0.6, 2.9), 1.6)
    for body, z, size, colour, wait in (("FOLLOW", 2.75, 0.2, YELLOW, 0.0), ("FOR PART 15", 2.45, 0.15, WHITE, 0.2)):
        word(body, (0.0, -0.5, z), follow_ + wait, frames, size, colour, drift=0.012, tilt=0.04)
    cam = view(40)
    for f in range(1, frames + 1):
        t = f / FPS
        s = ramp(t, opened, opened + 0.5)
        set_energy(wash, f, 80 * s)
        p2_fx(b, f, t, 0.9, glow=22.0, rate=1.0, red=ramp(t, sorry, yes))
        panel_fx(pan, f, t, opened, 6)
        duo(jay, friend, f, t, jx, jy, kx, ky, (0.0, 1.8), scared=0.3 + 0.6 * s, talk=say(env, f, t, 0.0, follow_), kai_scared=0.3 + 0.7 * s)
        pop(a, f, t, opened, stop=sorry - 0.05)
        pop(c, f, t, yes, stop=would - 0.05)
        pop(d, f, t, would, stop=follow_ - 0.05)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -7.2, 2.1), (0.0, -6.0, 2.0), u), mix((0.0, 0.0, 1.8), (0.0, -0.6, 2.0), u))
        screen_dark(cam, f, t >= frames / FPS - 0.12)


SHOTS = {"join": join_shot, "windows": windows_shot, "blue": blue_shot, "thanks": thanks_shot, "scroll": scroll_shot, "ask": ask_shot,
         "doubt": doubt_shot, "eye": eye_shot, "end": end_shot}


run()
