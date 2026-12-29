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
plastic = mat("plastic", "#2b303a", 0.6)
chrome = mat("chrome", "#dfe4ec", 0.16, 1.0)
alu = mat("alu", "#c3c9d2", 0.32, 0.85)
lens = mat("lens", "#0b0e14", 0.06, 0.2, coat=1.0)
line = mat("line", "#7f8794", 0.7)
plate = mat("plate", "#f4f5f7", 0.4)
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


# Wheels: the front rims are domed, the rear ones deep, both with ten bolts and hand holes
R = 0.53
WHEELS = [-3.45, 1.35, 2.75]
TYRE = [(0.3, -0.16), (0.36, -0.175), (R - 0.05, -0.17), (R - 0.008, -0.14)]
for g in (-0.085, 0, 0.085):  # grooves of the tread
    TYRE += [(R, g - 0.03), (R, g - 0.01), (R - 0.02, g - 0.008), (R - 0.02, g + 0.008), (R, g + 0.01), (R, g + 0.03)]
TYRE += [(R - 0.008, 0.14), (R - 0.05, 0.17), (0.45, 0.178), (0.44, 0.172), (0.36, 0.175), (0.325, 0.15), (0.31, 0.12)]
DOMED = [(0.325, 0.15), (0.318, 0.165), (0.3, 0.165), (0.285, 0.1), (0.25, 0.085), (0.19, 0.15), (0.155, 0.155), (0.15, 0.13), (0.1, 0.13), (0.095, 0.2), (0.075, 0.215), (0, 0.215)]
DEEP = [(0.325, 0.15), (0.318, 0.165), (0.3, 0.165), (0.285, 0.12), (0.275, 0.0), (0.25, -0.03), (0.19, -0.05), (0.15, -0.05), (0.14, 0.06), (0.12, 0.08), (0, 0.08)]
for x in WHEELS:
    front_axle = x < 0
    for s in (1, -1):
        z = s * (SIDE - 0.17)
        lathe(TYRE, x, R, z, rubber, 72)
        if s < 0:
            continue
        lathe(DOMED if front_axle else DEEP, x, R, z, alu, 64)
        face = 0.118 if front_axle else -0.038
        for k in range(10):
            t = 2 * math.pi * (k + 0.5) / 10
            lathe([(0.026, -0.01), (0.026, 0.006), (0, 0.006)], x + 0.232 * math.cos(t), R + 0.232 * math.sin(t), z + face, black, 14)
            t = 2 * math.pi * k / 10
            q = 0.172 if front_axle else 0.17
            lathe([(0.014, -0.01), (0.014, 0.03), (0, 0.03)], x + q * math.cos(t), R + q * math.sin(t), z + (0.153 if front_axle else -0.05), steel, 8)
for x in WHEELS[1:]:  # mudguards with a rolled edge
    prism(arc(x, R, 0.68, 4, 176, 40) + arc(x, R, 0.64, 176, 4, 40), SIDE - 0.42, SIDE + 0.0, plastic)
    prism(arc(x, R, 0.7, 4, 176, 40) + arc(x, R, 0.655, 176, 4, 40), SIDE - 0.02, SIDE + 0.02, dark, 0.008)

# Chassis, tanks, side guards
box(8.3, 0.22, 0.9, black, -0.2, 0.82, 0)
box(7.6, 0.2, 0.08, dark, 0.2, 0.92, SIDE - 0.62)
box(0.8, 0.5, 0.5, plastic, -1.95, 0.68, SIDE - 0.36, bevel=0.03)  # battery box
for i in range(5):
    box(0.7, 0.025, 0.02, dark, -1.95, 0.52 + i * 0.08, SIDE - 0.1, bevel=0.006)
prism([(-1.35, 0.42), (0.3, 0.42), (0.36, 0.48), (0.36, 0.92), (0.3, 0.98), (-1.35, 0.98), (-1.41, 0.92), (-1.41, 0.48)], SIDE - 0.62, SIDE - 0.1, alu, 0.05)
for x in (-1.05, 0.0):  # straps of the fuel tank
    box(0.06, 0.6, 0.02, dark, x, 0.7, SIDE - 0.09, bevel=0.006)
