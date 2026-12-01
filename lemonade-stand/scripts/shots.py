"""Shot table + per-shot builders. Every shot is keyed in GLOBAL timeline frames from timing.json,
so hits / faces / shakes / captions all line up with the audio.

usage:  python scripts/shots.py 05            render all frames of shot 05
        python scripts/shots.py all --still   contact-sheet still (middle frame) of every shot
"""
import json, math, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector
import lib, stage, crowd, moves as M
from lib import C
import character as ch
import places_lib as P

T = json.load(open(C.TIMING_JSON))
FPS = T["fps"]

# (shot id, line, word index where the shot starts, place, light preset)
SHOTS = [
    ("01a", 1, 0, "waterpark_street", "day"), ("01b", 1, 9, "waterpark_street", "day"),
    ("02a", 2, 0, "waterpark_street", "day"), ("02b", 2, 8, "waterpark_street", "day"), ("02c", 2, 10, "waterpark_street", "day"),
    ("03", 3, 0, "waterpark_street", "day"),
    ("04a", 4, 0, "waterpark_street", "day"), ("04b", 4, 6, "garage_hq", None), ("04c", 4, 14, "garage_hq", None),
    ("05", 5, 0, "garage_hq", None), ("06", 6, 0, "garage_hq", None),
    ("07a", 7, 0, "grandma_kitchen", None), ("07b", 7, 9, "grandma_kitchen", None), ("07c", 7, 14, "grandma_kitchen", None),
    ("08a", 8, 0, "stand_street", "noon"), ("08b", 8, 3, "stand_street", "noon"),
    ("09a", 9, 0, "waterpark_street", "afternoon"), ("09b", 9, 5, "stand_street", "afternoon"),
    ("10", 10, 0, "stand_street", "afternoon"), ("11", 11, 0, "stand_street", "sunset"),
]


def frame_of(t):
    return int(round(t * FPS)) + 1


def shot_ranges():
    starts = []
    for sid, line, wi, _, _ in SHOTS:
        L = T["lines"][line - 1]
        t = 0.0 if (line == 1 and wi == 0) else L["words"][wi]["start"] - 0.08
        starts.append(frame_of(max(0.0, t)))
    starts[0] = 1
    ends = [s - 1 for s in starts[1:]] + [T["total_frames"]]
    return {s[0]: (a, b) for s, a, b in zip(SHOTS, starts, ends)}


RANGES = shot_ranges()


def hits_in(f0, f1):
    return [h["frame"] for h in T["hits"] if f0 <= h["frame"] <= f1]


def word_frame(line, idx):
    return T["lines"][line - 1]["words"][idx]["frame"]


# ---------------------------------------------------------------------------
# Shared shot pieces
# ---------------------------------------------------------------------------
def face_dir(dx, dy):
    """rot_z (deg) so a character faces direction (dx, dy)."""
    return math.degrees(math.atan2(dx, -dy))


def camera(loc, target, lens=35, fstop=2.8, focus=None, push=(0, 0.3, 0), f0=1, f1=100):
    rig = bpy.data.objects.new("CamRig", None)
    bpy.context.scene.collection.objects.link(rig)
    cam = lib.camera((0, 0, 0), (0, 1, 0), lens=lens, fstop=fstop)
    cam.parent = rig
    d = Vector(target) - Vector(loc)
    rig.location = loc
    rig.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    cam.location = (0, 0, 0); cam.rotation_euler = (0, 0, 0)
    if focus is not None:
        cam.data.dof.focus_object = focus
    # slow drift / push-in along the view direction (+ given world offset)
    rig.keyframe_insert("location", frame=f0)
    fwd = d.normalized() * push[1]
    rig.location = Vector(loc) + fwd + Vector((push[0], 0, push[2]))
    rig.keyframe_insert("location", frame=f1)
    for fc in M._obj_fcurves(rig):
        for k in fc.keyframe_points:
            k.interpolation = "LINEAR"
    return cam


def shake(cam, frames, amp=0.045):
    """Short decaying camera shake (5 frames) exactly on each hit frame."""
    rng = random.Random(len(frames))
    cam.location = (0, 0, 0); cam.keyframe_insert("location", frame=1)
    for f in frames:
        seq = [1.0, -0.75, 0.5, -0.28, 0.12, 0.0]
        cam.location = (0, 0, 0); cam.keyframe_insert("location", frame=f - 1)
        for i, k in enumerate(seq):
            cam.location = (amp * k * rng.uniform(0.6, 1.0), amp * k * 0.6 * rng.uniform(-1, 1), amp * -k * 0.8)
            cam.keyframe_insert("location", frame=f + i)
    for fc in M._obj_fcurves(cam):
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"


