"""Flat painted Roblox-style faces (Pillow). Builds two atlases (eyes open / eyes closed),
one tile per expression, in a single row, so a shader can pick tile `face` and mix to the
blink atlas with `blink`.

Tile coordinates: x 0..1 left->right as seen from the FRONT, y 0..1 top->bottom.
"""
import math
import os

import numpy as np

from PIL import Image, ImageDraw, ImageFilter

EXPRESSIONS = ["happy", "serious", "surprised", "shout", "smug", "awe", "tired", "deadpan"]
FACE = {n: i for i, n in enumerate(EXPRESSIONS)}

SS = 2                      # supersampling
TILE_W, TILE_H = 768, 706   # head front is 0.74 x 0.68
INK = (34, 24, 24, 255)
MOUTH_IN = (122, 30, 42, 255)
TONGUE = (236, 104, 116, 255)
TEETH = (250, 248, 244, 255)
CHEEK = (238, 96, 104, 120)

EYE_L, EYE_R = (0.335, 0.50), (0.665, 0.50)   # viewer-left / viewer-right
EYE_RX, EYE_RY = 0.05, 0.083


class P:
    """Painter in tile-fraction coordinates on a supersampled RGBA canvas."""
    def __init__(self):
        self.W, self.H = TILE_W * SS, TILE_H * SS
        self.im = Image.new("RGBA", (self.W, self.H), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)

    def xy(self, x, y):
        return (x * self.W, y * self.H)

    def ell(self, cx, cy, rx, ry, fill, im=None):
        d = ImageDraw.Draw(im) if im else self.d
        d.ellipse([(cx - rx) * self.W, (cy - ry) * self.H, (cx + rx) * self.W, (cy + ry) * self.H], fill=fill)

    def poly(self, pts, fill, im=None):
        d = ImageDraw.Draw(im) if im else self.d
        d.polygon([self.xy(*p) for p in pts], fill=fill)

    def stroke(self, pts, width, fill=INK, im=None):
        """Thick line with round caps; width in tile-height fraction."""
        d = ImageDraw.Draw(im) if im else self.d
        w = width * self.H
        P_ = [self.xy(*p) for p in pts]
        d.line(P_, fill=fill, width=int(w), joint="curve")
        for (x, y) in (P_[0], P_[-1]):
            d.ellipse([x - w / 2, y - w / 2, x + w / 2, y + w / 2], fill=fill)

    def result(self):
        return self.im.resize((TILE_W, TILE_H), Image.LANCZOS)


def curve(p0, p1, bend, n=12):
    """Quadratic curve from p0 to p1; bend = perpendicular offset (tile fraction, +down)."""
    (x0, y0), (x1, y1) = p0, p1
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2 + bend
    return [((1 - t) ** 2 * x0 + 2 * (1 - t) * t * mx + t * t * x1,
             (1 - t) ** 2 * y0 + 2 * (1 - t) * t * my + t * t * y1) for t in [i / n for i in range(n + 1)]]


# ---------------------------------------------------------------------------
def eye(p, cx, cy, kind, closed, side):
    """side = -1 viewer-left eye, +1 viewer-right eye (inner corner is toward centre)."""
    rx, ry = EYE_RX, EYE_RY
    if kind in ("big", "sparkle"):
        rx, ry = rx * 1.22, ry * 1.22
    if closed:
        if kind in ("squint", "shout"):
            inner = -side
            p.stroke([(cx - rx * 1.2, cy + (0.01 if inner < 0 else -0.012)), (cx + rx * 1.2, cy + (0.01 if inner > 0 else -0.012))], 0.026)
        else:
            p.stroke(curve((cx - rx * 1.25, cy), (cx + rx * 1.25, cy), 0.03), 0.026)
        return
    layer = Image.new("RGBA", p.im.size, (0, 0, 0, 0))
    p.ell(cx, cy, rx, ry, INK, layer)
    # highlights
    p.ell(cx - rx * 0.30, cy - ry * 0.38, rx * 0.34, ry * 0.26, (255, 255, 255, 255), layer)
    if kind == "sparkle":
        p.ell(cx + rx * 0.35, cy + ry * 0.35, rx * 0.16, ry * 0.12, (255, 255, 255, 255), layer)
    # eyelids: erase above a lid line
    lid = None
    if kind == "squint":          # determined: lid slants down toward the inner corner
        lid = [(cx - rx * 1.5, cy - ry * 1.5), (cx + rx * 1.5, cy - ry * 1.5),
               (cx + rx * 1.5, cy - ry * (0.15 if side < 0 else 0.55)), (cx - rx * 1.5, cy - ry * (0.55 if side < 0 else 0.15))]
    elif kind == "shout":
        lid = [(cx - rx * 1.5, cy - ry * 1.5), (cx + rx * 1.5, cy - ry * 1.5),
               (cx + rx * 1.5, cy + ry * (0.15 if side < 0 else -0.45)), (cx - rx * 1.5, cy + ry * (-0.45 if side < 0 else 0.15))]
    elif kind == "half":
        lid = [(cx - rx * 1.5, cy - ry * 1.5), (cx + rx * 1.5, cy - ry * 1.5), (cx + rx * 1.5, cy - ry * 0.05), (cx - rx * 1.5, cy - ry * 0.05)]
    elif kind == "droop":
        lid = [(cx - rx * 1.5, cy - ry * 1.5), (cx + rx * 1.5, cy - ry * 1.5), (cx + rx * 1.5, cy + ry * 0.2), (cx - rx * 1.5, cy + ry * 0.2)]
    if lid:
        mask = Image.new("L", p.im.size, 255)
        ImageDraw.Draw(mask).polygon([p.xy(*q) for q in lid], fill=0)
        a = layer.getchannel("A")
        layer.putalpha(Image.fromarray(np.minimum(np.asarray(a), np.asarray(mask))))
        p.im.alpha_composite(layer)
        q2, q3 = lid[2], lid[3]          # lid line along the cut
        p.stroke([(q3[0] + rx * 0.4, q3[1]), (q2[0] - rx * 0.4, q2[1])], 0.018)
        return
    p.im.alpha_composite(layer)


