"""Talking to the local model through Ollama (no API keys, nothing leaves the Mac).

Two things keep a small local model reliable here:
  1. Ollama's structured output: the JSON schema in actions.OLLAMA_FORMAT constrains the reply as it's generated.
  2. Our own check (actions.parse). If a reply still fails, the error goes back to the model once to fix it.
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request

from . import actions


class BrainError(RuntimeError):
    pass


class Brain:
    def __init__(self, cfg):
        self.cfg = cfg

    def _chat(self, messages: list[dict], images: list[str] | None = None) -> str:
        if images:  # phase 3: base64 screenshots go on the last message
            messages = messages[:-1] + [{**messages[-1], "images": images}]
        body = {
            "model": self.cfg.model, "messages": messages, "stream": False, "think": False,
            "keep_alive": self.cfg.keep_alive, "format": actions.OLLAMA_FORMAT,
            "options": {"temperature": 0, "num_ctx": 8192, "num_predict": 400},
        }
        req = urllib.request.Request(self.cfg.ollama_url + "/api/chat", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=180) as resp:
                return json.loads(resp.read())["message"]["content"]
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode(errors="replace")[:300]
            if "not found" in detail:
                raise BrainError(f"The model {self.cfg.model} isn't downloaded. Run: ollama pull {self.cfg.model}") from None
            raise BrainError(f"Ollama error: {detail}") from None
        except urllib.error.URLError:
            raise BrainError("Can't reach Ollama. Open the Ollama app (or run: ollama serve) and try again.") from None

    def decide(self, messages: list[dict], images: list[str] | None = None) -> tuple[dict, float]:
        """Ask for the next action. Returns (checked reply, seconds taken). Retries once on an invalid reply."""
        start = time.perf_counter()
        raw = self._chat(messages, images)
        try:
            return actions.parse(raw), time.perf_counter() - start
        except actions.InvalidReply as exc:
            retry = messages + [{"role": "assistant", "content": raw},
                                {"role": "user", "content": f"That reply was invalid: {exc} Reply again with one valid JSON object."}]
            raw = self._chat(retry, images)
            try:
                return actions.parse(raw), time.perf_counter() - start
            except actions.InvalidReply as exc2:
                raise BrainError(f"The model gave an invalid reply twice ({exc2}).") from None

    def warm_up(self) -> None:
        """Load the model now, so the first task doesn't wait for it."""
        body = {"model": self.cfg.model, "prompt": "", "keep_alive": self.cfg.keep_alive}
        req = urllib.request.Request(self.cfg.ollama_url + "/api/generate", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        try:
            urllib.request.urlopen(req, timeout=180).read()
        except Exception:
            pass