def person(name, template, cast, loc, rot, face="happy", f0=1, f1=100, seed=0, colors=None, idle=True, pose="stand"):
    t = bpy.data.objects[template + "_rig"]
    a = ch.copy_character(t, name, cast, colors, loc, rot)
    M.key_pose(a, pose, 1)
    if idle:
        M.idle(a, 1, f1 + 10, seed=seed)
    ch.set_face(a, face, 1)
    ch.add_auto_blink(a, 1, f1 + 10, seed=seed + 11)
    return a


def extra(i, cast, loc, rot, f1, rng, face=None, template=None, burnt=0.0):
    a = crowd.spawn(bpy.data, rng, f"C{i:02d}", cast, loc, rot, template=template, burnt=burnt)
    M.key_pose(a, "stand", 1)
    ch.set_face(a, face or rng.choice(["happy", "happy", "awe", "surprised"]), 1)
    ch.add_auto_blink(a, 1, f1 + 10, seed=i * 7)
    return a


def walker(i, cast, p0, p1, f0, f1, rng, face=None, template=None, burnt=0.0, tired=False, t_off=0.0):
    """Crowd member walking p0->p1 across the shot; t_off shifts where along the path it starts."""
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    rot = face_dir(dx, dy)
    a = extra(i, cast, (p0[0], p0[1], 0), rot, f1, rng, face, template, burnt)
    if tired:
        M.key_pose(a, "tired", 1)
    M.walk(a, 1, f1 + 10, seed=i, tired=tired)
    s = (f1 - f0)
    q0 = (p0[0] + dx * t_off, p0[1] + dy * t_off, 0)
    q1 = (p1[0] + dx * t_off, p1[1] + dy * t_off, 0)
    M.travel(a, f0, f1, q0, q1, rot)
    return a


def hero_hits(hero, frames, wind, strike, after="stand", face_after="serious", extra_wind=None, extra_strike=None):
    for f in frames:
        M.key_pose(hero, wind, f - 6, extra=extra_wind)
        M.key_pose(hero, wind, f - 3, 1.06, extra=extra_wind)
        M.key_pose(hero, strike, f, 1.15, extra=extra_strike)
        M.key_pose(hero, strike, f + 3, 1.0, extra=extra_strike)
        ch.set_face(hero, "shout", f - 2)
    if frames:
        M.key_pose(hero, strike, frames[-1] + 8, extra=extra_strike)
        if after:
            M.key_pose(hero, after, frames[-1] + 16)
        ch.set_face(hero, face_after, frames[-1] + 12)


def briefcase(hero, cast):
    bpy.context.view_layer.update()
    hand = bpy.data.objects[hero["character"] + "_hand.L"]
    hw = hand.matrix_world.translation
    b = P.box("Briefcase", (0.16, 0.62, 0.46), (hw.x, hw.y, hw.z - 0.34), P.mat("Leather", "#6B3E22", 0.45, 0.3), 0.04, cast)
    P.box("BriefHandle", (0.06, 0.2, 0.08), (hw.x, hw.y, hw.z - 0.08), P.mat("Leather", "#6B3E22"), 0.02, cast)
    for o in (b, bpy.data.objects["BriefHandle"]):
        lib.parent_to_bone(o, hero, "hand.L")


def cup(a, cast):
    hand = bpy.data.objects[a["character"] + "_hand.R"]
    hw = hand.matrix_world.translation
    c = P.prim("cylinder", f"Cup_{a.name}", (hw.x - 0.0, hw.y - 0.2, hw.z - 0.05), P.mat("CupYellow", "#FFF06A", 0.3), cast,
               vertices=12, radius=0.08, depth=0.2)
    lib.parent_to_bone(c, a, "hand.R")


def cheer_loop(a, f0, f1, seed):
    r = random.Random(seed)
    f, i = f0 + r.randint(0, 6), 0
    per = r.randint(7, 10)
    while f < f1:
        M.key_pose(a, "cheer" if i % 2 == 0 else "cheer_b", f)
        f += per; i += 1


