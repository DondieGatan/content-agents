"""Runs inside Blender (loaded by a story's world.py): the cinematic look: moody coloured night, fog that catches the lamps, a soft bloom
round everything that glows, wet reflective ground, glowing footprints and drifting sparkles. Call post() once inside a shot, after the scene exists."""


def night_world(top=(10, 16, 52), strength=0.55, fog=0.006, fog_colour=(34, 52, 120)):
    """A deep blue sky and a thin fog over the whole scene (the fog is what makes lamps and torches glow in the air)."""
    world = bpy.data.worlds.new("w")
    bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes.get("Background")
    bg.inputs["Color"].default_value = (*lin(top), 1)
    bg.inputs["Strength"].default_value = strength
    if fog:
        out = nt.nodes.get("World Output")
        vol = nt.nodes.new("ShaderNodeVolumeScatter")
        vol.inputs["Color"].default_value = (*lin(fog_colour), 1)
        vol.inputs["Density"].default_value = fog
        vol.inputs["Anisotropy"].default_value = 0.35
        nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])
    sc = bpy.context.scene
    for attr, val in (("volumetric_tile_size", "4"), ("volumetric_samples", 32), ("volumetric_start", 0.1), ("volumetric_end", 40.0),
                      ("use_volumetric_shadows", False), ("shadow_ray_count", 1), ("shadow_step_count", 6)):
        try:
            setattr(sc.eevee, attr, val)
        except (AttributeError, TypeError):
            pass


def post(glow=0.7, size=0.55, threshold=0.9):
    """Bloom: everything brighter than the threshold glows softly (a compositor Glare, Blender 5 style)."""
    sc = bpy.context.scene
    try:
        ng = bpy.data.node_groups.new("cinema", "CompositorNodeTree")
        sc.compositing_node_group = ng
        rl = ng.nodes.new("CompositorNodeRLayers")
        gl = ng.nodes.new("CompositorNodeGlare")
        for name, value in (("Type", "Bloom"), ("Quality", "High")):
            try:
                gl.inputs[name].default_value = value
            except (TypeError, KeyError, ValueError):
                pass
        for name, value in (("Threshold", threshold), ("Strength", glow), ("Size", size), ("Smoothness", 0.5)):
            if name in gl.inputs:
                gl.inputs[name].default_value = value
        src = rl.outputs["Image"]
        try:                                                          # clean up the render noise before the bloom
            dn = ng.nodes.new("CompositorNodeDenoise")
            ng.links.new(rl.outputs["Image"], dn.inputs["Image"])
            src = dn.outputs["Image"]
        except Exception as exc:
            print("denoise skipped:", exc)
        ng.links.new(src, gl.inputs["Image"])
        ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        go = ng.nodes.new("NodeGroupOutput")
        ng.links.new(gl.outputs["Image"], go.inputs[0])
    except Exception as exc:                     # the picture is still fine without the bloom
        print("bloom skipped:", exc)


def wet_tiles(x0, x1, y0, y1, colour=(34, 44, 84), line=(16, 20, 44), step=1.0, z=0.0):
    """A wet, mirror-like paved floor: big tiles with dark joints."""
    box(((x0 + x1) / 2, (y0 + y1) / 2, z - 0.02), (x1 - x0, y1 - y0, 0.04), mat("wetfloor", colour, rough=0.34, coat=0.15), 0)
    jm = mat("joint", line, rough=0.5, coat=0)
    x = x0
    while x <= x1 + 1e-6:
        box((x, (y0 + y1) / 2, z + 0.002), (0.03, y1 - y0, 0.008), jm, 0)
        x += step
    y = y0
    while y <= y1 + 1e-6:
        box(((x0 + x1) / 2, y, z + 0.002), (x1 - x0, 0.03, 0.008), jm, 0)
        y += step


