"""The kill switch: Escape (by default) stops everything Freefall is doing, at once.

A global hotkey listener (pynput) runs in the background. Pressing it sets a flag; every action, and every few
typed characters, checks that flag and stops. Throwing the mouse into a screen corner (pyautogui's fail-safe)
also stops, and Ctrl+C in the terminal stops the current task.
"""
from __future__ import annotations

import threading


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

    def listen(self, hotkey: str) -> str:
        """Start the global hotkey listener. Returns a note if it can't (e.g. no Input Monitoring permission)."""
        try:
            from pynput import keyboard

            self._listener = keyboard.GlobalHotKeys({hotkey: self.press})
            self._listener.daemon = True
            self._listener.start()
            return ""
        except Exception as exc:  # pynput missing, or macOS refused: Ctrl+C and the mouse fail-safe still work
            return f"Kill-switch hotkey unavailable ({type(exc).__name__}). Use Ctrl+C, or move the mouse to a screen corner."


KILL = KillSwitch()