def brows(p, inner, outer, lift=0.0, thick=0.042, arch=0.0, only=None):
    """inner/outer: y offsets (tile fraction, + = lower) relative to base brow height."""
    base = 0.355 - lift
    for side, (ex, _) in ((-1, EYE_L), (1, EYE_R)):
        if only is not None and only != side:
            continue
        i_x, o_x = ex - side * 0.055, ex + side * 0.075
        p0, p1 = (o_x, base + outer), (i_x, base + inner)
        p.stroke(curve(p0, p1, -arch), thick)


def cheeks(p):
    layer = Image.new("RGBA", p.im.size, (0, 0, 0, 0))
    for cx in (0.225, 0.775):
        p.ell(cx, 0.615, 0.062, 0.042, CHEEK, layer)
    layer = layer.filter(ImageFilter.GaussianBlur(6 * SS))
    p.im.alpha_composite(layer)


def mouth(p, kind):
    mx, my = 0.5, 0.705
    if kind == "smile_open":
        pts = curve((mx - 0.135, my - 0.03), (mx + 0.135, my - 0.03), 0.20, 20)
        p.poly(pts, MOUTH_IN)
        tongue = Image.new("RGBA", p.im.size, (0, 0, 0, 0))
        p.ell(mx, my + 0.085, 0.075, 0.05, TONGUE, tongue)
        clip = Image.new("L", p.im.size, 0)
        ImageDraw.Draw(clip).polygon([p.xy(*q) for q in pts], fill=255)
        tongue.putalpha(Image.fromarray(np.minimum(np.asarray(tongue.getchannel("A")), np.asarray(clip))))
        p.im.alpha_composite(tongue)
        p.poly([(mx - 0.118, my - 0.027), (mx + 0.118, my - 0.027), (mx + 0.10, my + 0.008), (mx - 0.10, my + 0.008)], TEETH)
        p.stroke(pts + [pts[0]], 0.016)
    elif kind == "flat":
        p.stroke(curve((mx - 0.065, my + 0.008), (mx + 0.065, my + 0.008), -0.012), 0.026)
    elif kind == "line":
        p.stroke([(mx - 0.055, my), (mx + 0.055, my)], 0.024)
    elif kind == "o":
        p.ell(mx, my + 0.01, 0.04, 0.055, INK)
        p.ell(mx, my + 0.01, 0.028, 0.042, MOUTH_IN)
    elif kind == "awe":
        p.ell(mx, my + 0.02, 0.052, 0.085, INK)
        p.ell(mx, my + 0.02, 0.040, 0.072, MOUTH_IN)
        p.ell(mx, my + 0.065, 0.030, 0.025, TONGUE)
    elif kind == "shout":
        k = 1.3
        top, bot = my - 0.07, my + 0.17
        pts = [(mx - 0.135 * k, top), (mx + 0.135 * k, top), (mx + 0.09 * k, bot), (mx - 0.09 * k, bot)]
        p.poly(pts, INK)
        inner = [(mx - 0.118 * k, top + 0.014), (mx + 0.118 * k, top + 0.014), (mx + 0.077 * k, bot - 0.014), (mx - 0.077 * k, bot - 0.014)]
        p.poly(inner, MOUTH_IN)
        p.poly([(mx - 0.114 * k, top + 0.016), (mx + 0.114 * k, top + 0.016), (mx + 0.104 * k, top + 0.055), (mx - 0.104 * k, top + 0.055)], TEETH)
        p.ell(mx, bot - 0.04, 0.07 * k, 0.035, TONGUE)
    elif kind == "smirk":
        p.stroke(curve((mx - 0.07, my + 0.012), (mx + 0.085, my - 0.035), 0.03), 0.026)
        p.stroke([(mx + 0.085, my - 0.035), (mx + 0.1, my - 0.05)], 0.02)
    elif kind == "wavy":
        pts = [(mx - 0.07 + 0.14 * t, my + 0.012 * math.sin(t * math.pi * 3)) for t in [i / 18 for i in range(19)]]
        p.stroke(pts, 0.024)


