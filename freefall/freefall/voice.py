"""Talking to Freefall: hold right ⌥ to speak, let go to send. She answers out loud (Kokoro by default).

- Recording: sounddevice (16 kHz mono) while the key is held.
- Speech to text: mlx-whisper, which runs on the M4's GPU. The model (~480 MB) downloads once, then works offline.
- Speaking: see Mouth below.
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
    """Her voice. Three engines, best first:
      - "kokoro" (default): Kokoro, a free open-source voice that runs on your Mac and sounds natural.
      - "elevenlabs" (optional, off by default): ElevenLabs over the internet. Needs your API key (the one Jarvis
        uses is found automatically); their free plan has a monthly limit. It breaks the fully-local rule, so it's
        opt-in only.
      - "say": the Mac's built-in voice. Always works, sounds robotic. Used if the others fail.
    Sentences are made one after another while the previous one plays, so long replies start quickly.
    A new line, holding the talk key, or the kill switch cuts off whatever she's saying."""

    def __init__(self, cfg) -> None:
        self.cfg = cfg
        self.engine = cfg.tts
        self._pipe = None          # Kokoro, loaded once
        self._stop = threading.Event()
        self._threads: list[threading.Thread] = []
        self._proc = None
        self.note = ""
        self.on_level: Callable[[float], None] | None = None   # told how loud she is as she speaks (for her orb)

    # ---------------------------------------------------------------- setup
    def warm_up(self) -> None:
        """Pick and load her voice. "system" uses the best macOS Premium/Enhanced voice installed (free, light);
        if there isn't one, Kokoro; if that fails too, the basic Mac voice."""
        if self.engine == "system":
            best = best_system_voice(self.cfg.system_voice)
            if best:
                self.cfg.say_voice = best
                self.engine = "say"
                return
            self.note = ("No Premium Mac voice installed, so using Kokoro (heavier). For a natural, light voice: System "
                         "Settings → Accessibility → Spoken Content → System Voice → Manage Voices → English → download "
                         "\"Zoe (Premium)\" or \"Serena (Premium)\", then restart Freefall.")
            self.engine = "kokoro"
        if self.engine == "elevenlabs" and not eleven_key():
            self.note = "ElevenLabs is selected but no API key was found; using Kokoro."
            self.engine = "kokoro"
        if self.engine != "kokoro":
            return
        try:
            import os

            os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")
            from kokoro import KPipeline

            self._pipe = KPipeline(lang_code="b" if self.cfg.voice.startswith("b") else "a",
                                   repo_id="hexgrad/Kokoro-82M", device="cpu")
            list(self._pipe("Hi.", voice=self.cfg.voice))   # first run is slow; do it now
        except Exception as exc:
            self.note = f"Kokoro voice unavailable ({type(exc).__name__}); using the Mac's voice."
            self.engine = "say"

    # ---------------------------------------------------------------- speaking
    def say(self, text: str, wait: bool = False) -> None:
        self.stop()
        text = " ".join(text.split())
        if not text:
            return
        self._stop = threading.Event()
        stop = self._stop
        target = {"kokoro": self._kokoro, "elevenlabs": self._eleven}.get(self.engine, self._say)
        t = threading.Thread(target=target, args=(text, stop), daemon=True)
        self._threads = [t]
        t.start()
        if wait:
            t.join()

    def speaking(self) -> bool:
        """Is she talking right now?"""
        return any(t.is_alive() for t in self._threads)

    def stop(self) -> None:
        self._stop.set()
        if self._proc and self._proc.poll() is None:
            self._proc.terminate()
        self._proc = None
        try:
            import sounddevice as sd

            sd.stop()
        except Exception:
            pass

    def _level(self, value: float) -> None:
        if self.on_level is not None:
            try:
                self.on_level(value)
            except Exception:
                pass

    def _play_wav(self, path: str, stop: threading.Event) -> None:
        """Play a WAV file, passing on how loud each moment is as it plays, so her orb moves with her voice."""
        loudness = envelope(path)
        self._proc = subprocess.Popen(["afplay", path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        start = time.time()
        while self._proc and self._proc.poll() is None and not stop.is_set():
            i = int((time.time() - start) / STEP)
            if i < len(loudness):
                self._level(loudness[i])
            time.sleep(STEP)
        self._level(0.0)

    def _say(self, text: str, stop: threading.Event) -> None:
        """The Mac's voice. Each sentence is made into a sound file while the one before plays (it takes a moment,
        so there are no gaps), then played. If that doesn't work, she just speaks it directly."""
        import os
        import queue as q
        import re
        import tempfile

        if stop.is_set():
            return
        sentences = [x for x in re.split(r"(?<=[.!?])\s+", text) if x.strip()] or [text]
        files: q.Queue = q.Queue(maxsize=2)
        folder = tempfile.mkdtemp(prefix="freefall-voice-")

        def make() -> None:
            for n, sentence in enumerate(sentences):
                if stop.is_set():
                    break
                path = os.path.join(folder, f"{n}.wav")
                ok = subprocess.run(["say", "-v", self.cfg.say_voice, "-o", path, "--file-format=WAVE",
                                     "--data-format=LEI16@22050", sentence],
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
                files.put((sentence, path if ok and os.path.exists(path) and os.path.getsize(path) > 1000 else None))
            files.put(None)

        threading.Thread(target=make, daemon=True).start()
        while not stop.is_set():
            item = files.get()
            if item is None:
                break
            sentence, path = item
            if path:
                self._play_wav(path, stop)
                os.remove(path)
            else:                                   # couldn't make the file: speak it directly instead
                self._proc = subprocess.Popen(["say", "-v", self.cfg.say_voice, sentence],
                                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                while self._proc and self._proc.poll() is None and not stop.is_set():
                    time.sleep(0.05)
        try:
            os.rmdir(folder)
        except OSError:
            pass

    def _kokoro(self, text: str, stop: threading.Event) -> None:
        """Make each sentence while the previous one plays, so there are no long gaps.
        If Kokoro fails, she says it with the Mac's voice instead, and the reason is printed once."""
        import queue as q

        import numpy as np
        import sounddevice as sd

        chunks: q.Queue = q.Queue(maxsize=3)
        problem: list[str] = []

        def make() -> None:
            try:
                for _gs, _ps, audio in self._pipe(text, voice=self.cfg.voice, speed=self.cfg.voice_speed, split_pattern=r"(?<=[.!?])\s+"):
                    if stop.is_set():
                        break
                    if audio is not None:
                        chunks.put(np.asarray(audio, dtype=np.float32).reshape(-1))
            except Exception as exc:
                problem.append(f"{type(exc).__name__}: {exc}")
            chunks.put(None)

        threading.Thread(target=make, daemon=True).start()
        played = False
        while not stop.is_set():
            audio = chunks.get()
            if audio is None:
                break
            try:
                loudness = _chunks_rms(audio, 24000)
                sd.play(audio, 24000)
                played, start = True, time.time()
                while sd.get_stream().active and not stop.is_set():
                    i = int((time.time() - start) / STEP)
                    if i < len(loudness):
                        self._level(loudness[i])
                    time.sleep(STEP)
                self._level(0.0)
            except Exception as exc:
                problem.append(f"playback: {type(exc).__name__}: {exc}")
                break
        if stop.is_set():
            sd.stop()
            return
        if problem or not played:
            reason = problem[0] if problem else "no audio was produced"
            if reason != self.note:
                self.note = reason
                print(f"\n  🔇 Kokoro voice failed ({reason[:160]}); using the Mac's voice.", flush=True)
            if not played:
                self._say(text, stop)

    def _eleven(self, text: str, stop: threading.Event) -> None:
        import json
        import ssl
        import tempfile
        import urllib.request

        try:
            import certifi

            ctx = ssl.create_default_context(cafile=certifi.where())
        except Exception:
            ctx = ssl.create_default_context()
        req = urllib.request.Request(
            f"https://api.elevenlabs.io/v1/text-to-speech/{self.cfg.elevenlabs_voice}?output_format=mp3_44100_128",
            data=json.dumps({"text": text, "model_id": "eleven_flash_v2_5"}).encode(),
            headers={"xi-api-key": eleven_key(), "Content-Type": "application/json"})
        try:
            audio = urllib.request.urlopen(req, timeout=20, context=ctx).read()
        except Exception:
            # out of credits, offline, bad key: say it locally instead
            if self._pipe is None:
                self.engine = "kokoro"
                self.warm_up()
            return (self._kokoro if self._pipe is not None else self._say)(text, stop)
        if stop.is_set():
            return
        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as f:
            f.write(audio)
        wav = f.name[:-4] + ".wav"
        # turn it into a WAV (with the Mac's own converter) so her orb can follow its loudness
        if subprocess.run(["afconvert", "-f", "WAVE", "-d", "LEI16", f.name, wav],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0:
            self._play_wav(wav, stop)
            return
        self._proc = subprocess.Popen(["afplay", f.name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        while self._proc and self._proc.poll() is None and not stop.is_set():
            time.sleep(0.05)


STEP = 0.05   # seconds: how often her loudness is passed on while she speaks


def _chunks_rms(audio, rate: int) -> list[float]:
    """Loudness (RMS) of each STEP-long slice of a mono float array."""
    import numpy as np

    n = max(1, int(rate * STEP))
    usable = len(audio) // n * n
    if not usable:
        return []
    return [float(v) for v in np.sqrt(np.mean(np.asarray(audio[:usable], dtype=np.float32).reshape(-1, n) ** 2, axis=1))]


def envelope(path: str) -> list[float]:
    """Loudness of a 16-bit WAV file, slice by slice ([] if it can't be read)."""
    import wave

    import numpy as np

    try:
        with wave.open(path, "rb") as w:
            rate, channels, width = w.getframerate(), w.getnchannels(), w.getsampwidth()
            raw = w.readframes(w.getnframes())
        if width != 2:
            return []
        audio = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768
        if channels > 1:
            audio = audio.reshape(-1, channels).mean(axis=1)
        return _chunks_rms(audio, rate)
    except Exception:
        return []


# Natural-sounding female voices that come with macOS (free downloads), best first.
PREFERRED_VOICES = ["Zoe (Premium)", "Ava (Premium)", "Serena (Premium)", "Allison (Premium)", "Susan (Premium)",
                    "Zoe (Enhanced)", "Ava (Enhanced)", "Serena (Enhanced)", "Allison (Enhanced)", "Samantha (Enhanced)",
                    "Kate (Enhanced)", "Karen (Enhanced)", "Moira (Enhanced)"]


def best_system_voice(wanted: str = "") -> str:
    """The best installed macOS voice ('' if only the basic ones are installed)."""
    try:
        listing = subprocess.run(["say", "-v", "?"], capture_output=True, text=True, timeout=10).stdout
    except Exception:
        return ""
    installed = {line.split("  ")[0].strip() for line in listing.splitlines() if line.strip()}
    if wanted and wanted in installed:
        return wanted
    return next((v for v in PREFERRED_VOICES if v in installed), "")


def eleven_key() -> str:
    """Your ElevenLabs key: from the environment, or the one you already gave Jarvis. Never stored by Freefall."""
    import json
    import os
    from pathlib import Path

    if os.environ.get("ELEVENLABS_API_KEY"):
        return os.environ["ELEVENLABS_API_KEY"].strip()
    jarvis = Path.home() / ".openjarvis" / "hud" / "settings.json"
    try:
        return str(json.loads(jarvis.read_text()).get("elevenlabs_api_key", "")).strip()
    except Exception:
        return ""


class Ears:
    """Push-to-talk: records while the hotkey is held, then transcribes and calls on_text with the words."""

    def __init__(self, on_text: Callable[[str], None], model: str = "mlx-community/whisper-small.en-mlx",
                 key: str = "alt_r", on_start: Callable[[], None] | None = None,
                 on_level: Callable[[float], None] | None = None) -> None:
        self.on_text, self.model, self.key_name, self.on_start = on_text, model, key, on_start
        self.on_level = on_level      # told how loud you are while recording (so her orb can move with your voice)
        self.on_state: Callable[[str], None] | None = None   # told when you've finished speaking, or nothing was heard
        self._level_at = 0.0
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
                                          callback=lambda data, n, t, status: self._heard(data))
            self._stream.start()

    def _heard(self, data) -> None:
        self._frames.append(data.copy())
        self._report(data)

    def _report(self, data) -> None:
        """Pass on the loudness, about 20 times a second."""
        if self.on_level is None or time.time() - self._level_at < 0.05:
            return
        import numpy as np

        self._level_at = time.time()
        try:
            self.on_level(float(np.sqrt(np.mean(data ** 2))))
        except Exception:
            pass

    def listen_once(self, wait_for_speech: float = 6.0, end_silence: float = 0.9, longest: float = 20.0) -> str:
        """Hands-free: listen for one answer without holding the key. Waits up to wait_for_speech seconds for you
        to start, and stops once you've been quiet for end_silence seconds. "Quiet" is judged against the room's own
        background noise and how loud you were, so a fan or music doesn't keep it listening.
        Returns the words, or '' if you didn't answer."""
        import numpy as np
        import sounddevice as sd

        from .killswitch import KILL

        chime("Tink")
        presses = KILL.presses      # only a NEW press of Escape stops this (an old one from before doesn't)
        block = int(RATE * 0.05)
        frames, pre = [], []
        floor, peak, started, quiet, waited, total = None, 0.0, False, 0.0, 0.0, 0.0
        with sd.InputStream(samplerate=RATE, channels=1, dtype="float32", blocksize=block) as stream:
            while total < longest:
                if self._held or KILL.presses != presses:   # the talk key took over, or Escape
                    self._said("nothing")
                    return ""
                data, _ = stream.read(block)
                level = float(np.sqrt(np.mean(data ** 2)))
                self._report(data)
                total += 0.05
                # the room's background: the quietest recent level, creeping up slowly if the room gets louder
                floor = level if floor is None or level < floor else floor + (level - floor) * 0.01
                if not started:
                    pre = (pre + [data.copy()])[-10:]       # the last half second, so your first word isn't cut
                    # (the first moments are skipped: that's the chime)
                    if total > 0.4 and level > max(0.012, floor * 3):
                        started, frames, peak = True, list(pre), level
                    else:
                        waited += 0.05
                        if waited >= wait_for_speech:
                            chime("Pop")
                            self._said("nothing")
                            return ""
                    continue
                frames.append(data.copy())
                peak = max(peak, level)
                if level < max(0.008, floor * 2.5, peak * 0.1):
                    quiet += 0.05
                    if quiet >= end_silence:
                        break
                else:
                    quiet = 0.0
        chime("Pop")
        if not frames:
            self._said("nothing")
            return ""
        self._said("thinking")      # stop showing "Listening" straight away, while the words are worked out
        import mlx_whisper

        audio = np.concatenate(frames)[:, 0]
        text = mlx_whisper.transcribe(audio, path_or_hf_repo=self.model, language="en",
                                      condition_on_previous_text=False)["text"].strip()
        if text.strip(" .!?").lower() in ("", "you", "thank you", "thanks for watching"):
            self._said("nothing")
            return ""
        return text

    def _said(self, what: str) -> None:
        """Tell the panel: "thinking" (you've finished, working out your words) or "nothing" (nothing was heard)."""
        if self.on_state is not None:
            try:
                self.on_state(what)
            except Exception:
                pass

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
            self._said("nothing")
            return
        audio = np.concatenate(frames)[:, 0]
        if len(audio) < RATE * 0.4 or float(np.sqrt(np.mean(audio ** 2))) < 0.003:
            self._said("nothing")
            return  # a tap, or silence
        self._said("thinking")
        import mlx_whisper

        text = mlx_whisper.transcribe(audio, path_or_hf_repo=self.model, language="en",
                                      condition_on_previous_text=False)["text"].strip()
        if text and not text.strip(" .!?").lower() in ("", "you", "thank you", "thanks for watching"):
            self.on_text(text)
        else:
            self._said("nothing")


class Wake:
    """Listens for her name ("Ava") so you can talk without touching anything.

    It only does real work when there's a short burst of speech: a few words, then a pause. That burst is checked
    with Whisper's tiny model (fast, ~75 MB) nudged to expect the name. A quiet room costs almost nothing.
    "Ava" alone opens her and listens; "Ava, open Safari" does it straight away.
    It's paused while she's busy or speaking, so she doesn't wake herself up."""

    MODEL = "mlx-community/whisper-tiny.en-mlx"

    def __init__(self, name: str, on_wake: Callable[[str], None], paused: Callable[[], bool]) -> None:
        import re

        self.on_wake, self.paused = on_wake, paused
        n = re.escape(name.lower())
        # how Whisper tends to write "Ava" when it's said quickly
        self.pattern = re.compile(rf"^\W*(?:hey|hi|ok|okay|oh)?\W*({n}|eva|aiva|avah|ava's)\b\W*(.*)$", re.I)
        self.name = name

    def warm_up(self) -> None:
        import numpy as np
        import mlx_whisper

        mlx_whisper.transcribe(np.zeros(RATE // 2, dtype=np.float32), path_or_hf_repo=self.MODEL, language="en")

    def start(self) -> None:
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self) -> None:
        import numpy as np
        import sounddevice as sd

        block = int(RATE * 0.05)
        noise, burst, quiet, voiced = 0.003, [], 0.0, 0.0
        pre: list = []
        with sd.InputStream(samplerate=RATE, channels=1, dtype="float32", blocksize=block) as stream:
            while True:
                data, _ = stream.read(block)
                if self.paused():
                    burst, pre, quiet, voiced = [], [], 0.0, 0.0
                    continue
                level = float(np.sqrt(np.mean(data ** 2)))
                loud = level > max(0.008, noise * 3)
                if not burst and not loud:
                    noise = noise * 0.97 + level * 0.03          # learn the room's background level
                    pre = (pre + [data.copy()])[-6:]              # keep the last 0.3 s, so the start isn't cut
                    continue
                burst.append(data.copy())
                if loud:
                    quiet, voiced = 0.0, voiced + 0.05
                else:
                    quiet += 0.05
                length = len(burst) * 0.05
                if quiet >= 0.5 or length >= 3.0:
                    still_talking = quiet < 0.5
                    if 0.25 <= voiced and length <= 3.2:
                        self._check(np.concatenate(pre + burst)[:, 0], still_talking)
                    burst, pre, quiet, voiced = [], [], 0.0, 0.0

    def _check(self, audio, still_talking: bool) -> None:
        import mlx_whisper

        text = mlx_whisper.transcribe(audio, path_or_hf_repo=self.MODEL, language="en", initial_prompt=f"{self.name}.",
                                      condition_on_previous_text=False)["text"].strip()
        m = self.pattern.match(text)
        if not m:
            return
        rest = m.group(2).strip(" .,!?")
        # "Ava, open Safari" said in one breath: do it. If you're still mid-sentence, listen for the rest.
        self.on_wake("" if still_talking or len(rest.split()) < 2 else rest)
