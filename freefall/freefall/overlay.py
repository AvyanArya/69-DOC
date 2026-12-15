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

    def __init__(self, style: str = "iridescent", on_click=None, on_close=None, glass: str = "auto",
                 on_resume=None) -> None:
        self.proc = None
        self.glass = ""                      # "liquid" or "frosted", once the panel has started
        try:
            self.proc = subprocess.Popen([sys.executable, "-m", "freefall.overlay", style, glass], stdin=subprocess.PIPE,
                                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        except Exception:
            self.proc = None
        if self.proc:
            def listen() -> None:   # the panel prints "open" when you click the orb, "hide" when you click its X
                for line in self.proc.stdout:
                    word = line.strip()
                    if word.startswith("glass "):
                        self.glass = word.split()[1]
                        continue
                    try:
                        if word == "open" and on_click:
                            on_click()
                        elif word == "hide" and on_close:
                            on_close()
                        elif word == "resume" and on_resume:
                            on_resume()
                    except Exception:
                        pass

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

    from AppKit import (NSAppearance, NSEvent, NSApplication, NSFontAttributeName, NSForegroundColorAttributeName, NSString, NSApplicationActivationPolicyAccessory, NSBackingStoreBuffered, NSBezierPath,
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
    HALO = 110          # the glow that follows the pointer while she moves it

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
    wanted = sys.argv[2] if len(sys.argv) > 2 else "auto"   # "auto", "clear", "liquid", "light" or "dark"
    if wanted not in ("auto", "clear", "liquid", "light", "dark"):
        wanted = "auto"
    # clear glass (the default) shows what's behind it, blurred, with no milky fill; its text and orb follow what's
    # behind: dark ink on light backgrounds, white and glowing on dark ones. "light"/"dark" are the older frosted looks.
    adaptive = wanted in ("auto", "clear", "liquid")
    theme = {"light": wanted != "dark", "seen": 0.0}

    def appearance() -> None:
        try:
            panel.setAppearance_(NSAppearance.appearanceNamed_("NSAppearanceNameAqua" if theme['light'] else "NSAppearanceNameDarkAqua"))
        except Exception:
            pass
    appearance()

    # ---- the glass behind her. Apple's own glass blurs whatever is behind it, but its frosted materials also lay
    # a milky grey or white fill over the blur, which makes it look like a plain grey card. So for clear glass the
    # blur is kept and that fill is taken out; our own sheen then adds a thin frost, light falling across it, and a
    # bright rim where the edge catches the light. On macOS 26 and later "auto" uses Liquid Glass, in its clear style.
    radius_now = [16.0]
    liquid = False
    blur = None
    if wanted == "liquid":
        try:
            from AppKit import NSGlassEffectView

            blur = NSGlassEffectView.alloc().initWithFrame_(NSMakeRect(0, 0, W, H))
            blur.setCornerRadius_(16)
            liquid = True
        except Exception:
            blur = None
    clear = not liquid and wanted in ("auto", "clear", "liquid")
    if blur is None:
        blur = NSVisualEffectView.alloc().initWithFrame_(NSMakeRect(0, 0, W, H))
        blur.setMaterial_(13 if wanted == "dark" else 6)   # HUD glass (dark) or popover glass: a strong blur of what's behind
        blur.setBlendingMode_(0)     # blur the windows behind, not just this window
        blur.setState_(1)            # always active
        blur.setWantsLayer_(True)
        blur.layer().setCornerRadius_(16)
        blur.layer().setMasksToBounds_(True)
        panel.setHasShadow_(True)
    print("glass " + ("liquid" if liquid else "clear" if clear else wanted), flush=True)

    KEEP_FILTERS = ("blur", "saturat")       # the backdrop's blur and colour boost; not its whitening or greying

    def strip_fill() -> None:
        """Take macOS's milky fill out of the frosted glass, leaving just the blur of what's behind (clear glass).
        The glass can rebuild its layers (e.g. when it resizes), so this runs again now and then; it's cheap."""
        if not clear:
            return

        def walk(layer) -> None:
            for sub in list(layer.sublayers() or []):
                try:
                    if isinstance(sub.delegate(), NSView):
                        continue                    # a view's own layer: the sheen, drawn by us
                except Exception:
                    pass
                name = str(sub.className())
                if "Backdrop" in name:              # the blur itself: keep it, minus any whitening filters
                    try:
                        filters = list(sub.filters() or [])
                        kinds = [str(f.valueForKey_("type") or f.valueForKey_("name") or "") for f in filters]
                        if kinds and all(kinds):
                            kept = [f for f, k in zip(filters, kinds) if any(w in k.lower() for w in KEEP_FILTERS)]
                            if len(kept) < len(filters) and any("blur" in k.lower() for k in kinds):
                                sub.setFilters_(kept)
                    except Exception:
                        pass
                    walk(sub)
                elif sub.sublayers():
                    walk(sub)
                else:
                    sub.setOpacity_(0.0)            # a tint or fill layer: gone
        try:
            walk(blur.layer())
        except Exception:
            pass

    # how the light sits on the glass. Clear glass: just a whisper of frost, so what's behind shows through
    LOOKS = {
        ("clear", True): dict(tint=0.04, diag=(0.16, 0.03, 0.0, 0.04), reflect=0.10, shade=0.0, grain=(0.0, 0.0),
                              glow=(0.16, 0.06, 0.0), rim=(0.95, 0.50, 0.30, 0.80), hairline=0.05),
        ("clear", False): dict(tint=0.02, diag=(0.12, 0.02, 0.0, 0.03), reflect=0.08, shade=0.04, grain=(0.0, 0.0),
                               glow=(0.08, 0.03, 0.0), rim=(0.85, 0.30, 0.12, 0.50), hairline=0.0),
        ("frosted", True): dict(tint=0.16, diag=(0.42, 0.12, 0.0, 0.14), reflect=0.28, shade=0.05, grain=(0.012, 0.04),
                                glow=(0.30, 0.14, 0.05), rim=(0.95, 0.55, 0.35, 0.85), hairline=0.10),
        ("frosted", False): dict(tint=0.06, diag=(0.20, 0.05, 0.0, 0.05), reflect=0.16, shade=0.16, grain=(0.02, 0.07),
                                 glow=(0.07, 0.04, 0.02), rim=(0.85, 0.25, 0.10, 0.45), hairline=0.0),
    }
    G: dict = {}

    def choose_look() -> None:
        G.clear()
        G.update(LOOKS[("clear" if clear else "frosted", theme['light'])])
    choose_look()

    def behind_is_light():
        """Is what's behind the panel light or dark? Looks at a few spots of the screen under it (needs the Screen
        Recording permission, which she has for seeing the screen). None if it can't tell."""
        try:
            import Quartz
            from AppKit import NSBitmapImageRep

            box, origin = blur.frame(), panel.frame().origin
            top = NSScreen.screens()[0].frame().size.height
            rect = Quartz.CGRectMake(origin.x + box.origin.x, top - (origin.y + box.origin.y + box.size.height),
                                     box.size.width, box.size.height)
            image = Quartz.CGWindowListCreateImage(rect, Quartz.kCGWindowListOptionOnScreenBelowWindow,
                                                   panel.windowNumber(), Quartz.kCGWindowImageNominalResolution)
            if image is None:
                return None
            rep = NSBitmapImageRep.alloc().initWithCGImage_(image)
            w, h = rep.pixelsWide(), rep.pixelsHigh()
            if w < 2 or h < 2:
                return None
            rgb = NSColorSpace.genericRGBColorSpace()
            total, n = 0.0, 0
            for i in range(6):
                for j in range(6):
                    c = rep.colorAtX_y_(int((i + 0.5) * w / 6), int((j + 0.5) * h / 6))
                    c = c.colorUsingColorSpace_(rgb) if c is not None else None
                    if c is not None:
                        total += 0.299 * c.redComponent() + 0.587 * c.greenComponent() + 0.114 * c.blueComponent()
                        n += 1
            if not n:
                return None
            brightness = total / n
            return brightness > 0.45 if not theme['light'] else brightness > 0.38   # a little stickiness
        except Exception:
            return None

    def _deep(c):
        """A ring colour made richer and darker, so it reads on white glass: more saturated, lower brightness."""
        import colorsys

        h, sat, v = colorsys.rgb_to_hsv(*c)
        return colorsys.hsv_to_rgb(h, min(1.0, sat * 1.5 + 0.25), v * 0.72)

    def ink(a):
        return NSColor.colorWithCalibratedRed_green_blue_alpha_(0.11, 0.11, 0.13, a)

    def white(a):
        return NSColor.colorWithCalibratedWhite_alpha_(1.0, a)

    def black(a):
        return NSColor.colorWithCalibratedWhite_alpha_(0.0, a)

    def grain():
        """A tile of fine random specks, like the texture of frosted glass."""
        import random

        from AppKit import NSImage

        rng = random.Random(7)
        tile = NSImage.alloc().initWithSize_((96, 96))
        tile.lockFocus()
        for _ in range(1500):
            (white if rng.random() < 0.5 else black)(rng.uniform(*G["grain"])).set()
            NSBezierPath.fillRect_(NSMakeRect(rng.randrange(96), rng.randrange(96), 1, 1))
        tile.unlockFocus()
        return NSColor.colorWithPatternImage_(tile)

    def gradient(colours, stops):
        return NSGradient.alloc().initWithColors_atLocations_colorSpace_(colours, stops, NSColorSpace.genericRGBColorSpace())

    class Sheen(NSView):
        """The light on the glass (frosted glass only; Liquid Glass does its own): a pale tint, light falling across
        from the top left, a reflection near the top, a soft glow just inside the edge, a darker lower edge that
        gives it thickness, a fine grain, and a bright rim where the edge catches the light."""

        texture = None

        def drawRect_(self, rect):
            b = self.bounds()
            w, h = b.size.width, b.size.height
            r = max(0.0, min(radius_now[0], w / 2, h / 2))

            def rounded(inset, radius):
                return NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
                    NSMakeRect(inset, inset, w - 2 * inset, h - 2 * inset), max(0.0, radius), max(0.0, radius))

            shape = rounded(0, r)
            white(G["tint"]).set()
            shape.fill()                                                    # a pale tint
            gradient([white(a) for a in G["diag"]], [0.0, 0.4, 0.7, 1.0]).drawInBezierPath_angle_(shape, -60)
            NSGraphicsContext.currentContext().saveGraphicsState()
            shape.addClip()
            gradient([white(G["reflect"]), white(0.0)], [0.0, 1.0]).drawInBezierPath_relativeCenterPosition_(
                NSBezierPath.bezierPathWithOvalInRect_(NSMakeRect(-w * 0.1, h * 0.55, w * 0.9, h * 0.8)), NSMakePoint(-0.2, 0.3))
            gradient([black(0.0), black(G["shade"])], [0.0, 1.0]).drawInRect_angle_(NSMakeRect(0, 0, w, min(h * 0.35, 60)), -90)
            if G["grain"][1] > 0:                                           # frosted grain (not on clear glass)
                if Sheen.texture is None:
                    Sheen.texture = grain()
                Sheen.texture.set()
                NSBezierPath.fillRect_(b)
            NSGraphicsContext.currentContext().restoreGraphicsState()
            for inset, alpha in zip((2.0, 4.0, 6.5), G["glow"]):            # a soft glow just inside the edge
                ring = rounded(inset, r - inset)
                ring.setLineWidth_(2.0)
                white(alpha).set()
                ring.stroke()
            # the rim: a thin edge, bright at the top left where it catches the light, glinting again at the bottom right
            rim = rounded(0, r)
            rim.appendBezierPath_(rounded(1.3, r - 1.3))
            rim.setWindingRule_(1)                                          # even-odd: just the thin ring
            gradient([white(a) for a in G["rim"]], [0.0, 0.35, 0.65, 1.0]).drawInBezierPath_angle_(rim, -45)
            if G["hairline"]:                                               # a faint outline, so it reads on white
                edge = rounded(0.25, r - 0.25)
                edge.setLineWidth_(0.5)
                black(G["hairline"]).set()
                edge.stroke()

    sheen = None
    if not liquid:
        sheen = Sheen.alloc().initWithFrame_(NSMakeRect(0, 0, W, H))
        sheen.setAutoresizingMask_(18)   # grows and shrinks with the glass
        blur.addSubview_(sheen)

    # ---- clear glass, done by hand: a picture of what's behind the panel, lightly blurred and a little more
    # colourful, painted under the sheen a few times a second (like glassmorphism on the web). This needs the Screen
    # Recording permission she already has for seeing the screen; without it, macOS's own blur is used instead.
    backdrop = None
    behind = {"rect": None, "fps": 10.0}
    BLUR_RADIUS, SATURATION = 6.0, 1.3       # a light blur: shapes behind stay clearly recognisable
    if clear:
        try:
            import Quartz

            if Quartz.CGPreflightScreenCaptureAccess():
                # the picture covers the whole (never-moving) panel window and stays put on screen; the glass box
                # just shows the part of it that's under the box. So when the box grows or shrinks nothing in the
                # picture stretches or jumps: it's like moving a window over a still scene
                backdrop = NSView.alloc().initWithFrame_(NSMakeRect(0, 0, W, H))
                backdrop.setWantsLayer_(True)
                backdrop.layer().setContentsGravity_("resize")
                backdrop.setAutoresizingMask_(0)
                backdrop.setHidden_(True)            # shown once the first picture is ready
                blur.addSubview_positioned_relativeTo_(backdrop, -1, sheen)   # under the sheen
        except Exception:
            backdrop = None

    def where_glass() -> None:
        """Where the panel window is on screen (top-left origin), for the painter thread, and how often to paint."""
        origin = panel.frame().origin
        top = NSScreen.screens()[0].frame().size.height
        behind["rect"] = (origin.x, top - (origin.y + H), W, H)
        behind["fps"] = 5.0 if mode.get("mini") and not mode.get("big") else 15.0

    def place_glass(box) -> None:
        """Move or resize the glass box, keeping the picture behind it fixed on screen."""
        blur.setFrame_(box)
        if backdrop is not None:
            backdrop.setFrame_(NSMakeRect(-box.origin.x, -box.origin.y, W, H))

    def brightness_of(image):
        """How light a picture is, 0 (black) to 1 (white), from a few spots on it; None if it can't tell."""
        try:
            from AppKit import NSBitmapImageRep

            rep = NSBitmapImageRep.alloc().initWithCGImage_(image)
            w, h = rep.pixelsWide(), rep.pixelsHigh()
            rgb = NSColorSpace.genericRGBColorSpace()
            total, n = 0.0, 0
            for i in range(6):
                for j in range(6):
                    c = rep.colorAtX_y_(int((i + 0.5) * w / 6), int((j + 0.5) * h / 6))
                    c = c.colorUsingColorSpace_(rgb) if c is not None else None
                    if c is not None:
                        total += 0.299 * c.redComponent() + 0.587 * c.greenComponent() + 0.114 * c.blueComponent()
                        n += 1
            return total / n if n else None
        except Exception:
            return None

    def show_behind(image, brightness) -> None:
        backdrop.layer().setContents_(image)
        backdrop.setHidden_(False)
        if adaptive and brightness is not None:
            follow_background(brightness > (0.38 if theme['light'] else 0.45))   # a little stickiness

    def give_up_on_backdrop() -> None:
        backdrop.setHidden_(True)
        strip_fill()

    def painter() -> None:
        """Keeps the picture behind the glass fresh (on its own thread, so the orb never stutters)."""
        import Quartz

        context = Quartz.CIContext.contextWithOptions_(None)
        window = panel.windowNumber()
        pad = BLUR_RADIUS * 2              # a margin round it, so the blur at the edges uses what's really there
        fails, n = 0, 0
        while True:
            _time.sleep(1.0 / behind["fps"])
            rect = behind["rect"]
            if not rect:
                continue
            try:
                x, y, w, h = rect
                shot = Quartz.CGWindowListCreateImage(Quartz.CGRectMake(x - pad, y - pad, w + 2 * pad, h + 2 * pad),
                                                      Quartz.kCGWindowListOptionOnScreenBelowWindow, window,
                                                      Quartz.kCGWindowImageNominalResolution)
                if shot is None:
                    raise ValueError("no picture")
                image = Quartz.CIImage.imageWithCGImage_(shot)
                soft = Quartz.CIFilter.filterWithName_("CIGaussianBlur")
                soft.setValue_forKey_(image.imageByClampingToExtent(), "inputImage")
                soft.setValue_forKey_(BLUR_RADIUS, "inputRadius")
                vivid = Quartz.CIFilter.filterWithName_("CIColorControls")
                vivid.setValue_forKey_(soft.valueForKey_("outputImage"), "inputImage")
                vivid.setValue_forKey_(SATURATION, "inputSaturation")
                e = image.extent()
                sx, sy = e.size.width / (w + 2 * pad), e.size.height / (h + 2 * pad)
                crop = Quartz.CGRectMake(e.origin.x + pad * sx, e.origin.y + pad * sy, w * sx, h * sy)
                picture = context.createCGImage_fromRect_(vivid.valueForKey_("outputImage"), crop)
                if picture is None:
                    raise ValueError("no picture")
                n += 1
                light_now = brightness_of(picture) if n % 15 == 1 else None   # every second or so
                AppHelper.callAfter(show_behind, picture, light_now)
                fails = 0
            except Exception:
                fails += 1
                if fails == 3:
                    AppHelper.callAfter(give_up_on_backdrop)
                if fails >= 3:
                    _time.sleep(5)

    def set_radius(r: float) -> None:
        radius_now[0] = r
        if liquid:
            blur.setCornerRadius_(r)
        else:
            blur.layer().setCornerRadius_(r)
            sheen.setNeedsDisplay_(True)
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
        grown = max(0.0, min(1.0, (size - 56) / (ORB - 56)))   # 0 = the small corner orb, 1 = fully open
        R = size * (0.40 - 0.04 * grown)           # the small orb fills its circle
        ctx = NSGraphicsContext.currentContext()
        ctx.saveGraphicsState()
        if not theme['light']:
            ctx.setCompositingOperation_(NSCompositingOperationPlusLighter)   # light adds up where rings cross
        runs = orb.runs(n=20, steps=40)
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
        passes = ((size / 26, (0.14 if theme['light'] else 0.18) * grown, 0.25),) if grown > 0.05 else ()
        passes += ((max(1.3, size / 85) if theme['light'] else max(0.8, size / 140), (1.35 if theme['light'] else 1.0) - 0.05 * grown, 0.0),)
        for width, gain, violet in passes:
            for (r, g, b, alpha), path in groups.items():
                c = _mix((r, g, b), GLOW, violet)
                if theme['light']:                                   # deeper, richer colours that read on white glass
                    c = _deep(c)
                color(c, min(1.0, alpha * gain)).set()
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
        t.setTextColor_(ink(alpha) if theme['light'] else NSColor.whiteColor().colorWithAlphaComponent_(alpha))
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
    MINI = 56
    box_mini = orb_mini = NSMakeRect(W - MINI - 2, H - MINI - 2, MINI, MINI)
    BIG = 76                                          # the small orb while the pointer is over it
    box_big = NSMakeRect(W - BIG - 2, H - BIG - 2, BIG, BIG)

    def on_screen(r):
        o = full_rect.origin
        return NSMakeRect(o.x + r.origin.x, o.y + r.origin.y, r.size.width, r.size.height)

    mode: dict = {}
    TAKE_W = 132

    def fitted():
        """The open box fits what's in it: just her and her status, or taller with the steps listed below."""
        lines = len(steps)
        button = 40 if mode.get("paused") else 0      # room for "Take control"
        w = W if lines else ORB + 36
        h = ORB + 32 + (lines * 17 + 14 if lines else 0) + button
        x = W - w                                   # stay anchored to the top-right corner
        return {"box": NSMakeRect(x, H - h, w, h), "orb": NSMakeRect(x + (w - ORB) / 2, H - ORB - 2, ORB, ORB),
                "title": NSMakeRect(x + 8, H - ORB - 28, w - 16, 20),
                "body": NSMakeRect(x + 14, H - h + 8, w - 28, max(1, lines * 17 + 4)),
                "button": NSMakeRect(x + (w - TAKE_W) / 2, H - ORB - 30 - 36, TAKE_W, 28)}

    # ---- every change of size glides, drawn frame by frame at 60 a second, so nothing ever jumps
    anim = {"timer": None, "src": None, "dst": None, "start": 0.0, "dur": 0.5, "spring": False}

    def now_frames():
        return {"box": blur.frame(), "orb": orb_view.frame(), "title": title.frame(), "body": body.frame(),
                "radius": radius_now[0], "text": float(title.alphaValue())}

    def goal(mini: bool):
        f = fitted()
        if mini:
            return dict(f, box=box_mini, orb=orb_mini, radius=MINI / 2, text=0.0)
        return dict(f, radius=16.0, text=1.0)

    def between(a, b, k):
        return NSMakeRect(a.origin.x + (b.origin.x - a.origin.x) * k, a.origin.y + (b.origin.y - a.origin.y) * k,
                          a.size.width + (b.size.width - a.size.width) * k, a.size.height + (b.size.height - a.size.height) * k)

    def ease(x: float, spring: bool) -> float:
        if spring:                                  # ease-out with a soft overshoot, like it's breathing out
            c1 = 0.7
            return 1 + (c1 + 1) * (x - 1) ** 3 + c1 * (x - 1) ** 2
        return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2      # ease in and out

    def glide(dst, dur: float, spring: bool = False, kind: str = "") -> None:
        anim.update(src=now_frames(), dst=dst, start=_time.time(), dur=dur, spring=spring, kind=kind)
        if anim["timer"] is None:
            anim["timer"] = NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(1 / 60, glider, "step:", None, True)

    def glide_step() -> None:
        x = min(1.0, (_time.time() - anim["start"]) / anim["dur"])
        k = ease(x, anim["spring"])
        src, dst = anim["src"], anim["dst"]
        box = between(src["box"], dst["box"], k)
        place_glass(box)
        orb_view.setFrame_(between(src["orb"], dst["orb"], k))
        title.setFrame_(between(src["title"], dst["title"], k))
        body.setFrame_(between(src["body"], dst["body"], k))
        radius = src["radius"] + (dst["radius"] - src["radius"]) * min(1.0, k)
        set_radius(min(radius, box.size.width / 2, box.size.height / 2))
        if not liquid:
            panel.invalidateShadow()            # the shadow follows the glass as it changes shape
        # words fade out quickly when closing, and in only once there's room for them when opening
        fade = min(1.0, x * 2.5) if dst["text"] < src["text"] else max(0.0, (x - 0.45) / 0.55)
        alpha = src["text"] + (dst["text"] - src["text"]) * fade
        title.setAlphaValue_(alpha)
        body.setAlphaValue_(alpha)
        orb_view.setNeedsDisplay_(True)
        if x >= 1.0 and anim["timer"] is not None:
            anim["timer"].invalidate()
            anim["timer"] = None

    class Glider(NSView):
        def step_(self, timer):
            glide_step()

    glider = Glider.alloc().init()

    def relayout() -> None:
        """Glide the open box to fit its contents (when a step is added or the list clears)."""
        if not mode["mini"]:
            glide(goal(False), 0.35)

    _f = fitted()                                   # start out already hugging her
    place_glass(_f["box"]); orb_view.setFrame_(_f["orb"]); title.setFrame_(_f["title"]); body.setFrame_(_f["body"])
    mode.update({"mini": False, "idle_since": _time.time(), "frame": 0, "dismissed": False, "big": False, "paused": False})

    def set_mini(mini: bool) -> None:
        """Shrink the whole box into a small orb in the corner, or open it back out, smoothly."""
        if mode["mini"] == mini:
            return
        mode["mini"] = mini
        mode["big"] = False
        clicker.setFrame_display_(on_screen(box_mini), False)
        glide(goal(mini), 0.55 if mini else 0.65, spring=not mini)
        if mini:
            clicker.orderFrontRegardless()
        else:
            clicker.orderOut_(None)

    def tick(_timer=None):
        now = _time.time()
        hover()
        mode["frame"] += 1
        if mode["frame"] % 24 == 0:
            strip_fill()                                # keep the glass clear (it can rebuild its layers)
        if backdrop is not None:
            where_glass()                               # the painter thread paints what's behind the glass
        elif adaptive and mode["frame"] % 36 == 18:
            follow_background()                         # dark text on light backgrounds, white on dark ones
        idle = orb.target == "idle"
        if idle and not mode["mini"] and not mode["paused"] and now - mode["idle_since"] > 4:
            set_mini(True)                              # shrink to the corner a few seconds after finishing
        lively = orb.target in ("listening", "speaking")
        if mode["frame"] % (6 if idle and mode["mini"] and not mode["big"] else 1 if lively else 2):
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
                NSColor.colorWithCalibratedRed_green_blue_alpha_(0.75, 0.55, 1.0, 0.75),
                NSColor.colorWithCalibratedRed_green_blue_alpha_(0.75, 0.55, 1.0, 0.0)) \
                .drawInBezierPath_relativeCenterPosition_(NSBezierPath.bezierPathWithOvalInRect_(NSMakeRect(0, 0, HALO, HALO)), NSMakePoint(0, 0))

    halo = floating(NSMakeRect(0, 0, HALO, HALO))
    halo.setContentView_(Halo.alloc().initWithFrame_(NSMakeRect(0, 0, HALO, HALO)))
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

    # ---- a small X in the top-right corner while the pointer is over the panel: tucks her into the corner
    XS = 22

    class CloseButton(NSView):
        def acceptsFirstMouse_(self, event):
            return True

        def drawRect_(self, rect):
            disc = NSBezierPath.bezierPathWithOvalInRect_(NSMakeRect(1, 1, XS - 2, XS - 2))
            (white(0.85) if theme['light'] else black(0.35)).set()
            disc.fill()
            (black(0.12) if theme['light'] else white(0.30)).set()
            disc.setLineWidth_(1.0)
            disc.stroke()
            cross = NSBezierPath.bezierPath()
            cross.moveToPoint_(NSMakePoint(7.5, 7.5)); cross.lineToPoint_(NSMakePoint(XS - 7.5, XS - 7.5))
            cross.moveToPoint_(NSMakePoint(7.5, XS - 7.5)); cross.lineToPoint_(NSMakePoint(XS - 7.5, 7.5))
            cross.setLineWidth_(1.6)
            cross.setLineCapStyle_(1)
            (ink(0.75) if theme['light'] else white(0.9)).set()
            cross.stroke()

        def mouseDown_(self, event):
            print("hide", flush=True)        # Freefall stops her talking
            mode["dismissed"] = True
            closer.orderOut_(None)
            set_mini(True)

    class TakeButton(NSView):
        """ "Take control": hand the Mac back to her, and she carries on."""

        def acceptsFirstMouse_(self, event):
            return True

        def drawRect_(self, rect):
            b = self.bounds()
            pill = NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(NSMakeRect(0.5, 0.5, b.size.width - 1, b.size.height - 1), 14, 14)
            (ink(0.88) if theme['light'] else white(0.92)).set()
            pill.fill()
            text = NSString.stringWithString_("Take control")
            attrs = {NSFontAttributeName: NSFont.systemFontOfSize_weight_(13, 0.3),
                     NSForegroundColorAttributeName: white(1.0) if theme['light'] else ink(1.0)}
            size = text.sizeWithAttributes_(attrs)
            text.drawAtPoint_withAttributes_(NSMakePoint((b.size.width - size.width) / 2, (b.size.height - size.height) / 2), attrs)

        def mouseDown_(self, event):
            print("resume", flush=True)
            taker.orderOut_(None)

    taker = floating(NSMakeRect(0, 0, TAKE_W, 28))
    taker.setIgnoresMouseEvents_(False)
    taker.setLevel_(NSStatusWindowLevel + 1)
    taker.setContentView_(TakeButton.alloc().initWithFrame_(NSMakeRect(0, 0, TAKE_W, 28)))

    closer = floating(NSMakeRect(0, 0, XS, XS))
    closer.setIgnoresMouseEvents_(False)
    closer.setLevel_(NSStatusWindowLevel + 1)
    closer.setContentView_(CloseButton.alloc().initWithFrame_(NSMakeRect(0, 0, XS, XS)))
    shown_x = [False]

    def inside(r) -> bool:
        m, r = NSEvent.mouseLocation(), on_screen(r)
        return r.origin.x <= m.x <= r.origin.x + r.size.width and r.origin.y <= m.y <= r.origin.y + r.size.height

    def hover() -> None:
        """In the corner: the small orb grows a little while the pointer is over it (click it to open her).
        Open: show the X while the pointer is over the panel; hide it otherwise."""
        if mode["mini"] and (anim["timer"] is None or anim.get("kind") == "hover"):
            over = inside(box_big if mode["big"] else box_mini)
            if over != mode["big"]:
                mode["big"] = over
                r = box_big if over else box_mini
                glide(dict(goal(True), box=r, orb=r, radius=r.size.width / 2), 0.32 if over else 0.25,
                      spring=over, kind="hover")
                clicker.setFrame_display_(on_screen(r), False)   # the bigger orb is clickable all over
        over = False
        if not mode["mini"] and anim["timer"] is None:
            m, origin, box = NSEvent.mouseLocation(), panel.frame().origin, blur.frame()
            x0, y0 = origin.x + box.origin.x, origin.y + box.origin.y
            over = x0 <= m.x <= x0 + box.size.width and y0 <= m.y <= y0 + box.size.height
            if over:
                closer.setFrameOrigin_((x0 + box.size.width - XS - 8, y0 + box.size.height - XS - 8))
        if mode["paused"] and not mode["mini"] and anim["timer"] is None:
            o, b = panel.frame().origin, fitted()["button"]
            taker.setFrameOrigin_((o.x + b.origin.x, o.y + b.origin.y))
            if not taker.isVisible():
                taker.orderFrontRegardless()
        elif taker.isVisible():
            taker.orderOut_(None)
        if over and not shown_x[0]:
            closer.setAlphaValue_(0.0)
            closer.orderFrontRegardless()
            closer.animator().setAlphaValue_(1.0)
        elif not over and shown_x[0]:
            closer.orderOut_(None)
        shown_x[0] = over

    def handle(msg: dict) -> None:
        if msg.get("clear"):
            steps.clear()
        if "paused" in msg:                             # she's waiting for you to hand back control
            mode["paused"] = bool(msg["paused"])
            if mode["paused"]:
                mode["dismissed"] = False
                set_mini(False)
            relayout()
        if "level" in msg and hasattr(orb, "set_level"):
            orb.set_level(float(msg["level"]))      # your voice's loudness, while she listens
        if "status" in msg:
            title.setStringValue_(msg["status"])
            orb.set_state(state_for(msg["status"]))
            if orb.target == "idle":
                # stopped with Escape: back to the corner almost at once; otherwise after a few seconds
                mode["idle_since"] = _time.time() - (3.5 if msg["status"] == "Stopped" else 0)
            elif not mode["dismissed"] or msg["status"] == "Listening" or msg.get("clear"):
                mode["dismissed"] = False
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
            halo.setFrameOrigin_((x - HALO / 2, screen.size.height - y - HALO / 2))
            halo.orderFrontRegardless()
            halo_seen[0] = _time.time()
            AppHelper.callLater(1.0, hide_halo)

    def follow_background(is_light=None) -> None:
        """Match the text, orb and buttons to what's behind the glass."""
        if is_light is None:
            is_light = behind_is_light()
        if is_light is None or is_light == theme['light']:
            return
        theme['light'] = is_light
        appearance()
        choose_look()
        Sheen.texture = None
        for t, alpha in ((title, 1.0), (body, 0.88)):
            t.setTextColor_(ink(alpha) if is_light else NSColor.whiteColor().colorWithAlphaComponent_(alpha))
        for v in (sheen, orb_view, closer.contentView(), taker.contentView()):
            if v is not None:
                v.setNeedsDisplay_(True)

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
    strip_fill()
    AppHelper.callLater(0.3, strip_fill)                # once the glass has built its layers on screen
    if backdrop is not None:
        where_glass()
        threading.Thread(target=painter, daemon=True).start()
    if adaptive:
        AppHelper.callLater(0.5, follow_background)
    AppHelper.runEventLoop(main=lambda argv: app.run(), installInterrupt=True)


if __name__ == "__main__":
    _run_panel()
