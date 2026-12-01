# PLAN — "The Lemonade Stand" (In This Town… Huss Huss)

Vertical 1080×1920 · 30 fps · target ~30–33 s · Blender (headless, Python) → Pillow/ffmpeg composite.

Script is ~109 words. At punchy narration pace (~3.6 words/s) plus the huss beats and the line-8 silence, that lands at **~32 s**. Exact shot lengths come from `timing.json` in Phase H; the durations below are estimates.

---

## 1. Characters

All characters share **one base body + one rig** (`assets/characters.blend`). Only textures, colours, hair/hat and props change.

| ID | Character | Look (one line) |
|---|---|---|
| `HERO` | Kid CEO | Mid-brown skin, short dark side-parted hair block, crisp white short-sleeve business shirt with pocket + stitching, **yellow tie with lemon print**, navy shorts, white socks, black shoes, blue lanyard with a **"CEO"** badge. Carries a brown briefcase (prop). |
| `GRANDMA` | Grandma | Same body with shorter legs and a slight stoop pose; pale skin, **grey bun** on top of the head, round **glasses** (thin black frames on the face texture + a small 3D rim), lilac knitted **cardigan** (cable-knit texture) over a floral dress, slippers. |
| `MANNEQUIN` | Mannequin | Same body, **blank matte white**, no face texture (smooth head), on a small round stand. Slight satin sheen so the rim light reads. |
| `CROWD_A` | Swim kid | Bright swim trunks (orange/teal), bare torso texture with tan line, **inflatable ring** around the waist. |
| `CROWD_B` | Swimsuit kid | One-piece swimsuit (pink polka dot / sky-blue stripe), pony-tail hair block, **sunglasses**. |
| `CROWD_C` | Dad type | Hawaiian shirt (two palettes), cargo shorts, bucket hat, towel over shoulder. |
| `CROWD_D` | Teen | Tank top + board shorts, cap backwards, flip-flops, holding a pool noodle. |
| `CROWD_E` | Little kid | Scaled 0.8, armbands (water wings), sun hat, duck ring. |
| `CROWD_*_SUN` | Sunburnt variants | Same variants with a **red-tinted skin + white sunglasses mask** texture swap — used in line 9 ("sunburnt and tired"). |

Crowd variety comes from a seeded randomiser: 6 skin tones × 2–3 colourways per outfit × hair/hat swaps → ~30 distinct people from 5 outfits. Everyone is linked from the same base, so they all live in the same world.

**Faces** (`assets/faces/*.png`, one set shared by everyone, skin tone comes from the material behind it): `happy`, `serious`, `surprised`, `shout` (huss), `smug`, `blink`, plus two story extras: `awe` (line 3, mouth "o", big eyes) and `tired` (line 9, droopy lids). Grandma gets the same faces with glasses drawn on.

---

## 2. Places

Each place is its own file in `assets/places/`. Every place has 3 depth layers + at least 2 always-moving details.

### P1 — Water Park Street (`waterpark_street.blend`) — lines 1, 2, 3, 4a, 9a
- **Close:** palm-frond edge and a bright beach-umbrella rim crossing frame corners; a lamp post.
- **Middle:** pavement (sun-bleached concrete tiles), the arched **"SPLASH CITY"** entrance gate with turnstiles, ticket booth, crowd lane.
- **Far:** tall twisting water slides (yellow/blue/red tubes), a slide tower, palm trees, blue sky with puffy clouds; a corner of the **lazy river** visible over the fence (used for 4a).
- **Always moving:** triangle bunting flapping over the gate, water spraying from a slide mouth (particle droplets), clouds drifting, gate flags fluttering, lazy-river rings bobbing.
- **Set dressing per shot:** giant smiling sun + thermometer (2b), big tear-off calendar "WEDNESDAY" on a stand (2c), slide-shaped cloud (3), "CLOSED" sign + gate shutting (9a).

### P2 — Garage HQ (`garage_hq.blend`) — lines 4b, 4c, 5, 6
- **Close:** lemon crates and a stack of cardboard boxes in the foreground corner; a hanging work light cable.
- **Middle:** plywood desk with juicer, a **whiteboard with a rising chart** ("LEMON EMPIRE Q1→Q4", arrow going up), the mannequin stand, a wall clock whose hands are set per shot (4:00 / 5:00).
- **Far:** half-open roll-up garage door (pre-dawn blue outside, street lamp glow), pegboard with tools, a "CEO" door sign, string lights.
- **Always moving:** **desk fan spinning**, string bulbs gently pulsing, dust motes in the work-light cone, a fly circling.
- Textures: oil-stained concrete floor, plywood grain, painted brick back wall.

### P3 — Grandma's Kitchen (`grandma_kitchen.blend`) — line 7
- **Close:** fruit bowl and a teapot out of focus at the table edge.
- **Middle:** round wooden table with checked tablecloth, **one sugar bag** centred, two chairs.
- **Far:** cream cabinets, **tiled backsplash** (visible tiles — not blown out), window with lace curtain and morning light, cuckoo clock, fridge with magnets.
- **Always moving:** **kettle steam**, curtain swaying, cuckoo clock pendulum, a cat tail flicking on the windowsill.

