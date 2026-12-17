# Website unslop review (critique only, nothing changed yet)

Scope: `landing.html` (home), `build-site.py` sub-pages, `site-fx.css`/`.js`.
Kept on purpose, as brand choices: the purple/aurora palette, gold, Lumi and
the world mascots, the collectible cards. Already clean: no emoji, no em
dashes, no fake stats or testimonials, Terms and Privacy present.

## The house style (what fixes must use)

- **Colour:** deep charcoal-violet background, accent `#9D7CFF`, gold `#EBC77A`,
  per-world colours (Leaf green, Atlas blue, Shield slate, Forge amber).
- **Type:** Instrument Serif headings, Manrope body.
- **Radii:** 16–28 px, plus pills. **Spacing:** a 4 px scale.
- **Tone:** plain, friendly, British English.

## Problems, ranked by impact

| # | Tell | Where | Fix |
|---|---|---|---|
| 1 | **No real product on the home page.** The hero is an abstract video and a slogan; you never see the app until you sign up | `landing.html` hero | Show the real thing under the headline: the money home and health-score card from the demo, labelled "Alex (example)" |
| 2 | **Vague hero and taglines.** "Your Financial Intelligence"; "Not another budgeting tab. A financial operating system that understands the invisible patterns behind your spending" (a "not X, it's Y" line); "Understand the invisible patterns behind your spending" is said twice | hero, features intro, closing band | Say what it does and for whom: e.g. "Track one month. See where your money goes. Get a plan that fits a student budget." |
| 3 | **A gradient word in every heading.** 17 headings split into plain + gradient half ("Three steps, *thirty days*", "Free today. *Built for what is next.*") | all section heads | Keep the gradient on the hero and at most one section per page; plain serif elsewhere |
| 4 | **The same headline formula everywhere.** Two-part "X, Y" headings on every section and sub-page | `sec()` in `build-site.py`, home sections | Vary them: some questions, some plain statements, some numbers |
| 5 | **Glow and aurora on everything.** About 30 coloured glow shadows and an aurora behind every section, so nothing stands out | `site-fx.css`, `landing.html`, `SUB_CSS` | Glow only on the primary button and the one hero object per page; sections sit on the plain background |
| 6 | **A mascot peeking over every section heading**, taking turns: decoration without a job | `sec-peek` in `build-site.py` | Mascots appear where they speak or belong (their own world, Lumi in the FAQ chat), not on every heading |
| 7 | **"AI" still on pricing.** "Advanced AI coach", "priority AI", "tax optimisation" (review F28) | pricing on home and `pricing.html` | "Deeper monthly reports", "Unlimited simulations", "Debt and subscription planners"; drop AI and tax claims |
| 8 | **Twelve equal feature cards** in the deck: everything weighs the same | home features deck | Lead with the three signature tools (money home, Twin card, simulator) large, with real screens; the rest as a compact list |
| 9 | **Inconsistent capitals.** "Start Your 30-Day Review", "Log In", "Sign Up" next to sentence case elsewhere | home header and hero | Sentence case everywhere: "Start your 30-day review", "Log in", "Sign up" |
| 10 | **"Coming soon" repeated** in banners, chips, card footers and links on the worlds pages | worlds and world pages | Say it once per page, clearly, at the top |
| 11 | **Trust section is generic.** "Private by design, educational never advisory" | home trust band | Lead with the concrete facts: "No bank login. Figures encrypted. Delete everything from Settings." |
