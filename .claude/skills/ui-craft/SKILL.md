---
name: ui-craft
description: Rules for every UI here: typography, colour, layout, motion, textures, states, mobile, accessibility, reference sites. Use when writing or changing interface code, picking colours, or polishing a design.
---

# UI craft

Apply these by default. They are small, mechanical, and each fixes a defect people notice
without being able to name it. Do not stop when a component *works*: iterate until it looks
designed, then until it feels alive, then until it feels polished.

**Also read `reference/components-motion-vocab.md`** when choosing a component library,
designing buttons and feedback states, polishing motion (UX laws, timing), building for
iOS/Android (name the native pattern), designing a hero, or building `DESIGN.md` from a
reference board.

## References, not adjectives

"Make it modern and professional" gets a guess. Name a reference for the specific area and
say which principle to take from it, then adapt it to this product's brand. Borrow
principles (pacing, structure, hierarchy, behaviour), never their logos, copy, imagery,
code or a look-alike of their site.

| Area | Study | What to take |
| --- | --- | --- |
| Scroll animation | apple.com | One idea per screen, motion tied to scroll, product as hero |
| Onboarding | duolingo.com | Value before sign-up, one question per step, progress and encouragement |
| App UI | linear.app | Dense but calm, keyboard-first, subtle borders, fast feedback |
| Typography | pentagram.com | Type as the design: scale contrast, grid, restraint |
| Minimalism | muji.com | Lots of whitespace, quiet palette, products speak |
| Search and filters | airbnb.com | Structured search, visible filters, results update live, map + list |
| Art direction | aesop.com | Consistent photography, muted tones, editorial layout |
| Dashboards / docs | notion.com | Clean blocks, sensible empty states, progressive disclosure |
| Landing pages | stripe.com | Clear hero, sections that build an argument, real product visuals |
| Micro-interactions | framer.com | Hover, press and reveal details that feel alive |

**Galleries by thing you're designing** (search them by name; study several examples,
then adapt the pattern):

| Designing | Gallery |
| --- | --- |
| Landing pages | Land-book |
| Hero sections | Superhero (hero section gallery) |
| Pricing pages | Pricing Pages |
| Testimonials and social proof | Social Proof Examples |
| Marketing emails | Really Good Emails |
| Slide decks, reports, brand guidelines | Deck Gallery |
| Social media posts (by style and colour) | Posts.design |
| Ads (Instagram, Facebook, LinkedIn), with why each works | Adfolio |
| Website menus and mega-menus | Navbar Gallery |
| Link preview (Open Graph) images | OG Image Gallery |
| Mobile app screens and flows | Mobbin, ScreensDesign |
| Real UI details in shipped products | Spotted in Prod |
| Award-winning sites | Awwwards |
| One-page sites | One Page Love |
| Moodboards and visual inspiration | Cosmos |
| Curated web design | Construct Design, Taste, Recent |

Ask the user for their own references first; these are defaults.

**Keep a `DESIGN.md` in the project** and read it before any UI work: the user's design
preferences, the brand (colours, type, tone), patterns to avoid (purple gradients, emoji
icons, glassmorphism everywhere… see `unslop`), and patterns to keep. Update it whenever
the user corrects a design choice, so the correction sticks.

**For a new app or redesign, don't design first. Three steps:**
1. **Study**: the user shares screenshots or screen recordings of apps they love and says
   why. Write down why each works (layout, type, colour, motion, tone), as principles in
   `design/principles.md`. No designing yet.
   Include 2–3 apps the target users already use (**Jakob's Law**: people expect your
   app to work like the ones they know), e.g. a social app studies how Instagram handles
   feeds, profiles and posting; borrow the conventions, not the look.
2. **Design five key screens** from those principles (e.g. onboarding, home, a core task,
   an empty state, settings), as real UI, consistent with each other.
   **Wireframes first**: greyscale boxes and real copy until the flow and layout are
   approved; fonts and colour come after. For a key screen, generate **several (up to 10)
   deliberately different variations** (different layouts, not different colours), then
   combine the best parts.
