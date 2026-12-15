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


class Orb:
    def __init__(self) -> None:
        self.target = "idle"
        self.p = dict(STATES["idle"])
        self.p["incl"] = list(self.p["incl"])
        self.p["speeds"] = list(self.p["speeds"])
        self.t = 0.0
        self.phase = [0.0, 2.1, 4.2]

    def set_state(self, name: str) -> None:
        self.target = name if name in STATES else "idle"

    def update(self, dt: float) -> None:
        """Advance time and ease every setting towards the target state (about a third of a second)."""
        self.t += dt
        goal, k = STATES[self.target], 1 - math.exp(-dt / 0.3)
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


def hsv(h: float, s: float, v: float) -> tuple[float, float, float]:
    import colorsys

    return colorsys.hsv_to_rgb(h % 1.0, max(0, min(1, s)), max(0, min(1, v)))
