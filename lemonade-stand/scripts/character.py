"""Base Roblox-style blocky character: shared proportions + identical rig for everyone.

Character faces -Y. Its LEFT is +X (suffix .L).

Rotation conventions (pose bones, XYZ euler, degrees):
  limbs (point down):  X- = swing forward,  X+ = swing back,
                       Z- = out sideways on .L, Z+ = out sideways on .R
                       elbow/knee bend: lower_arm X- (forearm forward/up), lower_leg X+ (knee)
  spine/neck/head (point up): X+ = lean/nod forward, Y = turn (twist), Z = tilt sideways

Per-person look lives in object custom properties read by shared materials:
  skin, tint1, tint2 (all objects) · col (flat blocks, by role) ·
  face, blink, skin2, burn (head)  -> one template can become a whole varied crowd.
"""
import math
import os
import random

import bpy
from mathutils import Vector

import lib
from lib import C

BASE = dict(
    leg_w=0.38, leg_d=0.40, thigh_h=0.42, shin_h=0.42,
    torso_w=0.80, torso_h=0.78, torso_d=0.42,
    arm_w=0.34, arm_d=0.36, upper_arm_h=0.40, forearm_h=0.32, hand_h=0.22,
    head_w=0.74, head_h=0.68, head_d=0.66, neck_h=0.06,
    shoulder_gap=0.02, leg_gap=0.04,
)

BONES = ["root", "hips", "spine", "neck", "head",
         "upper_arm.L", "lower_arm.L", "hand.L", "thumb.L",
         "upper_arm.R", "lower_arm.R", "hand.R", "thumb.R",
         "upper_leg.L", "lower_leg.L", "upper_leg.R", "lower_leg.R"]


def layout(p):
    d = dict(p)
    d["knee_z"] = p["shin_h"]
    d["hip_z"] = p["shin_h"] + p["thigh_h"]
    d["torso_top"] = d["hip_z"] + p["torso_h"]
    d["arm_x"] = p["torso_w"] / 2 + p["shoulder_gap"] + p["arm_w"] / 2
    d["leg_x"] = p["leg_w"] / 2 + p["leg_gap"] / 2
    d["shoulder_z"] = d["torso_top"] - p["arm_w"] / 2
    d["elbow_z"] = d["torso_top"] - p["upper_arm_h"]
    d["wrist_z"] = d["elbow_z"] - p["forearm_h"]
    d["hand_w"] = p["arm_w"] - 0.02
    d["hand_d"] = p["arm_d"] - 0.02
    d["neck_top"] = d["torso_top"] + p["neck_h"]
    d["head_cz"] = d["neck_top"] - 0.01 + p["head_h"] / 2
    return d


# ---------------------------------------------------------------------------
# Rig
# ---------------------------------------------------------------------------
def build_rig(name, L, coll):
    arm_data = bpy.data.armatures.new(name + "_rig")
    arm = bpy.data.objects.new(name + "_rig", arm_data)
    coll.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    def bone(n, head, tail, parent=None):
        b = eb.new(n)
        b.head, b.tail = Vector(head), Vector(tail)
        b.roll = 0
        if parent:
            b.parent = eb[parent]
            b.use_connect = False
        return b

    hz, tt = L["hip_z"], L["torso_top"]
    bone("root", (0, 0, 0), (0, 0, 0.3))
    bone("hips", (0, 0, hz - 0.15), (0, 0, hz), "root")
    bone("spine", (0, 0, hz), (0, 0, tt), "hips")
    bone("neck", (0, 0, tt), (0, 0, L["neck_top"]), "spine")
    bone("head", (0, 0, L["neck_top"]), (0, 0, L["neck_top"] + 0.45), "neck")
    for side, s in (("L", 1), ("R", -1)):
        ax = s * L["arm_x"]
        bone(f"upper_arm.{side}", (ax, 0, L["shoulder_z"]), (ax, 0, L["elbow_z"]), "spine")
        bone(f"lower_arm.{side}", (ax, 0, L["elbow_z"]), (ax, 0, L["wrist_z"]), f"upper_arm.{side}")
        bone(f"hand.{side}", (ax, 0, L["wrist_z"]), (ax, 0, L["wrist_z"] - L["hand_h"]), f"lower_arm.{side}")
        tx, ty = ax - s * 0.07, -L["hand_d"] / 2 - 0.02
        bone(f"thumb.{side}", (tx, ty, L["wrist_z"] - 0.02), (tx, ty - 0.02, L["wrist_z"] - 0.16), f"hand.{side}")
        lx = s * L["leg_x"]
        bone(f"upper_leg.{side}", (lx, 0, hz), (lx, 0, L["knee_z"]), "hips")
        bone(f"lower_leg.{side}", (lx, 0, L["knee_z"]), (lx, 0, 0.02), f"upper_leg.{side}")
    bpy.ops.object.mode_set(mode="OBJECT")
    arm.show_in_front = True
    arm.hide_render = True
    for pb in arm.pose.bones:
        pb.rotation_mode = "XYZ"
    return arm


