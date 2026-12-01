"""Phase D preview: cast line-up (row 1) + random crowd copies incl. sunburnt (row 2)."""
import math, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from PIL import Image, ImageDraw, ImageFont
import lib, crowd
from lib import C
import character as ch

bpy.ops.wm.open_mainfile(filepath=C.CHARACTERS_BLEND)
for o in bpy.context.scene.objects:       # hide templates
    o.hide_render = True
coll = lib.collection("LINEUP")
SP = 1.55

def row(entries):
    n = len(entries)
    rigs = []
    for i, (tmpl, label, colors, face, burnt) in enumerate(entries):
        x = (i - (n - 1) / 2) * SP
        arm = ch.copy_character(bpy.data.objects[tmpl + "_rig"], f"L{label}{i}", coll, colors, (x, 0, 0), rot_z=-14)
        if burnt:
            ch.sunburn(arm, 1.0)
        if face:
            ch.set_face(arm, face)
        rigs.append((arm, label))
    return rigs

def clear():
    for o in list(coll.objects):
        bpy.data.objects.remove(o)

lib.cyclorama(color="#2F5E68", width=40)
lib.world("#8FB8C4", 0.35)
lib.area_light("Key", C.KEY["color"], 9000, 14, (-6, -12, 9), (0, 0, 1.2))
lib.area_light("Rim", C.RIM["color"], 9000, 16, (0, 7, 7), (0, 0, 1.4))
lib.area_light("Fill", C.FILL["color"], 1600, 16, (8, -10, 2), (0, 0, 1.2))
s = lib.render_setup(preview=True, samples=64)
s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = 2700, 620, 100
font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 26)

rows = [
    [("HERO", "HERO", None, "smug", 0), ("GRANDMA", "GRANDMA", None, "serious", 0), ("MANNEQUIN", "MANNEQUIN", None, None, 0),
     ("CROWD_A", "A swim", None, "happy", 0), ("CROWD_B", "B suit dots", None, "happy", 0),
     ("CROWD_B2", "B suit stripes", None, "surprised", 0), ("CROWD_C", "C dad", None, "happy", 0),
     ("CROWD_D", "D teen", None, "smug", 0), ("CROWD_E", "E little kid", None, "awe", 0)],
]
rng = random.Random(7)
r2 = []
for i, t in enumerate(["CROWD_A", "CROWD_C", "CROWD_B", "CROWD_D", "CROWD_E", "CROWD_B2", "CROWD_A", "CROWD_C", "CROWD_D"]):
    burnt = i >= 6
    r2.append((t, "SUNBURNT" if burnt else "variant", crowd.random_colors(rng, t),
               "tired" if burnt else rng.choice(["happy", "awe", "surprised", "happy"]), burnt))
rows.append(r2)

out = []
for ri, entries in enumerate(rows):
    clear()
    rigs = row(entries)
    n = len(entries)
    cam = lib.camera((0, -38, 1.35), (0, 0, 1.12), lens=85)
    cam.data.sensor_fit = "HORIZONTAL"
    path = lib.render_still(os.path.join(C.PREVIEWS, "tmp", f"lineup_{ri}.png"))
    im = Image.open(path).convert("RGB")
    W, H = im.size
    canvas = Image.new("RGB", (W, H + 44), (24, 20, 18))
    canvas.paste(im, (0, 0))
    d = ImageDraw.Draw(canvas)
    for i, (_, label) in enumerate(rigs):
        x = W / 2 + (i - (n - 1) / 2) * SP / 15.2 * W
        d.text((x, H + 22), label, fill=(255, 230, 190), font=font, anchor="mm")
    out.append(canvas)
    bpy.data.objects.remove(cam)
sheet = Image.new("RGB", (out[0].width, sum(o.height for o in out)))
y = 0
for o in out:
    sheet.paste(o, (0, y)); y += o.height
sheet.save(os.path.join(C.PREVIEWS, "D_lineup.png")); print("WROTE D_lineup")
