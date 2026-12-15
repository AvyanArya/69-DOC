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
    from AppKit import (NSApplication, NSApplicationActivationPolicyAccessory, NSBackingStoreBuffered, NSBezierPath,
                        NSColor, NSFont, NSMakeRect, NSPanel, NSScreen, NSStatusWindowLevel, NSTextField, NSView,
                        NSVisualEffectView, NSWindowCollectionBehaviorCanJoinAllSpaces,
                        NSWindowCollectionBehaviorFullScreenAuxiliary, NSWindowCollectionBehaviorStationary,
                        NSWindowStyleMaskBorderless, NSWindowStyleMaskNonactivatingPanel)
    from PyObjCTools import AppHelper

    app = NSApplication.sharedApplication()
    app.setActivationPolicy_(NSApplicationActivationPolicyAccessory)   # no Dock icon
    screen = NSScreen.mainScreen().frame()
    W, H = 340, 200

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

    # the step panel, top right
    panel = floating(NSMakeRect(screen.size.width - W - 16, screen.size.height - H - 44, W, H))
    blur = NSVisualEffectView.alloc().initWithFrame_(NSMakeRect(0, 0, W, H))
    blur.setMaterial_(13)        # HUD window material
    blur.setState_(1)            # always active
    blur.setWantsLayer_(True)
    blur.layer().setCornerRadius_(14)
    blur.layer().setMasksToBounds_(True)
    panel.setContentView_(blur)

    def label(y, h, size, bold=False, alpha=1.0):
        t = NSTextField.labelWithString_("")
        t.setFrame_(NSMakeRect(14, y, W - 28, h))
        t.setFont_(NSFont.boldSystemFontOfSize_(size) if bold else NSFont.systemFontOfSize_(size))
        t.setTextColor_(NSColor.whiteColor().colorWithAlphaComponent_(alpha))
        t.setMaximumNumberOfLines_(0)
        blur.addSubview_(t)
        return t

    title = label(H - 34, 20, 13, bold=True)
    body = label(10, H - 50, 12, alpha=0.88)
    title.setStringValue_("Freefall")
    steps: list[str] = []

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
            title.setStringValue_("Freefall · " + msg["status"])
        if "step" in msg:
            mark = {True: "✓ ", False: "✗ "}.get(msg.get("ok"), "… ")
            if msg.get("ok") is not None and steps and steps[-1].startswith("… "):
                steps[-1] = mark + steps[-1][2:]           # mark the step that was in progress
            else:
                steps.append(mark + msg["step"])
            del steps[:-7]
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

    threading.Thread(target=reader, daemon=True).start()
    panel.orderFrontRegardless()
    AppHelper.runEventLoop(main=lambda argv: app.run(), installInterrupt=True)


if __name__ == "__main__":
    _run_panel()