# ---------------------------------------------------------------------------
# Shared materials
# ---------------------------------------------------------------------------
def _attr(nt, name, out="Color"):
    a = nt.nodes.new("ShaderNodeAttribute")
    a.attribute_type = "OBJECT"
    a.attribute_name = name
    return a.outputs[out]


def flat_material(kind="FLAT"):
    """Colour from the object's `col` property. kinds: FLAT (plastic), GLOSSY, SATIN."""
    m = bpy.data.materials.get(kind)
    if m:
        return m
    m = bpy.data.materials.new(kind)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    rough, coat = {"FLAT": (0.5, 0.15), "GLOSSY": (0.12, 0.6), "SATIN": (0.32, 0.35)}[kind]
    b.inputs["Roughness"].default_value = rough
    b.inputs["Coat Weight"].default_value = coat
    nt.links.new(_attr(nt, "col"), b.inputs["Base Color"])
    return m


def ring_material():
    """Inflatable ring: glossy stripes of `col` and white around the Z axis."""
    m = bpy.data.materials.get("RING")
    if m:
        return m
    m = bpy.data.materials.new("RING")
    m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; Lk = nt.links.new
    b = N["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.18
    b.inputs["Coat Weight"].default_value = 0.5
    tc = N.new("ShaderNodeTexCoord")
    gr = N.new("ShaderNodeTexGradient"); gr.gradient_type = "RADIAL"
    Lk(tc.outputs["Object"], gr.inputs[0])
    mul = N.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; mul.inputs[1].default_value = 8
    Lk(gr.outputs["Fac"], mul.inputs[0])
    fr = N.new("ShaderNodeMath"); fr.operation = "FRACT"; Lk(mul.outputs[0], fr.inputs[0])
    gt = N.new("ShaderNodeMath"); gt.operation = "GREATER_THAN"; gt.inputs[1].default_value = 0.5
    Lk(fr.outputs[0], gt.inputs[0])
    mix = N.new("ShaderNodeMix"); mix.data_type = "RGBA"
    Lk(gt.outputs[0], mix.inputs["Factor"]); Lk(_attr(nt, "col"), mix.inputs[6])
    mix.inputs[7].default_value = (0.95, 0.95, 0.93, 1)
    Lk(mix.outputs[2], b.inputs["Base Color"])
    return m


def head_material(face_set="face", with_glasses=False):
    """Painted face. Reads face / blink / skin / skin2 / burn from the head object's properties."""
    import faces
    mname = f"HEAD_{face_set}"
    if bpy.data.materials.get(mname):
        return bpy.data.materials[mname]
    open_p = os.path.join(C.FACES, f"{face_set}_atlas.png")
    blink_p = os.path.join(C.FACES, f"{face_set}_atlas_blink.png")
    burn_p = os.path.join(C.FACES, "sunburn_mask.png")
    if not os.path.exists(open_p):
        faces.build_atlases(C.FACES, face_set, with_glasses)
    if not os.path.exists(burn_p):
        faces.build_sunburn_mask(burn_p)
    n = len(faces.EXPRESSIONS)

    m = bpy.data.materials.new(mname)
    m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; Lk = nt.links.new
    bsdf = N["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.5
    bsdf.inputs["Coat Weight"].default_value = 0.2
    tc = N.new("ShaderNodeTexCoord")
    sep = N.new("ShaderNodeSeparateXYZ"); Lk(tc.outputs["UV"], sep.inputs[0])

    def mth(op, a, b=None, c=None):
        mn = N.new("ShaderNodeMath"); mn.operation = op
        for i, v in enumerate((a, b, c)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                mn.inputs[i].default_value = v
            else:
                Lk(v, mn.inputs[i])
        return mn.outputs[0]

    def mix(dtype, fac, a, b):
        mx = N.new("ShaderNodeMix"); mx.data_type = dtype
        Lk(fac, mx.inputs["Factor"])
        ia, ib = (2, 3) if dtype == "FLOAT" else (6, 7)
        for i, v in ((ia, a), (ib, b)):
            Lk(v, mx.inputs[i])
        return mx.outputs[0] if dtype == "FLOAT" else mx.outputs[2]

    u, v = sep.outputs[0], sep.outputs[1]
    mask = mth("MULTIPLY",
               mth("MULTIPLY", mth("GREATER_THAN", u, -0.0001), mth("LESS_THAN", u, 1.0001)),
               mth("MULTIPLY", mth("GREATER_THAN", v, -0.0001), mth("LESS_THAN", v, 1.0001)))
    uc = mth("MINIMUM", mth("MAXIMUM", u, 0.0), 1.0)
    vc = mth("MINIMUM", mth("MAXIMUM", v, 0.0), 1.0)
    face_i = mth("ROUND", _attr(nt, "face", "Fac"))
    au = mth("ADD", mth("MULTIPLY_ADD", uc, 0.98 / n, 0.01 / n), mth("DIVIDE", face_i, n))
    comb = N.new("ShaderNodeCombineXYZ"); Lk(au, comb.inputs[0]); Lk(vc, comb.inputs[1])
    local = N.new("ShaderNodeCombineXYZ"); Lk(uc, local.inputs[0]); Lk(vc, local.inputs[1])

    def tex(path, vec, noncolor=False):
        t = N.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(path, check_existing=True)
        t.extension = "EXTEND"; t.interpolation = "Cubic"
        if noncolor:
            t.image.colorspace_settings.name = "Non-Color"
        Lk(vec, t.inputs[0])
        return t

    t_open, t_blink = tex(open_p, comb.outputs[0]), tex(blink_p, comb.outputs[0])
    t_burn = tex(burn_p, local.outputs[0], True)
    blink = _attr(nt, "blink", "Fac")
    fcol = mix("RGBA", blink, t_open.outputs["Color"], t_blink.outputs["Color"])
    falpha = mth("MULTIPLY", mix("FLOAT", blink, t_open.outputs["Alpha"], t_blink.outputs["Alpha"]), mask)
    # sunburn: skin = burnt red, skin2 = original tone kept inside the sunglasses-shaped mask
    burn_f = mth("MULTIPLY", mth("MULTIPLY", t_burn.outputs["Color"], _attr(nt, "burn", "Fac")), mask)
    skin = mix("RGBA", burn_f, _attr(nt, "skin"), _attr(nt, "skin2"))
    Lk(mix("RGBA", falpha, skin, fcol), bsdf.inputs["Base Color"])
    return m


def _head_uvs(head):
    """Front face -> 0..1 tile space; every other face far outside (masked to skin)."""
    me = head.data
    uv = me.uv_layers.get("UVMap") or me.uv_layers.new(name="UVMap")
    xs = [v.co.x for v in me.vertices]; zs = [v.co.z for v in me.vertices]
    w, h = max(xs) - min(xs), max(zs) - min(zs)
    for poly in me.polygons:
        front = poly.normal.y < -0.9
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            uv.data[li].uv = ((co.x + w / 2) / w, (co.z + h / 2) / h) if front else (-2.0, -2.0)


# ---------------------------------------------------------------------------
# Hair styles
# ---------------------------------------------------------------------------
def _short(w, d, h):
    return [((w + 0.04, d + 0.04, 0.17), (0, 0, h / 2 - 0.035), (0, 0, 0)),
            ((w + 0.04, 0.11, h * 0.52), (0, d / 2 - 0.02, h * 0.14), (0, 0, 0))]


HAIR_STYLES = {
    # (dims, centre relative to head centre, rotation deg)
    "side_part": lambda w, d, h: [
        ((w + 0.05, d + 0.05, 0.20), (0, 0, h / 2 - 0.03), (0, 0, 0)),
        ((w + 0.05, 0.12, h * 0.62), (0, d / 2 - 0.02, h * 0.10), (0, 0, 0)),
        ((0.07, d * 0.55, h * 0.26), (w / 2 + 0.005, 0.13, h * 0.24), (0, 0, 0)),
        ((0.07, d * 0.55, h * 0.26), (-w / 2 - 0.005, 0.13, h * 0.24), (0, 0, 0)),
        ((w * 0.70, 0.13, 0.17), (-0.07, -d / 2 - 0.015, h / 2 - 0.10), (0, 9, 0)),
    ],
    "short": _short,
    "bun": lambda w, d, h: _short(w, d, h) + [
        ((0.30, 0.28, 0.20), (0, 0.10, h / 2 + 0.12), (0, 0, 0)),
        ((w * 0.86, 0.09, 0.10), (0, -d / 2 - 0.005, h / 2 - 0.08), (0, 0, 0)),
    ],
    "ponytail": lambda w, d, h: _short(w, d, h) + [
        ((w * 0.92, 0.1, 0.13), (0, -d / 2 - 0.01, h / 2 - 0.09), (0, 0, 0)),
        ((0.2, 0.18, 0.46), (0, d / 2 + 0.11, h * 0.02), (-18, 0, 0)),
    ],
    "curly": lambda w, d, h: [((w + 0.04, d + 0.04, 0.12), (0, 0, h / 2 - 0.01), (0, 0, 0))] + [
        ((0.22, 0.22, 0.16), (x, y, h / 2 + 0.06), (0, 0, 0))
        for x in (-0.24, 0.0, 0.24) for y in (-0.18, 0.06, 0.24)] + [
        ((w + 0.06, 0.14, h * 0.45), (0, d / 2 - 0.01, h * 0.15), (0, 0, 0))],
    "buzz": lambda w, d, h: [((w + 0.02, d + 0.02, 0.07), (0, 0, h / 2 - 0.01), (0, 0, 0))],
}


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------
def build_character(name, look, coll=None):
    """look keys: colors{role: hex}, overrides{}, scale, hair_style, outfit, face_set, glasses,
    face(bool), accessories[list]."""
    p = dict(BASE, **look.get("overrides", {}))
    L = layout(p)
    coll = coll or lib.collection(name)
    arm = build_rig(name, L, coll)
    flat = flat_material("FLAT")
    B, BH, BS = C.BEVEL_BODY, C.BEVEL_HEAD, C.BEVEL_SMALL
    parts = []

    def part(n, dims, ctr, role, bone, bw=B, rot=(0, 0, 0), mat=None):
        o = lib.block(f"{name}_{n}", dims, ctr, mat or flat, bw, coll, rot)
        lib.parent_to_bone(o, arm, bone)
        o["part"], o["role"], o["dims"] = n, role, list(dims)
        parts.append(o)
        return o

    hz, tt = L["hip_z"], L["torso_top"]
    part("torso", (p["torso_w"], p["torso_d"], p["torso_h"]), (0, 0, hz + p["torso_h"] / 2), "shirt", "spine")
    part("neck", (0.30, 0.28, p["neck_h"] + 0.06), (0, 0, tt + p["neck_h"] / 2), "skin", "neck", 0.02)
    head = part("head", (p["head_w"], p["head_d"], p["head_h"]), (0, 0, L["head_cz"]), "skin", "head", BH)
    for side, s in (("L", 1), ("R", -1)):
        ax, lx = s * L["arm_x"], s * L["leg_x"]
        part(f"upper_arm.{side}", (p["arm_w"], p["arm_d"], p["upper_arm_h"] + 0.02),
             (ax, 0, tt - p["upper_arm_h"] / 2 + 0.01), "sleeve", f"upper_arm.{side}")
        part(f"lower_arm.{side}", (p["arm_w"] - 0.01, p["arm_d"] - 0.01, p["forearm_h"] + 0.04),
             (ax, 0, L["elbow_z"] - p["forearm_h"] / 2 + 0.01), "skin", f"lower_arm.{side}")
        part(f"hand.{side}", (L["hand_w"], L["hand_d"], p["hand_h"]),
             (ax, 0, L["wrist_z"] - p["hand_h"] / 2), "skin", f"hand.{side}", 0.06)
        part(f"thumb.{side}", (0.10, 0.11, 0.16),
             (ax - s * 0.07, -L["hand_d"] / 2 - 0.035, L["wrist_z"] - 0.09), "skin", f"thumb.{side}", BS, rot=(-8, 0, 0))
        part(f"upper_leg.{side}", (p["leg_w"], p["leg_d"], p["thigh_h"] + 0.02),
             (lx, 0, hz - p["thigh_h"] / 2), "pants", f"upper_leg.{side}")
        part(f"lower_leg.{side}", (p["leg_w"] - 0.01, p["leg_d"] - 0.01, p["shin_h"]),
             (lx, 0, p["shin_h"] / 2), "skin", f"lower_leg.{side}")
        part(f"shoe.{side}", (p["leg_w"] + 0.03, p["leg_d"] + 0.10, 0.15),
             (lx, -0.05, 0.075), "shoes", f"lower_leg.{side}", 0.05)

    style = look.get("hair_style")
    if style:
        for i, (dims, rel, rot) in enumerate(HAIR_STYLES[style](p["head_w"], p["head_d"], p["head_h"])):
            bw = min(dims) * 0.42 if style == "bun" and i == 2 else 0.05
            part(f"hair{i}", dims, (rel[0], rel[1], L["head_cz"] + rel[2]), "hair", "head", bw, rot)

    for acc in look.get("accessories", []):
        ACCESSORIES[acc](part, p, L)

    if look.get("face", True):
        _head_uvs(head)
        head.data.materials.clear()
        head.data.materials.append(head_material(look.get("face_set", "face"), look.get("glasses", False)))
    head["face"], head["blink"], head["burn"] = 0.0, 0.0, 0.0

    if look.get("outfit"):
        apply_outfit(name, parts, look["outfit"])

    arm.scale = (look.get("scale", 1.0),) * 3
    arm["character"] = name
    arm["layout"] = {k: float(v) for k, v in L.items()}
    set_colors(arm, look["colors"])
    return arm, parts


# ---------------------------------------------------------------------------
# Accessories (hats, rings, props) — all parented to bones, coloured by role
# ---------------------------------------------------------------------------
def _ops_mesh(kind, **kw):
    getattr(bpy.ops.mesh, f"primitive_{kind}_add")(**kw)
    o = bpy.context.active_object
    o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons))
    me = o.data
    bpy.data.objects.remove(o)
    return me


def _mesh_part(part, n, me, ctr, role, bone, mat, rot=(0, 0, 0), bevel_w=0.0):
    """Register a primitive mesh as a parented character part (uses part() bookkeeping)."""
    holder = part(n, (0.01, 0.01, 0.01), ctr, role, bone, 0, rot=rot, mat=mat)
    old = holder.data
    holder.data = me
    bpy.data.meshes.remove(old)
    me.materials.clear()
    me.materials.append(mat)
    if bevel_w:
        lib.bevel(holder, bevel_w, 2)
    return holder


def _acc_badge(part, p, L):
    part("badge", (0.17, 0.025, 0.22), (-0.21, -p["torso_d"] / 2 - 0.018, L["hip_z"] + p["torso_h"] * 0.52),
         "fixed", "spine", 0.01)


def _acc_ring(part, p, L, duck=False):
    R = max(p["torso_w"], p["torso_d"]) / 2 + 0.14
    z = L["hip_z"] + 0.08
    me = _ops_mesh("torus", major_radius=R, minor_radius=0.15, major_segments=40, minor_segments=14)
    _mesh_part(part, "ring", me, (0, 0, z), "ring", "spine", ring_material())
    if duck:
        part("duck_head", (0.24, 0.24, 0.26), (0, -R - 0.06, z + 0.24), "duck", "spine", 0.08)
        part("duck_beak", (0.14, 0.12, 0.07), (0, -R - 0.22, z + 0.2), "beak", "spine", 0.03)
        for s in (-1, 1):
            part(f"duck_eye{s}", (0.04, 0.02, 0.05), (s * 0.06, -R - 0.185, z + 0.3), "eye", "spine", 0.008)


def _acc_sunglasses(part, p, L):
    g = flat_material("GLOSSY")
    part("sunglasses", (p["head_w"] * 0.80, 0.05, 0.13), (0, -p["head_d"] / 2 - 0.02, L["head_cz"]),
         "glasses", "head", 0.03, mat=g)
    for s in (-1, 1):
        part(f"sunglasses_arm{s}", (0.03, p["head_d"] * 0.75, 0.03),
             (s * (p["head_w"] / 2 + 0.01), -0.05, L["head_cz"] + 0.03), "glasses", "head", 0.01, mat=g)


def _acc_bucket_hat(part, p, L):
    top = L["head_cz"] + p["head_h"] / 2
    part("hat_crown", (p["head_w"] + 0.08, p["head_d"] + 0.08, 0.26), (0, 0, top + 0.02), "hat", "head", 0.07)
    part("hat_brim", (p["head_w"] + 0.34, p["head_d"] + 0.34, 0.05), (0, 0, top - 0.09), "hat", "head", 0.025)


def _acc_cap_back(part, p, L):
    top = L["head_cz"] + p["head_h"] / 2
    part("cap_crown", (p["head_w"] + 0.05, p["head_d"] + 0.05, 0.2), (0, 0, top - 0.01), "hat", "head", 0.06)
    part("cap_bill", (p["head_w"] * 0.72, 0.30, 0.04), (0, p["head_d"] / 2 + 0.13, top - 0.08), "hat2", "head", 0.02,
         rot=(8, 0, 0))


def _acc_sun_hat(part, p, L):
    top = L["head_cz"] + p["head_h"] / 2
    part("hat_crown", (p["head_w"] * 0.9, p["head_d"] * 0.9, 0.2), (0, 0, top + 0.06), "hat", "head", 0.08)
    me = _ops_mesh("cylinder", radius=0.62, depth=0.04, vertices=32)
    _mesh_part(part, "hat_brim", me, (0, 0, top - 0.03), "hat", "head", flat_material("FLAT"), bevel_w=0.015)
    part("hat_band", (p["head_w"] * 0.92, p["head_d"] * 0.92, 0.06), (0, 0, top + 0.0), "hat2", "head", 0.02)


def _acc_towel(part, p, L):
    tt = L["torso_top"]; x = 0.24; d = p["torso_d"]
    part("towel_front", (0.26, 0.05, 0.50), (x, -d / 2 - 0.03, tt - 0.22), "towel", "spine", 0.02)
    part("towel_back", (0.26, 0.05, 0.62), (x, d / 2 + 0.03, tt - 0.28), "towel", "spine", 0.02)
    part("towel_top", (0.26, d + 0.11, 0.05), (x, 0, tt + 0.02), "towel", "spine", 0.02)


def _acc_noodle(part, p, L):
    me = _ops_mesh("cylinder", radius=0.065, depth=1.45, vertices=12)
    _mesh_part(part, "noodle", me, (-L["arm_x"], -0.3, L["wrist_z"] - 0.06), "noodle", "hand.R",
               flat_material("SATIN"), rot=(62, 0, 0), bevel_w=0.02)


def _acc_armbands(part, p, L):
    for side, s in (("L", 1), ("R", -1)):
        me = _ops_mesh("torus", major_radius=p["arm_w"] / 2 + 0.08, minor_radius=0.08, major_segments=24, minor_segments=10)
        _mesh_part(part, f"armband.{side}", me, (s * L["arm_x"], 0, L["elbow_z"] + 0.14), "ring",
                   f"upper_arm.{side}", ring_material())


def _acc_stand(part, p, L):
    sat = flat_material("SATIN")
    _mesh_part(part, "stand_base", _ops_mesh("cylinder", radius=0.45, depth=0.08, vertices=32),
               (0, 0, -0.04), "stand", "root", sat, bevel_w=0.02)
    _mesh_part(part, "stand_pole", _ops_mesh("cylinder", radius=0.035, depth=0.9, vertices=12),
               (0, 0.24, 0.45), "stand", "root", sat)


ACCESSORIES = {
    "badge": _acc_badge, "ring": _acc_ring, "duck_ring": lambda pt, p, L: _acc_ring(pt, p, L, duck=True),
    "sunglasses": _acc_sunglasses, "bucket_hat": _acc_bucket_hat, "cap_back": _acc_cap_back,
    "sun_hat": _acc_sun_hat, "towel": _acc_towel, "noodle": _acc_noodle, "armbands": _acc_armbands,
    "stand": _acc_stand,
}


# ---------------------------------------------------------------------------
# Colours, faces, blinking, copying
# ---------------------------------------------------------------------------
def _lin(c):
    return list(C.hex2rgb(c)[:3]) if isinstance(c, str) else list(c)[:3]


def head_of(arm):
    return next(o for o in arm.children if o.get("part") == "head")


DEFAULT_COLORS = dict(duck="#FFD43B", beak="#FF8A1F", eye="#111111", fixed="#FFFFFF", glasses="#16161A",
                      stand="#EDEDEA", tint1="#FFFFFF", tint2="#FFFFFF", hat="#FFFFFF", hat2="#FFFFFF",
                      ring="#FF4D6D", towel="#FF5A5F", noodle="#7CFC6A", shirt="#FFFFFF", sleeve="#FFFFFF",
                      pants="#334477", hair="#2A1B14", shoes="#222222")


def set_colors(arm, colors):
    """colors: {role: hex}. Merges with what the character already has."""
    prev = dict(arm["colors_src"]) if "colors_src" in arm else {}
    col = {**DEFAULT_COLORS, **prev, **colors}
    arm["colors_src"] = col
    for o in arm.children:
        o["skin"] = _lin(col["skin"])
        o["skin2"] = _lin(col["skin"])
        o["tint1"], o["tint2"] = _lin(col["tint1"]), _lin(col["tint2"])
        o["col"] = _lin(col.get(o.get("role", "fixed"), col["skin"]))
    head_of(arm)["burn"] = 0.0


def sunburn(arm, amount=1.0):
    """Red skin everywhere, with the original tone kept where the sunglasses were."""
    base = C.hex2rgb(arm["colors_src"]["skin"])[:3]
    burnt = (0.62, 0.075, 0.045)           # linear sunburn red
    k = 0.8 * amount
    red = [base[i] * (1 - k) + burnt[i] * k for i in range(3)]
    for o in arm.children:
        o["skin2"] = list(base)
        o["skin"] = red
        if o.get("role") == "skin":
            o["col"] = red
    head_of(arm)["burn"] = float(amount)


def _constant(obj, path):
    ad = obj.animation_data
    if not ad or not ad.action:
        return
    for fc in _fcurves(ad):
        if fc.data_path == path:
            for k in fc.keyframe_points:
                k.interpolation = "CONSTANT"


def _fcurves(ad):
    """F-curves of an action in Blender 4.4+ (layered/slotted actions) or older."""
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


def set_face(arm, expr, frame=None):
    """Set (and optionally key, constant interpolation = instant switch) a face expression."""
    import faces
    head = head_of(arm)
    head["face"] = float(faces.FACE[expr] if isinstance(expr, str) else expr)
    if frame is not None:
        head.keyframe_insert('["face"]', frame=frame)
        _constant(head, '["face"]')


def add_auto_blink(arm, start, end, seed=0, fps=None):
    """Blink every 2-4 s with a per-character random offset; each blink lasts 3 frames."""
    fps = fps or C.FPS
    rng = random.Random(seed)
    head = head_of(arm)
    f = start + rng.randint(int(0.3 * fps), int(2.0 * fps))
    head["blink"] = 0.0
    head.keyframe_insert('["blink"]', frame=start)
    while f < end:
        head["blink"] = 1.0; head.keyframe_insert('["blink"]', frame=f)
        head["blink"] = 0.0; head.keyframe_insert('["blink"]', frame=f + 3)
        f += rng.randint(2 * fps, 4 * fps)
    _constant(head, '["blink"]')


def copy_character(tmpl, new_name, coll, colors=None, location=(0, 0, 0), rot_z=0.0):
    """Copy a template (meshes/materials shared) and give it its own colours."""
    arm = tmpl.copy()
    arm.data = tmpl.data
    arm.name = new_name + "_rig"
    arm.animation_data_clear()
    coll.objects.link(arm)
    for c in tmpl.children:
        o = c.copy()
        o.animation_data_clear()
        ptype, pbone, pinv = c.parent_type, c.parent_bone, c.matrix_parent_inverse.copy()
        o.parent = arm
        o.parent_type, o.parent_bone = ptype, pbone
        o.matrix_parent_inverse = pinv
        o.name = c.name.replace(tmpl["character"], new_name, 1)
        o.hide_render = False
        o.hide_viewport = False
        coll.objects.link(o)
    arm.hide_render = True
    arm["character"] = new_name
    arm.location = location
    arm.rotation_euler = (0, 0, math.radians(rot_z))
    if colors:
        set_colors(arm, colors)
    return arm


# ---------------------------------------------------------------------------
def apply_outfit(name, parts, painter_name):
    """Paint the flat clothing atlas and UV-wrap it onto the body blocks."""
    import outfit
    painter = getattr(outfit, "paint_" + painter_name)
    textured = ("torso", "upper_arm", "lower_arm", "upper_leg", "lower_leg", "badge")
    tex_parts = [o for o in parts if o["part"].split(".")[0] in textured]
    regions, size = outfit.pack([(o["part"], tuple(o["dims"])) for o in tex_parts])
    cv = outfit.Canvas(size)
    painter(cv, regions)
    cv.fabric()
    paths = [os.path.join(C.TEXTURES, f"{painter_name}_outfit{s}.png") for s in ("", "_bump", "_mask")]
    cv.save(*paths)
    mat = outfit.atlas_material(f"OUTFIT_{painter_name}", *paths)
    for o in tex_parts:
        outfit.assign_uvs(o, regions[o["part"]], size)
        o.data.materials.clear()
        o.data.materials.append(mat)


# ---------------------------------------------------------------------------
# The cast (templates; crowds are copies of these with new colours)
# ---------------------------------------------------------------------------
HERO_LOOK = dict(
    colors=dict(skin=C.HERO_SKIN, hair=C.HERO_HAIR, shoes="#1B1B1F"),
    hair_style="side_part", accessories=["badge"], outfit="hero",
)
GRANDMA_LOOK = dict(
    colors=dict(skin="#F1CDB4", hair="#86858F", shoes="#F2A7C3"),
    overrides=dict(thigh_h=0.34, shin_h=0.32, torso_h=0.74, upper_arm_h=0.37, forearm_h=0.30),
    hair_style="bun", outfit="grandma", face_set="face_glasses", glasses=True,
)
MANNEQUIN_LOOK = dict(
    colors=dict(skin="#F3F2EE", shirt="#F3F2EE", sleeve="#F3F2EE", pants="#F3F2EE", shoes="#F3F2EE", stand="#D9D6CF"),
    face=False, accessories=["stand"],
)
CROWD_LOOKS = {
    "CROWD_A": dict(colors=dict(skin="#C98E62", hair="#2B1D14", shoes="#C98E62", tint1="#FF7A2F", tint2="#20B8B0",
                                ring="#FF4D6D"),
                    hair_style="short", outfit="swim_trunks", accessories=["ring"]),
    "CROWD_B": dict(colors=dict(skin="#EBB58E", hair="#6B3B1F", shoes="#EBB58E", tint1="#FF6FAE", tint2="#FFFFFF"),
                    hair_style="ponytail", outfit="swimsuit_dots", accessories=["sunglasses"]),
    "CROWD_B2": dict(colors=dict(skin="#7E5233", hair="#1A120D", shoes="#7E5233", tint1="#6EC3FF", tint2="#FFFFFF"),
                     hair_style="ponytail", outfit="swimsuit_stripes", accessories=["sunglasses"]),
    "CROWD_C": dict(colors=dict(skin="#F6D2B4", hair="#7A5A3A", shoes="#6B4A2E", tint1="#1FA3A0", tint2="#C8B48A",
                                hat="#E9DFC6", towel="#FF5A5F"),
                    hair_style="short", outfit="hawaiian", accessories=["bucket_hat", "towel"]),
    "CROWD_D": dict(colors=dict(skin="#A8714A", hair="#1E1410", shoes="#3A86FF", tint1="#FFD23F", tint2="#3A86FF",
                                hat="#E63946", hat2="#E63946", noodle="#7CFC6A"),
                    hair_style="short", outfit="tank", accessories=["cap_back", "noodle"]),
    "CROWD_E": dict(colors=dict(skin="#5A3A24", hair="#120C08", shoes="#5A3A24", tint1="#8E7CFF", tint2="#FF9F1C",
                                hat="#FFF1C9", hat2="#FF5D8F", ring="#FFD43B"),
                    hair_style="curly", outfit="rashguard", accessories=["sun_hat", "armbands", "duck_ring"],
                    scale=0.8),
}
