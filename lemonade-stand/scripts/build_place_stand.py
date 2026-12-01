"""P4 Lemonade stand street -> assets/places/stand_street.blend"""
import math, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import lib
from lib import C
import places_lib as P

lib.reset()
rng = random.Random(4)
G, MID, FAR, FG, ANIM, LIGHT = (P.collection(n) for n in ("GROUND", "MID", "FAR", "FG", "MOVING", "LIGHTS"))

# --- ground: sidewalk, kerb, asphalt road, far sidewalk, lawns -------------------------------
walk = P.mat_image("Sidewalk", P.tex_tiles("sidewalk", "#D9D2C5", None, "#A79F92", n=4, gw=5, stains=4, seed=7), 3.0, 0.75, 0.1)
asph = P.mat_image("Asphalt", P.tex_noise("asphalt", "#4A4A4F", 0.35, 3, 1024, 9, speckle=0.08), 3.0, 0.85, 0.3)
lawn = P.mat_image("Lawn", P.tex_noise("lawn", "#5DB04E", 0.4, 4, 512, 11), 2.0, 0.85, 0.3)
P.box("SidewalkNear", (80, 6, 0.2), (0, -1.5, -0.1), walk, 0.0, G)
P.box("Kerb", (80, 0.35, 0.18), (0, 1.6, 0.0), P.mat("Kerb", "#C9C2B6", 0.7), 0.04, G)
P.box("Road", (80, 8, 0.2), (0, 5.6, -0.12), asph, 0.0, G)
for i in range(-10, 11):
    P.box(f"RoadDash{i}", (1.8, 0.18, 0.02), (i * 4.0, 5.6, -0.015), P.mat("RoadPaint", "#F4F1E6", 0.6), 0.0, G)
P.box("SidewalkFar", (80, 2.6, 0.2), (0, 10.9, -0.08), walk, 0.0, G)
P.box("LawnFar", (80, 30, 0.2), (0, 27, -0.09), lawn, 0.0, G)
P.box("LawnNear", (80, 12, 0.2), (0, -10.5, -0.09), lawn, 0.0, G)

# --- MID: the lemonade stand ----------------------------------------------------------------
wood = P.mat_image("StandWood", P.tex_wood("stand_wood", "#D9A866", planks=5, seed=6), 1.2, 0.6, 0.2)
P.box("StandCounter", (2.6, 1.0, 1.15), (0, 0.2, 0.575), wood, 0.04, MID)
P.box("StandTop", (2.8, 1.2, 0.08), (0, 0.15, 1.19), wood, 0.02, MID)
sign = P.tex_sign("sign_lemonade", ["LEMONADE", "50¢"], "#FFF6D6", "#E8B400", 1024, 512, outline="#7A4A12", border="#7A4A12")
P.plane("StandSign", 2.2, 1.0, (0, -0.31, 0.62), P.mat_image("StandSign", sign, uv=True, rough=0.7, bump=0), MID)
for sx in (-1.25, 1.25):
    for sy in (-0.25, 0.65):
        P.box(f"StandPost{sx}{sy}", (0.12, 0.12, 2.6 if sy > 0 else 2.3), (sx, sy, 1.3 if sy > 0 else 1.15), wood, 0.02, MID)
aw = P.mat_image("Awning", P.tex_stripes("awning", "#FFE14D", "#FFFFFF", 10), 1.4, 0.65, 0.05)
P.box("AwningTop", (3.1, 1.6, 0.06), (0, 0.15, 2.45), aw, 0.02, MID, rot=(-12, 0, 0))
for i in range(12):        # scalloped fringe that flaps
    x = -1.43 + i * 0.26
    fr = P.prim("cylinder", f"Fringe{i}", (x, -0.62, 2.22), aw if i % 2 else P.mat("FringeY", "#FFE14D", 0.6), ANIM,
                rot=(90, 0, 0), vertices=16, radius=0.13, depth=0.02, smooth=False)
    P.anim_sin(fr, "rotation_euler", math.radians(12), 0.9 + (i % 3) * 0.1, index=0, phase=i * 0.8, base=math.radians(90))
P.prim("cylinder", "Pitcher", (-0.7, 0.15, 1.42), P.mat("PitcherLemon", "#FFF06A", 0.05, 0.3, transmission=0.55), MID, vertices=24, radius=0.17, depth=0.42)
for i in range(4):
    P.prim("cylinder", f"Cup{i}", (0.2 + i * 0.28, 0.0, 1.3), P.mat("CupWhite", "#FFFFFF", 0.4), MID, vertices=16, radius=0.07, depth=0.16)
