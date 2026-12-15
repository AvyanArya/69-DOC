"""Settings. Defaults suit a 16 GB Apple Silicon Mac; override any of them in ~/.freefall/config.json."""
from __future__ import annotations

import json
from dataclasses import dataclass, fields
from pathlib import Path

HOME = Path.home() / ".freefall"   # logs and your settings live here, outside the git repo


@dataclass
class Config:
    # Qwen 3.5 9B: good at planning and strict JSON, ~6.6 GB in memory, and it can also read screenshots (phase 3).
    # On a busy machine, "qwen3.5:4b" (~3.3 GB) is faster but makes more mistakes.
    model: str = "qwen3.5:9b"
    ollama_url: str = "http://127.0.0.1:11434"
    keep_alive: str = "20m"        # keep the model loaded between steps and tasks
    max_steps: int = 15            # per task
    stuck_limit: int = 3           # this many failed or repeated steps in a row -> stop and ask
    browser: str = "Google Chrome"
    my_name: str = ""              # optional: lets "email myself" and "sign it from me" work
    my_email: str = ""
    kill_hotkey: str = "<ctrl>+<alt>+<cmd>+k"
    talk_key: str = "alt_r"        # hold to talk (right Option)
    voice: str = "Samantha"        # her voice for `say`; `say -v '?'` lists them (e.g. "Serena", "Kate" if downloaded)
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
