"""Random-but-seeded crowd members made from the templates."""
import random
import lib
from lib import C
import character as ch


def random_colors(rng, template):
    t1, t2 = rng.sample(C.CROWD_TINTS, 2)
    skin = rng.choice(C.SKIN_TONES)
    col = dict(skin=skin, tint1=t1, tint2=t2, hair=rng.choice(C.HAIR_COLORS),
               hat=rng.choice(C.CROWD_TINTS), hat2=rng.choice(C.CROWD_TINTS), ring=rng.choice(C.CROWD_TINTS),
               towel=rng.choice(C.CROWD_TINTS), noodle=rng.choice(C.CROWD_TINTS))
    if template in ("CROWD_A", "CROWD_B", "CROWD_B2", "CROWD_E"):
        col["shoes"] = skin          # barefoot
    return col


def spawn(bpy_data, rng, name, coll, location=(0, 0, 0), rot_z=0.0, template=None, burnt=0.0):
    template = template or rng.choice(C.CROWD_TEMPLATES)
    tmpl = bpy_data.objects[template + "_rig"]
    arm = ch.copy_character(tmpl, name, coll, random_colors(rng, template), location, rot_z)
    if burnt:
        ch.sunburn(arm, burnt)
    return arm
