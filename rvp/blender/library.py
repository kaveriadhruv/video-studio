"""Set and prop library for build.py (runs inside Blender). build.py injects its helpers (box, cyl, sphere, text,
mat, empty, tree, house, ground, new_group, SET, ...) into this module before use. Vocabulary: LIBRARY.md."""
import math
import random

TAU = math.tau


def _g():
    return globals()


# ------------------------------------------------------------------ helpers

def room(floor="#e7d8c4", wall="#fde7c8", w=16.0, back=4.6, side=True, floor2=None, ceiling=True, h=7.0):
    """Open-front room: floor, back wall, side walls."""
    if floor2:
        for i in range(-int(w / 2), int(w / 2) + 1):
            for j in range(-5, int(back) + 1):
                box("tile", (1.0, 1.0, 0.1), (i, j, -0.05), mat(floor if (i + j) % 2 else floor2, 0.4), bevel=0.01)
    else:
        box("floor", (w + 4, 16, 0.12), (0, -2, -0.06), mat(floor, 0.5), bevel=0)
    box("wall", (w + 4, 0.4, h), (0, back, h / 2), mat(wall, 0.85), bevel=0)
    box("trim", (w + 4, 0.45, 0.35), (0, back - 0.05, 0.17), mat("#8b5a2b", 0.6), bevel=0.02)
    if side:
        for x in (-w / 2 - 1, w / 2 + 1):
            box("wall", (0.4, 8, h), (x, back - 4, h / 2), mat(wall, 0.85), bevel=0)
    if ceiling:
        box("ceiling", (w + 4, 16, 0.3), (0, -2, h + 0.15), mat("#fafafa", 0.9), bevel=0)


def wall_window(x, z, back=4.6, w=2.2, h=1.8, night=False):
    box("window", (w, 0.1, h), (x, back - 0.23, z), mat("#fff7d6" if not night else "#2a3d7a", 0.1, emit=2.0 if not night else 0.8), bevel=0.02)
    box("wframe", (w + 0.25, 0.14, 0.14), (x, back - 0.25, z), mat("#ffffff", 0.5), bevel=0.02)
    box("wframe", (0.14, 0.14, h + 0.2), (x, back - 0.25, z), mat("#ffffff", 0.5), bevel=0.02)


def place(root, p):
    root.location = (p.get("at", [0, 0])[0], p.get("at", [0, 0])[1], p.get("z", 0))
    root.rotation_euler = (0, math.radians(p.get("tilt", 0)), math.radians(p.get("rot", 0)))  # tilt = fallen over
    s = p.get("scale", 1.0)
    root.scale = (s, s, s)
    return root


def R(name):
    new_group()
    return empty(name)


def done(r):
    SET["sticky"] = False
    return r


# ------------------------------------------------------------------ props (each builds at the origin, place() moves it)

def p_cookie(p, r):
    cyl("cookie", 0.22, 0.06, (0, 0, 0.03), mat("#c98a4b", 0.8), r, seg=16)
    for k in range(5):
        a = k * 1.3
        sphere("chip", (0.05, 0.05, 0.03), (0.12 * math.cos(a), 0.12 * math.sin(a), 0.065), mat("#3b2314", 0.6), r, seg=6)


def p_plate(p, r):
    cyl("plate", 0.42, 0.04, (0, 0, 0.02), mat("#ffffff", 0.3), r, seg=24)
    for k in range(p.get("count", 4)):
        a = k / max(1, p.get("count", 4)) * TAU
        c = empty("c", (0.18 * math.cos(a), 0.18 * math.sin(a), 0.05 + 0.03 * k), r)
        p_cookie(p, c)


def p_cookie_jar(p, r):
    glass = mat("#d7f0ff", 0.05, emit=0.15)
    cyl("jar", 0.55, 1.1, (0, 0, 0.55), glass, r, seg=24)
    cyl("lid", 0.6, 0.16, (0, 0, 1.18), mat(p.get("color", "#e11d48"), 0.4), r, seg=24)
    sphere("knob", (0.2, 0.2, 0.16), (0, 0, 1.32), mat(p.get("color", "#e11d48"), 0.4), r, seg=12)
    if not p.get("empty"):
        for k in range(6):
            c = empty("c", (0.25 * math.cos(k), 0.25 * math.sin(k), 0.15 + 0.12 * k), r)
            p_cookie(p, c)
    box("label", (0.6, 0.02, 0.3), (0, -0.54, 0.6), mat("#fff7d6", 0.6), parent=r, bevel=0.02)
    text("lt", p.get("text", "COOKIES"), 0.12, (0, -0.56, 0.6), mat("#7c2d12", 0.5), r)


def p_tray(p, r):
    box("tray", (1.0, 0.7, 0.05), (0, 0, 0.03), mat("#9ca3af", 0.3, metal=0.7), parent=r, bevel=0.02)
    for i in range(3):
        for j in range(2):
            c = empty("c", (-0.3 + i * 0.3, -0.15 + j * 0.3, 0.06), r)
            p_cookie(p, c)


def p_cake(p, r):
    cyl("cake", 0.5, 0.45, (0, 0, 0.23), mat("#f9a8d4", 0.6), r, seg=24)
    cyl("icing", 0.52, 0.1, (0, 0, 0.47), mat("#ffffff", 0.4), r, seg=24)
    for k in range(5):
        a = k / 5 * TAU
        cyl("candle", 0.03, 0.22, (0.3 * math.cos(a), 0.3 * math.sin(a), 0.62), mat("#60a5fa", 0.4), r, seg=8)
        sphere("flame", (0.05, 0.05, 0.09), (0.3 * math.cos(a), 0.3 * math.sin(a), 0.77), mat("#ffcc33", 0.2, emit=12), r, seg=6)


def p_cupcake(p, r):
    cyl("cup", 0.16, 0.18, (0, 0, 0.09), mat("#60a5fa", 0.6), r, seg=12, r2=0.2)
    sphere("top", (0.42, 0.42, 0.3), (0, 0, 0.24), mat(p.get("color", "#f9a8d4"), 0.5), r, seg=12)
    sphere("cherry", (0.08, 0.08, 0.08), (0, 0, 0.4), mat("#dc2626", 0.3), r, seg=8)


def p_bread(p, r):
    sphere("loaf", (0.7, 0.35, 0.3), (0, 0, 0.15), mat("#d4a056", 0.7), r, seg=14)


def p_donut(p, r):
    bpy.ops.mesh.primitive_torus_add(major_radius=0.18, minor_radius=0.08)
    d = bpy.context.active_object
    d.data.materials.append(mat("#e9a35b", 0.7))
    d.parent = r
    d.location = (0, 0, 0.08)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.18, minor_radius=0.075)
    i = bpy.context.active_object
    i.data.materials.append(mat(p.get("color", "#f472b6"), 0.4))
    i.parent = r
    i.location = (0, 0, 0.11)


def p_pizza(p, r):
    cyl("pizza", 0.6, 0.05, (0, 0, 0.03), mat("#f2b04d", 0.7), r, seg=24)
    cyl("sauce", 0.52, 0.02, (0, 0, 0.06), mat("#d1442a", 0.6), r, seg=24)
    for k in range(7):
        sphere("pep", (0.12, 0.12, 0.03), (0.3 * math.cos(k), 0.3 * math.sin(k * 1.7), 0.075), mat("#9b1c1c", 0.5), r, seg=8)


def p_apple(p, r):
    sphere("apple", (0.3, 0.3, 0.28), (0, 0, 0.14), mat(p.get("color", "#dc2626"), 0.35), r, seg=14)
    cyl("stem", 0.02, 0.1, (0, 0, 0.32), mat("#5b3a1e", 0.6), r, seg=6)


def p_milk(p, r):
    box("milk", (0.3, 0.3, 0.55), (0, 0, 0.28), mat("#ffffff", 0.5), parent=r, bevel=0.03)
    box("label", (0.31, 0.31, 0.2), (0, 0, 0.3), mat("#60a5fa", 0.5), parent=r, bevel=0.01)


def p_ice_cream(p, r):
    cyl("cone", 0.14, 0.4, (0, 0, 0.2), mat("#d4a056", 0.7), r, seg=12, r2=0.0, rot=(math.pi, 0, 0))
    sphere("scoop", (0.32, 0.32, 0.3), (0, 0, 0.45), mat(p.get("color", "#fbcfe8"), 0.5), r, seg=12)


def p_bowl(p, r):
    cyl("bowl", 0.45, 0.35, (0, 0, 0.18), mat(p.get("color", "#f1f5f9"), 0.3), r, seg=24, r2=0.25 * 0 + 0.3)
    cyl("dough", 0.38, 0.05, (0, 0, 0.33), mat("#f5deb3", 0.7), r, seg=20)
    cyl("spoon", 0.03, 0.7, (0.15, 0, 0.5), mat("#a16207", 0.6), r, seg=6, rot=(0, 0.4, 0))


def p_flour_bag(p, r):
    box("bag", (0.7, 0.45, 0.9), (0, 0, 0.45), mat("#f5f0e6", 0.9), parent=r, bevel=0.15)
    text("ft", "FLOUR", 0.16, (0, -0.24, 0.5), mat("#a16207", 0.6), r)


def p_flour_cloud(p, r):
    rng = random.Random(4)
    for k in range(9):
        sphere("puff", (rng.uniform(0.3, 0.7),) * 3, (rng.uniform(-0.8, 0.8), rng.uniform(-0.3, 0.3), rng.uniform(0.2, 1.2)),
               mat("#ffffff", 0.9, emit=0.3), r, seg=10)


def p_footprints(p, r):
    a, b = p.get("at", [0, 0]), p.get("to", [0, 4])
    n = p.get("count", 10)
    dx, dy = b[0] - a[0], b[1] - a[1]
    yaw = math.atan2(dx, -dy)
    for k in range(n):
        t = k / max(1, n - 1)
        side = 0.18 if k % 2 else -0.18
        ox, oy = side * math.cos(yaw), side * math.sin(yaw)
        f = box("print", (0.26, 0.42, 0.015), (dx * t + ox, dy * t + oy, 0.01), mat(p.get("color", "#ffffff"), 0.9, emit=0.3), parent=r, bevel=0.01)
        f.rotation_euler = (0, 0, yaw)
    r.location = (a[0], a[1], p.get("z", 0.0))
    p["_placed"] = True


