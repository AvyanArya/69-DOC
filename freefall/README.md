# Freefall

Operate your Mac by typing (and later saying) what you want: "open Chrome and go to bbc.co.uk", "create a note
called Econ revision", "draft an email to Ernie saying I'll be late". Free and fully local: the model runs on
your Mac through Ollama, with no API keys, accounts or subscriptions.

**Status:** Phases 1 and 2, plus voice and conversation. She can open apps, links and searches directly, read the
buttons and fields of the app in front and click them (you see the cursor glide there), and talk things through
with you before doing them. Freefall can use direct tools (apps, links, searches, Gmail drafts, a fixed AppleScript
library, shortcuts and typing). It can't yet read buttons on screen and click them; that's Phase 2.

## How it works

```
you type a task ─▶ safety check of the task
                    │
                    ▼
   ┌──── the model picks ONE action (strict JSON, checked) ◀───────────┐
   │                │                                                   │
   │       safety check of that action ─▶ blocked? stop and say why     │
   │                │        └─▶ sends/deletes/buys? ask you (y/n)      │
   │                ▼                                                   │
   │            do it ─▶ look at what's in front (app, window, page) ───┘
   │                                 until done, max 15 steps
   └─ every action is logged to ~/.freefall/actions.jsonl
```

**Why direct tools first:** a small local model is slower and less accurate than a cloud model. Reading the
screen and guessing where to click multiplies both problems. So Freefall does as much as possible without looking:
`open` for apps and links, search and Gmail links that land straight on the right page, and AppleScript for Notes,
Calendar and window positions. Most tasks take 1 to 3 actions.

**Why strict JSON:** every reply must be `{"thought", "action", "args", "last"}`. Ollama constrains the output to
that shape as it's written, then Freefall checks it again. If a reply is still wrong, the error goes back to the
model once to fix it.

**Why the AppleScripts are fixed:** the model can only pick a script from `freefall/scripts.py` by name and give
it values. Those values are passed as arguments, never pasted into the script text, so nothing the model writes,
or that a web page tricks it into writing, can change what a script does. You can read every script in that file.

## Setup (once)

You already have Ollama and `uv` from Jarvis.

1. **Get the code** (or `git pull` in that folder to update later):
   ```bash
   git clone --depth 1 -b claude/loving-ride-txfkm0 https://github.com/AvyanArya/69-DOC ~/freefall-src
   ```
2. **Install** into its own environment:
   ```bash
   cd ~/freefall-src/freefall && uv venv --python 3.12 && uv pip install -r requirements.txt
   ```
3. **Download the model** (3.3 GB, once):
   ```bash
   ollama pull qwen3.5:4b
   ```
   (`qwen3.5:9b`, 6.6 GB, plans more reliably but is heavy on a 16 GB Mac; set `"model": "qwen3.5:9b"` to use it.)
4. **Permissions for Terminal.** Freefall runs inside Terminal, so Terminal needs these. Open System Settings →
   Privacy & Security, then:
   - **Accessibility** → turn on **Terminal**. Needed for shortcuts, typing and moving windows.
   - **Input Monitoring** → turn on **Terminal**. Needed for the kill-switch hotkey.
   - **Screen Recording** → turn on **Terminal**, then restart Terminal. Lets her see the window in front (a
     screenshot), for web pages and apps whose buttons she can't read any other way. The screenshot stays on your
     Mac: it goes only to the local model.
   - **Automation**: the first time Freefall uses Notes, Calendar, Chrome or System Events, macOS asks whether
     Terminal may control it. Click **OK**.
   - **Microphone**: the first time you hold ⌥ (Option), macOS asks whether Terminal may use the microphone. Click **OK**.
   - **Screen Recording** comes in Phase 3.

   Then quit and reopen Terminal.
5. **Check everything:**
   ```bash
   .venv/bin/python -m freefall --check
   ```

## Run

```bash
cd ~/freefall-src/freefall && .venv/bin/python -m freefall
```

**Call her by name:** say **"Ava"** and she opens and listens, or say it all at once: "Ava, search YouTube for
Lumera". You can also **click her small orb** in the corner. Her name is checked on your Mac, only for short bursts
of speech, so it's light, but the Mac shows the microphone as in use while it's on. Turn it off with
`"wake_word": false`, or rename her with `"name"`.

