"""Runs inside Blender: the nine shots of part 13, "The last seat" (the end of the series).
blender -b --factory-startup --python part13.py -- job.json"""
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
BEACON_AT = (0.3, 0.55, 1.5)   # Player One, a floating light above the table
RED_RGB = (255, 40, 40)
GOLD_RGB = (255, 200, 60)


# ---- the room (same as the end of part 12) ------------------------------------------------------------------------------------------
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


# ---- part 13 helpers ----------------------------------------------------------------------------------------------------------------------
def cu(cues, i):
    """The i-th cue (the last one if there are fewer)."""
    return cues[min(i, len(cues) - 1)]


def beat(t, rate=1.6):
    return 0.5 + 0.5 * math.sin(2 * PI * rate * t) ** 8


def set_energy(l, f, energy):
    l.data.energy = energy
    l.data.keyframe_insert("energy", frame=f)


def beacon(pos=BEACON_AT):
    """Player One: a small floating light. Returns (ball, its light, its emission socket)."""
    m = mat("beacon", RED_RGB, rough=0.2, emit=0.9, coat=0)
    ball = sphere(pos, (0.001,) * 3, m)
    l = light("POINT", (pos[0], pos[1] - 0.5, pos[2] + 0.1), 0, (1.0, 0.12, 0.1), shadow_soft_size=0.2)
    return ball, l, m.node_tree.nodes.get("Principled BSDF").inputs["Emission Color"]


def beacon_fx(b, f, t, size, warm, pos=BEACON_AT, glow=40.0, rate=1.4):
    """size 0 hides it; warm 0 is red, 1 is gold."""
    ball, l, socket = b
    rgb = mix(RED_RGB, GOLD_RGB, warm)
    socket.default_value = (*lin(tuple(int(v) for v in rgb)), 1.0)
    socket.keyframe_insert("default_value", frame=f)
    s = max(size * 0.17 * (1 + 0.2 * beat(t, rate)), 0.001)
    key(ball, f, loc=(pos[0], pos[1], pos[2] + 0.06 * math.sin(2 * t)), scale=(s,) * 3)
    l.data.color = tuple(c / 255 for c in rgb)
    l.data.keyframe_insert("color", frame=f)
    set_energy(l, f, size * glow * (0.7 + 0.5 * beat(t, rate)))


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


# ---- 1: the lake ------------------------------------------------------------------------------------------------------------------------------
def lake_shot(frames, env, cues):
    room(0.45)
    jay, friend = toy("JAY"), kai()
    down, still, deep, sleeve, waiting = (cu(cues, i) for i in range(5))
    jx, jy = JAY_AT
    kx, ky = KAI_AT
    b = beacon()
    a1 = card([("DOWN TO", 0.17, WHITE), ("THE LAKE", 0.26, YELLOW)], (0.0, -0.6, 2.6), 1.6)
    a2 = card([("ONE RED LIGHT", 0.17, WHITE), ("BLINKED", 0.24, RED)], (0.0, -0.6, 2.6), 1.6)
    a3 = card([("IT WAS WAITING", 0.17, WHITE), ("FOR US", 0.24, RED)], (0.0, -0.6, 2.6), 1.6)
    cam = view(40)
    for f in range(1, frames + 1):
        t = f / FPS
        s = ramp(t, deep, deep + 0.4)
        beacon_fx(b, f, t, 0.8 * s, 0.0, glow=30.0, rate=0.9 + 0.8 * ramp(t, sleeve, waiting))
        duo(jay, friend, f, t, jx, jy, kx, ky, (0.0, 0.5), scared=0.3 + 0.5 * s, talk=say(env, f, t, 0.0, frames / FPS))
        pop(a1, f, t, 0.3, stop=deep - 0.05)
        pop(a2, f, t, deep, stop=waiting - 0.05)
        pop(a3, f, t, waiting)
        cam_in(cam, f, t, frames)