def p_tracks(p, r):
    """Two thin wheel tracks from "at" to "to" (e.g. in flour)."""
    a, b = p.get("at", [0, 0]), p.get("to", [0, 4])
    dx, dy = b[0] - a[0], b[1] - a[1]
    ln = math.hypot(dx, dy)
    yaw = math.atan2(dx, -dy)
    for side in (-0.42, 0.42):  # dark grooves so they read clearly on white flour
        box("track", (0.18, ln, 0.02), (side, -ln / 2, 0.015), mat(p.get("color", "#475569"), 0.9), parent=r, bevel=0)
        for k in range(int(ln / 0.35)):
            box("tread", (0.2, 0.06, 0.025), (side, -0.2 - k * 0.35, 0.02), mat("#334155", 0.9), parent=r, bevel=0)
    r.location = (a[0], a[1], p.get("z", 0.0))
    r.rotation_euler = (0, 0, yaw)
    p["_placed"] = True


def p_flour_floor(p, r):
    """A dusting of flour on the floor around "at" (size = radius)."""
    rng = random.Random(p.get("seed", 5))
    rad = p.get("size", 2.5)
    cyl("dust", rad, 0.008, (0, 0, 0.006), mat("#f8fafc", 0.95, emit=0.15), r, seg=32)
    for k in range(40):
        a_, d_ = rng.uniform(0, TAU), rng.uniform(0, rad * 1.15)
        cyl("speck", rng.uniform(0.05, 0.18), 0.01, (d_ * math.cos(a_), d_ * math.sin(a_), 0.01), mat("#ffffff", 0.9), r, seg=8)


def p_cookie_pile(p, r):
    rng = random.Random(p.get("seed", 7))
    for k in range(p.get("count", 30)):
        rad = rng.uniform(0, 0.9)
        a_ = rng.uniform(0, TAU)
        c = empty("c", (rad * math.cos(a_), rad * math.sin(a_), 0.05 + (0.9 - rad) * 0.5 * rng.random()), r)
        c.rotation_euler = (rng.uniform(-0.6, 0.6), rng.uniform(-0.6, 0.6), rng.uniform(0, 3))
        p_cookie(p, c)


def p_lock_icon(p, r):
    box("lock", (0.5, 0.2, 0.4), (0, 0, 0.2), mat("#facc15", 0.3, metal=0.7), parent=r, bevel=0.05)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.17, minor_radius=0.05, rotation=(math.pi / 2, 0, 0))
    t = bpy.context.active_object
    t.data.materials.append(mat("#facc15", 0.3, metal=0.7))
    t.parent = r
    t.location = (0, 0, 0.45)


def p_candy(p, r):
    sphere("candy", (0.25, 0.25, 0.25), (0, 0, 0.13), mat(p.get("color", "#a855f7"), 0.3), r, seg=10)
    for s in (1, -1):
        cyl("wrap", 0.1, 0.15, (s * 0.18, 0, 0.13), mat(p.get("color", "#a855f7"), 0.3), r, seg=6, r2=0.0, rot=(0, -s * math.pi / 2, 0))


# furniture
def p_table(p, r):
    c = mat(p.get("color", "#a0652d"), 0.6)
    box("top", (2.2, 1.3, 0.12), (0, 0, 1.0), c, parent=r, bevel=0.03)
    for x in (-0.95, 0.95):
        for y in (-0.5, 0.5):
            box("leg", (0.12, 0.12, 1.0), (x, y, 0.5), c, parent=r, bevel=0.02)


def p_chair(p, r):
    c = mat(p.get("color", "#b45309"), 0.6)
    box("seat", (0.8, 0.8, 0.1), (0, 0, 0.8), c, parent=r, bevel=0.03)
    box("back", (0.8, 0.1, 0.9), (0, 0.35, 1.25), c, parent=r, bevel=0.03)
    for x in (-0.33, 0.33):
        for y in (-0.33, 0.33):
            box("leg", (0.09, 0.09, 0.8), (x, y, 0.4), c, parent=r, bevel=0.02)


def p_sofa(p, r):
    c = mat(p.get("color", "#2563eb"), 0.8)
    box("base", (3.0, 1.2, 0.6), (0, 0, 0.45), c, parent=r, bevel=0.12)
    box("back", (3.0, 0.35, 0.9), (0, 0.45, 1.0), c, parent=r, bevel=0.12)
    for x in (-1.4, 1.4):
        box("arm", (0.3, 1.2, 0.8), (x, 0, 0.7), c, parent=r, bevel=0.1)
    for x in (-0.7, 0.7):
        box("cushion", (1.3, 0.9, 0.2), (x, -0.05, 0.85), mat(p.get("color2", "#60a5fa"), 0.8), parent=r, bevel=0.08)


def p_bed(p, r):
    box("frame", (2.2, 3.4, 0.5), (0, 0, 0.45), mat("#8b5a2b", 0.6), parent=r, bevel=0.05)
    box("mattress", (2.1, 3.3, 0.35), (0, 0, 0.85), mat("#ffffff", 0.8), parent=r, bevel=0.1)
    box("blanket", (2.2, 2.2, 0.15), (0, -0.55, 1.05), mat(p.get("color", "#a78bfa"), 0.8), parent=r, bevel=0.06)
    box("pillow", (1.4, 0.6, 0.3), (0, 1.25, 1.15), mat("#ffffff", 0.8), parent=r, bevel=0.12)


def p_shelf(p, r):
    c = mat(p.get("color", "#8b5a2b"), 0.6)
    for z in (0.4, 1.3, 2.2):
        box("board", (2.4, 0.6, 0.1), (0, 0, z), c, parent=r, bevel=0.02)
    for x in (-1.2, 1.2):
        box("side", (0.1, 0.6, 2.4), (x, 0, 1.2), c, parent=r, bevel=0.02)
    fill = p.get("items", "bread")
    for z in (0.5, 1.4, 2.3):
        for k in range(4):
            e = empty("it", (-0.85 + k * 0.57, 0, z), r)
            e.scale = (0.5, 0.5, 0.5)
            PROPS.get(fill, p_bread)(p, e)


def p_bookshelf(p, r):
    c = mat(p.get("color", "#7c4a1e"), 0.6)
    box("case", (2.4, 0.6, 3.4), (0, 0.05, 1.7), c, parent=r, bevel=0.03)
    rng = random.Random(p.get("seed", 3))
    cols = ["#dc2626", "#2563eb", "#16a34a", "#eab308", "#7c3aed", "#f97316", "#0d9488"]
    for z in (0.3, 1.1, 1.9, 2.7):
        x = -1.05
        while x < 1.0:
            w = rng.uniform(0.12, 0.22)
            h = rng.uniform(0.5, 0.7)
            box("book", (w, 0.45, h), (x + w / 2, -0.12, z + h / 2), mat(rng.choice(cols), 0.6), parent=r, bevel=0.01)
            x += w + 0.02


def p_desk(p, r):
    p_table(dict(p, color=p.get("color", "#d6a26b")), r)
    box("drawer", (0.7, 1.2, 0.6), (0.7, 0, 0.6), mat(p.get("color", "#c08457"), 0.6), parent=r, bevel=0.03)


def p_counter(p, r):
    box("counter", (p.get("w", 4.0), 1.0, 1.1), (0, 0, 0.55), mat(p.get("color", "#b45309"), 0.5), parent=r, bevel=0.04)
    box("ctop", (p.get("w", 4.0) + 0.1, 1.1, 0.1), (0, 0, 1.12), mat("#f5f5f4", 0.3), parent=r, bevel=0.02)


def p_display_case(p, r):
    w = p.get("w", 3.0)
    box("base", (w, 1.0, 0.9), (0, 0, 0.45), mat("#9a3412", 0.5), parent=r, bevel=0.04)
    box("glass", (w, 0.9, 0.8), (0, 0, 1.3), mat("#e0f2fe", 0.05, emit=0.2), parent=r, bevel=0.03)
    if not p.get("empty"):
        for k in range(int(w / 0.5)):
            c = empty("c", (-w / 2 + 0.3 + k * 0.5, 0, 0.95), r)
            p_cookie(p, c)
    else:
        for k in range(6):
            sphere("crumb", (0.05, 0.05, 0.03), (-w / 2 + 0.4 + k * 0.4, (k % 3 - 1) * 0.2, 0.92), mat("#c98a4b", 0.8), r, seg=6)


def p_oven(p, r):
    box("oven", (1.6, 1.2, 1.6), (0, 0, 0.8), mat("#cbd5e1", 0.3, metal=0.6), parent=r, bevel=0.05)
    box("door", (1.2, 0.05, 0.8), (0, -0.62, 0.7), mat("#ff9a3c", 0.2, emit=p.get("glow", 4)), parent=r, bevel=0.03)
    for x in (-0.5, 0, 0.5):
        cyl("knob", 0.08, 0.06, (x, -0.62, 1.35), mat("#111827", 0.4), r, rot=(math.pi / 2, 0, 0), seg=10)
    if p.get("glow", 4):
        ld = bpy.data.lights.new("ovenlight", "POINT")
        ld.energy = 300
        ld.color = (1.0, 0.55, 0.2)
        lo = link(bpy.data.objects.new("ovenlight", ld))
        lo.parent = r
        lo.location = (0, -1.2, 0.8)


def p_fridge(p, r):
    box("fridge", (1.2, 1.0, 2.6), (0, 0, 1.3), mat(p.get("color", "#f8fafc"), 0.3), parent=r, bevel=0.08)
    box("handle", (0.06, 0.06, 0.6), (0.45, -0.52, 1.6), mat("#94a3b8", 0.3, metal=0.8), parent=r, bevel=0.01)


