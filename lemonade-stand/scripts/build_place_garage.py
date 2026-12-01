"""P2 Garage HQ -> assets/places/garage_hq.blend"""
import math, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from PIL import Image, ImageDraw, ImageFont
import lib
from lib import C
import places_lib as P

lib.reset()
rng = random.Random(2)
G, MID, FAR, FG, ANIM, LIGHT = (P.collection(n) for n in ("GROUND", "MID", "FAR", "FG", "MOVING", "LIGHTS"))
W, D, H = 9.0, 9.0, 4.4      # room: x -4.5..4.5, y -4.5..4.5

# --- surfaces ---------------------------------------------------------------------------
floor = P.mat_image("GarageFloor", P.tex_tiles("garage_floor", "#9C958B", None, "#7E776E", n=3, gw=4, stains=10, seed=5), 4.0, 0.7, 0.15)
brick = P.mat_image("PaintedBrick", P.tex_brick("painted_brick", "#E9DCC6", "#CFC2AC"), 2.2, 0.8, 0.35)
ply = P.mat_image("Plywood", P.tex_wood("plywood", "#D2A66E", planks=3), 2.4, 0.65, 0.12)
P.box("Floor", (W + 2, D + 2, 0.2), (0, 0, -0.1), floor, 0.0, G)
P.box("BackWall", (W + 1, 0.3, H), (0, D / 2, H / 2), brick, 0.0, FAR)
P.box("RightWall", (0.3, D, H), (W / 2, 0, H / 2), ply, 0.0, FAR)
P.box("LeftWallA", (0.3, 2.8, H), (-W / 2, 3.1, H / 2), ply, 0.0, FAR)
P.box("LeftWallB", (0.3, 2.6, H), (-W / 2, -3.2, H / 2), ply, 0.0, FAR)
P.box("LeftWallTop", (0.3, 3.6, 1.6), (-W / 2, 0.0, H - 0.8), ply, 0.0, FAR)
P.box("Ceiling", (W + 1, D + 1, 0.2), (0, 0, H + 0.1), P.mat("CeilingDark", "#3B3430", 0.8), 0.0, FAR)
for x in (-2.5, 0, 2.5):
    P.box(f"Beam{x}", (0.25, D, 0.3), (x, 0, H - 0.15), P.mat_image("DarkWood", P.tex_wood("dark_wood", "#8A5D36", planks=0), 1.5), 0.03, FAR)

# roll-up door (left wall), half open, pre-dawn blue outside with a street-lamp glow
rollup = P.mat_image("RollUp", P.tex_stripes("rollup", "#C9CDD2", "#A7ADB4", 20, vertical=False), 2.0, 0.4, 0.3)
P.box("RollUpDoor", (0.12, 3.6, 1.4), (-W / 2 + 0.05, 0.0, H - 1.0 - 0.7 + 0.0), rollup, 0.02, FAR)
P.plane("Outside", 30, 14, (-12, 0, 4), P.mat_emit("PreDawn", "#26407A", 0.9), FAR, rot=(90, 0, 90))
P.prim("uv_sphere", "StreetLampGlow", (-10, -1.2, 4.2), P.mat_emit("StreetLamp", "#FFC877", 25.0), FAR, radius=0.25)
P.point("StreetLampLight", "#FFB866", 400, (-9.5, -1.2, 4.0), 0.3, LIGHT)

# --- whiteboard with rising chart ---------------------------------------------------------
im = Image.new("RGB", (1600, 1000), (250, 250, 247))
d = ImageDraw.Draw(im)
f = ImageFont.truetype(P.FONT, 110); f2 = ImageFont.truetype(P.FONT2, 52)
d.text((800, 95), "LEMON EMPIRE", fill=(30, 60, 160), font=f, anchor="mm")
d.line([(160, 880), (1460, 880)], fill=(40, 40, 40), width=10)
d.line([(160, 880), (160, 220)], fill=(40, 40, 40), width=10)
pts = [(200, 820), (420, 760), (560, 790), (780, 620), (950, 660), (1180, 420), (1380, 250)]
d.line(pts, fill=(30, 170, 70), width=22, joint="curve")
d.polygon([(1430, 200), (1330, 230), (1400, 300)], fill=(30, 170, 70))
for i, q in enumerate(("Q1", "Q2", "Q3", "Q4")):
    d.text((300 + i * 330, 930), q, fill=(60, 60, 60), font=f2, anchor="mm")