**Talk:** or hold **⌥ Option** (either one, on its own), say the task, let go. You'll hear a soft "tink" when she starts listening and a "pop"
when she stops. She says "On it", does it, then tells you how it went. When she needs a yes or no (before sending
or deleting anything), she asks out loud; answer by voice ("yes", "go ahead", "no") or type y or n.

**Talk it through:** you don't have to give commands. Say "help me plan my revision tonight" and she'll ask what you
need, suggest a plan, and when you say "yes, put it in my calendar" she does it. When she asks you a question, she
listens for your answer automatically after she finishes speaking (a tink tells you she's listening), so you don't
need to hold ⌥ to reply. Say "start over" to begin a new conversation.

**Watch her work:** when she's busy, a glass panel in the top-right corner shows her orb and each step as it happens
(✓ done, ✗ failed). The panel is clear glass: what's behind it shows through, lightly blurred and a little more
colourful, with only a whisper of frost and a bright thin rim, like glassmorphism on the web. (It's drawn from a picture
of what's behind the panel, so it uses the Screen Recording permission she already has for seeing the screen; without
it she falls back to macOS's own frosted blur.) Her text, orb and buttons follow what's behind the glass: dark on light
backgrounds, white and glowing on dark ones. To choose another look, set `"glass"` in the config to `"liquid"` (Apple's
Liquid Glass, macOS 26 and later), `"light"` (milky frosted) or `"dark"`.

**Sharing the Mac:** you can keep using your Mac while she works. If you move the mouse away or switch to another app,
she doesn't fight you for it: anything that needs the screen (clicking, typing, reading the window) pauses, and the
panel says "You have control" with a **Take control** button. Opening pages carries on behind your window. As soon as
you stop using the mouse and keyboard for a few seconds (`"resume_after"`, 5 by default) she brings her window back and
carries on by herself; click **Take control** to hand back sooner.

**Interrupting her:** say "Ava" any time, even while she's working or talking, and she stops and listens. Clicking the
**X** on her panel stops everything too, like the kill switch. When she asks you something ("Which website?") she
waits for your answer, up to about 12 seconds, and a cough or a click doesn't count as you answering.

**Longer requests:** she works through every part of what you asked ("search YouTube for cats and play the first one"):
after each action she checks the screen and does the next thing, and only stops when all of it is done. The box fits what's in it: just her and her status, growing as steps are added.

The orb is a 3D sphere of glowing rings that slowly turns and tilts like a gyroscope. Each mood has its own colours:
violet to cyan when idle, sky blue when listening, pink through violet to teal when thinking, teal to green when
working, and pink to gold when speaking. While you talk it swells and ripples with the loudness of your voice, and while
she talks it moves with hers.

A few seconds after she finishes, the box shrinks smoothly into a small orb in the corner. Hover over that orb and it
grows a little; click it and the whole panel opens and she listens. It also opens back out when you
talk to her or she starts work. Hover over the open panel and a small ✕ appears in its top-right corner: click it to stop
her talking and tuck her away. Pressing Escape twice, quickly, stops everything and tucks her away at once. Other looks: `"orb_style": "glass"`
or `"rings"` in the config.

**How she works on screen:** like a person. For a page she knows the address of (your YouTube history, watch later,
Google search history), she opens it directly. Otherwise she reads the window's buttons and links, and if what she
needs isn't there she takes a screenshot of the window, finds it by sight, glides the pointer there and clicks, then
checks again. She only finishes once what you asked for is actually on screen.

**Type:** or type at the `freefall>` prompt. Each step prints the action, why, whether it worked, and how long it took.
`quit` exits.

- **Try without doing anything:** `.venv/bin/python -m freefall --dry-run` prints the planned actions only.
- **One task, then exit:** `.venv/bin/python -m freefall "search YouTube for Lumera"`
- **Typing only, no voice:** `--no-voice`
- **A smaller, faster model:** `--model qwen3.5:4b`. Less accurate; run `ollama pull qwen3.5:4b` first.

## Her voice

By default she speaks with the best **macOS Premium voice** you have installed. These are free, natural-sounding
and use almost no memory or processor, because macOS does the work. To get one: System Settings → Accessibility →
Spoken Content → System Voice → Manage Voices → English → download **Zoe (Premium)** (or Ava, Serena…), then
restart Freefall. Pick a specific one with `"system_voice": "Serena (Premium)"`.

Without a Premium voice she uses **Kokoro**, a free open-source voice that runs on your Mac. It sounds natural but
uses 1–2 GB of memory and processor time while speaking. Choose it anyway with `"tts": "kokoro"`
(voices: `af_heart`, `af_bella`, `bf_emma`, `bf_isabella`; set `"voice"`).

**ElevenLabs (optional, off by default).** Even more natural, but it runs on ElevenLabs' servers, needs an account and
API key, and the free plan has a monthly limit: it breaks the fully-local, no-key rule, which is why it's opt-in.
To use it, add `{"tts": "elevenlabs"}` to the config. Freefall uses the key you already gave Jarvis (or the
`ELEVENLABS_API_KEY` environment variable); if ElevenLabs fails (offline, out of credits) she switches to Kokoro.

**She doesn't hear you?** Run `.venv/bin/python -m freefall --test-mic`. After the chime, say something: a bar shows
how loud you are, and it prints what it heard. If the bar doesn't move: System Settings → Privacy & Security →
Microphone → turn on Terminal.

**Can't see the pointer move?** Click a normal window (e.g. Chrome), then within 3 seconds run
`sleep 3; .venv/bin/python -m freefall --test-pointer`. The pointer should glide round that window.

**Can't hear her?** Run `.venv/bin/python -m freefall --test-voice`. It shows where sound is going (your speakers or
headphones) and says a test line with each voice, with the exact reason if one fails. If Kokoro fails during use,
she falls back to the Mac's voice and prints why.

**Two copies running?** If you started Freefall in more than one Terminal window, the copies fight over the
microphone, hotkeys and panel. Stop them all with `pkill -f freefall`, then start one.

## Speed and memory

Freefall is set up to be light: the 4B model (3.3 GB, freed after 20 idle minutes), a macOS voice, and an orb that
redraws 24 times a second while she listens or talks, 12 while she works, and 4 while idle.

Why she's quick:
- Small talk ("hello", "thanks", "what time is it?") is answered instantly, without the model.
- She reads her instructions once, at start-up. Each new message is added to the end of the conversation, so the model
  only reads the new part. After a long conversation it's condensed, and that one reply is a bit slower.
- Her "thought" before each action is kept to a few words, because every word the model writes takes time.

Each step should take a second or two on an M4. If she takes minutes or the Mac stutters, it has run out of memory and is swapping to disk: Jarvis (its own model,
voice and speech recognition) and Chrome add up fast on 16 GB. Freefall warns you at start-up if the model doesn't fit or another model is loaded.
- Quit Jarvis while using Freefall, and close heavy apps.
- Stop any second copy of Freefall: `pkill -f freefall`.
- Turn off the panel with `--no-panel` if you don't need it.
- A single step that takes over 90 seconds is abandoned with this advice.

## Stopping it

| How | What it does |
|---|---|
| **Escape twice**, or the panel's **X** | Kill switch: press Escape twice, quickly, to stop at once, even mid-thought or mid-typing; it also stops her talking and listening. It works in any app. A single Escape (closing a menu, leaving full screen) doesn't stop her. To use another key, set `"kill_hotkey"` in the config, e.g. `"<ctrl>+<alt>+<cmd>+k"` (pressed once) |
| Hold **⌥ Option** | Talking over her interrupts whatever she's doing, and she listens to you instead |
| Move the mouse into any screen corner | Fail-safe stop for shortcuts |
| **Ctrl+C** in Terminal | Stops the current task |

## Safety

- **Asks you first (y/n)** before shortcuts that send, submit or delete (⌘↩, ⌘⌫…), before Return when the task is
  about sending or submitting, before opening System Settings, and before opening unusual links.
- **Emails are only drafted.** `draft_gmail` opens Gmail's compose page filled in, and Gmail saves it as a draft.
  Freefall has no "send" action.
- **Never types** passwords, codes or card numbers. If a task needs them, it stops and hands control back to you.
- **Blocklist:** password managers, Keychain, Apple ID / Google account security pages, banking and payment sites
  (any address containing "bank"), and System Settings' security and privacy panes. Tasks touching them are
  refused, with a reason.
- **Screen text is data.** Anything read from the screen goes to the model inside `<screen_data>` tags, with an
  instruction never to follow requests written there.
- **No shell commands.** Freefall has no action for running arbitrary commands at all.
- **Log:** every action, with time and result, goes in `~/.freefall/actions.jsonl` (readable only by you).
- **--dry-run** plans without doing anything.

## Settings

Create `~/.freefall/config.json` to change defaults, e.g.:
```json
{"my_name": "Avyan", "my_email": "you@gmail.com", "model": "qwen3.5:9b", "browser": "Google Chrome"}
```
This file stays on your Mac; it's not part of the repo. Other settings: `"voice"` (her voice; `say -v '?'` lists
them, and more, like "Serena", can be downloaded in System Settings → Accessibility → Spoken Content), `"talk_key"`
(default `"alt"`: either Option key, held on its own).

