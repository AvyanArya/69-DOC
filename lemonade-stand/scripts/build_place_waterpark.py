"""P1 Water park street ("SPLASH CITY") -> assets/places/waterpark_street.blend"""
import math, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import lib
import places_lib as P

lib.reset()
rng = random.Random(1)
G, MID, FAR, FG, ANIM = (P.collection(n) for n in ("GROUND", "MID", "FAR", "FG", "MOVING"))
LIGHT = P.collection("LIGHTS")

# --- ground: sun-bleached concrete tiles + planters ---------------------------------
pave = P.mat_image("Pavement", P.tex_tiles("pavement", "#F0D9B8", "#E8CFAA", "#C7AE8E", n=6, stains=6), 3.0, 0.75, 0.1)
P.box("Ground", (80, 80, 0.2), (0, 15, -0.1), pave, 0.0, G)

# --- MID: entrance gate ---------------------------------------------------------------
stripe = P.mat_image("PillarStripe", P.tex_stripes("pillar_stripes", "#FFFFFF", "#22B8E6", 10, vertical=False), 2.6, 0.45, 0.02)
for s in (-1, 1):
    P.box(f"Pillar{s}", (1.3, 1.3, 6.2), (s * 4.6, 8, 3.1), stripe, 0.12, MID)
    P.box(f"PillarCap{s}", (1.7, 1.7, 0.5), (s * 4.6, 8, 6.45), P.mat("GateYellow", "#FFC93C", 0.4, 0.3), 0.12, MID)
P.box("Arch", (11, 1.0, 1.6), (0, 8, 6.9), P.mat("ArchTeal", "#14A7C8", 0.4, 0.3), 0.18, MID)
sign = P.mat_image("SplashSign", P.tex_sign("sign_splash", "SPLASH CITY", "#FFC93C", "#FFFFFF", 1600, 360,
                                            outline="#E8553B", border="#FFFFFF"), uv=True, rough=0.4, bump=0)
P.plane("SignSplash", 9.4, 2.1, (0, 7.45, 6.9), sign, MID)
for i, x in enumerate((-2.4, 0, 2.4)):     # turnstiles
    P.box(f"Turnstile{i}", (0.5, 0.8, 1.1), (x, 8, 0.55), P.mat("Steel", "#BFC6CC", 0.3, 0.2, metallic=0.6), 0.06, MID)
# ticket booth
P.box("Booth", (2.6, 2.2, 2.8), (7.8, 6.8, 1.4), P.mat("BoothPink", "#FF7DA8", 0.45, 0.2), 0.12, MID)
P.box("BoothRoof", (3.2, 2.8, 0.35), (7.8, 6.8, 2.95), P.mat("GateYellow", "#FFC93C"), 0.1, MID)
P.box("BoothWin", (1.6, 0.1, 1.0), (7.8, 5.68, 1.8), P.mat("WindowGlass", "#BFE3F5", 0.08, 0.3), 0.03, MID)
tix = P.mat_image("TicketSign", P.tex_sign("sign_tickets", "TICKETS", "#FFFFFF", "#E8553B", 800, 220), uv=True, bump=0)
P.plane("SignTickets", 2.2, 0.6, (7.8, 5.62, 2.55), tix, MID)
# fence either side of the gate
fence = P.mat("FenceBlue", "#2C7BE5", 0.4, 0.2)
for s in (-1, 1):
    for i in range(9):
        P.box(f"FencePost{s}_{i}", (0.16, 0.16, 1.7), (s * (5.6 + i * 2.0), 8.6, 0.85), fence, 0.04, MID)
    for z in (0.6, 1.45):
        P.box(f"FenceRail{s}_{z}", (17.5, 0.1, 0.12), (s * 13.6, 8.6, z), fence, 0.03, MID)
# planters with palms near the gate
for s in (-1, 1):
    P.box(f"Planter{s}", (1.8, 1.8, 0.8), (s * 7.6, 3.2, 0.4), P.mat("PlanterWhite", "#F5EFE4", 0.6), 0.1, MID)
    P.palm(f"PalmNear{s}", (s * 7.6, 3.2, 0.8), h=6.5, lean=s * 10, coll=MID, seed=s + 5)

# --- FAR: water slides, tower, pool, lazy river, palms, sky ---------------------------
tower_m = P.mat("TowerWhite", "#F3F1EC", 0.5)
for x in (3.5, 8.5):
    for y in (22, 27):
        P.box(f"TowerLeg{x}_{y}", (0.4, 0.4, 13), (x, y, 6.5), tower_m, 0.05, FAR)
for z in (4.5, 9, 13):
    P.box(f"TowerDeck{z}", (6, 6, 0.4), (6, 24.5, z), P.mat("TowerDeck", "#FF8C42", 0.5), 0.08, FAR)
