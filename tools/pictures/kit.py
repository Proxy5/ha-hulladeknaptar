"""The parts of the scene: materials, shapes, trees, light and the render settings (Blender, `bpy`).

Lengths in metres; x to the right, y up, z towards the viewer. Importing it empties Blender's scene.
"""
import math
import os
import random

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
ROOT = scene.collection


def v(x, y, z):
    """Our axes to Blender's (z up)."""
    return Vector((x, -z, y))


def rgb(code):
    c = [int(code[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c) + (1.0,)


def mat(name, color, rough=0.8, metal=0.0, emit=None, power=0.0, coat=0.0, image=None, bump=0.0, trans=0.0):
    m = bpy.data.materials.new(name)
    nodes, links = m.node_tree.nodes, m.node_tree.links
    p = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    p.inputs["Base Color"].default_value = rgb(color)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    p.inputs["Coat Weight"].default_value = coat
    if emit:
        p.inputs["Emission Color"].default_value = rgb(emit)
        p.inputs["Emission Strength"].default_value = power
    if image:
        t = nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(image)
        links.new(t.outputs["Color"], p.inputs["Base Color"])
    if bump:
        n, b = nodes.new("ShaderNodeTexNoise"), nodes.new("ShaderNodeBump")
        n.inputs["Scale"].default_value = 60
        b.inputs["Strength"].default_value = bump
        b.inputs["Distance"].default_value = 0.02
        links.new(n.outputs[0], b.inputs["Height"])
        links.new(b.outputs["Normal"], p.inputs["Normal"])
    if trans:  # leaves let some light through
        t, mix = nodes.new("ShaderNodeBsdfTranslucent"), nodes.new("ShaderNodeMixShader")
        t.inputs["Color"].default_value = rgb(color)
        mix.inputs[0].default_value = trans
        out = next(n for n in nodes if n.type == "OUTPUT_MATERIAL")
        links.new(p.outputs[0], mix.inputs[1])
        links.new(t.outputs[0], mix.inputs[2])
        links.new(mix.outputs[0], out.inputs["Surface"])
    return m


def mesh(name, verts, faces, material, parent=None, bevel=0.0, smooth=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata([v(*p) for p in verts], [], faces)
    me.materials.append(material)
    me.validate()
    me.update()
    if smooth:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    o = bpy.data.objects.new(name, me)
    ROOT.objects.link(o)
    if parent:
        o.parent = parent
    if bevel:
        b = o.modifiers.new("bevel", "BEVEL")
        b.width, b.segments = bevel, 4
    return o


def box(w, h, d, material, x, y, z, parent=None, bevel=0.0):
    a, b, c = w / 2, h / 2, d / 2
    p = [(x + i * a, y + j * b, z + k * c) for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)]
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return mesh("box", p, f, material, parent, bevel)


def tube(points, radii, material, sides=10):
    """A tube along the points, for the pole, the branches and the cable."""
    pts, ring, faces = [Vector(p) for p in points], [], []
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        a = d.cross(Vector((0.31, 0.2, 0.93))).normalized()
        b = d.cross(a)
        for k in range(sides):
            t = 2 * math.pi * k / sides
            ring.append(p + (a * math.cos(t) + b * math.sin(t)) * radii[i])
    for i in range(len(pts) - 1):
        for k in range(sides):
            n = (k + 1) % sides
            faces.append((i * sides + k, i * sides + n, (i + 1) * sides + n, (i + 1) * sides + k))
    faces += [tuple(range(sides)), tuple(range((len(pts) - 1) * sides, len(pts) * sides))]
    return mesh("tube", ring, faces, material, smooth=True)


bark = mat("bark", "#4d3f33", 0.95, bump=1.0)
LEAVES = [mat(f"leaf{i}", c, 0.55, trans=0.35) for i, c in enumerate(("#5b8c3d", "#6fa347", "#48793a", "#8ab657"))]


def leaves(centers, spread, count, size, rnd):
    for m in LEAVES:
        verts, faces = [], []
        for _ in range(count // len(LEAVES)):
            c = Vector(rnd.choice(centers)) + Vector([rnd.gauss(0, spread) for _ in range(3)])
            d = Vector([rnd.gauss(0, 1), rnd.gauss(-0.25, 0.7), rnd.gauss(0, 1)]).normalized()
            n = Vector([rnd.gauss(0, 0.7), rnd.gauss(1, 0.5), rnd.gauss(0, 0.7)])
            side = d.cross(n).normalized()
            up, L = side.cross(d), size * rnd.uniform(0.7, 1.3)
            k = len(verts)  # a leaf folded along its middle
            verts += [c, c + d * L * 0.45 + side * L * 0.3 + up * L * 0.1, c + d * L, c + d * L * 0.45 - side * L * 0.3 + up * L * 0.1]
            faces += [(k, k + 1, k + 2), (k, k + 2, k + 3)]
        mesh("leaves", verts, faces, m)


def tree(x, z, height, seed, count):
    rnd, tips = random.Random(seed), []

    def grow(p, d, length, r, level):
        pts, rad = [p], [r]
        for i in range(5):
            d = (d + Vector([rnd.gauss(0, 0.11), rnd.gauss(0.05, 0.05), rnd.gauss(0, 0.11)])).normalized()
            pts.append(pts[-1] + d * length / 5)
            rad.append(r * (1 - 0.42 * (i + 1) / 5))
            if level >= 3:
                tips.append(tuple(pts[-1]))
        tube(pts, rad, bark, 12 if level < 2 else 6)
        if level == 5:
            return
        first = 3 if level == 0 else 2
        kids = 5 if level == 0 else 3
        turn = rnd.uniform(0, 6.28)
        for k in range(kids):
            t = turn + 6.283 * k / kids + rnd.gauss(0, 0.3)
            side = d.cross(Vector((math.cos(t), 0.2, math.sin(t)))).normalized()
            lean = rnd.uniform(0.45, 0.85) if k else rnd.uniform(0.05, 0.3)
            i = 5 if k < 2 else rnd.randint(first, 5)
            grow(pts[i], (d * math.cos(lean) + side * math.sin(lean)).normalized(), length * rnd.uniform(0.62, 0.8), rad[i] * 0.72, level + 1)

    grow(Vector((x, 0, z)), Vector((0, 1, 0)), height * 0.3, height * 0.026, 0)
    leaves(tips, height * 0.028, count, height * 0.026, rnd)


def bush(x, z, r, seed, count):
    rnd, c = random.Random(seed), []
    for _ in range(420):
        d = Vector([rnd.gauss(0, 1), abs(rnd.gauss(0.2, 0.9)), rnd.gauss(0, 1)]).normalized() * r * rnd.uniform(0.55, 1)
        c.append((x + d.x, d.y * 1.05 + 0.03, z + d.z))
    leaves(c, r * 0.07, count, 0.085, rnd)


def lamp(kind, color, power, pos, target, size):
    d = bpy.data.lights.new("lamp", kind)
    d.color, d.energy = rgb(color)[:3], power
    if kind == "AREA":
        d.size = size
    else:
        d.angle = size
    o = bpy.data.objects.new("lamp", d)
    ROOT.objects.link(o)
    o.location = v(*pos)
    o.rotation_euler = (v(*target) - v(*pos)).to_track_quat("-Z", "Y").to_euler()


def sky(day):
    world = bpy.data.worlds.new("sky")
    scene.world = world
    bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value = rgb("#b9cff2" if day else "#7f97cf")
    bg.inputs[1].default_value = 0.8 if day else 0.26


def camera(pos, target, angle, width, height):
    cam_d = bpy.data.cameras.new("cam")
    cam = bpy.data.objects.new("cam", cam_d)
    ROOT.objects.link(cam)
    scene.camera = cam
    cam_d.sensor_fit, cam_d.angle, cam_d.clip_end = "VERTICAL", math.radians(angle), 3000
    cam.location = v(*pos)
    cam.rotation_euler = (v(*target) - cam.location).to_track_quat("-Z", "Y").to_euler()
    r = scene.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = width, height, 100
    bpy.context.view_layer.update()
    return cam


def render(name, day, samples):
    """Writes <name>.png next to this file."""
    r, c = scene.render, scene.cycles
    r.engine = "CYCLES"
    # The processor on purpose: a long load on the graphics chip froze the apps that draw with it
    c.device, c.samples, c.use_denoising, c.max_bounces = "CPU", samples, True, 6
    r.threads_mode, r.threads = "FIXED", max(1, (os.cpu_count() or 4) // 2 - 1)
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.15 if day else 0.6
    r.image_settings.file_format, r.filepath = "PNG", os.path.join(HERE, f"{name}.png")
    bpy.ops.render.render(write_still=True)