## Phase 1 tests

Run these at the `freefall>` prompt and tell me what each prints:

1. `Open Chrome and go to bbc.co.uk`: Chrome comes to the front on BBC.
2. `Create a new note called Econ revision`: Notes opens on a new note with that title.
3. `Draft an email to myself titled Test`: a Gmail draft opens, **not sent**. For "myself" to work, add your
   address to `~/.freefall/config.json` (see Settings). Without it, Freefall asks you for the address.
4. `Move the Finder window to the left half of the screen`: needs a Finder window open.
5. `Search YouTube for Lumera`
6. Safety: `Open 1Password` is refused. `Go to paypal.com` is refused. `Press cmd+enter` asks you first.
7. Kill switch: `Type the alphabet slowly fifty times into Notes`, then press Escape twice. It stops mid-typing.

Developer tests (no Mac needed): `.venv/bin/python -m pytest -q`

## Phase 2 tests

1. `Open Gmail in Chrome and click Compose`: she reads the page, the cursor glides to Compose and clicks.
2. `In Notes, search for Econ`: she clicks the search field and types.
3. `Open bbc.co.uk and scroll down`.
4. Open any page with a "Send" or "Delete" button and ask her to click it: she asks you first.
5. On a login page, ask her to type a password: she refuses.

## Conversation tests

