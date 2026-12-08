# Lumera design system

How Lumera looks and behaves, written down so every new screen matches. It
describes what is already in the code (the V21 look), not a new direction.
The member app lives in `Lumera.html`, the website in `landing.html` plus
`build-site.py`/`site-fx.css`, the portal in `admin-portal.html`.

## Brand

- Name **Lumera**. Tagline **ALL FINANCIAL INTELLIGENCE. ONE PLACE.**
- Voice: a calm, friendly older student. Plain English, short sentences, no
  jargon without a one-line explanation, never guilt about money.
- Lumera explains and benchmarks. It never gives regulated financial advice,
  and nothing calls the rule-based assistant, twin or recommendations "AI"
  until a model is actually connected.
- Mascots: Lumi (the hub), Sprout (Leaf), Nova (Atlas), Sentinel (Shield),
  Blaze (Forge). They are part of the brand, not decoration to strip out.

## Colour

Two surfaces share one palette.

| Token | Value | Use |
|---|---|---|
| ivory / canvas / cream / card | `#F6F2EB` / `#F3EEE5` / `#FCFAF6` / `#FFFDFA` | App backgrounds and cards (light) |
| charcoal / ink | `#272320` / `#16130F` | Body text and headings in the app |
| muted / faint | `#7C7264` / `#9C9387` | Secondary text (muted passes 4.5:1 on card; faint only for large or decorative text) |
| gold / goldd / golddd | `#BFA06A` / `#9E7E45` / `#7E632F` | Brand accent, primary buttons on dark, progress |
| sage / clay / berry / sky | status colours | Good / warning / alert / info states, never colour alone |
| website background | `hsl(248 21% 6%)` | Deep charcoal with a breath of violet |
| accent (aurora) | `#9D7CFF`, sweep `#EBC77A → #C6A8FF → #8E7BFF` | Website headings, focus rings, page heroes |

Rules: text contrast at least 4.5:1 (3:1 for large text and controls).
Purple and gradients are intentional brand elements on the website and page
heroes; inside working screens (forms, tables, figures) keep to ivory and
charcoal so numbers stay readable.

## Type

- Display: **Instrument Serif** (headings, big numbers, card names).
- Body and UI: **Manrope** (400/600/700/800).
- Both are self-hosted (`assets/fonts`): no request to Google Fonts.
- Money figures use tabular numbers (`tabular-nums`) and the member's chosen
  currency via `fmt.money`; never hand-format amounts.

## Shape, space and depth

- Radii: 12 px (inputs, small cards), 16–24 px (cards), 28–30 px (hero cards),
  full (pills, chips, avatars).
- Spacing follows Tailwind's 4 px scale; sections breathe at 64–96 px on the website.
- Glass (`--lg-glass`, blur 28 px) on the website only; app cards are solid.
- One shadow family per surface; no stacked glows on working screens.

## Components

- **Buttons** (`Btn`, `.btn-primary`, `.btn-gold`, `.btn-ghost`): 44 px tall on
  touch, press feedback (`translateY(1px) scale(.99)`), and an async action
  disables the button (`aria-busy`) until it finishes, so a double tap cannot
  submit twice.
- **Inputs**: visible label, `inputmode="decimal"` on money fields, the error
  under the field in words, never only red.
- **Cards**: one idea each; title, figure, one line of context, one action.
- **Empty states**: say what will appear here and the one action that fills it.
- **Collectible cards** (`.cc` in `site-fx.css`): the website's signature piece
  for worlds and the team; flip on press, tilt only with a fine pointer.

## Motion

Rules distilled from the animation and UX-law posts in the Instagram learnings
(userinterface.wiki, *Laws of UX*, Disney's principles), applied to Lumera.

**Timing and easing**
- UI motion stays under **300 ms**; respond to any input within **400 ms**
  (Doherty threshold). Popups and menus 200–240 ms, page and tab changes
  220–260 ms, content rise-ins on scroll up to 450 ms.
- **Ease-out** (`cubic-bezier(.22,1,.36,1)`) for anything entering or leaving;
  ease-in-out for things moving across the screen; never plain ease-in.
- Entrances start at `opacity:0` plus `scale(.95–.99)` or 6–10 px of travel,
  **never from `scale(0)`**.

**Transitions in place**
- App: every route change eases the main area in (`main.page-in`, 260 ms).
- Website: page-to-page uses the browser's View Transitions cross-fade
  (`@view-transition`), and the single-file build fades routes in.
- Admin portal: each tab eases in (220 ms).
- Popups grow from the control that opened them (`transform-origin` at the
  trigger) where the layout allows.

**Feedback**
- Buttons press to `scale(.97)`; async buttons go busy (disabled,
  `aria-busy`) and can't be submitted twice; errors say what happened and offer
  a retry, never an endless spinner.
- Disabled buttons should say why they're disabled (helper text or tooltip).
- Once a tooltip is open, the next one shows instantly.

**What not to animate**
- Things used all day (dock buttons, list rows, typing), keyboard-driven moves,
  key presses. The more often something is used, the less it moves.
- Nothing loops for attention inside working screens; ambient motion (aurora,
  mascot float) lives on heroes only.

**Hover and touch**
- Hover effects only in `@media (hover:hover)`; on touch screens hover lifts are
  switched off so nothing sticks after a tap.
- Move a child on hover, not the hovered element (prevents flicker).
- No grey tap flash (`-webkit-tap-highlight-color: transparent`) and no
  double-tap zoom delay (`touch-action: manipulation`) on controls.
- Hit areas at least **44 px**, using padding or a `::before` around small icons.

**Reduced motion**
- Under `prefers-reduced-motion: reduce` every animation and transition drops to
  near zero (global rule in the app, explicit rules on the website and portal).

## Forms and mobile

- Inputs are at least **16 px** on phones (iPhone zooms on smaller fields).
- Money fields: `inputMode="decimal"`; email fields `type="email"`;
  verification codes `autocomplete="one-time-code"`; chat `enterkeyhint="send"`.
- Wrap fields in a `<form onSubmit>` so Enter submits; validate on blur and on
  submit, then live only after a field has shown an error.
- Sheets and popups use `overscroll-behavior: contain`; anchors get
  `scroll-margin-top` equal to the sticky header.
- Full-height sections use `100dvh`, not `100vh`.
- Every image has an aspect ratio or width/height, so nothing jumps on load.

## Visual details

- Nested corners: **inner radius = outer radius − padding**.
- Borders in alpha colours (`rgb(0 0 0 / .12)`) rather than solid hex.
- Icon stroke matches the weight of the text beside it.
- Dark surfaces show depth with lighter layers, not heavier shadows.
- Money uses tabular numbers; counters may roll, but don't swap abruptly.
- Kept on purpose despite generic "unslop" lists: Lumera's purple gradients,
  aurora glows, mascots and emoji in the worlds are brand choices. Keep them on
  heroes and playful moments; working screens stay calm (ivory, charcoal, one
  accent at a time, at most two calls to action).

## Layout and sizes

Every page must work, with no sideways scrolling, at: 320, 390 and 430 px
phones; 500 and 720 px split-screen windows; 768/820 px tablets portrait;
1024 px tablet landscape; 1280×600 short laptops; 1366, 1440, 1920 and 2560 px.
`node scripts/qa/responsive.js` checks all of them.

## Accessibility

Keyboard reachable everything, visible focus (`:focus-visible` only, so mouse
clicks don't draw boxes), labels on every control, `alt=""` on decorative art,
live regions for results that change, and axe-core clean in `npm run e2e`.
