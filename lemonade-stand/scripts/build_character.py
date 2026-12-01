"""Phase A: build the hero (body + rig) and save assets/characters.blend."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import lib
from lib import C
import character as ch

lib.reset()
arm, parts = ch.build_character("HERO", ch.HERO_LOOK)
os.makedirs(C.ASSETS, exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=C.CHARACTERS_BLEND, compress=True)
print("saved", C.CHARACTERS_BLEND, len(parts), "parts")