for i in range(5):
    P.prim("uv_sphere", f"StandLemon{i}", (0.55 + rng.uniform(-0.3, 0.6), 0.45, 1.33), P.mat("Lemon", "#F2EA1C", 0.35, 0.3), MID,
           radius=0.1, scale=(1.3, 1, 1), segments=16, ring_count=10)
P.box("Stool", (0.5, 0.5, 0.6), (0, 1.2, 0.3), wood, 0.03, MID)

# --- FAR: houses, trees, mailboxes, slides on the horizon, clouds ----------------------------
house_cols = [("#F7D6A8", "#B4533F", "#3F7CAC"), ("#BFE3D0", "#5A6C8C", "#E8553B"), ("#F4C7D2", "#7A4E3A", "#3CC26A"),
              ("#CFE0F5", "#B4533F", "#FFC93C"), ("#FFF1C9", "#4F6D52", "#9B5DE5")]
for i, x in enumerate((-22, -11, 1, 13, 25)):
    wl, rf, dr = house_cols[i]
    P.house(f"House{i}", (x, 18 + rng.uniform(-1, 1.5), 0), 8, 6.5, 4.6, wl, rf, FAR, dr, seed=i)
for i, x in enumerate((-16.5, -5, 7.5, 19)):
    P.tree(f"Tree{i}", (x + rng.uniform(-1, 1), 15.5, 0), h=rng.uniform(4.5, 6), r=rng.uniform(1.8, 2.4), coll=FAR, seed=i)
for i, x in enumerate((-9, 3.5, 15)):
    P.box(f"Mailbox{i}", (0.4, 0.6, 0.4), (x, 12.6, 1.1), P.mat("MailRed", "#E8453C", 0.4, 0.3), 0.08, FAR)
    P.box(f"MailPost{i}", (0.1, 0.1, 0.95), (x, 12.6, 0.47), P.mat("DarkWoodPlain", "#7A5233"), 0.02, FAR)
for k, (c, pts) in enumerate([("#2D8CFF", [(-40, 75, 16), (-34, 72, 11), (-28, 76, 7), (-22, 72, 3)]),
                              ("#FFC93C", [(-26, 78, 18), (-20, 74, 13), (-16, 78, 9), (-10, 74, 5), (-6, 76, 2)]),
                              ("#FF4D4D", [(-46, 70, 12), (-41, 66, 7), (-36, 69, 3)])]):
    P.tube(f"FarSlide{k}", pts, 1.2, P.mat(f"FarSlide{c}", c, 0.3, 0.3), FAR)
P.box("FarTower", (5, 5, 20), (-28, 78, 10), P.mat("TowerWhite", "#F3F1EC"), 0.2, FAR)
for i in range(6):
    for o in P.cloud(f"Cloud{i}", (rng.uniform(-40, 40), rng.uniform(70, 90), rng.uniform(16, 28)), rng.uniform(2, 3), ANIM, seed=i):
        P.anim_linear(o, "location", 0.3, index=0)

# --- FG: picket fences + hedge edges near camera ------------------------------------------------
picket = P.mat("Picket", "#FAFAF5", 0.5, 0.15)
hedge = P.mat_image("Hedge", P.tex_noise("hedge", "#3E9A4A", 0.45, 5, 512, 8), 1.5, 0.8, 0.4)
for s in (-1, 1):
    for i in range(10):
        x = s * (3.4 + i * 0.45)
        P.box(f"Picket{s}_{i}", (0.16, 0.08, 1.1), (x, -5.0, 0.55), picket, 0.03, FG)
        P.box(f"PicketTip{s}_{i}", (0.11, 0.08, 0.11), (x, -5.0, 1.12), picket, 0.02, FG, rot=(0, 45, 0))
    P.box(f"PicketRail{s}", (4.6, 0.06, 0.1), (s * 5.4, -4.95, 0.75), picket, 0.02, FG)
    P.box(f"HedgeNear{s}", (5, 1.2, 1.3), (s * 6.0, -6.2, 0.65), hedge, 0.4, FG)

