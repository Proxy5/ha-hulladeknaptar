"""Renders the pictures of the card with Blender's Cycles: a bin lorry and what is put out for it.

    uv run --python 3.13 --with bpy==5.3.1 --with pillow --with numpy truck.py night|day [width] [samples] [part ...]

Writes auto-<mode>.webp (the lorry) and <part>-<mode>.webp for what is on the pavement: vegyes, szelektiv, zold (bins) and
fenyo (a Christmas tree). All are transparent, of the same size and with their shadows, so the card lays the ones of the day
over the lorry on any background. Lengths in metres; x along the lorry (cab on the left), y up, z towards us.
"""
import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector
from PIL import Image, ImageFilter

from kit import HERE, ROOT, box, bush, camera, lamp, mat, mesh, render, scene, sky, tree, tube, v

MODE = sys.argv[1] if len(sys.argv) > 1 else "night"
WIDTH = int(sys.argv[2]) if len(sys.argv) > 2 else 1400
SAMPLES = int(sys.argv[3]) if len(sys.argv) > 3 else 96
PARTS = sys.argv[4:] or ["vegyes", "szelektiv", "zold", "fenyo"]
IMG = os.path.join(HERE, "../../custom_components/hulladeknaptar/frontend/img")
DAY = MODE == "day"

white = mat("white", "#eef0f4", 0.35, coat=0.4)
shade = mat("shade", "#cfd4dd", 0.5)
dark = mat("dark", "#1d212b", 0.55)
black = mat("black", "#0e1015", 0.7)
rubber = mat("rubber", "#15171c", 0.9)
steel = mat("steel", "#aab2c0", 0.35, 0.7)
glass = mat("glass", "#16233b", 0.08, 0.3, coat=1.0)
lime = mat("lime", "#b5cc18", 0.45)
orange = mat("orange", "#ff9a2e", 0.4, emit="#ff8a1c", power=0.15 if DAY else 0.7)
amber = mat("amber", "#ffab2e", 0.3, emit="#ff9a1c", power=1.5 if DAY else 9)
head = mat("head", "#fff3d6", 0.2, emit="#ffe3ae", power=2 if DAY else 14)
tail = mat("tail", "#d8202c", 0.3, emit="#ff2233", power=0.4 if DAY else 4)
stone = mat("stone", "#b3b8c2", 0.85, bump=0.3)

ground = mesh("ground", [(-900, 0, -900), (900, 0, -900), (900, 0, 900), (-900, 0, 900)], [(0, 3, 2, 1)], mat("ground", "#131e3b" if DAY else "#232c47", 0.95))
ground.is_shadow_catcher = True  # only the shadows on it are in the picture
SIDE = 1.25  # half of the lorry's width


