"""The fast path: direct ways of doing things, no screen-reading needed.

Mac-only libraries (Quartz, pyautogui) are imported when first used, so the rest of Freefall (and its tests)
also loads on other systems.
"""
from __future__ import annotations

import subprocess
import time
import urllib.parse

from . import scripts
from .killswitch import KILL, Stopped


class ToolError(RuntimeError):
    pass


def _run(cmd: list[str], timeout: float = 20) -> str:
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise ToolError(f"{cmd[0]} took too long") from None
    if out.returncode:
        raise ToolError((out.stderr or out.stdout).strip().splitlines()[-1][:200] if (out.stderr or out.stdout).strip() else f"{cmd[0]} failed")
    return out.stdout.strip()


# ------------------------------------------------------------------ apps and links

def open_app(name: str) -> str:
    _run(["open", "-a", name])
    return f"Opened {name}."


def open_url(url: str, browser: str) -> str:
    if "://" not in url:
        url = "https://" + url
    _run(["open", "-a", browser, url])
    return f"Opened {url} in {browser}."


def web_search(query: str, site: str, browser: str) -> str:
    q = urllib.parse.quote_plus(query)
    url = (f"https://www.youtube.com/results?search_query={q}" if site == "youtube"
           else f"https://www.google.com/search?q={q}")
    return open_url(url, browser).replace("Opened", "Searched with")


def draft_gmail(to: str, subject: str, body: str, browser: str) -> str:
    """Gmail's own 'compose' link: opens a filled-in draft. Gmail saves it as a draft; nothing is sent.
    A name without an address (e.g. "Ernie") is left out of To, so you can pick the right contact yourself."""
    address = to if "@" in to else ""
    params = urllib.parse.urlencode({"view": "cm", "fs": "1", "to": address, "su": subject, "body": body},
                                    quote_via=urllib.parse.quote)
    open_url("https://mail.google.com/mail/?" + params, browser)
    if address:
        return f"Opened a Gmail draft to {address} (not sent)."
    return f"Opened a Gmail draft (not sent). Add {to}'s address in the To field: I don't know it."


def run_applescript(name: str, params: dict) -> str:
    script = scripts.LIBRARY[name]
    _run(["osascript", "-e", script.source, *scripts.argv_for(script, params)], timeout=30)
    return f"Ran {name}."


# ------------------------------------------------------------------ keyboard

KEY_ALIASES = {"cmd": "command", "alt": "option", "opt": "option", "ctrl": "ctrl", "return": "return",
               "enter": "return", "esc": "escape", "delete": "backspace", "backspace": "backspace"}


def hotkey(keys: str) -> str:
    import pyautogui

    pyautogui.FAILSAFE = True   # throwing the mouse into a screen corner also stops everything
    parts = [KEY_ALIASES.get(p.strip().lower(), p.strip().lower()) for p in keys.replace(" ", "").split("+") if p]
    KILL.check()
    pyautogui.hotkey(*parts, interval=0.04)
    return f"Pressed {keys}."


def type_text(text: str) -> str:
    """Type any text (accents and emoji too) as keyboard events, a few characters at a time.
    The kill switch is checked between chunks, so a long text stops promptly."""
    import Quartz

    def post(chunk: str) -> None:
        for down in (True, False):
            ev = Quartz.CGEventCreateKeyboardEvent(None, 0, down)
            Quartz.CGEventKeyboardSetUnicodeString(ev, len(chunk), chunk)
            Quartz.CGEventPost(Quartz.kCGHIDEventTap, ev)

    def press_return() -> None:
        for down in (True, False):
            Quartz.CGEventPost(Quartz.kCGHIDEventTap, Quartz.CGEventCreateKeyboardEvent(None, 36, down))

    for i, line in enumerate(text.split("\n")):
        if i:
            KILL.check()
            press_return()
        for start in range(0, len(line), 8):
            KILL.check()
            post(line[start:start + 8])
            time.sleep(0.012)
    return f"Typed {len(text)} characters."


# ------------------------------------------------------------------ mouse (phase 2): the cursor glides so you can follow it

on_click = None   # set by the app to flash a ring where a click lands (the on-screen panel)
on_move = None    # set by the app so a glowing halo follows the cursor while she moves it


def _mouse(kind, x: float, y: float) -> None:
    import Quartz

    ev = Quartz.CGEventCreateMouseEvent(None, kind, (x, y), Quartz.kCGMouseButtonLeft)
    Quartz.CGEventPost(Quartz.kCGHIDEventTap, ev)


def glide_to(x: float, y: float, seconds: float = 0.45) -> None:
    """Move the real cursor smoothly to (x, y), easing in and out, so you can see where it's going."""
    import Quartz

    here = Quartz.CGEventGetLocation(Quartz.CGEventCreate(None))
    x0, y0 = here.x, here.y
    frames = max(8, int(seconds * 60))
    for i in range(1, frames + 1):
        KILL.check()
        t = i / frames
        e = t * t * (3 - 2 * t)                       # smoothstep: slow, fast, slow
        px, py = x0 + (x - x0) * e, y0 + (y - y0) * e
        Quartz.CGWarpMouseCursorPosition((px, py))    # moves the pointer you see
        _mouse(Quartz.kCGEventMouseMoved, px, py)     # and tells apps it moved (hover effects)
        if on_move and i % 3 == 0:
            on_move(int(px), int(py))
        time.sleep(seconds / frames)
    Quartz.CGAssociateMouseAndMouseCursorPosition(True)   # your own mouse keeps control afterwards


