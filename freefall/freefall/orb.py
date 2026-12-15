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


# ---------------------------------------------------------------- the "iridescent" style: a 3D sphere of glowing rings

# How each state moves the sphere. spin: turns per second around its own axis; tumble: how far (degrees) that axis
# tips over; precess: how fast the tipped axis swings round (a gyroscope's wobble); wave/speed: the ripples running
# round each ring; pulse: swelling with speech; cool: shift towards blue-white.
IRIDESCENT = {
    "idle":      dict(spin=0.35, tumble=22, precess=0.25, wave=0.5, speed=0.6, bright=0.80, pulse=0.00, cool=0.0),
    "listening": dict(spin=0.50, tumble=10, precess=0.30, wave=0.3, speed=0.8, bright=1.00, pulse=0.03, cool=0.6),
    "thinking":  dict(spin=1.60, tumble=38, precess=1.10, wave=1.6, speed=2.2, bright=1.00, pulse=0.02, cool=0.0),
    "working":   dict(spin=1.00, tumble=26, precess=0.60, wave=0.9, speed=1.4, bright=0.95, pulse=0.00, cool=0.3),
    "speaking":  dict(spin=0.70, tumble=18, precess=0.40, wave=0.8, speed=1.2, bright=1.10, pulse=0.07, cool=0.0),
}
CORE, GLOW, WARM, COOL = (0.95, 0.93, 1.0), (0.58, 0.36, 1.0), (1.0, 0.62, 0.38), (0.72, 0.88, 1.0)
CAMERA = 4.0   # distance of the eye from the centre (in sphere radii): gives gentle perspective


def _mix(a, b, k):
    return tuple(x + (y - x) * k for x, y in zip(a, b))


def _smooth(lo, hi, x):
    k = max(0.0, min(1.0, (x - lo) / (hi - lo)))
    return k * k * (3 - 2 * k)


class RingSphere:
    """A sphere made of latitude rings, rotating in 3D: it spins on its axis while that axis tips and swings
    round. Points are lit by depth (the far side is dim) and a warm light from the right."""

    def __init__(self) -> None:
        self.p = dict(IRIDESCENT["idle"])
        self.target = "idle"
        self.t = self.spin = self.precess = self.travel = 0.0

    def set_state(self, name: str) -> None:
        self.target = name if name in IRIDESCENT else "idle"

    def update(self, dt: float) -> None:
        self.t += dt
        goal, k = IRIDESCENT[self.target], 1 - math.exp(-dt / 0.4)
        for key in self.p:
            self.p[key] += (goal[key] - self.p[key]) * k
        # angles accumulate, so changing speed never makes it jump
        self.spin += dt * self.p["spin"] * 2 * math.pi * 0.25
        self.precess += dt * self.p["precess"]
        self.travel += dt * self.p["speed"]

    def runs(self, n: int = 20, steps: int = 40, bins: int = 3):
        """Rings as runs of projected points sharing a colour: [(points, (r, g, b), alpha)], sphere radius 1,
        centre 0,0, y up."""
        p, t = self.p, self.t
        pulse = 1 + p["pulse"] * math.sin(t * 9.0) * (0.6 + 0.4 * math.sin(t * 2.3))
        # the axis tips by `tumble` degrees, in a direction that swings round over time
        tip = math.radians(p["tumble"])
        ax, az = tip * math.cos(self.precess), tip * math.sin(self.precess)
        cy_, sy_ = math.cos(self.spin), math.sin(self.spin)
        cx_, sx_ = math.cos(ax), math.sin(ax)
        cz_, sz_ = math.cos(az), math.sin(az)
        cam = math.radians(12)
        cc, sc = math.cos(cam), math.sin(cam)
        out = []
        for i in range(n):
            f = (i + 0.5) / n
            lat = (f - 0.5) * math.pi
            r0, y0 = math.cos(lat), math.sin(lat)
            band = 0.6 + 0.4 * math.sin(f * 9 - self.travel)          # a slow travelling band of brightness
            run, key_prev, meta = [], None, None
            for s in range(steps + 1):
                u = 2 * math.pi * s / steps
                wave = 0.05 * p["wave"] * math.sin(3 * u + lat * 5 - self.travel * 1.4)
                r = r0 * (1 + wave) * pulse
                x, y, z = r * math.cos(u), (y0 + 0.5 * wave * r0) * pulse, r * math.sin(u)
                x, z = x * cy_ + z * sy_, -x * sy_ + z * cy_                # spin round its own axis
                y, z = y * cx_ - z * sx_, y * sx_ + z * cx_                # tip the axis
                x, y = x * cz_ - y * sz_, x * sz_ + y * cz_
                y, z = y * cc - z * sc, y * sc + z * cc                    # we look from slightly above
                scale = CAMERA / (CAMERA - z)                              # perspective: nearer is bigger
                px, py = x * scale, y * scale
                depth = (z + 1) / 2                                        # 0 = far side, 1 = nearest
                key = (min(bins, int(depth * (bins + 1))), min(bins - 1, int(_smooth(0.2, 1.0, px) * bins)))
                if key != key_prev and run:
                    out.append(self._finish(run, key_prev, band))
                    run = [run[-1]]
                key_prev = key
                run.append((px, py))
            out.append(self._finish(run, key_prev, band))
        return out

    def _finish(self, pts, key, band):
        depth_bin, warm_bin = key
        depth = depth_bin / 3
        colour = _mix(CORE, GLOW, (1 - depth) * 0.65)                     # far side melts into violet
        colour = _mix(colour, WARM, warm_bin / 3 * 0.45 * depth)            # light catches the right-hand edge
        colour = _mix(colour, COOL, self.p["cool"] * 0.6)
        alpha = band * self.p["bright"] * (0.18 + 0.82 * depth ** 1.3)
        return pts, colour, max(0.0, min(1.0, alpha))


def hsv(h: float, s: float, v: float) -> tuple[float, float, float]:
    import colorsys

    return colorsys.hsv_to_rgb(h % 1.0, max(0, min(1, s)), max(0, min(1, v)))