lathe([(0.06, 0), (0.06, 0.05), (0.045, 0.06), (0, 0.06)], -1.24, 0.86, SIDE - 0.1, black, 20)
for y in (0.44, 0.82):
    box(2.8, 0.11, 0.045, alu, -0.92, y, SIDE - 0.02, bevel=0.014)
for x in (-2.0, -0.52, 0.3):
    box(0.06, 0.62, 0.04, steel, x, 0.68, SIDE - 0.06, bevel=0.01)
for x in (-1.4, -0.2):
    box(0.1, 0.04, 0.02, amber, x, 0.82, SIDE + 0.008, bevel=0.006)

# Cab: one curved shell, described by its front edge and half width at each height. A place on it is (s, y): s runs from
# the middle of the front (0) to the corner (1), around it (2) and back along the side (3); minus is the far side.
X1, RC, LEAN = -2.6, 0.3, 0.15
FX = [(0.3, -4.78), (0.7, -4.86), (1.05, -4.86), (1.8, -4.81), (2.95, -4.5), (3.12, -4.42), (3.24, -4.3), (3.32, -4.12), (3.36, -3.8)]
FW = [(0.3, 1.2), (0.7, 1.24), (1.9, 1.24), (2.95, 1.18), (3.12, 1.15), (3.24, 1.08), (3.32, 0.97), (3.36, 0.8)]
TH0 = math.atan(LEAN)


def cab(s, y, off=0.0):
    a, sg = abs(s), 1 if s >= 0 else -1
    f, w = (float(np.interp(y, *zip(*k))) for k in (FX, FW))
    zf = w - RC * (1 - math.sin(TH0))
    b = LEAN / 2 * zf
    if a <= 1:
        x, z, t = f + b * a * a, zf * a, TH0 * a
    elif a <= 2:
        t = TH0 + (a - 1) * (math.pi / 2 - TH0)
        x, z = f + b + RC * (math.cos(TH0) - math.cos(t)), zf + RC * (math.sin(t) - math.sin(TH0))
    else:
        xs, t = f + b + RC * math.cos(TH0), math.pi / 2
        x, z = xs + (a - 2) * (X1 - xs), w
    return (x - off * math.cos(t), y, sg * (z + off * math.sin(t)))


def at(x, y):
    """The s of a place on the side."""
    xs = cab(2, y)[0]
    return 2 + (x - xs) / (X1 - xs)


def finish(o, thick=0.0, bevel=0.0):
    if thick:
        m = o.modifiers.new("thick", "SOLIDIFY")
        m.thickness, m.offset = thick, 0
    if bevel:
        m = o.modifiers.new("bevel", "BEVEL")
        m.width, m.segments = bevel, 3
    o.modifiers.new("edges", "EDGE_SPLIT").split_angle = math.radians(35)
    return o


def patch(s0, s1, y0, y1, material, off=0.006, thick=0.0, nu=36, nw=8, bevel=0.0):
    """A plate that follows the cab. The s limits may depend on the height (0..1), the y limits and `off` on the way along."""
    fn = lambda q, t: q(t) if callable(q) else q
    p = []
    for j in range(nw + 1):
        w = j / nw
        for i in range(nu + 1):
            u = i / nu
            s = fn(s0, w) + (fn(s1, w) - fn(s0, w)) * u
            y = fn(y0, u) + (fn(y1, u) - fn(y0, u)) * w
            p.append(cab(s, y, off(w) if callable(off) else off))
    f = [(j * (nu + 1) + i, j * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i) for j in range(nw) for i in range(nu)]
    return finish(mesh("patch", p, f, material, smooth=True), thick, bevel)


