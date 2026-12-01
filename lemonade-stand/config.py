"""Shared settings for every script. Change things here, not in the scripts."""
import os

ROOT = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(ROOT, "assets")
TEXTURES = os.path.join(ASSETS, "textures")
FACES = os.path.join(ASSETS, "faces")
PLACES = os.path.join(ASSETS, "places")
CHARACTERS_BLEND = os.path.join(ASSETS, "characters.blend")
MOVES_BLEND = os.path.join(ASSETS, "moves.blend")
AUDIO = os.path.join(ROOT, "audio")
FONTS = os.path.join(ROOT, "fonts")
PREVIEWS = os.path.join(ROOT, "previews")
RENDERS = os.path.join(ROOT, "renders")
TIMING_JSON = os.path.join(ROOT, "timing.json")

# ---- Video -----------------------------------------------------------------
RES_X, RES_Y = 1080, 1920
PREVIEW_SCALE = 50          # % of full res for previews (540x960)
FPS = 30

# ---- Render (CPU only in this container: Cycles) ----------------------------
ENGINE = "CYCLES"
SAMPLES_PREVIEW = 12        # rough design video: low samples + denoise
SAMPLES_FINAL = 16
FINAL_SCALE = 67            # render at 720x1280, upscale to 1080x1920 on encode
VIEW_TRANSFORM = "Filmic"
LOOK = "High Contrast"
EXPOSURE = 0.0
GAMMA = 1.0

# ---- Character bevel (toy look) ----------------------------------------------
BEVEL_SEGMENTS = 3
BEVEL_BODY = 0.055          # metres, torso/limbs
BEVEL_HEAD = 0.11
BEVEL_SMALL = 0.03          # thumbs, shoes, props

# ---- Palette -----------------------------------------------------------------
def hex2rgb(h, a=1.0):
    h = h.lstrip("#")
    srgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb]
    return (*lin, a)

SKIN_TONES = ["#F6D2B4", "#EBB58E", "#C98E62", "#A8714A", "#7E5233", "#5A3A24"]
HERO_SKIN = "#9C5E36"
HERO_HAIR = "#2A1B14"
SHOUT_YELLOW = "#FFD21F"

# ---- Light rig (shared by every place) ---------------------------------------
KEY = dict(color="#FFE8CC", power=900, size=2.5)     # warm key, front-left
RIM = dict(color="#FFEBD0", power=2600, size=1.0)    # behind character
FILL = dict(color="#BFD4FF", power=180, size=4.0)    # cool soft fill
WORLD_STRENGTH = 0.35

# ---- Camera ------------------------------------------------------------------
LENS_MM = 50
SENSOR_MM = 36
DOF_FSTOP = 2.0

# ---- Captions ------------------------------------------------------------------
CAPTION_FONT = os.path.join(FONTS, "LuckiestGuy-Regular.ttf")
CAPTION_HEIGHT_PX = 160
CAPTION_OUTLINE_PX = 12
CAPTION_Y_FRAC = 0.70       # centre of caption, fraction of height from top
SAFE_TOP_FRAC, SAFE_BOTTOM_FRAC = 0.10, 0.15

# ---- Crowd variety -------------------------------------------------------------
CROWD_TINTS = ["#FF7A2F", "#20B8B0", "#FF6FAE", "#6EC3FF", "#FFD23F", "#3A86FF", "#8E7CFF", "#FF9F1C",
               "#2EC4B6", "#E63946", "#F15BB5", "#00BBF9", "#9B5DE5", "#FEE440", "#06D6A0", "#FFFFFF"]
HAIR_COLORS = ["#1A120D", "#2B1D14", "#6B3B1F", "#A0522D", "#E3C16F", "#3B2A20", "#D9A066"]
CROWD_TEMPLATES = ["CROWD_A", "CROWD_B", "CROWD_B2", "CROWD_C", "CROWD_D", "CROWD_E"]