def light_preset(name):
    """Sun + sky presets for outdoor places."""
    sun = bpy.data.objects.get("Sun")
    w = bpy.context.scene.world
    if not sun or not name or not w:
        return
    presets = {
        "day": dict(rot=(48, 0, -32), color="#FFE6C2", e=4.5, sky=("#4FA6F2", "#D6F0FF", "#F1E4CF"), s=1.0),
        "noon": dict(rot=(18, 0, -20), color="#FFF4E0", e=5.0, sky=("#3D9BF0", "#CDEBFF", "#F3E9D6"), s=1.1),
        "afternoon": dict(rot=(64, 0, -40), color="#FFC98A", e=4.2, sky=("#5D9FE0", "#FFD9A8", "#E8D2B0"), s=0.9),
        "sunset": dict(rot=(80, 0, -78), color="#FF9A4D", e=4.0, sky=("#5B4FA0", "#FF8F5A", "#C98A6A"), s=0.8),
    }
    p = presets[name]
    sun.rotation_euler = [math.radians(a) for a in p["rot"]]
    sun.data.color = C.hex2rgb(p["color"])[:3]
    sun.data.energy = p["e"]
    ramp = next(n for n in w.node_tree.nodes if n.type == "VALTORGB")
    els = sorted(ramp.color_ramp.elements, key=lambda e: e.position)
    els[0].color, els[1].color, els[2].color = C.hex2rgb(p["sky"][2]), C.hex2rgb(p["sky"][1]), C.hex2rgb(p["sky"][0])
    w.node_tree.nodes["Background"].inputs["Strength"].default_value = p["s"]


# ---------------------------------------------------------------------------
# Shots
# ---------------------------------------------------------------------------
def s01a(f0, f1, cast, rng):
    hero = person("HERO1", "HERO", cast, (0.3, 3.0, 0), 0, "serious", f0, f1, seed=1, idle=False, pose="carry")
    M.walk(hero, 1, f1 + 10, seed=1, stride=0.9)
    M.travel(hero, f0, f1, (0.3, 3.0, 0), (0.3, -1.2, 0), 0)
    briefcase(hero, cast)
    paths = [((-11, -4), (-0.8, 7.8)), ((-12, -1), (0.6, 7.8)), ((11, -4), (0.8, 7.8)), ((12, -0.5), (-0.5, 7.8))]
    for i in range(18):
        p0, p1 = paths[i % 4]
        jx, jy = rng.uniform(-1.2, 1.2), rng.uniform(-1.0, 1.0)
        walker(i, cast, (p0[0] + jx, p0[1] + jy), (p1[0] + jx * 0.3, p1[1]), f0, f1 + 90, rng, t_off=rng.uniform(0.0, 0.7))
    cam = camera((0.6, -8.5, 1.5), (0.2, 3, 2.0), lens=30, fstop=4.0, push=(0, 0.6, 0), f0=f0, f1=f1)
    cam.data.dof.focus_object = bpy.data.objects["HERO1_torso"]
    return hero, cam


def s01b(f0, f1, cast, rng):
    hero = person("HERO1", "HERO", cast, (0.3, -1.6, 0), 0, "deadpan", f0, f1, seed=1, pose="carry")
    briefcase(hero, cast)
    for i in range(10):
        p0 = (rng.uniform(-9, -3) * rng.choice([-1, 1]), rng.uniform(1, 4))
        walker(i, cast, p0, (rng.uniform(-1, 1), 8), f0, f1 + 60, rng, t_off=rng.uniform(0, 0.5))
    hits = hits_in(f0, f1)
    M.key_pose(hero, "carry", hits[0] - 8 if hits else f0)
    hero_hits(hero, hits, "fist_pump", "fist_pump_hit", after="fist_pump", face_after="smug")
    cam = camera((0.45, -6.6, 1.8), (0.3, -1.6, 1.65), lens=40, fstop=2.2, push=(0, 0.6, 0), f0=f0, f1=f1)
    cam.data.dof.focus_object = bpy.data.objects["HERO1_head"]
    return hero, cam


def _cheering_crowd(f0, f1, cast, rng, n=8, center=(0, 0.5), rot=0.0, head_up=0):
    out = []
    for i in range(n):
        row = i // 4
        x = center[0] + (i % 4 - 1.5) * 1.45 + rng.uniform(-0.2, 0.2)
        y = center[1] + row * 1.3 + rng.uniform(-0.2, 0.2)
        a = extra(i, cast, (x, y, 0), rot + rng.uniform(-12, 12), f1, rng, face=rng.choice(["happy", "happy", "awe"]))
        cheer_loop(a, f0, f1 + 10, i)
        M.idle(a, 1, f1 + 10, seed=i)
        out.append(a)
    return out