3. **Review and iterate**: get specific critique ("the cards feel heavy", "the CTA gets
   lost"), fix it, repeat until approved. Only then build the rest of the app, keeping to the
   principles and the approved screens.

## Principles (Apple-style clean and minimal)

- **Clarity**: every element has one purpose; text is legible at every size; icons are
  precise and unambiguous.
- **Deference**: the UI frames the content, not the other way round. Chrome is quiet,
  translucent or neutral; the content carries the colour.
- **Depth**: layers, motion and translucency show where things come from and how they
  relate (sheets slide over, back goes back).
- **Hierarchy**: one primary action per screen; size, weight and position tell you what
  matters before you read.
- **Consistency**: same control, same look and behaviour everywhere; follow platform
  conventions people already know.
- **Direct manipulation and feedback**: things respond the instant they're touched (see
  Motion).
- **Generous whitespace** and alignment to a grid; fewer, larger elements beat many small
  ones.
- **System fonts** (`font-family: system-ui, -apple-system, …`) unless the brand needs
  otherwise; a small type scale (4–6 sizes).
- **Comfortable targets** (≥ 44 px), and every control reachable by keyboard with a
  visible focus ring.
- **Accessibility is part of the design**: contrast ≥ 4.5:1 for text, Dynamic-Type-like
  scaling (`rem`), labels on every control, reduced-motion support.

## Typography

- **Tabs and toggles that go bold when selected**: reserve the bold width so selection never
  shifts the row. Make the tab `display: inline-grid`, and stack a hidden bold copy in the
  same cell:
  `.tab::after { content: attr(data-text); font-weight: 700; visibility: hidden; grid-area: 1 / 1 }`
  with the label also in `grid-area: 1 / 1`.
- **Labels and buttons**: `text-box-trim: trim-both; text-box-edge: cap alphabetic;` so the
  text is optically centred (fonts reserve descender space below the baseline).
- **Links**: `text-underline-offset: 0.2em` so underlines clear g, j, p, q, y.
- **Superscripts**: `sup { line-height: 0; position: relative; vertical-align: baseline; top: -0.5em }`
  so they don't push lines apart.
- **Headlines**: `font-size: clamp(2rem, 1rem + 5vw, 4rem)` (tune the numbers) instead of
  jumping sizes at breakpoints.
- **Acronyms and labels in caps**: `font-variant-caps: all-small-caps` reads quieter than
  `text-transform: uppercase`; when uppercase stays, add `letter-spacing: 0.04em–0.08em`.
- **Quotes and apostrophes in UI copy**: curly (“ ” ‘ ’), never straight.
- **Numbers that update** (counters, telemetry, clocks, tables):
  `font-variant-numeric: tabular-nums` so digits are equal width and nothing jitters.
- **File names**: truncate in the middle so the extension stays visible. In a flex row:
  `.name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; min-width: 0 }`
  and `.ext { flex-shrink: 0 }`.
- **Narrow columns**: `hyphens: auto` (requires `lang="en"` on `<html>`) to avoid rivers of
  space.
- **Card titles**: cap at two lines so cards stay equal height:
  `display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 2; overflow: hidden`.

- **Line length**: 45–75 characters for body text (`max-width: 65ch`).
- **Widows and orphans** (a lone last word on a line, or a lone line stranded at the top of
  a column/page): `text-wrap: pretty` on paragraphs, `text-wrap: balance` on headings;
  `orphans: 2; widows: 2` for print and columns.
- **Kerning and tracking**: keep `font-kerning: normal`; tighten large headlines slightly
  (`letter-spacing: -0.01em` to `-0.02em`), loosen small caps and uppercase labels.
- **x-height**: fonts with different x-heights look different sizes at the same
  `font-size`; when mixing fonts or falling back, match with `font-size-adjust`.
- **Optical centre**: geometric centre looks low; nudge icons in circles and play triangles,
  and text in pills, by a pixel or two (play icons right, text up) until it *looks* centred.

## Layout and components

- **Spacing on an 8 px grid** (4 px for tight UI): 8, 16, 24, 32, 48, 64. Uneven values like
  21/20 px look accidental; use tokens, not one-off numbers.
- **Button padding**: horizontal ≈ 2× vertical (e.g. `12px 24px`), never equal on all sides.
- **Text on images**: add a gradient scrim behind the text
  (`linear-gradient(to top, rgb(0 0 0 / 0.6), transparent 60%)`) so it stays readable on any
  photo.
- **Typographic contrast**: headings and body must differ clearly in size *and* weight or
  colour (e.g. bold 24 px dark vs regular 16 px muted). Similar-looking text has no
  hierarchy.
- **Form labels go above the input**, not to its left or right: faster to scan, works on
  narrow screens, room for long labels. Never use the placeholder as the only label.