def p_stove(p, r):
    box("stove", (1.4, 1.0, 1.1), (0, 0, 0.55), mat("#e5e7eb", 0.4), parent=r, bevel=0.04)
    for x in (-0.35, 0.35):
        for y in (-0.2, 0.2):
            cyl("burner", 0.16, 0.03, (x, y, 1.12), mat("#111827", 0.4), r, seg=14)


def p_door(p, r):
    box("frame", (1.6, 0.25, 2.8), (0, 0, 1.4), mat("#ffffff", 0.5), parent=r, bevel=0.03)
    box("door", (1.3, 0.2, 2.6), (0, -0.05, 1.3), mat(p.get("color", "#9a3412"), 0.6), parent=r, bevel=0.04)
    sphere("knob", (0.12, 0.12, 0.12), (0.5, -0.2, 1.3), mat("#facc15", 0.2, metal=0.9), r, seg=10)
    if p.get("locked"):
        box("lock", (0.18, 0.08, 0.25), (0.5, -0.2, 1.05), mat("#9ca3af", 0.3, metal=0.9), parent=r, bevel=0.02)


def p_window(p, r):
    box("win", (2.0, 0.1, 1.6), (0, 0, 1.8), mat("#bfe3ff" if not p.get("night") else "#2a3d7a", 0.1, emit=1.0), parent=r, bevel=0.02)
    box("wf", (2.2, 0.15, 0.12), (0, -0.03, 1.8), mat("#ffffff", 0.5), parent=r, bevel=0.02)
    box("wf", (0.12, 0.15, 1.8), (0, -0.03, 1.8), mat("#ffffff", 0.5), parent=r, bevel=0.02)


def p_clock(p, r):
    """Wall clock; "time": "12:00" sets the hands."""
    rad = p.get("size", 0.8)
    cyl("face", rad, 0.12, (0, 0, 0), mat("#fffbeb", 0.4, emit=0.4), r, rot=(math.pi / 2, 0, 0), seg=32)
    bpy.ops.mesh.primitive_torus_add(major_radius=rad, minor_radius=0.07, rotation=(math.pi / 2, 0, 0))
    t = bpy.context.active_object
    t.data.materials.append(mat(p.get("color", "#7c2d12"), 0.4))
    t.parent = r
    hh, mm = (int(x) for x in str(p.get("time", "12:00")).split(":"))
    for k in range(12):
        a = k / 12 * TAU
        box("tick", (0.05, 0.02, 0.12), (rad * 0.82 * math.sin(a), -0.07, rad * 0.82 * math.cos(a)), mat("#111827", 0.4), parent=r, bevel=0, rot=(0, a, 0))
    for ln, ang, wd in ((rad * 0.5, (hh % 12 + mm / 60) / 12 * TAU, 0.07), (rad * 0.75, mm / 60 * TAU, 0.045)):
        hand = empty("hand", (0, -0.09, 0), r)
        hand.rotation_euler = (0, ang, 0)
        box("h", (wd, 0.02, ln), (0, 0, ln / 2), mat("#111827", 0.4), parent=hand, bevel=0)
    r["_z"] = 4.2  # wall height by default


def p_lamp(p, r):
    cyl("base", 0.25, 0.08, (0, 0, 0.04), mat("#334155", 0.4), r)
    cyl("pole", 0.04, 1.6, (0, 0, 0.84), mat("#334155", 0.4), r, seg=8)
    cyl("shade", 0.35, 0.45, (0, 0, 1.75), mat("#fde68a", 0.5, emit=2), r, r2=0.2)


def p_tv(p, r):
    box("tv", (2.2, 0.15, 1.3), (0, 0, 1.6), mat("#111827", 0.3), parent=r, bevel=0.04)
    box("screen", (2.0, 0.02, 1.1), (0, -0.08, 1.6), mat(p.get("color", "#38bdf8"), 0.2, emit=1.5), parent=r, bevel=0)
    box("stand", (1.6, 0.6, 0.8), (0, 0, 0.4), mat("#7c4a1e", 0.6), parent=r, bevel=0.04)


def p_rug(p, r):
    cyl("rug", p.get("size", 1.6), 0.03, (0, 0, 0.015), mat(p.get("color", "#f59e0b"), 0.9), r, seg=32)


def p_plant(p, r):
    cyl("pot", 0.3, 0.45, (0, 0, 0.22), mat("#c2410c", 0.6), r, r2=0.36)
    for k in range(5):
        a = k / 5 * TAU
        sphere("leaf", (0.35, 0.35, 0.5), (0.15 * math.cos(a), 0.15 * math.sin(a), 0.75 + 0.1 * (k % 2)), mat("#22c55e", 0.7), r, seg=10)


def p_crate(p, r):
    box("crate", (1.0, 1.0, 1.0), (0, 0, 0.5), mat(p.get("color", "#b7791f"), 0.8), parent=r, bevel=0.05)
    for z in (0.15, 0.85):
        box("slat", (1.02, 1.02, 0.1), (0, 0, z), mat("#8b5a2b", 0.8), parent=r, bevel=0.02)


def p_barrel(p, r):
    cyl("barrel", 0.5, 1.2, (0, 0, 0.6), mat("#92400e", 0.7), r, seg=20)
    for z in (0.25, 0.95):
        cyl("hoop", 0.52, 0.08, (0, 0, z), mat("#374151", 0.4, metal=0.6), r, seg=20)


def p_bench(p, r):
    c = mat(p.get("color", "#a0652d"), 0.7)
    box("seat", (2.4, 0.7, 0.12), (0, 0, 0.75), c, parent=r, bevel=0.03)
    box("back", (2.4, 0.1, 0.6), (0, 0.32, 1.15), c, parent=r, bevel=0.03)
    for x in (-1.0, 1.0):
        box("leg", (0.12, 0.6, 0.75), (x, 0, 0.37), mat("#374151", 0.4), parent=r, bevel=0.02)


def p_cart(p, r):
    box("cart", (1.8, 1.0, 0.9), (0, 0, 0.95), mat(p.get("color", "#f472b6"), 0.5), parent=r, bevel=0.08)
    box("awning", (2.0, 1.2, 0.1), (0, 0, 2.3), mat("#ffffff", 0.5), parent=r, bevel=0.03)
    for x in (-0.85, 0.85):
        box("post", (0.08, 0.08, 0.9), (x, -0.45, 1.85), mat("#ffffff", 0.5), parent=r, bevel=0.01)
        cyl("wheel", 0.35, 0.12, (x, -0.55, 0.35), mat("#111827", 0.6), r, rot=(0, math.pi / 2, 0))
    for k in range(4):
        c = empty("c", (-0.6 + k * 0.4, 0, 1.42), r)
        p_cookie(p, c)
    if p.get("text"):
        text("ct", p["text"], 0.22, (0, -0.52, 0.95), mat("#ffffff", 0.4), r)


def p_sign(p, r):
    """Post with a board; "text" is shown on it."""
    box("post", (0.12, 0.12, 1.6), (0, 0.05, 0.8), mat("#7c4a1e", 0.7), parent=r, bevel=0.02)
    box("board", (1.8, 0.1, 0.9), (0, 0, 1.9), mat(p.get("color", "#fef3c7"), 0.6), parent=r, bevel=0.04)
    text("st", p.get("text", "HELLO"), p.get("size", 0.26), (0, -0.07, 1.9), mat(p.get("text_color", "#7c2d12"), 0.4), r)


def p_wall_sign(p, r):
    box("board", (p.get("w", 3.4), 0.12, 0.9), (0, 0, 0), mat(p.get("color", "#7c2d12"), 0.5), parent=r, bevel=0.05)
    text("ws", p.get("text", "SHOP"), p.get("size", 0.45), (0, -0.08, 0), mat(p.get("text_color", "#fde68a"), 0.3, emit=1.5), r)
    r["_z"] = 5.0


def p_arrow(p, r):
    c = mat(p.get("color", "#facc15"), 0.4, emit=0.5)
    box("shaft", (1.0, 0.1, 0.25), (0, 0, 1.6), c, parent=r, bevel=0.03)
    cyl("head", 0.35, 0.1, (0.6, 0, 1.6), c, r, seg=3, rot=(math.pi / 2, 0, 0))
    box("post", (0.1, 0.1, 1.5), (-0.4, 0.05, 0.75), mat("#7c4a1e", 0.7), parent=r, bevel=0.02)


def p_banner(p, r):
    box("banner", (p.get("w", 5.0), 0.05, 1.0), (0, 0, 0), mat(p.get("color", "#2563eb"), 0.6), parent=r, bevel=0.02)
    text("bt", p.get("text", "WELCOME"), 0.45, (0, -0.05, 0), mat("#ffffff", 0.4, emit=0.5), r)
    r["_z"] = 4.5


def p_poster(p, r):
    box("poster", (1.2, 0.04, 1.6), (0, 0, 0), mat(p.get("color", "#fde68a"), 0.6), parent=r, bevel=0.01)
    if p.get("text"):
        text("pt", p["text"], 0.18, (0, -0.04, 0), mat("#111827", 0.5), r)
    r["_z"] = 3.0


def p_note(p, r):
    box("card", (0.5, 0.03, 0.35), (0, 0, 0), mat(p.get("color", "#fde68a"), 0.6), parent=r, bevel=0.01)
    text("nt", p.get("text", "THANK\nYOU!"), 0.08, (0, -0.02, 0), mat("#be185d", 0.5), r)


def p_mailbox(p, r):
    box("post", (0.12, 0.12, 1.1), (0, 0, 0.55), mat("#7c4a1e", 0.7), parent=r, bevel=0.02)
    box("box", (0.45, 0.8, 0.45), (0, 0, 1.3), mat(p.get("color", "#2563eb"), 0.4), parent=r, bevel=0.15)
    box("flag", (0.04, 0.2, 0.35), (0.25, 0.2, 1.45), mat("#dc2626", 0.4), parent=r, bevel=0.01)


