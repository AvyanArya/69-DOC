"""P3 Grandma's kitchen -> assets/places/grandma_kitchen.blend"""
import math, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np
from PIL import Image, ImageDraw
import lib
from lib import C
import places_lib as P

lib.reset()
rng = random.Random(3)
G, MID, FAR, FG, ANIM, LIGHT = (P.collection(n) for n in ("GROUND", "MID", "FAR", "FG", "MOVING", "LIGHTS"))
W, BY, H = 9.0, 3.6, 4.2   # back wall at y=BY

floor = P.mat_image("KitchenFloor", P.tex_tiles("kitchen_floor", "#F2E6CF", "#C9704F", "#B7A58A", n=8, gw=4), 2.4, 0.5, 0.1, coat=0.2)
wall = P.mat_image("KitchenWall", P.tex_noise("kitchen_wall", "#F6E7C8", 0.06, 8, 512), 3.0, 0.85, 0.05)
splash = P.mat_image("Backsplash", P.tex_tiles("backsplash", "#DDF3EA", "#FFFFFF", "#9FB8AE", n=12, gw=5, var=0.06), 1.2, 0.2, 0.15, coat=0.4)
P.box("Floor", (W + 2, 10, 0.2), (0, 0, -0.1), floor, 0.0, G)
P.box("BackWall", (W + 1, 0.3, H), (0, BY + 0.15, H / 2), wall, 0.0, FAR)
P.box("LeftWall", (0.3, 9, H), (-W / 2, -0.5, H / 2), wall, 0.0, FAR)
P.box("RightWall", (0.3, 9, H), (W / 2, -0.5, H / 2), wall, 0.0, FAR)
P.box("Ceiling", (W + 1, 10, 0.2), (0, 0, H + 0.1), P.mat("CeilCream", "#B8AA92", 0.9), 0.0, FAR)

# --- counters, backsplash, cabinets, window --------------------------------------------------
cab = P.mat("CabCream", "#F3E9D2", 0.5, 0.15)
knob = P.mat("Brass", "#D9B45A", 0.25, 0.3, metallic=0.8)
counter = P.mat_image("Butcher", P.tex_wood("butcher", "#C8894D", planks=8), 1.2, 0.45, 0.1, coat=0.3)
P.box("SplashTiles", (W - 0.2, 0.05, 0.9), (0, BY - 0.02, 1.48), splash, 0.0, FAR)
for i, x in enumerate([-3.5, -2.5, -1.5, 1.5, 2.5]):
    P.box(f"Cab{i}", (0.96, 0.9, 0.95), (x, BY - 0.45, 0.48), cab, 0.05, FAR)
    P.box(f"Knob{i}", (0.1, 0.06, 0.1), (x + 0.3, BY - 0.92, 0.75), knob, 0.03, FAR)
    if i != 0:
        P.box(f"UpCab{i}", (0.96, 0.6, 0.9), (x, BY - 0.3, 2.85), cab, 0.05, FAR)
        P.box(f"UpKnob{i}", (0.08, 0.06, 0.08), (x + 0.3, BY - 0.62, 2.55), knob, 0.03, FAR)
P.box("Counter", (W - 0.2, 1.0, 0.1), (0, BY - 0.5, 1.0), counter, 0.02, FAR)
# window (left of centre) with lace curtain and morning sky outside
wf = P.mat("WinWhite", "#FFFFFF", 0.4)
for nm, dims, ctr in (("WinTop", (1.9, 0.15, 0.12), (-0.4, BY - 0.05, 3.24)), ("WinBot", (1.9, 0.15, 0.12), (-0.4, BY - 0.05, 1.86)),
                      ("WinL", (0.12, 0.15, 1.5), (-1.29, BY - 0.05, 2.55)), ("WinR", (0.12, 0.15, 1.5), (0.49, BY - 0.05, 2.55)),
                      ("WinMid", (0.06, 0.1, 1.4), (-0.4, BY - 0.04, 2.55)), ("WinMidH", (1.7, 0.1, 0.06), (-0.4, BY - 0.04, 2.55))):
    P.box(nm, dims, ctr, wf, 0.02, FAR)
P.plane("WinSky", 1.7, 1.3, (-0.4, BY - 0.015, 2.55), P.mat_emit("MorningSky", "#9CCBF2", 1.1), FAR)
for k in range(3):
    P.box(f"OutsideTree{k}", (0.5, 0.01, 0.5), (-0.9 + k * 0.45, BY - 0.02, 2.2 + (k % 2) * 0.25), P.mat("OutTree", "#6DBF5A", 0.8), 0.0, FAR)
lace = Image.new("RGBA", (512, 512), (0, 0, 0, 0)); dl = ImageDraw.Draw(lace)
for i in range(0, 512, 32):
    for j in range(0, 512, 32):
        dl.ellipse([i + 4, j + 4, i + 28, j + 28], outline=(255, 255, 255, 230), width=3)
        dl.ellipse([i + 12, j + 12, i + 20, j + 20], fill=(255, 255, 255, 200))
for i in range(0, 512, 24):
    dl.pieslice([i, 470, i + 24, 512], 0, 180, fill=(255, 255, 255, 240))