- **Shape fields to the data**: show the expected format (`dd/mm/yyyy`, `(+__) ___ ___`)
  with an input mask or a hint; a 4–6 digit code gets separate digit boxes (one real input
  with `autocomplete="one-time-code"` behind them); field width hints at length (postcode
  short, address long).
- **Long option lists let people type to search and scroll** (a searchable combobox),
  not a 200-item dropdown to scroll through.
- **Carousels show a hint of the next item** (let the last card peek ~15–20% past the
  edge) so people know they can swipe or scroll; add the edge-fade mask from Motion.
- **Nav bar icons in one style** (all outlined, or all filled), one stroke width; mark
  the active tab by switching it to filled and/or the accent colour, not by mixing styles.

## Shape, borders, depth

- **Nested rounded corners**: inner radius = outer radius − padding (never equal radii).
- **Borders**: alpha colours, e.g. `rgb(0 0 0 / 0.12)` or `rgb(255 255 255 / 0.12)`, not
  solid hex, so they blend with whatever is behind them.
- **Icons**: match the icon's stroke width to the weight of the adjacent text.
- **Tinted neutrals**: give greys a hint of the brand hue (OKLCH chroma ~0.005–0.02 at the
  brand's hue) so they look chosen, not default.
- **Dark mode**: show depth with progressively lighter surfaces; shadows barely read on dark.
  A raised card = lighter surface + a thin white hairline border
  (`1px solid rgb(255 255 255 / 0.08)`) + a brighter top edge
  (`box-shadow: inset 0 1px 0 rgb(255 255 255 / 0.12)`).
- **Fewer containers**: no box inside a box inside a box. Let the main content (map, photo,
  canvas) run edge to edge and float the controls on top of it.
- **Real glass refracts**: frosted blur alone looks flat. Bend what's behind it, more at the
  edges (SVG `feDisplacementMap` in a `backdrop-filter`, or a WebGL shader), plus a
  bright rim. Use on one hero control, not everywhere.
- **Product shots on white**: `mix-blend-mode: multiply` makes the white disappear on a
  light, tinted surface. Check labels and text on top still read (multiply can hide them) and
  that contrast meets WCAG AA after alpha borders and blend modes.

## Color

- **Build palettes in OKLCH**, not HSL: equal L looks equally light; HSL lies.
- **Gradients**: interpolate in OKLCH, `linear-gradient(90deg in oklch, blue, orange)`, so
  the middle doesn't go grey and muddy.
- **One accent, used sparingly** (Von Restorff effect): one colour that marks the one thing
  the eye should land on. Everything else is neutral.
- **Give the accent a job, don't just add it.** Start from two base colours, then place the
  accent only on what should be seen first: the primary button, the hero subject, the
  key word or headline. If it's decoration, remove it. Examples: sky blue + cloud white →
  scarlet red on the hero's shoes and the CTA; midnight ink + azure blue → vermilion orange
  on the CTA and artwork highlights; mandarin orange + forest green → crest yellow on the
  headline and "Shop now".
- **Pick the accent from across the colour wheel**:
  - Warm page (sand, cream, terracotta, bone) → cool accent (cobalt, teal, indigo).
  - Cool page (glacier blue, navy, slate) → warm accent (lemon, orange, vermilion, gold).
  - Muted or washed-out palette → one saturated complementary pop (e.g. orchid on cream/ink).
  The complement of the dominant hue is the default accent.
- **Starting palettes by industry** (base colours, then the one accent; hex values are
  starting points, tune them in OKLCH and check contrast):

  | Industry | Base | Accent |
  | --- | --- | --- |
  | Tech | midnight navy `#0B1B3A`, ice blue `#D6E8F5`, electric blue `#2F6BFF` | chartreuse `#C6F432` |
  | Café / food | toffee brown `#7A4A2A`, oat milk `#EFE6D8`, strawberry pink `#F2A1B0` | olive `#6B7A3A` |
  | Law / finance | deep teal `#0F4C4C`, slate blue `#4A5A78`, stone `#D8D3C8` | burnt orange `#C4581E` |
  | Skincare / beauty | terracotta `#C66B4E`, nude `#E8CDB9`, cream `#FAF4EA` | gold `#C9A24A` |

  If the product already has brand colours, use those instead.
- **No pure black or pure white**: use a tinted near-black (e.g. `#0B0B14`) and an
  off-white (e.g. `#FAF9F6`); pure `#000`/`#FFF` is harsh and makes contrast vibrate.
- **Adjust saturation per mode**: colours look washed out on white, so push saturation up a
  little in light mode; on dark backgrounds lower it so colours don't glow.
- **Colour carries meaning**: destructive actions (Delete, Remove) are red, the safe
  choice is neutral; success green, warning amber. Never rely on colour alone: pair it
  with a label or icon.

## Backgrounds and textures

A texture gives a page character that flat colour and purple gradients can't. Rules: one
texture per page, behind content, low contrast where text sits on it (check 4.5:1), as a
small tiling image or CSS/SVG/shader (not a heavy video), static or very slow, and still
under `prefers-reduced-motion`.

| Texture | How to make it |
| --- | --- |
| Grainy gradient | Gradient `in oklch` + SVG `feTurbulence` noise overlay at 5–15% opacity, `mix-blend-mode: overlay` |
| Stippled gradient / halftone | Dots whose size or density follows the gradient: `radial-gradient` dot pattern masked by a linear gradient, or a shader |
| Square-dot grid / blueprint grid | `background-image: radial-gradient(...)` dots or `linear-gradient` lines at 16–32 px; blueprint = white lines on deep blue |
| Contour lines | SVG of topographic lines (marching squares over noise), thin strokes in a tinted neutral |
| Paper / felt / speckled graphite | A small seamless noise or fibre texture image, multiply-blended; speckles = sparse dark noise |
| Fluted / reeded glass | Vertical repeating `linear-gradient` strips over a blurred image, or a refraction shader |
| Thermal gradient | Multi-stop heat palette (deep blue → magenta → orange → yellow) on blurred blobs |
| Water ripples / lens distortion | WebGL displacement shader on the image (or SVG `feDisplacementMap`); keep it subtle |
| Single-hue landscape / clouds and sky | One hue at several lightness steps, layered silhouettes or a soft photo, duotoned |
| Blurred photo | Real photo, `filter: blur(40px) saturate(1.2)`, scaled up to hide edges |
| Iridescent shapes | Conic gradient `in oklch` with hue shift + soft blur, or a thin-film shader |
| Impressionist painting / textured image | A painterly image (public domain or licensed) with a grain overlay |
| Pixel mosaic / ASCII | Downsample an image to a grid; render as squares or as characters by brightness (`.:-=+*#%@`) in a monospace font |
| Grass / natural texture | Photographic texture, desaturated or tinted to the palette |

## Motion and interaction

From building a polished picker/dial; the principles generalize:

- **Fitts's law**: make targets big. A drag control can use its whole width as the target.
- **Visual hierarchy**: the value being chosen is the largest thing on screen.
- **Object constancy**: values slide or morph instead of swapping, so the eye can follow.
- **Animate only the delta**: if one digit changes, only that digit moves.
- **Snapping**: continuous input settles on a valid value.
- **Inertia**: a flick carries momentum and decelerates to a stop.
- **Natural mapping**: direction of gesture matches direction of change (up = more).
- **Motion blur** on fast transitions; blur the outgoing icon in icon swaps
  (`filter: blur(4px)` while it fades).
- **Feedback**: hover/focus glow signals interactivity before touch; pair visual with subtle
  sound or haptics where appropriate.
- **Skeuomorphic affordance** when it removes the need for instructions (a dial looks and
  moves like a dial).
- **Carousels / horizontal scrollers**: fade the edges with
  `mask: linear-gradient(90deg, transparent, black 15% 85%, transparent)`.

### Motion tools

CSS transitions and the Web Animations API first (no dependency). Reach for these when a
site needs richer, scroll-driven motion:
- **GSAP** (+ ScrollTrigger): timelines, scroll-linked and pinned sections, text splits.
  Free, including its plugins. Use `gsap.matchMedia()` to turn effects off under
  `prefers-reduced-motion`.
- **Lenis**: smooth, inertial scrolling that pairs with ScrollTrigger. Keep native scroll
  behaviour working (keyboard, find-in-page, anchor links); disable it for reduced motion
  and on touch devices if it feels laggy.
- **React Bits** or **21st.dev**: copy-paste animated components (text effects, backgrounds,
  buttons) for React projects. Restyle them to the brand; one or two per page, not ten.
- Check the project's stack first: no React components in a vanilla-TS app; don't add GSAP
  where a CSS transition does the job.

### Signature effects (award-site moments)

One per site, on the hero or one key section, never blocking content. Each needs a
static fallback for `prefers-reduced-motion`, touch devices and low-end phones, and
must keep the main content readable and keyboard-usable.

| Effect | How |
| --- | --- |
| Cursor reveal | A WebGL fluid/ink simulation follows the cursor and masks in a second image underneath |
| 3D page fly-through | The page tilts back into 3D on scroll (CSS `perspective` + scroll-driven `rotateX`/`translateZ`, or a three.js scene with DOM overlays) |
| Physics objects | Shapes with their own physics (Matter.js/Rapier) that the cursor knocks around; colour changes on click |
| Particle disintegration | A 3D model made of ~100k+ particles (GPU points/instancing) that scatter near the cursor and re-form |
| Genie scroll | Cards pinch and stretch like the macOS Genie effect while scrolling (vertex shader or SVG/CSS skew driven by scroll velocity), then snap back |
| 3D product flip | Scroll rotates a 3D product (glTF in three.js + ScrollTrigger) and swaps its label mid-turn |
| Hyperspace tunnel | Media tiles on the walls of a tunnel that stretch to "warp speed" as you scroll |
| Click/path reveal | The page starts hidden under a mask that grows from a thin line to full screen (`clip-path` animation) |
| Cylinder carousel | Cards bent around a tilted 3D cylinder (`rotateY` + `translateZ` per card, or curved planes in three.js) |
| Generative build-in | The site assembles itself on scroll (elements fly in from a swarm, staggered by distance) |

Budget: keep the effect's JavaScript lazy-loaded after first paint, cap device pixel ratio
at 2, pause when off-screen, and check Lighthouse still passes.

### Timing and easing

- **Entrances**: ease-out (`cubic-bezier(0.16, 1, 0.3, 1)` or similar). **Movement of
  something already on screen**: ease-in-out.
- **Dropdowns, menus, popovers**: 150–250 ms. **Exits ~20% shorter** than the entrance.
- **No spring bounce** for everyday UI transitions; save overshoot for playful moments.
- **Direct manipulation is never tweened**: while a finger or pointer holds an element, it
  tracks the pointer 1:1. Animate only after release.
- **Crossfade states**: bring the new state in while the old one leaves, never a blank gap.

### Origin and shape

- **Popovers start at `scale(0.95)`**, not 0, combined with a fade.
- **Grow from the trigger, shrink back to the trigger**: set `transform-origin` to the
  trigger's side (Radix exposes `--radix-popover-content-transform-origin`). Don't fade into
  the centre of the screen.
- **Objects travel in arcs**, not straight lines, when moving across the screen.
- **Reveals and colour changes use a mask** (`clip-path` or `mask-image` animation) rather
  than fading opacity.
- **Spatial continuity**: a change spreads out from what caused it. A theme switch reveals
  as a circle growing from the tapped control (View Transitions +
  `clip-path: circle(0 at x y)` → `circle(150% at x y)`), so people see cause and effect.
- **Choreography**: stagger many small changes by distance from the origin (delay =
  distance × ~1 ms per px, capped), like lights switching on outward from your finger,
  instead of all at once.
- **Map gesture range to the effect**: the further you drag, the more it changes (drag
  distance → sun height, volume, zoom), continuously, so the control teaches itself.
- **Shared elements**: give the same element the same identity across views
  (`view-transition-name`, or Motion's `layoutId`) so it morphs from one place to the other.

### Micro-interactions

- **Buttons press to `scale(0.97)`** on `:active`.
- **Toggle knobs stretch ~12%** along the direction of travel while moving, then settle.
- **Stagger list rows by ~30 ms**; stagger the details of a card as it settles rather than
  popping them in together.
- **Confirm success with a single pulse** (brief scale or ring), not a lingering effect.
- **Icon swaps**: crossfade with scale (0.8 ↔ 1) and blur.
- **Drag past a boundary rubber-bands**: resistance grows with distance, then springs back.

### Implementation details

- **Entrances start at `scale: 0.97; opacity: 0`**, never `scale(0)`.
- **Press**: `button:active { scale: 0.97 }` with `transition: scale 150ms ease-out`.
- **Wrong password / invalid input**: turn it red *and* shake it:
  `@keyframes shake { 0%,100% { translate: 0 } 17% { translate: -10px } 33% { translate: 10px } 50% { translate: -6px } 67% { translate: 6px } 83% { translate: -3px } }`
  over 360 ms.
- **Steppers and wizards**: slide the next step in from the direction of travel (forward
  from the right, back from the left), not a crossfade.
- **Accordions**: `:root { interpolate-size: allow-keywords }` so `height: auto` animates
  (fallback: animate `grid-template-rows: 0fr → 1fr`).
- **Animate `transform`/`translate`/`scale`/`opacity` only**, never `top`/`left`/`width`,
  which repaint every frame.
- **Theme switches**: add `.theme-switching * { transition: none !important }` to the root
  for one frame while swapping themes, so every colour transition doesn't fire at once.
- **Tooltips**: delay only the first (~400–600 ms); while one is open or just closed,
  show the next instantly.
- **Release after a flick or drag**: hand off to a spring that keeps the release velocity,
  e.g. Motion's `animate(y, 0, { type: "spring", duration: 0.5, bounce: 0, velocity })`,
  not a fixed-duration transition.
- **Past the end of a carousel or scroll**: resistance that grows with distance
  (e.g. `offset * 0.35` easing toward a max), then spring back on release.

- Always honour `@media (prefers-reduced-motion: reduce)`.

## States and behaviour

- **No layout shift**: reserve space for images (`width`/`height` or `aspect-ratio`),
  ads, embeds, fonts (`font-display` with metric-matched fallbacks) and late content.
- **Skeleton screens** while loading: grey shapes matching the real layout, so content
  slots in without jumping. A spinner only for short, unknown waits on small areas.
- **Empty states**: every list, table and dashboard designs its "nothing here yet" view: what
  goes here, why it's empty, and one action to fill it.
- **Optimistic updates**: show the result of likes, toggles, renames and reorders immediately,
  sync in the background, and roll back with a clear message if it fails.
- **Interruptible animations**: a new input mid-animation retargets from the current
  position and velocity; never make the user wait for an animation to finish.
- **Progressive disclosure**: show the essentials; tuck advanced options behind "More",
  an expander or a second step.
- **Affordance**: things that can be clicked, dragged or typed into look like it (cursor,
  hover, borders, handles); things that can't, don't.
- **Comboboxes and custom selects**: follow the WAI-ARIA combobox pattern (keyboard arrows,
  Enter, Esc, `aria-expanded`, `aria-activedescendant`), or use a native `<select>` /
  `<datalist>`.
- **Undo instead of "Are you sure?"**: do the action, show a toast with Undo for ~5 s;
  keep confirm dialogs for truly irreversible actions.
- **Command menu** (⌘K / Ctrl+K) for apps with many actions: fuzzy search over pages and
  commands. Show **shortcut hints** next to menu items and in tooltips.
- **Stale-while-revalidate**: show cached data instantly, refresh in the background,
  update in place (SWR / TanStack Query, or `Cache-Control: stale-while-revalidate`).
- **Prerender likely next pages**: Speculation Rules (`<script type="speculationrules">`)
  or prefetch on hover/visible, so navigation feels instant.
- **Image placeholders**: a tiny blurred preview (BlurHash/ThumbHash or a 16 px LQIP) with
  fixed dimensions, cross-faded to the real image on load.
- **Bottom sheets swipe to dismiss**: drag down past a threshold or flick fast enough to
  close; follow the finger, spring back otherwise. Support Android predictive back (the
  sheet previews closing as the back gesture starts).
- **Hit slop**: small icons get a larger invisible tap area (pad with a pseudo-element or
  padding plus negative margin) so the target is ≥ 44 px without looking bigger.
- **Continuous corners** (squircles) on app icons, cards and buttons where supported
  (`corner-shape: squircle`, falling back to `border-radius`).
- **Menus with submenus forgive diagonal mouse moves** (the "Amazon safe triangle"): keep
  the submenu open while the pointer moves toward it, instead of closing on the first
  hover of a neighbouring item.
- **No double submits**: disable the button and show progress while submitting; send an
  idempotency key so a retry can't create a second order or payment. Change the label
  while it runs ("Saving…").
- **No theme flash on refresh**: set the saved theme with a small blocking `<script>` in
  `<head>` (before CSS paints) that adds the class/`data-theme`; respect
  `prefers-color-scheme` when nothing is saved.
- **Enter submits forms**: inputs live inside a real `<form>` with an `onSubmit` handler
  and a `type="submit"` button.
- **Anchor links clear sticky headers**: `[id] { scroll-margin-top: <header height + 8px> }`.
- **Validate on blur or submit, not on every keystroke**; once a field has shown an
  error, re-check it live as they type so the error clears the moment it's fixed.
  Focus the first invalid field on submit.
- **Failed requests show what happened and a Retry button**, never an endless spinner or
  a blank screen; keep what the user typed.
- **Toasts pause** while hovered or focused and while the tab is hidden
  (`visibilitychange`); errors stay until dismissed.

## Mobile feel (make a site feel native on a phone)

- `100dvh` (or `svh`/`lvh`), never `100vh`: Safari's toolbar breaks `vh`.
- `<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">`
  and pad edges with `env(safe-area-inset-*)`.
- Touch targets ≥ 44×44 px; nothing important hidden behind `:hover`. Wrap hover styles in
  `@media (hover: hover)`.
- Form inputs `font-size: 16px` or larger so iOS doesn't zoom on focus.
- `touch-action: manipulation` on controls (kills double-tap delay);
  `-webkit-tap-highlight-color: transparent` plus a real `:active` state.
- `overscroll-behavior: contain` on scroll panes and sheets so the page doesn't rubber-band
  behind them.
- Prefer bottom sheets and thumb-reachable controls over top-corner buttons.
- `user-select: none` on controls (not on content).
- **The right keyboard for every field**: `type="email"` (lowercase start, @ key),
  `type="tel"`, `type="url"`; `inputmode="numeric"` for codes and amounts that aren't
  "numbers" (shows the number pad without spinner arrows); `inputmode="decimal"` for money.
- **One-time codes autofill** from texts: `autocomplete="one-time-code"` on the code input.
  Also set `autocomplete` on name, email, address and password fields
  (`new-password` / `current-password`).
- **Return key label**: `enterkeyhint="send"` in chat inputs (`search`, `next`, `done`
  elsewhere).
- **Carousels snap to cards**: `scroll-snap-type: x mandatory` on the track,
  `scroll-snap-align: start` on each card, so a swipe never stops between two.

## Before handing a UI back

1. **Look at it, don't assume**: with Playwright (pre-installed here), screenshot each
   changed page at 390 px (phone) and 1440 px (desktop), light and dark, and read the
   images. Compare against the references or approved screens; fix what differs.
   **When there's an approved design to match** (the user's mockup, Figma export, or an
   approved screen from the study/design step), close the loop: screenshot at the same
   size, diff pixel by pixel (`pixelmatch`, `odiff` or ImageMagick `compare -metric AE`),
   save the diff image, score the mismatch, fix the biggest differences, repeat until
   under an agreed threshold (e.g. < 2% of pixels) or 5 rounds. Only for the user's own
   designs, never to clone someone else's site.
2. Resize from 320 px to wide desktop; nothing overflows horizontally.
3. Toggle dark/light; borders and depth still read.
4. Click every tab/toggle and run the main flow in the browser; no layout shift, no
   console errors.
5. Run the `unslop` checklist for generic AI tells.
6. If the Chrome DevTools MCP is connected, use it to read console errors and failed
   network requests and run a Lighthouse audit; fix what it finds.
7. Use current, widely supported web platform features (check Baseline status on MDN or
   web.dev) instead of outdated patterns and old polyfills. Scan existing code for
   swaps like these, and drop the library when the platform does the job:

   | Old way | Built in now |
   | --- | --- |
   | Modal libraries, custom focus traps | `<dialog>` + `showModal()` |
   | Tooltip/dropdown positioning libraries | `popover` attribute, CSS anchor positioning |
   | JS for parent/sibling styling | `:has()` |
   | Media queries for component layout | Container queries |
   | Sass just for nesting | Native CSS nesting |
   | Page-transition libraries | View Transitions API |
   | Accordion JS | `<details>`/`<summary>`, `interpolate-size` |
   | moment.js, number formatting libs | `Intl.DateTimeFormat`, `Intl.NumberFormat`, `Intl.RelativeTimeFormat` |
   | axios for simple requests | `fetch` + `AbortController` |
   | lodash `cloneDeep` | `structuredClone` |
   | Scroll/visibility listeners | `IntersectionObserver`, scroll-driven animations |
   | Lazy-loading scripts | `loading="lazy"` on images and iframes |

   If the Modern Web Guidance skills are installed, use them for the scan.

If the user designs in Figma and the Figma connector is available, pull the frames and
design tokens (colours, type, spacing) from it instead of guessing, and build to them.