def p_fence(p, r):
    n = p.get("count", 6)
    for k in range(n):
        box("picket", (0.18, 0.08, 1.0), (k * 0.4 - n * 0.2, 0, 0.5), mat(p.get("color", "#ffffff"), 0.6), parent=r, bevel=0.03)
    box("rail", (n * 0.4, 0.06, 0.12), (-0.2, 0.05, 0.65), mat(p.get("color", "#ffffff"), 0.6), parent=r, bevel=0.01)


def p_doorstep(p, r):
    box("step", (1.6, 0.8, 0.25), (0, 0, 0.12), mat("#d6d3d1", 0.8), parent=r, bevel=0.03)
    if p.get("plate", True):
        e = empty("pl", (0, -0.05, 0.25), r)
        e.scale = (0.7, 0.7, 0.7)
        p_plate(dict(p, count=3), e)


# tools / objects
def p_broom(p, r):
    cyl("stick", 0.04, 1.8, (0, 0, 1.1), mat("#a16207", 0.6), r, seg=8)
    cyl("bristle", 0.25, 0.4, (0, 0, 0.2), mat("#eab308", 0.9), r, seg=10, r2=0.1)


def p_magnifier(p, r):
    bpy.ops.mesh.primitive_torus_add(major_radius=0.2, minor_radius=0.03, rotation=(math.pi / 2, 0, 0))
    t = bpy.context.active_object
    t.data.materials.append(mat("#a16207", 0.4, metal=0.5))
    t.parent = r
    t.location = (0, 0, 0.55)
    cyl("lens", 0.19, 0.01, (0, 0, 0.55), mat("#bae6fd", 0.05, emit=0.6), r, rot=(math.pi / 2, 0, 0), seg=20)
    cyl("handle", 0.035, 0.35, (0, 0, 0.18), mat("#3f2a14", 0.6), r, seg=8)


def p_ladder(p, r):
    c = mat(p.get("color", "#d97706"), 0.6)
    for x in (-0.35, 0.35):
        box("rail", (0.08, 0.08, 3.0), (x, 0, 1.5), c, parent=r, bevel=0.01)
    for k in range(7):
        box("rung", (0.7, 0.06, 0.06), (0, 0, 0.3 + k * 0.4), c, parent=r, bevel=0.01)


def p_bucket(p, r):
    cyl("bucket", 0.3, 0.45, (0, 0, 0.23), mat(p.get("color", "#3b82f6"), 0.4), r, r2=0.36)


def p_shovel(p, r):
    cyl("stick", 0.035, 1.3, (0, 0, 0.95), mat("#a16207", 0.6), r, seg=8)
    box("blade", (0.35, 0.05, 0.45), (0, 0, 0.22), mat("#9ca3af", 0.3, metal=0.8), parent=r, bevel=0.02)


def p_laptop(p, r):
    box("base", (0.8, 0.55, 0.04), (0, 0, 0.02), mat("#9ca3af", 0.3, metal=0.6), parent=r, bevel=0.01)
    s = box("lid", (0.8, 0.04, 0.55), (0, 0.27, 0.3), mat("#9ca3af", 0.3, metal=0.6), parent=r, bevel=0.01, rot=(-0.25, 0, 0))
    box("scr", (0.72, 0.01, 0.47), (0, -0.025, 0), mat(p.get("color", "#60a5fa"), 0.2, emit=1.5), parent=s, bevel=0)


def p_book(p, r):
    box("book", (0.6, 0.45, 0.1), (0, 0, 0.05), mat(p.get("color", "#7c3aed"), 0.6), parent=r, bevel=0.02)
    box("pages", (0.56, 0.42, 0.07), (0.02, 0, 0.05), mat("#fffbeb", 0.8), parent=r, bevel=0.005)


def p_magic_book(p, r):
    p_book(dict(p, color="#4c1d95"), r)
    for k in range(6):
        sphere("spark", (0.06, 0.06, 0.06), (0.25 * math.cos(k), 0.2 * math.sin(k), 0.25 + 0.1 * k), mat("#fde047", 0.2, emit=15), r, seg=6)


def p_umbrella(p, r):
    cyl("pole", 0.03, 1.6, (0, 0, 0.8), mat("#374151", 0.4), r, seg=8)
    sphere("canopy", (1.6, 1.6, 0.7), (0, 0, 1.6), mat(p.get("color", "#ef4444"), 0.5), r, seg=12)


def p_camera(p, r):
    box("cam", (0.5, 0.3, 0.35), (0, 0, 0.2), mat("#111827", 0.4), parent=r, bevel=0.04)
    cyl("lens", 0.12, 0.15, (0, -0.2, 0.2), mat("#374151", 0.3), r, rot=(math.pi / 2, 0, 0))


def p_map(p, r):
    box("map", (0.9, 0.6, 0.01), (0, 0, 0.01), mat("#fde68a", 0.8), parent=r, bevel=0)
    curve_line("route", [(-0.35, -0.2, 0.02), (0, 0.15, 0.02), (0.35, -0.1, 0.02)], 0.015, mat("#dc2626", 0.5), r, (0, 0, 0))


def p_key(p, r):
    bpy.ops.mesh.primitive_torus_add(major_radius=0.12, minor_radius=0.035, rotation=(math.pi / 2, 0, 0))
    t = bpy.context.active_object
    t.data.materials.append(mat("#facc15", 0.2, metal=0.9))
    t.parent = r
    t.location = (0, 0, 0.5)
    box("shaft", (0.05, 0.05, 0.35), (0, 0, 0.22), mat("#facc15", 0.2, metal=0.9), parent=r, bevel=0.01)


def p_hammer(p, r):
    cyl("handle", 0.04, 0.6, (0, 0, 0.3), mat("#a16207", 0.6), r, seg=8)
    box("head", (0.35, 0.14, 0.14), (0, 0, 0.62), mat("#6b7280", 0.3, metal=0.8), parent=r, bevel=0.02)


def p_telescope(p, r):
    cyl("tube", 0.12, 1.2, (0, 0, 1.4), mat("#1e3a8a", 0.4), r, rot=(0.9, 0, 0), r2=0.08)
    for a in (0, 2.1, 4.2):
        cyl("leg", 0.03, 1.3, (0.3 * math.cos(a), 0.3 * math.sin(a), 0.6), mat("#374151", 0.4), r, seg=6,
            rot=(0.25 * math.sin(a), -0.25 * math.cos(a), 0))


def p_balloons(p, r):
    cols = ["#ef4444", "#facc15", "#3b82f6", "#22c55e", "#ec4899"]
    for k in range(p.get("count", 5)):
        x, y, z = 0.35 * math.cos(k * 1.3), 0.25 * math.sin(k * 1.3), 2.6 + 0.3 * (k % 3)
        sphere("balloon", (0.5, 0.5, 0.6), (x, y, z), mat(cols[k % 5], 0.25), r, seg=12)
        curve_line("string", [(0, 0, 0.9), (x * 0.5, y * 0.5, 1.6), (x, y, z - 0.3)], 0.008, mat("#ffffff", 0.5), r, (0, 0, 0))


def p_gift(p, r):
    box("gift", (0.8, 0.8, 0.7), (0, 0, 0.35), mat(p.get("color", "#a855f7"), 0.5), parent=r, bevel=0.04)
    box("rib", (0.82, 0.15, 0.72), (0, 0, 0.35), mat("#facc15", 0.4), parent=r, bevel=0.01)
    box("rib", (0.15, 0.82, 0.72), (0, 0, 0.35), mat("#facc15", 0.4), parent=r, bevel=0.01)


def p_trophy(p, r):
    gold = mat("#f5b301", 0.3, emit=0.6, metal=0.5)
    cyl("base", 0.3, 0.2, (0, 0, 0.1), mat("#3f2a14", 0.5), r)
    cyl("stem", 0.07, 0.4, (0, 0, 0.4), gold, r)
    cyl("cup", 0.2, 0.5, (0, 0, 0.85), gold, r, r2=0.4)


# vehicles
def p_car(p, r):
    c = mat(p.get("color", "#ef4444"), 0.35)
    box("body", (3.6, 1.8, 0.9), (0, 0, 0.75), c, parent=r, bevel=0.2)
    box("cab", (2.0, 1.6, 0.8), (-0.2, 0, 1.5), c, parent=r, bevel=0.2)
    box("glass", (2.05, 1.5, 0.55), (-0.2, 0, 1.55), mat("#bae6fd", 0.1, emit=0.3), parent=r, bevel=0.1)
    for x in (-1.2, 1.2):
        for y in (-0.9, 0.9):
            cyl("wheel", 0.42, 0.3, (x, y, 0.42), mat("#111111", 0.6), r, rot=(math.pi / 2, 0, 0), seg=18)


def p_bike(p, r):
    for x in (-0.6, 0.6):
        bpy.ops.mesh.primitive_torus_add(major_radius=0.45, minor_radius=0.05, rotation=(math.pi / 2, 0, math.pi / 2))
        t = bpy.context.active_object
        t.data.materials.append(mat("#111111", 0.5))
        t.parent = r
        t.location = (0, x, 0.45)
    box("frame", (0.06, 1.2, 0.08), (0, 0, 0.8), mat(p.get("color", "#2563eb"), 0.4), parent=r, bevel=0.01)
    box("seat", (0.2, 0.35, 0.08), (0, 0.3, 1.1), mat("#111111", 0.5), parent=r, bevel=0.02)


def p_rocket(p, r):
    cyl("body", 0.7, 3.5, (0, 0, 2.3), mat("#f8fafc", 0.3), r, seg=20)
    cyl("nose", 0.7, 1.2, (0, 0, 4.65), mat(p.get("color", "#ef4444"), 0.3), r, seg=20, r2=0.0)
    for a in (0, 2.1, 4.2):
        box("fin", (0.12, 0.9, 1.0), (0.7 * math.cos(a), 0.7 * math.sin(a), 0.9), mat(p.get("color", "#ef4444"), 0.3), parent=r, bevel=0.03, rot=(0, 0, a + math.pi / 2))
    cyl("window", 0.25, 0.1, (0, -0.68, 3.2), mat("#7dd3fc", 0.1, emit=1.5), r, rot=(math.pi / 2, 0, 0))
    if p.get("flame", True):
        cyl("flame", 0.5, 1.2, (0, 0, 0.1), mat("#ff8a00", 0.2, emit=15), r, r2=0.05, rot=(math.pi, 0, 0))


