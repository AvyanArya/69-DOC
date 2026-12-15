"""The orb: a glowing sphere with three rings orbiting it on different axes.

Each state has its own colour, ring arrangement and motion; the orb eases smoothly from one to the next:
  idle       calm blue, rings slowly turning on steep tilts
  listening  green-cyan, rings settle flat around her like a halo and breathe
  thinking   colours cycle (violet, magenta, blue), rings tumble fast on every axis like a gyroscope
  working    teal, rings spin briskly at even angles
  speaking   warm gold, rings stand upright like meridians and pulse as she talks
This module is only the maths (no drawing), so the panel and the tests share it.
"""
from __future__ import annotations

import math

STATES = {
    "idle":      dict(hue=0.58, swing=0.00, sat=0.55, glow=0.35, spin=0.35, incl=(62, 74, 86), speeds=(1.0, -0.7, 0.5), size=1.45, wobble=0, pulse=0.00, hz=0.3),
    "listening": dict(hue=0.46, swing=0.00, sat=0.70, glow=0.65, spin=0.55, incl=(10, 16, 22), speeds=(1.0, 1.0, 1.0), size=1.55, wobble=0, pulse=0.06, hz=0.8),
    "thinking":  dict(hue=0.80, swing=0.14, sat=0.80, glow=0.85, spin=2.2, incl=(35, 75, 115), speeds=(1.3, -1.8, 1.0), size=1.40, wobble=25, pulse=0.03, hz=1.5),
    "working":   dict(hue=0.42, swing=0.00, sat=0.70, glow=0.60, spin=1.2, incl=(30, 60, 90), speeds=(1.0, -1.0, 1.0), size=1.45, wobble=6, pulse=0.00, hz=1.0),
    "speaking":  dict(hue=0.11, swing=0.02, sat=0.75, glow=0.80, spin=0.8, incl=(90, 90, 90), speeds=(1.0, 1.0, 1.0), size=1.50, wobble=0, pulse=0.10, hz=3.5),
}
NAMES = {"thinking": "thinking", "working": "working", "speaking": "speaking", "listening": "listening"}
CAMERA_TILT = math.radians(18)   # we look at the orb from slightly above


def state_for(status: str) -> str:
    """Map a panel status ("Thinking", "Done"…) to an orb state."""
    return NAMES.get(status.strip().lower(), "idle")


# The glass style keeps to blues and violets; colours that turn muddy inside glass are swapped.
GLASS_HUES = {"speaking": 0.56, "working": 0.50, "listening": 0.50}


class Orb:
    def __init__(self, style: str = "glass") -> None:
        self.style = style
        self.states = {k: dict(v, hue=GLASS_HUES.get(k, v["hue"])) if style == "glass" else v for k, v in STATES.items()}
        self.target = "idle"
        self.p = dict(self.states["idle"])
        self.p["incl"] = list(self.p["incl"])
        self.p["speeds"] = list(self.p["speeds"])
        self.t = 0.0
        self.phase = [0.0, 2.1, 4.2]

    def set_state(self, name: str) -> None:
        self.target = name if name in self.states else "idle"

    def update(self, dt: float) -> None:
        """Advance time and ease every setting towards the target state (about a third of a second)."""
        self.t += dt
        goal, k = self.states[self.target], 1 - math.exp(-dt / 0.3)
        for key in ("hue", "swing", "sat", "glow", "spin", "size", "wobble", "pulse", "hz"):
            self.p[key] += (goal[key] - self.p[key]) * k
        for i in range(3):
            self.p["incl"][i] += (goal["incl"][i] - self.p["incl"][i]) * k
            self.p["speeds"][i] += (goal["speeds"][i] - self.p["speeds"][i]) * k
            self.phase[i] += self.p["spin"] * self.p["speeds"][i] * dt

    def hue(self) -> float:
        """Base hue, swinging back and forth while thinking."""
        return (self.p["hue"] + self.p["swing"] * math.sin(self.t * 0.9)) % 1.0

    def scale(self) -> float:
        """Sphere breathing / pulsing with speech."""
        return 1 + 0.5 * self.p["pulse"] * math.sin(2 * math.pi * self.p["hz"] * self.t)

    def rings(self, steps: int = 72) -> list[list[tuple[float, float, float]]]:
        """Each ring as points (x, y, depth) around the sphere's centre, sphere radius = 1. depth > 0 is in front."""
        out = []
        for i in range(3):
            incl = math.radians(self.p["incl"][i] + self.p["wobble"] * math.sin(self.t * 1.3 + i * 2.1))
            node = self.phase[i] + i * 2 * math.pi / 3
            r = self.p["size"] * (1 + self.p["pulse"] * math.sin(2 * math.pi * self.p["hz"] * self.t + i * 1.7))
            pts = []
            for s in range(steps + 1):
                u = 2 * math.pi * s / steps
                x, y, z = math.cos(u) * r, 0.0, math.sin(u) * r                 # a flat ring
                y, z = y * math.cos(incl) - z * math.sin(incl), y * math.sin(incl) + z * math.cos(incl)   # tilt it
                x, z = x * math.cos(node) + z * math.sin(node), -x * math.sin(node) + z * math.cos(node)  # turn it
                y, z = y * math.cos(CAMERA_TILT) - z * math.sin(CAMERA_TILT), y * math.sin(CAMERA_TILT) + z * math.cos(CAMERA_TILT)
                pts.append((x, y, z))
            out.append(pts)
        return out


