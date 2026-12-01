"""Shared helpers for building places: Pillow textures, image materials, toy props,
sky worlds, and looping animation helpers (absolute-frame driven, so any shot range works)."""
import math
import os
import random

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import lib
from lib import C

FONT = os.path.join(C.FONTS, "LuckiestGuy-Regular.ttf")
FONT2 = os.path.join(C.FONTS, "LilitaOne-Regular.ttf")
TEX = C.TEXTURES


def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _noise(h, w, scale, seed):
    rs = np.random.RandomState(seed)
    small = rs.rand(max(2, h // scale), max(2, w // scale)).astype(np.float32)
    return np.asarray(Image.fromarray((small * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)).astype(np.float32) / 255


def _save(im, name):
    os.makedirs(TEX, exist_ok=True)
    p = os.path.join(TEX, name + ".png")
    im.save(p)
    return p


def _tint(arr, base, var):
    base = np.array(base, np.float32)
    return np.clip(base[None, None, :] * (1 + (arr[..., None] - 0.5) * var), 0, 255).astype(np.uint8)


# ---------------------------------------------------------------------------
# Textures
# ---------------------------------------------------------------------------
def tex_tiles(name, c1, c2=None, grout="#B9B2A6", n=8, size=1024, gw=6, var=0.12, seed=1, stains=0):
    """n x n square tiles (checker if c2), grout lines, per-tile shade jitter."""
    rng = random.Random(seed)
    im = Image.new("RGB", (size, size), rgb(grout))
    d = ImageDraw.Draw(im)
    t = size / n
    for i in range(n):
        for j in range(n):
            c = rgb(c2) if (c2 and (i + j) % 2) else rgb(c1)
            f = 1 + rng.uniform(-var, var) * 0.5
            d.rectangle([i * t + gw / 2, j * t + gw / 2, (i + 1) * t - gw / 2, (j + 1) * t - gw / 2],
                        fill=tuple(int(min(255, v * f)) for v in c))
    arr = np.asarray(im).astype(np.float32) * (0.94 + 0.12 * _noise(size, size, 24, seed)[..., None])
    for _ in range(stains):
        sx, sy, r = rng.uniform(0, size), rng.uniform(0, size), rng.uniform(30, 120)
        yy, xx = np.mgrid[0:size, 0:size]
        arr *= (1 - 0.18 * np.exp(-((xx - sx) ** 2 + (yy - sy) ** 2) / (2 * r * r)))[..., None]
    return _save(Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)), name)


def tex_brick(name, brick="#B5533C", mortar="#D8CFC0", size=1024, rows=16, cols=6, seed=2, paint=None):
    rng = random.Random(seed)
    im = Image.new("RGB", (size, size), rgb(mortar))
    d = ImageDraw.Draw(im)
    bh, bw = size / rows, size / cols
    for r in range(rows):
        off = bw / 2 if r % 2 else 0
        for c in range(-1, cols + 1):
            f = 1 + rng.uniform(-0.12, 0.12)
            col = tuple(int(min(255, v * f)) for v in rgb(brick))
            x0 = c * bw + off
            d.rounded_rectangle([x0 + 4, r * bh + 4, x0 + bw - 4, (r + 1) * bh - 4], radius=6, fill=col)
    arr = np.asarray(im).astype(np.float32) * (0.92 + 0.16 * _noise(size, size, 6, seed)[..., None])
    return _save(Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)), name)


def tex_wood(name, color="#C68E52", size=1024, planks=6, seed=3, gap="#6B4428"):
    """Wood grain (sine rings warped by noise), optional plank seams."""
    h = w = size
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    warp = _noise(h, w, 64, seed) * 40 + _noise(h, w, 16, seed + 1) * 6
    grain = 0.5 + 0.5 * np.sin((xx + warp * 3) * 0.09 + _noise(h, w, 128, seed + 2) * 6)
    arr = _tint(grain * 0.6 + 0.4 * _noise(h, w, 4, seed + 3), rgb(color), 0.35).astype(np.float32)
    im = Image.fromarray(arr.astype(np.uint8))
    if planks:
        d = ImageDraw.Draw(im)
        pw = size / planks
        rng = random.Random(seed)
        for i in range(planks):
            d.line([(i * pw, 0), (i * pw, size)], fill=rgb(gap), width=5)
            yj = rng.uniform(0, size)
            d.line([(i * pw, yj), ((i + 1) * pw, yj)], fill=rgb(gap), width=4)
    return _save(im, name)


