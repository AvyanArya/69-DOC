"""Build every character template (hero, grandma, mannequin, crowd A-E) -> assets/characters.blend."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import lib
from lib import C
import character as ch

lib.reset()
cast = {"HERO": ch.HERO_LOOK, "GRANDMA": ch.GRANDMA_LOOK, "MANNEQUIN": ch.MANNEQUIN_LOOK, **ch.CROWD_LOOKS}
only = sys.argv[1:] or list(cast)
for name in only:
    arm, parts = ch.build_character(name, cast[name])
    print("built", name, len(parts), "parts")
os.makedirs(C.ASSETS, exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=C.CHARACTERS_BLEND, compress=True)
print("saved", C.CHARACTERS_BLEND)