# ---- 2: a hand from the water ------------------------------------------------------------------------------------------------------------
def hand_shot(frames, env, cues):
    room(0.45)
    jay, friend = toy("JAY"), kai()
    rose, held, screen, hello = (cu(cues, i) for i in range(4))
    jx, jy = JAY_AT
    kx, ky = KAI_AT
    b = beacon()
    phone = box((0.3, 0.55, 1.2), (0.4, 0.06, 0.7), mat("oldphone", (92, 96, 110), rough=0.4), 0.04)
    a1 = card([("A PALE HAND", 0.17, WHITE), ("ROSE UP", 0.26, RED)], (0.0, -0.6, 2.7), 1.6)
    a2 = card([("PLAYER", 0.3, YELLOW), ("ONE", 0.36, RED)], (0.0, -0.6, 2.7), 1.6)
    a3 = card([("HELLO,", 0.2, WHITE), ("JAY", 0.3, RED)], (0.0, -0.6, 2.7), 1.6)
    cam = view(40)
    for f in range(1, frames + 1):
        t = f / FPS
        up = ramp(t, rose, held)
        key(phone, f, loc=(0.3, 0.55, 0.9 + 0.5 * up if t >= rose else -3.0))
        beacon_fx(b, f, t, 0.9, 0.0, glow=35.0)
        duo(jay, friend, f, t, jx, jy, kx, ky, (0.3, 0.55), scared=0.7, talk=say(env, f, t, 0.0, frames / FPS))
        pop(a1, f, t, rose, stop=screen - 0.05)
        pop(a2, f, t, screen, stop=hello - 0.05)
        pop(a3, f, t, hello)
        cam_in(cam, f, t, frames, (0.0, -7.0, 1.9), (0.0, -5.8, 1.8), (0.0, 0.0, 1.3), (0.2, 0.4, 1.3))


# ---- 3: the first kid ----------------------------------------------------------------------------------------------------------------------
def first_shot(frames, env, cues):
    room(0.55)
    jay, friend = toy("JAY"), kai()
    built, closed, left, waited = (cu(cues, i) for i in range(4))
    jx, jy = JAY_AT
    kx, ky = KAI_AT
    b = beacon()
    a1 = card([("PLAYER ONE", 0.17, WHITE), ("BUILT FORT PICKLE", 0.17, YELLOW)], (0.0, -0.6, 2.9), 1.6)
    a2 = card([("THE SERVER", 0.17, WHITE), ("CLOSED", 0.26, RED)], (0.0, -0.6, 2.9), 1.6)
    a3 = card([("NOBODY SAID", 0.17, WHITE), ("GOODBYE", 0.26, RED)], (0.0, -0.6, 2.9), 1.6)
    cam = view(40)
    for f in range(1, frames + 1):
        t = f / FPS
        beacon_fx(b, f, t, 0.8 * (1 - 0.5 * ramp(t, closed, left)), 0.0, glow=20.0, rate=0.8)
        duo(jay, friend, f, t, jx, jy, kx, ky, (0.3, 0.55), scared=0.2, talk=say(env, f, t, 0.0, frames / FPS), nod=0.15)
        pop(a1, f, t, built, stop=closed - 0.05)
        pop(a2, f, t, closed, stop=left - 0.05)
        pop(a3, f, t, left)
        cam_in(cam, f, t, frames)