d.text((620, 470), "$$$", fill=(230, 60, 60), font=f, anchor="mm")
for i, (x, y, c) in enumerate([(1280, 700, (255, 236, 120)), (1420, 560, (255, 170, 200))]):
    d.rectangle([x - 70, y - 70, x + 70, y + 70], fill=c)
    d.text((x, y), ["SQUEEZE", "SELL"][i], fill=(40, 40, 40), font=ImageFont.truetype(P.FONT2, 30), anchor="mm")
im.save(os.path.join(C.TEXTURES, "whiteboard_chart.png"))
P.box("WBFrame", (3.4, 0.12, 2.2), (0, D / 2 - 0.2, 2.65), P.mat("Alu", "#C9CED3", 0.3, 0.2, metallic=0.7), 0.04, MID)
P.plane("WBChart", 3.2, 2.0, (0, D / 2 - 0.27, 2.65), P.mat_image("WBChart", os.path.join(C.TEXTURES, "whiteboard_chart.png"), uv=True, rough=0.25, bump=0), MID)

# --- wall clock (hands set per shot: ClockHour / ClockMin rotation Y) -----------------------
clk = Image.new("RGB", (512, 512), (255, 255, 255)); dc = ImageDraw.Draw(clk)
dc.ellipse([8, 8, 504, 504], outline=(30, 30, 30), width=22)
fn = ImageFont.truetype(P.FONT2, 64)
for h in range(1, 13):
    a = math.radians(h * 30)
    dc.text((256 + 185 * math.sin(a), 256 - 185 * math.cos(a)), str(h), fill=(30, 30, 30), font=fn, anchor="mm")
clk.save(os.path.join(C.TEXTURES, "clock_face.png"))
cx, cz = 2.9, 3.3
P.prim("cylinder", "ClockBody", (cx, D / 2 - 0.25, cz), P.mat("ClockRed", "#E8453C", 0.4, 0.3), MID, rot=(90, 0, 0), vertices=40, radius=0.55, depth=0.14)
P.plane("ClockFace", 0.98, 0.98, (cx, D / 2 - 0.33, cz), P.mat_image("ClockFace", os.path.join(C.TEXTURES, "clock_face.png"), uv=True, bump=0), MID)
hand = P.mat("ClockHand", "#1E1E1E", 0.4)
for nm, ln, wd in (("ClockHour", 0.26, 0.05), ("ClockMin", 0.4, 0.035)):
    piv = bpy.data.objects.new(nm, None); piv.location = (cx, D / 2 - 0.36, cz); MID.objects.link(piv)
    hb = P.box(nm + "_bar", (wd, 0.02, ln), (cx, D / 2 - 0.36, cz + ln / 2 - 0.04), hand, 0.01, MID)
    hb.parent = piv; hb.matrix_parent_inverse = piv.matrix_world.inverted()
bpy.data.objects["ClockHour"].rotation_euler = (0, math.radians(120), 0)    # 4:00
bpy.data.objects["ClockMin"].rotation_euler = (0, 0, 0)

# --- pegboard + tools, CEO door sign, string lights -------------------------------------------
peg = Image.new("RGB", (512, 512), (196, 160, 110)); dp = ImageDraw.Draw(peg)
for i in range(16):
    for j in range(16):
        dp.ellipse([i * 32 + 12, j * 32 + 12, i * 32 + 20, j * 32 + 20], fill=(90, 64, 40))
peg.save(os.path.join(C.TEXTURES, "pegboard.png"))
P.box("Pegboard", (0.08, 2.6, 1.6), (W / 2 - 0.2, 1.8, 2.4), P.mat_image("Pegboard", os.path.join(C.TEXTURES, "pegboard.png"), 0.8, 0.7, 0.2), 0.02, MID)
for i, (y, z, c, dims) in enumerate([(1.0, 2.6, "#E63946", (0.08, 0.12, 0.7)), (1.5, 2.2, "#2D8CFF", (0.08, 0.5, 0.12)),
                                     (2.1, 2.7, "#FFC93C", (0.08, 0.15, 0.6)), (2.6, 2.3, "#3A3A3A", (0.08, 0.35, 0.35))]):
    P.box(f"Tool{i}", dims, (W / 2 - 0.3, y, z), P.mat(f"Tool{c}", c, 0.4, 0.3), 0.03, MID)