def p_boat(p, r):
    box("hull", (1.4, 3.2, 0.7), (0, 0, 0.35), mat(p.get("color", "#b45309"), 0.6), parent=r, bevel=0.25)
    cyl("mast", 0.06, 2.6, (0, 0.2, 1.9), mat("#7c4a1e", 0.6), r, seg=8)
    box("sail", (0.05, 1.4, 1.8), (0, -0.4, 2.0), mat("#ffffff", 0.7), parent=r, bevel=0.01)


def p_plane(p, r):
    c = mat(p.get("color", "#f8fafc"), 0.3)
    cyl("body", 0.45, 4.0, (0, 0, 1.5), c, r, rot=(math.pi / 2, 0, 0), seg=16)
    box("wing", (5.0, 1.0, 0.12), (0, 0, 1.4), c, parent=r, bevel=0.04)
    box("tail", (0.12, 0.8, 1.0), (0, 1.8, 2.1), mat(p.get("color2", "#ef4444"), 0.4), parent=r, bevel=0.03)


def p_ufo(p, r):
    sphere("disc", (3.0, 3.0, 0.6), (0, 0, 3.0), mat("#9ca3af", 0.2, metal=0.8), r, seg=24)
    sphere("dome", (1.2, 1.2, 0.9), (0, 0, 3.4), mat("#86efac", 0.1, emit=1.5), r, seg=16)
    for k in range(8):
        a = k / 8 * TAU
        sphere("light", (0.18, 0.18, 0.12), (1.3 * math.cos(a), 1.3 * math.sin(a), 2.8), mat("#fde047", 0.2, emit=10), r, seg=8)


def p_skateboard(p, r):
    box("deck", (0.35, 1.2, 0.05), (0, 0, 0.18), mat(p.get("color", "#f97316"), 0.5), parent=r, bevel=0.02)
    for y in (-0.4, 0.4):
        for x in (-0.15, 0.15):
            cyl("w", 0.06, 0.05, (x, y, 0.07), mat("#facc15", 0.4), r, rot=(0, math.pi / 2, 0), seg=10)


# animals (static; the dog is also a full character)
def p_cat(p, r):
    c = mat(p.get("color", "#f59e0b"), 0.8)
    box("body", (0.45, 0.8, 0.45), (0, 0, 0.4), c, parent=r, bevel=0.12)
    box("head", (0.45, 0.4, 0.4), (0, -0.5, 0.65), c, parent=r, bevel=0.12)
    for x in (-0.14, 0.14):
        cyl("ear", 0.08, 0.16, (x, -0.5, 0.92), c, r, seg=4, r2=0.0)
        sphere("eye", (0.06, 0.03, 0.08), (x * 0.8, -0.71, 0.7), mat("#111111", 0.4), r, seg=8)
    box("tail", (0.08, 0.08, 0.6), (0, 0.45, 0.7), c, parent=r, bevel=0.03, rot=(-0.5, 0, 0))
    for x in (-0.14, 0.14):
        for y in (-0.25, 0.25):
            box("leg", (0.12, 0.12, 0.2), (x, y, 0.1), c, parent=r, bevel=0.03)


def p_bird(p, r):
    box("body", (0.3, 0.45, 0.28), (0, 0, 0.2), mat(p.get("color", "#38bdf8"), 0.6), parent=r, bevel=0.08)
    cyl("beak", 0.05, 0.12, (0, -0.28, 0.25), mat("#f59e0b", 0.5), r, seg=4, r2=0.0, rot=(math.pi / 2, 0, 0))


def p_fish(p, r):
    sphere("fish", (0.6, 0.25, 0.35), (0, 0, 0.5), mat(p.get("color", "#fb923c"), 0.4), r, seg=12)
    cyl("tail", 0.18, 0.3, (0.35, 0, 0.5), mat(p.get("color", "#fb923c"), 0.4), r, seg=3, r2=0.0, rot=(0, -math.pi / 2, 0))


def p_bunny(p, r):
    c = mat(p.get("color", "#f5f5f4"), 0.8)
    sphere("body", (0.5, 0.6, 0.5), (0, 0, 0.3), c, r, seg=12)
    sphere("head", (0.38, 0.38, 0.36), (0, -0.3, 0.6), c, r, seg=12)
    for x in (-0.08, 0.08):
        box("ear", (0.08, 0.05, 0.35), (x, -0.3, 0.92), c, parent=r, bevel=0.03)


def p_owl(p, r):
    sphere("owl", (0.5, 0.45, 0.65), (0, 0, 0.35), mat("#92400e", 0.7), r, seg=12)
    for x in (-0.1, 0.1):
        sphere("eye", (0.14, 0.05, 0.14), (x, -0.21, 0.5), mat("#fde047", 0.3, emit=1), r, seg=10)


def p_duck(p, r):
    sphere("body", (0.5, 0.65, 0.4), (0, 0, 0.25), mat("#facc15", 0.5), r, seg=12)
    sphere("head", (0.3, 0.3, 0.3), (0, -0.25, 0.55), mat("#facc15", 0.5), r, seg=12)
    box("beak", (0.14, 0.15, 0.05), (0, -0.42, 0.52), mat("#f97316", 0.5), parent=r, bevel=0.02)


# magical / fantasy
def p_wand(p, r):
    cyl("wand", 0.025, 0.6, (0, 0, 0.3), mat("#1f2937", 0.4), r, seg=8)
    sphere("tip", (0.1, 0.1, 0.1), (0, 0, 0.62), mat("#fde047", 0.2, emit=12), r, seg=8)


def p_crystal(p, r):
    cyl("crystal", 0.35, 1.1, (0, 0, 0.75), mat(p.get("color", "#a78bfa"), 0.1, emit=3), r, seg=6, r2=0.0)
    cyl("crystal2", 0.35, 0.4, (0, 0, 0.0 + 0.2), mat(p.get("color", "#a78bfa"), 0.1, emit=3), r, seg=6, r2=0.35)


def p_chest(p, r):
    box("chest", (1.2, 0.8, 0.7), (0, 0, 0.35), mat("#92400e", 0.6), parent=r, bevel=0.05)
    lid = empty("lid", (0, 0.4, 0.7), r)
    lid.rotation_euler = (-0.9 if p.get("open", True) else 0, 0, 0)
    box("lidm", (1.2, 0.8, 0.3), (0, -0.4, 0.15), mat("#92400e", 0.6), parent=lid, bevel=0.08)
    if p.get("open", True):
        for k in range(8):
            sphere("coin", (0.18, 0.18, 0.05), (-0.4 + k * 0.11, (k % 3 - 1) * 0.15, 0.75), mat("#facc15", 0.2, emit=1.5, metal=0.8), r, seg=10)


def p_potion(p, r):
    sphere("flask", (0.4, 0.4, 0.4), (0, 0, 0.2), mat(p.get("color", "#22c55e"), 0.1, emit=2.5), r, seg=12)
    cyl("neck", 0.07, 0.2, (0, 0, 0.45), mat("#e0f2fe", 0.1), r, seg=8)
    cyl("cork", 0.08, 0.08, (0, 0, 0.58), mat("#a16207", 0.7), r, seg=8)


def p_star(p, r):
    c = mat(p.get("color", "#fde047"), 0.2, emit=6)
    for k in range(5):
        a = k / 5 * TAU
        cyl("pt", 0.18, 0.55, (0.25 * math.sin(a), 0, 0.25 * math.cos(a)), c, r, seg=4, r2=0.0, rot=(0, a, 0))
    sphere("core", (0.3, 0.12, 0.3), (0, 0, 0), c, r, seg=8)
    r["_z"] = p.get("z", 3.0)


def p_crown(p, r):
    cyl("crown", 0.36, 0.25, (0, 0, 0.12), mat("#facc15", 0.25, metal=0.9), r, seg=8)


def p_portal(p, r):
    bpy.ops.mesh.primitive_torus_add(major_radius=1.3, minor_radius=0.15, rotation=(math.pi / 2, 0, 0))
    t = bpy.context.active_object
    t.data.materials.append(mat(p.get("color", "#a855f7"), 0.2, emit=8))
    t.parent = r
    t.location = (0, 0, 1.5)
    cyl("swirl", 1.2, 0.05, (0, 0, 1.5), mat("#c4b5fd", 0.2, emit=3), r, rot=(math.pi / 2, 0, 0), seg=32)


def p_gem(p, r):
    cyl("gem", 0.3, 0.3, (0, 0, 0.35), mat(p.get("color", "#22d3ee"), 0.05, emit=3), r, seg=8, r2=0.18)
    cyl("gem2", 0.3, 0.3, (0, 0, 0.05 + 0.0), mat(p.get("color", "#22d3ee"), 0.05, emit=3), r, seg=8, r2=0.0, rot=(math.pi, 0, 0))


def p_ghost(p, r):
    sphere("ghost", (0.9, 0.8, 1.4), (0, 0, 1.4), mat("#f8fafc", 0.4, emit=0.8), r, seg=16)
    for x in (-0.15, 0.15):
        sphere("eye", (0.12, 0.05, 0.18), (x, -0.38, 1.6), mat("#111111", 0.4), r, seg=8)
    sphere("mouth", (0.15, 0.05, 0.12), (0, -0.39, 1.35), mat("#111111", 0.4), r, seg=8)


def p_robot(p, r):
    c = mat(p.get("color", "#94a3b8"), 0.3, metal=0.7)
    box("body", (1.0, 0.7, 1.1), (0, 0, 1.2), c, parent=r, bevel=0.08)
    box("head", (0.8, 0.6, 0.6), (0, 0, 2.1), c, parent=r, bevel=0.1)
    for x in (-0.2, 0.2):
        sphere("eye", (0.15, 0.05, 0.15), (x, -0.31, 2.15), mat("#38bdf8", 0.2, emit=6), r, seg=8)
    cyl("ant", 0.03, 0.4, (0, 0, 2.6), c, r, seg=6)
    sphere("bulb", (0.12, 0.12, 0.12), (0, 0, 2.82), mat("#ef4444", 0.2, emit=6), r, seg=8)
    for x in (-0.3, 0.3):
        box("leg", (0.25, 0.3, 0.7), (x, 0, 0.35), c, parent=r, bevel=0.05)
    for x in (-0.65, 0.65):
        box("arm", (0.2, 0.25, 0.8), (x, 0, 1.2), c, parent=r, bevel=0.05)