def rounded(poly, r, n=6):
    """The polygon with its corners rounded."""
    out = []
    for i, q in enumerate(poly):
        q, a, b = Vector(q), Vector(poly[i - 1]), Vector(poly[(i + 1) % len(poly)])
        p0, p1 = q + (a - q).normalized() * r, q + (b - q).normalized() * r
        out += [tuple(p0 * (1 - t) ** 2 + q * 2 * t * (1 - t) + p1 * t * t) for t in (k / n for k in range(n + 1))]
    return out


def panel(poly, r, material, off):
    """A flat shape (x, y) on the near side of the cab."""
    p = [cab(at(x, y), y, off) for x, y in rounded(poly, r)]
    return mesh("panel", p, [tuple(range(len(p)))], material)


def shell(y0, y1, material, back=3.0, ny=40):
    ss = [i / 12 for i in range(12)] + [1 + i / 14 for i in range(14)] + [2, back]
    ss = [-q for q in reversed(ss[1:])] + ss
    p, n = [], len(ss)
    for j in range(ny + 1):
        p += [cab(q, y0 + (y1 - y0) * j / ny) for q in ss]
    f = [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(ny) for i in range(n)]
    f += [tuple(range(n)), tuple(range(ny * n, (ny + 1) * n))]
    return finish(mesh("shell", p, f, material, smooth=True))


shell(1.12, 3.36, white, ny=90)
shell(0.34, 0.6, plastic, 2.08, 12)  # bumper: dark below, white above with a dark middle
shell(0.605, 1.1, white, 2.08, 20)
patch(lambda w: -0.8 - 0.16 * w, lambda w: 0.8 + 0.16 * w, 0.6, 1.0, plastic, 0.01, nu=40)
prism([(-4.5, 0.4), (-4.13, 0.4)] + arc(-3.45, R, 0.67, 178, 4, 40) + [(-2.7, 0.55), (-2.62, 0.62), (-2.62, 1.16), (-4.5, 1.16)], -SIDE + 0.03, SIDE - 0.03, plastic, 0.02)
prism(arc(-3.45, R, 0.735, 172, 6, 40) + arc(-3.45, R, 0.665, 6, 172, 40), SIDE - 0.08, SIDE + 0.025, dark, 0.012)

# Windscreen with its dark frame, visor and wipers
patch(-1.62, 1.62, 1.83, 2.98, black, 0.004, nu=60)
patch(-1.5, 1.5, 1.93, 2.86, glass, 0.012, nu=60)
patch(-1.45, 1.45, 2.84, 3.04, lens, lambda w: 0.17 - 0.13 * w, 0.02, nu=60)
for s in (-0.62, 0.0, 0.62):
    pts = [cab(s + d, y, 0.035) for d, y in ((0, 1.9), (0.24, 2.08), (0.5, 2.24))]
    tube(pts, [0.012, 0.01, 0.008], black, 8)
for s in (-0.9, -0.3, 0.3, 0.9):  # marker lights above it
    box(0.05, 0.035, 0.12, amber, *cab(s, 3.13, 0.01), bevel=0.012)

# Grille: it widens towards the bumper, bright-edged slats and a plain round badge
wide = lambda y: 0.98 - 0.2 * (y - 1.0) / 0.75
patch(lambda w: -wide(1.0 + 0.75 * w) - 0.03, lambda w: wide(1.0 + 0.75 * w) + 0.03, 1.0, 1.76, black, 0.012)
for i in range(5):
    y = 1.05 + i * 0.128
    q = wide(y + 0.04)
    patch(-q, q, y, y + 0.082, plastic, lambda w: 0.075 - 0.04 * w, 0.02, bevel=0.005)
    patch(-q, q, y + 0.004, y + 0.02, chrome, 0.09, 0.012)
badge = Matrix.Translation(v(*cab(0, 1.47, 0.1))) @ Matrix.Rotation(math.radians(-90), 4, "Z")
lathe([(0.15, -0.03), (0.15, 0.01), (0.138, 0.022), (0.124, 0.01), (0.12, -0.005), (0, -0.005)], 0, 0, 0, chrome).matrix_world = badge
for k in range(3):  # our three arrows, small
    a = math.radians(90 + 120 * k)
    q = [(r * math.cos(a + d), r * math.sin(a + d), 0.004) for r, d in ((0.1, 0), (0.1, -1.2), (0.055, -1.75), (0.055, -1.2), (0.055, 0))]
    mesh("mark", q, [(0, 1, 2, 3, 4)], lime).matrix_world = badge