P.box("TowerRoof", (7, 7, 0.6), (6, 24.5, 15.5), P.mat("ArchTeal", "#14A7C8"), 0.2, FAR)
spiral = [(6 + 4.5 * math.cos(t), 24.5 + 4.5 * math.sin(t), 13 - t * 1.05) for t in [i * 0.45 for i in range(26)]]
P.tube("SlideYellow", spiral, 0.75, P.mat("SlideYellow", "#FFC93C", 0.25, 0.5), FAR)
P.tube("SlideBlue", [(3.5, 24.5, 13), (-2, 22, 11), (-7, 23, 8), (-11, 20, 5), (-9, 16, 2.5), (-6, 15, 1.2)], 0.8,
       P.mat("SlideBlue", "#2D8CFF", 0.25, 0.5), FAR)
P.tube("SlideRed", [(8.5, 24, 9), (13, 22, 7.5), (16, 25, 5.5), (19, 21, 3.5), (21, 17, 1.4)], 0.7,
       P.mat("SlideRed", "#FF4D4D", 0.25, 0.5), FAR)
water = P.mat("Water", "#1C8FCF", 0.16, 0.25)
pool = P.box("Pool", (14, 6, 0.3), (-6, 15.5, 0.12), water, 0.05, FAR)
river = P.prim("grid", "LazyRiver", (12, 14, 0.15), water, FAR, x_subdivisions=40, y_subdivisions=20, size=1, scale=(10, 5, 1))
for o in (river,):
    w = o.modifiers.new("Ripple", "WAVE"); w.height = 0.06; w.width = 0.6; w.speed = 0.04; w.narrowness = 1.2
P.box("RiverEdge", (11, 6.2, 0.25), (12, 14, -0.1), P.mat("PlanterWhite", "#F5EFE4"), 0.05, FAR)
ring_cols = ["#FF4D6D", "#FFC93C", "#2EC4B6", "#9B5DE5", "#FF8C42"]
for i in range(6):
    rx, ry = 8 + i * 1.6, 12.6 + (i % 2) * 2.6
    r = P.prim("torus", f"RiverRing{i}", (rx, ry, 0.3), P.mat(f"RingCol{i}", ring_cols[i % 5], 0.2, 0.5), ANIM,
               major_radius=0.55, minor_radius=0.2, major_segments=24, minor_segments=10)
    P.anim_sin(r, "location", 0.06, 1.6 + i * 0.13, index=2, phase=i)
    P.anim_linear(r, "location", 0.25, index=0)   # drifting along the river (slow)
for i, (x, y) in enumerate([(-16, 18), (-19, 13), (16, 26), (21, 20), (-3, 30), (12, 32), (-13, 30)]):
    P.palm(f"PalmFar{i}", (x, y, 0), h=rng.uniform(7, 10), lean=rng.uniform(-12, 12), coll=FAR, seed=i)
for i in range(7):
    c = P.cloud(f"Cloud{i}", (rng.uniform(-30, 30), rng.uniform(50, 70), rng.uniform(14, 26)), rng.uniform(1.6, 2.6), ANIM, seed=i)
    for o in c:
        P.anim_linear(o, "location", 0.25, index=0)
hedge = P.mat_image("Hedge", P.tex_noise("hedge", "#3E9A4A", 0.45, 5, 512, 8), 1.5, 0.8, 0.4)
P.box("HedgeBack", (90, 2.5, 2.6), (0, 36, 1.3), hedge, 0.6, FAR)
for i in range(14):
    P.palm(f"PalmBack{i}", (-40 + i * 6.2 + rng.uniform(-1, 1), 38 + rng.uniform(0, 3), 0), h=rng.uniform(8, 12),
           lean=rng.uniform(-10, 10), coll=FAR, seed=20 + i)
P.sky_world("#4FA6F2", "#D6F0FF", "#F1E4CF", 1.0)

# --- MOVING: bunting, gate flags, slide spray ------------------------------------------
cols = ["#FF4D6D", "#FFC93C", "#2EC4B6", "#2D8CFF", "#FF8C42"]
flags = P.bunting("BuntGate", (-4.6, 7.4, 5.9), (4.6, 7.4, 5.9), 14, cols, ANIM, sag=0.9)
flags += P.bunting("BuntL", (-4.6, 8.6, 5.5), (-22, 8.6, 3.5), 18, cols, ANIM, sag=0.5)
flags += P.bunting("BuntR", (4.6, 8.6, 5.5), (22, 8.6, 3.5), 18, cols, ANIM, sag=0.5)
for i, f in enumerate(flags):
    P.anim_sin(f, "rotation_euler", math.radians(16), 0.8 + (i % 5) * 0.07, index=0, phase=i * 0.7)
for s in (-1, 1):
    P.box(f"FlagPole{s}", (0.08, 0.08, 2.2), (s * 4.6, 8, 7.8), P.mat("Steel", "#BFC6CC"), 0.02, MID)
    fl = P.prim("grid", f"GateFlag{s}", (s * 4.6 + 0.75, 8, 8.4), P.mat("FlagRed", "#FF4D6D", 0.6), ANIM,
                rot=(90, 0, 0), x_subdivisions=16, y_subdivisions=8, size=1, scale=(0.75, 0.5, 1))
    wv = fl.modifiers.new("Flutter", "WAVE"); wv.use_y = False; wv.height = 0.12; wv.width = 0.5; wv.speed = 0.12
    wv.start_position_x = -0.75
