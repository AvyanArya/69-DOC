# UI review: ui-craft and unslop (critique first, then fixes)

Ground rules from the brief: keep the V21 look; purple gradients and the
mascots are intentional; no redesign. `DESIGN.md` records the system.

## unslop critique (no changes made in this pass)

| Tell | Where | Verdict |
|---|---|---|
| Purple gradients, aurora glows | Website heroes, page heads, money home | **Keep**: deliberate brand; already kept off working screens (forms, tables) |
| Emoji as icons (about 290) | App tool tiles (`TOOL_EMOJI`), world mascot speech, XP/level stats, badges | **Mostly keep for now**: playful for a teen audience and tied to the mascots. P2: swap the tool-tile emoji for the app's own `Icon` set so tiles render the same on every phone (emoji differ between Apple, Android and Windows) |
| "AI" on rule-based features | Feature lists, app nav, page heads | **Fixed** (honesty, not just style) |
| Fake stats or testimonials | — | None found |
| Sparkles icon | 2 uses | Fine |
| Generic three-card grids | Website sub-pages | **Fixed in V27** (collectible cards, picker, scrubber, envelope, packs, chat, bento) |
| Mascot "AI slop" house | Money home | **Fixed in V27** (isometric, blueprint-to-built, hover hints) |

## ui-craft fixes made in this release

- **No double submits:** the shared `Btn` disables itself (`aria-busy`) while an
  async action runs; sign-in and sign-up forms already did.
- **Right keyboard on phones:** every number input now asks for the decimal
  keypad (`inputMode="decimal"`).
- **Focus only for keyboards:** the deck's yellow box (V27) fixed; DESIGN.md
  makes `:focus-visible` the rule.
- **Every screen size:** `scripts/qa/responsive.js` checks the site, every app
  screen and every portal tab at 13 sizes, from a 320 px phone through split
  screens and iPads to a 2560 px ultrawide (results in COMPARISON.md).

## Recommended next (not done, to avoid unreviewed visual change)

| Item | Why | Priority |
|---|---|---|
| Skeletons for the community feed and portal lists | They load from the API; a skeleton avoids the empty flash | P2 |
| Replace tool-tile emoji with `Icon` | Consistent rendering across devices | P2 |
| One empty-state component | Several screens hand-roll their own | P2 |
| Undo instead of confirm for deleting a goal or subscription | Faster and kinder than "Are you sure?" | P2 |
| Success micro-moment when a goal completes (respecting reduced motion) | habit-design: celebrate real progress, never guilt | P2 |