patch(-1.75, 1.75, 1.775, 1.79, line, 0.004)  # edge of the front flap

# Bumper: intake, number plate, fog lights and swept headlights that reach around the corner
patch(-0.72, 0.72, 0.42, 0.6, black, 0.008)
for y in (0.47, 0.53):
    patch(-0.7, 0.7, y, y + 0.018, plastic, 0.02, 0.012)
patch(-0.28, 0.28, 0.72, 0.83, plate, 0.02, 0.012)
patch(-1.9, 1.9, 0.36, 0.385, dark, 0.02, 0.03)
for g in (1, -1):
    lo, hi = lambda u: 0.67 + 0.06 * u, lambda u: 0.92 + 0.14 * u ** 1.4
    a, b = (0.98, 1.88) if g > 0 else (-0.98, -1.88)
    patch(a, b, lo, hi, lens, 0.012, 0.02)
    patch(a * 1.02, b * 0.985, lambda u: hi(u) - 0.045, lambda u: hi(u) - 0.02, head, 0.026, 0.008)  # daylight strip
    patch(b * 0.99, b * 0.95, lambda u: 0.75, lambda u: 1.0, head, 0.026, 0.008, nu=6)
    for s, r in ((1.14, 0.062), (1.4, 0.055)):
        c = cab(g * s, 0.795, 0.02)
        d = Vector(cab(g * s, 0.795, 1.0)) - Vector(cab(g * s, 0.795, 0))
        for rr, zz, m in ((r + 0.012, 0.0, chrome), (r, 0.014, head)):
            o = lathe([(rr, -0.02), (rr, 0), (rr * 0.8, 0.012), (rr * 0.45, 0.02), (0, 0.023)], 0, 0, 0, m, 28)
            o.matrix_world = Matrix.Translation(v(*c)) @ v(*d).to_track_quat("-Y", "Z").to_matrix().to_4x4() @ Matrix.Translation((0, -zz, 0))
    patch(a * 1.05, b * 0.9, 0.44, 0.53, lens, 0.01, 0.012)
    patch(a * 1.1, a * 1.3, 0.455, 0.515, head, 0.02, 0.008, nu=8)
    patch(b * 0.9, b * 0.99, 0.625, 0.655, orange, 0.016, 0.01, nu=8)
    # Wind deflector on the corner and the mirrors
    patch(g * 1.66, g * 1.9, 1.22, 1.72, plastic, 0.03, 0.02, nu=8)
    zz = g * (SIDE + 0.19)
    tube([(-4.34, 2.9, g * 1.17), (-4.55, 2.92, zz * 0.95), (-4.6, 2.86, zz)], [0.03, 0.028, 0.028], black, 10)
    tube([(-4.4, 1.98, g * 1.22), (-4.56, 1.98, zz * 0.96), (-4.6, 2.06, zz)], [0.026] * 3, black, 10)
    box(0.15, 0.56, 0.27, plastic, -4.61, 2.55, zz, bevel=0.055)
    box(0.14, 0.24, 0.26, plastic, -4.61, 2.12, zz, bevel=0.05)
    box(0.012, 0.03, 0.12, amber, -4.69, 2.33, zz, bevel=0.005)
tube([cab(1.35, 2.95, 0.02), cab(1.3, 2.93, 0.26), cab(1.25, 2.86, 0.3)], [0.018] * 3, black, 8)
box(0.13, 0.12, 0.24, plastic, *cab(1.25, 2.8, 0.32), bevel=0.04)

