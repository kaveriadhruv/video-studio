"""Runs INSIDE Blender (headless):  blender -b --factory-startup -P build.py -- spec.json out_dir

Builds blocky avatar characters, a stylized set, lights and an animated camera for each shot in the
spec, then renders every shot to out_dir/bNN.mp4 (1080x1920, 30 fps). No external assets needed.
"""
import json
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import library as LIB  # noqa: E402  (sets, props, costumes; gets this module's helpers injected in main())

SPEC = {}
SET = {"on": False, "grp": 0, "objs": [], "sticky": False, "keep": False}  # scenery objects (for keeping the camera's view clear)
CAMPATH = []
FACE_CAMERA = []  # objects that always turn toward the camera (sound-wave rings)
MATS = {}
FPS = 30


# ---------------------------------------------------------------- helpers

def lin(c):
    """'#rrggbb' or (r,g,b) 0..1 sRGB -> linear tuple."""
    if isinstance(c, str):
        c = c.lstrip("#")
        c = tuple(int(c[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def mat(color, rough=0.6, emit=0.0, metal=0.0, alpha=1.0):
    key = (str(color), rough, emit, metal, alpha)
    if key in MATS:
        return MATS[key]
    m = bpy.data.materials.new("m%d" % len(MATS))
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    col = lin(color)
    b.inputs["Base Color"].default_value = (*col, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*col, 1)
        b.inputs["Emission Strength"].default_value = emit
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
    m.diffuse_color = (*col, 1)
    MATS[key] = m
    return m


def link(ob):
    bpy.context.scene.collection.objects.link(ob)
    if SET["on"] and not SET["keep"]:
        if not SET["sticky"]:
            SET["grp"] += 1
        ob["grp"] = SET["grp"]
        SET["objs"].append(ob)
    return ob


def new_group(on=True):
    SET["grp"] += 1
    SET["sticky"] = on


def clear_camera_view(pad=0.45):
    """Hide scenery the camera passes through or that blocks its view of the subject (whole tree/house groups)."""
    bpy.context.view_layer.update()
    boxes = []
    for ob in SET["objs"]:
        if ob.type not in ("MESH", "FONT", "CURVE") or ob.name.startswith(("ground", "path", "road", "floor", "tile", "walk", "dash")):
            continue
        pts = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
        lo = [min(p[i] for p in pts) for i in range(3)]
        hi = [max(p[i] for p in pts) for i in range(3)]
        boxes.append((ob, lo, hi))
    hide = set()
    for cam, tgt in CAMPATH[::2]:
        for ob, lo, hi in boxes:
            if ob["grp"] in hide:
                continue
            inside = all(lo[i] - pad <= cam[i] <= hi[i] + pad for i in range(3))
            # big blurry blobs right in front of the lens also go (anything within 1.6 m of the camera)
            near = hi[2] > 0.6 and sum((max(lo[i] - cam[i], 0, cam[i] - hi[i])) ** 2 for i in range(3)) ** 0.5 < 1.6  # floors stay
            inside = inside or near
            if inside or _seg_hits_box(cam, tgt, lo, hi):
                hide.add(ob["grp"])
    for ob in SET["objs"]:
        if ob.get("grp") in hide and ob["grp"] > 0:
            ob.hide_render = True
    return len(hide)


def _seg_hits_box(a, b, lo, hi):
    t0, t1 = 0.0, 0.8  # stop short of the subject itself
    for i in range(3):
        d = b[i] - a[i]
        if abs(d) < 1e-9:
            if a[i] < lo[i] or a[i] > hi[i]:
                return False
            continue
        u, v = (lo[i] - a[i]) / d, (hi[i] - a[i]) / d
        if u > v:
            u, v = v, u
        t0, t1 = max(t0, u), min(t1, v)
        if t0 > t1:
            return False
    return True


def empty(name, loc=(0, 0, 0), parent=None):
    ob = link(bpy.data.objects.new(name, None))
    ob.empty_display_size = 0.2
    ob.parent = parent
    ob.location = loc
    return ob


def finish_mesh(name, bm, m, loc, parent, rot=None, smooth=True):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        me.shade_smooth()
        try:
            me.set_sharp_from_angle(angle=math.radians(35))
        except Exception:
            pass
    me.materials.append(m)
    ob = link(bpy.data.objects.new(name, me))
    ob.parent = parent
    ob.location = loc
    if rot:
        ob.rotation_euler = rot
    return ob


def box(name, size, loc, m, bevel=0.035, parent=None, rot=None):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= size[0]; v.co.y *= size[1]; v.co.z *= size[2]
    if bevel:
        bevel = min(bevel, min(size) * 0.45)
        bmesh.ops.bevel(bm, geom=bm.edges[:] + bm.verts[:], offset=bevel, segments=3, profile=0.5,
                        affect="EDGES", clamp_overlap=True)
    return finish_mesh(name, bm, m, loc, parent, rot)


def sphere(name, size, loc, m, parent=None, rot=None, seg=16):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=max(6, seg // 2 + 2), radius=0.5)
    for v in bm.verts:
        v.co.x *= size[0]; v.co.y *= size[1]; v.co.z *= size[2]
    return _smooth_all(finish_mesh(name, bm, m, loc, parent, rot, smooth=False))


def _smooth_all(ob):
    ob.data.shade_smooth()
    return ob


def cyl(name, r, h, loc, m, parent=None, rot=None, seg=16, r2=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r,
                          radius2=r if r2 is None else r2, depth=h)
    return finish_mesh(name, bm, m, loc, parent, rot)


def text(name, body, size, loc, m, parent=None, rot=(math.pi / 2, 0, 0), extrude=0.02):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body
    cu.size = size
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    cu.extrude = extrude
    cu.materials.append(m)
    ob = link(bpy.data.objects.new(name, cu))
    ob.parent = parent
    ob.location = loc
    ob.rotation_euler = rot
    return ob


def curve_line(name, pts, depth, m, parent, loc):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = depth
    cu.bevel_resolution = 3
    sp = cu.splines.new("NURBS")
    sp.points.add(len(pts) - 1)
    for p, c in zip(sp.points, pts):
        p.co = (*c, 1)
    sp.order_u = min(3, len(pts))
    sp.use_endpoint_u = True
    cu.materials.append(m)
    ob = link(bpy.data.objects.new(name, cu))
    ob.parent = parent
    ob.location = loc
    return ob


def ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def key(ob, path, value, f):
    setattr(ob, path, value)
    ob.keyframe_insert(path, frame=f)


def face_yaw(face, at=(0, 0)):
    if face is None or face == "camera":
        return 0.0
    if isinstance(face, str):
        return math.radians({"left": -90, "right": 90, "back": 180, "front": 0,
                             "left_front": -40, "right_front": 40, "left_back": -140, "right_back": 140}.get(face, 0))
    if isinstance(face, (list, tuple)):  # face a point
        dx, dy = face[0] - at[0], face[1] - at[1]
        return math.atan2(dx, -dy)
    return math.radians(face)


# ---------------------------------------------------------------- characters

L_LEG, T_TORSO = 0.95, 1.0


class Rig:
    pass


def make_avatar(name, p, rng):
    s = p.get("scale", 1.0)
    skin = mat(p.get("skin", "#f5c542"), 0.5)
    shirt = mat(p.get("shirt", "#3b82f6"), 0.7)
    pants = mat(p.get("pants", "#1f2937"), 0.7)
    shoes = mat(p.get("shoes", "#f8fafc"), 0.5)
    hairm = mat(p.get("hair_color", "#4a2c17"), 0.75)
    dark = mat("#111111", 0.4)
    r = Rig()
    r.kind = "avatar"
    r.root = empty(name)
    r.root.scale = (s, s, s)
    r.hips = empty(name + "_hips", (0, 0, L_LEG), r.root)
    r.legs = []
    for side, x in (("L", 0.25), ("R", -0.25)):
        piv = empty(name + "_leg" + side, (x, 0, 0), r.hips)
        box(name + "_legm" + side, (0.47, 0.5, L_LEG - 0.1), (0, 0, -(L_LEG - 0.1) / 2), pants, parent=piv)
        box(name + "_shoe" + side, (0.5, 0.62, 0.18), (0, -0.05, -L_LEG + 0.09), shoes, parent=piv)
        r.legs.append(piv)
    r.chest = empty(name + "_chest", (0, 0, 0), r.hips)
    box(name + "_torso", (1.0, 0.52, T_TORSO), (0, 0, T_TORSO / 2), shirt, parent=r.chest)
    if p.get("skirt"):
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=4, radius1=0.82, radius2=0.66, depth=0.5)
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=__import__("mathutils").Matrix.Rotation(math.pi / 4, 3, "Z"))
        for v in bm.verts:
            v.co.y *= 0.62
        finish_mesh(name + "_skirt", bm, mat(p["skirt"], 0.7), (0, 0, -0.08), r.chest)
    if p.get("hood"):
        box(name + "_hood", (0.86, 0.3, 0.34), (0, 0.24, T_TORSO + 0.0), mat(p.get("shirt"), 0.75), parent=r.chest)
        box(name + "_pocket", (0.6, 0.04, 0.26), (0, -0.27, 0.28), mat(p.get("shirt"), 0.8), parent=r.chest)
        for x in (-0.12, 0.12):
            box(name + "_str", (0.04, 0.03, 0.3), (x, -0.275, T_TORSO - 0.22), shoes, parent=r.chest, bevel=0.01)
    if p.get("cardigan"):
        box(name + "_inner", (0.34, 0.04, T_TORSO * 0.92), (0, -0.25, T_TORSO * 0.5), mat(p.get("inner", "#f1f5f9"), 0.7), parent=r.chest)
        for x in (-0.03,):
            for k in range(3):
                sphere(name + "_btn", (0.05, 0.03, 0.05), (0.2, -0.27, 0.25 + k * 0.25), dark, r.chest, seg=8)
    if p.get("vest"):
        vm = mat(p["vest"], 0.6)
        box(name + "_vest", (1.04, 0.56, 0.7), (0, 0, T_TORSO - 0.38), vm, parent=r.chest)
        box(name + "_stripe", (1.06, 0.58, 0.07), (0, 0, T_TORSO - 0.5), mat("#e5e7eb", 0.2, emit=0.6), parent=r.chest, bevel=0.01)
    if p.get("backpack"):
        box(name + "_pack", (0.8, 0.36, 0.8), (0, 0.42, 0.55), mat(p["backpack"], 0.8), parent=r.chest, bevel=0.08)
    r.arms = []
    sleeve = mat(p.get("sleeve", p.get("shirt", "#3b82f6")), 0.7)
    for side, x in (("L", 0.75), ("R", -0.75)):
        piv = empty(name + "_arm" + side, (x, 0, T_TORSO - 0.13), r.chest)
        box(name + "_armm" + side, (0.46, 0.48, 0.7), (0, 0, -0.26), sleeve, parent=piv)
        box(name + "_hand" + side, (0.44, 0.46, 0.26), (0, 0, -0.74), skin, parent=piv)
        r.arms.append(piv)
    r.neck = empty(name + "_neck", (0, 0, T_TORSO), r.chest)
    box(name + "_head", (0.84, 0.8, 0.8), (0, 0, 0.45), skin, bevel=0.17, parent=r.neck)
    # face
    r.face = empty(name + "_face", (0, -0.405, 0.45), r.neck)
    r.eyes = []
    for x in (0.17, -0.17):
        e = sphere(name + "_eye", (0.11, 0.04, 0.16), (x, 0, 0.04), dark, r.face, seg=12)
        sphere(name + "_eyehl", (0.04, 0.02, 0.05), (0.025, -0.02, 0.04), mat("#ffffff", 0.2, emit=0.5), e, seg=8)
        r.eyes.append(e)
    r.brows = []
    for x in (0.17, -0.17):
        r.brows.append(box(name + "_brow", (0.17, 0.03, 0.04), (x, -0.005, 0.18), hairm if p.get("hair") != "none" else dark,
                           parent=r.face, bevel=0.012))
    mood = p.get("_mood", "happy")
    shape = {"happy": [(-0.13, 0, 0.035), (0, 0, -0.04), (0.13, 0, 0.035)],
             "proud": [(-0.15, 0, 0.045), (0, 0, -0.05), (0.15, 0, 0.045)],
             "sad": [(-0.11, 0, -0.04), (0, 0, 0.02), (0.11, 0, -0.04)],
             "scared": [(-0.08, 0, -0.01), (0, 0, 0.02), (0.08, 0, -0.01)],
             "determined": [(-0.1, 0, 0.0), (0, 0, -0.012), (0.1, 0, 0.0)],
             "surprised": [(-0.06, 0, 0.0), (0, 0, -0.01), (0.06, 0, 0.0)],
             "angry": [(-0.11, 0, -0.03), (0, 0, 0.015), (0.11, 0, -0.03)],
             "sleepy": [(-0.08, 0, 0.01), (0, 0, -0.015), (0.08, 0, 0.01)],
             "blush": [(-0.1, 0, 0.025), (0, 0, -0.03), (0.1, 0, 0.025)],
             "laughing": [(-0.15, 0, 0.05), (0, 0, -0.05), (0.15, 0, 0.05)],
             "confused": [(-0.1, 0, -0.01), (0, 0, 0.01), (0.1, 0, 0.02)]}.get(mood)
    shape = shape or [(-0.13, 0, 0.035), (0, 0, -0.04), (0.13, 0, 0.035)]
    curve_line(name + "_smile", shape, 0.022, dark, r.face, (0, -0.01, -0.17))
    r.mouth = sphere(name + "_mouth", (0.2, 0.04, 0.16), (0, -0.015, -0.19), mat("#5b0f16", 0.5), r.face, seg=12)
    r.mouth.scale = (1, 1, 0.001)
    # hair
    hs = p.get("hair", "short")
    head_top = 0.45 + 0.4
    if hs != "none":
        box(name + "_hcap", (0.9, 0.86, 0.22), (0, 0.01, head_top), hairm, bevel=0.09, parent=r.neck)
        box(name + "_hback", (0.9, 0.24, 0.62), (0, 0.33, 0.62), hairm, bevel=0.08, parent=r.neck)
        box(name + "_fringe", (0.86, 0.12, 0.14), (0, -0.39, 0.8), hairm, bevel=0.05, parent=r.neck)
        for x in (-0.43, 0.43):
            box(name + "_hside", (0.07, 0.6, 0.36), (x, 0.08, 0.68), hairm, bevel=0.03, parent=r.neck)
    curly = p.get("curly")
    if hs == "ponytail":
        if curly:
            for k, (y, z, sz) in enumerate([(0.55, 0.85, 0.42), (0.68, 0.55, 0.38), (0.72, 0.25, 0.32), (0.66, 0.0, 0.26)]):
                sphere(name + "_pt%d" % k, (sz * 1.1, sz, sz), (0, y, z), hairm, r.neck, seg=12)
        else:
            box(name + "_pt", (0.26, 0.26, 0.8), (0, 0.55, 0.45), hairm, bevel=0.1, parent=r.neck, rot=(0.35, 0, 0))
        sphere(name + "_tie", (0.2, 0.12, 0.2), (0, 0.46, 0.9), mat(p.get("accent", "#facc15"), 0.4), r.neck, seg=10)
    elif hs == "long":
        box(name + "_long", (0.94, 0.3, 1.05), (0, 0.32, 0.4), hairm, bevel=0.1, parent=r.neck)
        for x in (-0.44, 0.44):
            box(name + "_lside", (0.1, 0.5, 0.75), (x, 0.06, 0.48), hairm, bevel=0.04, parent=r.neck)
    elif hs == "bun":
        sphere(name + "_bun", (0.4, 0.4, 0.36), (0, 0.18, head_top + 0.2), hairm, r.neck, seg=12)
    elif hs == "spiky":
        for k, (x, y) in enumerate([(-0.25, -0.1), (0, -0.15), (0.25, -0.1), (-0.15, 0.2), (0.15, 0.2)]):
            cyl(name + "_spk%d" % k, 0.14, 0.32, (x, y, head_top + 0.17), hairm, r.neck, seg=4, r2=0.0)
    elif hs == "grey_bald":
        pass
    if curly and hs != "ponytail":
        for k in range(7):
            a = k / 7 * math.tau
            sphere(name + "_cu%d" % k, (0.24, 0.24, 0.2), (0.36 * math.cos(a), 0.36 * math.sin(a) + 0.03, head_top + 0.05), hairm, r.neck, seg=10)
    if p.get("glasses"):
        gm = mat(p.get("glasses_color", "#1f2937"), 0.3, metal=0.5)
        for x in (0.17, -0.17):
            bpy.ops.mesh.primitive_torus_add(major_radius=0.12, minor_radius=0.018, major_segments=20, minor_segments=6,
                                             location=(0, 0, 0), rotation=(math.pi / 2, 0, 0))
            g = bpy.context.active_object
            g.data.materials.append(gm)
            g.parent = r.face
            g.location = (x, -0.04, 0.04)
        box(name + "_bridge", (0.12, 0.02, 0.025), (0, -0.04, 0.06), gm, parent=r.face, bevel=0.005)
    if p.get("beard"):
        box(name + "_beard", (0.7, 0.1, 0.3), (0, -0.4, 0.2), hairm, bevel=0.08, parent=r.neck)
    hat = p.get("hat")
    if hat == "cap":
        hm = mat(p.get("hat_color", "#dc2626"), 0.6)
        box(name + "_cap", (0.92, 0.88, 0.3), (0, 0.0, head_top + 0.04), hm, bevel=0.1, parent=r.neck)
        box(name + "_brim", (0.8, 0.45, 0.06), (0, -0.55, head_top - 0.06), hm, bevel=0.03, parent=r.neck)
    elif hat == "helmet":
        hm = mat(p.get("hat_color", "#f97316"), 0.35)
        sphere(name + "_helm", (1.0, 0.98, 0.7), (0, 0, head_top - 0.05), hm, r.neck, seg=16)
        box(name + "_lamp", (0.18, 0.06, 0.12), (0, -0.48, head_top + 0.05), mat("#fff7c2", 0.2, emit=8), parent=r.neck, bevel=0.02)
    elif hat == "crown":
        cyl(name + "_crown", 0.36, 0.25, (0, 0, head_top + 0.12), mat("#facc15", 0.25, metal=0.9), r.neck, seg=8)
    if mood == "blush":
        for x in (0.27, -0.27):
            sphere(name + "_cheek", (0.17, 0.03, 0.1), (x, -0.012, -0.1), mat("#fb7185", 0.5, emit=0.4), r.face, seg=10)
    LIB.costume(r, p, name)
    r.mood = mood
    r.height = (L_LEG + T_TORSO + 0.85) * s
    return r


def make_bubble(r, txt):
    """Thought/speech bubble above the head ("?", "Zzz", "!" or a short line); always faces the camera."""
    root = empty("bubble", (0.55, 0, 1.2), r.neck)
    long_ = len(txt) > 4
    lines = txt.split("\n")
    if long_ and len(lines) == 1:  # wrap into two lines
        words = txt.split()
        half = max(1, len(words) // 2)
        lines = [" ".join(words[:half]), " ".join(words[half:])] if len(words) > 1 else [txt]
    wd = max(0.75, 0.115 * max(len(l) for l in lines) + 0.25) if long_ else 0.75
    ht = 0.75 if not long_ else 0.32 * len(lines) + 0.35
    if long_:
        box("bub", (wd, ht, 0.08), (0, 0, 0), mat("#ffffff", 0.5, emit=0.6), parent=root, bevel=0.12, rot=(0, 0, 0))
        cyl("tail", 0.14, 0.4, (-wd * 0.3, -ht / 2 - 0.15, 0), mat("#ffffff", 0.5, emit=0.6), root, seg=3, r2=0.0, rot=(math.pi / 2, 0, 0))
        root.location = (0.0, 0, 2.0)
    else:
        sphere("bub", (0.75, 0.75, 0.12), (0, 0, 0), mat("#ffffff", 0.5, emit=0.6), root, rot=(math.pi / 2, 0, 0), seg=16)
        for k, (x, z, sz) in enumerate(((-0.3, -0.45, 0.16), (-0.42, -0.62, 0.1))):
            sphere("bubt", (sz, sz, 0.06), (x, z, 0), mat("#ffffff", 0.5, emit=0.6), root, seg=8)
    text("bubtxt", "\n".join(lines), 0.42 if len(txt) < 3 else (0.28 if not long_ else 0.22), (0, 0.0, 0.06),
         mat("#7c3aed" if txt != "!" else "#dc2626", 0.4), root, rot=(0, 0, 0), extrude=0.02)
    root["bx"], root["bz"] = root.location.x, root.location.z
    FACE_CAMERA.append(root)
    r.bubbles = getattr(r, "bubbles", []) + [root]
    return root


def make_tears(r, N):
    for k, x in enumerate((0.17, -0.17)):
        tr = sphere("tear", (0.07, 0.04, 0.1), (x, -0.03, -0.08), mat("#60a5fa", 0.1, emit=1.5), r.face, seg=8)
        for f in range(1, N + 1, 2):
            tt = ((f - 1) / FPS + k * 0.35) % 0.7
            key(tr, "location", (x, -0.03, -0.06 - tt * 0.9), f)


def make_dog(name, p, rng):
    fur = mat(p.get("fur", "#c68642"), 0.8)
    fur2 = mat(p.get("fur2", "#7a4a1f"), 0.8)
    dark = mat("#111111", 0.4)
    r = Rig()
    r.kind = "dog"
    r.root = empty(name)
    s = p.get("scale", 0.85)
    r.root.scale = (s, s, s)
    r.hips = empty(name + "_body", (0, 0, 0.55), r.root)
    box(name + "_torso", (0.6, 1.1, 0.55), (0, 0, 0), fur, parent=r.hips, bevel=0.12)
    r.legs = []
    for k, (x, y) in enumerate([(0.2, -0.38), (-0.2, -0.38), (0.2, 0.38), (-0.2, 0.38)]):
        piv = empty(name + "_leg%d" % k, (x, y, -0.15), r.hips)
        box(name + "_legm%d" % k, (0.18, 0.2, 0.42), (0, 0, -0.21), fur, parent=piv, bevel=0.05)
        r.legs.append(piv)
    r.neck = empty(name + "_neck", (0, -0.5, 0.25), r.hips)
    box(name + "_head", (0.56, 0.52, 0.5), (0, -0.12, 0.15), fur, parent=r.neck, bevel=0.14)
    box(name + "_snout", (0.3, 0.26, 0.22), (0, -0.46, 0.06), fur2, parent=r.neck, bevel=0.07)
    sphere(name + "_nose", (0.12, 0.08, 0.09), (0, -0.6, 0.13), dark, r.neck, seg=10)
    r.eyes = []
    for x in (0.14, -0.14):
        r.eyes.append(sphere(name + "_eye", (0.08, 0.04, 0.11), (x, -0.39, 0.25), dark, r.neck, seg=10))
    r.ears = []
    for x in (0.27, -0.27):
        r.ears.append(box(name + "_ear", (0.12, 0.2, 0.32), (x, -0.08, 0.28), fur2, parent=r.neck, bevel=0.05))
    r.tail = empty(name + "_tailp", (0, 0.55, 0.15), r.hips)
    box(name + "_tail", (0.1, 0.1, 0.4), (0, 0, 0.18), fur2, parent=r.tail, bevel=0.04)
    r.tail.rotation_euler = (-0.6, 0, 0)
    r.mouth = None
    r.height = 1.2 * s
    r.mood = p.get("_mood", "happy")
    return r


def make_robot(name, p, rng):
    """Boxy robot on two wheels: glowing eyes, LED smile, antenna, arms, hinged belly door (cookies inside)."""
    metal = mat(p.get("color", "#cbd5e1"), 0.3, metal=0.6)
    dark = mat("#334155", 0.4)
    glow = mat(p.get("eyes", "#38bdf8"), 0.2, emit=8)
    r = Rig()
    r.kind = "robot"
    r.root = empty(name)
    s = p.get("scale", 1.0)
    r.root.scale = (s, s, s)
    r.wheels = []
    for x in (0.42, -0.42):
        w = empty(name + "_wheelp", (x, 0, 0.32), r.root)
        cyl(name + "_wheel", 0.32, 0.2, (0, 0, 0), mat("#1f2937", 0.6), w, rot=(0, math.pi / 2, 0), seg=18)
        cyl(name + "_hub", 0.12, 0.22, (0, 0, 0), mat("#facc15", 0.4), w, rot=(0, math.pi / 2, 0), seg=10)
        r.wheels.append(w)
    r.hips = empty(name + "_body", (0, 0, 0.62), r.root)
    r.chest = empty(name + "_chest", (0, 0, 0), r.hips)
    box(name + "_torso", (1.1, 0.8, 1.15), (0, 0, 0.58), metal, parent=r.chest, bevel=0.1)
    box(name + "_cavity", (0.66, 0.03, 0.54), (0, -0.415, 0.55), mat("#1e3a5f", 0.6, emit=0.3), parent=r.chest, bevel=0.02)
    for k in range(p.get("belly_cookies", 5)):  # cookies stacked in the belly, seen when the door opens
        e = empty("bc", (-0.2 + 0.1 * k, -0.45, 0.38 + 0.1 * (k % 3)), r.chest)
        e.rotation_euler = (math.pi / 2, 0, 0)
        e.scale = (0.45, 0.45, 0.45)
        LIB.p_cookie({}, e)
    r.door = empty(name + "_doorp", (-0.35, -0.5, 0.55), r.chest)  # hinge on the left edge
    box(name + "_door", (0.7, 0.05, 0.58), (0.35, 0, 0), mat("#94a3b8", 0.3, metal=0.6), parent=r.door, bevel=0.03)
    sphere(name + "_knob", (0.07, 0.05, 0.07), (0.58, -0.04, 0), mat("#facc15", 0.3, metal=0.8), r.door, seg=8)
    r.arms = []
    for x in (0.68, -0.68):
        piv = empty(name + "_arm", (x, 0, 0.95), r.chest)
        box(name + "_armm", (0.22, 0.26, 0.7), (0, 0, -0.3), dark, parent=piv, bevel=0.06)
        sphere(name + "_claw", (0.3, 0.3, 0.26), (0, 0, -0.7), metal, piv, seg=10)
        r.arms.append(piv)
    r.neck = empty(name + "_neck", (0, 0, 1.15), r.chest)
    box(name + "_head", (0.9, 0.75, 0.7), (0, 0, 0.4), metal, parent=r.neck, bevel=0.12)
    r.face = empty(name + "_face", (0, -0.38, 0.42), r.neck)
    box(name + "_visor", (0.78, 0.03, 0.44), (0, 0, 0.0), mat("#0f172a", 0.2), parent=r.face, bevel=0.06)
    r.eyes = [sphere(name + "_eye", (0.17, 0.05, 0.17), (x, -0.03, 0.06), glow, r.face, seg=12) for x in (0.18, -0.18)]
    mood = p.get("_mood", "happy")
    shape = [(-0.12, 0, 0.03), (0, 0, -0.03), (0.12, 0, 0.03)] if mood not in ("sad", "scared") else \
        [(-0.1, 0, -0.03), (0, 0, 0.02), (0.1, 0, -0.03)]
    curve_line(name + "_led", shape, 0.018, glow, r.face, (0, -0.035, -0.13))
    r.mouth = None
    cyl(name + "_ant", 0.03, 0.35, (0, 0, 0.92), dark, r.neck, seg=6)
    r.bulb = sphere(name + "_bulb", (0.14, 0.14, 0.14), (0, 0, 1.12), mat("#ef4444", 0.2, emit=8), r.neck, seg=10)
    r.mood = mood
    r.height = 2.4 * s
    return r


def pose_robot(r, action, t, f, info):
    x0, y0 = info["at"]
    mx, my = info["move"]
    prog = t / max(0.1, info["dur"])
    moving = (abs(mx) + abs(my)) > 0.1
    aL, aR = [0.0, -0.1], [0.0, 0.1]
    neck = [0.0, 0.0, 0.1 * math.sin(t * 0.9 + info["phase"])]
    door = 0.0
    bob = 0.02 * math.sin(t * 3)
    if action in ("open_belly", "place_in_belly"):
        door = -1.9 * ease(t / 0.6)
        if action == "place_in_belly":
            aR = [-1.2 + 0.25 * math.sin(t * 4), -0.6]
            neck[0] = 0.25
    elif action == "close_belly":
        door = -1.9 * (1 - ease(t / 0.6))
    elif action in ("spill", "tumble"):
        door = -1.9 * ease(t / 0.3)
        aL, aR = [-0.5, -1.2], [-0.5, 1.2]
    elif action in ("wave", "cheer"):
        aR = [0.0, 2.5 + 0.35 * math.sin(t * 9)]
        if action == "cheer":
            aL = [0.0, -2.5 - 0.35 * math.sin(t * 9)]
    elif action in ("hand", "give", "point", "carry"):
        aR = [-1.45, -0.1]
        if action == "carry":
            aL = [-1.45, 0.1]
    elif action == "nod":
        neck[0] = 0.25 * abs(math.sin(t * 4))
    elif action in ("talk", "explain"):
        aR = [-0.6 + 0.3 * math.sin(t * 3), 0.0]
        neck[1] = 0.08 * math.sin(t * 2.5)
    elif action == "salute":
        aR = [-2.6, -0.8]
    if info.get("door") == "open":
        door = -1.9
    if info.get("hold"):
        aR = [-1.4, -0.25]
    key(r.root, "location", (x0 + mx * prog, y0 + my * prog, info.get("z", 0.0)), f)
    key(r.root, "rotation_euler", (0, 0, info["yaw"]), f)
    key(r.hips, "location", (0, 0, 0.62 + bob), f)
    spin = (math.hypot(mx, my) * prog / 0.32) if moving else 0.0
    for w in r.wheels:
        key(w, "rotation_euler", (-spin, 0, 0), f)
    key(r.arms[0], "rotation_euler", (aL[0], aL[1], 0), f)
    key(r.arms[1], "rotation_euler", (aR[0], aR[1], 0), f)
    key(r.neck, "rotation_euler", tuple(neck), f)
    key(r.door, "rotation_euler", (0, 0, door), f)
    blink = 0.15 if ((t + info["phase"]) % 2.9) < 0.12 else 1.0
    for e in r.eyes:
        key(e, "scale", (1, 1, blink), f)
    key(r.bulb, "scale", (1, 1, 1) if int(t * 2) % 2 else (0.8, 0.8, 0.8), f)
    for bub in getattr(r, "bubbles", []):
        key(bub, "location", (bub["bx"], 0, bub["bz"] + 0.05 * math.sin(t * 3)), f)


# ---------------------------------------------------------------- held props

def attach_prop(r, kind):
    hand = r.arms[1]  # right arm
    if kind == "mic":
        cyl("mic_h", 0.06, 0.32, (0, 0, -0.92), mat("#222222", 0.3), hand)
        sphere("mic_b", (0.2, 0.2, 0.2), (0, 0, -1.1), mat("#9ca3af", 0.3, metal=0.8), hand)
    elif kind == "flashlight":
        cyl("fl", 0.07, 0.32, (0, 0, -0.95), mat("#334155", 0.3, metal=0.6), hand)
        cyl("fl_lens", 0.08, 0.02, (0, 0, -1.12), mat("#fff8d6", 0.1, emit=20), hand)
        ld = bpy.data.lights.new("flash", "SPOT")
        ld.energy = 900
        ld.spot_size = math.radians(30)
        ld.spot_blend = 0.5
        ld.color = (1.0, 0.95, 0.8)
        ld.shadow_soft_size = 0.05
        lo = link(bpy.data.objects.new("flash", ld))
        lo.parent = hand
        lo.location = (0, 0, -1.15)
    elif kind == "phone":
        ph = box("phone", (0.3, 0.55, 0.05), (0, -0.08, -0.98), mat("#111827", 0.3), parent=hand, bevel=0.03, rot=(0, 0.75, 0))
        box("screen", (0.26, 0.48, 0.01), (0, 0, -0.027), mat("#38bdf8", 0.2, emit=1.5), parent=ph, bevel=0)
        text("nosig", "NO\nSIGNAL", 0.07, (0, 0.03, -0.034), mat("#ffffff", 0.2, emit=3), ph, rot=(math.pi, 0, 0), extrude=0.0)
        text("x", "x", 0.14, (0, -0.15, -0.034), mat("#ef4444", 0.2, emit=3), ph, rot=(math.pi, 0, 0), extrude=0.0)
    elif kind == "trophy":
        gold = mat("#f5b301", 0.3, emit=0.6, metal=0.5)
        cyl("tr_base", 0.16, 0.12, (0, 0, -0.9), mat("#3f2a14", 0.5), hand, rot=(math.pi, 0, 0))
        cyl("tr_stem", 0.05, 0.25, (0, 0, -1.06), gold, hand)
        cyl("tr_cup", 0.24, 0.32, (0, 0, -1.32), gold, hand, r2=0.12, rot=(0, 0, 0))
    elif kind == "sign":  # held in front of the body with both hands
        board = box("sign", (1.4, 0.06, 0.8), (0, -0.66, 0.62), mat("#fafafa", 0.6), parent=r.chest, bevel=0.03)
        text("sign_t", SPEC.get("sign_text", "NO\nSINGING!"), 0.3, (0, -0.04, 0), mat("#dc2626", 0.4), board)
    elif kind == "backpack":
        box("pack2", (0.8, 0.36, 0.8), (0, 0.42, 0.55), mat("#16a34a", 0.8), parent=r.chest, bevel=0.08)
    elif kind in CHEST_HOLD:  # carried in front with both hands
        e = empty("carry", (0, -0.95, 0.42), r.chest)
        e.scale = (0.7, 0.7, 0.7)
        LIB.PROPS[kind]({"type": kind}, e) if kind in LIB.PROPS else None
    elif kind in LIB.PROPS:  # small item in the right hand, upright when the arm points forward
        e = empty("held", (0, -0.12, -0.95), hand)
        e.rotation_euler = (math.pi / 2, 0, 0)
        sc_ = 1.0 if kind in ("key", "cookie", "magnifier", "magnifying_glass", "wand", "apple", "candy", "gem") else 0.55
        e.scale = (sc_, sc_, sc_)
        LIB.PROPS[kind]({"type": kind}, e)


# ---------------------------------------------------------------- staging (natural movement)

WALK_SPEED, RUN_SPEED = 1.1, 2.3          # units per second
STRIDE = {"walk": 1.0, "hike": 1.0, "run": 1.45}  # ground covered per full leg cycle
KEY_PROPS = {"ghost", "robot", "monster", "dragon", "alien", "ufo", "treasure", "cake", "cookies_plate"}
OBSTACLES = {"bed": 1.1, "table": 0.9, "desk": 0.9, "sofa": 1.1, "couch": 1.1, "counter": 1.0, "shelf": 0.8,
             "bookshelf": 0.8, "tree": 0.7, "house": 2.2, "car": 1.4, "bus": 2.0, "oven": 0.7, "fridge": 0.6,
             "piano": 1.0, "chest": 0.6, "box": 0.5, "crate": 0.5, "rock": 0.7, "tent": 1.2, "case": 0.9,
             "display_case": 0.9, "cart": 0.7, "bench": 0.9, "statue": 0.6, "fountain": 1.2}


def stage_cast(sc, dur):
    """Fix what makes movement look wrong: running on the spot, sliding feet, walking sideways,
    characters overlapping each other, running into furniture, story props hidden."""
    cast = sc.get("cast", {})
    obs = [(p["at"][0], p["at"][1], OBSTACLES[p["type"]] * p.get("scale", 1.0))
           for p in sc.get("props", []) if p.get("type") in OBSTACLES and "at" in p and not p.get("rot")]
    if sc.get("set") == "bedroom":  # the set's own bed (2.4 x 3.6 at bed_x, 1.6)
        bx = sc.get("bed_x", 1.6)
        obs += [(bx, y, 1.25) for y in (0.1, 1.6, 3.1)]

    def blocked(x, y, pad=0.45):
        return any(math.hypot(x - ox, y - oy) < r + pad for ox, oy, r in obs)

    def free_len(at, mv):  # fraction of the path that is clear
        for s_ in range(1, 21):
            u = s_ / 20
            if blocked(at[0] + mv[0] * u, at[1] + mv[1] * u, 0.4):
                return max(0.0, u - 0.1)
        return 1.0

    for a in cast.values():
        act = a.get("action", "idle")
        at = [float(v) for v in a.get("at", [0, 0])]
        mv = [float(v) for v in a.get("move", [0, 0])]
        if act in ("walk", "hike", "run") and abs(mv[0]) + abs(mv[1]) < 0.2:  # no running on the spot
            yaw = face_yaw(a.get("face"), at) if a.get("face") is not None else 0.0
            dist = min((RUN_SPEED if act == "run" else WALK_SPEED) * dur, 2.4 if act == "run" else 1.6)
            mv = [math.sin(yaw) * dist, -math.cos(yaw) * dist]
        for _ in range(3):  # start outside furniture
            for ox, oy, r in obs:
                dx, dy = at[0] - ox, at[1] - oy
                d = math.hypot(dx, dy)
                if d < r + 0.45:
                    k = (r + 0.45) / max(d, 1e-3)
                    at = [ox + dx * k, oy + dy * k] if d > 1e-3 else [ox - r - 0.45, oy]
        if abs(mv[0]) + abs(mv[1]) > 0.01:  # don't run into furniture: go the clear way instead
            alts = [mv, [-mv[0], mv[1]], [0.0, -abs(math.hypot(*mv))]]
            best = max(alts, key=lambda m: free_len(at, m) * math.hypot(*m))
            k = free_len(at, best)
            mv = [best[0] * k, best[1] * k]
        a["at"], a["move"] = at, mv
        if abs(mv[0]) + abs(mv[1]) > 0.3:
            a.pop("face", None)  # face where you're going, never moonwalk sideways
    # people moving together go the same way, side by side
    movers = [a for a in cast.values() if abs(a["move"][0]) + abs(a["move"][1]) > 0.3]
    if len(movers) > 1:
        mx = sum(a["move"][0] for a in movers) / len(movers)
        my = sum(a["move"][1] for a in movers) / len(movers)
        for a in movers:
            a["move"] = [mx, my]
    names = list(cast)  # side-by-side spacing (camera looks along y), away from furniture
    for _ in range(6):
        moved = False
        for i, n1 in enumerate(names):
            for n2 in names[i + 1:]:
                a1, a2 = cast[n1], cast[n2]
                if abs(a1["at"][0] - a2["at"][0]) < 1.5:
                    push = (1.5 - abs(a1["at"][0] - a2["at"][0])) / 2 + 0.02
                    sx = 1 if a2["at"][0] >= a1["at"][0] else -1
                    for a, sgn in ((a1, -sx), (a2, sx)):
                        nx = a["at"][0] + push * sgn
                        if blocked(nx, a["at"][1]):  # can't go that way: the other one moves double
                            continue
                        a["at"][0] = nx
                        moved = True
        if not moved:
            break
    for a in cast.values():
        a["_speed"] = math.hypot(*a["move"]) / max(0.1, dur)
    xs = [a["at"][0] + a["move"][0] * u for a in cast.values() for u in (0, 1)]
    for p in sc.get("props", []):  # story props (the ghost...) never hide in furniture or in front of faces
        if p.get("type") in KEY_PROPS and "at" in p:
            x, y = p["at"][:2]
            if blocked(x, y, 0.6) or any(abs(x - cx) < 1.0 for cx in xs):
                side = -1 if sum(ox for ox, _, _ in obs) >= 0 else 1
                edge = (min(xs) if side < 0 else max(xs)) if xs else 0
                p["at"] = [edge + side * 1.4, max(y, max((a["at"][1] for a in cast.values()), default=0) + 0.6)]


# ---------------------------------------------------------------- animation

def pose_avatar(r, action, t, f, info):
    """Keyframe one frame of a named action. t = seconds into the shot."""
    w = 2 * math.pi
    pitch = drop = 0.0
    legL = legR = 0.0
    aL = [0.0, -0.08]  # (x rot, y rot) for left arm; negative y = outward
    aR = [0.0, 0.08]
    neck = [0.0, 0.0, 0.0]
    chest = [0.0, 0.0, 0.0]
    bob = 0.0
    lift = 0.0
    breath = math.sin(t * 2.2)
    aL[0] += 0.04 * breath
    aR[0] -= 0.04 * breath
    neck[2] += 0.08 * math.sin(t * 0.7 + info["phase"])
    mouth = 0.0
    if action in ("walk", "hike", "run"):
        sp = 2.6 if action == "run" else 1.7
        amp = 0.85 if action == "run" else 0.55
        if info.get("speed", 0) > 0.1:  # legs match ground speed: no sliding feet
            sp = 2 * info["speed"] / STRIDE[action]
        ph = math.sin(t * w * sp / 2 + info["phase"])
        legL, legR = amp * ph, -amp * ph
        aL[0], aR[0] = -amp * 0.9 * ph, amp * 0.9 * ph
        bob = abs(math.cos(t * w * sp / 2 + info["phase"])) * (0.12 if action == "run" else 0.06)
        chest[0] = 0.18 if action == "run" else 0.04
    elif action == "wave":
        aR = [0.0, 2.55 + 0.35 * math.sin(t * 9)]
        neck[1] = 0.1
    elif action == "point":
        aR = [-1.55, 0.05]
        neck[2] = 0.0
    elif action in ("sing", "sing_loud"):
        loud = action == "sing_loud"
        aR = [-2.15, -0.55]
        aL = [-0.5 if not loud else -0.2, -1.4 - (0.9 if loud else 0.15 * math.sin(t * 3))]
        chest[0] = -0.12 if loud else -0.04
        neck[0] = -0.25 if loud else -0.08
        chest[2] = 0.08 * math.sin(t * 2.5)
        mouth = 0.75 + 0.25 * abs(math.sin(t * 7)) if loud else 0.35 + 0.45 * abs(math.sin(t * 8))
        if loud:
            bob = 0.02 * math.sin(t * 60)
    elif action in ("jump", "cheer"):
        ph = (t * 1.6 + info["phase"]) % 1.0
        lift = max(0.0, math.sin(ph * math.pi)) * (0.7 if action == "jump" else 0.45)
        aL = [0.0, -2.7 - 0.2 * math.sin(t * 8)]
        aR = [0.0, 2.7 + 0.2 * math.sin(t * 8)]
        legL = legR = -0.25 * math.sin(ph * math.pi)
        mouth = 0.6
    elif action == "sad":
        chest[0] = 0.2
        neck[0] = 0.35
        aL = [0.08, 0.06]
        aR = [0.08, -0.06]
    elif action == "scared":
        aL = [-2.0, 0.35]
        aR = [-2.0, -0.35]
        neck[2] = 0.5 * math.sin(t * 1.8 + info["phase"])
        bob = 0.015 * math.sin(t * 45 + info["phase"])
        chest[0] = 0.08
    elif action == "look_around":
        neck[2] = 0.65 * math.sin(t * 1.4 + info["phase"])
        chest[2] = 0.15 * math.sin(t * 1.4 + info["phase"])
    elif action == "brave":
        e = ease(t / 1.6)
        aL = [0.0, -0.35 - 0.2 * e]
        aR = [0.0, 0.35 + 0.2 * e]
        chest[0] = -0.1 * e
        neck[0] = -0.12 * e
        bob = 0.04 * math.sin(t * 2.2) * e
    elif action == "hug":
        aL = [-1.45, 0.5]
        aR = [-1.45, -0.5]
        chest[0] = 0.12
        chest[2] = 0.06 * math.sin(t * 2)
    elif action == "clap":
        aL = [-1.3, 0.45 + 0.25 * math.sin(t * 14)]
        aR = [-1.3, -0.45 - 0.25 * math.sin(t * 14)]
        mouth = 0.5
    elif action == "talk":  # (idle and the others below keep the defaults)
        aR = [-0.5 + 0.25 * math.sin(t * 3), 0.1]
        aL = [-0.25 + 0.15 * math.sin(t * 2.3 + 1), -0.1]
        mouth = -1  # flap
    elif action == "cover_ears":
        aL = [0.0, -2.9]
        aR = [0.0, 2.9]
        neck[0] = 0.2
    elif action == "sleepwalk":  # arms straight out, slow bob, eyes shut (mood sleepy)
        aL = [-1.5 + 0.05 * math.sin(t * 1.5), 0.15]
        aR = [-1.5 + 0.05 * math.sin(t * 1.5 + 1), -0.15]
        neck[0] = 0.12 + 0.05 * math.sin(t * 1.2)
        neck[1] = 0.15 * math.sin(t * 0.9)
        chest[2] = 0.08 * math.sin(t * 1.3)
    elif action in ("sneak", "tiptoe"):
        chest[0] = 0.3
        neck[0] = -0.2
        aL = [-0.9, 0.3]
        aR = [-0.9, -0.3]
        drop = 0.18
    elif action in ("hide", "crouch", "peek"):
        drop = 0.55
        legL = legR = -1.3
        chest[0] = 0.15 if action != "peek" else -0.05
        aL = [-1.6, 0.6]
        aR = [-1.6, -0.6]
        if action == "peek":
            neck[2] = 0.35 * math.sin(t * 1.3)
    elif action == "gasp":
        e = ease(t / 0.35)
        aL = [-2.4 * e, 0.55 * e]
        aR = [-2.4 * e, -0.55 * e]
        chest[0] = -0.15 * e
        lift = 0.15 * math.sin(min(1.0, t / 0.4) * math.pi)
        mouth = 0.9
    elif action == "carry":
        aL = [-1.35, 0.32]
        aR = [-1.35, -0.32]
        chest[0] = -0.04
    elif action == "push":
        aL = [-1.25, 0.15]
        aR = [-1.25, -0.15]
        chest[0] = 0.22
    elif action == "sit":
        drop = L_LEG - 0.85 + 0.02
        legL = legR = -math.pi / 2
        aL = [-0.4, -0.05]
        aR = [-0.4, 0.05]
    elif action == "fall":
        e = ease(t / 0.7)
        pitch = 1.45 * e
        aL = [-2.6 * e, -0.5]
        aR = [-2.6 * e, 0.5]
        lift = 0.25 * e
        mouth = 0.7
    elif action == "float":
        lift = 0.6 + 0.25 * math.sin(t * 2) + 0.4 * min(1.0, t / 2)
        aL = [0.0, -1.2 + 0.15 * math.sin(t * 2)]
        aR = [0.0, 1.2 - 0.15 * math.sin(t * 2)]
        legL, legR = 0.2 * math.sin(t * 2), -0.2 * math.sin(t * 2)
    elif action == "dance":
        ph = math.sin(t * 7)
        aL = [-0.3, -2.4 - 0.4 * ph]
        aR = [-0.3, 2.4 - 0.4 * ph]
        chest[2] = 0.35 * ph
        legL, legR = 0.35 * ph, -0.35 * ph
        bob = 0.08 * abs(ph)
        mouth = 0.5
    elif action == "cry":
        chest[0] = 0.2
        neck[0] = 0.3
        aL = [-2.3, 0.6]
        aR = [-2.3, -0.6]
        bob = 0.02 * math.sin(t * 12)
    elif action == "laugh":
        chest[0] = -0.2 + 0.06 * math.sin(t * 14)
        neck[0] = -0.3
        aL = [-0.6, 0.6]
        aR = [-0.6, -0.6]
        bob = 0.04 * abs(math.sin(t * 14))
        mouth = 0.8 + 0.2 * math.sin(t * 14)
    elif action in ("think", "scratch_head"):
        aR = [-2.5, -0.9] if action == "think" else [-2.9 + 0.1 * math.sin(t * 9), -0.6]
        aL = [-1.0, 0.75]
        neck[1] = 0.2
        neck[0] = -0.1
    elif action == "eat":
        k = abs(math.sin(t * 3))
        aR = [-2.0 - 0.4 * k, -0.6]
        mouth = 0.6 * k
    elif action == "sleep":
        pitch = -1.45  # lying on the back
        lift = 0.35
        aL = [0.0, -0.2]
        aR = [0.0, 0.2]
    elif action == "shrug":
        e = abs(math.sin(min(1.0, t / 0.8) * math.pi))
        aL = [-0.6 * e, -0.7 * e]
        aR = [-0.6 * e, 0.7 * e]
        neck[1] = 0.2 * e
    elif action == "stir":
        aR = [-1.2 + 0.15 * math.sin(t * 6), -0.6 + 0.2 * math.cos(t * 6)]
        aL = [-1.1, 0.4]
        chest[0] = 0.12
    elif action == "sprinkle":
        aR = [-1.1 + 0.2 * math.sin(t * 8), -0.2]
        aL = [-0.7, 0.2]
        chest[0] = 0.25
        neck[0] = 0.25
    elif action == "place":  # bend down to put something on the ground
        e = abs(math.sin(min(1.0, t / 1.6) * math.pi))
        chest[0] = 0.9 * e
        aL = [-0.6 - 0.6 * e, 0.3]
        aR = [-0.6 - 0.6 * e, -0.3]
        drop = 0.15 * e
    elif action == "thumbs_up":
        aR = [-1.7, -0.3]
        mouth = 0.4
    elif action == "explain":
        aR = [-1.0 + 0.3 * math.sin(t * 3), -0.2]
        aL = [-0.8 + 0.3 * math.sin(t * 3 + 2), 0.2]
        mouth = -1
    elif action == "look_up":
        neck[0] = -0.5
        aR = [-1.9, 0.0]
    # moving characters that aren't in a walk action still step their legs
    if action not in ("walk", "hike", "run", "float", "fall", "sit", "hide", "crouch", "peek", "sleep") and \
            (abs(info["move"][0]) + abs(info["move"][1])) > 0.2:
        sp = 2 * info.get("speed", 0.6) / 0.75  # short steps, synced to ground speed
        ph = math.sin(t * w * sp / 2 + info["phase"])
        legL, legR = 0.45 * ph, -0.45 * ph
        bob = max(bob, abs(math.cos(t * w * sp / 2 + info["phase"])) * 0.05)
    hold = info.get("hold")
    if hold in ("phone", "flashlight"):
        aR = [-1.3 if hold == "phone" else -1.45, -0.75 if hold == "phone" else 0.0]
        if action in ("look_around", "scared"):
            aR[0] += 0.12 * math.sin(t * 1.4 + info["phase"])
    elif hold == "mic" and action not in ("sing", "sing_loud"):
        aR = [-1.2, -0.3]
    elif hold == "trophy":
        aR = [-math.pi + 0.15 * math.sin(t * 4), -0.15]
    elif hold == "sign":
        aL = [-1.0, 0.5]
        aR = [-1.0, -0.5]
    elif hold in CHEST_HOLD and action not in ("place", "fall", "sleep", "sit"):
        aL = [-1.35, 0.32]
        aR = [-1.35, -0.32]
    elif hold and hold not in ("backpack", "mic") and action in ("idle", "talk", "walk", "explain", "look_around"):
        aR = [-1.25, -0.2]
    # mouth flapping from narration word timings (speaker) or synthetic
    if info.get("speaker"):
        on = any(a <= t <= b for a, b in info["words"])
        mouth = max(mouth, (0.35 + 0.55 * abs(math.sin(t * 17))) if on else 0.0)
    elif mouth < 0:
        mouth = 0.3 + 0.5 * abs(math.sin(t * 15))
    mouth = max(0.0, mouth)
    if r.mood in ("scared", "surprised"):
        mouth = max(mouth, 0.45)
    if r.mood == "laughing":
        mouth = max(mouth, 0.7)
    # moving the root
    x0, y0 = info["at"]
    mx, my = info["move"]
    prog = t / max(0.1, info["dur"])
    if info.get("move_ease"):
        prog = ease(prog)
    shake = info.get("shake", 0)
    jx = shake * math.sin(t * 50) if shake else 0
    key(r.root, "location", (x0 + mx * prog + jx, y0 + my * prog, lift + info.get("z", 0.0)), f)
    key(r.root, "rotation_euler", (pitch, 0, info["yaw"]), f)
    key(r.hips, "location", (0, 0, L_LEG + bob - drop), f)
    key(r.chest, "rotation_euler", tuple(chest), f)
    key(r.legs[0], "rotation_euler", (legL, 0, 0), f)
    key(r.legs[1], "rotation_euler", (legR, 0, 0), f)
    key(r.arms[0], "rotation_euler", (aL[0], aL[1], 0), f)
    key(r.arms[1], "rotation_euler", (aR[0], aR[1], 0), f)
    key(r.neck, "rotation_euler", tuple(neck), f)
    key(r.mouth, "scale", (1, 1, max(0.001, mouth)), f)
    # blink + mood
    blink = 0.12 if ((t + info["phase"]) % 3.1) < 0.1 else (1.25 if r.mood in ("scared", "surprised") else 1.0)
    if r.mood in ("sleepy", "laughing") or action in ("sleepwalk", "sleep"):
        blink = 0.1  # eyes shut
    for bub in getattr(r, "bubbles", []):
        key(bub, "location", (bub["bx"], 0, bub["bz"] + 0.05 * math.sin(t * 3)), f)
    for e in r.eyes:
        key(e, "scale", (1, 1, blink), f)


CHEST_HOLD = {"tray", "tray_cookies", "plate", "cookies_plate", "cake", "gift", "crate", "book", "magic_book", "flour_bag",
              "mixing_bowl", "bowl", "cookie_jar", "pizza", "chest", "treasure_chest", "laptop", "map", "box", "bread"}


def set_brows(r):
    if r.kind != "avatar":
        return
    tilt = {"sad": 0.35, "scared": 0.3, "determined": -0.35, "angry": -0.45, "confused": 0.0, "blush": 0.15}.get(r.mood, 0.0)
    up = {"scared": 0.05, "surprised": 0.07, "happy": 0.015, "proud": 0.02, "laughing": 0.04}.get(r.mood, 0.0)
    if r.mood == "confused":  # one brow up
        r.brows[0].location.z += 0.06
        r.brows[0].rotation_euler = (0, 0.25, 0)
    for b, sgn in zip(r.brows, (1, -1)):
        b.rotation_euler = (0, sgn * tilt, 0)
        b.location.z += up


def pose_dog(r, action, t, f, info):
    wag = math.sin(t * 16)
    x0, y0 = info["at"]
    mx, my = info["move"]
    prog = t / max(0.1, info["dur"])
    body_z, neck_x, ear = 0.55, 0.0, 0.0
    legs = [0, 0, 0, 0]
    if action in ("walk", "run"):
        ph = math.sin(t * (14 if action == "run" else 9))
        legs = [0.6 * ph, -0.6 * ph, -0.6 * ph, 0.6 * ph]
    if action in ("hide", "cover_ears"):
        body_z, neck_x, ear = 0.3, 0.25, 1.2
        legs = [-1.3, -1.3, 1.3, 1.3]
        wag *= 0.15
        x0 += 0.01 * math.sin(t * 40)  # trembling
    key(r.root, "location", (x0 + mx * prog, y0 + my * prog, 0), f)
    key(r.root, "rotation_euler", (0, 0, info["yaw"]), f)
    key(r.hips, "location", (0, 0, body_z), f)
    key(r.neck, "rotation_euler", (neck_x, 0, 0.1 * math.sin(t * 1.3)), f)
    key(r.tail, "rotation_euler", (-0.6, wag * 0.5, 0), f)
    for k, lg in enumerate(r.legs):
        key(lg, "rotation_euler", (legs[k], 0, 0), f)
    for k, e in enumerate(r.ears):
        key(e, "rotation_euler", (0, (1 if k == 0 else -1) * ear, 0), f)
    blink = 0.12 if ((t + info["phase"]) % 2.7) < 0.1 else 1.0
    for e in r.eyes:
        key(e, "scale", (1, 1, blink), f)


# ---------------------------------------------------------------- sets

def ground(color, size=80, rough=0.9):
    box("ground", (size, size, 0.2), (0, 0, -0.1), mat(color, rough), bevel=0)


def tree(x, y, rng, s=1.0, night=False):
    new_group()
    trunk = mat("#6b4423", 0.9)
    leaf = mat(rng.choice(["#2f9e44", "#37b24d", "#2b8a3e", "#40c057"]) if not night else rng.choice(["#2e8a55", "#2a7a5a", "#357f4a"]), 0.85)
    h = rng.uniform(2.2, 3.4) * s
    box("trunk", (0.5 * s, 0.5 * s, h), (x, y, h / 2), trunk, bevel=0.05)
    sz = rng.uniform(2.0, 2.8) * s
    box("leaf", (sz, sz, sz * 0.85), (x, y, h + sz * 0.3), leaf, bevel=0.2)
    box("leaf2", (sz * 0.65, sz * 0.65, sz * 0.55), (x + 0.1, y, h + sz * 0.95), leaf, bevel=0.15)
    SET["sticky"] = False


def house(x, y, rng, rot=0):
    new_group()
    w, d, h = rng.uniform(3.5, 5), rng.uniform(3.5, 4.5), rng.uniform(3, 4.2)
    wall = mat(rng.choice(["#fde68a", "#fca5a5", "#93c5fd", "#c4b5fd", "#fdba74", "#f5f5f4"]), 0.8)
    roof = mat(rng.choice(["#b91c1c", "#1e3a8a", "#374151", "#7c2d12"]), 0.7)
    root = empty("house", (x, y, 0))
    root.rotation_euler = (0, 0, rot)
    box("wall", (w, d, h), (0, 0, h / 2), wall, parent=root, bevel=0.05)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=4, radius1=max(w, d) * 0.78, radius2=0.01, depth=1.8)
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=__import__("mathutils").Matrix.Rotation(math.pi / 4, 3, "Z"))
    for v in bm.verts:
        v.co.x *= w / max(w, d); v.co.y *= d / max(w, d)
    finish_mesh("roof", bm, roof, (0, 0, h + 0.9), root)
    win = mat("#bfe3ff", 0.1, emit=0.4)
    for wx in (-w / 4, w / 4):
        box("win", (0.8, 0.08, 0.8), (wx, -d / 2 - 0.02, h * 0.62), win, parent=root, bevel=0.02)
    box("door", (0.9, 0.08, 1.7), (0, -d / 2 - 0.02, 0.85), mat("#7c4a1e", 0.6), parent=root, bevel=0.02)
    SET["sticky"] = False


def set_scene(sc, rng):
    """Build the environment. Returns dict with info (indoor, night)."""
    name = sc.get("scene", "town")
    tod = sc.get("time", "day")
    night = tod == "night"
    info = {"indoor": False, "night": night, "tod": tod}
    if name in LIB.SETS:
        info["indoor"] = name in LIB.INDOOR
        LIB.SETS[name](sc, rng, info)
        return info
    if name == "stage":
        info["indoor"] = True
        ground("#2b2118")
        for k in range(14):
            box("plank", (14, 0.98, 0.5), (0, -3 + k, 0.25 - 0.25), mat("#a0652d" if k % 2 else "#94592a", 0.55), bevel=0.02)
        box("edge", (14, 0.3, 0.6), (0, -3.6, 0.0), mat("#5a3412", 0.6), bevel=0.04)
        for k in range(-12, 13):
            cyl("curtain", 0.45, 9, (k * 0.55, 6 + 0.15 * (k % 2), 4.5), mat("#b3122b" if k % 2 else "#9c0f24", 0.7), seg=10)
        box("valance", (14, 0.5, 1.2), (0, 5.6, 8.2), mat("#7f0d1e", 0.7), bevel=0.1)
        text("banner", sc.get("banner", "SCHOOL SHOW"), 0.75, (0, 5.3, 5.7 if sc.get("banner") else 6.7), mat("#facc15", 0.3, emit=1.2))
        for x in (-5.5, 5.5):
            box("speaker", (1.2, 1.0, 2.0), (x, 3.5, 1.0), mat("#1f2937", 0.5), bevel=0.06)
    elif name == "school":
        info["indoor"] = True
        for i in range(-10, 11):
            for j in range(-4, 8):
                box("tile", (1.0, 1.0, 0.1), (i, j, -0.05), mat("#e7e5e4" if (i + j) % 2 else "#cbd5e1", 0.35), bevel=0.01)
        box("wall", (22, 0.4, 7), (0, 4.6, 3.5), mat("#fef3c7", 0.85), bevel=0)
        box("trim", (22, 0.5, 0.5), (0, 4.4, 0.25), mat("#334155", 0.6), bevel=0.02)
        cols = ["#2563eb", "#dc2626", "#16a34a", "#f59e0b"]
        for k in range(-9, 10):
            lk = box("locker", (0.95, 0.5, 2.6), (k * 1.0, 4.15, 1.3), mat(cols[(k // 3) % 4], 0.45, metal=0.3), bevel=0.03)
            for v in range(3):
                box("vent", (0.5, 0.03, 0.05), (0, -0.26, 0.9 - v * 0.12), mat("#111827", 0.5), parent=lk, bevel=0)
        box("board", (3.2, 0.1, 1.6), (0, 4.38, 4.2), mat("#92400e", 0.8), bevel=0.04)
        for k in range(5):
            box("paper", (0.5, 0.03, 0.6), (-1.1 + k * 0.55, 4.3, 4.2 + 0.15 * (k % 2)),
                mat(["#fde047", "#f9a8d4", "#86efac", "#93c5fd", "#ffffff"][k], 0.7), bevel=0)
        box("ceiling", (22, 14, 0.3), (0, 1, 7.1), mat("#f8fafc", 0.9), bevel=0)
    elif name == "bedroom":
        info["indoor"] = True
        for k in range(-8, 9):
            box("floor", (0.98, 14, 0.12), (k, 0, -0.06), mat("#c08457" if k % 2 else "#b4774b", 0.5), bevel=0.01)
        box("wall", (18, 0.3, 7), (0, 3.6, 3.5), mat("#a5d8ff", 0.85), bevel=0)
        box("wall2", (0.3, 14, 7), (5.2, 0, 3.5), mat("#91c9f5", 0.85), bevel=0)
        SET["keep"] = True  # the story needs the bed: never hide it
        bed = empty("bed", (sc.get("bed_x", 1.6), 1.6, 0))
        box("bedframe", (2.4, 3.6, 0.35), (0, 0, 1.05), mat("#8b5a2b", 0.6), parent=bed, bevel=0.05)
        for x in (-1.1, 1.1):
            for y in (-1.7, 1.7):
                box("bedleg", (0.2, 0.2, 0.9), (x, y, 0.45), mat("#6b4423", 0.6), parent=bed, bevel=0.03)
        box("mattress", (2.3, 3.5, 0.4), (0, 0, 1.4), mat("#f8fafc", 0.8), parent=bed, bevel=0.1)
        box("blanket", (2.4, 2.4, 0.2), (0, -0.55, 1.62), mat("#f472b6", 0.8), parent=bed, bevel=0.08)
        box("pillow", (1.6, 0.7, 0.35), (0, 1.3, 1.75), mat("#ffffff", 0.8), parent=bed, bevel=0.15)
        box("headboard", (2.5, 0.25, 2.4), (0, 1.85, 1.2), mat("#8b5a2b", 0.6), parent=bed, bevel=0.06)
        SET["keep"] = False
        box("window", (2.2, 0.1, 1.8), (-2.5, 3.43, 3.6), mat("#fff7d6", 0.1, emit=2.5), bevel=0.02)
        box("wframe", (2.5, 0.12, 0.15), (-2.5, 3.4, 3.6), mat("#ffffff", 0.5), bevel=0.02)
        cyl("rug", 1.6, 0.04, (-1.0, -0.6, 0.02), mat("#facc15", 0.9), seg=24)
        box("poster", (1.0, 0.04, 1.3), (1.5, 3.43, 4.6), mat("#22c55e", 0.6), bevel=0)
        box("lamp", (0.6, 0.6, 1.5), (-0.6, 2.8, 0.75), mat("#f5f5f4", 0.5), bevel=0.1)
    elif name in ("forest", "camp", "trail"):
        ground("#3f8f3a" if not night else "#2c6b3d")
        box("path", (2.6, 40, 0.04), (0, 10, 0.02), mat("#b08454" if not night else "#7a6048", 0.95), bevel=0)
        k = 0
        while k < 46:
            x, y = rng.uniform(-18, 18), rng.uniform(-6, 26)
            if abs(x) < 3.4 and y < 14 or (abs(x) < 2.2):
                continue
            tree(x, y, rng, rng.uniform(0.9, 1.3), night)
            k += 1
        for _ in range(16):
            x, y = rng.uniform(-10, 10), rng.uniform(-4, 14)
            if abs(x) < 2.0:
                continue
            box("bush", (1.0, 1.0, 0.7), (x, y, 0.3), mat("#2f7d32" if not night else "#2b6e3e", 0.9), bevel=0.25)
        if name == "camp":
            for x, y, c in ((-4.5, 5, "#f97316"), (4.2, 6, "#2563eb"), (-2.8, 9, "#eab308")):
                bm = bmesh.new()
                bmesh.ops.create_cone(bm, cap_ends=True, segments=3, radius1=1.6, radius2=1.6, depth=3.0)
                finish_mesh("tent", bm, mat(c, 0.8), (x, y, 1.0), None, rot=(math.pi / 2, math.pi / 2, 0.3), smooth=False)
            for k in range(6):
                a = k / 6 * math.tau
                box("log", (0.9, 0.2, 0.2), (0.3 * math.cos(a) + 2.2, 3 + 0.3 * math.sin(a), 0.12), mat("#5b3a1e", 0.9), rot=(0, 0, a), bevel=0.04)
    elif name == "town":
        ground("#7ccf62")
        box("road", (60, 5, 0.05), (0, 3, 0.02), mat("#3f3f46", 0.8), bevel=0)
        for k in range(-12, 13):
            box("dash", (1.2, 0.18, 0.06), (k * 2.5, 3, 0.03), mat("#fde047", 0.6), bevel=0)
        box("walk", (60, 2.2, 0.12), (0, -0.2, 0.06), mat("#d6d3d1", 0.8), bevel=0.02)
        for k in range(-5, 6):
            house(k * 6.2, 10 + rng.uniform(-0.5, 0.5), rng)
        for k in range(-6, 7):
            tree(k * 5.1 + 2, 6.6, rng, 0.7)
    elif name == "bus":
        ground("#7ccf62" if tod != "night" else "#21422a")
        box("road", (60, 6, 0.05), (0, 4, 0.02), mat("#3f3f46", 0.8), bevel=0)
        bus = empty("bus", (sc.get("bus_x", 1.5), 4.6, 0))
        box("busbody", (9, 2.6, 2.7), (0, 0, 1.9), mat("#facc15", 0.45), parent=bus, bevel=0.2)
        box("busstripe", (9.05, 2.65, 0.18), (0, 0, 1.25), mat("#111827", 0.5), parent=bus, bevel=0.02)
        for k in range(6):
            box("buswin", (1.0, 2.66, 0.9), (-3.4 + k * 1.3, 0, 2.6), mat("#cbe8ff", 0.1, emit=0.3), parent=bus, bevel=0.06)
        for x in (-3, 3):
            cyl("wheel", 0.55, 2.7, (x, 0, 0.55), mat("#111111", 0.6), parent=bus, rot=(math.pi / 2, 0, 0), seg=18)
        for _ in range(14):
            x, y = rng.uniform(-18, 18), rng.uniform(9, 24)
            tree(x, y, rng, rng.uniform(0.9, 1.2))
    elif name == "fair":
        ground("#6bbf59")
        rim = mat("#e11d48", 0.4, metal=0.4)
        wheel = empty("ferris", (4, 12, 7.5))
        bpy.ops.mesh.primitive_torus_add(major_radius=6, minor_radius=0.15, major_segments=48, minor_segments=8, rotation=(math.pi / 2, 0, 0))
        tor = bpy.context.active_object
        tor.data.materials.append(rim)
        tor.parent = wheel
        for k in range(8):
            a = k / 8 * math.tau
            box("spoke", (0.12, 0.12, 6), (3 * math.cos(a), 0, 3 * math.sin(a)), rim, parent=wheel, rot=(0, -a + math.pi / 2, 0), bevel=0)
            box("cab", (1.0, 1.0, 0.9), (6 * math.cos(a), -0.6, 6 * math.sin(a) - 0.6), mat(["#facc15", "#22d3ee", "#a3e635", "#f472b6"][k % 4], 0.5), parent=wheel, bevel=0.12)
        for x, c in ((-6, "#ef4444"), (-2.5, "#3b82f6"), (7.5, "#22c55e")):
            box("stall", (3, 2.4, 2.4), (x, 6, 1.2), mat("#fafaf9", 0.7), bevel=0.04)
            for k in range(6):
                box("awn", (0.5, 2.8, 0.3), (x - 1.25 + k * 0.5, 5.8, 2.6), mat(c if k % 2 else "#ffffff", 0.6), bevel=0.02)
    else:  # plain backdrop
        ground("#9ca3af")
    return info


def set_world_and_lights(sc, info):
    scn = bpy.context.scene
    tod = info["tod"]
    w = bpy.data.worlds.new("world")
    scn.world = w
    w.use_nodes = True
    nt = w.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs[0], out.inputs["Surface"])
    skies = {"day": ("#cfeaff", "#4aa3ff", 1.0), "sunset": ("#ffb36b", "#6a5acd", 0.9),
             "sunrise": ("#ffcf8a", "#7cb7ff", 0.9), "night": ("#4a64a8", "#1a2650", 1.4)}  # storybook night: blue, not black
    lo, hi, strength = skies.get(tod, skies["day"])
    if info.get("sky") and tod != "night":
        lo, hi, strength = info["sky"]
    if info["indoor"] and not info.get("sky"):
        lo, hi, strength = ("#3a3030", "#1a1515", 0.5) if sc.get("scene") == "stage" else ("#fff4e0", "#e0ecff", 0.6)
        if info["night"] and sc.get("scene") != "stage":
            lo, hi, strength = ("#3a4a80", "#1c2448", 0.45)  # night interior: blue ambient
    ramp.color_ramp.elements[0].position = 0.5
    ramp.color_ramp.elements[0].color = (*lin(lo), 1)
    ramp.color_ramp.elements[1].position = 0.85
    ramp.color_ramp.elements[1].color = (*lin(hi), 1)
    bg.inputs["Strength"].default_value = strength
    fog = sc.get("fog")
    if fog:
        f0, f1 = (fog, fog) if not isinstance(fog, list) else fog
        vol = nt.nodes.new("ShaderNodeVolumePrincipled")
        vol.inputs["Color"].default_value = (*lin("#f2f5ff" if not info["night"] else "#9fb4ff"), 1)
        f0, f1 = f0 * 0.4, f1 * 0.4  # keep fog light and tinted so shots stay colourful and readable
        nt.links.new(vol.outputs[0], out.inputs["Volume"])
        d = vol.inputs["Density"]
        d.default_value = f0
        d.keyframe_insert("default_value", frame=1)
        d.default_value = f1
        d.keyframe_insert("default_value", frame=scn.frame_end)
        try:
            scn.eevee.volumetric_end = 60
            scn.eevee.volumetric_tile_size = "8"
            scn.eevee.use_volumetric_shadows = True
        except Exception:
            pass

    def light(kind, energy, color, loc, rot, size=1.0, ang=None):
        ld = bpy.data.lights.new(kind, kind)
        ld.energy = energy
        ld.color = lin(color)
        if kind == "SUN":
            ld.angle = math.radians(ang or 3)
        elif kind == "AREA":
            ld.size = size
        else:
            ld.shadow_soft_size = size
        ob = link(bpy.data.objects.new(kind, ld))
        ob.location = loc
        ob.rotation_euler = rot
        return ob

    if sc.get("scene") == "stage":
        light("SPOT", 3500, "#fff1d6", (0, -6, 9), (math.radians(40), 0, 0), 0.4).data.spot_size = math.radians(45)
        light("AREA", 600, "#ffd6e7", (-6, -6, 5), (math.radians(60), 0, math.radians(-45)), 4)
        light("AREA", 400, "#c7d2fe", (6, -4, 5), (math.radians(60), 0, math.radians(45)), 4)
    elif info["indoor"] and info["night"]:  # cosy night interior: moonlit blue fill + warm key, still readable
        light("SUN", 0.7, "#9db4ff", (0, 0, 10), (math.radians(40), math.radians(15), math.radians(-30)), ang=8)
        light("AREA", 520, "#ffe6c4", (0, -5, 6), (math.radians(55), 0, 0), 8)  # soft lamp key on faces
        light("AREA", 1700, "#7393ff", (-6, -2, 5), (math.radians(30), math.radians(-60), 0), 6)  # blue moonlight fill
        SPEC["exposure"] = 0.1
    elif info["indoor"]:
        light("SUN", 2.0, "#fff4e0", (0, 0, 10), (math.radians(40), math.radians(15), math.radians(-30)), ang=8)
        light("AREA", 900, "#fff4e6", (0, -5, 6), (math.radians(55), 0, 0), 8)
        light("AREA", 300, "#e0f2fe", (-6, 0, 5), (0, math.radians(-60), 0), 5)
    elif info["night"]:
        light("SUN", 2.4, "#b8c8ff", (0, 0, 10), (math.radians(50), math.radians(-20), math.radians(30)), ang=2)
        light("AREA", 3600, "#f1f3ff", (0, -7, 5), (math.radians(60), 0, 0), 9)  # bright soft key so faces read
        light("AREA", 1400, "#9fbcff", (4, 6, 4), (math.radians(-60), 0, math.radians(30)), 5)  # rim
    else:
        sun = {"day": (3.8, "#fff4e0", 50), "sunset": (3.0, "#ffad66", 12), "sunrise": (3.2, "#ffc58a", 16)}.get(tod, (3.8, "#fff4e0", 50))
        light("SUN", sun[0], sun[1], (0, 0, 10), (math.radians(90 - sun[2]), math.radians(10), math.radians(-35)), ang=4)
        light("AREA", 250, "#dbeafe", (0, -7, 4), (math.radians(70), 0, 0), 6)


# ---------------------------------------------------------------- scene props

def scene_props(sc, rigs, N):
    for pr in sc.get("props", []):
        p = {"type": pr} if isinstance(pr, str) else dict(pr)
        t = p["type"]
        if t == "birds":
            rng = random.Random(5)
            for k in range(7):
                b = empty("bird", (0, 0, 0))
                body = box("bbody", (0.3, 0.45, 0.25), (0, 0, 0), mat("#1f2937", 0.6), parent=b, bevel=0.06)
                wings = [box("wing", (0.55, 0.25, 0.04), (sx * 0.4, 0, 0.05), mat("#374151", 0.6), parent=b, bevel=0.02) for sx in (1, -1)]
                sx0, sy0 = rng.uniform(-3, 3), rng.uniform(2, 6)
                dx, dy = rng.uniform(-8, 8), rng.uniform(4, 10)
                for f in range(1, N + 1):
                    tt = (f - 1) / FPS
                    pr_ = min(1.0, max(0.0, (tt - 0.15 * k / 7) / 2.2))
                    key(b, "location", (sx0 + dx * pr_, sy0 + dy * pr_, 3.2 + 6 * pr_ + 0.2 * math.sin(tt * 3 + k)), f)
                    flap = 0.7 * math.sin(tt * 30 + k)
                    for wg, sg in zip(wings, (1, -1)):
                        key(wg, "rotation_euler", (0, sg * flap, 0), f)
        elif t == "sound_waves":
            src = rigs.get(p.get("from", sc.get("focus", "")))
            if not src:
                continue
            ring_m = bpy.data.materials.new("ring")
            ring_m.use_nodes = True
            nt = ring_m.node_tree
            bsdf = nt.nodes["Principled BSDF"]
            bsdf.inputs["Base Color"].default_value = (*lin("#7dd3fc"), 1)
            bsdf.inputs["Emission Color"].default_value = (*lin("#7dd3fc"), 1)
            bsdf.inputs["Emission Strength"].default_value = 4
            try:  # dithered alpha is cheap in Eevee (blended transparency made shots ~3x slower)
                ring_m.surface_render_method = "DITHERED"
            except Exception:
                pass
            for k in range(5):
                bpy.ops.mesh.primitive_torus_add(major_radius=0.5, minor_radius=0.022, major_segments=48, minor_segments=6,
                                                 rotation=(math.pi / 2, 0, 0))
                rg = bpy.context.active_object
                rm = ring_m.copy()  # own material so each ring fades out on its own
                rg.data.materials.append(rm)
                alpha = rm.node_tree.nodes["Principled BSDF"].inputs["Alpha"]
                rg.parent = src.neck
                rg.visible_shadow = False
                FACE_CAMERA.append(rg)  # always a full circle around the head, whatever the camera angle
                for f in range(1, N + 1):
                    tt = ((f - 1) / FPS + k * 0.32) % 1.6  # ripples around the head: the face stays visible
                    sc_ = 1.6 + tt * 2.4
                    key(rg, "location", (0, 0.8, 0.4), f)  # just behind the head: halo, body stays clear
                    key(rg, "scale", (sc_, sc_, sc_), f)
                    alpha.default_value = max(0.0, min(1.0, tt / 0.15, (1.55 - tt) / 0.6))  # fade in, then out
                    alpha.keyframe_insert("default_value", frame=f)
        elif t == "confetti":
            rng = random.Random(9)
            cols = ["#ef4444", "#facc15", "#22c55e", "#3b82f6", "#ec4899", "#f97316"]
            for k in range(110):
                c = box("conf", (0.14, 0.03, 0.2), (0, 0, 0), mat(rng.choice(cols), 0.4, emit=0.4), bevel=0)
                x, y = rng.uniform(-4, 4), rng.uniform(-3, 3)
                z0 = rng.uniform(3.5, 8)
                sp = rng.uniform(0.8, 1.4)
                for f in (1, N):
                    tt = (f - 1) / FPS
                    key(c, "location", (x + 0.3 * math.sin(tt + k), y, z0 - sp * tt), f)
                    key(c, "rotation_euler", (tt * rng.uniform(3, 8), tt * rng.uniform(3, 8), k), f)
                for fc in c.animation_data.action.fcurves:
                    for kp in fc.keyframe_points:
                        kp.interpolation = "LINEAR"
        elif t == "glow_path":
            for k in range(14):
                cyl("glow", 0.16, 0.06, (0.55 * math.sin(k * 0.6), -1 + k * 1.3, 0.05), mat("#fde68a", 0.2, emit=12), seg=10)
        elif t == "campfire":
            x, y = p.get("at", [2.2, 3])
            for k in range(4):
                box("flame", (0.3, 0.3, 0.5 + 0.2 * k), (x + 0.12 * math.cos(k * 1.6), y + 0.12 * math.sin(k * 1.6), 0.35),
                    mat("#ff8a00" if k % 2 else "#ffd23f", 0.2, emit=15), rot=(0, 0, k), bevel=0.05)
            ld = bpy.data.lights.new("fire", "POINT")
            ld.energy = 1500
            ld.color = lin("#ff9a3c")
            lo = link(bpy.data.objects.new("fire", ld))
            lo.location = (x, y, 1.0)
        elif t == "rescue_lights":
            for k, c in enumerate(("#ef4444", "#3b82f6")):
                ld = bpy.data.lights.new("siren", "POINT")
                ld.color = lin(c)
                lo = link(bpy.data.objects.new("siren", ld))
                lo.location = (-3 + 6 * k, 10, 2.5)
                for f in range(1, N + 1, 3):
                    ld.energy = 1500 if ((f // 9) + k) % 2 else 50
                    ld.keyframe_insert("energy", frame=f)
        elif t in LIB.PROPS:
            LIB.build_prop(p)
        elif t == "stars":
            rng = random.Random(3)
            for k in range(60):
                a = rng.uniform(-1.2, 1.2)
                sphere("star", (0.15, 0.15, 0.15), (40 * math.sin(a), 40 * math.cos(a) + 5, rng.uniform(12, 30)),
                       mat("#ffffff", 0.2, emit=20), seg=6)


# ---------------------------------------------------------------- camera

SHOT = {"close": (2.6, 2.35, 0.25), "medium": (4.8, 1.75, 0.5), "wide": (8.5, 1.5, 1.6), "xwide": (15, 2.0, 4.0),
        "low": (4.2, 1.4, -0.6), "high": (7.0, 1.0, 6.0)}


def setup_camera(sc, rigs, actor_infos, N):
    scn = bpy.context.scene
    cd = bpy.data.cameras.new("cam")
    cd.lens = sc.get("lens", 35)
    cd.sensor_fit = "VERTICAL"
    cd.sensor_height = 36
    cam = link(bpy.data.objects.new("cam", cd))
    scn.camera = cam
    tgt = empty("cam_target")
    con = cam.constraints.new("TRACK_TO")
    con.target = tgt
    con.track_axis = "TRACK_NEGATIVE_Z"
    con.up_axis = "UP_Y"
    shot = sc.get("shot", "medium")
    D, th, h = SHOT.get(shot, SHOT["medium"])
    D *= sc.get("distance", 1.0)
    focus = sc.get("focus")
    move = sc.get("camera", "static")
    az0 = math.radians(sc.get("angle", 0))
    rng = random.Random(sc.get("_i", 0))
    if shot in ("close", "medium"):
        cd.dof.use_dof = True
        cd.dof.focus_object = tgt
        cd.dof.aperture_fstop = 2.2 if shot == "close" else 4.0
    pts = [a for a in actor_infos.values()]
    if shot not in ("close",) and not sc.get("tight") and len(pts) > 1:  # widen until every cast member fits
        az_ = math.radians(sc.get("angle", 0))
        xs = []
        for a in pts:
            for pr in (0.0, 1.0):
                px, py = a["at"][0] + a["move"][0] * pr, a["at"][1] + a["move"][1] * pr
                xs.append(px * math.cos(az_) + py * math.sin(az_))
        width = (max(xs) - min(xs)) + 2.0  # + about one body width of margin each side
        half_h = math.tan(math.atan(18 / cd.lens)) * 9 / 16  # tan(horizontal half-FOV) for 9:16
        D = max(D, width / (2 * half_h))
    for f in range(1, N + 1):
        t = (f - 1) / FPS
        u = ease((f - 1) / max(1, N - 1))
        # focus point (follows a moving actor)
        if focus in actor_infos:
            ai = actor_infos[focus]
            prog = t / max(0.1, ai["dur"])
            fx, fy = ai["at"][0] + ai["move"][0] * prog, ai["at"][1] + ai["move"][1] * prog
            sz = ai["scale"]
        elif pts:
            fx = sum(a["at"][0] + a["move"][0] * t / max(0.1, a["dur"]) for a in pts) / len(pts)
            fy = sum(a["at"][1] + a["move"][1] * t / max(0.1, a["dur"]) for a in pts) / len(pts)
            sz = 1.0
        else:
            fx, fy, sz = 0, 0, 1.0
        if isinstance(sc.get("target"), list):
            fx, fy = sc["target"][:2]
        fx += sc.get("target_dx", 0)
        fz = th * sz + sc.get("target_z", 0)
        az, dist, hh, ox = az0, D, h, 0.0
        if move == "orbit_left":
            az += math.radians(28) - math.radians(56) * u
        elif move == "orbit_right":
            az += -math.radians(28) + math.radians(56) * u
        elif move == "orbit_wide":
            az += -math.radians(55) + math.radians(110) * u
        elif move == "dolly_in":
            dist *= 1.45 - 0.55 * u
        elif move == "dolly_out":
            dist *= 0.9 + 0.6 * u
        elif move == "pan_left":
            ox = 1.6 - 3.2 * u
        elif move == "pan_right":
            ox = -1.6 + 3.2 * u
        elif move == "crane_up":
            hh += -0.8 + 3.5 * u
            fz += 0.3 * u
        elif move == "crane_down":
            hh += 3.5 - 3.8 * u
        elif move == "push_low":
            dist *= 1.3 - 0.4 * u
            hh = -0.4
        else:  # static, with a gentle drift
            az += math.radians(4) * (u - 0.5)
            dist *= 1.02 - 0.04 * u
        cx = fx + ox + dist * math.sin(az)
        cy = fy - dist * math.cos(az)
        cz = max(0.4, fz + hh)
        sx = sy = 0.0
        sh = sc.get("shake")
        if sh:
            amp = (0.09 if sh is True else sh) * max(0.0, 1 - t / 0.8) + 0.012
            sx, sy = amp * math.sin(t * 61 + rng.random()), amp * math.cos(t * 47)
        key(cam, "location", (cx + sx, cy, cz + sy), f)
        CAMPATH.append(((cx + sx, cy, cz + sy), (fx + ox, fy, fz)))
        key(tgt, "location", (fx + ox, fy, fz), f)


# ---------------------------------------------------------------- render setup

def setup_render(spec, N, out):
    scn = bpy.context.scene
    eng = spec.get("engine", "eevee")
    if eng == "cycles":
        scn.render.engine = "CYCLES"
        scn.cycles.samples = spec.get("samples", 24)
        scn.cycles.use_denoising = True
        scn.cycles.device = "CPU"
    elif eng == "workbench":
        scn.render.engine = "BLENDER_WORKBENCH"
        scn.display.shading.light = "STUDIO"
        scn.display.shading.color_type = "MATERIAL"
        scn.display.shading.show_shadows = True
        scn.display.shading.show_cavity = True
    else:
        for e in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
            try:
                scn.render.engine = e
                break
            except TypeError:
                continue
        ee = scn.eevee
        ee.taa_render_samples = spec.get("samples", 24)
        for k, v in (("use_shadows", True), ("shadow_ray_count", 1), ("shadow_step_count", 6),
                     ("use_raytracing", spec.get("raytracing", True)), ("ray_tracing_method", "SCREEN"),
                     ("use_gtao", True), ("gtao_distance", 1.2), ("use_bloom", True), ("fast_gi_method", "GLOBAL_ILLUMINATION")):
            try:
                setattr(ee, k, v)
            except Exception:
                pass
        try:
            ee.ray_tracing_options.resolution_scale = "2"
            ee.fast_gi_resolution = "2"
        except Exception:
            pass
    try:
        scn.view_settings.view_transform = "AgX"
        scn.view_settings.look = "AgX - Punchy"
        scn.view_settings.exposure = SPEC.pop("exposure", 0.35)  # bright, cheerful look by default
    except Exception:
        try:
            scn.view_settings.view_transform = "Standard"
        except Exception:
            pass
    W, H = spec.get("size", [1080, 1920])
    scn.render.resolution_x, scn.render.resolution_y = W, H
    scn.render.resolution_percentage = spec.get("percent", 100)
    scn.render.fps = FPS
    scn.frame_start, scn.frame_end = 1, N
    scn.render.film_transparent = False
    scn.render.image_settings.file_format = "FFMPEG"
    scn.render.ffmpeg.format = "MPEG4"
    scn.render.ffmpeg.codec = "H264"
    scn.render.ffmpeg.constant_rate_factor = "PERC_LOSSLESS"
    scn.render.ffmpeg.ffmpeg_preset = "GOOD"
    scn.render.ffmpeg.audio_codec = "NONE"
    scn.render.filepath = out


# ---------------------------------------------------------------- main

def build_shot(spec, shot, out):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    MATS.clear()
    scn = bpy.context.scene
    N = shot["frames"]
    scn.frame_start, scn.frame_end = 1, N
    sc = dict(shot["blender"])
    sc["_i"] = shot["index"]
    SPEC["sign_text"] = sc.get("sign_text", "NO\nSINGING!")
    rng = random.Random(1000 + shot["index"])
    SET.update(on=True, grp=0, objs=[], sticky=False, keep=False)
    CAMPATH.clear()
    info = set_scene(sc, random.Random(sc.get("seed", 42)))
    SET["on"] = False
    set_world_and_lights(sc, info)
    if shot.get("backdrop_image"):  # hybrid: AI-painted background on a big plane behind the 3D set
        backdrop(shot["backdrop_image"], sc)
    rigs, infos = {}, {}
    dur = N / FPS
    stage_cast(sc, dur)
    chars = spec["characters"]
    cast = []  # (name, params, actor spec)
    for nm, a in sc.get("cast", {}).items():
        cast.append((nm, dict(chars.get(nm, {})), dict(a)))
    for gi, g in enumerate(sc.get("extras", [])):
        grng = random.Random(g.get("seed", 77 + gi))
        n = g.get("n", 3)
        cx, cy = g.get("at", [0, 2])
        spread = g.get("spread", [3.0, 1.5])
        form = g.get("formation", "cluster")
        for k in range(n):
            kind = g.get("kind", "kid")
            pp = random_person(grng, kind, g)
            if form == "line":
                ox, oy = (k - (n - 1) / 2) * spread[0] / max(1, n - 1) * 2, 0
            elif form == "file":  # one behind another
                ox, oy = grng.uniform(-0.3, 0.3), k * spread[1]
            else:
                ox, oy = grng.uniform(-spread[0], spread[0]), grng.uniform(-spread[1], spread[1])
            a = {kk: vv for kk, vv in g.items() if kk in ("action", "mood", "hold", "move", "face", "move_ease", "shake")}
            a["at"] = [cx + ox, cy + oy]
            a["_phase"] = grng.uniform(0, 3)
            cast.append(("x%d_%d" % (gi, k), pp, a))
    for nm, pp, a in cast:
        pp["_mood"] = a.get("mood", "happy")
        at = a.get("at", [0, 0])
        mv = a.get("move", [0, 0])
        act = a.get("action", "idle")
        face = a.get("face")
        if face is None and (abs(mv[0]) + abs(mv[1])) > 0.01:
            yaw = math.atan2(mv[0], -mv[1])
        else:
            yaw = face_yaw(face, at)
        if pp.get("kind") == "dog":
            r = make_dog(nm, pp, rng)
        elif pp.get("kind") == "robot":
            pp["_mood"] = a.get("mood", "happy")
            r = make_robot(nm, pp, rng)
            if a.get("hold"):
                e = empty("held", (0, -0.1, -0.85), r.arms[1])
                e.rotation_euler = (math.pi / 2, 0, 0)
                e.scale = (0.55, 0.55, 0.55)
                if a["hold"] in LIB.PROPS:
                    LIB.PROPS[a["hold"]]({"type": a["hold"]}, e)
            if a.get("say") or a.get("bubble"):
                make_bubble(r, a.get("say") or a.get("bubble"))
        else:
            if a.get("hold") == "backpack" or a.get("backpack"):
                pp["backpack"] = pp.get("backpack") or "#16a34a"
            r = make_avatar(nm, pp, rng)
            set_brows(r)
            if a.get("hold") and a["hold"] != "backpack":
                attach_prop(r, a["hold"])
            act0 = a.get("action", "idle")
            bub = a.get("say") or a.get("bubble") or {"think": "?", "scratch_head": "?", "sleepwalk": "Zzz", "sleep": "Zzz",
                                      "gasp": "!"}.get(act0)
            if bub:
                make_bubble(r, bub)
            if act0 == "cry":
                make_tears(r, N)
            if a.get("hat_off"):  # hat pops off and tumbles away (laughing so hard...)
                tags = ("_chef", "_puff", "_dcap", "_dbrim", "_bea", "_pom", "_brim", "_top", "_wbrim", "_wcone", "_ph", "_cbrim", "_ctop", "_cap")
                for ob in [o for o in r.neck.children if any(tg in o.name for tg in tags)]:
                    x0_, y0_, z0_ = ob.location
                    for f in range(1, N + 1, 2):
                        tt = max(0.0, (f - 1) / FPS - 0.3)
                        zz = max(-2.55, 1.3 * tt - 1.0 * tt * tt)  # pops up, tumbles down, lands on the floor
                        key(ob, "location", (x0_ + 0.22 * min(tt, 2.2), y0_ - 0.3 * min(tt, 2.2), z0_ + zz), f)
                        key(ob, "rotation_euler", (1.4 * min(tt, 2.2), 0.8 * min(tt, 2.2), 0), f)
        speaker = sc.get("speaker") == nm
        words = [(w0, w1) for w0, w1 in shot.get("words", [])] if speaker else []
        ai = {"at": at, "move": mv, "yaw": yaw, "dur": dur, "phase": a.get("_phase", rng.uniform(0, 3)), "z": a.get("z", 0.0),
              "hold": a.get("hold"), "speaker": speaker, "door": a.get("door"), "words": words, "scale": pp.get("scale", 1.0),
              "move_ease": a.get("move_ease"), "shake": a.get("shake", 0), "speed": a.get("_speed", 0.0)}
        rigs[nm] = r
        infos[nm] = ai
        for f in range(1, N + 1):
            t = (f - 1) / FPS
            {"dog": pose_dog, "robot": pose_robot}.get(r.kind, pose_avatar)(r, act, t, f, ai)
    scene_props(sc, rigs, N)
    frame = {k: v for k, v in infos.items() if not k.startswith("x") or not sc.get("cast")}
    for k_, p_ in enumerate(sc.get("props", [])):  # story-critical props (the ghost...) must be in frame too
        if p_.get("type") in KEY_PROPS and "at" in p_:
            frame["_prop%d" % k_] = {"at": p_["at"][:2], "move": [0, 0], "dur": dur, "scale": 1.0}
    setup_camera(sc, rigs, frame, N)
    for ob in FACE_CAMERA:
        c = ob.constraints.new("TRACK_TO")
        c.target = scn.camera
        c.track_axis = "TRACK_Z"
        c.up_axis = "UP_Y"
    FACE_CAMERA.clear()
    print("CLEARED %d set pieces from camera path" % clear_camera_view(), flush=True)
    setup_render(spec, N, out)
    if spec.get("stills"):  # preview: a few PNG frames instead of the clip
        scn.render.image_settings.file_format = "PNG"
        for fr in spec["stills"]:
            scn.frame_set(min(N, max(1, int(fr * N))))
            scn.render.filepath = out.replace(".mp4", "_%d.png" % int(fr * 100))
            bpy.ops.render.render(write_still=True)
        return
    import time as _t
    t0 = [_t.time()]

    def _tick(scene, *_):
        now = _t.time()
        print("FRAME %d/%d %.1fs" % (scene.frame_current, N, now - t0[0]), flush=True)
        t0[0] = now
    bpy.app.handlers.render_post.append(_tick)
    bpy.ops.render.render(animation=True)


def random_person(rng, kind, g):
    skins = ["#f5c542", "#f1c27d", "#e0ac69", "#c68642", "#8d5524", "#ffdbac"]
    shirts = ["#ef4444", "#3b82f6", "#22c55e", "#a855f7", "#f97316", "#14b8a6", "#ec4899", "#eab308", "#64748b"]
    pantss = ["#1f2937", "#1e3a8a", "#374151", "#78350f", "#0f766e", "#4b5563"]
    hairs = ["#1f1309", "#4a2c17", "#8b5a2b", "#d4a017", "#111111", "#a0522d"]
    p = {"skin": rng.choice(skins), "shirt": rng.choice(shirts), "pants": rng.choice(pantss),
         "shoes": rng.choice(["#f8fafc", "#111827", "#dc2626"]), "hair_color": rng.choice(hairs),
         "hair": rng.choice(["short", "short", "long", "spiky", "bun", "ponytail"]), "hood": rng.random() < 0.3}
    if kind == "adult":
        p["scale"] = rng.uniform(1.12, 1.2)
        p["hair"] = rng.choice(["short", "long", "bun", "none"])
    if kind == "dog":
        return {"kind": "dog"}
    out = g.get("outfit")
    if out == "rescue":
        p.update(shirt="#f97316", vest="#f97316", pants="#1f2937", hat="helmet", scale=1.15, hood=False)
    if g.get("backpack"):
        p["backpack"] = rng.choice(["#16a34a", "#2563eb", "#dc2626", "#ca8a04"])
    return p


def backdrop(path, sc):
    img = bpy.data.images.load(path)
    w, h = img.size
    H_ = 26.0
    W_ = H_ * w / max(1, h) * 1.6
    m = bpy.data.materials.new("backdrop")
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.extension = "EXTEND"
    nt.links.new(tex.outputs["Color"], em.inputs["Color"])
    em.inputs["Strength"].default_value = 1.0
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
    uv = bm.loops.layers.uv.new()
    for f in bm.faces:
        for lp in f.loops:
            lp[uv].uv = (lp.vert.co.x + 0.5, lp.vert.co.y + 0.5)
    for v in bm.verts:
        v.co.x *= W_; v.co.y *= H_
    ob = finish_mesh("backdrop", bm, m, (0, sc.get("backdrop_y", 16), H_ / 2 - 3), None, rot=(math.pi / 2, 0, 0), smooth=False)
    ob.visible_shadow = False


def main():
    # share this module's helpers and state with the library
    LIB.__dict__.update({k: v for k, v in globals().items() if not k.startswith("__") and k != "LIB"})
    argv = sys.argv[sys.argv.index("--") + 1:]
    spec = json.load(open(argv[0], encoding="utf-8"))
    out_dir = argv[1]
    os.makedirs(out_dir, exist_ok=True)
    for shot in spec["shots"]:
        out = os.path.join(out_dir, "b%02d.mp4" % shot["index"])
        tmp = os.path.join(out_dir, "tmp_b%02d.mp4" % shot["index"])
        build_shot(spec, shot, tmp)
        if spec.get("stills"):
            continue
        if os.path.exists(out):
            os.remove(out)
        os.replace(tmp, out)
        if shot.get("hash"):  # lets later runs reuse this clip while the shot is unchanged
            with open(out.replace(".mp4", ".hash"), "w") as fh:
                fh.write(shot["hash"])
        print("SHOT_DONE %d" % shot["index"], flush=True)


if __name__ == "__main__":
    main()
