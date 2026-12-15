"""The on-screen step panel and click ring, so you can watch Freefall work.

Runs as its own small process (python -m freefall.overlay), because a Mac window needs its own event loop.
Freefall sends it one JSON message per line:
    {"status": "Thinking"}            the panel's heading
    {"step": "Opening Chrome", "ok": null|true|false}
    {"ring": [x, y]}                  flash a ring where a click lands
    {"clear": true}                   start a new task's list
The panel sits in the top-right corner, floats over everything, and lets clicks pass straight through it.
"""
from __future__ import annotations

import json
import subprocess
import sys
import threading


# ------------------------------------------------------------------ the sending side (used by Freefall)

class Overlay:
    """Starts the panel process and sends it messages. If anything goes wrong it quietly does nothing."""

    def __init__(self) -> None:
        self.proc = None
        try:
            self.proc = subprocess.Popen([sys.executable, "-m", "freefall.overlay"], stdin=subprocess.PIPE,
                                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, text=True)
        except Exception:
            self.proc = None

    def send(self, **msg) -> None:
        if not self.proc or self.proc.poll() is not None:
            return
        try:
            self.proc.stdin.write(json.dumps(msg) + "\n")
            self.proc.stdin.flush()
        except Exception:
            self.proc = None

    def close(self) -> None:
        if self.proc:
            try:
                self.proc.stdin.close()
                self.proc.terminate()
            except Exception:
                pass


# ------------------------------------------------------------------ the panel itself (its own process)

