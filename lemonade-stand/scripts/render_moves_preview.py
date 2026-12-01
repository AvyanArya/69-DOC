"""Phase G preview clip: hero + crowd running moves from the library, in the stand street."""
import math, os, random, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import lib, stage, crowd, moves as M
from lib import C
import character as ch

cast = stage.load("stand_street")
hero = stage.spawn("HERO1", "HERO", cast, loc=(-3.2, -1.2, 0))
rng = random.Random(5)
extras = []
for i, (x, y) in enumerate([(-2.6, 0.9), (2.4, 0.9), (1.4, 4.0)]):
    e = crowd.spawn(bpy.data, rng, f"X{i}", cast, (x, y, 0), rot_z=rng.uniform(-20, 20))
    M.key_pose(e, "stand", 1); M.idle(e, 1, 200, seed=i + 3)
    ch.set_face(e, "happy"); ch.add_auto_blink(e, 1, 200, seed=i)
    extras.append(e)
walker = crowd.spawn(bpy.data, rng, "W0", cast, (-7, 6.5, 0), template="CROWD_C")
M.key_pose(walker, "stand", 1); M.walk(walker, 1, 200, seed=9); M.travel(walker, 1, 160, (-7, 6.5, 0), (7, 6.5, 0), rot_z=90)
ch.set_face(walker, "happy")

# hero: walk in -> turn to camera -> HUSS HUSS -> cheer -> point up -> shrug
M.key_pose(hero, "carry", 1)
M.walk(hero, 1, 34, seed=1)
M.travel(hero, 1, 34, (-3.2, -1.2, 0), (0, -1.2, 0), rot_z=90)
hero.rotation_euler = (0, 0, 0); hero.keyframe_insert("rotation_euler", frame=38)
M.snap(hero, "stand", 38)
M.idle(hero, 38, 160, seed=2)
ch.set_face(hero, "serious", 1)
for hf in (54, 68):
    M.hit(hero, "slam_up", "slam_down", hf, wind=6)
    ch.set_face(hero, "shout", hf - 1); ch.set_face(hero, "serious", hf + 9)
M.snap(hero, "cheer", 88); M.key_pose(hero, "cheer_b", 96); M.key_pose(hero, "cheer", 102)
ch.set_face(hero, "happy", 86)
M.snap(hero, "point_up", 114); ch.set_face(hero, "awe", 114)
M.snap(hero, "shrug", 134); ch.set_face(hero, "smug", 134)
M.key_pose(hero, "shrug", 150)
ch.add_auto_blink(hero, 1, 160, seed=4)

stage.char_rim((0, -1.2, 0), 1200)
cam = lib.camera((0.6, -7.8, 1.65), (0, -0.5, 1.35), lens=38, fstop=2.8)
cam.data.dof.focus_object = bpy.data.objects["HERO1_torso"]
stage.cam_drift(cam, 1, 150, (0, 0.5, 0))
s = lib.render_setup(preview=True, samples=8)
s.render.motion_blur_shutter = 0.5
s.render.use_motion_blur = True
out = os.path.join(C.RENDERS, "moves_preview")
stage.render_frames(out, 1, 150, step=2, pct=34)
mp4 = os.path.join(C.PREVIEWS, "G_moves_preview.mp4")
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "15", "-pattern_type", "glob", "-i", os.path.join(out, "*.png"),
                "-vf", "fps=30,scale=540:960:flags=lanczos", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", mp4], check=True)
print("WROTE", mp4)