# ---- 4: it only wanted a friend --------------------------------------------------------------------------------------------------------
def lonely_shot(frames, env, cues):
    room(0.55)
    jay, friend = toy("JAY"), kai()
    faces, stay, hello, tries, back = (cu(cues, i) for i in range(5))
    jx, jy = JAY_AT
    kx, ky = KAI_AT
    b = beacon()
    a1 = card([("IT NEVER WANTED", 0.17, WHITE), ("OUR FACES", 0.24, RED)], (0.0, -0.6, 2.9), 1.6)
    a2 = card([("IT WANTED A FRIEND", 0.15, WHITE), ("WHO WOULD STAY", 0.18, YELLOW)], (0.0, -0.6, 2.9), 1.6)
    a3 = card([("EVERY INVITE", 0.17, WHITE), ("WAS A HELLO", 0.24, YELLOW)], (0.0, -0.6, 2.9), 1.6)
    cam = view(40)
    for f in range(1, frames + 1):
        t = f / FPS
        beacon_fx(b, f, t, 0.8, 0.3 * ramp(t, stay, hello), glow=25.0, rate=1.0)
        duo(jay, friend, f, t, jx, jy, kx, ky, (0.3, 0.55), scared=0.3 * (1 - ramp(t, stay, hello)), talk=say(env, f, t, 0.0, frames / FPS))
        pop(a1, f, t, faces, stop=stay - 0.05)
        pop(a2, f, t, stay, stop=hello - 0.05)
        pop(a3, f, t, hello)
        cam_in(cam, f, t, frames, (0.0, -7.2, 2.0), (0.0, -6.2, 1.9), (0.0, 0.0, 1.4), (0.2, 0.4, 1.4))


# ---- 5: hello, Player One ------------------------------------------------------------------------------------------------------------------
def hello_shot(frames, env, cues):
    room(0.55)
    jay, friend = toy("JAY"), kai()
    did, hello, name, sorry = (cu(cues, i) for i in range(4))
    jx, jy = -0.6, -1.0          # Jay steps forward, Kai stays back
    kx, ky = KAI_AT
    b = beacon()
    a1 = card([("HELLO,", 0.2, WHITE), ("PLAYER ONE", 0.26, YELLOW)], (0.0, -0.6, 2.9), 1.6)
    a2 = card([("MY NAME", 0.2, WHITE), ("IS JAY", 0.3, YELLOW)], (0.0, -0.6, 2.9), 1.6)
    a3 = card([("I AM SORRY", 0.17, WHITE), ("WE LEFT", 0.26, WHITE)], (0.0, -0.6, 2.9), 1.6)
    cam = view(40)
    for f in range(1, frames + 1):
        t = f / FPS
        walk = ramp(t, did, hello)
        x = mix((JAY_AT[0],), (jx,), walk)[0]
        beacon_fx(b, f, t, 0.8, 0.0, glow=25.0, rate=1.0)
        stand(jay, f, x, jy, face=face_to(x, jy, 0.3, 0.55), t=t, nod=0.2, step=1.0 if 0 < walk < 1 else 0.0)
        face_anim(jay, f, t, say(env, f, t, 0.0, frames / FPS), wide=0.4, scared=0.2)
        stand(friend, f, kx, ky, face=face_to(kx, ky, 0.3, 0.55), t=t, nod=0.05, phase=1.3)
        face_anim(friend, f, t, 0.0, wide=0.5, scared=0.4)
        pop(a1, f, t, hello, stop=name - 0.05)
        pop(a2, f, t, name, stop=sorry - 0.05)
        pop(a3, f, t, sorry)
        cam_in(cam, f, t, frames, (0.0, -7.2, 2.0), (0.0, -6.0, 1.9), (0.0, 0.0, 1.4), (0.0, -0.2, 1.5))


