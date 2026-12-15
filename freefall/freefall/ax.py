"""Phase 2 perception: read the front app's buttons, fields and links from the macOS accessibility tree.

Apps describe their own controls to macOS (for VoiceOver). Reading that is far more reliable than guessing from
pixels: every element has a role, a name and an exact on-screen frame. Freefall flattens the front window into a
short numbered list the model can read, e.g.

    [14] AXButton "Compose" (112,180,96,36)

and clicks an element at the centre of its frame.
"""
from __future__ import annotations

from dataclasses import dataclass

# Roles worth showing the model: things you can act on, plus headings for context.
INTERACTIVE = {
    "AXButton", "AXTextField", "AXTextArea", "AXCheckBox", "AXRadioButton", "AXPopUpButton", "AXMenuButton",
    "AXLink", "AXComboBox", "AXSlider", "AXDisclosureTriangle", "AXTab", "AXMenuItem", "AXIncrementor",
    "AXSearchField", "AXCell", "AXHeading",
}
MAX_VISIT = 1500     # nodes looked at (big web pages are cut short rather than read for many seconds)
MAX_ELEMENTS = 90    # elements shown to the model (fewer = faster thinking)


@dataclass
class Element:
    id: int
    role: str
    label: str
    x: int
    y: int
    w: int
    h: int
    secure: bool = False   # a password field: never typed into
    ref: object = None     # the live accessibility object

    @property
    def centre(self) -> tuple[int, int]:
        return self.x + self.w // 2, self.y + self.h // 2

    def line(self) -> str:
        label = "[password field]" if self.secure else self.label
        return f'[{self.id}] {self.role} "{label}" ({self.x},{self.y},{self.w},{self.h})'


def _attr(el, name):
    from ApplicationServices import AXUIElementCopyAttributeValue

    err, value = AXUIElementCopyAttributeValue(el, name, None)
    return value if err == 0 else None


def _several(el, names):
    """Several attributes in one call (much faster than one call each). Missing ones come back as None."""
    from ApplicationServices import AXUIElementCopyMultipleAttributeValues

    err, values = AXUIElementCopyMultipleAttributeValues(el, names, 0, None)
    if err != 0 or values is None:
        return [None] * len(names)
    out = []
    for v in values:
        out.append(v if isinstance(v, (str, list, tuple)) or (v is not None and not _is_error(v)) else None)
    return out


def _is_error(v) -> bool:
    """AX returns a special error value in place of an attribute it doesn't have."""
    try:
        from ApplicationServices import AXValueGetType, kAXValueAXErrorType

        return AXValueGetType(v) == kAXValueAXErrorType
    except Exception:
        return False


def _frame(el):
    from ApplicationServices import AXValueGetValue, kAXValueCGPointType, kAXValueCGSizeType

    pos, size = _attr(el, "AXPosition"), _attr(el, "AXSize")
    if pos is None or size is None:
        return None
    ok1, p = AXValueGetValue(pos, kAXValueCGPointType, None)
    ok2, s = AXValueGetValue(size, kAXValueCGSizeType, None)
    if not (ok1 and ok2):
        return None
    return int(p.x), int(p.y), int(s.width), int(s.height)


def _text(value) -> str:
    return " ".join(str(value).split()) if isinstance(value, str) else ""


def _label(el, role: str) -> str:
    for name in ("AXTitle", "AXDescription", "AXValue", "AXPlaceholderValue", "AXHelp"):
        text = _text(_attr(el, name))
        if text:
            return text[:50]
    if role in ("AXLink", "AXButton", "AXCell", "AXHeading", "AXMenuButton"):
        # links and buttons in web pages often keep their words in a child text element
        for child in (_attr(el, "AXChildren") or [])[:4]:
            text = _text(_attr(child, "AXValue")) or _text(_attr(child, "AXTitle"))
            if text:
                return text[:50]
    return ""


def front_app():
    """(pid, name) of the frontmost app."""
    from AppKit import NSWorkspace

    app = NSWorkspace.sharedWorkspace().frontmostApplication()
    return app.processIdentifier(), str(app.localizedName())


def trusted() -> bool:
    from ApplicationServices import AXIsProcessTrusted

    return bool(AXIsProcessTrusted())


def snapshot() -> tuple[str, list[Element]]:
    """The front window's elements: (app name, numbered list)."""
    from ApplicationServices import AXUIElementCreateApplication, AXUIElementSetAttributeValue

    pid, name = front_app()
    app = AXUIElementCreateApplication(pid)
    # Chrome and Electron apps only build the accessibility tree of web pages when asked
    AXUIElementSetAttributeValue(app, "AXManualAccessibility", True)
    root = _attr(app, "AXFocusedWindow") or ((_attr(app, "AXWindows") or [None])[0])
    if root is None:
        return name, []
    found: list[Element] = []
    queue, visited, seen = [root], 0, set()
    while queue and visited < MAX_VISIT and len(found) < MAX_ELEMENTS:
        el = queue.pop(0)
        visited += 1
        role, sub, children = _several(el, ["AXRole", "AXSubrole", "AXChildren"])
        role, sub = _text(role), _text(sub)
        if sub == "AXSearchField":
            role = "AXSearchField"
        if role in INTERACTIVE or sub == "AXSecureTextField":
            frame = _frame(el)
            if frame and frame[2] > 2 and frame[3] > 2 and frame[1] > -50:
                label = _label(el, role)
                key = (role, label, frame)
                if key not in seen and (label or role in ("AXTextField", "AXTextArea", "AXSearchField", "AXComboBox")):
                    seen.add(key)
                    found.append(Element(len(found) + 1, role, label, *frame, secure=sub == "AXSecureTextField", ref=el))
        queue.extend(children or [])
    return name, found


def describe(app: str, elements: list[Element]) -> str:
    if not elements:
        return f"{app}: no readable controls (the accessibility tree is empty)."
    return f"{app} — elements you can use (id, role, name, x,y,w,h):\n" + "\n".join(e.line() for e in elements)
