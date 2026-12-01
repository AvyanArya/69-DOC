"""Move library, reusable on every character (identical rigs).

Poses are keyed pose-to-pose (fast move -> overshoot -> hold). Loops (idle bounce, walk,
trudge, pump, float bob) are additive sine generators on top of the keyed poses, each with
its own random phase/speed per character, restricted to a frame range.
Conventions: see character.py (limbs X- forward; .L out = Z-, .R out = Z+; head Y = turn).
"""
import math
import random

import bpy

from lib import C

BONES = ["root", "hips", "spine", "neck", "head",
         "upper_arm.L", "lower_arm.L", "hand.L", "thumb.L",
         "upper_arm.R", "lower_arm.R", "hand.R", "thumb.R",
         "upper_leg.L", "lower_leg.L", "upper_leg.R", "lower_leg.R"]


def _arms(lx=0, lz=-4, lfx=0, rx=0, rz=4, rfx=0):
    return {"upper_arm.L": (lx, 0, lz), "lower_arm.L": (lfx, 0, 0), "upper_arm.R": (rx, 0, rz), "lower_arm.R": (rfx, 0, 0)}


POSES = {
    "rest": {},
    "stand": _arms(),
    "deadpan": {**_arms(0, -2, 0, 0, 2, 0), "head": (2, 0, 0)},
    "cheer": {**_arms(-15, -155, -25, -15, 155, -25), "head": (-12, 0, 0), "spine": (-5, 0, 0), "_hips": 0.06},
    "cheer_b": {**_arms(-10, -140, -45, -10, 140, -45), "head": (-6, 0, 0), "_hips": -0.02},
    "point_up": {**_arms(0, -10, -10, -15, 168, 0), "head": (-24, 0, 0), "spine": (-7, 0, 0), "thumb.R": (0, 0, 20)},
    "awe": {**_arms(-10, -18, -35, -10, 18, -35), "head": (-26, 0, 0), "spine": (-8, 0, 0)},
    "slam_up": {**_arms(-165, -8, -25, -165, 8, -25), "spine": (-8, 0, 0), "head": (-6, 0, 0), "_hips": 0.05},
    "slam_down": {**_arms(-72, 6, -12, -72, -6, -12), "spine": (12, 0, 0), "head": (6, 0, 0), "_hips": -0.07},
    "squeeze_a": {**_arms(-50, 14, -45, -50, -14, -45), "spine": (6, 0, 0), "head": (10, 0, 0)},
    "squeeze_b": {**_arms(-58, 22, -30, -58, -22, -30), "spine": (8, 0, 0), "head": (12, 0, 0), "_hips": -0.03},
    "handshake": {**_arms(0, -4, 0, -58, -4, -28), "spine": (5, 0, 0), "head": (0, 0, 0)},
    "handshake_mq": {**_arms(0, -4, 0, -58, -4, -28)},
    "shrug": {**_arms(-10, -28, -75, -10, 28, -75), "head": (0, 0, 12), "_hips": 0.03},
    "fist_pump": {**_arms(0, -5, 0, -25, 35, -125), "head": (-5, 0, 0)},
    "fist_pump_hit": {**_arms(0, -5, 0, -8, 18, -150), "spine": (10, 0, 0), "head": (8, 0, 0), "_hips": -0.06},
    "double_pump": {**_arms(-25, -35, -125, -25, 35, -125), "_hips": 0.02},
    "double_pump_hit": {**_arms(-8, -18, -150, -8, 18, -150), "spine": (10, 0, 0), "head": (8, 0, 0), "_hips": -0.07},
    "present": {**_arms(-20, -100, -10, -20, 100, -10), "head": (-6, 0, 0), "_hips": 0.03},
    "point_side": {**_arms(0, -6, 0, -10, 115, 0), "head": (0, -28, 0), "spine": (0, -6, 0)},
    "carry": {**_arms(0, -3, 0, 0, 6, -8), "thumb.R": (0, 0, 25)},
    "tired": {**_arms(-6, -2, -4, -6, 2, -4), "spine": (14, 0, 0), "head": (14, 0, 0), "_hips": -0.04},
    "drink": {**_arms(0, -4, 0, -40, 10, -118), "head": (-14, 0, 0)},
    "float": {**_arms(-20, -52, -38, -20, 52, -38), "upper_leg.L": (-78, 0, -6), "upper_leg.R": (-78, 0, 6),
              "lower_leg.L": (25, 0, 0), "lower_leg.R": (25, 0, 0), "spine": (-14, 0, 0), "head": (6, 0, 0)},
    "determined": {**_arms(0, -6, -20, 0, 6, -20), "head": (-6, 0, 0), "spine": (-3, 0, 0)},
    "lean_table": {**_arms(-62, 4, -14, -62, -4, -14), "spine": (14, 0, 0), "head": (-8, 0, 0)},
    "push": {**_arms(-60, 2, -4, -75, -6, -2), "spine": (12, 0, 0), "head": (-4, 0, 0)},
}