def glasses(p):
    for ex, ey in (EYE_L, EYE_R):
        cx, cy = ex, ey
        p.d.ellipse([(cx - 0.085) * p.W, (cy - 0.095) * p.H, (cx + 0.085) * p.W, (cy + 0.095) * p.H],
                    outline=(40, 30, 30, 255), width=int(0.017 * p.H))
    p.stroke([(EYE_L[0] + 0.085, 0.49), (EYE_R[0] - 0.085, 0.49)], 0.016)


SPEC = {
    #            eyes        brows(inner, outer, lift, arch)        mouth
    "happy":     ("normal",  dict(inner=-0.01, outer=0.0, arch=0.025),     "smile_open"),
    "serious":   ("squint",  dict(inner=0.045, outer=-0.025),              "flat"),
    "surprised": ("big",     dict(inner=-0.04, outer=-0.03, arch=0.03),    "o"),
    "shout":     ("shout",   dict(inner=0.07, outer=-0.04, thick=0.05),    "shout"),
    "smug":      ("half",    None,                                          "smirk"),
    "awe":       ("sparkle", dict(inner=-0.07, outer=-0.035, arch=0.02),   "awe"),
    "tired":     ("droop",   dict(inner=-0.02, outer=0.045),               "wavy"),
    "deadpan":   ("half",    dict(inner=0.02, outer=0.02),                 "line"),
}


def draw(expr, closed=False, with_glasses=False):
    p = P()
    cheeks(p)
    ek, bk, mk = SPEC[expr]
    for side, (cx, cy) in ((-1, EYE_L), (1, EYE_R)):
        eye(p, cx, cy, ek, closed, side)
    if bk is None:  # smug: one brow up (viewer-right), one flat
        brows(p, inner=-0.03, outer=-0.06, arch=0.02, only=1)
        brows(p, inner=0.02, outer=0.01, only=-1)
    else:
        brows(p, **bk)
    mouth(p, mk)
    if with_glasses:
        glasses(p)
    return p.result()


def build_atlases(out_dir, prefix="face", with_glasses=False):
    os.makedirs(out_dir, exist_ok=True)
    n = len(EXPRESSIONS)
    paths = []
    for closed in (False, True):
        atlas = Image.new("RGBA", (TILE_W * n, TILE_H), (0, 0, 0, 0))
        for i, e in enumerate(EXPRESSIONS):
            t = draw(e, closed, with_glasses)
            atlas.alpha_composite(t, (i * TILE_W, 0))
            if not closed:
                t.save(os.path.join(out_dir, f"{prefix}_{e}.png"))
        path = os.path.join(out_dir, f"{prefix}_atlas{'_blink' if closed else ''}.png")
        atlas.save(path)
        paths.append(path)
    return paths


def build_sunburn_mask(path):
    """White where sunglasses were (keeps original skin), black elsewhere (sunburnt)."""
    W, H = TILE_W, TILE_H
    im = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(im)
    for ex, ey in (EYE_L, EYE_R):
        d.rounded_rectangle([(ex - 0.15) * W, (ey - 0.115) * H, (ex + 0.15) * W, (ey + 0.10) * H],
                            radius=int(0.06 * W), fill=255)
    d.rectangle([EYE_L[0] * W, (EYE_L[1] - 0.06) * H, EYE_R[0] * W, (EYE_L[1] + 0.02) * H], fill=255)
    d.rectangle([0, (EYE_L[1] - 0.03) * H, W, (EYE_L[1] + 0.01) * H], fill=255)   # arms to the side
    im.filter(ImageFilter.GaussianBlur(4)).save(path)
