"""Runs inside Blender: the nine shots of part 1, "In this town, everyone goes to bed at 9 PM, except me".
blender -b --factory-startup --python part1.py -- job.json"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
for _file in ("world.py", "night.py"):
    _path = os.path.join(HERE, _file)
    exec(compile(open(_path, encoding="utf-8").read(), _path, "exec"))   # the cast, the places and run()


# ---- 1: the bell ----------------------------------------------------------------------------------------------------------
def bell(frames, env, cues):
    street()
    tw = tower(0.0, 9.0)
    jay = toy("JAY")
    hello, ring, dark = cues[1], cues[3], cues[4]
    early = card([("HUSHVALE", 0.14, GREY), ("8:59 PM", 0.3, WHITE)], (-0.42, -0.55, 2.6), 1.5)
    late = card([("HUSHVALE", 0.14, GREY), ("9:00 PM", 0.3, RED)], (-0.42, -0.55, 2.6), 1.5)
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        wave = ramp(t, hello, hello + 0.3) * (1 - ramp(t, ring - 0.3, ring - 0.1))
        stand(jay, f, 0.0, -0.5, face=-0.15, t=t, hop=0.06 * math.sin(PI * ramp(t, hello, hello + 0.4)),
              arms={1: mix(REST[1], (-0.3, -2.4, -0.4 + 0.4 * math.sin(11 * t)), wave), -1: REST[-1]})
        face_anim(jay, f, t, talk(t, 0.0, ring - 0.4), wide=0.2, scared=0.3 * ramp(t, ring, ring + 0.3))
        pop(early, f, t, 0.1, stop=ring - 0.05)
        pop(late, f, t, ring, base=1.0 + 0.05 * math.sin(9 * t))
        windows(f, 1.0 - ramp(t, dark, dark + 0.2))
        tw["glow"].data.energy = 500 * math.sin(PI * ramp(t, ring, ring + 0.6))
        tw["glow"].data.keyframe_insert("energy", frame=f)
        clock_hands(tw, f, minute=-0.1 * (1 - ramp(t, ring, ring + 0.1)))
        push = ramp(t, 0.0, frames / FPS)
        aim(cam, f, (0.2 - 0.2 * push, -8.4 + 0.8 * push, 2.4), (0.0, 0.5, 3.0))


# ---- 2: the street falls silent -------------------------------------------------------------------------------------------
def hush(frames, env, cues):
    street()
    jay = toy("JAY")
    folk = [(toy("OTIS"), (-2.5, 2.4), (DOORS[0], 4.25), 0.3),
            (toy("PIP"), (-0.9, 2.5), (DOORS[1], 4.25), cues[1] + 0.1),
            (toy("DOT"), (0.3, 2.3), (DOORS[2], 4.25), cues[1] + 0.8)]
    shut, barking = cues[2], cues[3]
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        for c, a, b, start in folk:
            walk_in(c, f, t, start, 1.7, a, b)
            face_anim(c, f, t)
        windows(f, 1.0 - ramp(t, shut, shut + 0.25))
        ear = ramp(t, barking, barking + 0.4)
        stand(jay, f, 0.9, -0.6, face=-0.3 + 0.5 * ear, t=t, look=0.4 * ear)
        face_anim(jay, f, t, 0.0, wide=0.3 + 0.5 * ear, scared=0.8 * ear)
        push = ramp(t, 0.0, frames / FPS)
        aim(cam, f, (0.0, -8.0 + 1.0 * push, 2.6 - 0.2 * push), (0.0, 2.8, 1.6))


# ---- 3: the only rule -----------------------------------------------------------------------------------------------------
def rule(frames, env, cues):
    street()
    jay, wren = toy("JAY"), toy("WREN")
    whisper, only = cues[1], cues[2]
    inside = card([("GET INSIDE", 0.2, RED)], (0.0, -0.6, 2.6), 1.5)
    law = card([("THE ONLY RULE", 0.13, GREY), ("BED AT 9 PM", 0.26, YELLOW)], (0.0, -0.6, 2.7), 1.7)
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        arrive = ramp(t, 0.1, 1.1)
        run = ramp(t, 0.1, 0.25) * (1 - ramp(t, 0.95, 1.1))
        reach = ramp(t, 1.0, 1.3)
        stand(wren, f, -3.2 + 2.4 * arrive, -0.4, face=1.2 - 0.3 * reach, t=t, step=run,
              arms={1: mix(REST[1], (-1.2, -0.1, -0.2), reach), -1: REST[-1]})
        face_anim(wren, f, t, talk(t, whisper, only), wide=0.8, scared=1.0)
        stand(jay, f, 0.6, -0.4, face=-0.9, t=t, nod=0.1)
        face_anim(jay, f, t, 0.0, wide=0.5, scared=0.6)
        windows(f, 0.0)
        pop(inside, f, t, whisper, stop=only - 0.05)
        pop(law, f, t, only)
        push = ramp(t, 0.0, frames / FPS)
        aim(cam, f, (0.0, -7.6 + 0.8 * push, 2.2), (-0.1, 0.0, 1.6))


# ---- 4: the missing kid ---------------------------------------------------------------------------------------------------
def missing(frames, env, cues):
    street()
    jay, wren = toy("JAY"), toy("WREN")
    pale, seen = cues[1], cues[2]
    cyl((2.1, 1.7, 0.95), 0.06, 1.9, mat("tpost", (50, 54, 74), rough=0.5))
    poster = empty((2.1, 1.62, 1.55))
    box((0, 0, 0), (1.0, 0.05, 1.3), mat("paper", (232, 226, 206), rough=0.9, coat=0), 0.01, poster)
    text3d("MISSING", 0.16, RED, GLOW, poster, (0, -0.04, 0.48))
    text3d("THEO", 0.22, (30, 30, 40), 0.0, poster, (0, -0.04, -0.5))
    ink = mat("pink", (30, 30, 40), rough=0.8, coat=0)
    box((0, -0.035, 0.12), (0.26, 0.03, 0.26), ink, 0.01, poster)
    box((0, -0.035, -0.18), (0.36, 0.03, 0.4), ink, 0.01, poster)
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        windows(f, 0.0)
        stand(jay, f, -0.9, -0.4, face=0.8, t=t, nod=0.05)
        face_anim(jay, f, t, talk(t, 0.0, pale), wide=0.4, scared=0.5)
        fear = ramp(t, pale, pale + 0.3)
        stand(wren, f, 0.5, -0.4, face=-0.9, t=t, nod=0.1 * fear, shake=0.01 * math.sin(40 * t) * fear)
        face_anim(wren, f, t, talk(t, seen, seen + 3.0), wide=0.3 + 0.7 * fear, scared=fear)
        pop(poster, f, t, seen - 0.1)
        u = ramp(t, seen, seen + 1.6)
        aim(cam, f, mix((0.0, -7.6, 2.2), (0.5, -6.6, 2.0), u), mix((0.0, 0.0, 1.6), (1.2, 1.2, 1.6), u))


# ---- 5: alone -------------------------------------------------------------------------------------------------------------
def alone(frames, env, cues):
    street()
    tw = tower(0.0, 9.0)
    jay, wren = toy("JAY"), toy("WREN")
    locked, wide, thought = cues[1], cues[2], cues[3]
    click = headline("CLICK", 0.3, YELLOW, (DOORS[1], 3.9, 1.7))
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        windows(f, 0.0)
        walk_in(wren, f, t, 0.15, max(locked - 0.4, 1.0), (-0.7, -0.4), (DOORS[1], 4.25))
        face_anim(wren, f, t, 0.0, wide=0.6, scared=0.8)
        turn = ramp(t, thought, thought + 0.4)
        stand(jay, f, 0.6, -0.4, face=-0.3, t=t, look=-0.5 * turn, nod=0.08 * turn)
        face_anim(jay, f, t, 0.0, wide=0.3 + 0.6 * turn, scared=0.5 + 0.5 * turn)
        pop(click, f, t, locked, stop=locked + 1.0)
        pulse = ramp(t, thought, thought + 0.3) * (0.5 + 0.5 * math.sin(6 * (t - thought)))
        tw["glow"].data.energy = 400 * pulse
        tw["glow"].data.keyframe_insert("energy", frame=f)
        clock_hands(tw, f)
        u = ramp(t, wide - 0.2, wide + 1.4)
        aim(cam, f, mix((0.0, -6.8, 2.0), (0.0, -11.0, 4.2), u), mix((0.1, 1.2, 1.5), (0.0, 3.0, 2.6), u))


# ---- 6: the ticking -------------------------------------------------------------------------------------------------------
def ticking(frames, env, cues):
    street(False)
    tw = tower(0.0, 3.5)
    jay = toy("JAY")
    stuck, beat = cues[1], cues[2]
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        windows(f, 0.0)
        walk = ramp(t, 0.3, 0.5) * (1 - ramp(t, 2.3, 2.5))
        stand(jay, f, 0.5, -2.4 + 1.6 * ramp(t, 0.3, 2.5), face=PI - 0.15, t=t, step=walk)
        shiver = 0.05 * math.sin(40 * t) * math.sin(PI * ramp(t, stuck, stuck + 0.5))
        clock_hands(tw, f, minute=shiver + 0.12 * int(max(t - beat, 0.0) / 0.45))
        thump = (0.5 + 0.5 * math.sin(7 * (t - beat))) ** 4 * ramp(t, beat, beat + 0.2)
        tw["glow"].data.energy = 60 * ramp(t, stuck, stuck + 0.4) + 700 * thump
        tw["glow"].data.keyframe_insert("energy", frame=f)
        push = ramp(t, 0.0, frames / FPS)
        aim(cam, f, (0.3, -6.6 + 0.9 * push, 1.5), (0.0, 3.5, 3.5))


# ---- 7: the face in the window --------------------------------------------------------------------------------------------
def watcher(x, y):
    """A house with a big window, two curtains and somebody behind the glass."""
    box((x, y, 1.15), (2.0, 1.1, 2.3), mat("wh", (176, 150, 120), rough=0.65), 0.05)
    cone((x, y, 2.72), 1.6, 0.0, 0.85, mat("whr", (86, 62, 96), rough=0.5), rot=(0, 0, PI / 4), verts=4, smooth=False)
    fy = y - 0.57
    box((x, fy, 1.3), (1.0, 0.06, 1.0), mat("wframe", (250, 250, 246), rough=0.5), 0.02)
    box((x, fy - 0.03, 1.3), (0.86, 0.02, 0.86), mat("wdark", (14, 18, 36), rough=0.2, coat=0), 0.01)
    black = mat("wblack", (10, 10, 14), rough=0.5, coat=0)
    g = empty((x, fy - 0.06, 1.25))
    box((0, 0, 0), (0.4, 0.04, 0.46), mat("pale", (232, 238, 244), rough=0.6), 0.02, g)
    for dx in (-0.1, 0.1):
        box((dx, -0.035, 0.08), (0.07, 0.02, 0.1), black, 0.005, g)
    smile = box((0, -0.035, -0.12), (0.2, 0.02, 0.04), black, 0.005, g)
    hinge = empty((0.3, -0.03, -0.1), g)
    box((0, 0, 0.12), (0.14, 0.03, 0.2), mat("pale", (232, 238, 244), rough=0.6), 0.02, hinge)
    curtain = mat("curt", (150, 40, 60), rough=0.9, coat=0)
    curtains = [box((x + s * 0.25, fy - 0.12, 1.3), (0.5, 0.04, 0.9), curtain, 0.01) for s in (-1, 1)]
    light("POINT", (x, fy - 0.9, 1.6), 12, (0.7, 0.85, 1.0), shadow_soft_size=0.3)
    return {"x": x, "cy": fy - 0.12, "face": g, "smile": smile, "hand": hinge, "curtains": curtains}


def window(frames, env, cues):
    street()
    w = watcher(1.4, 2.6)
    jay = toy("JAY")
    moved, peek, grin_at, wave = cues[0] + 0.9, cues[1], cues[2], cues[3]
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        windows(f, 0.0)
        sc = 1 - 0.75 * ramp(t, moved, moved + 0.5)
        for s, curtain in zip((-1, 1), w["curtains"]):
            key(curtain, f, loc=(w["x"] + s * (0.5 - 0.25 * sc), w["cy"], 1.3), scale=(sc, 1, 1))
        key(w["face"], f, scale=(max(ramp(t, peek, peek + 0.3), 0.001),) * 3)
        grin = ramp(t, grin_at, grin_at + 0.3)
        key(w["smile"], f, scale=(1 + 1.2 * grin, 1, 1 + 1.5 * grin))
        key(w["hand"], f, rot=(0, 0.5 * math.sin(10 * (t - wave)) * ramp(t, wave, wave + 0.2), 0),
            scale=(max(ramp(t, wave - 0.1, wave + 0.1), 0.001),) * 3)
        look = ramp(t, moved + 0.1, moved + 0.5)
        stand(jay, f, -0.7, -0.6, face=2.3 * look, t=t, shake=0.008 * math.sin(40 * t) * ramp(t, grin_at, grin_at + 0.3))
        face_anim(jay, f, t, 0.0, wide=0.3 + 0.7 * look, scared=0.3 + 0.7 * look)
        u = ramp(t, peek - 0.3, frames / FPS)
        aim(cam, f, mix((-2.4, -5.5, 1.9), (-2.0, -4.8, 1.6), u), mix((1.0, 2.0, 1.4), (1.2, 2.2, 1.3), u))


# ---- 8: three knocks ------------------------------------------------------------------------------------------------------
def sofa(x, y):
    """Two parents asleep under one quilt."""
    base = mat("sofa", (92, 70, 130), rough=0.85)
    box((x, y, 0.22), (1.5, 0.7, 0.44), base, 0.08)
    box((x, y + 0.3, 0.6), (1.5, 0.14, 0.5), base, 0.06)
    for dx in (-0.38, 0.38):
        box((x + dx, y - 0.02, 0.5), (0.58, 0.48, 0.18), mat("quilt", (230, 120, 90), rough=0.9, coat=0), 0.07)
        sphere((x + dx - 0.12, y - 0.02, 0.63), (0.12,) * 3, mat("sleepskin", (246, 206, 150), rough=0.5))


def door(frames, env, cues):
    hinge = hall()
    under = under_front()
    sofa(-1.85, 1.55)
    jay = toy("JAY")
    asleep, knock, voice = cues[1], cues[2], cues[3]
    zzz = headline("Z z z", 0.3, WHITE, (-1.7, 1.2, 1.5))
    whisper = card([("a whisper:", 0.13, GREY), ("it is past nine, Jay.", 0.17, AMBER)], (-0.45, 0.4, 2.9), 1.9)
    hits = [knock + 0.15, knock + 0.65, knock + 1.15]
    cam = lens(3.5)
    cam.data.lens = 34
    for f in range(1, frames + 1):
        t = f / FPS
        come = ramp(t, 0.1, 1.2)
        walking = ramp(t, 0.1, 0.25) * (1 - ramp(t, 1.0, 1.2))
        turn = ramp(t, 0.9, 1.3)
        scare = sum(math.sin(PI * ramp(t, h, h + 0.25)) for h in hits)
        stand(jay, f, 1.6 - 2.0 * come, -2.2 + 1.3 * come, face=mix((-0.99,), (-PI,), turn)[0], t=t, step=walking, hop=0.07 * scare)
        face_anim(jay, f, t, 0.0, wide=0.4 + 0.6 * ramp(t, knock, knock + 0.3), scared=0.5 + 0.5 * ramp(t, knock, knock + 0.3))
        rattle(hinge, f, t, hits, base=-1.9 * (1 - ramp(t, 0.9, 1.7)))
        glow_under(under, f, ramp(t, knock, knock + 0.2))
        pop(zzz, f, t, asleep, stop=knock - 0.1, base=1.0 + 0.1 * math.sin(4 * t))
        pop(whisper, f, t, voice)
        push = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.5, -5.8, 2.0), (0.1, -4.8, 1.8), push), (-1.0, 2.0, 1.5))


# ---- 9: it knows you are awake --------------------------------------------------------------------------------------------
def end(frames, env, cues):
    hinge = hall(opened=0.0)
    under = under_front()
    jay = jay_with_phone()
    quiet, lit, said, sleep, part_two = cues[0], cues[1], cues[2], cues[3], cues[4]
    note = card([("unknown number", 0.12, GREY), ("now we will", 0.17, WHITE), ("tuck you in.", 0.17, RED)], (0.05, -0.5, 2.65), 1.7)
    banners = [(headline(body, size, colour, (-0.12, -0.9, z)), wait)
               for body, z, size, colour, wait in (("FOLLOW", 3.05, 0.38, YELLOW, 0.0), ("FOR PART 2", 2.58, 0.34, WHITE, 0.2))]
    screen = light("POINT", (0.55, -1.0, 1.15), 0, (0.55, 0.75, 1.0), shadow_soft_size=0.2)
    cam = lens(4.5)
    for f in range(1, frames + 1):
        t = f / FPS
        rattle(hinge, f, t, [0.0])
        glow_under(under, f, 1.0 - ramp(t, quiet + 0.2, quiet + 0.5))
        awake = ramp(t, lit, lit + 0.3)
        phone_light(f, 0.1 + 0.9 * awake)
        screen.data.energy = 14 * awake
        screen.data.keyframe_insert("energy", frame=f)
        stare = ramp(t, sleep, sleep + 0.4)
        stand(jay, f, 0.5, -0.5, face=-0.25 + 0.25 * stare, t=t, arms=HOLD, nod=0.2 * (1 - stare), shake=0.006 * math.sin(38 * t) * awake)
        face_anim(jay, f, t, 0.0, wide=0.6 + 0.4 * stare, scared=1.0)
        pop(note, f, t, said, stop=part_two - 0.2)
        for banner, wait in banners:
            pop(banner, f, t, part_two + wait)
        u = ramp(t, lit, frames / FPS)
        aim(cam, f, mix((0.2, -8.4, 2.35), (0.1, -7.6, 2.2), u), (0.1, -0.2, 1.75))


SHOTS = {"bell": bell, "hush": hush, "rule": rule, "missing": missing, "alone": alone, "ticking": ticking, "window": window,
         "door": door, "end": end}


run()