def _run_panel() -> None:
    import time as _time

    from AppKit import (NSApplication, NSApplicationActivationPolicyAccessory, NSBackingStoreBuffered, NSBezierPath,
                        NSColor, NSFont, NSGradient, NSMakePoint, NSMakeRect, NSPanel, NSScreen, NSStatusWindowLevel,
                        NSTextField, NSTimer, NSView, NSVisualEffectView, NSWindowCollectionBehaviorCanJoinAllSpaces,
                        NSWindowCollectionBehaviorFullScreenAuxiliary, NSWindowCollectionBehaviorStationary,
                        NSWindowStyleMaskBorderless, NSWindowStyleMaskNonactivatingPanel)
    from PyObjCTools import AppHelper

    from .orb import Orb, hsv, state_for

    app = NSApplication.sharedApplication()
    app.setActivationPolicy_(NSApplicationActivationPolicyAccessory)   # no Dock icon
    screen = NSScreen.mainScreen().frame()
    W, H, ORB = 300, 330, 170

    def floating(rect):
        p = NSPanel.alloc().initWithContentRect_styleMask_backing_defer_(
            rect, NSWindowStyleMaskBorderless | NSWindowStyleMaskNonactivatingPanel, NSBackingStoreBuffered, False)
        p.setLevel_(NSStatusWindowLevel)
        p.setOpaque_(False)
        p.setBackgroundColor_(NSColor.clearColor())
        p.setIgnoresMouseEvents_(True)       # clicks go straight through to the app underneath
        p.setHasShadow_(False)
        p.setCollectionBehavior_(NSWindowCollectionBehaviorCanJoinAllSpaces | NSWindowCollectionBehaviorStationary
                                 | NSWindowCollectionBehaviorFullScreenAuxiliary)
        return p

    def color(rgb, a):
        return NSColor.colorWithCalibratedRed_green_blue_alpha_(rgb[0], rgb[1], rgb[2], a)

    # the panel, top right: the orb, her status, then the steps
    panel = floating(NSMakeRect(screen.size.width - W - 16, screen.size.height - H - 44, W, H))
    blur = NSVisualEffectView.alloc().initWithFrame_(NSMakeRect(0, 0, W, H))
    blur.setMaterial_(13)        # HUD window material
    blur.setState_(1)            # always active
    blur.setWantsLayer_(True)
    blur.layer().setCornerRadius_(16)
    blur.layer().setMasksToBounds_(True)
    panel.setContentView_(blur)

    orb = Orb()

    class OrbView(NSView):
        """Draws the orb: rings behind, the shaded sphere, rings in front, with a soft glow."""

        def drawRect_(self, rect):
            cx, cy = ORB / 2, ORB / 2
            R = ORB * 0.17
            h, sat, glow = orb.hue(), orb.p["sat"], orb.p["glow"]
            rs = R * orb.scale()
            # glow
            NSGradient.alloc().initWithStartingColor_endingColor_(color(hsv(h, sat, 1), 0.45 * glow), color(hsv(h, sat, 1), 0.0)) \
                .drawInBezierPath_relativeCenterPosition_(NSBezierPath.bezierPathWithOvalInRect_(NSMakeRect(cx - rs * 2.4, cy - rs * 2.4, rs * 4.8, rs * 4.8)), NSMakePoint(0, 0))
            rings = orb.rings()

            def draw(front):
                for pts in rings:
                    for (x1, y1, z1), (x2, y2, z2) in zip(pts, pts[1:]):
                        if (z1 + z2 > 0) != front:
                            continue
                        depth = (z1 + z2) / 2 / 1.6
                        color(hsv(h + 0.05, sat * 0.6, 1), (0.9 if front else 0.28) * (0.75 + 0.25 * depth)).set()
                        path = NSBezierPath.bezierPath()
                        path.setLineWidth_(1.8)
                        path.moveToPoint_(NSMakePoint(cx + x1 * R, cy + y1 * R))
                        path.lineToPoint_(NSMakePoint(cx + x2 * R, cy + y2 * R))
                        path.stroke()

            draw(False)
            sphere = NSBezierPath.bezierPathWithOvalInRect_(NSMakeRect(cx - rs, cy - rs, rs * 2, rs * 2))
            NSGradient.alloc().initWithColors_([color(hsv(h, sat * 0.35, 1.0), 1), color(hsv(h, sat, 0.75), 1),
                                                color(hsv(h, sat, 0.28), 1)]) \
                .drawInBezierPath_relativeCenterPosition_(sphere, NSMakePoint(-0.35, 0.4))   # lit from the top left
            draw(True)

    orb_view = OrbView.alloc().initWithFrame_(NSMakeRect((W - ORB) / 2, H - ORB - 6, ORB, ORB))
    blur.addSubview_(orb_view)

    def label(y, h, size, bold=False, alpha=1.0, centre=False):
        t = NSTextField.labelWithString_("")
        t.setFrame_(NSMakeRect(14, y, W - 28, h))
        t.setFont_(NSFont.boldSystemFontOfSize_(size) if bold else NSFont.systemFontOfSize_(size))
        t.setTextColor_(NSColor.whiteColor().colorWithAlphaComponent_(alpha))
        t.setMaximumNumberOfLines_(0)
        if centre:
            t.setAlignment_(1)
        blur.addSubview_(t)
        return t

    title = label(H - ORB - 30, 20, 13, bold=True, centre=True)
    body = label(10, H - ORB - 46, 12, alpha=0.88)
    title.setStringValue_("Ready")
    steps: list[str] = []
    last = [_time.time()]

    def tick(_timer=None):
        now = _time.time()
        orb.update(min(0.1, now - last[0]))
        last[0] = now
        orb_view.setNeedsDisplay_(True)

    # the click ring
    class Ring(NSView):
        def drawRect_(self, rect):
            NSColor.colorWithRed_green_blue_alpha_(0.35, 0.8, 1.0, 0.95).set()
            path = NSBezierPath.bezierPathWithOvalInRect_(NSMakeRect(4, 4, 52, 52))
            path.setLineWidth_(4)
            path.stroke()

    ring = floating(NSMakeRect(0, 0, 60, 60))
    ring.setContentView_(Ring.alloc().initWithFrame_(NSMakeRect(0, 0, 60, 60)))

    def hide_ring():
        ring.orderOut_(None)

    def handle(msg: dict) -> None:
        if msg.get("clear"):
            steps.clear()
        if "status" in msg:
            title.setStringValue_(msg["status"])
            orb.set_state(state_for(msg["status"]))
        if "step" in msg:
            mark = {True: "✓ ", False: "✗ "}.get(msg.get("ok"), "… ")
            if msg.get("ok") is not None and steps and steps[-1].startswith("… "):
                steps[-1] = mark + steps[-1][2:]           # mark the step that was in progress
            elif msg["step"]:
                steps.append(mark + msg["step"])
            del steps[:-6]
        body.setStringValue_("\n".join(steps))
        panel.orderFrontRegardless()
        if "ring" in msg:
            x, y = msg["ring"]
            # accessibility uses top-left screen coordinates; windows use bottom-left
            ring.setFrameOrigin_((x - 30, screen.size.height - y - 30))
            ring.orderFrontRegardless()
            AppHelper.callLater(0.6, hide_ring)
        if msg.get("hide"):
            panel.orderOut_(None)

    def reader() -> None:
        for line in sys.stdin:
            try:
                msg = json.loads(line)
            except ValueError:
                continue
            AppHelper.callAfter(handle, msg)
        AppHelper.callAfter(AppHelper.stopEventLoop)   # Freefall closed: close the panel too

    class Ticker(NSView):
        def tick_(self, timer):
            tick()

    ticker = Ticker.alloc().init()
    NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(1 / 30, ticker, "tick:", None, True)
    threading.Thread(target=reader, daemon=True).start()
    panel.orderFrontRegardless()
    AppHelper.runEventLoop(main=lambda argv: app.run(), installInterrupt=True)


if __name__ == "__main__":
    _run_panel()
