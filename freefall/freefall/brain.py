"""Talking to the local model through Ollama (no API keys, nothing leaves the Mac).

Two things keep a small local model reliable here:
  1. Ollama's structured output: the JSON schema in actions.OLLAMA_FORMAT constrains the reply as it's generated.
  2. Our own check (actions.parse). If a reply still fails, the error goes back to the model once to fix it.

The reply is streamed, so the kill switch can stop her mid-thought instead of waiting for the model to finish,
and a step that takes far too long (usually: the Mac is out of memory) is abandoned with an explanation.
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request

from . import actions
from .killswitch import KILL, Stopped

STEP_LIMIT = 90   # seconds: a single decision taking longer than this means something's wrong (usually memory)


class BrainError(RuntimeError):
    pass


class Brain:
    def __init__(self, cfg):
        self.cfg = cfg
        self.last_raw = ""     # the latest reply exactly as the model wrote it (sent back verbatim, so Ollama can reuse its work)
        self.last_stats: dict = {}     # Ollama's timings for the latest reply
        self.mode = "chat"             # "chat" (Ollama writes out the conversation) or "raw" (we do): see speed_test

    def _chat(self, messages: list[dict], images: list[str] | None = None, predict: int = 300) -> str:
        options = {"temperature": 0, "num_ctx": 6144, "num_predict": predict}
        if self.mode == "raw" and not images:
            # we write the conversation out ourselves, so each request is exactly the last one plus what's new,
            # word for word: then Ollama only has to read the new part (see render())
            body = {"model": self.cfg.model, "prompt": render(messages), "raw": True, "stream": True,
                    "keep_alive": self.cfg.keep_alive, "format": actions.OLLAMA_FORMAT, "options": options}
            url = "/api/generate"
        else:
            if images:  # base64 screenshots go on the last message
                messages = messages[:-1] + [{**messages[-1], "images": images}]
            body = {"model": self.cfg.model, "messages": messages, "stream": True, "think": False,
                    "keep_alive": self.cfg.keep_alive, "format": actions.OLLAMA_FORMAT, "options": options}
            url = "/api/chat"
        req = urllib.request.Request(self.cfg.ollama_url + url, data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        # The request runs in the background and this waits for it in short steps, so Escape stops her at once,
        # even while the model is still reading (before it has written a single word).
        import queue
        import threading

        lines: queue.Queue = queue.Queue()
        box: dict = {"finished": False}

        def fetch() -> None:
            try:
                with urllib.request.urlopen(req, timeout=STEP_LIMIT) as resp:
                    box["resp"] = resp
                    for line in resp:
                        lines.put(("line", line))
                lines.put(("end", None))
            except Exception as exc:
                lines.put(("error", exc))

        threading.Thread(target=fetch, daemon=True).start()
        start, parts = time.time(), []
        try:
            while True:
                if KILL.pressed:
                    raise Stopped("Stopped while thinking.")
                if time.time() - start > STEP_LIMIT:
                    raise BrainError(slow_note(self.cfg))
                try:
                    kind, item = lines.get(timeout=0.1)
                except queue.Empty:
                    continue
                if kind == "end":
                    break
                if kind == "error":
                    raise item
                if not item.strip():
                    continue
                chunk = json.loads(item)
                if chunk.get("error"):
                    raise BrainError(f"Ollama error: {chunk['error']}")
                said = chunk.get("message") or {}
                # /api/chat puts the words in message.content; /api/generate in response (or, if Ollama took
                # them for "thinking", in thinking)
                parts.append(said.get("content") or chunk.get("response") or chunk.get("thinking") or "")
                if chunk.get("done"):
                    self.last_stats = chunk      # timings: how much it read and wrote
                    break
            box["finished"] = True
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode(errors="replace")[:300]
            if "not found" in detail:
                raise BrainError(f"The model {self.cfg.model} isn't downloaded. Run: ollama pull {self.cfg.model}") from None
            raise BrainError(f"Ollama error: {detail}") from None
        except urllib.error.URLError:
            raise BrainError("Can't reach Ollama. Open the Ollama app (or run: ollama serve) and try again.") from None
        except TimeoutError:
            raise BrainError(slow_note(self.cfg)) from None
        finally:
            if not box["finished"] and "resp" in box:
                try:
                    box["resp"].close()          # stopped early: drop the connection, so Ollama stops writing too
                except Exception:
                    pass
        return "".join(parts)

    def decide(self, messages: list[dict], images: list[str] | None = None) -> tuple[dict, float]:
        """Ask for the next action. Returns (checked reply, seconds taken). Retries once on an invalid reply."""
        start = time.perf_counter()
        raw = self.last_raw = self._chat(messages, images)
        try:
            return actions.parse(raw), time.perf_counter() - start
        except actions.InvalidReply as exc:
            retry = messages + [{"role": "assistant", "content": raw},
                                {"role": "user", "content": f"That reply was invalid: {exc} Reply again with one valid JSON object."}]
            raw = self.last_raw = self._chat(retry, images)
            try:
                return actions.parse(raw), time.perf_counter() - start
            except actions.InvalidReply as exc2:
                raise BrainError(f"The model gave an invalid reply twice ({exc2}).") from None

    def warm_up(self) -> None:
        """Load the model now (or keep it loaded), without touching what it has already read."""
        body = {"model": self.cfg.model, "prompt": "", "keep_alive": self.cfg.keep_alive, "options": {"num_ctx": 6144}}
        req = urllib.request.Request(self.cfg.ollama_url + "/api/generate", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        try:
            urllib.request.urlopen(req, timeout=180).read()
        except Exception:
            pass

    def version(self) -> str:
        try:
            return json.loads(urllib.request.urlopen(self.cfg.ollama_url + "/api/version", timeout=4).read()).get("version", "?")
        except Exception:
            return "?"

    def pick_model(self) -> str:
        """If the configured model isn't downloaded, use another Qwen 3.5 that is. Returns a note if it switched."""
        try:
            names = {m["name"] for m in json.loads(urllib.request.urlopen(self.cfg.ollama_url + "/api/tags", timeout=4).read()).get("models", [])}
        except Exception:
            return ""
        if self.cfg.model in names:
            return ""
        for other in ("qwen3.5:4b", "qwen3.5:9b", "qwen3.5:2b"):
            if other in names:
                wanted, self.cfg.model = self.cfg.model, other
                return f"{wanted} isn't downloaded, so using {other}. For the lighter, faster one: ollama pull qwen3.5:4b"
        return ""

    def memory_note(self) -> str:
        """'' if the model sits fully in the GPU's memory; otherwise why she'll be slow, and what to do."""
        try:
            ps = json.loads(urllib.request.urlopen(self.cfg.ollama_url + "/api/ps", timeout=4).read())
        except Exception:
            return ""
        others = []
        for m in ps.get("models", []):
            if m.get("name") == self.cfg.model or m.get("model") == self.cfg.model:
                size, vram = m.get("size", 0), m.get("size_vram", 0)
                if size and vram < size * 0.95:
                    return (f"Only {round(100 * vram / size)}% of {self.cfg.model} fits in the Mac's fast memory, so "
                            "thinking will be very slow. " + FIX)
            else:
                others.append(m.get("name", "?"))
        if others:
            return (f"Ollama also has {', '.join(others)} loaded (probably Jarvis). Two models at once can fill 16 GB "
                    "and slow everything down. " + FIX)
        return ""


    def speed_test(self, messages: list[dict]) -> dict:
        """Which way of sending the conversation lets this Mac's Ollama reuse what it has already read?
        Some versions can only carry on from exactly where they stopped, so a reply written back into the
        conversation even slightly differently from how it was first produced means reading everything again.
        Tries both ways: read the instructions, then add one short message and time how long that takes to read."""
        result = {}
        for mode in ("chat", "raw"):
            self.mode = mode
            try:
                first = self._chat(messages, predict=60)
                self._chat(messages + [{"role": "assistant", "content": first},
                                       {"role": "user", "content": "User: thanks\n\nOn screen now: (nothing new)"}], predict=1)
                result[mode] = (self.last_stats.get("prompt_eval_duration") or 0) / 1e9
            except Exception:
                result[mode] = 999.0
        self.mode = "raw" if result["raw"] < result["chat"] * 0.6 else "chat"
        return result


def render(messages: list[dict]) -> str:
    """The conversation written out the way Qwen models read it (ChatML), ending where her reply begins. A past
    reply is written exactly as she produced it, empty thinking included, so each conversation is the previous
    one word for word, plus what's new."""
    out = []
    for m in messages:
        if m["role"] == "assistant":
            out.append(f"<|im_start|>assistant\n<think>\n\n</think>\n\n{m['content']}<|im_end|>\n")
        else:
            out.append(f"<|im_start|>{m['role']}\n{m['content']}<|im_end|>\n")
    out.append("<|im_start|>assistant\n<think>\n\n</think>\n\n")
    return "".join(out)


FIX = ("Quit Jarvis and close heavy apps or Chrome tabs while using Freefall, or switch to the lighter model: "
       "ollama pull qwen3.5:4b, then add \"model\": \"qwen3.5:4b\" to ~/.freefall/config.json.")


def slow_note(cfg) -> str:
    return (f"Thinking took over {STEP_LIMIT} seconds, which usually means the Mac has run out of memory. " + FIX)
