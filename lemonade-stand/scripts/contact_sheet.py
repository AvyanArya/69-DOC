import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PIL import Image, ImageDraw, ImageFont
import config as C
d = os.path.join(C.PREVIEWS, "contact")
ids = sorted(f[:-4] for f in os.listdir(d) if f.endswith(".png"))
ims = [Image.open(os.path.join(d, i + ".png")).convert("RGB") for i in ids]
w, h = ims[0].size
cols = 7
rows = (len(ims) + cols - 1) // cols
sheet = Image.new("RGB", (cols * w, rows * (h + 34)), (20, 18, 16))
dr = ImageDraw.Draw(sheet)
f = ImageFont.truetype(os.path.join(C.FONTS, "LuckiestGuy-Regular.ttf"), 26)
for k, (i, im) in enumerate(zip(ids, ims)):
    r, c = divmod(k, cols)
    sheet.paste(im, (c * w, r * (h + 34)))
    dr.text((c * w + w // 2, r * (h + 34) + h + 17), i, fill=(255, 210, 31), font=f, anchor="mm")
sheet.save(os.path.join(C.PREVIEWS, "I_contact_sheet.png")); print(sheet.size)
