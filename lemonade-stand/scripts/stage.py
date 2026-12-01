"""Load a place + the character templates into one scene; helpers shared by previews and shots."""
import math, os, random
import bpy
import lib
from lib import C
import character as ch


def fix_image_paths():
    """Textures were saved with absolute paths; re-point them into this checkout (any computer)."""
    for img in bpy.data.images:
        if img.source != "FILE" or not img.filepath:
            continue
        p = bpy.path.abspath(img.filepath)
        if os.path.exists(p):
            continue
        name = os.path.basename(p.replace("\\", "/"))
        for d in (C.TEXTURES, C.FACES):
            cand = os.path.join(d, name)
            if os.path.exists(cand):
                img.filepath = cand
                img.reload()
                break


def load(place):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(C.PLACES, place + ".blend"))
    with bpy.data.libraries.load(C.CHARACTERS_BLEND, link=False) as (src, dst):
        dst.collections = [c for c in src.collections]
    fix_image_paths()
    tmpl = bpy.data.collections.new("TEMPLATES")
    bpy.context.scene.collection.children.link(tmpl)
    for c in dst.collections:
        tmpl.children.link(c)
    tmpl.hide_render = True
    tmpl.hide_viewport = True
    cast = lib.collection("CAST")
    return cast


def spawn(name, template, cast, colors=None, loc=(0, 0, 0), rot_z=0.0):
    t = bpy.data.objects[template + "_rig"]
    return ch.copy_character(t, name, cast, colors, loc, rot_z)


def char_rim(target, power=1500, coll=None):
    """Rim/back light behind the action so every block gets a bright edge."""
    x, y, z = target
    return lib.area_light("CharRim", "#FFEBD0", power, 2.5, (x + 1.2, y + 4.0, z + 3.0), (x, y, z + 1.2), coll)


def cam_drift(cam, f0, f1, push=(0, 0.25, 0)):
    """Slow subtle push-in over the shot."""
    p0 = cam.location.copy()
    cam.keyframe_insert("location", frame=f0)
    cam.location = (p0.x + push[0], p0.y + push[1], p0.z + push[2])
    cam.keyframe_insert("location", frame=f1)
    cam.location = p0


def set_clock(hours):
    h = bpy.data.objects.get("ClockHour")
    m = bpy.data.objects.get("ClockMin")
    if h:
        h.rotation_euler = (0, math.radians((hours % 12) * 30), 0)
        m.rotation_euler = (0, math.radians((hours % 1) * 360), 0)


def show(coll_name, on=True):
    c = bpy.data.collections.get(coll_name)
    if c:
        c.hide_render = not on
        c.hide_viewport = not on


def render_frames(out_dir, f0, f1, step=1, pct=None, samples=None, preroll=30, skip_existing=True):
    s = bpy.context.scene
    if pct:
        s.render.resolution_percentage = pct
    if samples:
        s.cycles.samples = samples
    s.render.use_persistent_data = True
    os.makedirs(out_dir, exist_ok=True)
    for f in range(max(-200, f0 - preroll), f0):
        s.frame_set(f)            # pre-roll so particles are already flowing
    for f in range(f0, f1 + 1):
        s.frame_set(f)            # step every frame so particles simulate
        if skip_existing and os.path.exists(os.path.join(out_dir, f"{f:05d}.png")):
            continue
        if (f - f0) % step == 0:
            s.render.filepath = os.path.join(out_dir, f"{f:05d}.png")
            bpy.ops.render.render(write_still=True)