# ---- 6: the number one becomes the letter I -------------------------------------------------------------------------------------------
def name_shot(frames, env, cues):
    room(0.55)
    jay, friend = toy("JAY"), kai()
    gold, melt, bent, ian = (cu(cues, i) for i in range(4))
    jx, jy = JAY_AT
    kx, ky = KAI_AT
    b = beacon()
    a1 = card([("THE RED LIGHT", 0.17, WHITE), ("TURNED GOLD", 0.22, YELLOW)], (0.0, -0.6, 2.9), 1.6)
    a2 = card([("THE NUMBER ONE", 0.17, WHITE), ("BECAME AN I", 0.22, YELLOW)], (0.0, -0.6, 2.9), 1.6)
    a3 = card([("HIS NAME", 0.2, WHITE), ("WAS IAN", 0.3, YELLOW)], (0.0, -0.6, 2.9), 1.6)
    cam = view(40)
    for f in range(1, frames + 1):
        t = f / FPS
        beacon_fx(b, f, t, 0.9 + 0.2 * ramp(t, melt, ian), ramp(t, gold, gold + 0.8), glow=30.0 + 30.0 * ramp(t, gold, ian), rate=1.0)
        duo(jay, friend, f, t, jx, jy, kx, ky, (0.3, 0.55), scared=0.3 * (1 - ramp(t, gold, melt)), talk=say(env, f, t, 0.0, frames / FPS))
        pop(a1, f, t, gold, stop=bent - 0.05)
        pop(a2, f, t, bent, stop=ian - 0.05)
        pop(a3, f, t, ian)
        cam_in(cam, f, t, frames, (0.0, -7.0, 1.9), (0.0, -5.8, 1.8), (0.0, 0.0, 1.4), (0.3, 0.5, 1.5))


# ---- 7: a seat to sit in ------------------------------------------------------------------------------------------------------------------
def chair_shot(frames, env, cues):
    room(0.55)
    jay, friend = toy("JAY"), kai()
    smiled, thanks, take, sit, pulled = (cu(cues, i) for i in range(5))
    jx, jy = JAY_AT
    kx, ky = KAI_AT
    b = beacon()
    a1 = card([("A REAL", 0.2, WHITE), ("SMILE", 0.3, YELLOW)], (0.0, -0.6, 2.9), 1.6)
    a2 = card([("THANK YOU", 0.17, WHITE), ("FOR THE SEAT", 0.2, YELLOW)], (0.0, -0.6, 2.9), 1.6)
    a3 = card([("NOT TO TAKE IT", 0.17, WHITE), ("JUST TO SIT", 0.2, WHITE)], (0.0, -0.6, 2.9), 1.6)
    cam = view(40)
    for f in range(1, frames + 1):
        t = f / FPS
        glide = ramp(t, pulled, pulled + 1.2)
        pos = mix(BEACON_AT, (THIRD[0], THIRD[1] - 0.1, 1.15), glide)
        beacon_fx(b, f, t, 1.0, 1.0, pos=pos, glow=45.0, rate=1.0)
        duo(jay, friend, f, t, jx, jy, kx, ky, THIRD, scared=0.0, talk=say(env, f, t, 0.0, frames / FPS), nod=0.15)
        pop(a1, f, t, smiled, stop=thanks - 0.05)
        pop(a2, f, t, thanks, stop=take - 0.05)
        pop(a3, f, t, take, stop=pulled - 0.05)
        cam_in(cam, f, t, frames, (0.0, -7.2, 2.0), (0.0, -6.2, 1.9), (0.0, 0.0, 1.4), (0.3, 0.8, 1.4))


# ---- 8: the lights glow gold --------------------------------------------------------------------------------------------------------------
def gold_shot(frames, env, cues):
    room(0.5)
    jay, friend = toy("JAY"), kai()
    lights, sat, waved, empty_ = (cu(cues, i) for i in range(4))
    jx, jy = JAY_AT
    kx, ky = KAI_AT
    seat = (THIRD[0], THIRD[1] - 0.1, 1.15)
    b = beacon(seat)
    warm = light("POINT", (0.0, -3.0, 2.4), 0, (1.0, 0.75, 0.3), shadow_soft_size=0.6)
    a1 = card([("THE LIGHTS", 0.17, WHITE), ("GLOWED GOLD", 0.22, YELLOW)], (0.0, -0.6, 2.9), 1.6)
    a2 = card([("IAN WAVED", 0.2, WHITE), ("GOODBYE", 0.28, YELLOW)], (0.0, -0.6, 2.9), 1.6)
    a3 = card([("THE ROOM", 0.2, WHITE), ("WAS WARM", 0.26, YELLOW)], (0.0, -0.6, 2.9), 1.6)
    cam = view(40)
    for f in range(1, frames + 1):
        t = f / FPS
        fade = ramp(t, waved + 0.4, empty_)
        set_energy(warm, f, 100 * ramp(t, lights, sat))
        beacon_fx(b, f, t, 1.0 * (1 - fade), 1.0, pos=seat, glow=45.0 * (1 - fade) + 1.0, rate=1.0)
        duo(jay, friend, f, t, jx, jy, kx, ky, THIRD, scared=0.0, talk=say(env, f, t, 0.0, frames / FPS), nod=0.2)
        pop(a1, f, t, lights, stop=waved - 0.05)
        pop(a2, f, t, waved, stop=empty_ - 0.05)
        pop(a3, f, t, empty_)
        cam_in(cam, f, t, frames, (0.0, -7.0, 2.0), (0.0, -6.0, 1.9), (0.0, 0.0, 1.4), (0.3, 0.8, 1.4))