def foot(x, y, left, glow_rgb, power, parent=None, scale=1.0, turn=0.0, z=0.0):
    """One glowing footprint on the ground at (x, y), pointing along turn (0 = towards -y): a sole and a ball with toes (kept to two
    shapes, because a street holds hundreds of them)."""
    m = mat("glow%d_%d_%d_%d" % (*glow_rgb, int(power * 10)), glow_rgb, rough=0.3, emit=power, coat=0)
    g = empty((x, y, z + 0.012), parent)
    g.rotation_euler = (0, 0, turn)
    g.scale = (scale,) * 3
    sphere((0, 0.06, 0), (0.065, 0.12, 0.008), m, g, 8)
    sphere((0, -0.1, 0), (0.07, 0.07, 0.008), m, g, 8)
    return g


def trail(points, glow_rgb=(70, 230, 255), power=5.0, scale=1.0, z=0.0):
    """Footprints along a list of (x, y) points, left and right in turn, each pointing to the next."""
    out = []
    for i, (x, y) in enumerate(points):
        nx, ny = points[min(i + 1, len(points) - 1)]
        px, py = points[max(i - 1, 0)]
        dx, dy = (nx - px), (ny - py)
        turn = math.atan2(dx, -dy) if (dx or dy) else 0.0
        off = 0.1 * (1 if i % 2 else -1)
        out.append(foot(x + off * math.cos(turn), y + off * math.sin(turn), i % 2 == 0, glow_rgb, power, scale=scale, turn=turn, z=z))
    return out


def sparkles(frames, area, n=40, colour=(150, 240, 255), power=6.0, rise=0.5):
    """Tiny lights drifting up through the air, each at its own pace."""
    (x0, x1), (y0, y1), (z0, z1) = area
    m = mat("spark%d_%d_%d" % colour, colour, emit=power, rough=0.3, coat=0)
    for _ in range(n):
        x, y, z = rnd.uniform(x0, x1), rnd.uniform(y0, y1), rnd.uniform(z0, z1)
        s = sphere((x, y, z), (rnd.uniform(0.012, 0.03),) * 3, m, segs=6)
        sp, ph, sw = rnd.uniform(0.25, 1.0) * rise, rnd.uniform(0, 6.28), rnd.uniform(0.04, 0.16)
        for f in range(1, frames + 1, 3):
            t = f / FPS
            key(s, f, loc=(x + sw * math.sin(1.1 * t + ph), y + sw * math.cos(0.9 * t + ph), z + sp * t - (z1 - z0) * math.floor((z - z0 + sp * t) / (z1 - z0))))


LAMPS = []


def lamp_post(x, y, colour=(255, 214, 140), power=700, height=2.4, cone_angle=1.2, z=0.0, shadow=True):
    """A street lamp with a real light and a glowing bulb; the fog shows its beam. Returns the bulb and the light, so they can be dimmed."""
    cyl((x, y, z + height / 2), 0.045, height, mat("lamppost", (24, 28, 44), rough=0.4))
    box((x, y, z + height + 0.02), (0.3, 0.3, 0.09), mat("lamphat", (24, 28, 44), rough=0.4), 0.03)
    bulb = mat("bulb%d_%d_%d_%d" % (*colour, len(LAMPS)), colour, emit=8.0, coat=0)
    box((x, y, z + height - 0.12), (0.2, 0.2, 0.22), bulb, 0.04)
    lt = light("SPOT", (x, y - 0.05, z + height - 0.1), power, tuple(c / 255 for c in colour), target=(x, y, z), spot_size=cone_angle * 2, spot_blend=0.8,
               shadow_soft_size=0.12)
    lt.data.use_shadow = shadow
    lamp = {"bulb": bulb, "light": lt, "power": power}
    LAMPS.append(lamp)
    return lamp


def lamp_level(lamp, f, amount):
    """Keyframe a lamp: 1 on, 0 out."""
    p = lamp["bulb"].node_tree.nodes.get("Principled BSDF")
    p.inputs["Emission Strength"].default_value = 8.0 * amount
    p.inputs["Emission Strength"].keyframe_insert("default_value", frame=f)
    lamp["light"].data.energy = lamp["power"] * amount
    lamp["light"].data.keyframe_insert("energy", frame=f)