ceo = P.tex_sign("sign_ceo", ["CEO", "OFFICE"], "#1E3A8A", "#FFD21F", 800, 500, border="#FFD21F")
P.plane("SignCEO", 1.3, 0.8, (-1.9, D / 2 - 0.17, 3.45), P.mat_image("CEOSign", ceo, uv=True, bump=0), MID)
P.tube("StringCord", [(-4.3, 4.2, 3.9), (-2, 2.5, 3.7), (0, 1.0, 3.9), (2, 0.0, 3.7), (4.3, -1, 3.9)], 0.012, P.mat("Cord", "#222222"), ANIM)
for k in range(3):
    m = P.mat_emit(f"Bulb{k}", "#FFD38A", 6.0)
    P.anim_noise(m.node_tree.nodes["Emission"].inputs["Strength"], "default_value", 3.0, 0.6, seed=k)
for i in range(14):
    t = i / 13
    x = -4.3 + 8.6 * t; y = 4.2 - 5.2 * t; z = 3.75 - 0.15 * math.sin(t * math.pi * 4)
    P.prim("uv_sphere", f"Bulb{i}", (x, y, z), bpy.data.materials[f"Bulb{i % 3}"], ANIM, radius=0.07, segments=12, ring_count=8)

# --- desk, juicer, lemons, fan -------------------------------------------------------------
desk_h = 1.15
P.box("DeskTop", (3.2, 1.4, 0.12), (0, 1.2, desk_h - 0.06), ply, 0.03, MID)
for sx in (-1.45, 1.45):
    for sy in (0.6, 1.8):
        P.box(f"DeskLeg{sx}{sy}", (0.12, 0.12, desk_h - 0.12), (sx, sy, (desk_h - 0.12) / 2), P.mat("DarkWood", "#8A5D36"), 0.02, MID)
lemon_m = P.mat("Lemon", "#F2EA1C", 0.35, 0.3)
lemon_half = P.mat("LemonHalf", "#FFF3A0", 0.5)
P.prim("cylinder", "JuicerBase", (-0.7, 1.2, desk_h + 0.08), P.mat("JuicerGreen", "#3CC26A", 0.3, 0.4), MID, vertices=24, radius=0.3, depth=0.16)
P.prim("cone", "JuicerCone", (-0.7, 1.2, desk_h + 0.26), P.mat("JuicerWhite", "#F5F5F5", 0.3, 0.3), MID, vertices=16, radius1=0.16, radius2=0.02, depth=0.22)
P.prim("cylinder", "Jug", (0.9, 1.35, desk_h + 0.25), P.mat("JugGlass", "#FFF3A0", 0.05, 0.2, transmission=0.7), MID, vertices=24, radius=0.17, depth=0.5)
def lemon(name, loc, coll, s=1.0):
    return P.prim("uv_sphere", name, loc, lemon_m, coll, radius=0.11 * s, segments=16, ring_count=10, scale=(1.3, 1, 1),
                  rot=(0, 0, rng.uniform(0, 180)))
for i in range(9):
    lemon(f"DeskLemon{i}", (rng.uniform(-1.4, 1.4), rng.uniform(0.7, 1.7), desk_h + 0.11), MID)
for i in range(5):
    P.prim("uv_sphere", f"LemonHalf{i}", (rng.uniform(-0.3, 0.5), rng.uniform(0.7, 1.0), desk_h + 0.02), lemon_half, MID,
           radius=0.11, segments=16, ring_count=10, scale=(1.3, 1, 0.45))
for i in range(22):
    lemon(f"FloorLemon{i}", (rng.uniform(-4, 4), rng.uniform(-3.5, 4), 0.11), MID)
# desk fan
P.prim("cylinder", "FanBase", (1.3, 1.6, desk_h + 0.03), P.mat("FanBlue", "#5AB4E8", 0.35, 0.3), MID, vertices=20, radius=0.18, depth=0.06)
P.box("FanNeck", (0.05, 0.05, 0.4), (1.3, 1.6, desk_h + 0.24), P.mat("FanBlue", "#5AB4E8"), 0.02, MID)
P.prim("torus", "FanCage", (1.3, 1.52, desk_h + 0.48), P.mat("Alu", "#C9CED3"), MID, rot=(90, 0, 0), major_radius=0.22, minor_radius=0.015)
rotor = bpy.data.objects.new("FanRotor", None); rotor.location = (1.3, 1.5, desk_h + 0.48); rotor.rotation_euler = (math.radians(90), 0, 0)
ANIM.objects.link(rotor)
for k in range(3):
    b = P.box(f"FanBlade{k}", (0.08, 0.36, 0.01), (0, 0, 0), P.mat("FanBlue", "#5AB4E8"), 0.004, ANIM, rot=(0, 15, k * 120))
    b.parent = rotor
    b.location = (0.1 * math.cos(math.radians(k * 120 + 90)), 0.1 * math.sin(math.radians(k * 120 + 90)), 0)