def _pb(rig, b):
    pb = rig.pose.bones[b]
    pb.rotation_mode = "XYZ"
    return pb


def key_pose(rig, pose, frame, scale=1.0, bones=None, extra=None):
    """Key a full pose (all bones) at frame. scale>1 = overshoot. extra: {bone: (x,y,z)} added."""
    p = POSES[pose] if isinstance(pose, str) else pose
    for b in (bones or BONES):
        rot = p.get(b, (0, 0, 0))
        if extra and b in extra:
            rot = tuple(r + e for r, e in zip(rot, extra[b]))
        _pb(rig, b).rotation_euler = [math.radians(a * scale) for a in rot]
        rig.pose.bones[b].keyframe_insert("rotation_euler", frame=frame)
    hb = rig.pose.bones["hips"]
    hb.location = (0, p.get("_hips", 0.0) * scale, 0)
    hb.keyframe_insert("location", frame=frame)


def snap(rig, pose, frame, overshoot=0.12, settle=4, extra=None):
    """Arrive at `pose` on `frame` with overshoot, settle `settle` frames later (snappy, pose-to-pose)."""
    key_pose(rig, pose, frame, 1 + overshoot, extra=extra)
    key_pose(rig, pose, frame + settle, 1.0, extra=extra)


def hold(rig, pose, f0, f1, extra=None):
    key_pose(rig, pose, f0, extra=extra)
    key_pose(rig, pose, f1, extra=extra)


def hit(rig, wind_pose, hit_pose, hit_frame, wind=6, overshoot=0.15, after=None, after_frame=None):
    """Wind-up -> strike landing exactly on hit_frame -> settle/hold (the HUSS)."""
    key_pose(rig, wind_pose, hit_frame - wind)
    key_pose(rig, wind_pose, hit_frame - 3, 1.06)
    key_pose(rig, hit_pose, hit_frame, 1 + overshoot)
    key_pose(rig, hit_pose, hit_frame + 3, 1.0)
    if after:
        key_pose(rig, after, after_frame or hit_frame + 14)


# ---------------------------------------------------------------------------
# Loops (additive generators restricted to a frame range)
# ---------------------------------------------------------------------------
def _fc(rig, bone, prop, index):
    path = f'pose.bones["{bone}"].{prop}'
    ad = rig.animation_data
    if ad is None or ad.action is None:
        key_pose(rig, "stand", 1)
        ad = rig.animation_data
    act = ad.action
    curves = []
    if hasattr(act, "layers") and act.layers:
        for layer in act.layers:
            for strip in layer.strips:
                cb = strip.channelbag(ad.action_slot)
                if cb:
                    curves.extend(cb.fcurves)
    else:
        curves = list(act.fcurves)
    for fc in curves:
        if fc.data_path == path and fc.array_index == index:
            return fc
    rig.pose.bones[bone].keyframe_insert(prop, index=index, frame=1)
    return _fc(rig, bone, prop, index)


def wave(rig, bone, prop, index, amp, period_frames, phase, f0, f1, offset=0.0, blend=4):
    fc = _fc(rig, bone, prop, index)
    m = fc.modifiers.new("FNGENERATOR")
    m.function_type = "SIN"
    m.use_additive = True
    m.amplitude = amp
    m.phase_multiplier = 2 * math.pi / period_frames
    m.phase_offset = phase
    m.value_offset = offset
    m.use_restricted_range = True
    m.frame_start, m.frame_end = f0, f1
    m.blend_in = m.blend_out = blend
    return m


