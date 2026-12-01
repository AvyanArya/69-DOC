"""Phase J/K: 2D overlay pass + encode.
Rendered shot frames (global frame numbers) -> upscale -> captions (word-synced, HUSS in yellow with pop)
-> impact starburst + flash + punch-in on every hit -> ffmpeg (H.264 + AAC) with audio/mix.wav.

usage: python scripts/composite.py [--preview] [--from F --to F] [--out path]
"""
import json, math, os, random, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import config as C

sys.path.insert(0, os.path.join(C.ROOT, "scripts"))
T = json.load(open(C.TIMING_JSON))
FPS = T["fps"]
SHORT = {"a", "an", "the", "in", "is", "at", "on", "my", "to", "i", "of", "for", "and", "out", "go", "one", "she", "i'm"}


def chunks():
    """Group words into 1-3 word caption chunks; every HUSS! alone."""
    out = []
    for L in T["lines"]:
        cur = []
        for w in L["words"]:
            if w.get("shout"):
                if cur:
                    out.append(cur); cur = []
                out.append([w]); continue
            cur.append(w)
            plain = w["w"].strip(".,!?").lower()
            if len(cur) == 3 or (plain not in SHORT and len(plain) > 3) or w["w"].endswith((".", "...")):
                out.append(cur); cur = []
        if cur:
            out.append(cur)
        out[-1][-1]["_line_end"] = L["end"]
    res = []
    for i, c in enumerate(out):
        start = c[0]["start"]
        nxt = out[i + 1][0]["start"] if i + 1 < len(out) else T["total"]
        end = min(nxt, c[-1].get("_line_end", nxt) + 0.35) if "_line_end" in c[-1] else nxt
        text = " ".join(w["w"] for w in c).upper().replace("...", "…")
        res.append(dict(text=text, start=start, end=end, shout=bool(c[0].get("shout"))))
    return res


CHUNKS = chunks()
HITS = [h["frame"] for h in T["hits"]]
FONT = C.CAPTION_FONT


def caption_layer(text, shout, W, H):
    size = int((260 if shout else 175) * W / 1080)
    f = ImageFont.truetype(FONT, size)
    stroke = int(C.CAPTION_OUTLINE_PX * W / 1080 * (1.25 if shout else 1.0))
    while True:
        bb = f.getbbox(text, stroke_width=stroke)
        if bb[2] - bb[0] <= W * 0.88 or size < 60:
            break
        size = int(size * 0.92); f = ImageFont.truetype(FONT, size)
    pad = stroke * 3
    w, h = bb[2] - bb[0] + pad * 2, bb[3] - bb[1] + pad * 2
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(sh).text((pad - bb[0] + stroke * 0.5, pad - bb[1] + stroke * 0.9), text, font=f, fill=(0, 0, 0, 150),
                            stroke_width=stroke, stroke_fill=(0, 0, 0, 150))
    sh = sh.filter(ImageFilter.GaussianBlur(stroke * 0.8))
    layer.alpha_composite(sh)
    fill = (255, 210, 31, 255) if shout else (255, 255, 255, 255)
    ImageDraw.Draw(layer).text((pad - bb[0], pad - bb[1]), text, font=f, fill=fill, stroke_width=stroke, stroke_fill=(0, 0, 0, 255))
    return layer


_cache = {}