### P4 — Lemonade Stand Street (`stand_street.blend`) — lines 8, 9b, 10, 11
- **Close:** picket-fence posts and a hedge edge; a striped awning corner.
- **Middle:** the **lemonade stand** (wooden booth, yellow-white striped awning, hand-painted "LEMONADE 50¢" sign, pitcher + cups), asphalt road with kerb.
- **Far:** suburban houses, trees, the water-park slides on the horizon (ties the town together), sky.
- **Always moving:** awning fringe flapping, tumbleweed (line 8), heat shimmer / dust drifting, clouds; confetti (line 10); sunset sky gradient + sun lowering (line 11).
- Lighting variants: **noon** (hot, high sun), **late afternoon** (golden, crowd scene), **sunset** (orange/pink, line 11).

---

## 3. Shot list

Framing: W = wide, M = medium, C = close. Hit = synced huss hit (hands land + shake + impact marks + yellow word pop).

| Shot | Line | Place | Framing | In frame | Action | Face (hero unless noted) | On-screen words | Hit |
|---|---|---|---|---|---|---|---|---|
| 01a | 1 | P1 | W, low, slow push-in | Hero, ~25 crowd | Crowd in swimwear and rings streams toward the gate (left→right, staggered walk cycles). Hero walks the **other way** with briefcase, centre frame. | serious | IN THIS TOWN… / EVERYBODY / IS AT THE / WATER PARK… | – |
| 01b | 1 | P1 | M → C | Hero, crowd blurred behind | Hero stops, turns to camera, deadpan. Two snaps: briefcase slams into chest, then fist pump. | serious → shout ×2 | EXCEPT ME. / **HUSS** / **HUSS** | ✅✅ |
| 02a | 2 | P1 | M | ~8 crowd | Crowd cheers, arms up, jumping. | crowd: happy | THEY'LL GO… / FOR ANYTHING. | – |
| 02b | 2 | P1 + giant sun | M, slight tilt | ~8 crowd, sun, thermometer | Same crowd cheering under a huge grinning sun; thermometer bursts to red. | crowd: happy | A HEATWAVE. | – |
| 02c | 2 | P1 + calendar | M | ~8 crowd, calendar | Crowd cheering just as hard at a calendar that says **WEDNESDAY**. | crowd: happy | A WEDNESDAY. | – |
| 03 | 3 | P1 | W, low angle looking up | ~12 crowd from behind/side, sky | Whole crowd frozen pointing up at a **slide-shaped cloud**; slow push toward the cloud. | crowd: awe | ONCE BECAUSE / A CLOUD / LOOKED LIKE / A SLIDE. | – |
| 04a | 4 | P1 (lazy river corner) | M | ~5 crowd in rings | Crowd floating lazily in rings, bobbing. | crowd: happy (eyes closed variant via blink hold) | WHILE THEY'RE / ON THE LAZY RIVER, | – |
| 04b | 4 | P2 | W | Hero | Hero at desk under work light, whiteboard chart behind, lemons everywhere; points at chart. | smug | I AM IN HERE / BUILDING MY / LEMONADE EMPIRE. | – |
| 04c | 4 | P2 | C, desk level | Hero | Two hand slams on the desk, lemons jump. | shout ×2 | **HUSS** / **HUSS** | ✅✅ |
| 05 | 5 | P2 | M | Hero | Squeezing lemons at blurring speed (squeeze loop + motion blur), juice droplets flying; wall clock 4:00 visible. Squeeze lands on hit. | serious → shout | 4 A.M. / 300 LEMONS. / **HUSS** | ✅ |
| 06 | 6 | P2 | M two-shot, profile | Hero, mannequin | Firm handshake on the mannequin, intense eye contact, pump; clock 5:00. Grip lands on hit. | serious → shout | 5 A.M. / HANDSHAKE / PRACTICE. / **HUSS** | ✅ |
| 07a | 7 | P3 | M two-shot across table | Hero, grandma | Both sit, sugar bag between them, both serious. Hero slides a paper across. | serious / grandma serious | 6 A.M. / SUGAR DEAL / WITH GRANDMA. | – |
| 07b | 7 | P3 | C on grandma | Grandma | Grandma narrows eyes, pushes glasses up, slides paper back. | grandma smug | SHE DRIVES / A HARD BARGAIN. | – |
| 07c | 7 | P3 | C on hero | Hero (grandma OTS) | Hero slams the table, accepts. | shout | **HUSS** | ✅ |
| 08a | 8 | P4 noon | M | Hero, stand | Hero proudly behind the stand, cuts a ribbon. | happy | NOON. / GRAND OPENING. | – |
| 08b | 8 | P4 noon | W, static-ish slow drift | Hero (small), stand, tumbleweed | Empty street, tumbleweed rolls past. **Silence held ~1 s, no hit.** | serious (blinks once) | NOT ONE / CUSTOMER. | ❌ (deliberate) |
| 09a | 9 | P1 | M | Gate, "CLOSED" sign | Gate rolls shut, CLOSED sign flips. | – | THEN THE WATER PARK / CLOSES… | – |
| 09b | 9 | P4 late afternoon | W, high angle | Hero + stand, ~40 crowd (sunburnt variants) + far instanced crowd | Huge tired crowd trudging past; on one beat **every head snaps toward the stand** at once (staggered by 0–2 frames). | crowd: tired → surprised | AND 400 / THIRSTY PEOPLE / WALK PAST / MY STAND. | – |
| 10 | 10 | P4 late afternoon | M | Hero, cash blocks, crowd drinking | Hero behind a mountain of green cash blocks, crowd sipping, confetti burst; two celebrate poses on the hits. | smug → shout ×2 | SOLD OUT / IN 11 MINUTES. / **HUSS** / **HUSS** | ✅✅ |
| 11 | 11 | P4 sunset | M → C slow push, profile→¾ | Hero | Hero staring at the sunset, determined; final huss: fist clench + head turn to camera, then hold ~1 s. | serious → shout → serious (hold) | TOMORROW / I'M OPENING / A TOWEL STAND. / **HUSS** | ✅ (final + hold) |