# --- MOVING: dust drifting along the road -----------------------------------------------------
dust_e = P.prim("plane", "DustEmitter", (-12, 3.5, 0.4), P.mat("Dust", "#FFFFFF"), ANIM, size=1.5, rot=(90, 0, 90))
mote = P.prim("ico_sphere", "DustMote", (0, 0, -200), P.mat("DustMote", "#E9D9B8", 0.9), ANIM, subdivisions=1, radius=0.02)
P.particles("Dust", dust_e, mote, 300, -300, 1400, 300, vel=(0, 0, 0), normal=1.2, rand=0.4, gravity=0.0, size=1.0, brownian=0.3)

# --- set dressing per shot (hidden) ----------------------------------------------------------
RIB = P.collection("SD_RIBBON", hide=True)
for sx in (-1.6, 1.6):
    P.box(f"RibbonPost{sx}", (0.1, 0.1, 1.2), (sx, -1.3, 0.6), P.mat("Steel", "#D8DDE1", 0.2, 0.3, metallic=0.8), 0.02, RIB)
P.box("Ribbon", (3.2, 0.03, 0.14), (0, -1.3, 1.05), P.mat("RibbonRed", "#E8333B", 0.35, 0.3), 0.01, RIB)
P.box("RibbonBow", (0.35, 0.1, 0.3), (0, -1.33, 1.05), P.mat("RibbonRed", "#E8333B"), 0.06, RIB)
op = P.tex_sign("grand_opening", "GRAND OPENING!", "#E8333B", "#FFFFFF", 1400, 300)
P.plane("OpeningBanner", 2.9, 0.62, (0, -0.55, 2.0), P.mat_image("Opening", op, uv=True, bump=0), RIB)
TW = P.collection("SD_TUMBLEWEED", hide=True)
twm = P.mat("Tumble", "#A57A45", 0.8)
tw = bpy.data.objects.new("Tumbleweed", None); tw.location = (-8, -1.0, 0.45); TW.objects.link(tw)
for k in range(14):
    a, b = rng.uniform(0, math.pi * 2), rng.uniform(0, math.pi * 2)
    pts = [(0.42 * math.cos(a + t) * math.cos(b + t * 0.7), 0.42 * math.sin(a + t) * math.cos(b), 0.42 * math.sin(b + t * 0.7))
           for t in [i * 0.5 for i in range(9)]]
    o = P.tube(f"TwTwig{k}", pts, 0.02, twm, TW)
    o.parent = tw
CASH = P.collection("SD_CASH", hide=True)
cash = P.tex_sign("cash_block", "$", "#7BC96F", "#2E6B2A", 256, 256, size=200)
cm = P.mat_image("Cash", cash, 0.35, 0.6, 0.05)
for i in range(46):
    lvl = int(math.sqrt(i))
    P.box(f"Cash{i}", (0.34, 0.22, 0.14), (rng.uniform(-1.0, 1.0) * (1 - lvl * 0.15), 0.1 + rng.uniform(-0.25, 0.25),
                                           1.3 + lvl * 0.13), cm, 0.02, CASH, rot=(0, 0, rng.uniform(-30, 30)))
CONF = P.collection("SD_CONFETTI", hide=True)
conf_e = P.prim("plane", "ConfettiEmitter", (0, -0.5, 4.2), P.mat("Dust", "#FFFFFF"), CONF, size=4)
for k, c in enumerate(["#FF4D6D", "#FFC93C", "#2EC4B6", "#2D8CFF", "#9B5DE5"]):
    piece = P.box(f"Confetti{k}", (0.06, 0.1, 0.005), (0, 0, -200), P.mat(f"Conf{c}", c, 0.4), 0.0, CONF)
conf_coll = bpy.data.collections.new("ConfettiPieces")
for k in range(5):
    conf_coll.objects.link(bpy.data.objects[f"Confetti{k}"])
ps = P.particles("Confetti", conf_e, bpy.data.objects["Confetti0"], 700, 1, 300, 140, vel=(0, 0, -0.3), normal=0, rand=1.0,
                 gravity=0.15, size=1.0, brownian=0.6)
ps.render_type = "COLLECTION"
ps.instance_collection = conf_coll

# --- light: default = late afternoon (Phase F adds noon / sunset presets) ----------------------
P.sky_world("#58A8EE", "#FCE3C0", "#E5D4B4", 1.0)
P.sun("Sun", "#FFD7A0", 4.0, (62, 0, -38), coll=LIGHT)
P.save_place("stand_street", (0.8, -7.5, 1.7), (0, 3, 1.6), lens=30, fstop=4.0, focus=(0, 0.2, 1.2))