def prism(profile, z0, z1, material, bevel=0.0):
    """A side view (x, y) pulled from z0 to z1."""
    n = len(profile)
    if sum(profile[i][0] * profile[(i + 1) % n][1] - profile[(i + 1) % n][0] * profile[i][1] for i in range(n)) < 0:
        profile = profile[::-1]
    p = [(x, y, z0) for x, y in profile] + [(x, y, z1) for x, y in profile]
    f = [tuple(reversed(range(n))), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
    return mesh("prism", p, f, material, bevel=bevel)


def lathe(profile, x, y, z, material, sides=48, parent=None):
    """A (radius, z) outline turned around an axis parallel to z."""
    p, f, n = [], [], len(profile)
    for k in range(sides):
        t = 2 * math.pi * k / sides
        p += [(x + r * math.cos(t), y + r * math.sin(t), z + d) for r, d in profile]
    for k in range(sides):
        for i in range(n - 1):
            a, b = k * n + i, (k + 1) % sides * n + i
            f.append((a, b, b + 1, a + 1))
    return mesh("lathe", p, f, material, parent, smooth=True)


def arc(x, y, r, a0, a1, n=16):
    return [(x + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), y + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


# Wheels
R = 0.53
WHEELS = [-3.45, 1.35, 2.75]
for x in WHEELS:
    for s in (1, -1):
        z = s * (SIDE - 0.17)
        lathe([(0.3, -0.16), (R - 0.05, -0.16), (R, -0.11), (R, 0.11), (R - 0.05, 0.16), (0.33, 0.16), (0.31, 0.12)], x, R, z, rubber)
        lathe([(0.315, 0.13), (0.29, 0.13), (0.27, 0.03), (0.17, 0.02), (0.14, 0.1), (0.1, 0.13), (0, 0.13)], x, R, z if s > 0 else z - 0.2, steel)
        if s > 0:
            for k in range(10):
                t = 2 * math.pi * k / 10
                lathe([(0.022, 0.02), (0.022, 0.05), (0, 0.05)], x + 0.215 * math.cos(t), R + 0.215 * math.sin(t), z, dark, 8)
for x in WHEELS[1:]:
    prism(arc(x, R, 0.68, 8, 172) + arc(x, R, 0.63, 172, 8), SIDE - 0.42, SIDE + 0.01, dark)

# Chassis, tank, side guards
box(8.3, 0.22, 0.9, black, -0.2, 0.82, 0)
box(1.0, 0.5, 0.5, dark, -1.75, 0.66, SIDE - 0.36, bevel=0.05)
tube([(-0.95, 0.68, SIDE - 0.36), (0.35, 0.68, SIDE - 0.36)], [0.25, 0.25], steel, 32)
for y in (0.46, 0.84):
    box(2.9, 0.1, 0.05, shade, -0.85, y, SIDE - 0.02, bevel=0.012)
for x in (-1.8, 0.1):
    box(0.07, 0.6, 0.04, shade, x, 0.7, SIDE - 0.06)

# Cab: a dark lower part with the wheel arch, a white upper part, glass
X0, X1 = -4.75, -2.6
prism([(X0 + 0.02, 0.42)] + [(-4.13, 0.42)] + arc(-3.45, R, 0.67, 175, 5) + [(-2.7, 0.55), (-2.7, 1.3), (X0, 1.3)], -SIDE, SIDE, dark, 0.03)
prism([(X0, 1.32), (X0 - 0.01, 1.75), (X0 + 0.22, 2.95), (X0 + 0.4, 3.2), (X1, 3.28), (X1, 1.1), (-2.75, 1.1), (-2.75, 1.32)], -SIDE + 0.02, SIDE - 0.02, white, 0.07)


def front(y0, y1, z0, z1, material, off=0.012):
    """A plate on the leaning front of the cab."""
    def fx(y):
        return X0 - 0.01 + max(0, y - 1.75) * 0.23 / 1.2 - off
    mesh("plate", [(fx(y0), y0, z0), (fx(y0), y0, z1), (fx(y1), y1, z1 * 0.96), (fx(y1), y1, z0 * 0.96)], [(0, 1, 2, 3)], material)


front(1.83, 2.86, -SIDE + 0.13, SIDE - 0.13, glass)
box(0.4, 0.09, 2.3, dark, X0 + 0.13, 3.02, 0, bevel=0.03)  # sun visor
box(0.05, 0.5, 1.5, black, X0 - 0.01, 1.47, 0, bevel=0.02)
for i in range(4):
    box(0.05, 0.05, 1.36, steel, X0 - 0.03, 1.3 + i * 0.115, 0, bevel=0.012)
lathe([(0.15, -0.01), (0.15, 0.02), (0.12, 0.03), (0, 0.03)], 0, 0, 0, lime).matrix_world = (
    Matrix.Translation(v(X0 - 0.05, 1.48, 0)) @ Matrix.Rotation(math.radians(-90), 4, "Z"))
box(0.16, 0.34, 2.46, dark, X0, 0.62, 0, bevel=0.05)
for s in (1, -1):
    box(0.06, 0.18, 0.42, head, X0 - 0.07, 0.72, s * 0.9, bevel=0.025)
    box(0.05, 0.05, 0.42, orange, X0 - 0.06, 0.9, s * 0.9, bevel=0.01)
    tube([(X0 + 0.25, 2.95, s * (SIDE - 0.05)), (X0 - 0.05, 2.9, s * (SIDE + 0.2)), (X0 - 0.05, 2.1, s * (SIDE + 0.2))], [0.022] * 3, black, 8)
    box(0.12, 0.62, 0.26, dark, X0 - 0.05, 2.45, s * (SIDE + 0.2), bevel=0.04)
S = SIDE - 0.012
mesh("window", [(-4.42, 2.0, S), (-3.15, 2.0, S), (-3.15, 2.95, S), (-4.2, 2.95, S), (-4.42, 2.35, S)], [(0, 1, 2, 3, 4)], glass)
for x0, x1, y0, y1 in ((-3.02, -3.0, 1.32, 3.1), (-4.52, -4.5, 1.32, 2.2), (-4.52, -3.0, 1.9, 1.915)):
    box(x1 - x0, y1 - y0, 0.01, shade, (x0 + x1) / 2, (y0 + y1) / 2, S)
box(0.24, 0.06, 0.05, dark, -3.22, 1.76, S + 0.02, bevel=0.012)
box(2.0, 0.05, 0.012, orange, -3.72, 1.4, S)
for y in (0.62, 0.95):
    box(0.42, 0.05, 0.1, steel, -4.45, y, SIDE - 0.02, bevel=0.012)
for z in (-0.75, 0.75):
    box(0.34, 0.06, 0.2, dark, -3.6, 3.31, z)
    tube([(-3.6, 3.33, z), (-3.6, 3.36, z), (-3.6, 3.5, z), (-3.6, 3.54, z)], [0.1, 0.1, 0.09, 0.04], amber, 20)

# The body with a sunk side panel in a frame
B0, B1, BY0, BY1 = -2.3, 2.45, 1.08, 3.5
prism([(B0, BY0), (B1 + 0.35, BY0), (B1, BY1), (B0, BY1)], -SIDE + 0.06, SIDE - 0.06, white, 0.04)
box(0.3, 2.3, 2.1, shade, B0 - 0.13, 2.15, 0, bevel=0.03)
for y in (BY0 + 0.1, BY1 - 0.09):
    box(B1 - B0 + (0.3 if y < 2 else 0), 0.18, 0.1, white, (B0 + B1) / 2 + (0.15 if y < 2 else 0), y, SIDE - 0.05, bevel=0.025)
box(0.16, BY1 - BY0, 0.1, white, B0 + 0.08, (BY0 + BY1) / 2, SIDE - 0.062, bevel=0.025)
prism([(B1 + 0.15, BY0), (B1 + 0.36, BY0), (B1 + 0.01, BY1), (B1 - 0.2, BY1)], SIDE - 0.11, SIDE - 0.012, white, 0.02)
box(B1 - B0 + 0.2, 0.05, 0.012, orange, (B0 + B1) / 2 + 0.1, BY0 + 0.1, SIDE + 0.003)

# Three arrows in a ring: ours, not a company's mark
P, CX, CY, RO, RI = SIDE - 0.052, 0.12, 2.3, 0.82, 0.5
for k in range(3):
    a0 = 90 + k * 120
    ring = arc(CX, CY, RO, a0 - 8, a0 - 80, 24) + arc(CX, CY, RI, a0 - 80, a0 - 8, 24)
    m = (RO + RI) / 2
    tip = [(CX + r * math.cos(math.radians(a)), CY + r * math.sin(math.radians(a))) for r, a in ((RO + 0.16, a0 - 80), (m, a0 - 114), (RI - 0.16, a0 - 80))]
    for i in range(24):
        q = [ring[i], ring[i + 1], ring[-i - 2], ring[-i - 1]]
        mesh("arrow", [(x, y, P) for x, y in q], [(3, 2, 1, 0)], lime)
    mesh("arrow", [(x, y, P) for x, y in tip], [(2, 1, 0)], lime)

# The loader at the back with its ram, lights and the arm that lifts the bins
prism([(2.92, 1.08), (3.2, 0.72), (4.1, 0.72), (4.5, 1.2), (4.5, 1.75), (3.75, 3.35), (3.5, 3.55), (2.55, 3.55)], -SIDE + 0.03, SIDE - 0.03, white, 0.05)
prism([(3.1, 1.12), (4.3, 1.12), (4.3, 1.18), (3.08, 1.18)], SIDE - 0.03, SIDE - 0.018, orange)
prism([(4.52, 1.3), (4.52, 1.75), (4.2, 2.45), (4.1, 2.45)], -SIDE + 0.2, SIDE - 0.2, black)
tube([(2.72, 3.25, SIDE + 0.02), (3.35, 2.25, SIDE + 0.02)], [0.075, 0.075], shade, 16)
tube([(3.35, 2.25, SIDE + 0.02), (3.75, 1.62, SIDE + 0.02)], [0.04, 0.04], steel, 16)
for x, y in ((2.72, 3.25), (3.75, 1.62)):
    lathe([(0.11, -0.06), (0.11, 0.09), (0, 0.09)], x, y, SIDE, dark, 20)
box(0.5, 0.42, 0.02, shade, 3.45, 2.8, SIDE - 0.02, bevel=0.01)
for s in (1, -1):
    box(0.06, 0.5, 0.14, tail, 4.5, 1.5, s * (SIDE - 0.12), bevel=0.02)
    box(0.4, 0.08, 0.08, dark, 4.6, 1.05, s * 0.75, bevel=0.015)
box(0.1, 0.35, 1.9, steel, 4.78, 1.08, 0, bevel=0.03)
box(0.14, 0.14, 0.14, amber, 3.4, 3.62, SIDE - 0.3, bevel=0.03)

# The pavement in front, green behind
KERB = 0.14
box(8.4, KERB, 1.9, stone, 1.9, KERB / 2, 3.55, bevel=0.02)
for i in range(1, 6):
    box(0.02, 0.01, 1.86, shade, 1.9 - 4.2 + 1.4 * i, KERB, 3.55)
tree(-2.6, -5.6, 4.9, 11, 60000)
tree(1.2, -7.2, 5.6, 5, 60000)
bush(6.3, -0.6, 0.55, 3, 9000)
bush(7.2, -0.9, 0.4, 4, 7000)

# What is put out: a bin of each kind and a Christmas tree, a little larger than life
SLOTS = {"vegyes": 0.05, "szelektiv": 1.45, "zold": 2.85, "fenyo": 4.35}
BINS = {"vegyes": ("#59606d", "#3c424d"), "szelektiv": ("#f3c60f", "#d9ab00"), "zold": ("#4f9a37", "#3b7a29")}
BZ = 3.55


def wheelie(x, body, lid):
    e = bpy.data.objects.new("bin", None)
    ROOT.objects.link(e)
    b, c = mat("bin", body, 0.5), mat("lid", lid, 0.45)
    y0, y1, w0, w1, d0, d1 = KERB + 0.06, KERB + 1.26, 0.3, 0.39, 0.3, 0.42
    p = [(x + i * w, y, BZ + k * d) for y, w, d in ((y0, w0, d0), (y1, w1, d1)) for i, k in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    mesh("body", p, [(0, 1, 2, 3), (7, 6, 5, 4)] + [(i, i + 4, (i + 1) % 4 + 4, (i + 1) % 4) for i in range(4)], b, e, bevel=0.05)
    box(0.86, 0.09, 0.92, b, x, y1 - 0.02, BZ, e, bevel=0.03)
    box(0.9, 0.1, 0.96, c, x, y1 + 0.075, BZ, e, bevel=0.045)
    box(0.7, 0.07, 0.72, c, x, y1 + 0.14, BZ, e, bevel=0.03)
    for i in (-0.18, 0, 0.18):  # ribs on the front
        r = box(0.05, 0.75, 0.03, b, x + i, y0 + 0.62, BZ + 0.375, e, bevel=0.012)
        r.parent = e
    tube([(x - 0.3, y1 + 0.05, BZ - 0.56), (x + 0.3, y1 + 0.05, BZ - 0.56)], [0.035, 0.035], c, 10).parent = e
    for i in (-1, 1):
        o = tube([(x + i * 0.3, KERB + 0.15, BZ - 0.33), (x + i * 0.42, KERB + 0.15, BZ - 0.33)], [0.15, 0.15], rubber, 24)
        o.parent = e
    return e


def fir(x):
    e, rnd = bpy.data.objects.new("fir", None), random.Random(7)
    ROOT.objects.link(e)
    H = 1.95
    tube([(x, KERB, BZ), (x, KERB + H * 0.98, BZ)], [0.055, 0.012], mat("trunk", "#5d4631", 0.95), 10).parent = e
    needles = [mat(f"needle{i}", c, 0.6, trans=0.15) for i, c in enumerate(("#3a7d45", "#4a9152", "#2f6b3c"))]
    parts = [([], []) for _ in needles]
    for _ in range(620):  # branches, each with needles on both sides
        h = rnd.random() ** 1.35
        y, t = KERB + 0.28 + h * (H - 0.33), rnd.uniform(0, 2 * math.pi)
        length = 0.68 * (1 - h) ** 0.85 * rnd.uniform(0.8, 1.08) + 0.05
        d = Vector((math.cos(t), -0.32 + 0.5 * h, math.sin(t))).normalized()
        side = d.cross(Vector((0, 1, 0))).normalized()
        steps = max(5, int(length / 0.017))
        for i in range(steps):
            q = Vector((x, y, BZ)) + d * length * (i + 1) / steps
            for s in (-1, 1):
                verts, faces = parts[rnd.randrange(3)]
                n = (d * 0.75 + side * s + Vector((0, rnd.uniform(-0.2, 0.6), 0))).normalized() * rnd.uniform(0.06, 0.1)
                k = len(verts)
                verts += [tuple(q - d * 0.008), tuple(q + d * 0.008), tuple(q + n)]
                faces.append((k, k + 1, k + 2))
    for (verts, faces), m in zip(parts, needles):
        mesh("needles", verts, faces, m, e)
    return e


put_out = {k: fir(x) if k == "fenyo" else wheelie(x, *BINS[k]) for k, x in SLOTS.items()}


def layers(mode, parts):
    """The WebP files from the renders. A layer is the object itself and, as see-through black, only what it darkens
    around it: anything more (its reflection in a wheel) would paint the lorry over the bin next to it. The shadows
    fall to the left, so the card lays the parts from the right to the left."""
    def load(name):  # on a middle grey, to compare them
        pic = np.asarray(Image.open(os.path.join(HERE, f"{name}-{mode}.png")).convert("RGBA"), float)
        a = pic[..., 3:] / 255
        return pic[..., :3] * a + 128 * (1 - a)

    base = Image.open(os.path.join(HERE, f"auto-{mode}.png")).convert("RGBA")
    base.save(os.path.join(IMG, f"auto-{mode}.webp"), quality=86, method=6)
    lit = load("auto").mean(2)
    for part in parts:
        pic = load(part)
        alone = np.asarray(Image.open(os.path.join(HERE, f"{part}-{mode}-alone.png")).getchannel("A"), float) / 255
        dark = Image.fromarray(np.uint8(255 * np.clip(1.04 * (1 - (pic.mean(2) + 1) / (lit + 1)) - 0.04, 0, 1)))
        shadow = np.asarray(dark.filter(ImageFilter.MedianFilter(5)).filter(ImageFilter.GaussianBlur(1)), float) / 255
        alpha = alone + shadow * (1 - alone)
        color = pic * (alone / np.maximum(alpha, 1e-6))[..., None]
        out = np.dstack([color, alpha * 255]).round().astype(np.uint8)
        Image.fromarray(out, "RGBA").save(os.path.join(IMG, f"{part}-{mode}.webp"), quality=86, method=6)


def show(part):
    for k, e in put_out.items():
        for o in e.children:
            o.hide_render = k != part


# Light and camera
sky(DAY)
if DAY:
    lamp("SUN", "#ffe6bd", 3.4, (-3, 15, 14), (3, 1, 0), 0.03)
else:
    lamp("AREA", "#c9d8ff", 1500, (-13, 11, 10), (0, 1.5, 0), 7)
    lamp("AREA", "#9fb8ff", 900, (9, 11, -14), (4, 4, 0), 9)
camera((-11.2, 5.9, 18.2), (0.55, 1.5, 0.5), 21, WIDTH, round(WIDTH * 0.56))

scene.render.film_transparent = True
show(None)
render(f"auto-{MODE}", DAY, SAMPLES)
for part in PARTS:
    show(part)
    render(f"{part}-{MODE}", DAY, SAMPLES)
    # Its outline, from a picture of it alone
    others = [o for o in scene.objects if o.type == "MESH" and not o.hide_render and o.parent != put_out[part]]
    for o in others:
        o.hide_render = True
    render(f"{part}-{MODE}-alone", DAY, 8)
    for o in others:
        o.hide_render = False
layers(MODE, PARTS)