spray_e = P.prim("plane", "SprayEmitter", (-6, 15, 1.3), P.mat("Water", "#25B6E8"), ANIM, size=0.6)
drop = P.prim("ico_sphere", "Droplet", (0, 0, -200), P.mat("Droplet", "#CFF2FF", 0.03, 0.5, transmission=0.6), ANIM,
              subdivisions=1, radius=0.07)
P.particles("Spray", spray_e, drop, 900, 1, 1400, 40, vel=(0, -0.6, 1.0), normal=4.5, rand=0.5, size=1.0)

# --- FG (close layer; shots may hide/move): lamp post, umbrella edge, palm frond -------
P.box("LampPole", (0.18, 0.18, 4.2), (-3.4, -4.6, 2.1), P.mat("LampGreen", "#2E5E4E", 0.4, 0.2), 0.04, FG)
P.prim("uv_sphere", "LampGlobe", (-3.4, -4.6, 4.4), P.mat_emit("LampGlow", "#FFE7B0", 3.0), FG, radius=0.32)
P.prim("cone", "Umbrella", (4.3, -5.0, 2.7), P.mat_image("UmbStripe", P.tex_stripes("umb", "#FF4D6D", "#FFFFFF", 12), 0.7, 0.5, 0),
       FG, vertices=24, radius1=1.9, radius2=0.05, depth=0.9)
P.box("UmbPole", (0.08, 0.08, 2.6), (4.3, -5.0, 1.3), P.mat("Steel", "#BFC6CC"), 0.02, FG)

# --- set dressing per shot (hidden by default) -------------------------------------------
SUN = P.collection("SD_SUN", hide=True)
sun_face = P.tex_sign("sun_face", [":D"], "#FFC229", "#7A3B00", 512, 512, size=300)
P.prim("uv_sphere", "GiantSun", (0, 20, 10), P.mat_image("SunFace", sun_face, uv=True, emission=0.9, bump=0), SUN,
       radius=3.2, segments=32, ring_count=16, rot=(90, 0, 0))
for k in range(12):
    a = k * 30
    P.box(f"SunRay{k}", (0.6, 0.3, 1.8), (4.3 * math.sin(math.radians(a)), 19.5, 10 + 4.3 * math.cos(math.radians(a))),
          P.mat_emit("SunRay", "#FFB000", 2.5), 0.1, SUN, rot=(0, a, 0))
P.box("Thermo", (0.6, 0.4, 4.2), (6, 6, 2.6), P.mat("ThermoWhite", "#FFFFFF", 0.3), 0.25, SUN)
P.box("ThermoRed", (0.25, 0.45, 3.4), (6, 5.95, 2.4), P.mat_emit("ThermoRed", "#FF2A2A", 2.0), 0.1, SUN)
CAL = P.collection("SD_CALENDAR", hide=True)
cal = P.tex_sign("calendar_wed", ["DECEMBER", "WEDNESDAY"], "#FFFFFF", "#E8553B", 1024, 1024, size=150, border="#333333")
P.box("CalBoard", (3.6, 0.3, 3.6), (0, 6.5, 3.4), P.mat("CalBack", "#E8553B", 0.5), 0.12, CAL)
P.plane("CalPage", 3.2, 3.2, (0, 6.33, 3.3), P.mat_image("CalPage", cal, uv=True, bump=0), CAL)
P.box("CalStand", (0.25, 0.25, 1.8), (0, 6.6, 0.9), P.mat("Steel", "#BFC6CC"), 0.03, CAL)
SLC = P.collection("SD_SLIDECLOUD", hide=True)
for k in range(5):     # cloud ladder tower
    P.box(f"SCtower{k}", (1.6, 1.6, 1.5), (-5, 40, 12 + k * 1.3), P.mat("Cloud", "#FFFFFF"), 0.55, SLC)
for k in range(12):    # chute swooping down to the right
    t = k / 11
    P.box(f"SCchute{k}", (1.7, 1.7, 1.2), (-4 + t * 10, 40, 18 - 7 * t + 2.5 * math.sin(t * math.pi) * -0.3), P.mat("Cloud", "#FFFFFF"),
          0.55, SLC)
CLOSED = P.collection("SD_CLOSED", hide=True)
shutter = P.mat_image("Shutter", P.tex_stripes("shutter", "#C9CDD2", "#AEB3B9", 24, vertical=False), 3.0, 0.4, 0.2)
P.box("GateShutter", (8.0, 0.2, 6.0), (0, 7.9, 3.0), shutter, 0.03, CLOSED)
closed = P.tex_sign("sign_closed", "CLOSED", "#E8333B", "#FFFFFF", 1024, 400, border="#FFFFFF")
P.plane("SignClosed", 3.6, 1.4, (0, 7.75, 3.0), P.mat_image("ClosedSign", closed, uv=True, bump=0), CLOSED)

# --- light -------------------------------------------------------------------------------
P.sun("Sun", "#FFE6C2", 4.5, (48, 0, -32), coll=LIGHT)
P.save_place("waterpark_street", (1.0, -10.5, 2.0), (0, 8, 4.2), lens=30, fstop=4.0, focus=(0, 0, 1.2))
