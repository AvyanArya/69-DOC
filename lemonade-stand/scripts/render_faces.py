"""Phase C preview: every face (row 1) and its blink (row 2), driven through keyframes."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from PIL import Image, ImageDraw, ImageFont
import lib, faces
from lib import C
import character as ch

name = sys.argv[1] if len(sys.argv) > 1 else "HERO"
out = sys.argv[2] if len(sys.argv) > 2 else "C_hero_faces"
bpy.ops.wm.open_mainfile(filepath=C.CHARACTERS_BLEND)
rig = bpy.data.objects[name + "_rig"]
for o in bpy.context.scene.objects:
    top = o if o.parent is None else o.parent
    o.hide_render = top.name != rig.name or o.type == "ARMATURE"
hz = rig["layout"]["head_cz"] * rig.scale.z
lib.cyclorama(color="#2F5E68"); lib.world("#8FB8C4", 0.3)
lib.light_rig(subject=(0, 0, hz - 0.4))
lib.camera((-0.75, -3.6, hz + 0.1), (0, 0, hz - 0.12), lens=85)
s = lib.render_setup(preview=True, samples=40)
s.render.resolution_x = s.render.resolution_y = 520
s.render.resolution_percentage = 100

E = faces.EXPRESSIONS
for i, e in enumerate(E):
    ch.set_face(rig, e, i + 1)
    ch.set_face(rig, e, len(E) + i + 1)
rig["blink"] = 0; rig.keyframe_insert('["blink"]', frame=1)
rig["blink"] = 1; rig.keyframe_insert('["blink"]', frame=len(E) + 1)
ch._constant(rig, '["blink"]')

tiles = []
for f in range(1, 2 * len(E) + 1):
    s.frame_set(f)
    tiles.append(Image.open(lib.render_still(os.path.join(C.PREVIEWS, "tmp", f"{out}_{f}.png"))).convert("RGB"))
w, h = tiles[0].size
font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 30)
sheet = Image.new("RGB", (w * len(E), (h + 50) * 2), (24, 20, 18))
d = ImageDraw.Draw(sheet)
for i, im in enumerate(tiles):
    r, c = divmod(i, len(E))
    sheet.paste(im, (c * w, r * (h + 50)))
    d.text((c * w + w // 2, r * (h + 50) + h + 25), E[c].upper() + (" · BLINK" if r else ""), fill=(255, 230, 190), font=font, anchor="mm")
sheet.save(os.path.join(C.PREVIEWS, out + ".png")); print("WROTE", out)