def draw_caption(img, t, frame):
    W, H = img.size
    for c in CHUNKS:
        if c["start"] - 0.5 / FPS <= t < c["end"]:
            key = (c["text"], c["shout"], W)
            if key not in _cache:
                _cache[key] = caption_layer(c["text"], c["shout"], W, H)
            lay = _cache[key]
            k = int(round((t - c["start"]) * FPS))
            curve = [0.0, 0.75, 1.2, 1.05, 1.0] if c["shout"] else [0.7, 1.08, 1.0]
            s = curve[k] if 0 <= k < len(curve) else 1.0
            if s <= 0.01:
                return
            rot = 0
            if c["shout"]:
                rot = ((hash(c["text"] + str(c["start"])) % 11) - 5)
            lw, lh = max(1, int(lay.width * s)), max(1, int(lay.height * s))
            l2 = lay.resize((lw, lh), Image.BICUBIC)
            if rot:
                l2 = l2.rotate(rot, resample=Image.BICUBIC, expand=True)
            cy = int(H * C.CAPTION_Y_FRAC)
            img.alpha_composite(l2, (W // 2 - l2.width // 2, cy - l2.height // 2))
            return


def starburst(img, k, seed, center):
    """White impact strokes radiating from the action, 4 frames, fading."""
    W, H = img.size
    if k > 3:
        return
    rng = random.Random(seed)
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    alpha = [255, 220, 140, 70][k]
    grow = [0.0, 0.06, 0.12, 0.17][k]
    cx, cy = center[0] * W, center[1] * H
    for i in range(22):
        a = rng.uniform(0, 2 * math.pi)
        r0 = (rng.uniform(0.22, 0.30) + grow) * W
        r1 = r0 + rng.uniform(0.09, 0.2) * W
        wd = rng.uniform(0.010, 0.022) * W
        p0 = (cx + math.cos(a) * r0, cy + math.sin(a) * r0)
        p1 = (cx + math.cos(a) * r1, cy + math.sin(a) * r1)
        n = (-math.sin(a) * wd / 2, math.cos(a) * wd / 2)
        d.polygon([(p0[0] + n[0] * 0.2, p0[1] + n[1] * 0.2), (p1[0] + n[0], p1[1] + n[1]),
                   (p1[0] - n[0], p1[1] - n[1]), (p0[0] - n[0] * 0.2, p0[1] - n[1] * 0.2)], fill=(255, 255, 255, alpha))
    for i in range(6):        # little starburst sparks
        a = rng.uniform(0, 2 * math.pi)
        r = (0.18 + grow) * W
        x, y = cx + math.cos(a) * r, cy + math.sin(a) * r
        s = 0.018 * W
        d.polygon([(x, y - s), (x + s * 0.3, y), (x, y + s), (x - s * 0.3, y)], fill=(255, 245, 180, alpha))
    img.alpha_composite(lay)


_RANGES = None


def _ranges():
    global _RANGES
    if _RANGES is None:
        import shots          # needs bpy; only used for the still fallback
        _RANGES = shots.RANGES
    return _RANGES


def frame_path(f, stills=False):
    sh = os.path.join(C.RENDERS, "shots")
    for sid in sorted(os.listdir(sh)) if os.path.isdir(sh) else []:
        p = os.path.join(sh, sid, f"{f:05d}.png")
        if os.path.exists(p):
            return p
    if stills:                # animatic: contact-sheet still of the shot covering this frame
        for sid, (a, b) in _ranges().items():
            if a <= f <= b:
                p = os.path.join(C.PREVIEWS, "contact", f"{sid}.png")
                return p if os.path.exists(p) else None
    return None


def main():
    args = sys.argv[1:]
    preview = "--preview" in args
    W, H = (540, 960) if preview else (C.RES_X, C.RES_Y)
    f_from = int(args[args.index("--from") + 1]) if "--from" in args else 1
    f_to = int(args[args.index("--to") + 1]) if "--to" in args else T["total_frames"]
    out = args[args.index("--out") + 1] if "--out" in args else os.path.join(C.RENDERS, "preview.mp4" if preview else "final.mp4")
    ss = (f_from - 1) / FPS
    dur = (f_to - f_from + 1) / FPS
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
           "-i", "-", "-ss", f"{ss:.3f}", "-t", f"{dur:.3f}", "-i", os.path.join(C.AUDIO, "mix.wav"),
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    last = Image.new("RGB", (W, H), (0, 0, 0))
    missing = 0
    for f in range(f_from, f_to + 1):
        p = frame_path(f, stills="--stills" in args)
        if p:
            base = Image.open(p).convert("RGB").resize((W, H), Image.LANCZOS)
            last = base
        else:
            base = last; missing += 1
        # punch-in zoom on hits (decays over 5 frames)
        z = 1.0
        for h in HITS:
            k = f - h
            if 0 <= k < 5:
                z = max(z, [1.06, 1.045, 1.03, 1.015, 1.005][k])
        if z > 1.0:
            cw, chh = int(W / z), int(H / z)
            base = base.crop(((W - cw) // 2, (H - chh) // 2, (W - cw) // 2 + cw, (H - chh) // 2 + chh)).resize((W, H), Image.BICUBIC)
        img = base.convert("RGBA")
        for i, h in enumerate(HITS):
            k = f - h
            if 0 <= k <= 3:
                if k == 0:
                    img.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, 70)))
                starburst(img, k, i * 31, (0.5, 0.40))
        t = (f - 1) / FPS
        draw_caption(img, t, f)
        ff.stdin.write(img.convert("RGB").tobytes())
    ff.stdin.close()
    ff.wait()
    print("WROTE", out, "frames", f_to - f_from + 1, "missing", missing)


if __name__ == "__main__":
    main()
