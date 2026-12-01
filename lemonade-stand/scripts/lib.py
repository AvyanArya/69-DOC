"""Small helper library shared by every Blender script (run with the bpy module)."""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config as C  # noqa: E402


# ---------------------------------------------------------------------------
# Scene
# ---------------------------------------------------------------------------
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return bpy.context.scene


def collection(name, parent=None):
    coll = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    parent = parent or bpy.context.scene.collection
    if coll.name not in [c.name for c in parent.children]:
        parent.children.link(coll)
    return coll


def link(obj, coll):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    coll.objects.link(obj)


# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------
def principled(name, color, rough=0.5, coat=0.15, metallic=0.0, emission=None, strength=0.0):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = C.hex2rgb(color) if isinstance(color, str) else color
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = 0.3
    if emission:
        b.inputs["Emission Color"].default_value = C.hex2rgb(emission)
        b.inputs["Emission Strength"].default_value = strength
    return m


# ---------------------------------------------------------------------------
# Geometry
# ---------------------------------------------------------------------------
def box_mesh(name, dims):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(dims), verts=bm.verts)
    bm.to_mesh(me)
    bm.free()
    return me


def bevel(obj, width, segments=None):
    mod = obj.modifiers.new("Bevel", "BEVEL")
    mod.width = width
    mod.segments = segments or C.BEVEL_SEGMENTS
    mod.profile = 0.5            # circular = soft rounded toy edge
    mod.limit_method = "NONE"
    mod.harden_normals = True
    mod.use_clamp_overlap = True
    obj.data.polygons.foreach_set("use_smooth", [True] * len(obj.data.polygons))
    return mod


def block(name, dims, center, mat=None, bevel_w=None, coll=None, rot=(0, 0, 0)):
    """A soft rounded block, origin at its centre."""
    obj = bpy.data.objects.new(name, box_mesh(name, dims))
    obj.location = center
    obj.rotation_euler = Euler([math.radians(a) for a in rot])
    (coll or bpy.context.scene.collection).objects.link(obj)
    if mat:
        obj.data.materials.append(mat)
    if bevel_w is None:
        bevel_w = C.BEVEL_BODY
    if bevel_w > 0:
        bevel(obj, min(bevel_w, min(dims) * 0.45))
    return obj


def parent_to_bone(obj, arm, bone_name):
    """Parent keeping the current world transform (rest pose)."""
    bpy.context.view_layer.update()
    world = obj.matrix_world.copy()
    obj.parent = arm
    obj.parent_type = "BONE"
    obj.parent_bone = bone_name
    pb = arm.pose.bones[bone_name]
    bone_world = arm.matrix_world @ pb.matrix @ Matrix.Translation((0, pb.bone.length, 0))
    obj.matrix_parent_inverse = bone_world.inverted()
    obj.matrix_basis = world


# ---------------------------------------------------------------------------
# Studio, lights, camera, render
# ---------------------------------------------------------------------------
def cyclorama(name="Cyc", color="#E9B98A", width=24, depth=14, radius=3.0, height=12, coll=None):
    """Seamless curved backdrop: floor that bends up into a wall behind (+Y)."""
    prof = [(-depth, 0.0)]
    for i in range(13):
        a = math.radians(90 * i / 12)
        prof.append((4 + radius * math.sin(a), radius - radius * math.cos(a)))
    prof.append((4 + radius, height))
    bm = bmesh.new()
    rows = []
    for x in (-width / 2, width / 2):
        rows.append([bm.verts.new((x, y, z)) for y, z in prof])
    for i in range(len(prof) - 1):
        bm.faces.new((rows[0][i], rows[1][i], rows[1][i + 1], rows[0][i + 1]))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    obj = bpy.data.objects.new(name, me)
    obj.data.materials.append(principled(name + "_mat", color, rough=0.8, coat=0.0))
    (coll or bpy.context.scene.collection).objects.link(obj)
    return obj


