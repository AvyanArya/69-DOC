"""Every action, with a timestamp, appended to ~/.freefall/actions.jsonl (one JSON object per line)."""
from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path


class ActionLog:
    def __init__(self, path: str) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def write(self, **entry) -> None:
        entry = {"time": datetime.now().isoformat(timespec="seconds"), **entry}
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        try:
            os.chmod(self.path, 0o600)  # readable only by you
        except OSError:
            pass
