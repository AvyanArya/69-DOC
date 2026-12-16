"""Talking to Freefall: hold right ⌥ to speak, let go to send. She answers out loud (Kokoro by default).

- Recording: sounddevice (16 kHz mono) while the key is held.
- Speech to text: mlx-whisper, which runs on the M4's GPU. The model (~480 MB) downloads once, then works offline.
- Speaking: see Mouth below.
"""
from __future__ import annotations

import os
import subprocess
import threading
import time
from typing import Callable

os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")   # no "Fetching 4 files" bars in her window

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
        self._held = False
        self._start_at = 0
        self.mic = Mic()                  # always-open microphone shared with the "Ava" listener
        self.mic.on_block = lambda level: self._held and self._report_level(level)   # orb moves while Option is held
        self.name = "Ava"                 # her name: stripped from the start of what you said after "Ava"

    def warm_up(self) -> None:
        """Load (and on first run, download) the speech model, so the first time you talk isn't slow."""
        import numpy as np

        transcribe(np.zeros(RATE // 2, dtype=np.float32), self.model)

    def start(self) -> None:
        """Hold Option (either one, on its own) and speak; let go to send. Option held together with another key is
        a normal shortcut, so that's left alone."""
        from pynput import keyboard

        self.mic.start()
        names = {"alt": ("alt", "alt_l", "alt_r"), "option": ("alt", "alt_l", "alt_r"),
                 "alt_r": ("alt", "alt_l", "alt_r")}.get(self.key_name, (self.key_name,))
        targets = {getattr(keyboard.Key, n) for n in names if hasattr(keyboard.Key, n)}
        state = {"down": False, "other": False, "active": False, "since": 0.0}

        def activate(token: float) -> None:
            time.sleep(0.25)        # held on its own for a moment: it's for talking, not a shortcut
            if state["down"] and not state["other"] and state["since"] == token:
                state["active"] = True
                self._held = True
                if self.on_start:
                    self.on_start()   # e.g. stop her talking, so she doesn't hear herself
                chime("Tink")

        def down(key):
            if key in targets:
                if not state["down"]:
                    state.update(down=True, other=False, active=False, since=time.time())
                    self._start_at = max(self.mic.oldest(), self.mic.count - 6)   # from the moment you pressed it
                    threading.Thread(target=activate, args=(state["since"],), daemon=True).start()
            elif state["down"]:
                state["other"] = True   # Option + another key: a shortcut

        def up(key):
            if key in targets and state["down"]:
                state["down"] = False
                if state["active"]:
                    state["active"] = False
                    self._held = False
                    threading.Thread(target=self._finish, daemon=True).start()

        listener = keyboard.Listener(on_press=down, on_release=up)
        listener.daemon = True
        listener.start()

    def _finish(self) -> None:
        """You let go of Option: take what the shared microphone heard while it was held, and work out the words."""
        import numpy as np

        time.sleep(0.2)  # catch the end of the last word
        blocks = self.mic.read_from(self._start_at, timeout=0.1)
        chime("Pop")
        if not blocks:
            self._said("nothing")
            return
        audio = np.concatenate([d for _, d, _ in blocks])
        if len(audio) < RATE * 0.4 or max(lv for _, _, lv in blocks) < 0.01:
            self._said("nothing")
            return  # a tap, or silence
        self._said("thinking")
        text = transcribe(audio, self.model)
        if text and not text.strip(" .!?").lower() in ("", "you", "thank you", "thanks for watching"):
            self.on_text(text)
        else:
            self._said("nothing")

    def listen_once(self, wait_for_speech: float = 6.0, end_silence: float = 0.8, longest: float = 20.0,
                    start: int | None = None, talking: bool = False, chime_on: bool = True) -> str:
        """Hands-free: listen for one request without holding the key. Waits up to wait_for_speech seconds for you
        to start, and stops once you've been quiet for end_silence seconds. "Quiet" is judged against the room's own
        background and how loud you were, so a fan or music doesn't keep it listening.
        start: carry on from this moment of the shared microphone (after "Ava", so nothing you said is lost);
        talking: you were already mid-sentence then. Returns the words, or '' if you didn't say anything."""
        import numpy as np

        from .killswitch import KILL

        self.mic.start()
        fresh = start is None
        idx = self.mic.count if fresh else max(start, self.mic.oldest())
        idx = max(idx, self.mic.echo_until)         # never start inside her own voice
        first = idx
        if chime_on:
            chime("Tink")
        presses = KILL.presses      # only a NEW press of Escape stops this (an old one from before doesn't)
        frames: list = []
        floor, peak, seen, quiet, waited, run = None, 0.0, talking, 0.0, 0.0, 0
        began = time.time()
        done = False
        while not done and time.time() - began < longest:
            if self._held or KILL.presses != presses:   # the talk key took over, or Escape
                self._said("nothing")
                return ""
            blocks = self.mic.read_from(idx, timeout=0.3)
            if not blocks:                              # the microphone is stalling: count it as quiet
                waited += 0.3
                if not seen and waited >= wait_for_speech:
                    break
                continue
            for i, data, level in blocks:
                idx = i + 1
                if i < self.mic.echo_until:             # she was talking: that's her, not you
                    continue
                self._report_level(level)
                frames.append(data)
                floor = level if floor is None or level < floor else floor + (level - floor) * 0.005
                if not seen:
                    # the first moments of a fresh listen are her chime, so they don't count as you talking
                    loud = level > min(max(0.006, floor * 2.5), 0.03)
                    run = run + 1 if loud else 0
                    # speech, not a click or a cough: loud for 0.15 s in a row
                    if run >= 3 and (not fresh or not chime_on or (i - first) * 0.05 > 0.35):
                        seen, peak = True, level
                        frames = frames[-10:]           # keep half a second before, so the first word isn't cut
                    else:
                        frames = frames[-10:]
                        waited += 0.05
                        if waited >= wait_for_speech:
                            done = True
                            break
                    continue
                peak = max(peak, level)
                if level < max(0.006, floor * 2.0, peak * 0.12):
                    quiet += 0.05
                    if quiet >= end_silence:
                        done = True
                        break
                else:
                    quiet = 0.0
        if seen or chime_on:
            chime("Pop")
        if not seen or not frames:
            self._said("nothing")
            return ""
        self._said("thinking")      # stop showing "Listening" straight away, while the words are worked out
        text = transcribe(np.concatenate(frames), self.model)
        if not fresh:                                   # it began with her name: keep only what came after it
            matched, rest = match_name(text, self.name)
            if matched:
                text = rest
        if text.strip(" .!?,").lower() in ("", "you", "thank you", "thanks for watching"):
            self._said("nothing")
            return ""
        return text

    def _report_level(self, level: float) -> None:
        if self.on_level is None or time.time() - self._level_at < 0.05:
            return
        self._level_at = time.time()
        try:
            self.on_level(level)
        except Exception:
            pass

    def _said(self, what: str) -> None:
        """Tell the panel: "thinking" (you've finished, working out your words) or "nothing" (nothing was heard)."""
        if self.on_state is not None:
            try:
                self.on_state(what)
            except Exception:
                pass


WHISPER = threading.Lock()   # the speech recogniser (MLX) must only be used by one thread at a time


_PATHS: dict = {}      # model name -> its folder on disk
_LOADED: dict = {}     # folder -> the loaded model, kept in memory


def _on_disk(model: str) -> str:
    """The model's folder on this Mac, downloading it only the first time (no checking online after that)."""
    if os.path.isdir(model):
        return model
    from huggingface_hub import snapshot_download

    try:
        return snapshot_download(model, local_files_only=True)
    except Exception:
        return snapshot_download(model)


def transcribe(audio, model: str, prompt: str | None = None) -> str:
    """Speech to text, on the Mac's GPU. Calls are taken one at a time: two at once can freeze MLX.
    Both models (tiny for her name, small for what you say) stay loaded: mlx_whisper on its own keeps only the
    last one and reloads from disk (and checks online) every time it switches, which was slow."""
    import mlx_whisper

    with WHISPER:
        path = _PATHS.get(model)
        if path is None:
            path = _PATHS[model] = _on_disk(model)
        try:
            import mlx.core as mx
            from mlx_whisper.load_models import load_model
            from mlx_whisper.transcribe import ModelHolder

            if path not in _LOADED:
                _LOADED[path] = load_model(path, dtype=mx.float16)
            ModelHolder.model, ModelHolder.model_path = _LOADED[path], path
        except Exception:
            pass                                    # an older mlx_whisper: it loads the model itself
        return mlx_whisper.transcribe(audio, path_or_hf_repo=path, language="en", initial_prompt=prompt,
                                      condition_on_previous_text=False)["text"].strip()


class Mic:
    """One microphone stream that stays open, keeping the last 20 seconds. The "Ava" listener and hands-free
    listening both read from it, so they never fight over the microphone and nothing is lost between them.
    If the microphone changes (headphones plugged in), it reopens by itself."""

    BLOCK = int(RATE * 0.05)     # 50 ms

    def __init__(self) -> None:
        import collections

        self.blocks: collections.deque = collections.deque(maxlen=400)
        self.count = 0
        self.echo_until = 0      # blocks before this one may have her own voice in them: never treat them as yours
        self.cond = threading.Condition()
        self._started = False
        self.problem = ""
        self.on_block: Callable[[float], None] | None = None   # told each block's loudness

    def start(self) -> None:
        if not self._started:
            self._started = True
            threading.Thread(target=self._run, daemon=True).start()

    def _run(self) -> None:
        import numpy as np
        import sounddevice as sd

        while True:
            try:
                with sd.InputStream(samplerate=RATE, channels=1, dtype="float32", blocksize=self.BLOCK) as stream:
                    self.problem = ""
                    while True:
                        data, _ = stream.read(self.BLOCK)
                        mono = data[:, 0].copy()
                        level = float(np.sqrt(np.mean(mono ** 2)))
                        if self.on_block is not None:
                            self.on_block(level)
                        with self.cond:
                            self.blocks.append((self.count, mono, level))
                            self.count += 1
                            self.cond.notify_all()
            except Exception as exc:
                self.problem = f"{type(exc).__name__}: {exc}"
                time.sleep(1.0)                      # e.g. the microphone changed: open it again

    def oldest(self) -> int:
        with self.cond:
            return self.blocks[0][0] if self.blocks else self.count

    def read_from(self, index: int, timeout: float = 0.3) -> list:
        """The blocks from number `index` on, as (number, audio, loudness). Waits a little for new ones."""
        with self.cond:
            if self.count <= index:
                self.cond.wait(timeout)
            return [b for b in self.blocks if b[0] >= index]


NAME_SOUNDALIKES = {"eva", "aiva", "avah", "ava's", "eva's", "avva", "aava", "ayva", "abba", "avia", "aver", "ova"}


def match_name(text: str, name: str = "Ava") -> tuple[bool, str]:
    """Does this start with her name, allowing for how speech recognition mishears it ("Eva", "Ayva", "Avi")?
    Returns (matched, what came after the name)."""
    import difflib
    import re

    name = name.lower()
    words = list(re.finditer(r"[\w']+", text))
    for n, m in enumerate(words[:2]):               # the name, or "hey"/"ok" then the name
        w = m.group().lower()
        close = w == name or w in NAME_SOUNDALIKES or (
            len(w) <= len(name) + 2 and difflib.SequenceMatcher(None, w, name).ratio() >= 0.66)
        if close and (n == 0 or words[0].group().lower() in ("hey", "hi", "ok", "okay", "oh", "yo")):
            return True, text[m.end():].lstrip(" .,!?:;-").rstrip()
    return False, ""


def name_anywhere(text: str, name: str) -> bool:
    """Is her name (or something that sounds like it) anywhere in this text?"""
    words = text.split()
    return any(match_name(" ".join(words[i:i + 2]), name)[0] for i in range(len(words)))


class Wake:
    """Listens for her name ("Ava") so you can talk without touching anything.

    It only does real work when there's a short burst of speech: a few words, then a pause. That burst is checked
    with Whisper's tiny model (fast, ~75 MB) nudged to expect the name. A quiet room costs almost nothing.
    "Ava" alone opens her and listens; "Ava, open Safari" does it straight away; if you carry straight on talking
    after her name, she keeps listening from where you were, so nothing is lost.
    It also works while she's busy or talking: her name stops her and she listens (her own voice saying her name
    doesn't count)."""

    MODEL = "mlx-community/whisper-tiny.en-mlx"

    def __init__(self, name: str, on_wake: Callable[..., None], paused: Callable[[], bool], mic: Mic,
                 speaking: Callable[[], bool] = lambda: False, own_words: Callable[[], str] = lambda: "",
                 careful: Callable[[], bool] = lambda: False) -> None:
        import re

        self.on_wake, self.paused, self.mic = on_wake, paused, mic
        self.speaking, self.own_words = speaking, own_words   # while she talks, you can still stop her with her name
        self.careful = careful      # she's working or talking: stopping her by mistake is worse than a missed call
        n = re.escape(name.lower())
        # how Whisper tends to write "Ava" when it's said quickly
        self.pattern = re.compile(rf"^\W*(?:hey|hi|ok|okay|oh)?\W*({n}|eva|aiva|avah|ava's)\b\W*(.*)$", re.I | re.S)
        self.name = name

    def warm_up(self) -> None:
        import numpy as np

        transcribe(np.zeros(RATE // 2, dtype=np.float32), self.MODEL)

    def start(self) -> None:
        self.mic.start()
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self) -> None:
        import numpy as np

        idx = self.mic.count
        noise, burst, quiet, voiced, began = 0.003, [], 0.0, 0.0, 0
        pre: list = []
        while True:
            for i, data, level in self.mic.read_from(idx, timeout=0.5):
                idx = i + 1
                if self.paused():
                    burst, pre, quiet, voiced = [], [], 0.0, 0.0
                    continue
                loud = level > max(0.008, noise * 3)
                if not burst and not loud:
                    noise = noise * 0.97 + level * 0.03          # learn the room's background level
                    pre = (pre + [(i, data)])[-6:]                # keep the last 0.3 s, so the start isn't cut
                    continue
                if not burst:
                    began = pre[0][0] if pre else i
                burst.append(data)
                if loud:
                    quiet, voiced = 0.0, voiced + 0.05
                else:
                    quiet += 0.05
                length = len(burst) * 0.05
                if quiet >= 0.5 or length >= 3.0:
                    still_talking = quiet < 0.5
                    if 0.25 <= voiced and length <= 3.2:
                        audio = np.concatenate([d for _, d in pre] + burst)
                        self._check(audio, still_talking, began, idx)
                    burst, pre, quiet, voiced = [], [], 0.0, 0.0

    def _check(self, audio, still_talking: bool, began: int, ended: int) -> None:
        try:
            text = transcribe(audio, self.MODEL, prompt=f"{self.name}.")
        except Exception:
            return
        matched, rest = match_name(text, self.name)
        if self.careful() or self.speaking():
            # she's busy or talking, so a mistake would stop her for nothing. Whisper was nudged to expect her name,
            # which can make it "hear" it in a noise, so the name must also be heard without that nudge.
            # Talking over her, her voice is in the recording too, so the name may come anywhere in it; but not
            # while she's saying her own name.
            talking = self.speaking()
            if talking and name_anywhere(self.own_words(), self.name):
                return
            heard = name_anywhere if talking else (lambda t, n: match_name(t, n)[0])
            if not heard(text, self.name):
                return
            try:
                plain = transcribe(audio, self.MODEL)
            except Exception:
                return
            if not heard(plain, self.name):
                return
            print(f"\n  🎙  Heard \"{self.name}\": stopping to listen.", flush=True)
            self.on_wake("", start=ended)
            return
        if not matched:
            return
        rest = rest.strip(" .,!?")
        if still_talking:
            self.on_wake("", start=began, talking=True)       # "Ava, could you…" still going: keep listening from the start
        elif len(rest.split()) >= 2:
            self.on_wake(rest)                                # "Ava, open Safari" in one breath: do it
        else:
            self.on_wake("", start=ended)                     # just "Ava": listen from right after her name