def s02a(f0, f1, cast, rng):
    _cheering_crowd(f0, f1, cast, rng)
    cam = camera((0.4, -5.6, 1.6), (0, 1.2, 2.0), lens=30, fstop=3.2, push=(0, 0.4, 0), f0=f0, f1=f1)
    cam.data.dof.focus_object = bpy.data.objects["C01_torso"]
    return None, cam


def s02b(f0, f1, cast, rng):
    stage.show("SD_SUN")
    for o in bpy.data.collections["SD_SUN"].objects:
        if not o.name.startswith("Thermo"):
            o.location.x += 3.0; o.location.y -= 6.0; o.location.z += 3.5
            o.scale = (1.3, 1.3, 1.3) if o.name == "GiantSun" else o.scale
    _cheering_crowd(f0, f1, cast, rng, rot=20)
    cam = camera((-1.2, -6.2, 0.9), (1.6, 6, 5.0), lens=26, fstop=4.0, push=(0, 0.3, 0.2), f0=f0, f1=f1)
    cam.data.dof.focus_distance = 7.0
    return None, cam


def s02c(f0, f1, cast, rng):
    stage.show("SD_CALENDAR")
    for i in range(8):
        x = (i % 4 - 1.5) * 1.3 + rng.uniform(-0.2, 0.2)
        y = 3.0 - (i // 4) * 1.4
        a = extra(i, cast, (x, y, 0), 180 + rng.uniform(-25, 25) + (x * -8), f1, rng)
        cheer_loop(a, f0, f1 + 10, i + 3)
    cam = camera((-5.2, -1.6, 1.7), (0, 5.2, 2.6), lens=28, fstop=4.0, push=(0.3, 0.3, 0), f0=f0, f1=f1)
    cam.data.dof.focus_distance = 8.0
    return None, cam


def s03(f0, f1, cast, rng):
    stage.show("SD_SLIDECLOUD")
    for o in bpy.data.collections["SD_SLIDECLOUD"].objects:
        o.location.z += 13; o.location.y -= 8; o.location.x *= 1.4; o.location.x += 1.0
        o.scale = (1.5, 1.5, 1.5)
    for i in range(12):
        x = (i % 6 - 2.5) * 1.3 + rng.uniform(-0.3, 0.3)
        y = 2.0 + (i // 6) * 1.6
        a = extra(i, cast, (x, y, 0), 180 + rng.uniform(-35, 35), f1, rng, face="awe")
        M.snap(a, "point_up" if i % 2 == 0 else "awe", f0 + rng.randint(0, 8))
        M.idle(a, 1, f1 + 10, seed=i, amp=0.5)
    cam = camera((1.6, -3.6, 0.5), (-1.0, 32, 13), lens=22, fstop=5.6, push=(0, 0.3, 0.1), f0=f0, f1=f1)
    cam.data.dof.focus_distance = 5.0
    return None, cam


def s04a(f0, f1, cast, rng):
    for o in bpy.data.objects:
        if o.name.startswith("RiverRing"):
            o.hide_render = True
    for i in range(5):
        x, y = 8.6 + i * 1.6, 13.0 + (i % 2) * 1.8
        tpl = "CROWD_A" if i % 2 == 0 else "CROWD_E"
        a = extra(i, cast, (x, y, -0.72 if tpl == "CROWD_A" else -0.55), rng.uniform(-30, 30) + 180 * (i % 2 == 3), f1, rng,
                  face="happy", template=tpl)
        M.key_pose(a, "float", 1)
        hd = ch.head_of(a)
        hd["blink"] = 1.0
        if hd.animation_data:
            hd.animation_data_clear()
        hd["blink"] = 1.0
        P.anim_sin(a, "location", 0.05, 1.7 + i * 0.2, index=2, phase=i)
        P.anim_sin(a, "rotation_euler", math.radians(6), 3.0 + i * 0.3, index=2, phase=i, base=a.rotation_euler[2])
        P.anim_linear(a, "location", 0.12, index=0)
    cam = camera((11.8, 9.4, 2.1), (11.8, 14.5, 0.2), lens=30, fstop=4.0, push=(0.4, 0.2, 0), f0=f0, f1=f1)
    cam.data.dof.focus_distance = 5.2
    return None, cam


def _garage_hero(f0, f1, cast, loc=(0, 2.45, 0), face="smug", pose="stand"):
    return person("HERO1", "HERO", cast, loc, 0, face, f0, f1, seed=1, pose=pose)


def s04b(f0, f1, cast, rng):
    stage.set_clock(4.5)
    hero = _garage_hero(f0, f1, cast)
    M.snap(hero, "point_side", f0 + 8)
    M.key_pose(hero, "point_side", f1)
    cam = camera((0.5, -3.4, 1.85), (0, 2.4, 2.0), lens=28, fstop=2.8, push=(0, 0.5, 0), f0=f0, f1=f1)
    cam.data.dof.focus_object = bpy.data.objects["HERO1_head"]
    return hero, cam


def s04c(f0, f1, cast, rng):
    stage.set_clock(4.5)
    hero = _garage_hero(f0, f1, cast, face="serious")
    hits = hits_in(f0, f1)
    hero_hits(hero, hits, "slam_up", "slam_down", after="slam_down", face_after="smug")
    for o in bpy.data.objects:                 # lemons jump on every slam
        if o.name.startswith("DeskLemon") or o.name.startswith("LemonHalf"):
            z = o.location.z
            o.keyframe_insert("location", index=2, frame=1)
            for f in hits:
                o.location.z = z; o.keyframe_insert("location", index=2, frame=f)
                o.location.z = z + rng.uniform(0.12, 0.25); o.keyframe_insert("location", index=2, frame=f + 3)
                o.location.z = z; o.keyframe_insert("location", index=2, frame=f + 6)
            o.location.z = z
    cam = camera((0.35, -0.6, 1.5), (0, 2.4, 1.6), lens=36, fstop=2.4, push=(0, 0.35, 0), f0=f0, f1=f1)
    cam.data.dof.focus_object = bpy.data.objects["HERO1_head"]
    return hero, cam


def s05(f0, f1, cast, rng):
    stage.set_clock(4.0)
    hero = _garage_hero(f0, f1, cast, loc=(-0.65, 2.3, 0), face="serious")
    hits = hits_in(f0, f1)
    M.squeeze_loop(hero, f0, (hits[0] - 8) if hits else f1, period_f=4)
    hero_hits(hero, hits, "squeeze_a", "squeeze_b", after="squeeze_b", face_after="smug",
              extra_strike={"spine": (6, 0, 0)})
    e = bpy.data.objects["JuicerBase"]
    em = P.prim("plane", "JuiceEmit", (-0.7, 1.25, 1.45), P.mat("Dust", "#FFFFFF"), cast, size=0.3)
    drop = P.prim("ico_sphere", "JuiceDrop", (0, 0, -200), P.mat("Juice", "#FFE94A", 0.1, 0.3, transmission=0.4), cast,
                  subdivisions=1, radius=0.025)
    P.particles("Juice", em, drop, 500, f0, f1, 18, vel=(0, 0, 1), normal=2.5, rand=1.2, gravity=1.0, size=1.0)
    cam = camera((0.9, -1.4, 1.95), (-0.35, 2.6, 2.1), lens=30, fstop=2.8, push=(0, 0.3, 0), f0=f0, f1=f1)
    cam.data.dof.focus_object = bpy.data.objects["HERO1_head"]
    bpy.context.scene.render.motion_blur_shutter = 0.9
    return hero, cam


def s06(f0, f1, cast, rng):
    stage.set_clock(5.0)
    for o in bpy.data.objects:
        if o.name.startswith(("DeskTop", "DeskLeg", "DeskLemon", "LemonHalf", "Juicer", "Jug", "Fan", "WorkCable", "WorkShade", "WorkBulb")):
            o.hide_render = True
    hero = person("HERO1", "HERO", cast, (-0.6, 0.9, 0), 90, "serious", f0, f1, seed=1, pose="handshake")
    mq = person("MQ", "MANNEQUIN", cast, (0.6, 0.9, 0.08), -90, "deadpan", f0, f1, seed=2, idle=False, pose="handshake_mq")
    hits = hits_in(f0, f1)
    M.pump(hero, "upper_arm.R", f0 + 4, (hits[0] - 6) if hits else f1, 7, 0.3)
    M.pump(mq, "upper_arm.R", f0 + 4, (hits[0] - 6) if hits else f1, 7, 0.3)
    hero_hits(hero, hits, "handshake", "handshake", after="handshake", face_after="smug",
              extra_wind={"upper_arm.R": (-14, 0, 0)}, extra_strike={"upper_arm.R": (12, 0, 0), "spine": (6, 0, 0)})
    for f in hits:
        M.key_pose(mq, "handshake_mq", f - 3, extra={"upper_arm.R": (-12, 0, 0)})
        M.key_pose(mq, "handshake_mq", f, extra={"upper_arm.R": (12, 0, 0)})
        M.key_pose(mq, "handshake_mq", f + 4)
    # over the (faceless) mannequin's shoulder so the hero's face reads 3/4 to camera
    cam = camera((2.1, -1.5, 2.0), (-0.6, 0.9, 1.8), lens=32, fstop=2.4, push=(0, 0.3, 0), f0=f0, f1=f1)
    cam.data.dof.focus_object = bpy.data.objects["HERO1_head"]
    return hero, cam


def _kitchen_pair(f0, f1, cast, hero_face="serious", gma_face="serious"):
    for s, x in (("-1", -3.0), ("1", 3.0)):
        for o in bpy.data.objects:
            if o.name.startswith(("ChairSeat" + s, "ChairBack" + s, "ChairLeg" + s)):
                o.location.x += (x - (-1.9 if s == "-1" else 1.9)) * 0 + (-1.2 if s == "-1" else 1.2)
    hero = person("HERO1", "HERO", cast, (-1.62, 0.4, 0), 90, hero_face, f0, f1, seed=1, pose="lean_table")
    gma = person("GMA", "GRANDMA", cast, (1.5, 0.4, 0), -90, gma_face, f0, f1, seed=5, pose="lean_table")
    M.idle(gma, 1, f1 + 10, seed=8, amp=0.6)
    return hero, gma


def s07a(f0, f1, cast, rng):
    hero, gma = _kitchen_pair(f0, f1, cast)
    M.snap(hero, "push", f0 + 18)
    M.key_pose(hero, "push", f0 + 30); M.key_pose(hero, "lean_table", f0 + 40)
    cam = camera((0, -5.2, 1.85), (0, 0.4, 1.5), lens=26, fstop=2.8, push=(0, 0.3, 0), f0=f0, f1=f1)
    cam.data.dof.focus_distance = 4.3
    return hero, cam


def s07b(f0, f1, cast, rng):
    hero, gma = _kitchen_pair(f0, f1, cast)
    ch.set_face(gma, "serious", f0)
    ch.set_face(gma, "smug", f0 + 14)
    M.snap(gma, "push", f0 + 12)
    M.key_pose(gma, "push", f1)
    cam = camera((-0.1, -2.0, 1.85), (1.45, 0.4, 1.75), lens=38, fstop=2.0, push=(0, 0.2, 0), f0=f0, f1=f1)
    cam.data.dof.focus_object = bpy.data.objects["GMA_head"]
    return hero, cam


def s07c(f0, f1, cast, rng):
    hero, gma = _kitchen_pair(f0, f1, cast)
    ch.set_face(gma, "surprised", f0 + 4)
    hits = hits_in(f0, f1)
    hero_hits(hero, hits, "slam_up", "slam_down", after="slam_down", face_after="smug")
    cam = camera((0.3, -2.3, 1.9), (-1.5, 0.4, 1.75), lens=36, fstop=2.0, push=(0, 0.25, 0), f0=f0, f1=f1)
    cam.data.dof.focus_object = bpy.data.objects["HERO1_head"]
    return hero, cam


def s08a(f0, f1, cast, rng):
    stage.show("SD_RIBBON")
    hero = person("HERO1", "HERO", cast, (0, 1.05, 0), 0, "happy", f0, f1, seed=1)
    M.snap(hero, "present", f0 + 6)
    M.key_pose(hero, "present", f1)
    bn = bpy.data.objects["OpeningBanner"]
    bn.location = (0, -0.78, 2.78)
    cam = camera((0.5, -5.0, 1.7), (0, 0.6, 1.75), lens=32, fstop=2.8, push=(0, 0.4, 0), f0=f0, f1=f1)
    cam.data.dof.focus_object = bpy.data.objects["HERO1_head"]
    return hero, cam


def s08b(f0, f1, cast, rng):
    hero = person("HERO1", "HERO", cast, (0, 1.05, 0), 0, "deadpan", f0, f1, seed=1)
    head = ch.head_of(hero)
    if head.animation_data:
        head.animation_data_clear()
    head["blink"] = 0.0; head.keyframe_insert('["blink"]', frame=f0)
    mid = (f0 + f1) // 2
    head["blink"] = 1.0; head.keyframe_insert('["blink"]', frame=mid)
    head["blink"] = 0.0; head.keyframe_insert('["blink"]', frame=mid + 4)
    ch._constant(head, '["blink"]')
    ch.set_face(hero, "deadpan", f0)
    stage.show("SD_TUMBLEWEED")
    tw = bpy.data.objects["Tumbleweed"]
    tw.location = (-9, -2.2, 0.45); tw.keyframe_insert("location", frame=f0)
    tw.location = (9, -2.2, 0.45); tw.keyframe_insert("location", frame=f1)
    tw.rotation_euler = (0, 0, 0); tw.keyframe_insert("rotation_euler", frame=f0)
    tw.rotation_euler = (0, math.radians(18 / 0.45 * 57.3), 0); tw.keyframe_insert("rotation_euler", frame=f1)
    for fc in M._obj_fcurves(tw):
        for k in fc.keyframe_points:
            k.interpolation = "LINEAR"
    P.anim_sin(tw, "location", 0.18, 0.5, index=2, base=0.6) if False else None
    cam = camera((0, -11.5, 2.3), (0, 1.0, 1.1), lens=30, fstop=5.6, push=(0, 0.15, 0), f0=f0, f1=f1)
    cam.data.dof.focus_distance = 12.0
    return hero, cam


def s09a(f0, f1, cast, rng):
    stage.show("SD_CLOSED")
    sh, sg = bpy.data.objects["GateShutter"], bpy.data.objects["SignClosed"]
    for f, z in ((f0, 9.0), (f0 + 14, 3.0), (f0 + 17, 3.25), (f0 + 20, 3.0)):
        sh.location.z = z; sh.keyframe_insert("location", index=2, frame=f)
        sg.location.z = z; sg.keyframe_insert("location", index=2, frame=f)
    for i in range(6):
        walker(i, cast, (rng.uniform(-2.5, 2.5), 6.5), (rng.uniform(-9, 9), -6), f0, f1 + 40, rng, face="tired",
               burnt=1.0, tired=True, t_off=rng.uniform(0, 0.3))
    cam = camera((0.6, -6.5, 2.4), (0, 8, 3.6), lens=28, fstop=4.0, push=(0, 0.4, 0), f0=f0, f1=f1)
    cam.data.dof.focus_distance = 13
    return None, cam


def s09b(f0, f1, cast, rng):
    hero = person("HERO1", "HERO", cast, (0, 1.05, 0), 0, "serious", f0, f1, seed=1)
    turn = word_frame(9, len(T["lines"][8]["words"]) - 2)       # "my stand"
    ch.set_face(hero, "smug", turn + 6)
    n = 0
    for row, y in enumerate((3.2, 4.6, 6.0, 7.4, 8.8)):
        for k in range(8):
            x0 = -13 + k * 3.6 + rng.uniform(-1, 1) + row * 1.6
            dist = (f1 + 60 - f0) / FPS * 0.9
            a = walker(n, cast, (x0, y + rng.uniform(-0.3, 0.3)), (x0 - dist, y), f0, f1 + 60, rng, face="tired",
                       burnt=1.0, tired=True)
            hd = ch.head_of(a)
            dly = rng.randint(0, 2)
            pb = a.pose.bones["head"]
            pb.rotation_euler = (math.radians(14), 0, 0); pb.keyframe_insert("rotation_euler", frame=turn - 1 + dly)
            pb.rotation_euler = (math.radians(-4), math.radians(70), 0); pb.keyframe_insert("rotation_euler", frame=turn + 2 + dly)
            ch.set_face(a, "surprised", turn + 1 + dly)
            n += 1
    cam = camera((0.4, -9.5, 5.2), (0, 4.5, 0.8), lens=24, fstop=5.6, push=(0, 0.5, 0), f0=f0, f1=f1)
    cam.data.dof.focus_distance = 10
    return hero, cam


def s10(f0, f1, cast, rng):
    stage.show("SD_CASH"); stage.show("SD_CONFETTI")
    for i in range(46):
        o = bpy.data.objects[f"Cash{i}"]
        if i >= 30:
            o.hide_render = True
            continue
        side = -1 if i % 2 else 1
        lvl = (i // 2) // 6
        o.location = (side * (0.55 + ((i // 2) % 6) * 0.13 + rng.uniform(-0.05, 0.05)), 0.1 + rng.uniform(-0.2, 0.2), 1.3 + lvl * 0.13)
    ps = bpy.data.objects["ConfettiEmitter"].particle_systems[0].settings
    ps.frame_start, ps.frame_end = f0 - 20, f1
    hero = person("HERO1", "HERO", cast, (0, 1.05, 0), 0, "smug", f0, f1, seed=1)
    hits = hits_in(f0, f1)
    hero_hits(hero, hits, "double_pump", "double_pump_hit", after="cheer", face_after="happy")
    for i, (x, y) in enumerate([(-1.55, -0.9), (1.6, -1.0), (-2.4, 0.6), (2.5, 0.5), (-2.9, 2.2), (2.8, 2.4)]):
        a = extra(i, cast, (x, y, 0), face_dir(-x, 1.0 - y) + rng.uniform(-10, 10), f1, rng, face="happy", burnt=0.6)
        M.key_pose(a, "drink", 1)
        M.idle(a, 1, f1 + 10, seed=i)
        cup(a, cast)
    cam = camera((0.4, -5.2, 1.95), (0, 0.6, 1.85), lens=30, fstop=2.8, push=(0, 0.5, 0), f0=f0, f1=f1)
    cam.data.dof.focus_object = bpy.data.objects["HERO1_head"]
    return hero, cam


def s11(f0, f1, cast, rng):
    for o in bpy.data.objects:
        if o.name.startswith(("Stand", "Awning", "Fringe", "Pitcher", "Cup", "StandLemon", "Stool")):
            o.hide_render = True
    hero = person("HERO1", "HERO", cast, (0, -1.0, 0), 70, "determined" if False else "serious", f0, f1, seed=1, pose="determined")
    hits = hits_in(f0, f1)
    if hits:
        hero.keyframe_insert("rotation_euler", frame=hits[0] - 3)
        hero.rotation_euler = (0, 0, math.radians(15)); hero.keyframe_insert("rotation_euler", frame=hits[0] + 1)
    hero_hits(hero, hits, "fist_pump", "fist_pump_hit", after="fist_pump_hit", face_after="serious")
    cam = camera((-0.8, -6.4, 1.95), (0.0, -1.0, 1.8), lens=40, fstop=2.0, push=(0, 1.1, 0), f0=f0, f1=f1)
    cam.data.dof.focus_object = bpy.data.objects["HERO1_head"]
    return hero, cam


BUILD = {s[0]: globals()["s" + s[0]] for s in SHOTS}


def build(sid):
    place, preset = next((s[3], s[4]) for s in SHOTS if s[0] == sid)
    f0, f1 = RANGES[sid]
    cast = stage.load(place)
    light_preset(preset)
    for o in list(bpy.data.objects):          # place's default camera is replaced
        if o.name == "CAM":
            bpy.data.objects.remove(o)
    rng = random.Random(hash(sid) % 1000)
    hero, cam = BUILD[sid](f0, f1, cast, rng)
    if hero is not None:
        stage.char_rim(tuple(hero.location), 1300)
    shake(cam, hits_in(f0, f1))
    s = lib.render_setup(preview=False)
    s.frame_start, s.frame_end = f0, f1
    s.render.use_motion_blur = True
    if s.render.motion_blur_shutter < 0.6:
        s.render.motion_blur_shutter = 0.5
    return s, f0, f1


if __name__ == "__main__":
    args = sys.argv[1:]
    ids = [s[0] for s in SHOTS] if args and args[0] == "all" else [a for a in args if not a.startswith("--")]
    still = "--still" in args
    for sid in ids:
        s, f0, f1 = build(sid)
        if still:
            mid = (f0 + f1) // 2
            for f in range(max(1, f0 - 30), mid + 1):
                s.frame_set(f)
            s.cycles.samples = 8
            s.render.resolution_percentage = 25
            lib.render_still(os.path.join(C.PREVIEWS, "contact", f"{sid}.png"))
        else:
            pct = int(os.environ.get("PCT", 40))
            stage.render_frames(os.path.join(C.RENDERS, "shots", sid), f0, f1, step=1, pct=pct,
                                samples=int(os.environ.get("SAMPLES", 8)))
        print("SHOT", sid, f0, f1)
