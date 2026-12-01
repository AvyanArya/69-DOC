"""Render a character turnaround (+ rig test pose) into previews/.
usage: python scripts/render_turnaround.py HERO out_name"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Euler
from PIL import Image, ImageDraw, ImageFont
import lib
from lib import C

name = sys.argv[1] if len(sys.argv) > 1 else "HERO"
out = sys.argv[2] if len(sys.argv) > 2 else "A_hero_turnaround"
bpy.ops.wm.open_mainfile(filepath=C.CHARACTERS_BLEND)
for o in list(bpy.context.scene.objects):
    if o.type in ("CAMERA", "LIGHT") or o.name.startswith("Cyc"):
        bpy.data.objects.remove(o)
rig = bpy.data.objects[name + "_rig"]
for o in bpy.context.scene.objects:  # only this character visible
    top = o if o.parent is None else o.parent
    o.hide_render = top.name != rig.name or o.type == "ARMATURE"

lib.cyclorama(color="#2F5E68")
lib.world("#8FB8C4", 0.3)
lib.light_rig(subject=(0, 0, 1.2))
cam = lib.camera((0, -8.2, 1.35), (0, 0, 1.18), lens=85, fstop=None)
s = lib.render_setup(preview=True, samples=64)

def rig_test_pose(on):
    pb = rig.pose.bones
    for b in pb:
        b.rotation_mode = "XYZ"; b.rotation_euler = (0, 0, 0)
    if on:  # left: wave (arm out, forearm up); right: forearm raised for a slam; step forward
        D = math.radians
        pb["upper_arm.L"].rotation_euler = Euler((D(-10), 0, D(-95)))
        pb["lower_arm.L"].rotation_euler = Euler((0, 0, D(-70)))
        pb["thumb.L"].rotation_euler = Euler((0, 0, D(-30)))
        pb["upper_arm.R"].rotation_euler = Euler((D(-75), 0, D(10)))
        pb["lower_arm.R"].rotation_euler = Euler((D(-70), 0, 0))
        pb["head"].rotation_euler = Euler((D(-4), D(14), 0))
        pb["upper_leg.L"].rotation_euler = Euler((D(-28), 0, 0))
        pb["lower_leg.L"].rotation_euler = Euler((D(35), 0, 0))
        pb["upper_leg.R"].rotation_euler = Euler((D(10), 0, 0))

close = "--close" in sys.argv
if close:
    bpy.data.objects.remove(cam)
    cam = lib.camera((0, -4.6, 1.62), (0, 0, 1.42), lens=85)
views = [("FRONT", 0), ("3/4", -38), ("3/4 LEFT", 38), ("BACK", 180)] if close else [("FRONT", 0), ("3/4", -35), ("SIDE", -90), ("BACK", 180), ("3/4 BACK", 145), ("RIG TEST", -25)]
tiles = []
for label, deg in views:
    rig.rotation_euler = (0, 0, math.radians(deg))
    rig_test_pose(label == "RIG TEST")
    path = os.path.join(C.PREVIEWS, "tmp", f"{out}_{len(tiles)}.png")
    lib.render_still(path)
    tiles.append((label, path))

ims = [Image.open(p).convert("RGB") for _, p in tiles]
w, h = ims[0].size
sheet = Image.new("RGB", (w * len(ims), h + 70), (24, 20, 18))
try:
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 36)
except OSError:
    font = ImageFont.load_default()
d = ImageDraw.Draw(sheet)
for i, ((label, _), im) in enumerate(zip(tiles, ims)):
    sheet.paste(im, (i * w, 0))
    d.text((i * w + w // 2, h + 35), label, fill=(255, 230, 190), font=font, anchor="mm")
dst = os.path.join(C.PREVIEWS, out + ".png")
sheet.save(dst)
print("WROTE", dst)
