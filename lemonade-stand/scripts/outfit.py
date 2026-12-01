"""Roblox-shirt-template style clothing: each body block gets a cross-shaped region in one
texture atlas (top / R-F-L-B strip / bottom). Painters draw flat 2D details with Pillow,
then UVs on each block are pointed at its region.

Face names: F front(-Y)  B back(+Y)  L char-left(+X)  R char-right(-X)  T top  D bottom.
In every face rect: image-left = viewer's left when looking at that face, image-top = up.
"""
import math
import os
import random

import bpy
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import lib
from lib import C

PPM = 600          # texture pixels per metre
PAD = 24
ATLAS_W = 4096
BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def hexrgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def shade(rgb, f):
    return tuple(max(0, min(255, int(c * f))) for c in rgb)


# ---------------------------------------------------------------------------
# Layout
# ---------------------------------------------------------------------------
def cross_rects(dims, ox, oy):
    w, d, h = (int(round(v * PPM)) for v in dims)
    y_mid = oy + d
    rects = {
        "R": (ox, y_mid, ox + d, y_mid + h),
        "F": (ox + d, y_mid, ox + d + w, y_mid + h),
        "L": (ox + d + w, y_mid, ox + 2 * d + w, y_mid + h),
        "B": (ox + 2 * d + w, y_mid, ox + 2 * d + 2 * w, y_mid + h),
        "T": (ox + d, oy, ox + d + w, oy + d),
        "D": (ox + d, y_mid + h, ox + d + w, y_mid + h + d),
    }
    return rects, (2 * d + 2 * w, h + 2 * d)


def pack(parts):
    """parts: list of (name, dims). Returns {name: rects}, (W, H). Simple shelf packer."""
    out, x, y, shelf = {}, PAD, PAD, 0
    for name, dims in parts:
        _, (pw, ph) = cross_rects(dims, 0, 0)
        if x + pw + PAD > ATLAS_W:
            x, y, shelf = PAD, y + shelf + PAD, 0
        out[name] = cross_rects(dims, x, y)[0]
        x += pw + PAD
        shelf = max(shelf, ph)
    H = y + shelf + PAD
    return out, (ATLAS_W, H)


# ---------------------------------------------------------------------------
# UVs
# ---------------------------------------------------------------------------
def assign_uvs(obj, rects, size):
    me = obj.data
    W, H = size
    uv = me.uv_layers.get("UVMap") or me.uv_layers.new(name="UVMap")
    xs = [v.co.x for v in me.vertices]; ys = [v.co.y for v in me.vertices]; zs = [v.co.z for v in me.vertices]
    w, d, h = max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs)
    for poly in me.polygons:
        n = poly.normal
        a = max(range(3), key=lambda i: abs(n[i]))
        face = {(0, 1): "L", (0, -1): "R", (1, 1): "B", (1, -1): "F", (2, 1): "T", (2, -1): "D"}[(a, 1 if n[a] > 0 else -1)]
        x0, y0, x1, y1 = rects[face]
        for li in poly.loop_indices:
            x, y, z = me.vertices[me.loops[li].vertex_index].co
            if face == "F":   u, v = (x + w / 2) / w, (z + h / 2) / h
            elif face == "B": u, v = (w / 2 - x) / w, (z + h / 2) / h
            elif face == "L": u, v = (y + d / 2) / d, (z + h / 2) / h
            elif face == "R": u, v = (d / 2 - y) / d, (z + h / 2) / h
            elif face == "T": u, v = (x + w / 2) / w, (y + d / 2) / d
            else:             u, v = (x + w / 2) / w, (d / 2 - y) / d
            px = x0 + u * (x1 - x0)
            py = y1 - v * (y1 - y0)
            uv.data[li].uv = (px / W, 1 - py / H)


def attr_node(nt, name, kind="Color"):
    a = nt.nodes.new("ShaderNodeAttribute")
    a.attribute_type = "OBJECT"
    a.attribute_name = name
    return a.outputs[kind]