# ---------------------------------------------------------------- the "glass" style: light swirling inside a sphere

# Each cloud of light: (hue shift, size, orbit radius x, orbit radius y, speed x, speed y, phase, brightness)
CLOUDS = [
    (0.00, 0.95, 0.35, 0.28, 0.31, 0.23, 0.0, 0.95),
    (0.04, 0.80, 0.42, 0.33, -0.27, 0.35, 1.7, 0.85),
    (-0.05, 0.70, 0.30, 0.45, 0.41, -0.29, 3.1, 0.80),
    (0.08, 0.55, 0.48, 0.25, -0.37, -0.43, 4.4, 1.00),
    (-0.02, 0.45, 0.25, 0.40, 0.53, 0.47, 5.6, 1.00),
]


def clouds(orb: "Orb") -> list[tuple[float, float, float, float, float]]:
    """The glowing clouds inside the sphere, for the current moment: (x, y, radius, hue, brightness),
    in sphere units (the sphere is radius 1, centred at 0,0). Faster and wider when she's thinking,
    gathered and bright when listening, pulsing with speech."""
    speed = 0.4 + orb.p["spin"] * 0.55
    spread = 1.0 + 0.25 * (orb.target == "thinking") - 0.25 * (orb.target == "listening")
    out = []
    for dh, size, rx, ry, sx, sy, ph, bright in CLOUDS:
        t = orb.t * speed
        x = rx * spread * math.sin(t * sx * 2 + ph)
        y = ry * spread * math.cos(t * sy * 2 + ph * 1.3)
        r = size * orb.scale() * (1 + 0.08 * math.sin(t * 1.7 + ph))
        out.append((x, y, r, orb.hue() + dh, bright))
    return out


# ---------------------------------------------------------------- the "iridescent" style: a sphere made of glowing rings

# How each state moves the ring sphere: wave height, wave speed, brightness, how much the colours cycle,
# a pulse (speaking), and a colour tint (0 = violet/lilac, 1 = cool blue-white, -1 = warmer).
IRIDESCENT = {
    "idle":      dict(wave=0.6, speed=0.6, bright=0.75, cycle=0.0, pulse=0.00, tint=0.0),
    "listening": dict(wave=0.3, speed=0.8, bright=1.00, cycle=0.0, pulse=0.03, tint=0.8),
    "thinking":  dict(wave=1.8, speed=2.2, bright=1.00, cycle=1.0, pulse=0.02, tint=0.0),
    "working":   dict(wave=1.0, speed=1.4, bright=0.95, cycle=0.0, pulse=0.00, tint=0.5),
    "speaking":  dict(wave=0.9, speed=1.2, bright=1.10, cycle=0.0, pulse=0.07, tint=-0.4),
}
VIOLET, LILAC, ICE, AMBER = (0.42, 0.12, 1.0), (0.72, 0.70, 1.0), (0.80, 0.92, 1.0), (1.0, 0.45, 0.08)


