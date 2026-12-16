"""The prompt:  python -m freefall [--dry-run] [--no-voice] [--model NAME]

Type a task, or hold ⌥ (Option) and say it. Both go into one queue and run one at a time.
"""
from __future__ import annotations

import argparse
import queue
import re
import sys
import threading

from .agent import Freefall
from .config import Config
from .killswitch import KILL

# yes, as people actually say it (and as speech recognition writes it): "yeah sure", "yes please", "go for it"
YES = re.compile(r"^\W*(?:um+|uh+|oh|ah|so|well)?\W*(y|yes|yeah|yea|yah|ya|yep|yup|yes please|sure|ok|okay|o\.k\.|alright|all right|"
                 r"go ahead|go for it|do it|please do|confirm|correct|right|absolutely|definitely|of course|sounds good)\b", re.I)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="freefall", description="Operate your Mac by typing or saying what you want.")
    ap.add_argument("--dry-run", action="store_true", help="plan and print actions without doing them")
    ap.add_argument("--no-voice", action="store_true", help="typing only: no push-to-talk, no spoken replies")
    ap.add_argument("--no-panel", action="store_true", help="don't show the on-screen step panel")
    ap.add_argument("--model", help="Ollama model to use (default from config: qwen3.5:9b)")
    ap.add_argument("--check", action="store_true", help="check Ollama, the model and macOS permissions, then exit")
    ap.add_argument("--test-voice", action="store_true", help="say a test sentence with each voice, reporting any problem")
    ap.add_argument("--test-pointer", action="store_true", help="move the pointer round the window in front, to check you can see it")
    ap.add_argument("--test-mic", action="store_true", help="listen once, hands-free, and show what was heard")
    ap.add_argument("task", nargs="*", help="run one task and exit, instead of the prompt")
    a = ap.parse_args(argv)

    cfg = Config.load()
    if a.model:
        cfg.model = a.model
    if a.check:
        return check(cfg)
    if a.test_voice:
        return test_voice(cfg)
    if a.test_pointer:
        return test_pointer()
    if a.test_mic:
        return test_mic(cfg)

    inbox: queue.Queue = queue.Queue()   # ("typed" | "spoken", text) from the keyboard and the microphone
    busy = threading.Event()             # set while she's carrying out a task

    # the on-screen panel of steps, and the ring that flashes where she clicks
    panel = None
    if not a.no_panel and not a.task:
        from . import tools
        from .overlay import Overlay

        panel = Overlay(cfg.orb_style, on_click=lambda: open_and_listen(""),   # clicking the small orb
                        on_close=lambda: KILL.press(),                         # its X: stop everything, tuck away
                        on_resume=lambda: ff.take_control(),                  # "Take control": she carries on
                        glass=cfg.glass)
        tools.on_click = lambda x, y: panel.send(ring=[x, y])
        tools.on_move = lambda x, y: panel.send(cursor=[x, y])

    shown = {"status": "Ready", "said": 0}

    def show(**msg) -> None:
        if "status" in msg:
            shown["status"] = msg["status"]
        if panel:
            panel.send(**msg)
    mouth = ears = None
    voice_note = ""
    if not a.no_voice and not a.task:
        try:
            from .voice import Ears, Mouth

            mouth = Mouth(cfg)
            mouth.on_level = lambda rms: show(level=round(rms, 4))   # her orb moves with her voice
            KILL.on_press.append(mouth.stop)
            KILL.on_press.append(lambda: show(status="Stopped", clear=True))   # the panel reacts at once
            def listening() -> None:
                mouth.stop()
                if busy.is_set():   # talking over her while she works stops what she's doing
                    KILL.press()
                show(status="Listening")

            ears = Ears(lambda text: inbox.put(("spoken", text)), cfg.speech_model, cfg.talk_key, on_start=listening,
                        on_level=lambda rms: show(level=round(rms, 4)))
            # as soon as you stop talking she shows "Thinking"; if nothing was heard, back to "Ready"
            ears.on_state = lambda what: show(status="Thinking" if what == "thinking" else "Ready")
        except Exception as exc:
            voice_note = f"Voice is off ({type(exc).__name__}: {exc}). Run: .venv/bin/pip install -r requirements.txt"

    def say(text: str, wait: bool = False) -> None:
        if not mouth:
            return
        shown["said"] += 1
        shown["text"] = text                # what she's saying, so her own voice can't wake her
        mine = shown["said"]
        show(status="Speaking")
        mouth.say(text, wait=wait)

        def settle() -> None:
            """Once she's actually finished talking, stop showing "Speaking" (unless something else took over)."""
            import time

            time.sleep(0.3)
            while mouth.speaking():
                time.sleep(0.1)
            if shown["said"] == mine and shown["status"] == "Speaking":
                show(status="Ready")

        if wait:
            settle()
        else:
            threading.Thread(target=settle, daemon=True).start()

    def hear_answer(longest: float = 12.0) -> str:
        """After she asks something: listen for the answer hands-free (no key needed). You get time to think: a
        cough or a click doesn't end it, it keeps listening until you actually say something (or ~12 seconds)."""
        import time

        if not ears:
            return ""
        time.sleep(0.25)        # let the last of her voice die away, so it isn't mistaken for you
        show(status="Listening")
        hands_free.set()        # the name listener stays quiet meanwhile
        presses, until, first = KILL.presses, time.time() + longest, True
        try:
            while time.time() < until - 1 and KILL.presses == presses:
                heard = ears.listen_once(wait_for_speech=until - time.time(), chime_on=first)
                first = False
                if heard:
                    return heard
                show(status="Listening")
            return ""
        except Exception:
            return ""
        finally:
            hands_free.clear()

    def confirm(question: str) -> bool:
        """Ask out loud and on screen; answer by voice ("yes", "go ahead") or by typing y/n."""
        print(f"  ⚠️  {question} Go ahead? (y/n)", flush=True)
        say(question + " Shall I go ahead?", wait=True)
        heard = hear_answer()
        kind, answer = ("spoken", heard) if heard else inbox.get()
        if kind == "spoken":
            print(f"  🎙  {answer}")
        return bool(YES.match(answer))

    hands_free = threading.Event()       # set while she's listening for an answer without the key

    def open_and_listen(command: str, start: int | None = None, talking: bool = False) -> None:
        """You clicked her orb or said her name: stop whatever she's doing, then take the command or listen for one.
        start/talking: after "Ava", carry on from that moment of the microphone, so nothing you said is lost."""
        if mouth:
            mouth.stop()
        if busy.is_set():
            KILL.press()
        if command:
            inbox.put(("spoken", command))
            return
        if not ears or hands_free.is_set():
            return

        def listen() -> None:
            hands_free.set()
            try:
                show(status="Listening")
                heard = ears.listen_once(wait_for_speech=8.0, start=start, talking=talking)
                if heard:
                    inbox.put(("spoken", heard))
            finally:
                hands_free.clear()

        threading.Thread(target=listen, daemon=True).start()

    ff = Freefall(cfg, dry_run=a.dry_run, confirm=confirm, event=show)
    note = KILL.listen(cfg.kill_hotkey)
    print(f"Freefall · model {cfg.model}{' · DRY RUN (nothing is done)' if a.dry_run else ''}")
    print(f"Kill switch: Escape twice, quickly (or Ctrl+C, or move the mouse into a screen corner). Log: {cfg.log_file}")
    for n in (note, voice_note):
        if n:
            print("  " + n)
    switched = ff.brain.pick_model()
    if switched:
        print("  " + switched)
    print(f"Loading the model ({cfg.model})…", end="", flush=True)
    ff.warm_up()
    if mouth:
        print(" her voice…", end="", flush=True)
        mouth.warm_up()
    if ears:
        print(" and speech recognition (first time: ~480 MB)…", end="", flush=True)
        try:
            ears.warm_up()
            ears.start()

            def mark_her_voice() -> None:
                """While she talks, and for half a second after, the microphone hears her: mark it, so listening
                never mistakes her words for yours."""
                import time

                while True:
                    if mouth is not None and mouth.speaking():
                        ears.mic.echo_until = ears.mic.count + 10
                    time.sleep(0.05)

            threading.Thread(target=mark_her_voice, daemon=True).start()
            if cfg.wake_word:
                from .voice import Wake

                # her name works any time: while she's working or talking, saying it stops her and she listens
                speaking = (lambda: mouth is not None and mouth.speaking())
                wake = Wake(cfg.name, open_and_listen, paused=lambda: hands_free.is_set() or ears._held, mic=ears.mic,
                            speaking=speaking, own_words=lambda: shown.get("text", ""), careful=busy.is_set)
                ears.name = cfg.name
                wake.warm_up()
                wake.start()
        except Exception as exc:
            ears = None
            print(f"\n  Voice input is off ({type(exc).__name__}: {exc}).", end="")
    print(" ready.\n")
    if mouth and mouth.note:
        print("  " + mouth.note)
    if ff.warm_note:
        print("  ⚠️  " + ff.warm_note)
    if ff.speed_note:
        print("  " + ff.speed_note)
    if panel and panel.glass:
        print("  Panel: " + {"liquid": "Apple's Liquid Glass", "clear": "clear glass", "light": "light frosted glass",
                             "dark": "dark frosted glass"}.get(panel.glass, panel.glass)
              + ' (choose with "glass": "clear", "liquid", "light" or "dark" in ~/.freefall/config.json)')
    memory = ff.brain.memory_note()
    if memory:
        print("  ⚠️  " + memory + "\n")
    if ears:
        print(f"Say \"{cfg.name}\", click her orb, hold ⌥ (Option) and speak, or type a task." if cfg.wake_word
              else "Hold ⌥ (Option) and speak, or type a task.")
        print()
        say(f"Hi, I'm {cfg.name}. Ready when you are.", wait=True)
        open_and_listen("")                 # and straight away she's listening for what you'd like

    if a.task:
        print("→ " + ff.run(" ".join(a.task)))
        return

    def keep_warm() -> None:
        """Every 10 minutes while you're not using her, keep the model loaded and ready (see Freefall.keep_warm)."""
        import time

        while True:
            time.sleep(600)
            if not busy.is_set() and time.time() - ff.last_turn > 300:
                ff.keep_warm()

    threading.Thread(target=keep_warm, daemon=True).start()

    def keyboard_reader() -> None:
        while True:
            try:
                line = input("freefall> ")
            except (EOFError, KeyboardInterrupt):
                inbox.put(("typed", "quit"))
                return
            inbox.put(("typed", line))

    threading.Thread(target=keyboard_reader, daemon=True).start()
    while True:
        try:
            kind, task = inbox.get()
        except KeyboardInterrupt:
            return
        task = task.strip()
        if task.lower() in ("quit", "exit", "q"):
            say("Goodbye.", wait=True)
            if panel:
                panel.close()
            return
        if not task:
            continue
        if kind == "spoken":
            print(f"\n🎙  {task}")
        busy.set()
        try:
            result = ff.run(task)
        except KeyboardInterrupt:
            KILL.press()
            result = "Stopped."
        busy.clear()
        print("→ " + result + "\n")
        if KILL.pressed:                    # Escape twice, or the X: just stop, quietly, and tuck back into the corner
            if not hands_free.is_set():     # (unless you stopped her by saying her name: then she's listening)
                show(status="Stopped")
            if kind == "spoken":
                print("freefall> ", end="", flush=True)
            continue
        spoken = re.sub(r"https?://\S+", "the page", result)
        if ff.awaiting_answer and ears:
            # she asked you something: say it, then listen for your answer without the key
            say(spoken, wait=True)
            answer = hear_answer()
            if answer:
                inbox.put(("spoken", answer))
        else:
            say(spoken)                     # shows "Speaking", then "Ready" once she's actually finished
        if not mouth:
            show(status="Ready")
        if kind == "spoken":
            print("freefall> ", end="", flush=True)


