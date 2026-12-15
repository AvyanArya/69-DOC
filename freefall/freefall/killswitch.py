"""The kill switch: Escape pressed twice, quickly (by default), stops everything Freefall is doing, at once.
(Twice, so an ordinary Escape in another app, closing a menu or leaving full screen, doesn't stop her.)

A global hotkey listener (pynput) runs in the background. Pressing it sets a flag; every action, and every few
typed characters, checks that flag and stops. Throwing the mouse into a screen corner (pyautogui's fail-safe)
also stops, and Ctrl+C in the terminal stops the current task.
"""
from __future__ import annotations

import threading
import time


class Stopped(Exception):
    """Raised inside an action when the kill switch has been pressed."""


class KillSwitch:
    def __init__(self) -> None:
        self._flag = threading.Event()
        self._listener = None
        self.on_press: list = []   # also stop these (e.g. her speaking)
        self.presses = 0           # how many times it's been pressed: lets a listener ask "pressed since I started?"

    def press(self) -> None:
        self.presses += 1
        self._flag.set()
        for fn in self.on_press:
            try:
                fn()
            except Exception:
                pass
        print("\n  ⛔ Kill switch: stopping.", flush=True)

    def reset(self) -> None:
        self._flag.clear()

    @property
    def pressed(self) -> bool:
        return self._flag.is_set()

    def check(self) -> None:
        if self._flag.is_set():
            raise Stopped("Stopped by the kill switch.")

    def listen(self, hotkey: str, within: float = 0.6) -> str:
        """Start the global hotkey listener: Escape twice within `within` seconds, or any other key combination
        once. Returns a note if it can't (e.g. no Input Monitoring permission)."""
        try:
            from pynput import keyboard

            if hotkey.strip("<>").lower() in ("esc", "escape"):
                self._listener = keyboard.Listener(on_press=self._double(keyboard.Key.esc, within))
            else:
                self._listener = keyboard.GlobalHotKeys({hotkey: self.press})
            self._listener.daemon = True
            self._listener.start()
            return ""
        except Exception as exc:  # pynput missing, or macOS refused: Ctrl+C and the mouse fail-safe still work
            return f"Kill-switch hotkey unavailable ({type(exc).__name__}). Use Ctrl+C, or move the mouse to a screen corner."


    def _double(self, key, within: float):
        """A key handler that presses the kill switch when `key` comes twice within `within` seconds."""
        last = [0.0]

        def on_press(k) -> None:
            if k != key:
                last[0] = 0.0                     # anything in between: start counting again
                return
            now = time.monotonic()
            if now - last[0] <= within:
                last[0] = 0.0
                self.press()
            else:
                last[0] = now
        return on_press


KILL = KillSwitch()
