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

    def __init__(self, style: str = "iridescent", on_click=None) -> None:
        self.proc = None
        try:
            self.proc = subprocess.Popen([sys.executable, "-m", "freefall.overlay", style], stdin=subprocess.PIPE,
                                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        except Exception:
            self.proc = None
        if self.proc and on_click:
            def listen() -> None:   # the panel prints "open" when you click the orb
                for line in self.proc.stdout:
                    if line.strip() == "open":
                        on_click()

            threading.Thread(target=listen, daemon=True).start()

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
                        NSAnimationContext, NSColor, NSColorSpace, NSCompositingOperationPlusLighter, NSFont, NSGradient, NSGraphicsContext, NSMakePoint, NSMakeRect, NSPanel, NSScreen, NSStatusWindowLevel,
                        NSTextField, NSTimer, NSView, NSVisualEffectView, NSWindowCollectionBehaviorCanJoinAllSpaces,
                        NSWindowCollectionBehaviorFullScreenAuxiliary, NSWindowCollectionBehaviorStationary,
                        NSWindowStyleMaskBorderless, NSWindowStyleMaskNonactivatingPanel)
    from PyObjCTools import AppHelper

    from .orb import GLOW, Orb, RingSphere, _mix, clouds, hsv, state_for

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
    full_rect = NSMakeRect(screen.size.width - W - 16, screen.size.height - H - 44, W, H)
    panel = floating(full_rect)
    blur = NSVisualEffectView.alloc().initWithFrame_(NSMakeRect(0, 0, W, H))
    blur.setMaterial_(13)        # HUD window material
    blur.setState_(1)            # always active
    blur.setWantsLayer_(True)
    blur.layer().setCornerRadius_(16)
    blur.layer().setMasksToBounds_(True)
    # the window never moves or resizes: the box, orb and text inside it animate, so it's smooth
    root = NSView.alloc().initWithFrame_(NSMakeRect(0, 0, W, H))
    root.setWantsLayer_(True)
    panel.setContentView_(root)
    root.addSubview_(blur)

    style = sys.argv[1] if len(sys.argv) > 1 else "iridescent"
    orb = RingSphere() if style == "iridescent" else Orb(style)

    class OrbView(NSView):
        """Draws the orb: rings behind, the shaded sphere, rings in front, with a soft glow."""

        def drawRect_(self, rect):
            if style == "iridescent":
                return draw_iridescent(self)
            if style == "glass":
                return draw_glass(self)
            size = self.bounds().size.width            # works at any size: full panel or the mini orb
            cx, cy = size / 2, size / 2
            R = size * 0.17
            h, sat, glow = orb.hue(), orb.p["sat"], orb.p["glow"]
            rs = R * orb.scale()
            # glow
            NSGradient.alloc().initWithStartingColor_endingColor_(color(hsv(h, sat, 1), 0.45 * glow), color(hsv(h, sat, 1), 0.0)) \
                .drawInBezierPath_relativeCenterPosition_(NSBezierPath.bezierPathWithOvalInRect_(NSMakeRect(cx - rs * 2.4, cy - rs * 2.4, rs * 4.8, rs * 4.8)), NSMakePoint(0, 0))
            rings = orb.rings(steps=48)
            width = max(1.0, size / 95)

            def draw(front):
                # one path per ring half (behind or in front of the sphere), not one per tiny segment: far cheaper
                color(hsv(h + 0.05, sat * 0.6, 1), 0.9 if front else 0.28).set()
                path = NSBezierPath.bezierPath()
                path.setLineWidth_(width)
                for pts in rings:
                    pen_down = False
                    for x, y, z in pts:
                        if (z > 0) == front:
                            p = NSMakePoint(cx + x * R, cy + y * R)
                            path.lineToPoint_(p) if pen_down else path.moveToPoint_(p)
                            pen_down = True
                        else:
                            pen_down = False
                path.stroke()

            draw(False)
            sphere = NSBezierPath.bezierPathWithOvalInRect_(NSMakeRect(cx - rs, cy - rs, rs * 2, rs * 2))
            NSGradient.alloc().initWithColors_([color(hsv(h, sat * 0.35, 1.0), 1), color(hsv(h, sat, 0.75), 1),
                                                color(hsv(h, sat, 0.28), 1)]) \
                .drawInBezierPath_relativeCenterPosition_(sphere, NSMakePoint(-0.35, 0.4))   # lit from the top left
            draw(True)

    def draw_iridescent(self):
        """A sphere of glowing rings. Drawn twice, a soft wide glow then a thin bright core, with additive blending
        so light builds up where rings cross, like light rather than paint."""
        size = self.bounds().size.width
        cx = cy = size / 2
        small = size < 100
        R = size * (0.40 if small else 0.36)      # the small orb fills its circle
        ctx = NSGraphicsContext.currentContext()
        ctx.saveGraphicsState()
        ctx.setCompositingOperation_(NSCompositingOperationPlusLighter)
        runs = orb.runs(n=12 if small else 20, steps=28 if small else 40)
        # pieces with (nearly) the same colour and brightness share one path: far fewer draw calls
        groups: dict = {}
        for pts, colour, alpha in runs:
            key = (round(colour[0], 1), round(colour[1], 1), round(colour[2], 1), round(alpha * 8) / 8)
            path = groups.get(key)
            if path is None:
                path = groups[key] = NSBezierPath.bezierPath()
            path.moveToPoint_(NSMakePoint(cx + pts[0][0] * R, cy + pts[0][1] * R))
            for x, y in pts[1:]:
                path.lineToPoint_(NSMakePoint(cx + x * R, cy + y * R))
        # a soft glow in the rings' own colours, then the bright core (the small orb skips the glow)
        passes = ((max(0.8, size / 140), 1.0, 0.0),) if small else ((size / 26, 0.18, 0.25), (max(0.8, size / 140), 0.95, 0.0))
        for width, gain, violet in passes:
            for (r, g, b, alpha), path in groups.items():
                color(_mix((r, g, b), GLOW, violet), min(1.0, alpha * gain)).set()
                path.setLineWidth_(width)
                path.setLineCapStyle_(1)    # round
                path.stroke()
        ctx.restoreGraphicsState()

    def draw_glass(self):
        """A glassy sphere with soft clouds of light drifting inside it."""
        size = self.bounds().size.width
        cx = cy = size / 2
        rs = size * 0.32 * (1 + 0.5 * (orb.scale() - 1))
        h, sat, glow = orb.hue(), orb.p["sat"], orb.p["glow"]

        def oval(x, y, r):
            return NSMakeRect(x - r, y - r, 2 * r, 2 * r)

        # glow around it
        NSGradient.alloc().initWithStartingColor_endingColor_(color(hsv(h, sat, 1), 0.55 * glow), color(hsv(h, sat, 1), 0.0)) \
            .drawInBezierPath_relativeCenterPosition_(NSBezierPath.bezierPathWithOvalInRect_(oval(cx, cy, rs * 1.45)), NSMakePoint(0, 0))
        sphere = NSBezierPath.bezierPathWithOvalInRect_(oval(cx, cy, rs))
        NSGraphicsContext.saveGraphicsState()
        sphere.addClip()
        color(hsv(h + 0.03, min(1, sat * 1.25), 0.42), 1).set()           # deep base colour
        sphere.fill()
        for x, y, r, hue, bright in clouds(orb):                            # drifting light
            c = hsv(hue, sat * 0.35, 1.0)
            NSGradient.alloc().initWithStartingColor_endingColor_(color(c, 0.85 * bright), color(c, 0.0)) \
                .drawInBezierPath_relativeCenterPosition_(NSBezierPath.bezierPathWithOvalInRect_(oval(cx + x * rs, cy + y * rs, r * rs)), NSMakePoint(0, 0))
        # glass: a highlight at the top left, darker towards the edge
        NSGradient.alloc().initWithStartingColor_endingColor_(NSColor.colorWithWhite_alpha_(1, 0.5), NSColor.colorWithWhite_alpha_(1, 0)) \
            .drawInBezierPath_relativeCenterPosition_(NSBezierPath.bezierPathWithOvalInRect_(oval(cx - rs * 0.35, cy + rs * 0.45, rs * 0.45)), NSMakePoint(0, 0))
        NSGradient.alloc().initWithColors_atLocations_colorSpace_(
            [color(hsv(h, sat, 0.2), 0.0), color(hsv(h, sat, 0.2), 0.55)], [0.62, 1.0], NSColorSpace.genericRGBColorSpace()) \
            .drawInBezierPath_relativeCenterPosition_(sphere, NSMakePoint(0, 0))
        NSGraphicsContext.restoreGraphicsState()

    orb_view = OrbView.alloc().initWithFrame_(NSMakeRect((W - ORB) / 2, H - ORB - 6, ORB, ORB))
    orb_view.setWantsLayer_(True)
    orb_view.setLayerContentsRedrawPolicy_(2)   # redraw while it grows or shrinks
    root.addSubview_(orb_view)

    def label(y, h, size, bold=False, alpha=1.0, centre=False):
        t = NSTextField.labelWithString_("")
        t.setFrame_(NSMakeRect(14, y, W - 28, h))
        t.setFont_(NSFont.boldSystemFontOfSize_(size) if bold else NSFont.systemFontOfSize_(size))
        t.setTextColor_(NSColor.whiteColor().colorWithAlphaComponent_(alpha))
        t.setMaximumNumberOfLines_(0)
        if centre:
            t.setAlignment_(1)
        root.addSubview_(t)
        return t

    title = label(H - ORB - 30, 20, 13, bold=True, centre=True)
    body = label(10, H - ORB - 46, 12, alpha=0.88)
    title.setStringValue_("Ready")
    steps: list[str] = []
    last = [_time.time()]

    # ---- full panel while she's busy; a small orb in the corner when she's idle
    from Quartz import CABasicAnimation, CAMediaTimingFunction

    MINI = 56
    box_mini = orb_mini = NSMakeRect(W - MINI - 2, H - MINI - 2, MINI, MINI)

    def fitted():
        """The open box fits what's in it: just her and her status, or taller with the steps listed below."""
        lines = len(steps)
        w = W if lines else ORB + 36
        h = ORB + 32 + (lines * 17 + 14 if lines else 0)
        x = W - w                                   # stay anchored to the top-right corner
        return {"box": NSMakeRect(x, H - h, w, h), "orb": NSMakeRect(x + (w - ORB) / 2, H - ORB - 2, ORB, ORB),
                "title": NSMakeRect(x + 8, H - ORB - 28, w - 16, 20),
                "body": NSMakeRect(x + 14, H - h + 8, w - 28, max(1, lines * 17 + 4))}

    def relayout() -> None:
        """Glide the open box to fit its contents (when a step is added or the list clears)."""
        if mode["mini"]:
            return
        f = fitted()

        def animate(ctx):
            ctx.setDuration_(0.3)
            ctx.setAllowsImplicitAnimation_(True)
            blur.animator().setFrame_(f["box"])
            orb_view.animator().setFrame_(f["orb"])
            title.animator().setFrame_(f["title"])
            body.animator().setFrame_(f["body"])

        NSAnimationContext.runAnimationGroup_completionHandler_(animate, None)

    _f = fitted()                                   # start out already hugging her
    blur.setFrame_(_f["box"]); orb_view.setFrame_(_f["orb"]); title.setFrame_(_f["title"]); body.setFrame_(_f["body"])
    mode = {"mini": False, "idle_since": _time.time(), "frame": 0}

    def set_mini(mini: bool) -> None:
        """Shrink the whole box into a small orb in the corner, or grow it back out, smoothly."""
        if mode["mini"] == mini:
            return
        mode["mini"] = mini
        # growing overshoots a little, like a spring; shrinking eases in gently
        timing = (CAMediaTimingFunction.functionWithControlPoints____(0.4, 0.0, 0.2, 1.0) if mini
                  else CAMediaTimingFunction.functionWithControlPoints____(0.3, 1.35, 0.45, 1.0))
        duration = 0.45 if mini else 0.55
        radius = CABasicAnimation.animationWithKeyPath_("cornerRadius")
        radius.setFromValue_(16 if mini else MINI / 2)
        radius.setToValue_(MINI / 2 if mini else 16)
        radius.setDuration_(duration)
        radius.setTimingFunction_(timing)
        blur.layer().addAnimation_forKey_(radius, "radius")
        blur.layer().setCornerRadius_(MINI / 2 if mini else 16)

        f = fitted()

        def animate(ctx):
            ctx.setDuration_(duration)
            ctx.setTimingFunction_(timing)
            ctx.setAllowsImplicitAnimation_(True)
            blur.animator().setFrame_(box_mini if mini else f["box"])
            orb_view.animator().setFrame_(orb_mini if mini else f["orb"])
            if not mini:
                title.animator().setFrame_(f["title"])
                body.animator().setFrame_(f["body"])
            for text in (title, body):
                text.animator().setAlphaValue_(0.0 if mini else 1.0)

        NSAnimationContext.runAnimationGroup_completionHandler_(animate, None)
        if mini:
            clicker.orderFrontRegardless()
        else:
            clicker.orderOut_(None)

    def tick(_timer=None):
        now = _time.time()
        mode["frame"] += 1
        idle = orb.target == "idle"
        if idle and not mode["mini"] and now - mode["idle_since"] > 4:
            set_mini(True)                              # shrink to the corner a few seconds after finishing
        lively = orb.target in ("listening", "speaking")
        if mode["frame"] % (6 if idle and mode["mini"] else 1 if lively else 2):
            return      # 24 frames a second while she listens or talks, 12 while busy, 4 when idle and small
        orb.update(min(0.15, now - last[0]))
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

    # a soft glowing halo that follows the cursor while she's moving it
    class Halo(NSView):
        def drawRect_(self, rect):
            NSGradient.alloc().initWithStartingColor_endingColor_(
                NSColor.colorWithCalibratedRed_green_blue_alpha_(0.75, 0.55, 1.0, 0.55),
                NSColor.colorWithCalibratedRed_green_blue_alpha_(0.75, 0.55, 1.0, 0.0)) \
                .drawInBezierPath_relativeCenterPosition_(NSBezierPath.bezierPathWithOvalInRect_(NSMakeRect(0, 0, 70, 70)), NSMakePoint(0, 0))

    halo = floating(NSMakeRect(0, 0, 70, 70))
    halo.setContentView_(Halo.alloc().initWithFrame_(NSMakeRect(0, 0, 70, 70)))
    halo_seen = [0.0]

    def hide_halo():
        if _time.time() - halo_seen[0] > 0.9:
            halo.orderOut_(None)

    # the small orb can be clicked: it opens the panel and Freefall starts listening
    class Clickable(NSView):
        def acceptsFirstMouse_(self, event):
            return True

        def mouseDown_(self, event):
            print("open", flush=True)
            set_mini(False)
            orb.set_state("listening")

    clicker = floating(NSMakeRect(full_rect.origin.x + W - MINI - 2, full_rect.origin.y + H - MINI - 2, MINI, MINI))
    clicker.setIgnoresMouseEvents_(False)
    clicker.setLevel_(NSStatusWindowLevel + 1)
    clicker.setContentView_(Clickable.alloc().initWithFrame_(NSMakeRect(0, 0, MINI, MINI)))

    def handle(msg: dict) -> None:
        if msg.get("clear"):
            steps.clear()
        if "level" in msg and hasattr(orb, "set_level"):
            orb.set_level(float(msg["level"]))      # your voice's loudness, while she listens
        if "status" in msg:
            title.setStringValue_(msg["status"])
            orb.set_state(state_for(msg["status"]))
            if orb.target == "idle":
                mode["idle_since"] = _time.time()
            else:
                set_mini(False)                         # busy again: grow back to the full panel
        if "step" in msg:
            mark = {True: "✓ ", False: "✗ "}.get(msg.get("ok"), "… ")
            if msg.get("ok") is not None and steps and steps[-1].startswith("… "):
                steps[-1] = mark + steps[-1][2:]           # mark the step that was in progress
            elif msg["step"]:
                steps.append(mark + msg["step"])
            del steps[:-6]
        body.setStringValue_("\n".join(steps))
        if msg.get("clear") or ("step" in msg and msg["step"]):
            relayout()
        panel.orderFrontRegardless()
        if "ring" in msg:
            x, y = msg["ring"]
            # accessibility uses top-left screen coordinates; windows use bottom-left
            ring.setFrameOrigin_((x - 30, screen.size.height - y - 30))
            ring.orderFrontRegardless()
            AppHelper.callLater(0.6, hide_ring)
        if msg.get("hide"):
            panel.orderOut_(None)
        if "cursor" in msg:
            x, y = msg["cursor"]
            halo.setFrameOrigin_((x - 35, screen.size.height - y - 35))
            halo.orderFrontRegardless()
            halo_seen[0] = _time.time()
            AppHelper.callLater(1.0, hide_halo)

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
    NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(1 / 24, ticker, "tick:", None, True)
    threading.Thread(target=reader, daemon=True).start()
    panel.orderFrontRegardless()
    AppHelper.runEventLoop(main=lambda argv: app.run(), installInterrupt=True)


if __name__ == "__main__":
    _run_panel()