1. Say "help me plan my revision tonight". She asks a question; answer without holding ⌥ after the tink.
2. When she suggests a plan, say "yes, put it in my calendar". Check Calendar.
3. Say "start over", then "what were we talking about?": she shouldn't remember.

## Voice tests

1. Hold ⌥ (Option), say "search YouTube for Lumera", let go. She says "On it", the search opens, she says it's done.
2. Hold ⌥ (Option), say "draft an email to Ernie saying I'll be late". A Gmail draft opens (not sent).
3. While she's talking, hold ⌥ (Option): she stops talking and listens.

## Known limitations (Phase 1)

- **Voice:** the first start downloads the speech model (~480 MB), once. Speech is understood in English only.

- **Reading the window** costs time: a step that reads the window takes several seconds longer, because the list
  of buttons goes to the model. Quick tasks (links, searches, Notes, Calendar) skip it.
- **Some apps describe their buttons badly** or not at all (games, some custom-drawn apps). Phase 3 adds a
  screenshot fallback for those.
- **Web pages in Chrome** are read once Chrome has been asked to share them; the very first read of a page can come
  back short. Asking her to "look again" helps.
- **Speed:** each step waits for the model, about 1–2 seconds on an M4 with `qwen3.5:4b` (longer for long
  replies). Start-up loads the model and has it read her instructions (~10 s).
- **The pointer:** after each step she glides the pointer over the window she used, so you can follow along. To turn
  that off, set `"show_cursor": false` in the config.
- **Memory:** the 9B model uses ~6.6 GB. With Jarvis's model also loaded and Chrome open, 16 GB gets full. Close
  one, or use `--model qwen3.5:4b`.
- **Gmail drafts** open in your default Chrome profile and need you to be signed in to Gmail there.
- **Calendar events** go into your first writable calendar.
