"""Base Roblox-style blocky character: shared proportions + identical rig for everyone.

Character faces -Y. Its LEFT is +X (suffix .L).

Rotation conventions (pose bones, XYZ euler, degrees):
  limbs (point down):  X- = swing forward,  X+ = swing back,
                       Z- = out sideways on .L, Z+ = out sideways on .R
                       elbow/knee bend: lower_arm X- (forearm forward/up), lower_leg X+ (knee)
  spine/neck/head (point up): X+ = lean/nod forward, Y = turn (twist), Z = tilt sideways
"""
import math
import os

import bpy
from mathutils import Vector

import lib
from lib import C

# Base proportions (metres). Extras override some of these via `scale`/`overrides`.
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
    """All the key heights / offsets derived from proportions."""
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
    return arm


# ---------------------------------------------------------------------------
HAIR_STYLES = {
    # Each piece: (dims, centre relative to head centre, rotation deg). w/d/h = head dims.
    "side_part": lambda w, d, h: [
        ((w + 0.05, d + 0.05, 0.20), (0, 0, h / 2 - 0.03), (0, 0, 0)),             # cap
        ((w + 0.05, 0.12, h * 0.62), (0, d / 2 - 0.02, h * 0.10), (0, 0, 0)),       # back
        ((0.07, d * 0.55, h * 0.26), (w / 2 + 0.005, 0.13, h * 0.24), (0, 0, 0)),   # sideburn L
        ((0.07, d * 0.55, h * 0.26), (-w / 2 - 0.005, 0.13, h * 0.24), (0, 0, 0)),  # sideburn R
        ((w * 0.70, 0.13, 0.17), (-0.07, -d / 2 - 0.015, h / 2 - 0.10), (0, 9, 0)),  # swoop fringe
    ],
}


def build_character(name, look, overrides=None, scale=1.0, coll=None):
    """look: dict of hex colours: skin, shirt, sleeve, pants, shin, shoes, hair; hair_style."""
    p = dict(BASE, **(overrides or {}))
    L = layout(p)
    coll = coll or lib.collection(name)
    arm = build_rig(name, L, coll)

    mat = {k: lib.principled(f"{name}_{k}", v, rough=0.55 if k != "hair" else 0.6,
                             coat=0.2 if k in ("skin", "shoes") else 0.08)
           for k, v in look.items() if isinstance(v, str) and v.startswith("#")}
    B, BH, BS = C.BEVEL_BODY, C.BEVEL_HEAD, C.BEVEL_SMALL
    parts = []

    def part(n, dims, ctr, m, bone, bw=B, rot=(0, 0, 0)):
        o = lib.block(f"{name}_{n}", dims, ctr, mat.get(m), bw, coll, rot)
        lib.parent_to_bone(o, arm, bone)
        o["part"] = n
        o["dims"] = list(dims)
        parts.append(o)
        return o

    hz, tt = L["hip_z"], L["torso_top"]
    part("torso", (p["torso_w"], p["torso_d"], p["torso_h"]), (0, 0, hz + p["torso_h"] / 2), "shirt", "spine")
    part("neck", (0.30, 0.28, p["neck_h"] + 0.06), (0, 0, tt + p["neck_h"] / 2), "skin", "neck", 0.02)
    part("head", (p["head_w"], p["head_d"], p["head_h"]), (0, 0, L["head_cz"]), "skin", "head", BH)

    for side, s in (("L", 1), ("R", -1)):
        ax, lx = s * L["arm_x"], s * L["leg_x"]
        part(f"upper_arm.{side}", (p["arm_w"], p["arm_d"], p["upper_arm_h"] + 0.02),
             (ax, 0, tt - p["upper_arm_h"] / 2 + 0.01), "sleeve", f"upper_arm.{side}")
        part(f"lower_arm.{side}", (p["arm_w"] - 0.01, p["arm_d"] - 0.01, p["forearm_h"] + 0.04),
             (ax, 0, L["elbow_z"] - p["forearm_h"] / 2 + 0.01), "skin", f"lower_arm.{side}")
        part(f"hand.{side}", (L["hand_w"], L["hand_d"], p["hand_h"]),
             (ax, 0, L["wrist_z"] - p["hand_h"] / 2), "skin", f"hand.{side}", 0.06)
        part(f"thumb.{side}", (0.10, 0.11, 0.16),
             (ax - s * 0.07, -L["hand_d"] / 2 - 0.035, L["wrist_z"] - 0.09), "skin", f"thumb.{side}", BS,
             rot=(-8, 0, 0))
        part(f"upper_leg.{side}", (p["leg_w"], p["leg_d"], p["thigh_h"] + 0.02),
             (lx, 0, hz - p["thigh_h"] / 2), "pants", f"upper_leg.{side}")
        part(f"lower_leg.{side}", (p["leg_w"] - 0.01, p["leg_d"] - 0.01, p["shin_h"]),
             (lx, 0, p["shin_h"] / 2), "shin", f"lower_leg.{side}")
        part(f"shoe.{side}", (p["leg_w"] + 0.03, p["leg_d"] + 0.10, 0.15),
             (lx, -0.05, 0.075), "shoes", f"lower_leg.{side}", 0.05)

    style = look.get("hair_style")
    if style:
        for i, (dims, rel, rot) in enumerate(HAIR_STYLES[style](p["head_w"], p["head_d"], p["head_h"])):
            ctr = (rel[0], rel[1], L["head_cz"] + rel[2])
            part(f"hair{i}", dims, ctr, "hair", "head", 0.05, rot)

    if look.get("badge"):   # lanyard ID card hanging on the chest (char's right side)
        part("badge", (0.17, 0.025, 0.22), (-0.21, -p["torso_d"] / 2 - 0.018, hz + p["torso_h"] * 0.52),
             None, "spine", 0.01)

    head = next(o for o in parts if o["part"] == "head")
    if look.get("face", True):
        apply_face(name, head, arm, look["skin"], look.get("face_set", "face"), look.get("glasses", False))

    if look.get("outfit"):
        apply_outfit(name, parts, look["outfit"])

    if scale != 1.0:
        arm.scale = (scale,) * 3
    arm["character"] = name
    arm["layout"] = {k: float(v) for k, v in L.items()}
    return arm, parts