def atlas_material(name, color_path, bump_path, mask_path):
    """Atlas colour, then per-object tints: mask G -> colour*tint1, B -> colour*tint2, R -> skin."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    N, Lk = nt.nodes, nt.links.new
    bsdf = N["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.6
    bsdf.inputs["Coat Weight"].default_value = 0.06

    def img(path, noncolor=False):
        t = N.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(path, check_existing=True)
        t.interpolation = "Cubic"
        if noncolor:
            t.image.colorspace_settings.name = "Non-Color"
        return t

    tex, mtex = img(color_path), img(mask_path, True)
    sep = N.new("ShaderNodeSeparateColor"); Lk(mtex.outputs["Color"], sep.inputs[0])
    col = tex.outputs["Color"]
    for ch_i, tint in ((1, "tint1"), (2, "tint2")):
        mul = N.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"
        mul.inputs["Factor"].default_value = 1.0
        Lk(col, mul.inputs[6]); Lk(attr_node(nt, tint), mul.inputs[7])
        mix = N.new("ShaderNodeMix"); mix.data_type = "RGBA"
        Lk(sep.outputs[ch_i], mix.inputs["Factor"]); Lk(col, mix.inputs[6]); Lk(mul.outputs[2], mix.inputs[7])
        col = mix.outputs[2]
    mix = N.new("ShaderNodeMix"); mix.data_type = "RGBA"
    Lk(sep.outputs[0], mix.inputs["Factor"]); Lk(col, mix.inputs[6]); Lk(attr_node(nt, "skin"), mix.inputs[7])
    Lk(mix.outputs[2], bsdf.inputs["Base Color"])
    btex = img(bump_path, True)
    bump = N.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.35
    bump.inputs["Distance"].default_value = 0.004
    Lk(btex.outputs["Color"], bump.inputs["Height"])
    Lk(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m


# ---------------------------------------------------------------------------
# Canvas: draws colour + height + mask together.
# mask m: None (fixed colour), "skin", "t1", "t2", or an (r, g, b) tuple for partial blends.
# Tinted regions should be painted in light greys: the tint multiplies them.
# ---------------------------------------------------------------------------
MASKS = {None: (0, 0, 0), "skin": (255, 0, 0), "t1": (0, 255, 0), "t2": (0, 0, 255)}
GREY = (242, 242, 242)        # base for tinted garments
SEAM = (178, 178, 178)        # stitching / seams on tinted garments


class Canvas:
    def __init__(self, size, seed=1):
        self.size = size
        self.col = Image.new("RGB", size, (128, 128, 128))
        self.hgt = Image.new("L", size, 128)
        self.msk = Image.new("RGB", size, (0, 0, 0))
        self.dc = ImageDraw.Draw(self.col)
        self.dh = ImageDraw.Draw(self.hgt)
        self.dm = ImageDraw.Draw(self.msk)
        self.rng = random.Random(seed)

    @staticmethod
    def _m(m):
        return MASKS[m] if m is None or isinstance(m, str) else m

    def fill(self, rect, rgb, height=128, m=None):
        self.dc.rectangle(rect, fill=rgb)
        self.dh.rectangle(rect, fill=height)
        self.dm.rectangle(rect, fill=self._m(m))

    def poly(self, pts, rgb, height=150, outline=None, ow=0, m=None):
        self.dc.polygon(pts, fill=rgb, outline=outline, width=ow)
        self.dh.polygon(pts, fill=height)
        self.dm.polygon(pts, fill=self._m(m))

    def rect(self, r, rgb, height=150, outline=None, ow=0, radius=0, m=None):
        self.dc.rounded_rectangle(r, radius=radius, fill=rgb, outline=outline, width=ow)
        self.dh.rounded_rectangle(r, radius=radius, fill=height)
        self.dm.rounded_rectangle(r, radius=radius, fill=self._m(m))

    def ellipse(self, r, rgb, height=150, outline=None, ow=0, m=None):
        if rgb is not None:
            self.dc.ellipse(r, fill=rgb, outline=outline, width=ow)
            self.dh.ellipse(r, fill=height)
            self.dm.ellipse(r, fill=self._m(m))
        else:
            self.dc.ellipse(r, outline=outline, width=ow)
            self.dm.ellipse(r, outline=self._m(m), width=ow)

    def line(self, pts, rgb, width, height=100, m=None):
        self.dc.line(pts, fill=rgb, width=int(width), joint="curve")
        self.dh.line(pts, fill=height, width=int(width))
        self.dm.line(pts, fill=self._m(m), width=int(width))

    def stitch(self, p0, p1, rgb, dash=10, gap=7, width=3, m=None):
        """Dashed stitching line: darker colour + an indent in the height map."""
        (x0, y0), (x1, y1) = p0, p1
        L = math.hypot(x1 - x0, y1 - y0)
        if L == 0:
            return
        ux, uy = (x1 - x0) / L, (y1 - y0) / L
        t = 0
        while t < L:
            e = min(t + dash, L)
            seg = [(x0 + ux * t, y0 + uy * t), (x0 + ux * e, y0 + uy * e)]
            self.dc.line(seg, fill=rgb, width=width)
            self.dh.line(seg, fill=90, width=width + 1)
            self.dm.line(seg, fill=self._m(m), width=width)
            t += dash + gap

    def text(self, xy, s, rgb, size, anchor="mm", font=BOLD, m=None):
        f = ImageFont.truetype(font, size)
        self.dc.text(xy, s, fill=rgb, font=f, anchor=anchor)
        self.dh.text(xy, s, fill=165, font=f, anchor=anchor)
        self.dm.text(xy, s, fill=self._m(m), font=f, anchor=anchor)

    def fabric(self, strength=6, weave=2):
        """Subtle woven noise over everything (colour + height)."""
        W, H = self.size
        rs = np.random.RandomState(7)
        n = rs.normal(0, 1, (H, W)).astype(np.float32)
        yy, xx = np.mgrid[0:H, 0:W]
        wv = (np.sin(xx * math.pi / weave) * np.sin(yy * math.pi / weave)).astype(np.float32)
        col = np.asarray(self.col).astype(np.float32)
        col += (n[..., None] * strength * 0.5 + wv[..., None] * strength * 0.4)
        self.col = Image.fromarray(np.clip(col, 0, 255).astype(np.uint8))
        h = np.asarray(self.hgt).astype(np.float32) + n * 6 + wv * 10
        self.hgt = Image.fromarray(np.clip(h, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6))
        self.dc, self.dh = ImageDraw.Draw(self.col), ImageDraw.Draw(self.hgt)

    def save(self, color_path, bump_path, mask_path):
        os.makedirs(os.path.dirname(color_path), exist_ok=True)
        self.col.save(color_path)
        self.msk.save(mask_path)
        self.hgt.filter(ImageFilter.GaussianBlur(1.0)).save(bump_path)


def lemon(cv, cx, cy, r, rot=0):
    """Tiny lemon icon: yellow oval + nubs + green leaf."""
    yel, dark, leaf = (255, 244, 160), (150, 100, 10), (40, 150, 50)
    a = math.radians(rot)
    def P(dx, dy):
        return (cx + dx * math.cos(a) - dy * math.sin(a), cy + dx * math.sin(a) + dy * math.cos(a))
    pts = [P(r * 1.25 * math.cos(t), r * 0.9 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 24)]
    cv.poly(pts, yel, 150, outline=dark, ow=max(2, int(r * 0.22)))
    for s in (-1, 1):
        cv.ellipse([P(s * r * 1.35, 0)[0] - r * 0.22, P(s * r * 1.35, 0)[1] - r * 0.22,
                    P(s * r * 1.35, 0)[0] + r * 0.22, P(s * r * 1.35, 0)[1] + r * 0.22], yel, 150, outline=dark, ow=1)
    lp = [P(r * 0.2, -r * 0.8), P(r * 0.9, -r * 1.5), P(r * 1.1, -r * 0.8)]
    cv.poly(lp, leaf, 155)


# ---------------------------------------------------------------------------
# Hero outfit painter
# ---------------------------------------------------------------------------
HERO = dict(
    shirt=hexrgb("#F3F0E8"), shirt_line=hexrgb("#C9C2B4"), skin=hexrgb(C.HERO_SKIN),
    navy=hexrgb("#22325F"), navy_line=hexrgb("#7F8FBF"), tie=hexrgb("#FFE01A"), tie_dark=hexrgb("#C9A000"),
    belt=hexrgb("#5A3820"), buckle=hexrgb("#E8C35A"), sock=hexrgb("#F7F7F2"), sock_stripe=hexrgb("#FFE01A"),
    strap=hexrgb("#2F6FE0"), strap_dark=hexrgb("#1D4AA8"), watch=hexrgb("#E2B84C"),
)


def paint_hero(cv, regions, k=HERO, badge_side=-1):
    for name, R in regions.items():
        # background fill for the whole cross bounding box (bleed)
        xs = [r[0] for r in R.values()] + [r[2] for r in R.values()]
        ys = [r[1] for r in R.values()] + [r[3] for r in R.values()]
        base = {"torso": k["shirt"], "upper_arm": k["shirt"], "lower_arm": k["skin"],
                "upper_leg": k["navy"], "lower_leg": k["skin"], "badge": (250, 250, 248)}[name.split(".")[0]]
        skin = name.split(".")[0] in ("lower_arm", "lower_leg")
        cv.fill((min(xs) - PAD // 2, min(ys) - PAD // 2, max(xs) + PAD // 2, max(ys) + PAD // 2), base, m="skin" if skin else None)
        globals()["_hero_" + name.split(".")[0]](cv, R, k, name)


def _box(r):
    x0, y0, x1, y1 = r
    return x0, y0, x1, y1, x1 - x0, y1 - y0


def _hero_torso(cv, R, k, name):
    # --- belt + waistband (shirt tucked in) on all four sides
    for f in "RFLB":
        x0, y0, x1, y1, w, h = _box(R[f])
        cv.fill((x0, y1 - h * 0.13, x1, y1), k["navy"])
        cv.fill((x0, y1 - h * 0.16, x1, y1 - h * 0.075), k["belt"], 140)
        cv.stitch((x0, y1 - h * 0.165), (x1, y1 - h * 0.165), shade(k["shirt_line"], 0.9))
    x0, y0, x1, y1, w, h = _box(R["F"])
    cx = (x0 + x1) / 2
    # buckle
    cv.rect((cx - w * 0.07, y1 - h * 0.175, cx + w * 0.07, y1 - h * 0.06), k["buckle"], 170, outline=shade(k["buckle"], 0.7), ow=4, radius=6)
    cv.rect((cx - w * 0.035, y1 - h * 0.15, cx + w * 0.035, y1 - h * 0.085), k["belt"], 130)
    # button placket + buttons (shows below the tie tip)
    cv.stitch((cx - w * 0.045, y0 + h * 0.10), (cx - w * 0.045, y1 - h * 0.17), k["shirt_line"])
    cv.stitch((cx + w * 0.045, y0 + h * 0.10), (cx + w * 0.045, y1 - h * 0.17), k["shirt_line"])
    for t in (0.70, 0.79):
        cv.ellipse((cx - 7, y0 + h * t - 7, cx + 7, y0 + h * t + 7), (235, 232, 225), 160, outline=k["shirt_line"], ow=2)
    # breast pocket on character's LEFT chest (viewer's right) with lemon logo
    px0, py0 = cx + w * 0.14, y0 + h * 0.30
    pw, ph = w * 0.22, h * 0.20
    cv.rect((px0, py0, px0 + pw, py0 + ph), shade(k["shirt"], 0.97), 140, radius=4)
    cv.stitch((px0 + 4, py0 + 6), (px0 + pw - 4, py0 + 6), k["shirt_line"])
    cv.stitch((px0 + 4, py0 + 6), (px0 + 4, py0 + ph - 4), k["shirt_line"])
    cv.stitch((px0 + pw - 4, py0 + 6), (px0 + pw - 4, py0 + ph - 4), k["shirt_line"])
    cv.stitch((px0 + 4, py0 + ph - 4), (px0 + pw - 4, py0 + ph - 4), k["shirt_line"])
    lemon(cv, px0 + pw / 2, py0 + ph * 0.55, pw * 0.16, rot=-20)
    # pen in pocket
    cv.rect((px0 + pw * 0.72, py0 - h * 0.05, px0 + pw * 0.84, py0 + 4), (40, 60, 140), 170, radius=3)
    # collar points
    col_out = k["shirt_line"]
    for s in (-1, 1):
        pts = [(cx, y0 + h * 0.02), (cx + s * w * 0.20, y0), (cx + s * w * 0.17, y0 + h * 0.15), (cx + s * w * 0.03, y0 + h * 0.10)]
        cv.poly(pts, (250, 248, 243), 175, outline=col_out, ow=3)
    # tie: knot + blade with lemon print
    kw = w * 0.085
    cv.poly([(cx - kw, y0 + h * 0.03), (cx + kw, y0 + h * 0.03), (cx + kw * 0.7, y0 + h * 0.13), (cx - kw * 0.7, y0 + h * 0.13)],
            k["tie_dark"], 175)
    bw = w * 0.11
    blade = [(cx - kw * 0.7, y0 + h * 0.13), (cx + kw * 0.7, y0 + h * 0.13), (cx + bw, y0 + h * 0.58),
             (cx, y0 + h * 0.66), (cx - bw, y0 + h * 0.58)]
    cv.poly(blade, k["tie"], 170, outline=k["tie_dark"], ow=3)
    rng = random.Random(3)
    for i, (tx, ty) in enumerate([(0, 0.21), (-0.04, 0.31), (0.035, 0.38), (-0.03, 0.47), (0.03, 0.54)]):
        lemon(cv, cx + tx * w, y0 + h * ty, w * 0.026, rot=rng.uniform(-40, 40))
    # lanyard straps from collar down to badge (badge is a 3D card on the char's RIGHT chest)
    bx, by = cx - w * 0.27, y0 + h * 0.36
    for sx in (-0.16, -0.03):
        cv.line([(cx + sx * w, y0), (bx + (8 if sx > -0.1 else -8), by)], k["strap"], 14, 165)
    # side seams with stitching on R / L faces, hem stitching
    for f in "RL":
        x0, y0, x1, y1, w2, h2 = _box(R[f])
        cv.stitch(((x0 + x1) / 2, y0 + 4), ((x0 + x1) / 2, y1 - h2 * 0.17), k["shirt_line"])
    # back: yoke seam + lanyard strap round the neck
    x0, y0, x1, y1, w, h = _box(R["B"])
    cv.stitch((x0 + 6, y0 + h * 0.16), (x1 - 6, y0 + h * 0.16), k["shirt_line"])
    cv.stitch(((x0 + x1) / 2, y0 + h * 0.16), ((x0 + x1) / 2, y0 + h * 0.30), k["shirt_line"])
    # top: collar ring + strap
    x0, y0, x1, y1, w, h = _box(R["T"])
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    cv.ellipse((cx - w * 0.24, cy - h * 0.38, cx + w * 0.24, cy + h * 0.42), (250, 248, 243), 175, outline=k["shirt_line"], ow=3)
    cv.ellipse((cx - w * 0.30, cy - h * 0.45, cx + w * 0.30, cy + h * 0.48), None, 128, outline=k["strap"], ow=12)


def _hero_upper_arm(cv, R, k, name):
    for f in "RFLB":
        x0, y0, x1, y1, w, h = _box(R[f])
        cv.fill((x0, y1 - h * 0.14, x1, y1), shade(k["shirt"], 0.96), 150)  # rolled cuff
        cv.stitch((x0, y1 - h * 0.145), (x1, y1 - h * 0.145), k["shirt_line"])
        cv.stitch((x0, y1 - h * 0.04), (x1, y1 - h * 0.04), k["shirt_line"])
    # shoulder seam on the inner side
    inner = "R" if name.endswith(".L") else "L"
    x0, y0, x1, y1, w, h = _box(R[inner])
    cv.stitch(((x0 + x1) / 2, y0 + 4), ((x0 + x1) / 2, y1 - h * 0.16), k["shirt_line"])


def _hero_lower_arm(cv, R, k, name):
    if name.endswith(".L"):   # gold watch on the left wrist
        for f in "RFLB":
            x0, y0, x1, y1, w, h = _box(R[f])
            cv.fill((x0, y1 - h * 0.30, x1, y1 - h * 0.16), shade(k["watch"], 0.85), 160)
        x0, y0, x1, y1, w, h = _box(R["F"])
        cx = (x0 + x1) / 2
        cv.rect((cx - w * 0.22, y1 - h * 0.36, cx + w * 0.22, y1 - h * 0.10), k["watch"], 180, radius=8)
        cv.rect((cx - w * 0.15, y1 - h * 0.32, cx + w * 0.15, y1 - h * 0.14), (245, 245, 240), 170, radius=6)
        cv.line([(cx, y1 - h * 0.23), (cx, y1 - h * 0.29)], (30, 30, 30), 3)
        cv.line([(cx, y1 - h * 0.23), (cx + w * 0.07, y1 - h * 0.23)], (30, 30, 30), 3)


def _hero_upper_leg(cv, R, k, name):
    for f in "RFLB":
        x0, y0, x1, y1, w, h = _box(R[f])
        cv.fill((x0, y1 - h * 0.12, x1, y1), shade(k["navy"], 0.92), 145)  # hem band
        cv.stitch((x0, y1 - h * 0.125), (x1, y1 - h * 0.125), k["navy_line"])
        cv.stitch((x0, y1 - h * 0.035), (x1, y1 - h * 0.035), k["navy_line"])
    # fly seam on the inner front edge, slash pocket on the outer side
    x0, y0, x1, y1, w, h = _box(R["F"])
    inner_x = x0 + w * 0.06 if name.endswith(".L") else x1 - w * 0.06
    cv.stitch((inner_x, y0 + 4), (inner_x, y0 + h * 0.45), k["navy_line"])
    outer = "L" if name.endswith(".L") else "R"
    x0, y0, x1, y1, w, h = _box(R[outer])
    cv.stitch((x0 + w * 0.2, y0 + 6), (x0 + w * 0.6, y0 + h * 0.42), k["navy_line"])
    cv.stitch(((x0 + x1) / 2, y0 + h * 0.45), ((x0 + x1) / 2, y1 - h * 0.13), k["navy_line"])
    # back pocket
    x0, y0, x1, y1, w, h = _box(R["B"])
    pr = (x0 + w * 0.22, y0 + h * 0.08, x1 - w * 0.22, y0 + h * 0.42)
    cv.rect(pr, shade(k["navy"], 1.05), 145, radius=3)
    for a, b in [((pr[0], pr[1]), (pr[2], pr[1])), ((pr[0], pr[1]), (pr[0], pr[3])),
                 ((pr[2], pr[1]), (pr[2], pr[3])), ((pr[0], pr[3]), (pr[2], pr[3]))]:
        cv.stitch(a, b, k["navy_line"])


def _hero_lower_leg(cv, R, k, name):
    for f in "RFLB":
        x0, y0, x1, y1, w, h = _box(R[f])
        cv.fill((x0, y1 - h * 0.66, x1, y1), k["sock"], 140)
        cv.fill((x0, y1 - h * 0.66, x1, y1 - h * 0.61), shade(k["sock"], 0.92), 150)  # ribbed top
        for t in (0.55, 0.47):
            cv.fill((x0, y1 - h * t, x1, y1 - h * (t - 0.035)), k["sock_stripe"], 145)
    x0, y0, x1, y1, w, h = _box(R["D"])
    cv.fill((x0, y0, x1, y1), k["sock"])


def _hero_badge(cv, R, k, name):
    x0, y0, x1, y1, w, h = _box(R["F"])
    cv.rect((x0, y0, x1, y1), (252, 252, 250), 150)
    cv.fill((x0, y0, x1, y0 + h * 0.30), k["strap"], 155)
    cv.text(((x0 + x1) / 2, y0 + h * 0.155), "LEMON CO.", (255, 255, 255), int(h * 0.12))
    cv.rect((x0 + w * 0.10, y0 + h * 0.38, x0 + w * 0.42, y0 + h * 0.72), hexrgb("#9FC6F0"), 140, radius=4)
    cv.ellipse((x0 + w * 0.19, y0 + h * 0.43, x0 + w * 0.33, y0 + h * 0.56), k["skin"], 150)
    cv.text((x0 + w * 0.72, y0 + h * 0.55), "CEO", (20, 30, 60), int(h * 0.26))
    cv.fill((x0 + w * 0.10, y0 + h * 0.80, x1 - w * 0.10, y0 + h * 0.86), (200, 200, 200), 140)
    x0, y0, x1, y1, w, h = _box(R["B"])
    cv.fill((x0, y0, x1, y1), (235, 235, 232))


# ---------------------------------------------------------------------------
# Shared helpers for the extras
# ---------------------------------------------------------------------------
def _bbox(R):
    xs = [r[0] for r in R.values()] + [r[2] for r in R.values()]
    ys = [r[1] for r in R.values()] + [r[3] for r in R.values()]
    return (min(xs) - PAD // 2, min(ys) - PAD // 2, max(xs) + PAD // 2, max(ys) + PAD // 2)


def _sides(R, faces="RFLB"):
    for f in faces:
        yield f, _box(R[f])


def _hem(cv, R, frac, rgb=SEAM, m="t1", faces="RFLB", from_top=False):
    for f, (x0, y0, x1, y1, w, h) in _sides(R, faces):
        y = y0 + h * frac if from_top else y1 - h * frac
        cv.stitch((x0, y), (x1, y), rgb, m=m)


def _skin_all(cv, R):
    cv.fill(_bbox(R), (200, 160, 130), m="skin")


def _flower(cv, cx, cy, r, petal, centre=(255, 214, 90), leaf=(46, 140, 70), rot=0):
    a0 = math.radians(rot)
    for i in range(2):
        a = a0 + math.pi * 0.75 + i * 0.9
        cv.ellipse((cx + math.cos(a) * r * 1.3 - r * 0.55, cy + math.sin(a) * r * 1.3 - r * 0.35,
                    cx + math.cos(a) * r * 1.3 + r * 0.55, cy + math.sin(a) * r * 1.3 + r * 0.35), leaf, 150)
    for i in range(5):
        a = a0 + i * 2 * math.pi / 5
        px, py = cx + math.cos(a) * r * 0.62, cy + math.sin(a) * r * 0.62
        cv.ellipse((px - r * 0.5, py - r * 0.5, px + r * 0.5, py + r * 0.5), petal, 155)
    cv.ellipse((cx - r * 0.25, cy - r * 0.25, cx + r * 0.25, cy + r * 0.25), centre, 160)


def _scatter_flowers(cv, R, faces, density, seed, palette):
    rng = random.Random(seed)
    for f, (x0, y0, x1, y1, w, h) in _sides(R, faces):
        n = max(2, int(w * h * density / 10000))
        for _ in range(n):
            r = rng.uniform(16, 26)
            _flower(cv, rng.uniform(x0 + r, x1 - r), rng.uniform(y0 + r, y1 - r), r, rng.choice(palette),
                    rot=rng.uniform(0, 360))


def _dispatch(prefix, cv, regions, **kw):
    for name, R in regions.items():
        fn = globals().get(f"_{prefix}_{name.split('.')[0]}")
        if fn:
            fn(cv, R, name, **kw)


# ---------------------------------------------------------------------------
# Grandma: lilac cable-knit cardigan over a rose floral dress (fixed colours)
# ---------------------------------------------------------------------------
LILAC, LILAC_D = (186, 156, 214), (150, 118, 182)
ROSE, CREAM = (214, 120, 138), (250, 240, 222)


def _knit(cv, x0, y0, x1, y1):
    cv.fill((x0, y0, x1, y1), LILAC)
    w = x1 - x0
    n = max(2, int(w / 70))
    for i in range(n):
        cx = x0 + (i + 0.5) * w / n
        y = y0
        while y < y1:          # cable: little alternating rope twists
            cv.line([(cx - 9, y), (cx + 9, y + 14)], LILAC_D, 5, 110)
            cv.line([(cx + 9, y + 14), (cx - 9, y + 28)], LILAC_D, 5, 110)
            y += 28
        if i < n - 1:
            bx = x0 + (i + 1) * w / n
            cv.line([(bx, y0), (bx, y1)], shade(LILAC, 0.92), 3, 115)


def _ribbing(cv, x0, y0, x1, y1):
    cv.fill((x0, y0, x1, y1), LILAC_D)
    x = x0
    while x < x1:
        cv.line([(x, y0), (x, y1)], shade(LILAC_D, 0.85), 3, 110)
        x += 10


def _floral_dress(cv, x0, y0, x1, y1, seed=2):
    cv.fill((x0, y0, x1, y1), ROSE)
    rng = random.Random(seed)
    for _ in range(int((x1 - x0) * (y1 - y0) / 1800)):
        x, y = rng.uniform(x0 + 6, x1 - 6), rng.uniform(y0 + 6, y1 - 6)
        r = rng.uniform(5, 8)
        for i in range(5):
            a = i * 2 * math.pi / 5
            cv.ellipse((x + math.cos(a) * r - 4, y + math.sin(a) * r - 4, x + math.cos(a) * r + 4, y + math.sin(a) * r + 4),
                       CREAM, 150)
        cv.ellipse((x - 3, y - 3, x + 3, y + 3), (255, 214, 90), 155)


def paint_grandma(cv, regions):
    for name, R in regions.items():
        cv.fill(_bbox(R), LILAC)
    _dispatch("gma", cv, regions)


def _gma_torso(cv, R, name):
    for f, (x0, y0, x1, y1, w, h) in _sides(R):
        _knit(cv, x0, y0, x1, y1)
        _ribbing(cv, x0, y1 - h * 0.10, x1, y1)
    x0, y0, x1, y1, w, h = _box(R["F"])
    cx = (x0 + x1) / 2
    _floral_dress(cv, cx - w * 0.16, y0, cx + w * 0.16, y1)
    for s in (-1, 1):   # cardigan front edges with buttons
        ex = cx + s * w * 0.17
        cv.fill((ex - 9, y0, ex + 9, y1), LILAC_D, 140)
        if s > 0:
            for t in (0.25, 0.45, 0.65, 0.85):
                cv.ellipse((ex - 11, y0 + h * t - 11, ex + 11, y0 + h * t + 11), CREAM, 170, outline=(190, 170, 140), ow=2)
    # lace collar
    for s in (-1, 1):
        pts = [(cx, y0 + h * 0.02)] + [(cx + s * w * (0.04 + 0.03 * i), y0 + h * (0.07 if i % 2 else 0.11)) for i in range(5)] + [(cx + s * w * 0.17, y0)]
        cv.poly(pts, (255, 252, 246), 170, outline=(220, 210, 200), ow=2)
    x0, y0, x1, y1, w, h = _box(R["T"])
    _knit(cv, x0, y0, x1, y1)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    cv.ellipse((cx - w * 0.24, cy - h * 0.36, cx + w * 0.24, cy + h * 0.4), (255, 252, 246), 170)


def _gma_upper_arm(cv, R, name):
    for f, (x0, y0, x1, y1, w, h) in _sides(R, "RFLBT"):
        _knit(cv, x0, y0, x1, y1)


def _gma_lower_arm(cv, R, name):
    for f, (x0, y0, x1, y1, w, h) in _sides(R):
        _knit(cv, x0, y0, x1, y1)
        _ribbing(cv, x0, y1 - h * 0.28, x1, y1)
    x0, y0, x1, y1, w, h = _box(R["D"])
    cv.fill((x0, y0, x1, y1), LILAC_D)
    # a tissue tucked in the left sleeve
    if name.endswith(".L"):
        x0, y0, x1, y1, w, h = _box(R["F"])
        cv.poly([(x0 + w * 0.55, y1 - h * 0.3), (x0 + w * 0.85, y1 - h * 0.42), (x0 + w * 0.8, y1 - h * 0.22)], (255, 255, 255), 170)


def _gma_upper_leg(cv, R, name):
    for f, (x0, y0, x1, y1, w, h) in _sides(R, "RFLBTD"):
        _floral_dress(cv, x0, y0, x1, y1, seed=hash(name + f) % 100)
    for f, (x0, y0, x1, y1, w, h) in _sides(R):
        y = y1 - h * 0.07
        x = x0
        while x < x1:   # scalloped lace hem
            cv.ellipse((x, y - 6, x + 20, y + 14), (255, 252, 246), 160)
            x += 18


def _gma_lower_leg(cv, R, name):
    cv.fill(_bbox(R), (235, 200, 175), m=(225, 0, 0))   # skin through sheer stockings


# ---------------------------------------------------------------------------
# CROWD_A: swim trunks, bare chest with tan line
# ---------------------------------------------------------------------------
def paint_swim_trunks(cv, regions):
    _dispatch("trunks", cv, regions)


def _trunks_torso(cv, R, name):
    _skin_all(cv, R)
    for f, (x0, y0, x1, y1, w, h) in _sides(R):
        cv.fill((x0, y1 - h * 0.17, x1, y1 - h * 0.11), (255, 238, 220), m=(150, 0, 0))   # paler tan line
        cv.fill((x0, y1 - h * 0.11, x1, y1), GREY, m="t1")                               # waistband
        cv.stitch((x0, y1 - h * 0.095), (x1, y1 - h * 0.095), SEAM, m="t1")
    x0, y0, x1, y1, w, h = _box(R["F"])
    cx = (x0 + x1) / 2
    cv.ellipse((cx - 6, y0 + h * 0.68, cx + 6, y0 + h * 0.70 + 10), (120, 70, 50), 100, m=(140, 0, 0))   # belly button
    for s in (-1, 1):  # drawstring
        cv.line([(cx, y1 - h * 0.07), (cx + s * 14, y1 + 0 - h * 0.0)], (255, 255, 255), 5, 160)
    x0, y0, x1, y1, w, h = _box(R["D"])
    cv.fill((x0, y0, x1, y1), GREY, m="t1")


def _trunks_upper_arm(cv, R, name):
    _skin_all(cv, R)


def _trunks_lower_arm(cv, R, name):
    _skin_all(cv, R)


def _trunks_upper_leg(cv, R, name):
    cv.fill(_bbox(R), GREY, m="t1")
    outer = "L" if name.endswith(".L") else "R"
    x0, y0, x1, y1, w, h = _box(R[outer])
    cv.fill((x0 + w * 0.35, y0, x0 + w * 0.65, y1), GREY, m="t2")      # side stripe
    for f, (x0, y0, x1, y1, w, h) in _sides(R):
        cv.fill((x0, y1 - h * 0.22, x1, y1), shade(GREY, 0.93), m="t1")  # hem
        cv.stitch((x0, y1 - h * 0.22), (x1, y1 - h * 0.22), SEAM, m="t1")
    x0, y0, x1, y1, w, h = _box(R["F"])   # little palm print
    px, py = (x0 + x1) / 2, y0 + h * 0.42
    cv.line([(px, py + 30), (px + 4, py - 10)], (255, 255, 255), 6, 150)
    for a in range(0, 360, 72):
        cv.line([(px + 4, py - 10), (px + 4 + 26 * math.cos(math.radians(a)), py - 10 + 14 * math.sin(math.radians(a)))],
                (255, 255, 255), 6, 150)


def _trunks_lower_leg(cv, R, name):
    _skin_all(cv, R)


# ---------------------------------------------------------------------------
# CROWD_B: one-piece swimsuit (dots / stripes)
# ---------------------------------------------------------------------------
def paint_swimsuit_dots(cv, regions):
    _dispatch("suit", cv, regions, pattern="dots")


def paint_swimsuit_stripes(cv, regions):
    _dispatch("suit", cv, regions, pattern="stripes")


def _suit_pattern(cv, x0, y0, x1, y1, pattern):
    cv.fill((x0, y0, x1, y1), GREY, m="t1")
    if pattern == "dots":
        r, step = 11, 46
        y, row = y0 + step / 2, 0
        while y < y1:
            x = x0 + (step / 2 if row % 2 else step) / 1.0
            while x < x1:
                cv.ellipse((x - r, y - r, x + r, y + r), GREY, 150, m="t2")
                x += step
            y += step * 0.8; row += 1
    else:
        y, i = y0, 0
        while y < y1:
            if i % 2:
                cv.fill((x0, y, x1, min(y1, y + 30)), GREY, m="t2")
            y += 30; i += 1


def _suit_torso(cv, R, name, pattern):
    _skin_all(cv, R)
    for f, (x0, y0, x1, y1, w, h) in _sides(R):
        top = 0.22 if f in "FB" else 0.38
        _suit_pattern(cv, x0, y0 + h * top, x1, y1, pattern)
    for f in "FB":   # straps up to the shoulders
        x0, y0, x1, y1, w, h = _box(R[f])
        for sx in (0.18, 0.82):
            cv.fill((x0 + w * sx - 16, y0, x0 + w * sx + 16, y0 + h * 0.24), GREY, m="t1")
    x0, y0, x1, y1, w, h = _box(R["T"])
    for sx in (0.18, 0.82):
        cv.fill((x0 + w * sx - 16, y0, x0 + w * sx + 16, y1), GREY, m="t1")
    x0, y0, x1, y1, w, h = _box(R["D"])
    _suit_pattern(cv, x0, y0, x1, y1, pattern)


def _suit_upper_arm(cv, R, name, pattern):
    _skin_all(cv, R)


def _suit_lower_arm(cv, R, name, pattern):
    _skin_all(cv, R)


def _suit_upper_leg(cv, R, name, pattern):
    _skin_all(cv, R)
    for f, (x0, y0, x1, y1, w, h) in _sides(R, "RFLBT"):
        cut = 0.16 if f in "FB" else 0.06
        if f == "T":
            _suit_pattern(cv, x0, y0, x1, y1, pattern)
        else:
            _suit_pattern(cv, x0, y0, x1, y0 + h * cut, pattern)


def _suit_lower_leg(cv, R, name, pattern):
    _skin_all(cv, R)


# ---------------------------------------------------------------------------
# CROWD_C: Hawaiian shirt + cargo shorts (dad)
# ---------------------------------------------------------------------------
HAWAII_PETALS = [(255, 255, 255), (255, 214, 90), (255, 120, 150), (255, 160, 70)]


def paint_hawaiian(cv, regions):
    _dispatch("hawaii", cv, regions)


def _hawaii_torso(cv, R, name):
    cv.fill(_bbox(R), GREY, m="t1")
    _scatter_flowers(cv, R, "RFLBT", 2.0, 11, HAWAII_PETALS)
    x0, y0, x1, y1, w, h = _box(R["F"])
    cx = (x0 + x1) / 2
    cv.poly([(cx - w * 0.13, y0), (cx + w * 0.13, y0), (cx, y0 + h * 0.24)], (200, 160, 130), m="skin")  # open collar V
    for s in (-1, 1):
        cv.poly([(cx + s * w * 0.13, y0), (cx + s * w * 0.27, y0), (cx + s * w * 0.03, y0 + h * 0.26)], GREY, 170, m="t1")
        cv.stitch((cx + s * w * 0.13, y0), (cx + s * 2, y0 + h * 0.24), SEAM, m="t1")
    cv.stitch((cx, y0 + h * 0.25), (cx, y1), SEAM, m="t1")
    for t in (0.36, 0.52, 0.68, 0.84):
        cv.ellipse((cx + 10 - 8, y0 + h * t - 8, cx + 10 + 8, y0 + h * t + 8), (245, 235, 210), 170)
    _hem(cv, R, 0.04)


def _hawaii_upper_arm(cv, R, name):
    cv.fill(_bbox(R), GREY, m="t1")
    _scatter_flowers(cv, R, "RFLB", 2.0, hash(name) % 50, HAWAII_PETALS)
    for f, (x0, y0, x1, y1, w, h) in _sides(R):
        cv.fill((x0, y1 - h * 0.10, x1, y1), (200, 160, 130), m="skin")
        cv.fill((x0, y1 - h * 0.26, x1, y1 - h * 0.10), shade(GREY, 0.95), 150, m="t1")
        cv.stitch((x0, y1 - h * 0.255), (x1, y1 - h * 0.255), SEAM, m="t1")


def _hawaii_lower_arm(cv, R, name):
    _skin_all(cv, R)
    if name.endswith(".L"):   # cheap digital watch
        for f, (x0, y0, x1, y1, w, h) in _sides(R):
            cv.fill((x0, y1 - h * 0.30, x1, y1 - h * 0.17), (30, 30, 34), 160)


def _hawaii_upper_leg(cv, R, name):
    cv.fill(_bbox(R), GREY, m="t2")
    outer = "L" if name.endswith(".L") else "R"
    x0, y0, x1, y1, w, h = _box(R[outer])      # cargo pocket
    pr = (x0 + w * 0.12, y0 + h * 0.30, x1 - w * 0.12, y0 + h * 0.80)
    cv.rect(pr, shade(GREY, 0.96), 160, radius=6, m="t2")
    cv.rect((pr[0] - 4, pr[1] - 6, pr[2] + 4, pr[1] + 26), shade(GREY, 0.9), 170, radius=4, m="t2")
    for a, b in [((pr[0], pr[1]), (pr[0], pr[3])), ((pr[2], pr[1]), (pr[2], pr[3])), ((pr[0], pr[3]), (pr[2], pr[3]))]:
        cv.stitch(a, b, SEAM, m="t2")
    _hem(cv, R, 0.06, m="t2")
    x0, y0, x1, y1, w, h = _box(R["F"])
    ix = x0 + w * 0.08 if name.endswith(".L") else x1 - w * 0.08
    cv.stitch((ix, y0), (ix, y0 + h * 0.35), SEAM, m="t2")


def _hawaii_lower_leg(cv, R, name):
    _skin_all(cv, R)


# ---------------------------------------------------------------------------
# CROWD_D: tank top + board shorts (teen)
# ---------------------------------------------------------------------------
def paint_tank(cv, regions):
    _dispatch("tank", cv, regions)


def _tank_torso(cv, R, name):
    cv.fill(_bbox(R), GREY, m="t1")
    for f in "RL":                                 # armholes
        x0, y0, x1, y1, w, h = _box(R[f])
        cv.ellipse((x0 + w * 0.05, y0 - h * 0.25, x1 - w * 0.05, y0 + h * 0.36), (200, 160, 130), m="skin")
        cv.ellipse((x0 + w * 0.05, y0 - h * 0.25, x1 - w * 0.05, y0 + h * 0.36), None, outline=GREY, ow=12, m="t2")
    x0, y0, x1, y1, w, h = _box(R["T"])            # shoulders mostly bare
    cv.fill((x0, y0, x0 + w * 0.22, y1), (200, 160, 130), m="skin")
    cv.fill((x1 - w * 0.22, y0, x1, y1), (200, 160, 130), m="skin")
    for f in "FB":                                 # scoop neck
        x0, y0, x1, y1, w, h = _box(R[f])
        cx = (x0 + x1) / 2
        d = 0.16 if f == "F" else 0.07
        cv.ellipse((cx - w * 0.2, y0 - h * d, cx + w * 0.2, y0 + h * d), (200, 160, 130), m="skin")
        cv.ellipse((cx - w * 0.2, y0 - h * d, cx + w * 0.2, y0 + h * d), None, outline=GREY, ow=12, m="t2")
    x0, y0, x1, y1, w, h = _box(R["F"])
    cv.text(((x0 + x1) / 2, y0 + h * 0.55), "23", GREY, int(h * 0.36), m="t2")
    x0, y0, x1, y1, w, h = _box(R["B"])
    cv.text(((x0 + x1) / 2, y0 + h * 0.52), "23", GREY, int(h * 0.42), m="t2")
    _hem(cv, R, 0.05)


def _tank_upper_arm(cv, R, name):
    _skin_all(cv, R)


def _tank_lower_arm(cv, R, name):
    _skin_all(cv, R)
    if name.endswith(".R"):   # wristband
        for f, (x0, y0, x1, y1, w, h) in _sides(R):
            cv.fill((x0, y1 - h * 0.32, x1, y1 - h * 0.14), GREY, 160, m="t1")


def _tank_upper_leg(cv, R, name):
    cv.fill(_bbox(R), GREY, m="t2")
    outer = "L" if name.endswith(".L") else "R"
    x0, y0, x1, y1, w, h = _box(R[outer])
    cv.poly([(x0, y0), (x0 + w * 0.45, y0), (x1, y1), (x0 + w * 0.5, y1)], GREY, m="t1")   # side panel
    x0, y0, x1, y1, w, h = _box(R["F"])
    ix = x0 + w * 0.1 if name.endswith(".L") else x1 - w * 0.1
    for i in range(3):   # lace-up fly
        y = y0 + h * (0.06 + i * 0.07)
        cv.line([(ix - 12, y), (ix + 12, y + 16)], (255, 255, 255), 4, 150)
    _hem(cv, R, 0.07, m="t2")


def _tank_lower_leg(cv, R, name):
    _skin_all(cv, R)


# ---------------------------------------------------------------------------
# CROWD_E: little kid rash guard + swim shorts
# ---------------------------------------------------------------------------
def paint_rashguard(cv, regions):
    _dispatch("rash", cv, regions)


def _star(cv, cx, cy, r, rgb, m=None):
    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        rr = r if i % 2 == 0 else r * 0.45
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    cv.poly(pts, rgb, 165, m=m)


def _rash_torso(cv, R, name):
    cv.fill(_bbox(R), GREY, m="t1")
    for f, (x0, y0, x1, y1, w, h) in _sides(R, "RL"):
        cv.fill((x0 + w * 0.3, y0, x0 + w * 0.7, y1), GREY, m="t2")
    x0, y0, x1, y1, w, h = _box(R["F"])
    _star(cv, (x0 + x1) / 2, y0 + h * 0.45, w * 0.2, (255, 214, 60))
    cv.fill((x0, y0, x1, y0 + h * 0.06), GREY, m="t2")
    _hem(cv, R, 0.05)


def _rash_upper_arm(cv, R, name):
    cv.fill(_bbox(R), GREY, m="t1")
    for f, (x0, y0, x1, y1, w, h) in _sides(R):
        cv.fill((x0, y1 - h * 0.18, x1, y1), GREY, m="t2")


def _rash_lower_arm(cv, R, name):
    _skin_all(cv, R)


def _rash_upper_leg(cv, R, name):
    cv.fill(_bbox(R), GREY, m="t2")
    _hem(cv, R, 0.08, m="t2")


def _rash_lower_leg(cv, R, name):
    _skin_all(cv, R)
