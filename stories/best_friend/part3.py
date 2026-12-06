"""Runs inside Blender: the ten shots of part 3, "Which mom is real?".
blender -b --factory-startup --python part3.py -- job.json"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
WORLD = os.path.join(HERE, "world.py")
exec(compile(open(WORLD, encoding="utf-8").read(), WORLD, "exec"))   # the cast, the places and run()


MOM_LOOK = dict(shirt=(232, 120, 150), pants=(80, 70, 118), hair=(70, 40, 28), style="long", outfit="stripe")
CAST.update({"MOM": dict(MOM_LOOK), "COPY": dict(MOM_LOOK)})
PURPLE = (200, 160, 255)
NIGHT = (14, 20, 52)


def face_to(x0, y0, x1, y1):
    """The turn that makes a toy at (x0, y0) look at (x1, y1) (a toy with face=0 looks towards the camera, along -y)."""
    return math.atan2(x1 - x0, -(y1 - y0))


def eye_glow(c, f, amount):
    """Eyes that can go from dark to glowing red, frame by frame (this toy only)."""
    if "_glow" not in c:
        m = mat("eyeglow%d" % id(c), (18, 14, 16), rough=0.12, coat=1.0)
        p = m.node_tree.nodes.get("Principled BSDF")
        p.inputs["Emission Color"].default_value = (*lin((255, 0, 0)), 1.0)
        for e in c["eyes"]:
            for o in bpy.data.objects:
                if o.parent == e:
                    o.data.materials[0] = m
        c["_glow"] = p.inputs["Emission Strength"]
    c["_glow"].default_value = 6.0 * amount
    c["_glow"].keyframe_insert("default_value", frame=f)


def hall(sky_colour=NIGHT, warm=1.0, opened=-1.9):
    """Downstairs at night, the front door in the back wall (returns its hinge). warm dims the lamps."""
    sky(sky_colour, 0.7)
    box((0, 4, -0.15), (30, 20, 0.3), mat("hallfloor", (150, 100, 66), rough=0.65), 0)
    wall = mat("hallwall", (196, 140, 112), rough=0.9, coat=0)
    box((-2.85, 2.2, 3.6), (3.4, 0.2, 7.2), wall, 0)
    box((2.2, 2.2, 3.6), (3.9, 0.2, 7.2), wall, 0)
    box((-0.45, 2.2, 5.15), (1.5, 0.2, 4.2), wall, 0)
    trim = mat("halltrim", (240, 234, 224), rough=0.55)
    for x in (-1.2, 0.3):
        box((x, 2.08, 1.52), (0.12, 0.08, 3.05), trim, 0.02)
    box((-0.45, 2.08, 3.1), (1.62, 0.08, 0.12), trim, 0.02)
    hinge = empty((-1.15, 2.05, 0))
    box((0.7, 0, 1.5), (1.4, 0.09, 3.0), mat("frontdoor", (160, 60, 56), rough=0.55), 0.03, hinge)
    sphere((1.22, -0.08, 1.4), (0.07,) * 3, mat("brass", (240, 190, 60), rough=0.2), hinge)
    hinge.rotation_euler = (0, 0, opened)
    sphere((0.0, 7.0, 3.4), (0.3, 0.05, 0.3), mat("moon", (255, 246, 216), emit=4.0))
    box((1.35, 2.07, 2.45), (0.8, 0.05, 0.65), trim, 0.02)
    box((1.35, 2.03, 2.45), (0.68, 0.02, 0.53), mat("photo", (120, 170, 220), rough=0.5), 0.01)
    light("AREA", (2.0, -3.5, 3.4), 120 * warm, (1.0, 0.78, 0.55))
    light("AREA", (-2.2, -2.0, 3.0), 40 * warm + 12, (0.7, 0.75, 1.0))
    light("POINT", (1.2, 0.6, 3.2), 55 * warm, (1.0, 0.72, 0.4), shadow_soft_size=0.4)
    return hinge


def under_front():
    """The red light seen under the front door, with its glow on the floor."""
    strip = box((-0.45, 2.0, 0.05), (1.35, 0.05, 0.07), mat("under", (255, 30, 30), emit=7.0), 0.01)
    glow = light("POINT", (-0.45, 1.5, 0.25), 20, (1.0, 0.08, 0.08), shadow_soft_size=0.25)
    return strip, glow


def red_under(under, f, amount):
    strip, glow = under
    key(strip, f, scale=(1, 1, 1) if amount > 0.05 else (0.001,) * 3)
    glow.data.energy = 45 * amount
    glow.data.keyframe_insert("energy", frame=f)


def rattle(hinge, f, t, hits, base=0.0):
    shake = sum(math.sin(PI * ramp(t, h, h + 0.16)) for h in hits)
    key(hinge, f, rot=(0, 0, base + 0.05 * shake))


def burst(origin, start, frames, n=18, power=2.6):
    """The copy breaking into blocks: they fly out, fall and shrink away."""
    shades = ((232, 120, 150), (255, 206, 168), (70, 40, 28), (80, 70, 118), (255, 60, 60))
    for i in range(n):
        shade = shades[i % len(shades)]
        o = box(origin, (0.17, 0.17, 0.17), mat("chunk%d" % (i % len(shades)), shade, emit=1.2 if shade[0] == 255 and shade[1] == 60 else 0.0), 0.02)
        a, b = i * 2.399, math.sin(i * 12.9898) * 0.5 + 0.5
        vx, vy, vz = math.cos(a) * power * (0.5 + b), -0.7 * (0.3 + b) + 0.5 * math.sin(a), 1.5 + 2.2 * b
        spin = 4 + 6 * b
        for f in range(1, frames + 1):
            u = f / FPS - start
            if u < 0:
                key(o, f, loc=origin, scale=(0.001,) * 3)
                continue
            key(o, f, loc=(origin[0] + vx * u, origin[1] + vy * u, max(origin[2] + vz * u - 4.4 * u * u, 0.1)),
                rot=(spin * u, spin * 0.7 * u, spin * 0.4 * u), scale=(max(1.0 - ramp(u, 1.0, 1.9), 0.001),) * 3)


MOM_L, MOM_R, JAY_AT = (-1.3, 0.3), (1.5, 0.3), (0.1, -1.3)


# ---- 1: the stairs --------------------------------------------------------------------------------------------------------------
def stairs(frames, env, cues):
    hall()
    jay, mum, visitor = toy("JAY"), toy("MOM"), kai("FAKE")
    red_eyes(visitor)
    ran, stood, fake, said = cues[0], cues[1], cues[2], cues[3]
    open_door = card([("THE FRONT DOOR", 0.14, WHITE), ("IS OPEN", 0.22, RED)], (0.15, -0.3, 3.5), 1.6)
    yes = card([("MOM SAID", 0.17, WHITE), ("YES", 0.36, GREEN)], (0.2, -0.3, 3.3), 1.5)
    cam = lens(3.8)
    cam.data.lens = 40
    for f in range(1, frames + 1):
        t = f / FPS
        run = ramp(t, ran, stood + 0.2)
        x, y = 3.0 - 1.6 * run, -3.0 + 2.2 * run
        stand(jay, f, x, y, face=-2.4 + 0.3 * run, t=t, step=1.0 if t < stood + 0.2 else 0.0, nod=0.1)
        face_anim(jay, f, t, 0.0, wide=0.4 + 0.5 * ramp(t, fake, fake + 0.4), scared=0.6 + 0.4 * ramp(t, fake, said))
        stand(mum, f, 0.9, 0.6, face=-1.25, t=t)
        face_anim(mum, f, t, 0.0)
        stand(visitor, f, -0.55, 1.35, face=0.25 - 0.25 * ramp(t, fake, fake + 0.5), t=t, nod=0.1)
        face_anim(visitor, f, t, 0.0, scared=-0.9)
        grin(visitor, f, ramp(t, fake, fake + 0.5))
        pop(open_door, f, t, stood + 0.3, stop=fake - 0.15)
        pop(yes, f, t, said)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.9, -8.8, 2.5), (0.6, -7.6, 2.3), u), mix((0.6, 0.4, 1.6), (0.4, 0.8, 1.65), u))


# ---- 2: it copies Mom ----------------------------------------------------------------------------------------------------------
def copy(frames, env, cues):
    hall()
    jay, mum, visitor, twin = toy("JAY"), toy("MOM"), kai("FAKE"), toy("COPY")
    red_eyes(visitor)
    eyes, begins, face_c, hair_c, shirt_c = cues[0], cues[1], cues[2], cues[3], cues[4]
    scan = card([("COPYING...", 0.2, RED)], (-0.25, 0.6, 3.5), 1.6)
    words = [card([(w, 0.3, YELLOW)], (-0.25, 0.6, 3.5), 1.3) for w in ("FACE", "HAIR", "SHIRT")]
    flash = light("POINT", (-0.2, 0.2, 2.0), 0, (1.0, 0.12, 0.12), shadow_soft_size=0.4)
    cam = lens(3.8)
    cam.data.lens = 40
    spot = (-0.55, 1.35)
    for f in range(1, frames + 1):
        t = f / FPS
        turn = ramp(t, eyes + 0.1, eyes + 0.9)
        stand(mum, f, 0.9, 0.6, face=-1.25, t=t)
        face_anim(mum, f, t, 0.0)
        stand(jay, f, 1.55, -1.0, face=-2.2, t=t, nod=0.1, step=0.0)
        face_anim(jay, f, t, 0.0, wide=0.8, scared=1.0)
        stand(visitor, f, spot[0], spot[1], face=0.25 + 0.85 * turn, t=t, nod=0.1)
        face_anim(visitor, f, t, 0.0, scared=-0.9)
        grin(visitor, f, 1.0)
        stand(twin, f, spot[0], spot[1], face=1.1, t=t + 0.4)
        face_anim(twin, f, t, 0.0)
        eye_glow(twin, f, 1.0 - ramp(t, face_c, hair_c))
        grin(twin, f, 0.35 * ramp(t, face_c, hair_c))
        copying = begins <= t < face_c
        blink = copying and int(t * 9) % 2 == 0           # it flickers between the two while it copies
        done = t >= face_c
        key(visitor["root"], f, scale=(SIZE,) * 3 if (not done and not blink) else (0.001,) * 3)
        key(twin["root"], f, scale=(SIZE,) * 3 if (done or (copying and blink)) else (0.001,) * 3)
        flash.data.energy = 90 * math.sin(PI * ramp(t, begins - 0.1, face_c)) * (0.5 + 0.5 * (int(t * 12) % 2))
        flash.data.keyframe_insert("energy", frame=f)
        pop(scan, f, t, begins, stop=face_c - 0.1)
        for card_, start, stop in zip(words, (face_c, hair_c, shirt_c), (hair_c - 0.05, shirt_c - 0.05, frames / FPS)):
            pop(card_, f, t, start, stop=stop if stop < frames / FPS else None)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.9, -8.4, 2.4), (0.3, -6.8, 2.25), u), mix((0.5, 0.8, 1.65), (0.1, 1.0, 1.7), u))


# ---- 3: two moms ------------------------------------------------------------------------------------------------------------------
def two_moms(frames, env, cues, shot="two"):
    hall()
    jay, real, fake = toy("JAY"), toy("MOM"), toy("COPY")
    return jay, real, fake


def two(frames, env, cues):
    jay, real, fake = two_moms(frames, env, cues)
    now, said, only = cues[0], cues[1], cues[2]
    tag_l = card([("MOM", 0.2, WHITE)], (MOM_L[0], -0.2, 3.45), 0.95)
    tag_r = card([("MOM", 0.2, WHITE)], (MOM_R[0], -0.2, 3.45), 0.95)
    verdict = card([("ONLY ONE", 0.17, WHITE), ("IS REAL", 0.3, RED)], (0.1, -1.0, 3.2), 1.55)
    cam = lens(3.8)
    cam.data.lens = 38
    for f in range(1, frames + 1):
        t = f / FPS
        talk = env[f - 1] if said <= t < only - 0.05 else 0.0
        stand(real, f, MOM_L[0], MOM_L[1], face=face_to(*MOM_L, *JAY_AT), t=t)
        face_anim(real, f, t, talk)
        stand(fake, f, MOM_R[0], MOM_R[1], face=face_to(*MOM_R, *JAY_AT), t=t + 0.3)
        face_anim(fake, f, t, talk)
        stand(jay, f, JAY_AT[0], JAY_AT[1], face=0.0 + 0.5 * math.sin(1.4 * t) * ramp(t, said, said + 0.5), t=t, nod=0.12)
        face_anim(jay, f, t, 0.0, wide=0.6 + 0.3 * ramp(t, only, only + 0.3), scared=0.8)
        pop(tag_l, f, t, said + 0.15, stop=only - 0.1)
        pop(tag_r, f, t, said + 0.15, stop=only - 0.1)
        pop(verdict, f, t, only)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.1, -9.2, 2.3), (0.1, -8.4, 2.2), u), (0.1, 0.0, 1.55))


# ---- 4: the question -------------------------------------------------------------------------------------------------------------------
def ask(frames, env, cues):
    jay, real, fake = two_moms(frames, env, cues)
    then, wrong, song = cues[0], cues[1], cues[2]
    one = card([("IT ALWAYS GETS", 0.15, WHITE), ("ONE THING", 0.2, RED), ("WRONG", 0.2, RED)], (0.1, -1.0, 3.3), 1.6)
    question = card([("what song do you", 0.15, WHITE), ("sing me every night?", 0.15, GREEN)], (0.1, -1.0, 3.1), 1.9)
    cam = lens(3.8)
    cam.data.lens = 40
    for f in range(1, frames + 1):
        t = f / FPS
        stand(real, f, MOM_L[0], MOM_L[1], face=face_to(*MOM_L, *JAY_AT), t=t)
        face_anim(real, f, t, 0.0)
        stand(fake, f, MOM_R[0], MOM_R[1], face=face_to(*MOM_R, *JAY_AT), t=t + 0.3)
        face_anim(fake, f, t, 0.0)
        stand(jay, f, JAY_AT[0], JAY_AT[1], face=0.15, t=t, nod=0.1)
        face_anim(jay, f, t, env[f - 1] if t >= song else 0.0, wide=0.6, scared=0.8)
        pop(one, f, t, wrong, stop=song - 0.1)
        pop(question, f, t, song + 0.1)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.1, -8.8, 2.2), (0.1, -6.2, 2.0), u), mix((0.1, 0.0, 1.5), (0.1, -0.6, 1.7), u))


# ---- 5: the answers -------------------------------------------------------------------------------------------------------------------
def answer(frames, env, cues):
    jay, real, fake = two_moms(frames, env, cues)
    hum, second, red = cues[0], cues[1], cues[2]
    song = card([("la la la...", 0.24, YELLOW)], (MOM_L[0] + 0.45, -0.2, 3.4), 1.5)
    no_idea = card([("I don't", 0.17, WHITE), ("remember.", 0.17, WHITE)], (MOM_R[0] - 0.25, -0.2, 3.4), 1.25)
    glare = light("POINT", (MOM_R[0], -0.6, 2.2), 0, (1.0, 0.1, 0.1), shadow_soft_size=0.3)
    cam = lens(3.8)
    cam.data.lens = 40
    for f in range(1, frames + 1):
        t = f / FPS
        humming = hum + 0.2 < t < second - 0.1
        stand(real, f, MOM_L[0], MOM_L[1], face=face_to(*MOM_L, *JAY_AT), t=t, nod=0.04 * math.sin(4 * t) if humming else 0.0)
        face_anim(real, f, t, 0.35 + 0.35 * math.sin(11 * t) if humming else 0.0)
        glow = ramp(t, red, red + 0.4)
        stand(fake, f, MOM_R[0], MOM_R[1], face=mix((face_to(*MOM_R, *JAY_AT),), (0.0,), glow)[0], t=t + 0.3, nod=0.1 * glow)
        face_anim(fake, f, t, env[f - 1] if second <= t < red - 0.1 else 0.0, wide=0.4 * glow)
        eye_glow(fake, f, glow)
        grin(fake, f, glow) if t >= red else None
        stand(jay, f, JAY_AT[0], JAY_AT[1], face=0.15 + 0.2 * ramp(t, second, red), t=t, nod=0.08)
        face_anim(jay, f, t, 0.0, wide=0.6 + 0.4 * glow, scared=0.8 + 0.2 * glow)
        glare.data.energy = 25 * glow
        glare.data.keyframe_insert("energy", frame=f)
        pop(song, f, t, hum + 0.1, stop=second - 0.15)
        pop(no_idea, f, t, second + 0.1)
        u = ramp(t, 0.0, frames / FPS)
        v = ramp(t, red - 0.2, red + 0.6)
        aim(cam, f, mix(mix((0.1, -8.4, 2.2), (0.5, -7.2, 2.1), u), (1.3, -4.4, 2.0), v), mix(mix((0.1, 0.0, 1.5), (0.4, 0.0, 1.6), u), (1.5, 0.3, 1.95), v))


# ---- 6: say no ------------------------------------------------------------------------------------------------------------------------
def no(frames, env, cues):
    jay, real, fake = two_moms(frames, env, cues)
    came, shout, said_no, welcome = cues[0], cues[1], cues[2], cues[3]
    rule = card([("it only came in", 0.14, WHITE), ("because Mom said", 0.14, WHITE), ("YES", 0.3, GREEN)], (0.1, -1.0, 3.3), 1.7)
    word("MOM, SAY NO!", (0.1, -1.0, 3.2), shout, frames, 0.3, YELLOW, stop=said_no - 0.1, drift=0.03)
    word("NO.", (-0.3, -1.0, 3.3), said_no, frames, 0.55, RED, stop=welcome - 0.05, drift=0.02)
    notwelcome = card([("YOU ARE NOT", 0.17, WHITE), ("WELCOME HERE", 0.2, RED)], (-0.3, -1.0, 3.2), 1.75)
    cam = lens(3.8)
    cam.data.lens = 40
    for f in range(1, frames + 1):
        t = f / FPS
        step = ramp(t, said_no - 0.2, said_no + 0.6)
        aside = ramp(t, shout, shout + 0.6)
        mx, my = MOM_L[0] + 1.8 * step, MOM_L[1] - 0.3 * step
        speaking = said_no <= t
        stand(real, f, mx, my, face=mix((face_to(*MOM_L, *JAY_AT),), (1.8,), step)[0], t=t, step=0.5 if 0 < step < 1 else 0.0)
        face_anim(real, f, t, env[f - 1] if speaking else 0.0, wide=0.2 * step, scared=-0.5 * step)
        flinch = ramp(t, said_no, said_no + 0.4)
        stand(fake, f, MOM_R[0] + 0.25 * flinch, MOM_R[1], face=face_to(*MOM_R, *JAY_AT) + 0.3 * flinch, t=t + 0.3, crouch=0.25 * flinch,
              shake=0.01 * math.sin(45 * t) * flinch)
        face_anim(fake, f, t, 0.0, wide=0.5 + 0.5 * flinch, scared=-0.5)
        eye_glow(fake, f, 1.0)
        grin(fake, f, 1.0 - 0.6 * flinch)
        stand(jay, f, JAY_AT[0] - 0.8 * aside, JAY_AT[1] - 0.1 * aside, face=0.0 + 0.5 * ramp(t, said_no, said_no + 0.5), t=t, hop=0.1 * math.sin(PI * ramp(t, shout, shout + 0.4)))
        face_anim(jay, f, t, env[f - 1] if shout <= t < said_no - 0.1 else 0.0, wide=0.7, scared=0.9)
        pop(rule, f, t, came, stop=shout - 0.1)
        pop(notwelcome, f, t, welcome)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.1, -8.6, 2.2), (0.4, -7.2, 2.1), u), mix((0.1, 0.0, 1.55), (0.5, 0.0, 1.7), u))


# ---- 7: it breaks ---------------------------------------------------------------------------------------------------------------------
def vanish(frames, env, cues):
    jay, real, fake = two_moms(frames, env, cues)
    scream, cracked, gone = cues[0], cues[1], cues[2]
    mx, my = MOM_L[0] + 1.8, MOM_L[1] - 0.3
    flash = light("POINT", (MOM_R[0] + 0.25, -0.6, 2.2), 0, (1.0, 0.2, 0.2), shadow_soft_size=0.4)
    burst((MOM_R[0] + 0.25, MOM_R[1], 1.6), cracked, frames)
    over = word("GONE.", (0.6, -1.0, 3.2), gone, frames, 0.5, GREEN, drift=0.02)
    cam = lens(3.8)
    cam.data.lens = 40
    for f in range(1, frames + 1):
        t = f / FPS
        stand(real, f, mx, my, face=1.8, t=t)
        face_anim(real, f, t, 0.0, scared=-0.5)
        stand(fake, f, MOM_R[0] + 0.25, MOM_R[1], face=face_to(*MOM_R, *JAY_AT) + 0.3, t=t + 0.3, crouch=0.25, shake=0.018 * math.sin(55 * t))
        face_anim(fake, f, t, 1.0 if t < cracked else 0.0, wide=1.0)
        eye_glow(fake, f, 1.0)
        key(fake["root"], f, scale=(SIZE,) * 3 if t < cracked else (0.001,) * 3)
        flash.data.energy = 600 * math.sin(PI * ramp(t, cracked - 0.1, cracked + 0.5))
        flash.data.keyframe_insert("energy", frame=f)
        stand(jay, f, JAY_AT[0] - 0.8, JAY_AT[1] - 0.1, face=0.5, t=t, nod=0.08, hop=0.0)
        face_anim(jay, f, t, 0.0, wide=0.9 - 0.5 * ramp(t, gone, gone + 0.6), scared=0.9 - 0.8 * ramp(t, gone, gone + 0.6))
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.5, -7.4, 2.1), (0.4, -8.2, 2.2), u), mix((0.7, 0.2, 1.7), (0.4, 0.0, 1.6), u))


# ---- 8: the hug ------------------------------------------------------------------------------------------------------------------------
def hug(frames, env, cues):
    hinge = hall(warm=0.8, opened=0.0)
    jay, mum = toy("JAY"), toy("MOM")
    phone_in_hand(jay)
    hugged, text, knock = cues[0], cues[1], cues[2]
    message = card([("NEW MESSAGE", 0.11, GREY), ("Kai", 0.2, GREEN), ("I'm on my way.", 0.15, WHITE)], (0.15, -0.4, 3.3), 1.6)
    hits = (knock + 0.05, knock + 0.5, knock + 0.95)
    for body, x, z, at in (("KNOCK", -0.9, 3.2, hits[0]), ("KNOCK", -0.3, 3.6, hits[1]), ("KNOCK", 0.2, 3.2, hits[2])):
        word(body, (x, 1.7, z), at, frames, 0.3, RED, drift=0.02)
    under = under_front()
    cam = lens(3.8)
    cam.data.lens = 38
    for f in range(1, frames + 1):
        t = f / FPS
        close = ramp(t, hugged, hugged + 0.8)
        stand(mum, f, -0.95 + 0.6 * close, -0.2, face=1.45, t=t, arms=both(-1.35, 0.12, -0.35) if close > 0.5 else None)
        face_anim(mum, f, t, 0.0)
        stand(jay, f, 0.85 - 0.45 * close, -0.2, face=-1.5 + 0.9 * ramp(t, text, text + 0.4), t=t, arms=HOLD if t >= text else (both(-1.2, 0.1, -0.35) if close > 0.5 else None))
        face_anim(jay, f, t, 0.0, wide=0.3 + 0.7 * ramp(t, knock, knock + 0.3), scared=0.2 + 0.8 * ramp(t, text, knock))
        pop(message, f, t, text, stop=knock - 0.1)
        rattle(hinge, f, t, hits)
        red_under(under, f, ramp(t, knock - 0.05, knock))
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.2, -8.6, 2.3), (0.0, -7.6, 2.2), u), mix((-0.1, 0.8, 1.75), (-0.2, 0.9, 1.8), u))


# ---- 9: the door ---------------------------------------------------------------------------------------------------------------------------
def door(frames, env, cues):
    hinge = hall(warm=0.55, opened=0.0)
    jay = toy("JAY")
    under = under_front()
    its, open_up, what, fort = cues[0], cues[1], cues[2], cues[3]
    first = card([("Jay, it's me.", 0.2, PURPLE)], (-0.9, 1.2, 3.45), 1.55)
    second = card([("open up...", 0.2, PURPLE)], (-0.3, 1.2, 2.85), 1.25)
    ask_card = card([("what did we call", 0.15, WHITE), ("the tree house?", 0.18, GREEN)], (0.3, -0.3, 3.5), 1.7)
    fort_card = card([("Fort Pickle.", 0.22, PURPLE)], (-0.6, 1.2, 3.2), 1.6)
    hits = (its + 0.05, open_up + 0.1)
    cam = lens(3.8)
    cam.data.lens = 36
    for f in range(1, frames + 1):
        t = f / FPS
        stand(jay, f, 0.55, 0.3, face=-1.1, t=t, shake=0.004 * math.sin(40 * t))
        face_anim(jay, f, t, env[f - 1] if what <= t < fort - 0.1 else 0.0, wide=0.6, scared=0.8)
        pop(first, f, t, its, stop=what - 0.1)
        pop(second, f, t, open_up, stop=what - 0.1)
        pop(ask_card, f, t, what + 0.1, stop=fort - 0.1)
        pop(fort_card, f, t, fort)
        rattle(hinge, f, t, hits)
        red_under(under, f, 1.0)
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((1.2, -7.0, 2.1), (1.0, -6.2, 2.0), u), mix((-0.3, 1.0, 1.7), (-0.2, 1.0, 1.7), u))


# ---- 10: the airport ---------------------------------------------------------------------------------------------------------------------------
def end(frames, env, cues):
    hinge = hall(warm=0.5, opened=0.0)
    jay = toy("JAY")
    phone_in_hand(jay)
    under = under_front()
    right, buzz, wrote, who, follow_ = cues[0], cues[1], cues[2], cues[3], cues[4]
    ok = card([("RIGHT!", 0.3, GREEN)], (0.2, -0.3, 3.5), 1.3)
    text = card([("Kai", 0.2, GREEN), ("flight delayed.", 0.14, WHITE), ("I'm still at the", 0.14, WHITE), ("AIRPORT", 0.22, YELLOW)], (0.15, -0.3, 3.5), 1.6)
    hits = (who + 0.05, who + 0.5, who + 0.95)
    for body, x, z, at in (("KNOCK", -0.9, 3.2, hits[0]), ("KNOCK", -0.3, 3.6, hits[1]), ("KNOCK", 0.2, 3.2, hits[2])):
        word(body, (x, 1.7, z), at, frames, 0.3, RED, stop=follow_ - 0.05, drift=0.02)
    for body, z, size, colour, wait in (("FOLLOW", 3.5, 0.34, YELLOW, 0.0), ("FOR PART 4", 3.05, 0.27, WHITE, 0.2)):
        word(body, (0.2, -0.3, z), follow_ + wait, frames, size, colour, drift=0.012, tilt=0.04)
    cam = lens(3.8)
    cam.data.lens = 36
    for f in range(1, frames + 1):
        t = f / FPS
        reach = ramp(t, 0.0, right) * (1 - ramp(t, buzz, buzz + 0.3))
        back = ramp(t, buzz, who + 0.3)
        stand(jay, f, 0.55 + 0.3 * back, 0.3 - 0.8 * back, face=-1.35 + 0.35 * back, t=t, arms={1: HOLD[1], -1: (-1.25 * reach - 0.1, 0.12, -0.3 * reach)}, nod=0.12 * back,
              shake=0.005 * math.sin(40 * t) * back)
        face_anim(jay, f, t, 0.0, wide=0.4 + 0.6 * back, scared=0.3 + 0.7 * back)
        pop(ok, f, t, right - 0.1, stop=buzz - 0.05)
        pop(text, f, t, wrote, stop=who - 0.1)
        rattle(hinge, f, t, hits)
        red_under(under, f, ramp(t, who - 0.5, who))
        u = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((1.2, -7.0, 2.1), (0.9, -6.2, 2.0), u), mix((-0.3, 1.0, 1.7), (-0.1, 0.8, 1.7), u))
        screen_dark(cam, f, t >= frames / FPS - 0.12)


SHOTS = {"stairs": stairs, "copy": copy, "two": two, "ask": ask, "answer": answer, "no": no, "vanish": vanish, "hug": hug, "door": door,
         "end": end}


run()
