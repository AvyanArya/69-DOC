# Components, motion laws and platform vocabulary

Read this when choosing a component library, designing buttons and feedback, polishing
motion, or building for iOS.

## Component libraries (start crafted, then make it yours)

Decide how the product should **feel** first, then pick **one** library, then map it onto
the project's own tokens (colours, radius, type, spacing) so it doesn't become a prettier
default. Read any code you copy; check the licence (many have paid "Pro" tiers) and bundle
size; don't mix several libraries in one product.

| Need | Look at |
| --- | --- |
| General animated React components | motion-primitives.com, animate-ui.com (animates shadcn), vengeanceui.com, originkit.dev, easyui.site, Forge UI (shadcn blocks on Motion/GSAP) |
| Micro-interactions | bencho.dev, paceui.com |
| Transitions | transitions.dev |
| Dashboards and marketing pages | boardui.com |
| UI for AI agents and chat | affectui.com |
| React Native and web | beui.dev, uilora.com |
| Community elements | uiverse.io |
| Shader/WebGPU backgrounds | shaders.com, shaders.paper.design, canvasui.dev |
| Mockups | ls.graphics, contentcore.xyz |
| Empty and error states (inspiration) | dotmira.com |
| Icons that animate on hover | Kubai Icons; fonts with variable axes: Allo |

## Buttons and feedback (no AI-feel)

- Every action shows a visible state change: idle → loading (spinner) → success (check) or
  error (shake + message).
- Payments, deletes and other high-stakes actions: **hold-to-confirm** (fill while held)
  or **slide-to-confirm**.
- A disabled button **says why** it's disabled (tooltip or helper text).
- Copy actions confirm in place ("Copied").
- Checklist of components AI often skips: skeleton, toast, float label, swipe-to-delete,
  drag-to-sort, stepper, progress ring, star rating, range slider, grid↔list switch,
  search expand, menu→close morph, avatar stack, typing indicator, empty state.
- Don't animate what people use constantly (see frequency of use below).

## More motion rules

- **Doherty threshold:** respond to input within 400 ms; UI animations under 300 ms (a
  180 ms select feels faster than a 400 ms one).
- **Frequency of use:** the more often something is used, the less it animates. Never
  animate key presses or keyboard-driven movement (arrow keys).
- **Hover a parent, move a child:** moving the hovered element itself causes flicker.
  Hover styles inside `@media (hover: hover) and (pointer: fine)`.
- **Never ease-in** for UI. Try custom curves over keywords, e.g.
  `cubic-bezier(0.645, 0.045, 0.355, 1)` for movement.
- **Icon crossfade:** ~2–4 px `filter: blur()` during the swap.
- **Swap in place:** the old element leaves as the new one arrives in the same spot
  (Motion `AnimatePresence mode="popLayout"`).
- **Travel along arcs;** at the peak, scale to ~1.05–1.3 and grow the shadow (mid-air).
- **Numbers roll** like an odometer instead of swapping.
- **Shaky animation:** `will-change: transform` (sparingly) keeps it on the GPU.
- **Classic principles:** squash and stretch, anticipation, follow-through, secondary
  action, staging (one focus at a time), exaggeration for feedback, **peak-end rule**
  (polish the best moment and the ending).
- **UX laws:** Fitts (bigger, closer targets), Hick (more choices = slower decisions),
  Miller (~7 items: chunk), Von Restorff (the odd one out is remembered), Postel (accept
  messy input, return clean output), Jakob (work like apps people already use).
- Sources worth citing: Laws of UX (Jon Yablonski), *The Illusion of Life* (Disney),
  userinterface.wiki, Emil Kowalski's writing on animation.

## Platform vocabulary (name the pattern, get the native feel)

Name the exact pattern in the request instead of describing it:
- **iOS:** Dynamic Island, Live Activity, HUD, Action sheet, swipe actions, haptic
  feedback (light/medium/success), jiggle mode, SF Symbol effects, shake to undo, sheet
  detents.
- **Android:** bottom sheet, snackbar, FAB, predictive back, Material You colour.
- Expo / React Native: Live Activities and Dynamic Island need native modules. Use a
  vetted open-source module: check the owner, licence and last update, let the agent
  inspect it in a scratch folder first, and test on a real device.

## Landing-page heroes from three layers

Pick three layers that tell the brand's story: **background** (grainy gradient, clouds,
background text) + **depth** (3D parallax, prism, caustics) + **hero object** (product,
brush stroke, iceberg: "nine tenths unseen"). Heavy WebGL: static fallback, honour
reduced motion, check Lighthouse. A scroll-scrubbed hero video needs one continuous move,
constant speed, locked lighting, and empty space for the copy.

## Building DESIGN.md from a reference board

1. Collect 10–30 references the user actually likes (Pinterest, Mobbin, Details, Figma).
2. Group them into 2–3 directions; the user picks one.
3. Write `DESIGN.md`: colours, type, spacing scale, radius, components, motion, a "never"
   list, and **a note on each reference saying what's liked about it**.
4. Attach it to every design request. Use references for direction; never copy a
   product's layout or assets one to one.
