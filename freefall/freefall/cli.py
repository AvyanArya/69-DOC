"""The typed REPL:  python -m freefall [--dry-run] [--model NAME]"""
from __future__ import annotations

import argparse
import sys

from .agent import Freefall
from .config import Config
from .killswitch import KILL


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="freefall", description="Operate your Mac by typing what you want.")
    ap.add_argument("--dry-run", action="store_true", help="plan and print actions without doing them")
    ap.add_argument("--model", help="Ollama model to use (default from config: qwen3.5:9b)")
    ap.add_argument("--check", action="store_true", help="check Ollama, the model and macOS permissions, then exit")
    ap.add_argument("task", nargs="*", help="run one task and exit, instead of the prompt")
    a = ap.parse_args(argv)

    cfg = Config.load()
    if a.model:
        cfg.model = a.model
    if a.check:
        return check(cfg)
    ff = Freefall(cfg, dry_run=a.dry_run)

    note = KILL.listen(cfg.kill_hotkey)
    print(f"Freefall · model {cfg.model}{' · DRY RUN (nothing is done)' if a.dry_run else ''}")
    print(f"Kill switch: ⌃⌥⌘K (or Ctrl+C, or move the mouse into a screen corner). Log: {cfg.log_file}")
    if note:
        print("  " + note)
    print("Loading the model…", end="", flush=True)
    ff.brain.warm_up()
    print(" ready.\n")

    if a.task:
        print("→ " + ff.run(" ".join(a.task)))
        return
    while True:
        try:
            task = input("freefall> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if task.lower() in ("quit", "exit", "q"):
            return
        if not task:
            continue
        try:
            print("→ " + ff.run(task) + "\n")
        except KeyboardInterrupt:
            KILL.press()
            print("→ Stopped.\n")


def check(cfg: Config) -> None:
    """`python -m freefall --check`: each thing Freefall needs, with how to fix it if it's missing."""
    import json
    import subprocess
    import urllib.request

    def line(ok: bool, what: str, fix: str = "") -> None:
        print(f"  {'✓' if ok else '✗'} {what}" + ("" if ok else f"\n      → {fix}"))

    print("Freefall check\n")
    try:
        tags = json.loads(urllib.request.urlopen(cfg.ollama_url + "/api/tags", timeout=4).read())
        line(True, "Ollama is running")
        names = {m["name"] for m in tags.get("models", [])}
        line(cfg.model in names, f"Model {cfg.model} is downloaded", f"Run: ollama pull {cfg.model}")
    except Exception:
        line(False, "Ollama is running", "Open the Ollama app, or run: ollama serve")

    def osa(script: str) -> tuple[bool, str]:
        r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=15)
        return r.returncode == 0, (r.stderr or r.stdout).strip()

    ok, msg = osa('tell application "System Events" to get name of first process whose frontmost is true')
    line(ok, "Accessibility / controlling System Events",
         "System Settings → Privacy & Security → Accessibility → turn on Terminal (and allow it to control System Events if asked)")
    try:
        import Quartz  # noqa: F401
        import pyautogui  # noqa: F401
        line(True, "Typing and shortcuts libraries installed")
    except Exception:
        line(False, "Typing and shortcuts libraries installed", "Run: .venv/bin/pip install -r requirements.txt")
    note = KILL.listen(cfg.kill_hotkey)
    line(not note, "Kill-switch hotkey can listen",
         "System Settings → Privacy & Security → Input Monitoring → turn on Terminal, then restart Terminal")
    r = subprocess.run(["open", "-Ra", cfg.browser], capture_output=True)
    line(r.returncode == 0, f"{cfg.browser} is installed", f"Install it, or set \"browser\" in ~/.freefall/config.json")


if __name__ == "__main__":
    main(sys.argv[1:])