def apply_face(name, head, arm, skin_hex, prefix="face", with_glasses=False):
    """Painted face on the head front. Switch with arm["face"] (index into faces.EXPRESSIONS)
    and arm["blink"] (0/1); key both with CONSTANT interpolation (see set_face / add_auto_blink)."""
    import faces
    open_p = os.path.join(C.FACES, f"{prefix}_atlas.png")
    blink_p = os.path.join(C.FACES, f"{prefix}_atlas_blink.png")
    if not os.path.exists(open_p):
        faces.build_atlases(C.FACES, prefix, with_glasses)
    n = len(faces.EXPRESSIONS)

    # UVs: front face -> 0..1 tile space; every other face far outside (masked to skin)
    me = head.data
    uv = me.uv_layers.get("UVMap") or me.uv_layers.new(name="UVMap")
    xs = [v.co.x for v in me.vertices]; zs = [v.co.z for v in me.vertices]
    w, h = max(xs) - min(xs), max(zs) - min(zs)
    for poly in me.polygons:
        front = poly.normal.y < -0.9
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            uv.data[li].uv = ((co.x + w / 2) / w, (co.z + h / 2) / h) if front else (-2.0, -2.0)

    m = bpy.data.materials.new(f"{name}_head")
    m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; Lk = nt.links.new
    bsdf = N["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.5
    bsdf.inputs["Coat Weight"].default_value = 0.2
    tc = N.new("ShaderNodeTexCoord")
    sep = N.new("ShaderNodeSeparateXYZ"); Lk(tc.outputs["UV"], sep.inputs[0])

    def math_node(op, a, b=None, c=None, clamp=False):
        mn = N.new("ShaderNodeMath"); mn.operation = op; mn.use_clamp = clamp
        for i, v in enumerate((a, b, c)):
            if v is None: continue
            if isinstance(v, (int, float)): mn.inputs[i].default_value = v
            else: Lk(v, mn.inputs[i])
        return mn.outputs[0]

    u, v = sep.outputs[0], sep.outputs[1]
    mask = math_node("MULTIPLY",
                     math_node("MULTIPLY", math_node("GREATER_THAN", u, -0.0001), math_node("LESS_THAN", u, 1.0001)),
                     math_node("MULTIPLY", math_node("GREATER_THAN", v, -0.0001), math_node("LESS_THAN", v, 1.0001)))
    face_val = N.new("ShaderNodeValue"); face_val.label = "face"
    blink_val = N.new("ShaderNodeValue"); blink_val.label = "blink"
    uc = math_node("MINIMUM", math_node("MAXIMUM", u, 0.0), 1.0)
    vc = math_node("MINIMUM", math_node("MAXIMUM", v, 0.0), 1.0)
    # tile-local u squeezed slightly so linear filtering never reads the neighbour tile
    au = math_node("ADD", math_node("MULTIPLY_ADD", uc, 0.98 / n, 0.01 / n), math_node("DIVIDE", face_val.outputs[0], n))
    comb = N.new("ShaderNodeCombineXYZ"); Lk(au, comb.inputs[0]); Lk(vc, comb.inputs[1])
    texs = []
    for pth in (open_p, blink_p):
        t = N.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(pth, check_existing=True)
        t.extension = "EXTEND"; t.interpolation = "Cubic"
        Lk(comb.outputs[0], t.inputs[0]); texs.append(t)
    mixc = N.new("ShaderNodeMix"); mixc.data_type = "RGBA"
    Lk(blink_val.outputs[0], mixc.inputs["Factor"]); Lk(texs[0].outputs["Color"], mixc.inputs[6]); Lk(texs[1].outputs["Color"], mixc.inputs[7])
    mixa = N.new("ShaderNodeMix"); mixa.data_type = "FLOAT"
    Lk(blink_val.outputs[0], mixa.inputs["Factor"]); Lk(texs[0].outputs["Alpha"], mixa.inputs[2]); Lk(texs[1].outputs["Alpha"], mixa.inputs[3])
    alpha = math_node("MULTIPLY", mixa.outputs[0], mask)
    final = N.new("ShaderNodeMix"); final.data_type = "RGBA"
    final.inputs[6].default_value = C.hex2rgb(skin_hex)
    Lk(alpha, final.inputs["Factor"]); Lk(mixc.outputs[2], final.inputs[7])
    Lk(final.outputs[2], bsdf.inputs["Base Color"])

    # drivers: rig custom props -> value nodes
    arm["face"] = 0
    arm["blink"] = 0
    for node, prop in ((face_val, "face"), (blink_val, "blink")):
        fc = node.outputs[0].driver_add("default_value")
        drv = fc.driver; drv.type = "AVERAGE"
        var = drv.variables.new(); var.name = prop; var.type = "SINGLE_PROP"
        var.targets[0].id_type = "OBJECT"; var.targets[0].id = arm
        var.targets[0].data_path = f'["{prop}"]'
    head.data.materials.clear()
    head.data.materials.append(m)
    return m


def set_face(arm, expr, frame):
    """Key a face swap (constant interpolation = instant switch)."""
    import faces
    arm["face"] = faces.FACE[expr] if isinstance(expr, str) else int(expr)
    arm.keyframe_insert('["face"]', frame=frame)
    _constant(arm, '["face"]')


def add_auto_blink(arm, start, end, seed=0, fps=None):
    """Blink every 2-4 s with a per-character random offset; each blink lasts 3 frames."""
    import random
    fps = fps or C.FPS
    rng = random.Random(seed)
    f = start + rng.randint(int(0.3 * fps), int(2.0 * fps))
    arm["blink"] = 0
    arm.keyframe_insert('["blink"]', frame=start)
    while f < end:
        arm["blink"] = 1; arm.keyframe_insert('["blink"]', frame=f)
        arm["blink"] = 0; arm.keyframe_insert('["blink"]', frame=f + 3)
        f += rng.randint(2 * fps, 4 * fps)
    _constant(arm, '["blink"]')


def _constant(arm, path):
    ad = arm.animation_data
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
    cpath = os.path.join(C.TEXTURES, f"{name}_outfit.png")
    bpath = os.path.join(C.TEXTURES, f"{name}_outfit_bump.png")
    cv.save(cpath, bpath)
    mat = outfit.atlas_material(f"{name}_outfit", cpath, bpath)
    for o in tex_parts:
        outfit.assign_uvs(o, regions[o["part"]], size)
        o.data.materials.clear()
        o.data.materials.append(mat)


HERO_LOOK = dict(
    skin=C.HERO_SKIN, shirt="#F4F1EA", sleeve="#F4F1EA", pants="#1F2F5C",
    shin=C.HERO_SKIN, shoes="#1B1B1F", hair=C.HERO_HAIR, hair_style="side_part",
    badge=True, outfit="hero",
)
