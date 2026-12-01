# The Lemonade Stand: "In this town… HUSS HUSS HUSS"

Roblox-style vertical short (1080×1920, 30 fps), built headless with Blender's Python module (`bpy` 5.3) and Cycles on CPU, with a Pillow + ffmpeg overlay pass for captions and impacts.

**This is a rough design video:** low sample counts, rendered at 40% size and upscaled. The voice is a **placeholder** (local Piper TTS) and the beat is an **original synthesized trap bed**, not the trending sound.

## Run it

```bash
python3 -m venv .venv && .venv/bin/pip install bpy==5.3.0 pillow numpy piper-tts faster-whisper librosa soundfile
```

| Step | Command | Output |
|---|---|---|
| Characters | `.venv/bin/python scripts/build_character.py` | `assets/characters.blend` |
| Places | `.venv/bin/python scripts/build_place_{waterpark,garage,kitchen,stand}.py` | `assets/places/*.blend`, `previews/E_*.png` |
| Audio + timing | `.venv/bin/python scripts/make_audio.py` | `audio/{vo,hits,beat,mix}.wav`, `timing.json` |
| Contact sheet | `.venv/bin/python scripts/shots.py all --still && .venv/bin/python scripts/contact_sheet.py` | `previews/I_contact_sheet.png` |
| Render shots | `python scripts/render_all.py` (any OS; uses your GPU automatically) or `scripts/render_all.sh`; env `PCT`, `SAMPLES`, `GPU=0` | `renders/shots/<id>/#####.png` |
| Preview / final | `.venv/bin/python scripts/composite.py --preview` / `... composite.py` | `renders/preview.mp4` / `renders/final.mp4` |

The renderer skips frames that already exist. Delete a shot's folder to re-render it.

## Swapping audio
- **Your own voiceover:** keeping word timings automatic for a real recording needs a small change to `make_audio.py` (it currently generates the voice line by line). Or edit `timing.json` by hand: every caption, hit, camera shake, impact and pose hit reads from it.
- **Your own beat / the trending sound:** delete `audio/beat.wav` and `audio/beat.wav.generated`, put your file at `audio/beat.wav`, then re-run `make_audio.py` and `composite.py`.
- **Moving hits by hand:** set `"overrides": {"hits": [3.53, 3.87, ...]}` (seconds) in `timing.json`, then re-run `make_audio.py`.

## Layout
`config.py` holds the shared settings. `scripts/character.py` has one rig and one body for everyone, with per-person colors stored as object properties. `scripts/moves.py` is the move library. `scripts/shots.py` has the shot table and one builder per shot. `scripts/composite.py` does captions, impacts and encoding.