def p_sparkles(p, r):
    rng = random.Random(8)
    for k in range(p.get("count", 14)):
        sphere("spark", (0.08,) * 3, (rng.uniform(-1.2, 1.2), rng.uniform(-0.5, 0.5), rng.uniform(0.5, 2.8)),
               mat(rng.choice(["#fde047", "#f0abfc", "#93c5fd"]), 0.2, emit=15), r, seg=6)


def p_rainbow(p, r):
    cols = ["#ef4444", "#f97316", "#facc15", "#22c55e", "#3b82f6", "#8b5cf6"]
    for k, c in enumerate(cols):
        bpy.ops.mesh.primitive_torus_add(major_radius=6 - k * 0.35, minor_radius=0.17, major_segments=48, rotation=(math.pi / 2, 0, 0))
        t = bpy.context.active_object
        t.data.materials.append(mat(c, 0.3, emit=1.2))
        t.parent = r
    r["_y"] = 18


# nature
def p_tree(p, r):
    if p.get("tilt"):  # fallen tree: build at the origin so place() can tip it over
        h = 2.8
        box("trunk", (0.5, 0.5, h), (0, 0, h / 2), mat("#6b4423", 0.9), parent=r, bevel=0.05)
        box("leaf", (2.4, 2.4, 2.0), (0, 0, h + 0.7), mat("#37b24d", 0.85), parent=r, bevel=0.2)
        box("leaf2", (1.5, 1.5, 1.2), (0.1, 0, h + 2.0), mat("#2f9e44", 0.85), parent=r, bevel=0.15)
        return
    at = p.get("at", [0, 0])
    tree(at[0], at[1], random.Random(p.get("seed", 1)), p.get("scale", 1.0))
    p["_placed"] = True


def p_pine(p, r):
    cyl("trunk", 0.2, 1.0, (0, 0, 0.5), mat("#6b4423", 0.9), r, seg=8)
    for k in range(3):
        cyl("cone", 1.3 - k * 0.3, 1.4, (0, 0, 1.4 + k * 0.8), mat("#166534" if not p.get("snow") else "#e8f4ff", 0.8), r, seg=10, r2=0.0)


def p_palm(p, r):
    for k in range(6):
        cyl("seg", 0.22, 0.75, (0.1 * k, 0, 0.37 + k * 0.7), mat("#a16207", 0.8), r, seg=8, rot=(0, 0.08, 0))
    for k in range(6):
        a = k / 6 * TAU
        box("frond", (0.4, 2.2, 0.06), (0.6 + 0.9 * math.cos(a), 0.9 * math.sin(a), 4.2), mat("#16a34a", 0.7), parent=r, bevel=0.02,
            rot=(0.35, 0, a + math.pi / 2))


def p_rock(p, r):
    sphere("rock", (1.2, 1.0, 0.7), (0, 0, 0.3), mat(p.get("color", "#9ca3af"), 0.9), r, seg=8)


def p_flowers(p, r):
    rng = random.Random(p.get("seed", 2))
    for k in range(p.get("count", 8)):
        x, y = rng.uniform(-1, 1), rng.uniform(-0.6, 0.6)
        cyl("stem", 0.02, 0.4, (x, y, 0.2), mat("#16a34a", 0.6), r, seg=6)
        sphere("bloom", (0.18, 0.18, 0.12), (x, y, 0.42), mat(rng.choice(["#f472b6", "#facc15", "#ffffff", "#a78bfa", "#ef4444"]), 0.5), r, seg=8)


def p_bush(p, r):
    box("bush", (1.2, 1.2, 0.9), (0, 0, 0.4), mat(p.get("color", "#2f7d32"), 0.9), parent=r, bevel=0.3)


def p_cactus(p, r):
    c = mat("#4d7c0f", 0.7)
    cyl("cactus", 0.3, 2.0, (0, 0, 1.0), c, r, seg=10)
    cyl("arm", 0.18, 0.8, (0.45, 0, 1.3), c, r, seg=8)
    cyl("arm2", 0.18, 0.6, (-0.45, 0, 1.0), c, r, seg=8)


def p_snowman(p, r):
    w = mat("#f8fafc", 0.7)
    sphere("s1", (1.2, 1.2, 1.1), (0, 0, 0.55), w, r)
    sphere("s2", (0.85, 0.85, 0.8), (0, 0, 1.4), w, r)
    sphere("s3", (0.6, 0.6, 0.6), (0, 0, 2.05), w, r)
    cyl("nose", 0.06, 0.3, (0, -0.4, 2.05), mat("#f97316", 0.5), r, seg=8, r2=0.0, rot=(math.pi / 2, 0, 0))
    for x in (-0.12, 0.12):
        sphere("eye", (0.07,) * 3, (x, -0.27, 2.15), mat("#111111", 0.4), r, seg=6)
    cyl("hat", 0.3, 0.45, (0, 0, 2.55), mat("#111111", 0.4), r)


def p_campfire(p, r):
    for k in range(4):
        box("flame", (0.3, 0.3, 0.5 + 0.2 * k), (0.12 * math.cos(k * 1.6), 0.12 * math.sin(k * 1.6), 0.35),
            mat("#ff8a00" if k % 2 else "#ffd23f", 0.2, emit=15), parent=r, rot=(0, 0, k), bevel=0.05)
    for k in range(6):
        a = k / 6 * TAU
        box("log", (0.9, 0.2, 0.2), (0.3 * math.cos(a), 0.3 * math.sin(a), 0.12), mat("#5b3a1e", 0.9), parent=r, rot=(0, 0, a), bevel=0.04)
    ld = bpy.data.lights.new("fire", "POINT")
    ld.energy = 1500
    ld.color = lin("#ff9a3c")
    lo = link(bpy.data.objects.new("fire", ld))
    lo.parent = r
    lo.location = (0, 0, 1.0)


def p_cloud(p, r):
    c = mat("#ffffff", 0.9, emit=0.3)
    for k, (x, z, s) in enumerate([(-0.9, 0, 1.2), (0, 0.3, 1.6), (0.9, 0, 1.2), (0.4, -0.2, 1.0), (-0.4, -0.2, 1.0)]):
        sphere("puff", (s, s * 0.8, s * 0.8), (x, 0, z), c, r, seg=12)
    r["_z"] = p.get("z", 0.4)


def p_sun(p, r):
    sphere("sun", (3, 3, 3), (0, 0, 0), mat("#fde047", 0.2, emit=8), r, seg=20)
    r["_y"], r["_z"] = 30, 16


def p_moon(p, r):
    sphere("moon", (2.5, 2.5, 2.5), (0, 0, 0), mat("#fef9c3", 0.6, emit=4), r, seg=20)
    r["_y"], r["_z"] = 30, 15


def p_planet(p, r):
    sphere("planet", (4, 4, 4), (0, 0, 0), mat(p.get("color", "#f97316"), 0.6, emit=0.5), r, seg=24)
    bpy.ops.mesh.primitive_torus_add(major_radius=3.4, minor_radius=0.25, rotation=(1.2, 0.3, 0))
    t = bpy.context.active_object
    t.data.materials.append(mat("#fde68a", 0.5, emit=0.5))
    t.parent = r
    r["_y"], r["_z"] = 25, 9


def p_snowfall(p, r):
    rng = random.Random(6)
    for k in range(120):
        sphere("flake", (0.08,) * 3, (rng.uniform(-8, 8), rng.uniform(-4, 10), rng.uniform(0.2, 8)), mat("#ffffff", 0.5, emit=1), r, seg=6)


def p_pond(p, r):
    cyl("pond", p.get("size", 2.2), 0.04, (0, 0, 0.02), mat("#38bdf8", 0.05, emit=0.4), r, seg=32)


def p_swing(p, r):
    c = mat("#dc2626", 0.5)
    for x in (-1.2, 1.2):
        box("post", (0.15, 0.15, 3.0), (x, 0, 1.5), c, parent=r, bevel=0.02)
    box("bar", (2.6, 0.15, 0.15), (0, 0, 3.0), c, parent=r, bevel=0.02)
    for x in (-0.5, 0.5):
        cyl("rope", 0.02, 2.2, (x, 0, 1.9), mat("#a16207", 0.6), r, seg=6)
    box("seat", (1.2, 0.4, 0.08), (0, 0, 0.8), mat("#facc15", 0.5), parent=r, bevel=0.02)


def p_lamp_post(p, r):
    cyl("pole", 0.08, 3.5, (0, 0, 1.75), mat("#1f2937", 0.4), r, seg=8)
    sphere("bulb", (0.45, 0.45, 0.45), (0, 0, 3.6), mat("#fff3c4", 0.2, emit=6), r, seg=12)


def p_house(p, r):
    at = p.get("at", [0, 6])
    house(at[0], at[1], random.Random(p.get("seed", 3)), math.radians(p.get("rot", 0)))
    p["_placed"] = True


PROPS = {k[2:]: v for k, v in list(globals().items()) if k.startswith("p_") and callable(v)}
PROPS.update({"cookies_plate": p_plate, "tray_cookies": p_tray, "mixing_bowl": p_bowl, "magnifying_glass": p_magnifier,
              "treasure_chest": p_chest, "thank_you_note": p_note, "cookie_cart": p_cart, "flowers": p_flowers,
              "street_lamp": p_lamp_post, "bookcase": p_bookshelf})