def area_light(name, color, power, size, loc, target=(0, 0, 1.2), coll=None):
    ld = bpy.data.lights.new(name, "AREA")
    ld.color = C.hex2rgb(color)[:3]
    ld.energy = power
    ld.shape = "DISK"
    ld.size = size
    obj = bpy.data.objects.new(name, ld)
    obj.location = loc
    obj.visible_camera = False
    look_at(obj, target)
    (coll or bpy.context.scene.collection).objects.link(obj)
    return obj


def look_at(obj, target):
    d = Vector(target) - obj.location
    obj.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def light_rig(subject=(0, 0, 1.2), scale=1.0, coll=None):
    """Warm key (front-left), rim behind, soft cool fill (front-right)."""
    sx, sy, sz = subject
    k, r, f = C.KEY, C.RIM, C.FILL
    area_light("Key", k["color"], k["power"] * scale, k["size"], (sx - 3.2, sy - 3.6, sz + 2.6), subject, coll)
    area_light("Rim", r["color"], r["power"] * scale, r["size"], (sx + 1.6, sy + 3.0, sz + 2.4), subject, coll)
    area_light("Fill", f["color"], f["power"] * scale, f["size"], (sx + 4.0, sy - 3.0, sz + 0.6), subject, coll)


def world(color="#F3C998", strength=None):
    w = bpy.data.worlds.new("World")
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = C.hex2rgb(color)
    bg.inputs["Strength"].default_value = C.WORLD_STRENGTH if strength is None else strength
    bpy.context.scene.world = w
    return w


def camera(loc, target, lens=None, focus_obj=None, fstop=None, coll=None):
    cd = bpy.data.cameras.new("Cam")
    cd.lens = lens or C.LENS_MM
    cd.sensor_width = C.SENSOR_MM
    cd.sensor_fit = "AUTO"
    cam = bpy.data.objects.new("Cam", cd)
    cam.location = loc
    look_at(cam, target)
    (coll or bpy.context.scene.collection).objects.link(cam)
    if fstop:
        cd.dof.use_dof = True
        cd.dof.aperture_fstop = fstop
        if focus_obj is not None:
            cd.dof.focus_object = focus_obj
        else:
            cd.dof.focus_distance = (Vector(target) - Vector(loc)).length
    bpy.context.scene.camera = cam
    return cam


def enable_gpu():
    """Use the best available GPU backend (OptiX/CUDA/HIP/Metal/oneAPI). Returns the backend or None."""
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
    except KeyError:
        return None
    for backend in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
        try:
            prefs.compute_device_type = backend
        except TypeError:
            continue
        prefs.refresh_devices() if hasattr(prefs, "refresh_devices") else prefs.get_devices()
        gpus = [d for d in prefs.devices if d.type != "CPU"]
        if gpus:
            for d in prefs.devices:
                d.use = d.type != "CPU"
            return backend
    return None


def render_setup(preview=True, samples=None, motion_blur=False):
    s = bpy.context.scene
    s.render.engine = C.ENGINE
    s.cycles.device = "CPU"
    if os.environ.get("GPU", "auto") != "0" and enable_gpu():
        s.cycles.device = "GPU"
    s.cycles.samples = samples or (C.SAMPLES_PREVIEW if preview else C.SAMPLES_FINAL)
    s.cycles.use_adaptive_sampling = True
    s.cycles.use_denoising = True
    s.cycles.denoiser = "OPENIMAGEDENOISE"
    s.cycles.max_bounces = 6
    s.cycles.diffuse_bounces = 3
    s.cycles.glossy_bounces = 2
    s.cycles.transmission_bounces = 4
    s.cycles.blur_glossy = 1.0
    s.cycles.caustics_reflective = False
    s.cycles.caustics_refractive = False
    s.render.resolution_x, s.render.resolution_y = C.RES_X, C.RES_Y
    s.render.resolution_percentage = C.PREVIEW_SCALE if preview else 100
    s.render.fps = C.FPS
    s.render.film_transparent = False
    s.render.use_motion_blur = motion_blur
    s.view_settings.view_transform = C.VIEW_TRANSFORM
    s.view_settings.look = C.LOOK
    s.view_settings.exposure = C.EXPOSURE
    s.render.image_settings.file_format = "PNG"
    s.render.threads_mode = "AUTO"
    return s


def render_still(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    return path