# Doors: window with a lower front corner, seams, handle, steps
WIN = [(-4.36, 2.02), (-4.02, 1.94), (-3.12, 1.94), (-3.12, 2.95), (-4.03, 2.95), (-4.3, 2.4)]
panel([(-4.42, 1.96), (-4.02, 1.88), (-3.06, 1.88), (-3.06, 3.01), (-4.07, 3.01), (-4.36, 2.42)], 0.08, black, 0.004)
panel(WIN, 0.06, glass, 0.01)
box(0.022, 1.0, 0.01, black, -3.93, 2.44, cab(at(-3.93, 2.4), 2.4)[2] + 0.014)
for x0, x1, y0, y1 in ((-3.0, -2.986, 1.14, 3.12), (-4.44, -4.426, 1.14, 1.95), (-4.44, -2.99, 1.14, 1.154), (-4.44, -3.05, 1.74, 1.748)):
    panel([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], 0.001, line, 0.004)
panel([(-3.36, 1.58), (-3.08, 1.58), (-3.08, 1.7), (-3.36, 1.7)], 0.04, dark, 0.005)
box(0.24, 0.035, 0.035, plastic, -3.22, 1.655, 1.262, bevel=0.012)
panel([(-4.42, 1.24), (-2.62, 1.24), (-2.62, 1.29), (-4.42, 1.29)], 0.004, orange, 0.007)
for y in (0.52, 0.8):
    box(0.27, 0.17, 0.02, black, -4.33, y + 0.06, SIDE - 0.035, bevel=0.008)
    box(0.27, 0.035, 0.09, alu, -4.33, y, SIDE - 0.045, bevel=0.01)
box(0.018, 0.75, 0.03, chrome, -2.93, 2.3, 1.235, bevel=0.007)  # grab rail
box(0.06, 0.03, 0.02, amber, -2.72, 1.42, 1.25, bevel=0.006)

# Roof: a light bar, horns and a hatch
box(0.7, 0.05, 0.75, shade, -3.4, 3.37, 0, bevel=0.03)
box(0.2, 0.06, 1.7, dark, -3.75, 3.39, 0, bevel=0.025)
for z in (-0.68, 0.68):
    lathe([(0.1, 0), (0.1, 0.13), (0.08, 0.17), (0, 0.18)], 0, 0, 0, amber, 28).matrix_world = Matrix.Translation(v(-3.75, 3.41, z)) @ Matrix.Rotation(math.radians(90), 4, "X")
for z in (0.12, 0.3):
    tube([(-3.55, 3.47, z), (-3.95, 3.47, z), (-4.05, 3.47, z)], [0.02, 0.028, 0.06], chrome, 16)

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

# Between the cab and the body: air intake, lifting cylinder and pipes; seams, reflectors and a ladder on the body
tube([(-2.48, 1.0, SIDE - 0.3), (-2.48, 3.1, SIDE - 0.3)], [0.1, 0.1], plastic, 20)
box(0.2, 0.4, 0.3, plastic, -2.48, 3.12, SIDE - 0.3, bevel=0.03)
for i in range(4):
    box(0.21, 0.025, 0.24, black, -2.48, 3.0 + i * 0.075, SIDE - 0.27)
for y in (1.62, 1.72):
    tube([(B0 - 0.28, y, SIDE - 0.5), (B0 - 0.05, y + 0.1, SIDE - 0.3)], [0.018, 0.018], black, 8)
for x in (-1.55, -0.7, 0.95, 1.8):  # reflectors in the lower frame
    box(0.13, 0.035, 0.012, amber if x < 0 else orange, x, BY0 + 0.155, SIDE + 0.003, bevel=0.004)
for i in range(9):  # rivets of the frame
    for y in (BY0 + 0.15, BY1 - 0.09):
        if abs(y - BY1) < 0.2 or i % 2:
            lathe([(0.013, 0), (0.01, 0.008), (0, 0.01)], B0 + 0.3 + i * 0.5, y, SIDE + 0.0, line, 8)
tube([(B0 + 0.1, BY1 + 0.03, SIDE - 0.12), (B1 - 0.1, BY1 + 0.03, SIDE - 0.12)], [0.022, 0.022], steel, 10)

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

