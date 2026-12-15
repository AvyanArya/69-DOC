"""Talking to Freefall: hold right ⌥ to speak, let go to send. She answers with the Mac's own `say` voice.

- Recording: sounddevice (16 kHz mono) while the key is held.
- Speech to text: mlx-whisper, which runs on the M4's GPU. The model (~480 MB) downloads once, then works offline.
- Speaking: macOS `say` with a female voice (Samantha by default; set "voice" in ~/.freefall/config.json).
"""
from __future__ import annotations

import subprocess
import threading
import time
from typing import Callable

RATE = 16000
SOUNDS = "/System/Library/Sounds/"


def chime(name: str) -> None:
    """A short system sound: Tink when listening starts, Pop when it stops."""
    subprocess.Popen(["afplay", SOUNDS + name + ".aiff"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


class Mouth:
    """Speaks with `say`. A new line, or the kill switch, cuts off the one before."""

    def __init__(self, voice: str = "Samantha", rate: int = 190) -> None:
        self.voice, self.rate, self._proc = voice, rate, None

    def say(self, text: str, wait: bool = False) -> None:
        self.stop()
        if not text.strip():
            return
        self._proc = subprocess.Popen(["say", "-v", self.voice, "-r", str(self.rate), text],
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if wait:
            self._proc.wait()

    def stop(self) -> None:
        if self._proc and self._proc.poll() is None:
            self._proc.terminate()
        self._proc = None


class Ears:
    """Push-to-talk: records while the hotkey is held, then transcribes and calls on_text with the words."""

    def __init__(self, on_text: Callable[[str], None], model: str = "mlx-community/whisper-small.en-mlx",
                 key: str = "alt_r", on_start: Callable[[], None] | None = None) -> None:
        self.on_text, self.model, self.key_name, self.on_start = on_text, model, key, on_start
        self._frames: list = []
        self._stream = None
        self._held = False
        self._lock = threading.Lock()

    def warm_up(self) -> None:
        """Load (and on first run, download) the speech model, so the first time you talk isn't slow."""
        import numpy as np
        import mlx_whisper

        mlx_whisper.transcribe(np.zeros(RATE // 2, dtype=np.float32), path_or_hf_repo=self.model, language="en")

    def start(self) -> None:
        from pynput import keyboard

        target = getattr(keyboard.Key, self.key_name)

        def down(key):
            if key == target and not self._held:
                self._held = True
                self._begin()

        def up(key):
            if key == target and self._held:
                self._held = False
                threading.Thread(target=self._finish, daemon=True).start()

        listener = keyboard.Listener(on_press=down, on_release=up)
        listener.daemon = True
        listener.start()

    def _begin(self) -> None:
        import sounddevice as sd

        if self.on_start:
            self.on_start()   # e.g. stop her talking, so she doesn't hear herself
        chime("Tink")
        with self._lock:
            self._frames = []
            self._stream = sd.InputStream(samplerate=RATE, channels=1, dtype="float32",
                                          callback=lambda data, n, t, status: self._frames.append(data.copy()))
            self._stream.start()

    def _finish(self) -> None:
        import numpy as np

        time.sleep(0.15)  # catch the end of the last word
        with self._lock:
            if self._stream is None:
                return
            self._stream.stop()
            self._stream.close()
            self._stream = None
            frames, self._frames = self._frames, []
        chime("Pop")
        if not frames:
            return
        audio = np.concatenate(frames)[:, 0]
        if len(audio) < RATE * 0.4 or float(np.sqrt(np.mean(audio ** 2))) < 0.003:
            return  # a tap, or silence
        import mlx_whisper

        text = mlx_whisper.transcribe(audio, path_or_hf_repo=self.model, language="en",
                                      condition_on_previous_text=False)["text"].strip()
        if text and not text.strip(" .!?").lower() in ("", "you", "thank you", "thanks for watching"):
            self.on_text(text)