lace.save(os.path.join(C.TEXTURES, "lace.png"))
lace_m = P.mat_image("Lace", os.path.join(C.TEXTURES, "lace.png"), uv=True, rough=0.8, bump=0, alpha=True)
for s in (-1, 1):
    c = P.plane(f"Curtain{s}", 0.75, 1.3, (-0.4 + s * 0.5, BY - 0.12, 2.6), lace_m, ANIM)
    P.anim_sin(c, "rotation_euler", math.radians(5), 3.2 + s * 0.3, index=2, phase=s)
    P.anim_sin(c, "location", 0.03, 2.7, index=1, phase=s * 0.5)
P.box("Sill", (2.1, 0.45, 0.08), (-0.4, BY - 0.2, 1.8), P.mat("WinWhite", "#FFFFFF"), 0.02, FAR)
# cat on the windowsill (tail flicks)
catm = P.mat("CatGinger", "#E8913A", 0.6)
P.box("CatBody", (0.5, 0.3, 0.3), (-0.9, BY - 0.22, 2.0), catm, 0.1, ANIM)
P.box("CatHead", (0.26, 0.24, 0.24), (-1.15, BY - 0.25, 2.22), catm, 0.08, ANIM)
for s in (-1, 1):
    P.box(f"CatEar{s}", (0.07, 0.04, 0.09), (-1.15 + s * 0.08, BY - 0.25, 2.37), catm, 0.02, ANIM)