# ---- 9: the last invite ------------------------------------------------------------------------------------------------------------------
def end_shot(frames, env, cues):
    room(0.55)
    jay, friend = toy("JAY"), kai()
    secret, spin, buzzed, invite, join, follow_ = (cu(cues, i) for i in range(6))
    jx, jy = JAY_AT
    kx, ky = KAI_AT
    wash = light("POINT", (0.0, -3.4, 2.4), 0, (1.0, 0.1, 0.08), shadow_soft_size=0.5)
    a = card([("JUMP, JUMP,", 0.2, WHITE), ("SPIN", 0.3, YELLOW)], (0.0, -0.6, 2.9), 1.6)
    b = card([("ONE NEW INVITE", 0.17, WHITE), ("FROM PLAYER TWO", 0.17, RED)], (0.0, -0.6, 2.9), 1.6)
    c = card([("WOULD YOU", 0.2, WHITE), ("JOIN?", 0.3, YELLOW)], (0.0, -0.6, 2.9), 1.6)
    for body, z, size, colour, wait in (("FOLLOW", 2.75, 0.2, YELLOW, 0.0), ("FOR PART 14", 2.45, 0.15, WHITE, 0.2)):
        word(body, (0.0, -0.5, z), follow_ + wait, frames, size, colour, drift=0.012, tilt=0.04)
    cam = view(40)
    for f in range(1, frames + 1):
        t = f / FPS
        dance = ramp(t, secret, spin) * (1 - ramp(t, buzzed, buzzed + 0.2))
        hop = 0.25 * abs(math.sin(7 * (t - secret))) * dance
        s = ramp(t, invite, invite + 0.5)
        set_energy(wash, f, 80 * s)
        stand(jay, f, jx, jy, face=face_to(jx, jy, kx, ky) + 0.6 * math.sin(6 * t) * dance, t=t, hop=hop,
              nod=0.1)
        face_anim(jay, f, t, say(env, f, t, 0.0, follow_), wide=0.5, scared=0.1 + 0.7 * s)
        stand(friend, f, kx, ky, face=face_to(kx, ky, jx, jy) - 0.6 * math.sin(6 * t) * dance, t=t, hop=hop, nod=0.1, phase=1.3)
        face_anim(friend, f, t, 0.0, wide=0.5, scared=0.1 + 0.7 * s)
        pop(a, f, t, secret, stop=buzzed - 0.05)
        pop(b, f, t, invite, stop=join - 0.05)
        pop(c, f, t, join, stop=follow_ - 0.05)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -7.2, 2.0), (0.0, -6.0, 1.9), u), mix((0.0, 0.0, 1.4), (0.0, -1.0, 1.5), u))
        screen_dark(cam, f, t >= frames / FPS - 0.12)


SHOTS = {"lake": lake_shot, "hand": hand_shot, "first": first_shot, "lonely": lonely_shot, "hello": hello_shot, "name": name_shot,
         "chair": chair_shot, "gold": gold_shot, "end": end_shot}


run()