# More of the loader: ribs, hoses, a hatch, an emergency button, a foot plate for the crew
Z1 = SIDE - 0.03
for x, y0, y1 in ((3.95, 1.3, 2.55), (4.22, 1.3, 2.05)):
    prism([(x, y0), (x + 0.055, y0), (x + 0.055, y1 - 0.12), (x, y1)], Z1 - 0.01, Z1 + 0.035, white, 0.012)
for k, d in enumerate((0.0, 0.05)):
    tube([(2.62, 3.3 - d, Z1 + 0.05), (2.95, 3.12 - d, Z1 + 0.1), (3.2, 2.6 - d, Z1 + 0.13), (3.5, 2.25 - d, Z1 + 0.1), (3.86, 1.9 - d, Z1 + 0.05)], [0.014] * 5, black, 8)
box(0.44, 0.36, 0.012, white, 3.45, 2.8, Z1 + 0.03, bevel=0.01)
box(0.07, 0.03, 0.02, dark, 3.62, 2.8, Z1 + 0.045, bevel=0.006)
box(0.2, 0.26, 0.05, plastic, 3.72, 1.38, Z1 + 0.02, bevel=0.015)
for y, m in ((1.45, tail), (1.37, lime), (1.3, black)):
    lathe([(0.026, 0), (0.026, 0.025), (0, 0.03)], 3.72, y, Z1 + 0.045, m, 16)
for x0 in (3.2, 3.5, 3.8):  # slanted warning stripes along the bottom
    prism([(x0, 0.78), (x0 + 0.14, 0.78), (x0 + 0.26, 0.98), (x0 + 0.12, 0.98)], Z1 - 0.005, Z1 + 0.006, orange)
box(0.36, 0.035, 0.42, alu, 4.55, 0.5, SIDE - 0.35, bevel=0.01)
for z in (SIDE - 0.54, SIDE - 0.16):
    tube([(4.4, 0.52, z), (4.4, 0.95, z)], [0.018, 0.018], steel, 8)
tube([(4.42, 1.35, SIDE + 0.03), (4.5, 1.4, SIDE + 0.07), (4.36, 2.0, SIDE + 0.07), (4.28, 2.05, SIDE + 0.0)], [0.016] * 4, chrome, 10)
box(0.05, 0.42, 0.55, rubber, 3.4, 0.42, SIDE - 0.3)  # mud flap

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
BINS = {"vegyes": ("#292b30", "#33363d"), "szelektiv": ("#e3c21c", "#ebcb28"), "zold": ("#416a38", "#4a7840")}
BZ = 3.55
sticker = mat("sticker", "#e0221b", 0.35, coat=0.3)
letters = mat("letters", "#ffffff", 0.4)


def ring(w, d, r, y, x, z, n=7):
    """A rounded rectangle lying at the height y."""
    p = []
    for cx, cz, a0 in ((w - r, d - r, 0), (-w + r, d - r, 90), (-w + r, -d + r, 180), (w - r, -d + r, 270)):
        for i in range(n + 1):
            t = math.radians(a0 + 90 * i / n)
            p.append((x + cx + r * math.cos(t), y, z + cz + r * math.sin(t)))
    return p


def loft(rings, material, parent):
    n, p = len(rings[0]), [q for g in rings for q in g]
    f = [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(len(rings) - 1) for i in range(n)]
    f += [tuple(range(n)), tuple(range(len(p) - n, len(p)))]
    return finish(mesh("loft", p, f, material, parent, smooth=True))