tailp = bpy.data.objects.new("CatTailPivot", None); tailp.location = (-0.65, BY - 0.22, 1.95); ANIM.objects.link(tailp)
tail = P.box("CatTail", (0.06, 0.06, 0.42), (-0.65, BY - 0.22, 2.16), catm, 0.03, ANIM)
tail.parent = tailp; tail.matrix_parent_inverse = tailp.matrix_world.inverted()
P.anim_sin(tailp, "rotation_euler", math.radians(28), 1.1, index=1)
# fridge with magnets
P.box("Fridge", (1.2, 1.0, 2.6), (3.6, BY - 0.6, 1.3), P.mat("FridgeMint", "#A8E3CF", 0.25, 0.4), 0.1, FAR)
P.box("FridgeHandle", (0.06, 0.08, 0.7), (3.15, BY - 1.13, 1.7), P.mat("Steel", "#D8DDE1", 0.2, 0.3, metallic=0.8), 0.02, FAR)
for i, c in enumerate(["#FF4D6D", "#FFC93C", "#2D8CFF", "#3CC26A"]):
    P.box(f"Magnet{i}", (0.14, 0.04, 0.14), (3.4 + (i % 2) * 0.35, BY - 1.12, 1.9 + (i // 2) * 0.35), P.mat(f"Mag{c}", c, 0.3), 0.03, FAR)
# cuckoo clock with swinging pendulum
wood = P.mat_image("DarkWood", P.tex_wood("dark_wood", "#8A5D36", planks=0), 1.5)
P.box("Cuckoo", (0.6, 0.3, 0.7), (1.8, BY - 0.05, 3.15) if False else (-3.0, BY - 0.05, 3.1), wood, 0.05, FAR)
for s in (-1, 1):
    P.box(f"CuckooRoof{s}", (0.45, 0.4, 0.06), (-3.0 + s * 0.17, BY - 0.08, 3.55), wood, 0.02, FAR, rot=(0, s * 35, 0))
P.prim("cylinder", "CuckooFace", (-3.0, BY - 0.22, 3.15), P.mat("CuckooFace", "#FFF6E3", 0.4), FAR, rot=(90, 0, 0), vertices=24, radius=0.18, depth=0.03)
pend = bpy.data.objects.new("Pendulum", None); pend.location = (-3.0, BY - 0.1, 2.75); ANIM.objects.link(pend)
rod = P.box("PendRod", (0.025, 0.02, 0.6), (-3.0, BY - 0.1, 2.45), knob, 0.008, ANIM)
bob = P.prim("cylinder", "PendBob", (-3.0, BY - 0.1, 2.12), knob, ANIM, rot=(90, 0, 0), vertices=20, radius=0.08, depth=0.02)
for o in (rod, bob):
    o.parent = pend; o.matrix_parent_inverse = pend.matrix_world.inverted()
P.anim_sin(pend, "rotation_euler", math.radians(14), 1.4, index=1)
# kettle on the counter + steam puffs
P.prim("uv_sphere", "Kettle", (1.5, BY - 0.5, 1.25), P.mat("KettleRed", "#E8453C", 0.25, 0.5), FAR, radius=0.24, scale=(1, 1, 0.85))
P.box("KettleSpout", (0.06, 0.06, 0.25), (1.75, BY - 0.5, 1.35), P.mat("KettleRed", "#E8453C"), 0.02, FAR, rot=(0, 45, 0))
steam_m = P.mat("Steam", "#FFFFFF", 0.9, 0.0, transmission=0.0, alpha=0.35)
for k in range(6):
    puff = P.prim("uv_sphere", f"Steam{k}", (1.85, BY - 0.5, 1.5), steam_m, ANIM, radius=0.09, segments=12, ring_count=8)
    period = 2.4
    puff.location.z = 1.5
    P.anim_sin(puff, "location", 0.35, period, index=2, phase=k * 2 * math.pi / 6, base=1.85)
    P.anim_sin(puff, "location", 0.08, period * 0.5, index=0, phase=k, base=1.9)
    for ax in range(3):
        P.anim_sin(puff, "scale", 0.45, period, index=ax, phase=k * 2 * math.pi / 6, base=1.0)

# --- MID: round table with gingham cloth, the sugar bag, chairs ------------------------------
ging = P.mat_image("Gingham", P.tex_gingham("gingham", "#D9423C"), 0.5, 0.8, 0.05)
P.prim("cylinder", "TableTop", (0, 0.4, 1.0), ging, MID, vertices=48, radius=1.25, depth=0.08)
P.prim("cylinder", "TableCloth", (0, 0.4, 0.86), ging, MID, vertices=48, radius=1.28, depth=0.24)
P.prim("cylinder", "TableLeg", (0, 0.4, 0.4), P.mat("DarkWoodPlain", "#7A5233", 0.5), MID, vertices=16, radius=0.12, depth=0.8)
P.prim("cylinder", "TableFoot", (0, 0.4, 0.04), P.mat("DarkWoodPlain", "#7A5233"), MID, vertices=24, radius=0.5, depth=0.08)
sugar = P.tex_sign("sugar_bag", ["SUGAR", "1 kg"], "#F7F2E8", "#2C5DAA", 512, 640, size=150, border="#2C5DAA")
sb = P.box("SugarBag", (0.36, 0.24, 0.48), (0, 0.4, 1.28), P.mat("SugarPaper", "#EDE6D6", 0.85), 0.04, MID)
P.plane("SugarLabel", 0.32, 0.40, (0, 0.275, 1.28), P.mat_image("SugarLabel", sugar, uv=True, rough=0.85, bump=0), MID)
P.box("SugarTop", (0.34, 0.2, 0.1), (0, 0.4, 1.56), P.mat("SugarPaper", "#EDE6D6", 0.85), 0.03, MID, rot=(10, 0, 0))
chair = P.mat_image("ChairWood", P.tex_wood("chair_wood", "#B9773F", planks=0), 1.0, 0.5, 0.1)
for s in (-1, 1):
    x = s * 1.9
    P.box(f"ChairSeat{s}", (0.8, 0.8, 0.1), (x, 0.4, 0.72), chair, 0.03, MID)
    P.box(f"ChairBack{s}", (0.1, 0.8, 1.0), (x + s * 0.4, 0.4, 1.25), chair, 0.03, MID)
    for dx in (-0.32, 0.32):
        for dy in (-0.32, 0.32):
            P.box(f"ChairLeg{s}{dx}{dy}", (0.08, 0.08, 0.7), (x + dx, 0.4 + dy, 0.35), chair, 0.02, MID)
# --- FG: fruit bowl + teapot on the near edge of the table ------------------------------------
P.prim("uv_sphere", "Bowl", (-0.75, -0.45, 1.1), P.mat("BowlBlue", "#4F86C6", 0.25, 0.5), FG, radius=0.28, scale=(1, 1, 0.45))
for k, (c, dx, dy) in enumerate([("#FF4D4D", -0.1, 0), ("#FF9F1C", 0.1, 0.05), ("#3CC26A", 0, -0.1), ("#F2EA1C", 0.05, 0.12)]):
    P.prim("uv_sphere", f"Fruit{k}", (-0.75 + dx, -0.45 + dy, 1.22), P.mat(f"Fruit{c}", c, 0.35, 0.3), FG, radius=0.1)
P.prim("uv_sphere", "Teapot", (0.8, -0.4, 1.2), P.mat("TeapotWhite", "#F8F4EC", 0.2, 0.6), FG, radius=0.22, scale=(1.1, 1, 0.9))
P.box("TeapotSpout", (0.06, 0.06, 0.22), (1.05, -0.4, 1.25), P.mat("TeapotWhite", "#F8F4EC"), 0.02, FG, rot=(0, 50, 0))
P.prim("cylinder", "Cup", (0.35, -0.6, 1.1), P.mat("TeapotWhite", "#F8F4EC"), FG, vertices=20, radius=0.08, depth=0.12)

# --- light: morning sun through the window + soft fill ------------------------------------------
P.sky_world("#BFD9F2", "#F6EBD8", "#E8D8BC", 0.35)
lib.area_light("WindowLight", "#FFE7C4", 420, 1.8, (-0.4, BY - 0.3, 2.6), (0.2, 0.0, 1.0), LIGHT)
P.sun("Sun", "#FFE2B8", 2.0, (55, 0, 160), coll=LIGHT)
lib.area_light("RoomFill", "#FFF0DC", 300, 4.0, (2.5, -4.0, 3.5), (0, 0.5, 1.2), LIGHT)
P.save_place("grandma_kitchen", (0.3, -5.2, 1.85), (0, 1.5, 1.55), lens=26, fstop=3.2, focus=(0, 0.4, 1.3))