**21 shots, 11 huss hits** (line 8 has none on purpose).

---

## 4. Asset files and which shots load them

| File | Contents | Built by | Loaded by |
|---|---|---|---|
| `config.py` | resolution, fps, colours, light rig values, caption style, paths | – | every script |
| `assets/characters.blend` | base body + rig (`RIG_BASE`), `HERO`, `GRANDMA`, `MANNEQUIN`, `CROWD_A…E` (+ sunburnt material variants), props (briefcase, lanyard, ring, sunglasses, hats, pool noodle) | `build_character.py`, `build_extras.py` | all shots |
| `assets/textures/*.png` | outfit templates (Pillow), surface textures (tiles, wood, brick, asphalt, fabric) | `make_textures.py` | characters + places |
| `assets/faces/*.png` | face set (happy, serious, surprised, shout, smug, blink, awe, tired) | `make_faces.py` | characters.blend |
| `assets/moves.blend` | Actions: `walk`, `idle_bounce`, `cheer`, `point_up`, `slam_hands`, `squeeze`, `handshake`, `head_turn`, `celebrate`, `shrug`, `float_bob`, `trudge`, `fist_pump` | `build_moves.py` | all shots |
| `assets/places/waterpark_street.blend` | P1 + set dressing collections (sun, calendar, slide cloud, closed sign, lazy river) | `build_place_waterpark.py` | 01a, 01b, 02a–c, 03, 04a, 09a |
| `assets/places/garage_hq.blend` | P2 | `build_place_garage.py` | 04b, 04c, 05, 06 |
| `assets/places/grandma_kitchen.blend` | P3 | `build_place_kitchen.py` | 07a–c |
| `assets/places/stand_street.blend` | P4 + noon / afternoon / sunset light variants | `build_place_stand.py` | 08a, 08b, 09b, 10, 11 |
| `scripts/shots.py` | the shot table (above) as data | – | `build_shot.py` |
| `scripts/build_shot.py` | links place + characters + moves, applies shot table, keys hits/shake/faces/blinks from `timing.json` | – | per shot: `blender -b -P build_shot.py -- 05` |
| `timing.json` | lines, word times, hit times (s + frame), manual overrides | `analyse_audio.py` | build_shot, composite |
| `scripts/composite.py` | captions + impact starbursts (Pillow) + audio mix → ffmpeg | – | preview + final |

Huss hit = one entry in `timing.json` → drives (1) hero pose key, (2) camera shake (5 frames, decaying), (3) starburst overlay (3–4 frames), (4) yellow word pop (0 → 120% → 100% over 4 frames). One source, so they can't drift apart.

---

## 5. Environment check (done before writing this plan) — needs your call

| Item | Status |
|---|---|
| **Blender** | ❌ **Not installed** in this container. Options: install the official **`bpy` 5.3 Python module** from PyPI (Blender-as-a-library, works headless, matches this Python 3.13), or download the Linux Blender 5.x build from download.blender.org (reachable). Either is a scripted, reproducible install. |
| GPU | ❌ None (4 CPU cores, 15 GB RAM). EEVEE needs a GPU context; without one it may not start or will be software-rendered and slow. **Fallback: Cycles on CPU** at low samples + OpenImageDenoise, which looks the same "warm toy commercial" way but is slower. Rough estimate for ~960 final frames at 1080×1920: several hours. Mitigations: render previews at 540×960; render backgrounds once per shot where the camera is near-static. |
| ffmpeg | ✅ installed |
| Voiceover / beat | ❌ no `audio/vo.wav` or `audio/beat.wav` yet |
| Local TTS | ❌ no `say`/`espeak`/`piper`; can pip-install `piper-tts` (robotic-ish placeholder). **ElevenLabs is connected** to this session — it would give a much better placeholder VO (and could generate the huss hit SFX). Using it sends the script text to ElevenLabs. |
| Fonts | will download Luckiest Guy / Lilita One from Google Fonts into `fonts/` |

Project lives in `lemonade-stand/` inside this repo.