def wheelie(x, body, lid):
    e = bpy.data.objects.new("bin", None)
    ROOT.objects.link(e)
    b, c = mat("bin", body, 0.42), mat("lid", lid, 0.38)
    y0, H, W0, W1, D0, D1 = KERB + 0.03, 1.27, 0.282, 0.328, 0.3, 0.362
    side = lambda t: (W0 + (W1 - W0) * t, D0 + (D1 - D0) * t)
    loft([ring(W0 - 0.03, D0 - 0.03, 0.07, y0, x, BZ), ring(W0 - 0.006, D0 - 0.006, 0.08, y0 + 0.02, x, BZ)]
         + [ring(*side(t), 0.085, y0 + H * t, x, BZ) for t in (0.045, 0.3, 0.6, 0.86, 1)], b, e)
    y1 = y0 + H
    # The collar the lorry lifts it by, on gussets, then the lid: a rim, a step and a raised middle with a grip
    loft([ring(0.335, 0.37, 0.07, y1 - 0.12, x, BZ), ring(0.38, 0.414, 0.05, y1 - 0.045, x, BZ), ring(0.38, 0.414, 0.05, y1, x, BZ)], b, e)
    for i in (-0.24, -0.08, 0.08, 0.24):
        box(0.016, 0.11, 0.05, b, x + i, y1 - 0.1, BZ + 0.38, e, bevel=0.005)
    loft([ring(0.4, 0.434, 0.05, y1 + 0.004, x, BZ), ring(0.404, 0.438, 0.05, y1 + 0.05, x, BZ), ring(0.394, 0.428, 0.05, y1 + 0.066, x, BZ)], c, e)
    loft([ring(0.355, 0.39, 0.08, y1 + 0.06, x, BZ), ring(0.345, 0.38, 0.09, y1 + 0.115, x, BZ), ring(0.318, 0.352, 0.1, y1 + 0.14, x, BZ), ring(0.25, 0.285, 0.12, y1 + 0.155, x, BZ)], c, e)
    loft([ring(0.24, 0.12, 0.05, y1 + 0.14, x, BZ + 0.16), ring(0.21, 0.09, 0.05, y1 + 0.185, x, BZ + 0.16)], c, e)
    for i in (-0.25, 0.25):
        box(0.1, 0.07, 0.1, c, x + i, y1 + 0.13, BZ - 0.37, e, bevel=0.015)
    tube([(x - 0.29, y1 + 0.06, BZ - 0.5), (x + 0.29, y1 + 0.06, BZ - 0.5)], [0.028, 0.028], c, 12).parent = e
    tube([(x - 0.32, KERB + 0.13, BZ - 0.31), (x + 0.32, KERB + 0.13, BZ - 0.31)], [0.02, 0.02], steel, 10).parent = e
    for i in (-1, 1):
        o = lathe([(0.0, -0.035), (0.11, -0.035), (0.135, -0.025), (0.135, 0.025), (0.11, 0.035), (0.09, 0.02), (0.05, 0.02), (0.04, 0.035), (0, 0.035)], 0, 0, 0, rubber, 36, e)
        o.matrix_world = Matrix.Translation(v(x + i * 0.35, KERB + 0.135, BZ - 0.31)) @ Matrix.Rotation(math.radians(90), 4, "Z")
    # The red sticker, leaning with the front
    t = 0.76
    place = Matrix.Translation(v(x, y0 + H * t, BZ + side(t)[1] + 0.002)) @ Matrix.Rotation(math.radians(90) + math.atan((D1 - D0) / H), 4, "X")
    q = [(-0.155, -0.045), (0.155, -0.045), (0.155, 0.045), (-0.155, 0.045)]
    me = bpy.data.meshes.new("sticker")
    me.from_pydata([(a, d, 0.002) for a, d in q], [], [(0, 1, 2, 3)])
    me.materials.append(sticker)
    o = bpy.data.objects.new("sticker", me)
    t = bpy.data.curves.new("sulo", "FONT")
    t.body, t.size, t.align_x, t.align_y, t.offset, t.extrude, t.space_character = "SULO", 0.086, "CENTER", "CENTER", 0.0032, 0.001, 1.12
    t.materials.append(letters)
    w = bpy.data.objects.new("sulo", t)
    for k, d in ((o, 0), (w, 0.005)):
        ROOT.objects.link(k)
        k.parent = e
        k.matrix_world = place @ Matrix.Translation((0, 0, d))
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