def build_prop(p):
    """Build one prop from a spec dict {"type", "at", "z", "rot", "scale", ...}. Returns root or None."""
    fn = PROPS.get(p["type"])
    if not fn:
        return None
    r = R(p["type"])
    fn(p, r)
    if not p.get("_placed"):
        place(r, p)
        if "z" not in p and "_z" in r:
            r.location.z = r["_z"]
        if "at" not in p and "_y" in r:
            r.location.y = r["_y"]
    return done(r)


# ------------------------------------------------------------------ sets

def s_bakery(sc, rng, info):
    night = info["night"]
    room("#f6d9b0", "#ffc9a3", floor2="#fbe8cf")
    wall_window(-4.5, 3.2, night=night)
    wall_window(4.5, 3.2, night=night)
    for x in (-5.5, 5.5):
        e = R("shelf")
        p_shelf({"items": "bread"}, e)
        e.location = (x, 3.9, 0)
        done(e)
    e = R("sign")
    p_wall_sign({"text": sc.get("shop_name", "BAKERY")}, e)
    e.location = (0, 4.3, 5.4)
    done(e)
    if sc.get("furnish", True):
        e = R("case"); p_display_case({"empty": sc.get("empty_case", False), "w": 3.0}, e); e.location = (-2.2, 2.6, 0); done(e)
        e = R("oven"); p_oven({"glow": 4 if sc.get("oven_on") else 0}, e); e.location = (2.8, 3.6, 0); done(e)
        e = R("flour"); p_flour_bag({}, e); e.location = (5.6, 2.2, 0); done(e)


def s_kitchen(sc, rng, info):
    room("#ffffff", "#fde68a", floor2="#7dd3fc")
    wall_window(-1, 3.3, night=info["night"])
    for x, fn in ((-4.5, p_fridge), (2.0, p_stove), (4.0, p_counter), (-2.8, p_counter)):
        e = R("k"); fn({"w": 2.0}, e); e.location = (x, 3.8, 0); done(e)
    e = R("table"); p_table({}, e); e.location = (0, 0.8, 0); done(e)


def s_classroom(sc, rng, info):
    room("#d6a26b", "#93c5fd")
    box("board", (6, 0.1, 2.4), (0, 4.35, 3.0), mat("#14532d", 0.8), bevel=0.04)
    box("bframe", (6.3, 0.12, 0.15), (0, 4.33, 1.75), mat("#a16207", 0.6), bevel=0.02)
    if sc.get("board_text"):
        text("chalk", sc["board_text"], 0.4, (0, 4.28, 3.0), mat("#f8fafc", 0.6, emit=0.4))
    for i in (-1, 1):
        for j in range(2):
            e = R("desk"); p_desk({}, e); e.location = (i * 3.2, 1.2 - j * 2.4, 0); e.scale = (0.7, 0.7, 0.7); done(e)
    e = R("clock"); p_clock({"time": sc.get("clock", "9:00"), "size": 0.5}, e); e.location = (4.5, 4.3, 4.6); done(e)


def s_living_room(sc, rng, info):
    room("#c08457", "#f9a8d4")
    wall_window(-3.5, 3.4, night=info["night"])
    for fn, loc, p in ((p_sofa, (2.5, 3.2, 0), {}), (p_tv, (-3.5, 3.9, 0), {}), (p_rug, (0, 0.8, 0), {"size": 2.2}),
                       (p_lamp, (5.0, 3.6, 0), {}), (p_plant, (-6.0, 3.6, 0), {})):
        e = R("lr"); fn(p, e); e.location = loc; done(e)


def s_lab(sc, rng, info):
    room("#e2e8f0", "#a5f3fc", floor2="#94a3b8")
    for x in (-3.5, 3.5):
        e = R("bench"); p_counter({"w": 3.0, "color": "#475569"}, e); e.location = (x, 3.6, 0); done(e)
        for k, c in enumerate(("#22c55e", "#a855f7", "#f97316")):
            e = R("pot"); p_potion({"color": c}, e); e.location = (x - 0.8 + k * 0.8, 3.6, 1.17); done(e)
    for x in (-1.2, 1.2):
        box("screen", (1.8, 0.1, 1.1), (x, 4.35, 3.4), mat("#0ea5e9", 0.2, emit=2), bevel=0.03)


def s_library(sc, rng, info):
    room("#a16207", "#fcd34d")
    for k, x in enumerate((-6, -3.5, 3.5, 6)):
        e = R("bs"); p_bookshelf({"seed": k}, e); e.location = (x, 3.9, 0); done(e)
    e = R("table"); p_table({}, e); e.location = (0, 1.5, 0); done(e)
    e = R("lamp"); p_lamp({}, e); e.location = (0.6, 1.5, 1.05); e.scale = (0.4, 0.4, 0.4); done(e)


def s_hospital(sc, rng, info):
    room("#e2e8f0", "#99f6e4", floor2="#f1f5f9")
    e = R("bed"); p_bed({"color": "#93c5fd"}, e); e.location = (2.5, 2.4, 0); done(e)
    box("monitor", (1.0, 0.2, 0.8), (4.5, 3.9, 2.4), mat("#111827", 0.3), bevel=0.04)
    curve_line("ecg", [(4.1, 3.78, 2.4), (4.4, 3.78, 2.4), (4.5, 3.78, 2.7), (4.6, 3.78, 2.2), (4.9, 3.78, 2.4)], 0.02, mat("#22c55e", 0.2, emit=8), None, (0, 0, 0))
    box("curtain", (0.1, 4, 3.0), (-1.0, 2.5, 1.6), mat("#a5f3fc", 0.8), bevel=0.02)
    box("cross", (0.8, 0.1, 0.25), (-4, 4.35, 4), mat("#ef4444", 0.4), bevel=0.02)
    box("cross", (0.25, 0.1, 0.8), (-4, 4.35, 4), mat("#ef4444", 0.4), bevel=0.02)


def s_castle(sc, rng, info):
    room("#6b7280", "#9ca3af", floor2="#78716c", h=9)
    box("carpet", (2.2, 14, 0.04), (0, -1, 0.02), mat("#b91c1c", 0.8), bevel=0)
    for x in (-5, 5):
        cyl("pillar", 0.6, 9, (x, 2.5, 4.5), mat("#d6d3d1", 0.7), seg=12)
        box("torch", (0.2, 0.2, 0.5), (x * 1.25, 4.2, 3.3), mat("#ffb347", 0.2, emit=12), bevel=0.02)
        ld = bpy.data.lights.new("torch", "POINT"); ld.energy = 500; ld.color = lin("#ffb347")
        lo = link(bpy.data.objects.new("torch", ld)); lo.location = (x * 1.25, 3.6, 3.6)
        box("flag", (1.4, 0.08, 3.0), (x * 0.6, 4.35, 5.5), mat("#1d4ed8", 0.6), bevel=0.02)
    box("throne", (1.6, 1.2, 1.0), (0, 3.6, 0.5), mat("#facc15", 0.3, metal=0.6), bevel=0.06)
    box("throneb", (1.6, 0.3, 2.6), (0, 4.1, 1.8), mat("#b91c1c", 0.6), bevel=0.06)


def s_spaceship(sc, rng, info):
    room("#334155", "#1e293b", floor2="#475569")
    box("viewport", (7, 0.1, 3), (0, 4.38, 3.6), mat("#0b1026", 0.1, emit=0.5), bevel=0.05)
    r2 = random.Random(5)
    for k in range(40):
        sphere("star", (0.05,) * 3, (r2.uniform(-3.3, 3.3), 4.3, r2.uniform(2.2, 5.0)), mat("#ffffff", 0.2, emit=12), seg=6)
    for x in (-4, 4):
        e = R("console"); p_counter({"w": 2.4, "color": "#475569"}, e); e.location = (x, 3.3, 0); done(e)
        for k in range(4):
            box("btn", (0.2, 0.2, 0.05), (x - 0.6 + k * 0.4, 3.0, 1.2), mat(["#ef4444", "#22c55e", "#facc15", "#38bdf8"][k], 0.2, emit=6), bevel=0.01)
    for x in (-6.5, 6.5):
        box("panel", (0.1, 5, 0.3), (x * 1.0, 1.5, 5.5), mat("#38bdf8", 0.2, emit=4), bevel=0.02)
    info["sky"] = ("#0b1026", "#020617", 1.0)


def s_park(sc, rng, info):
    ground("#6bbf59")
    box("path", (2.4, 40, 0.04), (0, 8, 0.02), mat("#d6c4a8", 0.9), bevel=0)
    for x in (-3.4, 3.4):
        e = R("bench"); p_bench({}, e); e.location = (x, 3, 0); e.rotation_euler.z = math.radians(90 if x < 0 else -90); done(e)
    for k in range(12):
        x, y = rng.uniform(-14, 14), rng.uniform(4, 22)
        if abs(x) > 3:
            tree(x, y, rng, rng.uniform(0.9, 1.2))
    e = R("pond"); p_pond({}, e); e.location = (-6, 7, 0); done(e)
    e = R("swing"); p_swing({}, e); e.location = (6, 8, 0); done(e)
    for x in (-2, 2):
        e = R("lp"); p_lamp_post({}, e); e.location = (x, 10, 0); done(e)


def s_beach(sc, rng, info):
    box("sand", (80, 30, 0.2), (0, -5, -0.1), mat("#f5deb3", 0.95), bevel=0)
    box("sea", (80, 40, 0.1), (0, 30, -0.05), mat("#38bdf8", 0.1, emit=0.3), bevel=0)
    box("foam", (80, 0.6, 0.05), (0, 10.1, 0.01), mat("#ffffff", 0.6), bevel=0)
    for x, y in ((-5, 4), (6, 6), (-9, 8)):
        e = R("palm"); p_palm({}, e); e.location = (x, y, 0); done(e)
    e = R("umb"); p_umbrella({"color": "#ef4444"}, e); e.location = (3.5, 2.5, 0); done(e)