def point_at_front(seconds: float = 0.7) -> None:
    """Glide the pointer over the window she just opened or used, so you can see where she's working.
    (It only moves the pointer; nothing is clicked.)"""
    try:
        import Quartz
        from AppKit import NSWorkspace

        pid = NSWorkspace.sharedWorkspace().frontmostApplication().processIdentifier()
        windows = Quartz.CGWindowListCopyWindowInfo(Quartz.kCGWindowListOptionOnScreenOnly
                                                    | Quartz.kCGWindowListExcludeDesktopElements, Quartz.kCGNullWindowID)
        for w in windows or []:
            if w.get("kCGWindowOwnerPID") == pid and w.get("kCGWindowLayer") == 0:
                b = w.get("kCGWindowBounds") or {}
                x, y, width, height = b.get("X", 0), b.get("Y", 0), b.get("Width", 0), b.get("Height", 0)
                if width > 200 and height > 150:
                    glide_to(x + width / 2, y + min(height * 0.35, 260), seconds)
                return
    except Stopped:
        raise
    except Exception:
        pass   # can't find the window: no harm, just don't point


def click_at(x: float, y: float) -> str:
    import Quartz

    glide_to(x, y, seconds=0.6)
    if on_click:
        on_click(int(x), int(y))
    KILL.check()
    _mouse(Quartz.kCGEventLeftMouseDown, x, y)
    time.sleep(0.05)
    _mouse(Quartz.kCGEventLeftMouseUp, x, y)
    return f"Clicked at ({int(x)}, {int(y)})."


def scroll(direction: str, amount: int, at: tuple[int, int] | None) -> str:
    """Scroll the window under the cursor (moving the cursor over the front window first)."""
    import Quartz

    if at:
        glide_to(*at, seconds=0.3)
    lines = max(1, min(int(amount or 5), 30)) * (1 if direction == "up" else -1)
    for _ in range(abs(lines)):
        KILL.check()
        ev = Quartz.CGEventCreateScrollWheelEvent(None, Quartz.kCGScrollEventUnitLine, 1, 1 if lines > 0 else -1)
        Quartz.CGEventPost(Quartz.kCGHIDEventTap, ev)
        time.sleep(0.02)
    return f"Scrolled {direction}."


def wait(seconds: float) -> str:
    end = time.time() + float(seconds)
    while time.time() < end:
        KILL.check()
        time.sleep(0.1)
    return f"Waited {seconds}s."


# ------------------------------------------------------------------ looking (phase 1: just which app and page are in front)

def _front_app() -> str:
    """The frontmost app's name, instantly (no AppleScript)."""
    try:
        from AppKit import NSWorkspace

        return str(NSWorkspace.sharedWorkspace().frontmostApplication().localizedName() or "")
    except Exception:
        return ""


def front_window() -> dict:
    """The frontmost app, its window title and (for Chrome or Safari) the page address. Used to check each step."""
    info = {"app": "", "title": "", "url": ""}
    try:
        info["app"] = _front_app() or _run(["osascript", "-e", 'tell application "System Events" to get name of first process whose frontmost is true'], 5)
        info["title"] = _run(["osascript", "-e", f'tell application "System Events" to tell process "{info["app"]}" to '
                                                'if (count of windows) > 0 then get name of front window'], 5)
        if info["app"] == "Google Chrome":
            info["url"] = _run(["osascript", "-e", 'tell application "Google Chrome" to get URL of active tab of front window'], 5)
        elif info["app"] == "Safari":
            info["url"] = _run(["osascript", "-e", 'tell application "Safari" to get URL of front document'], 5)
    except ToolError:
        pass
    return info


BROWSERS = {"safari": "Safari", "chrome": "Google Chrome", "google chrome": "Google Chrome", "firefox": "Firefox",
            "arc": "Arc", "edge": "Microsoft Edge", "brave": "Brave Browser"}


def execute(action: str, args: dict, browser: str) -> str:
    """Run one checked action. Returns a short result for the model; raises ToolError or Stopped."""
    KILL.check()
    if action == "open_app":
        return open_app(args["name"])
    named = BROWSERS.get(str(args.get("browser", "")).strip().lower(), browser)  # a browser you asked for by name
    if action == "open_url":
        return open_url(args["url"], named)
    if action == "web_search":
        return web_search(args["query"], args.get("site") or "google", named)
    if action == "draft_gmail":
        return draft_gmail(args["to"], args.get("subject", ""), args.get("body", ""), browser)
    if action == "run_applescript":
        return run_applescript(args["script"], args.get("params", {}))
    if action == "hotkey":
        return hotkey(args["keys"])
    if action == "type_text":
        return type_text(args["text"])
    if action == "wait":
        return wait(args["seconds"])
    raise ToolError(f"{action} isn't something I can do yet.")


__all__ = ["execute", "front_window", "ToolError", "Stopped"]