def test_pointer() -> None:
    """`python -m freefall --test-pointer`: glide the pointer round the front window, the way she does."""
    import time

    from . import tools

    box = tools.front_window_box()
    print(f"Window in front: {box or 'none found'}")
    if not box:
        print("  → Click on a normal app window (e.g. Chrome), then run this again within 3 seconds:"
              "\n    sleep 3; .venv/bin/python -m freefall --test-pointer")
        return
    print("Watch the pointer: it should glide round the window's corners and come back.")
    try:
        x, y, w, h = box["x"], box["y"], box["w"], box["h"]
        for px, py in ((x + w * 0.2, y + h * 0.2), (x + w * 0.8, y + h * 0.2), (x + w * 0.8, y + h * 0.8),
                       (x + w * 0.2, y + h * 0.8), (x + w / 2, y + h / 2)):
            tools.glide_to(px, py, 0.8)
            time.sleep(0.2)
        print("✓ Done. If the pointer didn't move: System Settings → Privacy & Security → Accessibility → turn on "
              "Terminal (turn it off and on again if it's already on), then restart Terminal.")
    except Exception as exc:
        print(f"✗ Couldn't move the pointer: {type(exc).__name__}: {exc}")


def test_mic(cfg: Config) -> None:
    """`python -m freefall --test-mic`: listen once, hands-free, printing how loud you are as you go."""
    from .voice import Ears

    def level(rms: float) -> None:
        print(f"\r  loudness {'█' * min(40, int(rms * 400)):<40} {rms:.3f}", end="", flush=True)

    ears = Ears(lambda t: None, cfg.speech_model, on_level=level)
    ears.on_state = lambda what: print(f"\n  ({'you finished: working out your words' if what == 'thinking' else 'nothing heard'})")
    print("Loading speech recognition…")
    ears.warm_up()
    print("After the chime, say something, then stop.")
    heard = ears.listen_once(wait_for_speech=8)
    print(f"\nHeard: {heard!r}" if heard else "\nHeard nothing.")
    if ears.mic.problem:
        print(f"Microphone problem: {ears.mic.problem}")


