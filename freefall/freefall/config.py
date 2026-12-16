"""Settings. Defaults suit a 16 GB Apple Silicon Mac; override any of them in ~/.freefall/config.json."""
from __future__ import annotations

import json
from dataclasses import dataclass, fields
from pathlib import Path

HOME = Path.home() / ".freefall"   # logs and your settings live here, outside the git repo


@dataclass
class Config:
    # Qwen 3.5 4B: ~3.3 GB in memory, quick on an M4, and it can also read screenshots (phase 3).
    # "qwen3.5:9b" (~6.6 GB) plans more reliably but is heavy on a 16 GB Mac that's also running other things.
    model: str = "qwen3.5:4b"
    ollama_url: str = "http://127.0.0.1:11434"
    keep_alive: str = "20m"        # keep the model loaded, so she answers quickly; freed after 20 idle minutes
    prompt_mode: str = "auto"      # how the conversation is sent to Ollama: "auto" (tested once, the faster way), "chat" or "raw"
    show_cursor: bool = True       # after each step, glide the pointer to the window she just used, so you can follow
    max_steps: int = 15            # per task
    stuck_limit: int = 3           # this many failed or repeated steps in a row -> stop and ask
    resume_after: float = 5.0      # if you take over the Mac mid-task, she carries on once you've stopped for this many seconds (0: only "Take control")
    browser: str = "Google Chrome"
    name: str = "Ava"              # what she's called (and the word that wakes her)
    wake_word: bool = True         # listen for her name; the Mac shows the microphone in use while this is on
    my_name: str = ""              # optional: lets "email myself" and "sign it from me" work
    my_email: str = ""
    kill_hotkey: str = "<esc>"     # Escape pressed twice, quickly, stops her (anywhere on the Mac); another key: that key combination
    talk_key: str = "alt"          # hold to talk: either Option key, on its own
    tts: str = "system"            # her voice: "system" (best macOS Premium voice: natural and very light),
                                   # "kokoro" (free, local, natural, but heavy), "elevenlabs" (opt-in), "say"
    system_voice: str = ""         # a specific macOS voice, e.g. "Zoe (Premium)"; empty picks the best installed
    voice: str = "af_heart"        # Kokoro voice: af_heart, af_bella, af_nicole (American); bf_emma, bf_isabella (British)
    voice_speed: float = 1.0
    say_voice: str = "Samantha"    # the Mac's built-in voice, used as a fallback
    elevenlabs_voice: str = "Xb7hH8MSUJpSbSDYk0k2"   # "Alice", a British ElevenLabs voice (only if tts is "elevenlabs")
    orb_style: str = "iridescent"   # the orb: "iridescent" (sphere of glowing rings), "glass", or "rings"
    glass: str = "auto"            # the panel: "auto"/"clear" (see-through glass, lightly blurred; text follows what's behind), "liquid" (Apple's Liquid Glass, macOS 26+), "light" (milky frosted) or "dark"
    speech_model: str = "mlx-community/whisper-small.en-mlx"
    log_file: str = str(HOME / "actions.jsonl")

    @classmethod
    def load(cls) -> "Config":
        cfg = cls()
        path = HOME / "config.json"
        if path.exists():
            data = json.loads(path.read_text())
            for f in fields(cls):
                if f.name in data:
                    setattr(cfg, f.name, data[f.name])
        return cfg