def s_desert(sc, rng, info):
    ground("#e9c46a")
    for k in range(8):
        sphere("dune", (rng.uniform(8, 14), rng.uniform(5, 8), rng.uniform(1.5, 3)), (rng.uniform(-20, 20), rng.uniform(12, 30), 0), mat("#e0b45a", 0.95), seg=16)
    for x, y in ((-4, 5), (5, 7), (-8, 10), (9, 4)):
        e = R("cactus"); p_cactus({}, e); e.location = (x, y, 0); done(e)
    for x, y in ((3, 3), (-6, 2)):
        e = R("rock"); p_rock({"color": "#b08968"}, e); e.location = (x, y, 0); done(e)
    info["sky"] = ("#ffe0a3", "#6ec1ff", 1.1)


def s_snow(sc, rng, info):
    ground("#f1f5f9")
    for k in range(16):
        x, y = rng.uniform(-16, 16), rng.uniform(4, 24)
        if abs(x) > 3:
            e = R("pine"); p_pine({"snow": k % 3 == 0}, e); e.location = (x, y, 0); e.scale = (1.3,) * 3; done(e)
    e = R("snowman"); p_snowman({}, e); e.location = (-3.5, 3, 0); done(e)
    if sc.get("snowing", True):
        e = R("snow"); p_snowfall({}, e); done(e)
    info["sky"] = ("#e0f2fe", "#93c5fd", 1.1)


def s_rooftop(sc, rng, info):
    night = info["night"]
    box("roof", (30, 20, 0.3), (0, 0, -0.15), mat("#6b7280", 0.9), bevel=0)
    box("ledge", (30, 0.5, 0.8), (0, 9.8, 0.4), mat("#9ca3af", 0.8), bevel=0.03)
    for x in (-5, 4):
        box("chimney", (1.0, 1.0, 1.8), (x, 6, 0.9), mat("#b91c1c", 0.8), bevel=0.04)
    box("ac", (1.6, 1.2, 1.0), (6, 3, 0.5), mat("#d1d5db", 0.5), bevel=0.05)
    for k in range(-8, 9):
        h = rng.uniform(6, 16)
        b = box("bldg", (3.2, 3, h), (k * 3.6, 22 + rng.uniform(0, 6), h / 2 - 4), mat(rng.choice(["#94a3b8", "#64748b", "#a5b4fc", "#c4b5fd"]), 0.7), bevel=0.05)
        for wz in range(int(h / 1.6)):
            box("w", (2.4, 0.05, 0.5), (0, -1.53, -h / 2 + 1 + wz * 1.6), mat("#fde68a" if (night and rng.random() < 0.6) else "#cbd5e1", 0.2, emit=3 if night else 0.2), parent=b, bevel=0)


def s_sky(sc, rng, info):
    e = R("cloud"); p_cloud({}, e); e.location = (0, 0, -0.9); e.scale = (2.6, 2.0, 1.0); done(e)
    for k in range(14):
        e = R("cloud"); p_cloud({}, e)
        e.location = (rng.uniform(-18, 18), rng.uniform(6, 30), rng.uniform(-6, 8))
        s = rng.uniform(1.5, 3.5)
        e.scale = (s, s, s * 0.7)
        done(e)
    info["sky"] = ("#bfe3ff", "#3b9cff", 1.2)
    info["no_ground"] = True


def s_space(sc, rng, info):
    box("moon", (60, 60, 0.3), (0, 10, -0.15), mat("#9ca3af", 0.95), bevel=0)
    for k in range(10):
        x, y = rng.uniform(-14, 14), rng.uniform(2, 24)
        cyl("crater", rng.uniform(0.6, 1.6), 0.05, (x, y, 0.01), mat("#6b7280", 0.95), seg=20)
    r2 = random.Random(11)
    for k in range(90):
        a = r2.uniform(-1.3, 1.3)
        sphere("star", (0.18,) * 3, (40 * math.sin(a), 40 * math.cos(a) + 5, r2.uniform(2, 30)), mat("#ffffff", 0.2, emit=20), seg=6)
    e = R("planet"); p_planet({"color": "#60a5fa"}, e); e.location = (-10, 30, 12); done(e)
    info["sky"] = ("#1e1b4b", "#020617", 1.0)


def s_street(sc, rng, info):
    """Houses facing the camera, doorsteps and lamp posts."""
    ground("#7ccf62")
    box("road", (60, 5, 0.05), (0, -1.5, 0.02), mat("#3f3f46", 0.8), bevel=0)
    box("walk", (60, 2.6, 0.12), (0, 2.2, 0.06), mat("#d6d3d1", 0.8), bevel=0.02)
    for k in range(-4, 5):
        house(k * 6.2, 6.5, rng)
    for k in range(-4, 5, 2):
        e = R("lp"); p_lamp_post({}, e); e.location = (k * 6.2 + 3.1, 1.2, 0); done(e)


SETS = {k[2:]: v for k, v in list(globals().items()) if k.startswith("s_") and callable(v)}
SETS.update({"shop": s_bakery, "living": s_living_room, "castle_hall": s_castle, "lab": s_lab, "laboratory": s_lab,
             "clouds": s_sky, "moon": s_space, "neighborhood": s_street})
INDOOR = {"bakery", "shop", "kitchen", "classroom", "living_room", "living", "lab", "laboratory", "library", "hospital",
          "castle", "castle_hall", "spaceship"}


# ------------------------------------------------------------------ costumes

def costume(r, p, name):
    """Hats and accessories on a built avatar rig."""
    top = 0.45 + 0.4
    hat = p.get("hat")
    hc = p.get("hat_color")
    if hat == "chef_hat":
        cyl(name + "_chef", 0.42, 0.25, (0, 0, top + 0.08), mat("#ffffff", 0.7), r.neck, seg=16)
        sphere(name + "_puff", (1.05, 1.0, 0.75), (0, 0, top + 0.45), mat("#ffffff", 0.7), r.neck, seg=16)
    elif hat == "detective_cap":
        c = mat(hc or "#8b5a2b", 0.7)
        sphere(name + "_dcap", (0.98, 0.96, 0.5), (0, 0, top + 0.02), c, r.neck, seg=16)
        box(name + "_dbrim", (0.6, 0.4, 0.05), (0, -0.5, top - 0.05), c, parent=r.neck, bevel=0.02)
    elif hat == "beanie":
        sphere(name + "_bea", (0.98, 0.96, 0.6), (0, 0, top + 0.02), mat(hc or "#2563eb", 0.8), r.neck, seg=16)
        sphere(name + "_pom", (0.22,) * 3, (0, 0, top + 0.33), mat("#ffffff", 0.8), r.neck, seg=8)
    elif hat == "tophat":
        cyl(name + "_brim", 0.6, 0.05, (0, 0, top + 0.02), mat(hc or "#111111", 0.4), r.neck, seg=20)
        cyl(name + "_top", 0.4, 0.6, (0, 0, top + 0.33), mat(hc or "#111111", 0.4), r.neck, seg=20)
    elif hat == "wizard_hat":
        cyl(name + "_wbrim", 0.65, 0.05, (0, 0, top + 0.02), mat(hc or "#4c1d95", 0.6), r.neck, seg=20)
        cyl(name + "_wcone", 0.45, 1.0, (0, 0, top + 0.5), mat(hc or "#4c1d95", 0.6), r.neck, seg=20, r2=0.0)
    elif hat == "party_hat":
        cyl(name + "_ph", 0.3, 0.6, (0, 0, top + 0.3), mat(hc or "#ec4899", 0.4), r.neck, seg=16, r2=0.0)
    elif hat == "cowboy_hat":
        cyl(name + "_cbrim", 0.75, 0.05, (0, 0, top + 0.03), mat(hc or "#a16207", 0.7), r.neck, seg=20)
        cyl(name + "_ctop", 0.4, 0.35, (0, 0, top + 0.2), mat(hc or "#a16207", 0.7), r.neck, seg=20)
    elif hat == "space_helmet":
        sphere(name + "_sh", (1.35, 1.35, 1.35), (0, 0, 0.45), mat("#bae6fd", 0.05, alpha=0.3), r.neck, seg=20)
    if p.get("sunglasses"):
        for x in (0.17, -0.17):
            box(name + "_sg", (0.22, 0.03, 0.14), (x, -0.04, 0.04), mat("#111111", 0.2), parent=r.face, bevel=0.03)
        box(name + "_sgb", (0.14, 0.03, 0.03), (0, -0.04, 0.08), mat("#111111", 0.2), parent=r.face, bevel=0.005)
    if p.get("cape"):
        cp = box(name + "_cape", (1.1, 0.06, 1.7), (0, 0.32, 0.25), mat(p["cape"], 0.6), parent=r.chest, bevel=0.03)
        cp.rotation_euler = (0.12, 0, 0)
    if p.get("apron"):
        box(name + "_apron", (0.8, 0.03, 1.2), (0, -0.28, 0.25), mat(p["apron"], 0.8), parent=r.chest, bevel=0.03)
        for k in range(4):  # flour dust
            sphere(name + "_dust", (0.1, 0.02, 0.08), (-0.25 + k * 0.17, -0.3, 0.2 + 0.15 * (k % 2)), mat("#ffffff", 0.9), r.chest, seg=6)
    if p.get("coat"):
        box(name + "_coat", (1.06, 0.58, 1.3), (0, 0, 0.35), mat(p["coat"], 0.75), parent=r.chest, bevel=0.06)
        for side, x in ((0, 0.75), (1, -0.75)):
            box(name + "_sl", (0.5, 0.52, 0.72), (0, 0, -0.27), mat(p["coat"], 0.75), parent=r.arms[side], bevel=0.04)
    if p.get("scarf"):
        box(name + "_scarf", (0.9, 0.6, 0.18), (0, 0, 1.0), mat(p["scarf"], 0.8), parent=r.chest, bevel=0.06)
    if p.get("bowtie"):
        for s in (1, -1):
            cyl(name + "_bt", 0.08, 0.14, (s * 0.07, -0.28, 0.93), mat(p["bowtie"], 0.5), r.chest, seg=4, r2=0.0, rot=(0, s * math.pi / 2, 0))
    if p.get("afro_puff"):
        sphere(name + "_afro", (0.55, 0.5, 0.5), (0, 0.15, top + 0.25), mat(p.get("hair_color", "#111111"), 0.9), r.neck, seg=14)
