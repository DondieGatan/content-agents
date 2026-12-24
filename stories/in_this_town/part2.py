"""Runs inside Blender: the nine shots of part 2, "In this town, a locked door is only a suggestion".
blender -b --factory-startup --python part2.py -- job.json"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
for _file in ("world.py", "night.py"):
    _path = os.path.join(HERE, _file)
    exec(compile(open(_path, encoding="utf-8").read(), _path, "exec"))   # the cast, the places and run()

CAST.update({
    "MOM": dict(shirt=(190, 100, 150), pants=(70, 70, 110), hair=(120, 70, 40), style="long", outfit="stripe", bow=(250, 230, 120)),
    "DAD": dict(shirt=(90, 130, 170), pants=(60, 56, 70), hair=(70, 50, 40), style="cap", outfit="vest", sleeves=True),
    "THEO": dict(shirt=(200, 200, 230), pants=(50, 50, 70), hair=(60, 50, 40), style="cap", outfit="overall"),
})


# ---- 1: the lock clicks ---------------------------------------------------------------------------------------------------
def dark(frames, env, cues):
    hinge = hall(opened=0.0)
    under = under_front()
    jay = toy("JAY")
    out, click = cues[2], cues[3]
    title = card([("PART 2", 0.3, YELLOW), ("THE SLEEPERS", 0.14, GREY)], (0.0, -0.6, 2.6), 1.6)
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        back = ramp(t, 0.0, out)
        stand(jay, f, 0.5, -0.9 - 0.4 * back, face=-0.15, t=t, nod=0.1 * back)
        face_anim(jay, f, t, 0.0, wide=0.3 + 0.6 * ramp(t, out, out + 0.3), scared=0.4 + 0.6 * ramp(t, out, out + 0.3))
        pop(title, f, t, 0.1, stop=out - 0.1)
        glow_under(under, f, 1.0 - ramp(t, out, out + 0.15))
        rattle(hinge, f, t, [click], base=-1.5 * ramp(t, click + 0.2, click + 1.2))
        push = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.2, -8.4, 2.35), (0.1, -7.4, 2.1), push), (0.0, 0.0, 1.7))


# ---- 2: the sleepwalker in the doorway ------------------------------------------------------------------------------------
def visitor(frames, env, cues):
    hall(opened=-1.9)
    jay, wren = toy("JAY"), toy("WREN")
    voice = cues[3]
    words = card([("come to bed,", 0.14, GREY), ("Jay", 0.26, AMBER)], (0.6, -0.4, 2.9), 1.7)
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        come = ramp(t, cues[1], voice + 0.3)
        moving = ramp(t, cues[1], cues[1] + 0.2) * (1 - ramp(t, voice + 0.1, voice + 0.3))
        stand(wren, f, -0.45 + 0.3 * come, 2.7 - 2.4 * come, face=0.0, t=t, step=moving, arms=SLEEP)
        asleep(wren, f, t, talk(t, voice, voice + 2.0))
        stand(jay, f, 0.9, -0.9, face=-0.5, t=t, shake=0.006 * math.sin(40 * t) * ramp(t, cues[1], cues[1] + 0.3))
        face_anim(jay, f, t, 0.0, wide=0.4 + 0.5 * ramp(t, cues[1], cues[1] + 0.3), scared=0.5 + 0.5 * ramp(t, cues[1], cues[1] + 0.3))
        pop(words, f, t, voice)
        push = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.4, -8.2, 2.2), (0.3, -7.2, 2.0), push), (-0.2, 0.8, 1.6))


# ---- 3: the whole street turns --------------------------------------------------------------------------------------------
def crowd(frames, env, cues):
    street()
    jay = toy("JAY")
    folk = [(toy(n), x) for n, x in (("OTIS", -2.1), ("PIP", -0.7), ("DOT", 0.7), ("WREN", 2.1))]
    around = cues[3]
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        windows(f, 0.0)
        run = ramp(t, 0.1, 0.25) * (1 - ramp(t, 1.3, 1.5))
        stand(jay, f, 0.0, -4.0 + 2.2 * ramp(t, 0.1, 1.5), face=PI - 0.05, t=t, step=run)
        face_anim(jay, f, t, 0.0, wide=0.5, scared=0.7)
        turn = ramp(t, around, around + 0.5)
        for i, (c, x) in enumerate(folk):
            stand(c, f, x, 2.0, face=PI * (1 - turn), t=t, phase=i, shake=0.01 * math.sin(3 * t + i), arms=SLEEP if turn > 0.5 else None)
            asleep(c, f, t)
        push = ramp(t, 0.0, frames / FPS)
        aim(cam, f, (0.0, -8.6 + 0.6 * push, 4.2), (0.0, 2.0, 1.3))


# ---- 4: the clock runs backwards ------------------------------------------------------------------------------------------
def spin(frames, env, cues):
    street()
    tw = tower(0.0, 9.0)
    jay = toy("JAY")
    folk = [(toy("OTIS"), -1.9), (toy("DOT"), 0.0), (toy("PIP"), 1.9)]
    ticks = [cues[2] + 0.5 * k for k in range(4)]
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        windows(f, 0.0)
        stand(jay, f, 0.95, -2.2, face=PI - 0.1, t=t, shake=0.006 * math.sin(40 * t) * ramp(t, cues[1], cues[1] + 0.3))
        face_anim(jay, f, t, 0.0, wide=0.6, scared=0.8)
        advance = sum(ramp(t, h, h + 0.3) for h in ticks)
        stepping = min(1.0, sum(math.sin(PI * ramp(t, h, h + 0.3)) for h in ticks))
        for i, (c, x) in enumerate(folk):
            stand(c, f, x, 2.6 - 0.45 * advance, face=0.0, t=t, phase=i, step=stepping, arms=SLEEP)
            asleep(c, f, t)
        spun = ramp(t, cues[1], cues[1] + 2.5)
        clock_hands(tw, f, minute=-6.0 * spun, hour=-PI / 2 - 0.5 * spun)
        beat = (0.5 + 0.5 * math.sin(9 * t)) ** 3 * ramp(t, 0.0, 0.5)
        tw["glow"].data.energy = 500 * beat
        tw["glow"].data.keyframe_insert("energy", frame=f)
        push = ramp(t, 0.0, frames / FPS)
        aim(cam, f, (0.0, -8.2 + 0.6 * push, 4.4), (0.0, 3.0, 1.6))


# ---- 5: the parents ---------------------------------------------------------------------------------------------------------
def parents(frames, env, cues):
    hall(opened=0.0)
    jay, mom, dad = toy("JAY"), toy("MOM"), toy("DAD")
    said, reach = cues[2], cues[3]
    words = card([("sweetheart,", 0.14, GREY), ("it is time", 0.22, AMBER)], (0.0, -0.7, 2.9), 1.5)
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        come = ramp(t, cues[1], reach + 1.0)
        moving = ramp(t, cues[1], cues[1] + 0.2) * (1 - ramp(t, reach + 0.8, reach + 1.0))
        out = ramp(t, reach, reach + 0.4)
        for c, side in ((mom, -1), (dad, 1)):
            x, y = side * (1.9 - 0.9 * come), 0.6 - 0.6 * come
            stand(c, f, x, y, face=face_to(x, y, 0.0, -1.4), t=t, step=moving, arms=SLEEP if out > 0.2 else None, phase=side)
            asleep(c, f, t, talk(t, said, said + 1.6))
        stand(jay, f, 0.0, -1.4, face=0.0, t=t, nod=0.1)
        face_anim(jay, f, t, 0.0, wide=0.6 + 0.4 * out, scared=1.0)
        pop(words, f, t, said)
        push = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.0, -7.8, 2.3), (0.0, -7.0, 2.0), push), (0.0, 0.4, 1.5))


# ---- 6: a note under the door -----------------------------------------------------------------------------------------------
def note(frames, env, cues):
    hall(opened=0.0)
    under = under_front()
    jay = toy("JAY")
    paper = box((-0.45, 1.9, 0.03), (0.5, 0.36, 0.03), mat("note", (236, 228, 204), rough=0.9, coat=0), 0.01)
    said = cues[2]
    words = card([("DO NOT SLEEP", 0.2, RED), ("- THEO", 0.14, GREY)], (-0.2, -0.9, 2.5), 1.8)
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        slide = ramp(t, cues[0] + 0.3, cues[0] + 1.6)
        key(paper, f, loc=(-0.45, 1.9 - 1.7 * slide, 0.03), rot=(0, 0, 0.35 * math.sin(PI * slide)))
        glow_under(under, f, 1.0)
        look = ramp(t, cues[0] + 0.6, cues[0] + 1.6)
        stand(jay, f, 1.6, -0.6, face=face_to(1.6, -0.6, -0.45, 0.2) * look - 0.3 * (1 - look), t=t, nod=0.2 * look)
        face_anim(jay, f, t, 0.0, wide=0.5 + 0.4 * look, scared=0.5 + 0.5 * look)
        pop(words, f, t, said)
        push = ramp(t, 0.0, frames / FPS)
        aim(cam, f, mix((0.8, -6.2, 2.4), (0.5, -5.6, 2.2), push), (-0.2, 0.6, 1.0))


# ---- 7: Theo ----------------------------------------------------------------------------------------------------------------
def theo(frames, env, cues):
    street(False)
    tw = tower(0.0, 3.5)
    tower_door(0.0, 3.5)
    jay, boy = toy("JAY"), toy("THEO")
    wave_at, name = cues[2], cues[3]
    label = headline("THEO", 0.28, YELLOW, (0.45, 1.2, 3.1))
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        windows(f, 0.0)
        go = ramp(t, 0.1, 2.2)
        walking = ramp(t, 0.1, 0.25) * (1 - ramp(t, 2.0, 2.2))
        stand(jay, f, -0.9, -3.0 + 2.5 * go, face=0.5 * ramp(t, 2.0, 2.4), t=t, step=walking)
        face_anim(jay, f, t, 0.0, wide=0.5, scared=0.5)
        wave = ramp(t, wave_at, wave_at + 0.3)
        stand(boy, f, 0.95, 1.9, face=face_to(0.95, 1.9, -0.9, -0.5), t=t, phase=1.0,
              arms={1: mix(REST[1], (-0.3, -2.4, -0.4 + 0.4 * math.sin(11 * t)), wave), -1: REST[-1]})
        face_anim(boy, f, t, 0.0, wide=0.8, scared=1.0)
        pop(label, f, t, name)
        tw["glow"].data.energy = 80
        tw["glow"].data.keyframe_insert("energy", frame=f)
        clock_hands(tw, f)
        push = ramp(t, 0.0, frames / FPS)
        aim(cam, f, (0.0, -9.6 + 0.9 * push, 2.4), (0.0, 2.4, 2.0))


# ---- 8: where everybody goes ------------------------------------------------------------------------------------------------
def calls(frames, env, cues):
    street(False)
    tw = tower(0.0, 3.5)
    tower_door(0.0, 3.5)
    jay, boy = toy("JAY"), toy("THEO")
    walkers = [(toy("OTIS"), (-2.6, 2.0), 1.5), (toy("WREN"), (2.6, 2.0), 2.2),
               (toy("PIP"), (-2.6, 1.4), 3.6), (toy("DOT"), (2.6, 1.4), 4.5)]
    grab, never = cues[0], cues[4]
    words = card([("NOBODY", 0.22, RED), ("COMES BACK", 0.22, WHITE)], (-0.1, -0.8, 2.9), 2.0)
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        windows(f, 0.0)
        reach = ramp(t, grab, grab + 0.3)
        stand(jay, f, -0.7, -0.8, face=0.8, t=t, nod=0.05)
        face_anim(jay, f, t, 0.0, wide=0.6, scared=0.8)
        stand(boy, f, 0.7, -0.8, face=-0.8, t=t, phase=1.0, arms={-1: mix(REST[-1], (-1.2, 0.1, -0.2), reach), 1: REST[1]})
        face_anim(boy, f, t, talk(t, cues[1], cues[3] - 0.2), wide=0.8, scared=1.0)
        for c, a, start in walkers:
            walk_in(c, f, t, start, 1.8, a, (0.0, 2.5))
            asleep(c, f, t)
        pulse = ramp(t, cues[3], cues[3] + 0.3) * (0.5 + 0.5 * math.sin(6 * t))
        tw["glow"].data.energy = 80 + 500 * pulse
        tw["glow"].data.keyframe_insert("energy", frame=f)
        clock_hands(tw, f)
        pop(words, f, t, never)
        push = ramp(t, 0.0, frames / FPS)
        aim(cam, f, (0.0, -9.6 + 0.6 * push, 2.4), (0.0, 1.2, 1.7))


# ---- 9: thank you for staying up ----------------------------------------------------------------------------------------------
def end(frames, env, cues):
    street(False)
    tw = tower(0.0, 3.5)
    tower_door(0.0, 3.5)
    jay, boy = toy("JAY"), toy("THEO")
    folk = [(toy("OTIS"), -2.0, 2.0), (toy("WREN"), -1.2, 1.2), (toy("DOT"), 1.2, 1.2), (toy("PIP"), 2.0, 2.0)]
    silent, opened, thanks, part_three = cues[1], cues[2], cues[3], cues[4]
    banners = [(headline(body, size, colour, (-0.1, -2.0, z)), wait)
               for body, z, size, colour, wait in (("FOLLOW", 3.1, 0.38, YELLOW, 0.0), ("FOR PART 3", 2.62, 0.34, WHITE, 0.2))]
    cam = lens(3.5)
    for f in range(1, frames + 1):
        t = f / FPS
        windows(f, 0.0)
        pull = ramp(t, 0.2, 1.4)
        stand(jay, f, -0.65 + 0.1 * pull, -1.0, face=0.3, t=t, shake=0.006 * math.sin(38 * t) * ramp(t, opened, opened + 0.3))
        face_anim(jay, f, t, 0.0, wide=0.6 + 0.4 * ramp(t, opened, opened + 0.3), scared=1.0)
        turn = ramp(t, thanks, thanks + 0.4)
        stand(boy, f, 0.65, -1.0, face=-0.6 * (1 - turn), t=t, phase=1.0, arms={-1: (-1.2, 0.1, -0.2), 1: REST[1]})
        face_anim(boy, f, t, talk(t, thanks, part_three - 0.2), wide=0.3 + 0.5 * turn, scared=1.0 - turn)
        for i, (c, x, y) in enumerate(folk):
            stand(c, f, x, y, face=0.0, t=t, phase=i, arms=SLEEP)
            if t < opened:
                asleep(c, f, t)
            else:
                face_anim(c, f, t, 0.0, wide=1.0)
        eyes = ramp(t, opened, opened + 0.3)
        tw["glow"].data.energy = 80 + 500 * eyes * (0.5 + 0.5 * math.sin(6 * t))
        tw["glow"].data.keyframe_insert("energy", frame=f)
        clock_hands(tw, f)
        for banner, wait in banners:
            pop(banner, f, t, part_three + wait)
        u = ramp(t, silent, frames / FPS)
        aim(cam, f, mix((0.0, -10.0, 2.6), (0.0, -9.4, 2.4), u), (0.0, 0.0, 1.8))


SHOTS = {"dark": dark, "visitor": visitor, "crowd": crowd, "spin": spin, "parents": parents, "note": note, "theo": theo,
         "calls": calls, "end": end}


run()