def test_voice(cfg: Config) -> None:
    """`python -m freefall --test-voice`: try each of her voices out loud and say exactly what goes wrong."""
    import sounddevice as sd

    from .voice import Mouth, eleven_key

    try:
        out = sd.query_devices(kind="output")
        print(f"Sound goes to: {out['name']}  (change it in System Settings → Sound → Output)")
    except Exception as exc:
        print(f"✗ No sound output device found ({exc})")
    for engine in ["system", "kokoro"] + (["elevenlabs"] if eleven_key() else []):
        cfg.tts = engine
        mouth = Mouth(cfg)
        print(f"\n{engine}: loading…", flush=True)
        mouth.warm_up()
        if mouth.engine != engine and not (engine == "system" and mouth.engine == "say"):
            print(f"  ✗ {mouth.note}")
            continue
        if engine == "system":
            print(f"  using the Mac voice: {cfg.say_voice}")
        print(f"  speaking now. Can you hear: \"Hello, this is the {engine} voice\"?", flush=True)
        mouth.say(f"Hello, this is the {engine} voice.", wait=True)
        print("  " + (f"✗ {mouth.note}" if mouth.note else "✓ finished without errors"))


def check(cfg: Config) -> None:
    """`python -m freefall --check`: each thing Freefall needs, with how to fix it if it's missing."""
    import json
    import subprocess
    import urllib.request

    def line(ok: bool, what: str, fix: str = "") -> None:
        print(f"  {'✓' if ok else '✗'} {what}" + ("" if ok else f"\n      → {fix}"), flush=True)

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

    ok, _ = osa('tell application "System Events" to get name of first process whose frontmost is true')
    line(ok, "Accessibility / controlling System Events",
         "System Settings → Privacy & Security → Accessibility → turn on Terminal (and allow it to control System Events if asked)")
    try:
        import Quartz  # noqa: F401
        import pyautogui  # noqa: F401
        line(True, "Typing and shortcuts libraries installed")
    except Exception:
        line(False, "Typing and shortcuts libraries installed", "Run: .venv/bin/pip install -r requirements.txt")
    try:
        from . import ax

        app, found = ax.snapshot()
        line(ax.trusted() and bool(found), f"Can read the front window's buttons ({len(found)} found in {app})",
             "System Settings → Privacy & Security → Accessibility → turn on Terminal; then run this with a normal app window in front")
    except Exception as exc:
        line(False, "Can read the front window's buttons", f"Run: .venv/bin/pip install -r requirements.txt  ({type(exc).__name__})")
    from .tools import can_see_screen

    line(can_see_screen(), "Can see the screen (screenshots, for web pages)",
         "System Settings → Privacy & Security → Screen Recording → turn on Terminal, then restart Terminal")
    note = KILL.listen(cfg.kill_hotkey)
    line(not note, "Kill-switch hotkey can listen",
         "System Settings → Privacy & Security → Input Monitoring → turn on Terminal, then restart Terminal")
    r = subprocess.run(["open", "-Ra", cfg.browser], capture_output=True)
    line(r.returncode == 0, f"{cfg.browser} is installed", f"Install it, or set \"browser\" in ~/.freefall/config.json")
    try:
        import mlx_whisper  # noqa: F401
        import sounddevice as sd

        sd.query_devices(kind="input")
        line(True, "Voice: speech recognition and a microphone are available")
    except Exception as exc:
        line(False, "Voice: speech recognition and a microphone are available",
             f"Run: .venv/bin/pip install -r requirements.txt  ({type(exc).__name__})")
    from .voice import best_system_voice

    voice = best_system_voice(cfg.system_voice)
    line(bool(voice) or cfg.tts != "system", f"Her voice: {voice or cfg.tts}",
         "No Premium Mac voice yet (she'll use the heavier Kokoro). For a natural, light one: System Settings → "
         "Accessibility → Spoken Content → System Voice → Manage Voices → English → download \"Zoe (Premium)\"")
    from .brain import Brain

    mem = Brain(cfg).memory_note()
    line(not mem, "Memory: the model fits (no other big models loaded)", mem)


if __name__ == "__main__":
    main(sys.argv[1:])