def _mix(a, b, k):
    return tuple(x + (y - x) * k for x, y in zip(a, b))


def _smooth(lo, hi, x):
    k = max(0.0, min(1.0, (x - lo) / (hi - lo)))
    return k * k * (3 - 2 * k)


class RingSphere:
    """Eases between the IRIDESCENT settings, like Orb does for the other styles."""

    def __init__(self) -> None:
        self.p = dict(IRIDESCENT["idle"])
        self.target = "idle"
        self.t = 0.0
        self.travel = 0.0   # how far the waves have travelled (speed changes don't make them jump)

    def set_state(self, name: str) -> None:
        self.target = name if name in IRIDESCENT else "idle"

    def update(self, dt: float) -> None:
        self.t += dt
        goal, k = IRIDESCENT[self.target], 1 - math.exp(-dt / 0.35)
        for key in self.p:
            self.p[key] += (goal[key] - self.p[key]) * k
        self.travel += dt * self.p["speed"]

    def runs(self, n: int = 26, steps: int = 56, bins: int = 4):
        """The rings as runs of points that share a colour: [(points, (r, g, b), alpha)], points in sphere units
        (radius 1, centre 0,0, y up). Each ring is a flattened circle (we look from slightly above), its height
        set by its latitude, with a wave running round it. Colour shifts violet → lilac along the stack, with a
        warm amber edge on one side; the back of each ring is dimmer."""
        p, t, w = self.p, self.t, self.travel
        tilt = math.radians(10)
        pulse = 1 + p["pulse"] * math.sin(t * 9.0) * (0.6 + 0.4 * math.sin(t * 2.3))
        out = []
        for i in range(n):
            f = (i + 0.5) / n
            lat = (f - 0.5) * math.pi
            radius, height = math.cos(lat) * pulse, 0.92 * math.sin(lat) * pulse
            phase = 0.5 + 0.5 * math.sin(f * 31 - w * 1.2 + p["cycle"] * t * 1.5)
            base = _mix(VIOLET, LILAC, phase)
            if p["tint"] > 0:
                base = _mix(base, ICE, p["tint"] * 0.7)
            glow = 0.55 + 0.45 * math.sin(f * 9 - w)   # rings brighten and fade in a slow travelling band
            run, run_key = [], None
            for s in range(steps + 1):
                u = 2 * math.pi * s / steps
                wave = 0.045 * p["wave"] * math.sin(3 * u + lat * 5 - w * 1.4)
                x = math.cos(u) * radius * (1 + wave)
                y = height + 0.23 * math.sin(u) * radius * (1 + wave) + 0.6 * wave * radius
                x, y = x * math.cos(tilt) - y * math.sin(tilt), x * math.sin(tilt) + y * math.cos(tilt)
                back = math.sin(u) > 0                       # the far side of the ring
                warm = _smooth(0.25, 0.95, math.cos(u)) * (0.9 + 0.3 * min(0.0, p["tint"]) * -1)
                key = (back, min(bins - 1, int(warm * bins)))
                if key != run_key and run:
                    out.append(self._finish(run, run_key, base, glow, bins))
                    run = [run[-1]]                          # keep runs joined up
                run_key = key
                run.append((x, y))
            out.append(self._finish(run, run_key, base, glow, bins))
        return out

    def _finish(self, pts, key, base, glow, bins):
        back, warm_bin = key
        colour = _mix(base, AMBER, (warm_bin + 0.5) / bins * 0.85)
        alpha = glow * self.p["bright"] * (0.35 if back else 1.0)
        return pts, colour, max(0.0, min(1.0, alpha))


def hsv(h: float, s: float, v: float) -> tuple[float, float, float]:
    import colorsys

    return colorsys.hsv_to_rgb(h % 1.0, max(0, min(1, s)), max(0, min(1, v)))
