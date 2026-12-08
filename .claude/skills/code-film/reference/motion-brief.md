# Motion brief and render pipeline

Read this when making short motion graphics, loops or product animations.

## The fixed brief (paste first; never changes between videos)

- **Quality bar:** Apple-keynote quality, or it isn't done.
- **Format:** 1080×960 (or 1080×1920 for reels), exactly 6 s, last frame matches the first
  so it loops.
- **One rule:** one hero object filling 60–70% of the frame; one satisfying change, then
  reset.
- **Look:** bright and clean; frosted glass, soft shadows, real depth; one or two colours
  from the brand.
- **Type:** heavy weights, at most 5 words, key number ≥ 120 px.
- **Motion:** spring physics on everything; hold the "after" state for 1.2 s; ease-out in,
  ease-in-out for movement, never ease-in.
- **Never:** grey placeholder bars, stock icons, emoji, `transition: all .3s ease`,
  generic purple gradients, fake brand UIs or real-looking revenue presented as real.
- **The scene:** one line (below).

Keep the user's own version as `motion/brief.md` in their project and reuse it unchanged.

## The scene line: object + change + real value

Each video changes only this line. Examples:
- A frosted chart widget: bars spring up, a line traces them, "+200% weekly sign-ups" pops.
- A Monthly/Yearly toggle: the pill springs across, the price rolls like an odometer.
- ~150 glossy spheres swirl and snap into the logo, which catches a glint.
- A pill expands into a live 3-2-1 countdown with a red LIVE dot.
- A big button is pressed, squashes, becomes a progress ring, then a green tick.
- A lock-screen counter rolls each digit from 0, blur on fast digits, then a "+18%" chip.
- A variable-font headline sweeps from hairline to black, letter by letter.
- A wireframe in a phone frame wipes to reveal the finished app.
- A 3D map: pins drop, a glowing route draws, a result label appears.
Label demo numbers as examples; never imitate a real publication's masthead or a real
brand's notification UI.

## Style as a command

Each visual style is one reusable command or skill (`/map-route`, `/globe-arcs`,
`/teardown`, `/money-stack`, `/turntable`, `/paper-collage`, `/kinetic-type`, `/ink-wash`):
the command holds the look; the user gives one concrete line ("Route to the studio,
4.2 km"). To compare styles, keep the subject fixed and vary only the style. Prompt
galleries (e.g. prompt-motion.com) are good starting points: pick a result you like, adapt
its prompt, credit the creator, don't republish their outputs as your templates.

## Render pipeline (the backbone)

1. Build a **headless renderer**: code draws every frame from a timeline (canvas, SVG or
   three.js), driven by one time value `t`.
2. Write frames as PNGs, then stitch:
   `ffmpeg -framerate 30 -i frame_%04d.png -c:v libx264 -pix_fmt yuv420p out.mp4`.
3. Use the strongest model at high effort for building the renderer.
4. Keep a **banned-defaults list** (above) and check the code against it.
5. **Self-review**: scan every frame; flag "dead" stretches where nothing moves; check
   numbers on screen match the prompt; grade each scene out of 10 against the brief;
   re-render anything under 8.
6. Contact sheet for the user before the final render.

## 3D scenes: build in passes

Never ask for the final scene at once. Pass by pass, review after each:
1 model (blockout) → 2 base colour → 3 texture → 4 shading → 5 lighting → 6 atmosphere
(fog) → 7 effects (rain, particles) → 8 post-processing (glow, contrast, grain).
With the Blender MCP, run scripts in a scratch project only.

## Sound pass

Sound is its own pass after picture lock:
1. List every visual event (cuts, impacts, pops, reveals) with its frame number.
2. Place one sound per event on that exact frame, at a level under the voice
   (−18 to −12 dB below narration); whooshes start slightly before the motion.
3. Sources: synthesise in code (Web Audio oscillators + noise: no licence questions), or a
   library such as Openverse. **Keep each sound's licence and attribution; avoid NC
   (non-commercial) sounds in anything monetised.**

## Editing the user's own clips

Before applying effects, write a **timecoded storyboard**: shot, start–end time, framing,
on-screen text, emphasis word, music/SFX cue. Then apply each effect as its own command to
the clip (depth text behind the speaker, stat card + punch-in, word match-cut, dot-matrix
text, toggle list, dolly zoom, paper tear, chart grow). Cut-outs need clean subject
separation.

## Narration with a cloned voice

A few seconds of audio can clone a voice. **Only clone the user's own voice** (ElevenLabs
is connected here; F5-TTS is an open-source option), never anyone else's without written
consent; label synthetic narration in published videos. Worth telling users: agree a
family safe-word for "emergency" calls, since cloned-voice scams exist.