def tex_noise(name, color, var=0.25, scale=6, size=1024, seed=4, speckle=0.0):
    n = _noise(size, size, scale, seed) * 0.7 + _noise(size, size, max(1, scale // 4), seed + 9) * 0.3
    arr = _tint(n, rgb(color), var)
    if speckle:
        rs = np.random.RandomState(seed)
        m = rs.rand(size, size) < speckle
        arr[m] = np.clip(arr[m].astype(np.int32) + rs.randint(-40, 50, (m.sum(), 1)), 0, 255)
    return _save(Image.fromarray(arr), name)


def tex_stripes(name, c1, c2, n=8, size=512, vertical=True):
    im = Image.new("RGB", (size, size), rgb(c1))
    d = ImageDraw.Draw(im)
    s = size / n
    for i in range(1, n, 2):
        if vertical:
            d.rectangle([i * s, 0, (i + 1) * s, size], fill=rgb(c2))
        else:
            d.rectangle([0, i * s, size, (i + 1) * s], fill=rgb(c2))
    return _save(im, name)


def tex_gingham(name, c="#D93A3A", size=512, n=10):
    a = np.ones((size, size, 3), np.float32) * 255
    s = size // n
    band = ((np.arange(size) // s) % 2 == 0)
    col = np.array(rgb(c), np.float32)
    for mask, k in ((band[None, :] & ~band[:, None], 0.5), (band[:, None] & ~band[None, :], 0.5), (band[:, None] & band[None, :], 1.0)):
        a[mask] = a[mask] * (1 - k) + col * k
    return _save(Image.fromarray(a.astype(np.uint8)), name)


def tex_sign(name, lines, bg="#FFFFFF", fg="#222222", w=1024, h=512, font=FONT, border=None, size=None,
             outline=None, bg_img=None):
    im = Image.open(bg_img).convert("RGB").resize((w, h)) if bg_img else Image.new("RGB", (w, h), rgb(bg))
    d = ImageDraw.Draw(im)
    if border:
        d.rounded_rectangle([12, 12, w - 12, h - 12], radius=30, outline=rgb(border), width=18)
    if isinstance(lines, str):
        lines = [lines]
    fs = size or int(h * 0.72 / len(lines))
    f = ImageFont.truetype(font, fs)
    for i, ln in enumerate(lines):
        y = h * (i + 0.5) / len(lines) + fs * 0.06
        kw = dict(stroke_width=max(2, fs // 14), stroke_fill=rgb(outline)) if outline else {}
        d.text((w / 2, y), ln, fill=rgb(fg), font=f, anchor="mm", **kw)
    return _save(im, name)


# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------
def mat_image(name, path, scale=1.0, rough=0.6, bump=0.15, uv=False, emission=0.0, alpha=False, coat=0.0):
    """Image material. uv=False -> box-projected from object coords, `scale` metres per repeat."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; Lk = nt.links.new
    b = N["Principled BSDF"]
    b.inputs["Roughness"].default_value = rough
    b.inputs["Coat Weight"].default_value = coat
    t = N.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(path, check_existing=True)
    if not uv:
        tc = N.new("ShaderNodeTexCoord")
        mp = N.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (1 / scale,) * 3
        Lk(tc.outputs["Object"], mp.inputs[0]); Lk(mp.outputs[0], t.inputs[0])
        t.projection = "BOX"; t.projection_blend = 0.25
    Lk(t.outputs["Color"], b.inputs["Base Color"])
    if alpha:
        Lk(t.outputs["Alpha"], b.inputs["Alpha"])
    if emission:
        Lk(t.outputs["Color"], b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = emission
    if bump:
        bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = bump
        bp.inputs["Distance"].default_value = 0.02
        Lk(t.outputs["Color"], bp.inputs["Height"]); Lk(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def mat(name, color, rough=0.5, coat=0.1, emission=None, strength=0.0, metallic=0.0, transmission=0.0, alpha=1.0):
    m = lib.principled(name, color, rough, coat, metallic, emission, strength)
    b = m.node_tree.nodes["Principled BSDF"]
    if transmission:
        b.inputs["Transmission Weight"].default_value = transmission
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
    return m


def mat_emit(name, color, strength):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = C.hex2rgb(color)
    e.inputs["Strength"].default_value = strength
    nt.links.new(e.outputs[0], nt.nodes["Material Output"].inputs[0])
    return m


# ---------------------------------------------------------------------------
# Geometry
# ---------------------------------------------------------------------------
def box(name, dims, ctr, m, bev=0.04, coll=None, rot=(0, 0, 0)):
    return lib.block(name, dims, ctr, m, bev, coll, rot)


def plane(name, w, h, ctr, m, coll=None, rot=(90, 0, 0)):
    """UV-mapped (0..1) plane; default stands upright facing -Y."""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    v = [bm.verts.new((x * w / 2, y * h / 2, 0)) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    f = bm.faces.new(v)
    uvl = bm.loops.layers.uv.new("UVMap")
    for loop, uvc in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        loop[uvl].uv = uvc
    bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me)
    o.location = ctr
    o.rotation_euler = [math.radians(a) for a in rot]
    me.materials.append(m)
    (coll or bpy.context.scene.collection).objects.link(o)
    return o


def prim(kind, name, ctr, m, coll=None, rot=(0, 0, 0), scale=(1, 1, 1), smooth=True, **kw):
    getattr(bpy.ops.mesh, f"primitive_{kind}_add")(location=ctr, rotation=[math.radians(a) for a in rot], **kw)
    o = bpy.context.active_object
    o.name = name
    o.scale = scale
    if smooth:
        o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons))
    o.data.materials.append(m)
    lib.link(o, coll or bpy.context.scene.collection)
    return o


def tube(name, pts, radius, m, coll=None, cyclic=False):
    """Bevelled curve tube through points (water slides, cables)."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = radius
    cu.bevel_resolution = 6
    cu.use_fill_caps = True
    sp = cu.splines.new("NURBS")
    sp.points.add(len(pts) - 1)
    for p, co in zip(sp.points, pts):
        p.co = (*co, 1)
    sp.use_endpoint_u = True
    sp.order_u = 4
    sp.use_cyclic_u = cyclic
    o = bpy.data.objects.new(name, cu)
    cu.materials.append(m)
    (coll or bpy.context.scene.collection).objects.link(o)
    return o


def palm(name, base, h=7.0, lean=8, coll=None, seed=0):
    rng = random.Random(seed)
    trunk = mat("PalmTrunk", "#8A6A45", 0.8)
    leaf = mat("PalmLeaf", "#3FA34D", 0.55, 0.1)
    x, y, z = base
    segs = 7
    a = math.radians(lean)
    for i in range(segs):
        zz = z + (i + 0.5) * h / segs
        box(f"{name}_t{i}", (0.5 - i * 0.03, 0.5 - i * 0.03, h / segs * 0.96),
            (x + math.sin(a) * (zz - z) * 0.6, y, zz), trunk, 0.06, coll, rot=(0, lean * 0.6, 0))
    top = (x + math.sin(a) * h * 0.6, y, z + h)
    for k in range(7):
        ang = k * 360 / 7 + rng.uniform(-12, 12)
        r = math.radians(ang)
        box(f"{name}_f{k}", (2.6, 0.55, 0.08), (top[0] + math.cos(r) * 1.2, top[1] + math.sin(r) * 1.2, top[2] - 0.3),
            leaf, 0.03, coll, rot=(0, 22, ang))
    for k in range(3):
        prim("uv_sphere", f"{name}_c{k}", (top[0] + 0.25 * math.cos(k * 2.1), top[1] + 0.25 * math.sin(k * 2.1), top[2] - 0.35),
             mat("Coconut", "#6B4A2A", 0.6), coll, radius=0.22, segments=12, ring_count=8)


def tree(name, base, h=4.5, r=2.0, coll=None, seed=0, color="#4E9B47"):
    rng = random.Random(seed)
    x, y, z = base
    box(f"{name}_trunk", (0.45, 0.45, h * 0.6), (x, y, z + h * 0.3), mat("TreeTrunk", "#7A5A3C", 0.8), 0.06, coll)
    leaf = mat(f"Leaf_{color}", color, 0.6, 0.05)
    for k in range(6):
        s = rng.uniform(0.7, 1.1) * r
        box(f"{name}_l{k}", (s, s, s * 0.85),
            (x + rng.uniform(-0.6, 0.6) * r * 0.6, y + rng.uniform(-0.6, 0.6) * r * 0.6, z + h * 0.62 + rng.uniform(0, 0.5) * r),
            leaf, s * 0.25, coll, rot=(0, 0, rng.uniform(0, 90)))


def cloud(name, ctr, s=1.0, coll=None, seed=0):
    rng = random.Random(seed)
    m = mat("Cloud", "#FFFFFF", 0.9, 0.0)
    parts = []
    for k in range(6):
        d = rng.uniform(1.4, 2.4) * s
        parts.append(box(f"{name}_{k}", (d * 1.3, d, d * 0.8),
                         (ctr[0] + (k - 2.5) * 0.9 * s, ctr[1] + rng.uniform(-0.4, 0.4) * s, ctr[2] + rng.uniform(-0.3, 0.5) * s),
                         m, d * 0.35, coll))
    return parts


def house(name, base, w=7, d=6, h=4.5, wall="#F4D9B0", roof="#B4533F", coll=None, door="#3F7CAC", seed=0):
    x, y, z = base
    sid = tex_noise(f"siding_{wall[1:]}", wall, 0.08, 3, 256, seed)
    wm = mat_image(f"Wall_{wall}", sid, 2.0, 0.7, 0.05)
    box(f"{name}_body", (w, d, h), (x, y, z + h / 2), wm, 0.08, coll)
    rm = mat(f"Roof_{roof}", roof, 0.7)
    for s in (-1, 1):
        box(f"{name}_roof{s}", (w + 0.6, d * 0.62, 0.25), (x, y + s * d * 0.24, z + h + d * 0.2), rm, 0.06, coll,
            rot=(s * -35, 0, 0))
    box(f"{name}_door", (1.1, 0.12, 2.1), (x - w * 0.2, y - d / 2 - 0.02, z + 1.05), mat(f"Door_{door}", door, 0.5), 0.04, coll)
    gl = mat("WindowGlass", "#BFE3F5", 0.08, 0.3)
    fr = mat("WindowFrame", "#FFFFFF", 0.5)
    for wx in (w * 0.18, w * 0.38):
        box(f"{name}_wf{wx}", (1.3, 0.1, 1.2), (x + wx, y - d / 2 - 0.03, z + h * 0.55), fr, 0.03, coll)
        box(f"{name}_wg{wx}", (1.1, 0.12, 1.0), (x + wx, y - d / 2 - 0.04, z + h * 0.55), gl, 0.02, coll)


def bunting(name, p0, p1, n, colors, coll=None, sag=0.6, size=0.45):
    """String of triangle flags between two points; flags flap (see anim)."""
    flags = []
    cord = mat("Cord", "#EEEEEE", 0.6)
    pts = []
    for i in range(9):
        t = i / 8
        pts.append(tuple(p0[k] + (p1[k] - p0[k]) * t for k in range(3)))
        pts[-1] = (pts[-1][0], pts[-1][1], pts[-1][2] - sag * 4 * t * (1 - t))
    tube(f"{name}_cord", pts, 0.015, cord, coll)
    for i in range(n):
        t = (i + 0.5) / n
        pos = Vector([p0[k] + (p1[k] - p0[k]) * t for k in range(3)])
        pos.z -= sag * 4 * t * (1 - t)
        me = bpy.data.meshes.new(f"{name}_flag{i}")
        bm = bmesh.new()
        v = [bm.verts.new(c) for c in ((-size / 2, 0, 0), (size / 2, 0, 0), (0, 0, -size * 1.2))]
        bm.faces.new(v)
        bm.to_mesh(me); bm.free()
        o = bpy.data.objects.new(f"{name}_flag{i}", me)
        o.location = pos
        dirv = Vector(p1) - Vector(p0)
        o.rotation_euler = (0, 0, math.atan2(dirv.y, dirv.x))
        me.materials.append(mat(f"Flag_{colors[i % len(colors)]}", colors[i % len(colors)], 0.6))
        (coll or bpy.context.scene.collection).objects.link(o)
        sol = o.modifiers.new("Solid", "SOLIDIFY"); sol.thickness = 0.01
        flags.append(o)
    return flags


# ---------------------------------------------------------------------------
# World / sky
# ---------------------------------------------------------------------------
def sky_world(zenith="#5AA9F0", horizon="#CFEAFB", ground="#E9D7B9", strength=1.0, name="Sky"):
    w = bpy.data.worlds.new(name)
    w.use_nodes = True
    nt = w.node_tree; N = nt.nodes; Lk = nt.links.new
    bg = N["Background"]
    tc = N.new("ShaderNodeTexCoord")
    sep = N.new("ShaderNodeSeparateXYZ"); Lk(tc.outputs["Generated"], sep.inputs[0])
    ramp = N.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.elements[0].position, cr.elements[0].color = 0.42, C.hex2rgb(ground)
    cr.elements[1].position, cr.elements[1].color = 0.75, C.hex2rgb(zenith)
    e = cr.elements.new(0.5); e.color = C.hex2rgb(horizon)
    mr = N.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = -1, 1
    Lk(sep.outputs["Z"], mr.inputs["Value"])
    Lk(mr.outputs["Result"], ramp.inputs["Fac"])
    Lk(ramp.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = strength
    bpy.context.scene.world = w
    return w


def sun(name, color, strength, rot_deg, angle=4.0, coll=None):
    ld = bpy.data.lights.new(name, "SUN")
    ld.color = C.hex2rgb(color)[:3]
    ld.energy = strength
    ld.angle = math.radians(angle)
    o = bpy.data.objects.new(name, ld)
    o.rotation_euler = [math.radians(a) for a in rot_deg]
    (coll or bpy.context.scene.collection).objects.link(o)
    return o


def point(name, color, power, loc, radius=0.1, coll=None):
    ld = bpy.data.lights.new(name, "POINT")
    ld.color = C.hex2rgb(color)[:3]
    ld.energy = power
    ld.shadow_soft_size = radius
    o = bpy.data.objects.new(name, ld)
    o.location = loc
    (coll or bpy.context.scene.collection).objects.link(o)
    return o


# ---------------------------------------------------------------------------
# Animation (absolute frames; works for any shot range)
# ---------------------------------------------------------------------------
def _fcurve(target, path, index):
    idb = target.id_data
    full = path if target == idb else target.path_from_id(path)
    ad = idb.animation_data
    act = ad.action
    curves = []
    if hasattr(act, "layers") and act.layers:
        for layer in act.layers:
            for strip in layer.strips:
                cb = strip.channelbag(ad.action_slot)
                if cb:
                    curves.extend(cb.fcurves)
    else:
        curves = list(act.fcurves)
    for fc in curves:
        if fc.data_path == full and fc.array_index == max(index, 0):
            return fc
    raise KeyError(full)


def anim_sin(target, path, amp, period_s, index=-1, phase=0.0, base=None):
    """value(frame) = base + amp * sin(2π frame / (period*fps) + phase)."""
    cur = getattr(target, path)
    if base is None:
        base = cur[index] if index >= 0 else cur
    target.keyframe_insert(path, index=index, frame=1)
    fc = _fcurve(target, path, index)
    mod = fc.modifiers.new("FNGENERATOR")
    mod.function_type = "SIN"
    mod.amplitude = amp
    mod.phase_multiplier = 2 * math.pi / (period_s * C.FPS)
    mod.phase_offset = phase
    mod.value_offset = base
    return fc


def anim_linear(target, path, rate_per_s, index=-1):
    cur = getattr(target, path)
    v0 = cur[index] if index >= 0 else cur
    if index >= 0:
        getattr(target, path)[index] = v0
    target.keyframe_insert(path, index=index, frame=0)
    if index >= 0:
        getattr(target, path)[index] = v0 + rate_per_s
    else:
        setattr(target, path, v0 + rate_per_s)
    target.keyframe_insert(path, index=index, frame=C.FPS)
    fc = _fcurve(target, path, index)
    for k in fc.keyframe_points:
        k.interpolation = "LINEAR"
    fc.extrapolation = "LINEAR"
    return fc


def anim_noise(target, path, strength, scale_s, index=-1, seed=0):
    target.keyframe_insert(path, index=index, frame=1)
    fc = _fcurve(target, path, index)
    mod = fc.modifiers.new("NOISE")
    mod.strength = strength
    mod.scale = scale_s * C.FPS
    mod.phase = seed * 13.7
    return fc


def particles(name, emitter, inst, count, start, end, life, vel=(0, 0, 1.0), normal=0.0, rand=0.3,
              gravity=1.0, size=1.0, size_rand=0.3, brownian=0.0, rot=True):
    mod = emitter.modifiers.new(name, "PARTICLE_SYSTEM")
    ps = mod.particle_system.settings
    ps.count = count
    ps.frame_start, ps.frame_end = start, end
    ps.lifetime = life
    ps.emit_from = "FACE"
    ps.normal_factor = normal
    ps.object_align_factor = vel
    ps.factor_random = rand
    ps.effector_weights.gravity = gravity
    ps.brownian_factor = brownian
    ps.render_type = "OBJECT"
    ps.instance_object = inst
    ps.particle_size = size
    ps.size_random = size_rand
    ps.use_rotations = rot
    ps.rotation_factor_random = 1.0 if rot else 0.0
    ps.angular_velocity_mode = "RAND" if rot else "NONE"
    ps.angular_velocity_factor = 4.0
    emitter.show_instancer_for_render = False
    inst.location = (0, 0, -200)
    return ps


def collection(name, hide=False):
    c = lib.collection(name)
    c.hide_render = hide
    c.hide_viewport = hide
    return c


def save_place(name, cam_loc, cam_target, lens=35, fstop=2.8, still_frame=40, focus=None):
    """Store a default camera, save assets/places/<name>.blend, render previews/E_<name>.png."""
    cam = lib.camera(cam_loc, cam_target, lens=lens, fstop=fstop)
    cam.name = "CAM"
    if focus is not None:
        cam.data.dof.focus_distance = (Vector(focus) - Vector(cam_loc)).length
    s = lib.render_setup(preview=True)
    s.frame_start, s.frame_end = 1, 1200
    os.makedirs(C.PLACES, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(C.PLACES, name + ".blend"), compress=True)
    for f in range(1, still_frame + 1):     # step so particles simulate
        s.frame_set(f)
    s.cycles.samples = 24
    lib.render_still(os.path.join(C.PREVIEWS, f"E_{name}.png"))
    print("PLACE", name, "saved + rendered")