P.anim_linear(rotor, "rotation_euler", math.radians(1440), index=2)
# work light over the desk + dust motes in its cone
P.tube("WorkCable", [(0, 1.2, H), (0.05, 1.2, 3.6), (0, 1.2, 3.1)], 0.015, P.mat("Cord", "#222222"), FG)
P.prim("cone", "WorkShade", (0, 1.2, 3.05), P.mat("ShadeGreen", "#2E5E4E", 0.4, 0.3), FG, vertices=24, radius1=0.38, radius2=0.12, depth=0.3)
P.prim("uv_sphere", "WorkBulb", (0, 1.2, 2.88), P.mat_emit("WorkBulb", "#FFE2A8", 30.0), FG, radius=0.09)
P.point("WorkLight", "#FFD9A0", 380, (0, 1.2, 2.75), 0.25, LIGHT)
dust_e = P.prim("plane", "DustEmitter", (0, 1.2, 2.2), P.mat("Dust", "#FFFFFF"), ANIM, size=1.6)
mote = P.prim("ico_sphere", "Mote", (0, 0, -200), P.mat_emit("Mote", "#FFF1D0", 4.0), ANIM, subdivisions=1, radius=0.008)
P.particles("Dust", dust_e, mote, 260, -200, 1400, 400, vel=(0, 0, 0), normal=0, rand=0.05, gravity=0.0, size=1.0,
            brownian=0.15, rot=False)
# fly circling
fly_piv = bpy.data.objects.new("FlyPivot", None); fly_piv.location = (0.3, 1.0, 2.4); ANIM.objects.link(fly_piv)
fly = P.box("Fly", (0.04, 0.06, 0.03), (0.55, 0, 0), P.mat("FlyBlack", "#111111", 0.3), 0.01, ANIM)
fly.parent = fly_piv; fly.location = (0.55, 0, 0)
P.anim_linear(fly_piv, "rotation_euler", math.radians(300), index=2)
P.anim_sin(fly_piv, "location", 0.15, 0.7, index=2)

# --- FG: lemon crates (left) + cardboard boxes (right) ---------------------------------------
crate = P.mat_image("CrateWood", P.tex_wood("crate_wood", "#C99A5E", planks=4), 0.9, 0.7, 0.2)
for i, (x, y, z) in enumerate([(-2.6, -2.3, 0.3), (-2.0, -2.7, 0.3), (-2.4, -2.5, 0.9)]):
    P.box(f"Crate{i}", (0.9, 0.6, 0.6), (x, y, z), crate, 0.03, FG)
    for k in range(6):
        lemon(f"CrateLemon{i}_{k}", (x + rng.uniform(-0.3, 0.3), y + rng.uniform(-0.18, 0.18), z + 0.32), FG)
card = P.mat_image("Cardboard", P.tex_noise("cardboard", "#C49A6C", 0.12, 3, 512), 1.0, 0.8, 0.1)
for i, (x, y, z, s) in enumerate([(2.8, -2.4, 0.4, 0.8), (2.3, -2.9, 0.35, 0.7), (2.7, -2.5, 1.15, 0.7)]):
    P.box(f"Box{i}", (s, s * 0.8, s), (x, y, z), card, 0.03, FG, rot=(0, 0, rng.uniform(-10, 10)))

# --- light ------------------------------------------------------------------------------------
P.sky_world("#253A6B", "#3A4F80", "#2A2A33", 0.25)
P.point("FillWarm", "#FFC98A", 110, (2.5, -2.5, 3.5), 1.5, LIGHT)
lib.area_light("DoorBlue", "#6F9BFF", 260, 3.0, (-4.2, 0.0, 1.8), (1.0, 1.0, 1.2), LIGHT)
P.save_place("garage_hq", (0.6, -5.6, 1.7), (0, 2.5, 1.75), lens=26, fstop=3.2, focus=(0, 1.0, 1.4))