def idle(rig, f0, f1, seed=0, amp=1.0):
    """Never stand still: bounce/breathe + sway, own phase and +-15% speed."""
    r = random.Random(seed)
    sp = r.uniform(0.85, 1.15)
    ph = r.uniform(0, 6.28)
    per = C.FPS * 1.1 / sp
    wave(rig, "hips", "location", 1, 0.022 * amp, per / 2, ph, f0, f1)
    wave(rig, "spine", "rotation_euler", 2, math.radians(2.2) * amp, per * 2, ph, f0, f1)
    wave(rig, "head", "rotation_euler", 2, math.radians(2.5) * amp, per * 2.3, ph + 1, f0, f1)
    wave(rig, "upper_arm.L", "rotation_euler", 0, math.radians(3) * amp, per, ph + 0.5, f0, f1)
    wave(rig, "upper_arm.R", "rotation_euler", 0, math.radians(3) * amp, per, ph + 2.0, f0, f1)


def walk(rig, f0, f1, seed=0, stride=1.0, period_s=0.62, arms=True, tired=False):
    """Walk cycle in place (move the rig object for travel): legs, knees, arm swing, bob, twist."""
    r = random.Random(seed)
    per = C.FPS * period_s * r.uniform(0.87, 1.13) * (1.35 if tired else 1.0)
    ph = r.uniform(0, 6.28)
    a = math.radians(28 * stride * (0.65 if tired else 1.0))
    wave(rig, "upper_leg.L", "rotation_euler", 0, a, per, ph, f0, f1)
    wave(rig, "upper_leg.R", "rotation_euler", 0, a, per, ph + math.pi, f0, f1)
    k = math.radians(16 * stride)
    wave(rig, "lower_leg.L", "rotation_euler", 0, k, per, ph - 1.3, f0, f1, offset=k)
    wave(rig, "lower_leg.R", "rotation_euler", 0, k, per, ph + math.pi - 1.3, f0, f1, offset=k)
    if arms:
        aa = math.radians(22 * stride * (0.5 if tired else 1.0))
        wave(rig, "upper_arm.L", "rotation_euler", 0, aa, per, ph + math.pi, f0, f1)
        wave(rig, "upper_arm.R", "rotation_euler", 0, aa, per, ph, f0, f1)
    wave(rig, "hips", "location", 1, 0.045 * stride, per / 2, ph * 2 + 1.6, f0, f1)
    wave(rig, "spine", "rotation_euler", 1, math.radians(5), per, ph, f0, f1)
    wave(rig, "head", "rotation_euler", 1, math.radians(-4), per, ph, f0, f1)


def travel(obj, f0, f1, p0, p1, rot_z=None):
    """Move a rig (object) in a straight line at constant speed."""
    if rot_z is not None:
        obj.rotation_euler = (0, 0, math.radians(rot_z))
        obj.keyframe_insert("rotation_euler", frame=f0)
    obj.location = p0
    obj.keyframe_insert("location", frame=f0)
    obj.location = p1
    obj.keyframe_insert("location", frame=f1)
    ad = obj.animation_data
    for fc in _obj_fcurves(obj):
        if fc.data_path == "location":
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"


def _obj_fcurves(obj):
    ad = obj.animation_data
    act = ad.action
    if hasattr(act, "layers") and act.layers:
        out = []
        for layer in act.layers:
            for strip in layer.strips:
                cb = strip.channelbag(ad.action_slot)
                if cb:
                    out.extend(cb.fcurves)
        return out
    return list(act.fcurves)


def pump(rig, bone, f0, f1, amp_deg=8, period_s=0.25, index=0):
    """Rapid repeated motion (handshake pump, squeeze tremble, fist shake)."""
    wave(rig, bone, "rotation_euler", index, math.radians(amp_deg), C.FPS * period_s, 0, f0, f1, blend=2)


def squeeze_loop(rig, f0, f1, period_f=5):
    """Blurring-fast lemon squeezing: alternate squeeze_a / squeeze_b every few frames."""
    f, i = f0, 0
    while f <= f1:
        key_pose(rig, "squeeze_a" if i % 2 == 0 else "squeeze_b", f)
        f += period_f // 2 + (i % 2)
        i += 1


def head_turn(rig, frame, deg_y, pose="stand", settle=4, extra=None):
    e = dict(extra or {})
    hx, hy, hz = POSES[pose].get("head", (0, 0, 0))
    e["head"] = (0, deg_y, 0)
    snap(rig, pose, frame, 0.15, settle, extra=e)
