# Handoff: Lumera launch candidate for independent review

You are being given **Lumera**, a personal-finance and financial-education
platform, to evaluate as a fresh reviewer. This file tells you what it is, what
has been done so far, how to run and test it, the founder's standing rules,
and what we want back from you. The full source is in this package.

Read this whole file before opening the code.

---

## 1. What Lumera is

- **Product:** "ALL FINANCIAL INTELLIGENCE. ONE PLACE." A platform that makes
  money understandable for teenagers, university students and young adults
  (16–25), mainly in the UAE and UK.
- **What a member does:** tracks one month of spending, enters income and
  spending, and gets a health score benchmarked against realistic ranges, the
  biggest "leak", and a 30-day plan. Around that: budget, goals, emergency
  fund, subscriptions, net worth, a wealth simulator, a "Financial Twin"
  profile, a rule-based assistant ("Lumi"), community, career/university
  guides, markets education, badges and streaks.
- **Four "worlds"**, all marked *Coming soon*, each with a mascot: **Leaf**
  (learning, Sprout), **Atlas** (markets, Nova), **Shield** (protection,
  Sentinel), **Forge** (careers and income, Blaze). Lumera itself is the hub
  (mascot Lumi).
- **Important truths:**
  - There is **no AI model**. The assistant, Financial Twin and
    recommendations are rule-based code. Copy must not call them "AI"; we
    already removed those labels.
  - **No payments.** Pro and Premium are "Coming soon" with a waitlist.
  - **Educational, not regulated financial advice.**
  - The demo person is **"Alex (example)"**, health score **71**. Everything
    in the demo is labelled as example data.

## 2. Architecture (short; full detail in `docs/launch/TECHNICAL.md`)

- **Server:** Node 22 with **no runtime dependencies**. It uses only
  `node:http`, `node:sqlite`, `node:crypto` and `node:zlib`.
  - **Database:** SQLite, with forward-only migrations in `server/db.js`.
  - **Passwords:** async scrypt, with concurrency capped below the size of
    the thread pool.
  - **Sessions:** HttpOnly / SameSite=Lax / Secure cookies, with only the
    sha256 of the token stored.
  - **Encryption:** each member's figures are stored AES-256-GCM encrypted.
  - **Request protection:** CSRF via a custom header plus an Origin check;
    rate limits held in memory; strict security headers and CSP.
- **Front end:** React 18 + Tailwind, **compiled at build time** by Python
  scripts (Babel standalone) into static files in `public/`.
  - `Lumera.html` is the app source (~12,600 lines, one file).
  - `landing.html` plus `build-site.py`, `site-fx.css` and `site-fx.js` make
    the website.
  - `admin-portal.html` is the staff portal (served only to signed-in admins).
- **Single-file build:** `offline/lumera-offline.html` is the whole site and app in one
  offline file. It is the "Lumera-V29" deliverable and the GitHub Pages demo,
  runs on demo data in the browser, and has no server.
- **Hosting plan:** Render, from `render.yaml`. Staging and production are
  separate services, each with its own disk and keys. GitHub Pages only hosts
  the offline demo.
- **Single instance by design.** The load test shows headroom for thousands of
  members; the next step would be Postgres plus Redis.

Main files:
```
Lumera.html            app source (React, compiled at build)
landing.html           website home + shared styles
build-site.py          website sub-pages (worlds, features, how it works, pricing, about, team, legal)
site-fx.css / .js      website interactive pieces (collectible cards, orbit, picker, scrubber, ...)
build-onefile.py       the single offline file (offline/lumera-offline.html)
admin-portal.html      staff portal (server-only; preview mode on example data)
legal-content.py       privacy, terms, cookies, refunds text (do not rewrite; see rules)
server/                API, auth, security, db, mailer, totp, backups
server/test/           node:test suites
security/pentest.js    60-attack adversarial run against a throwaway server
e2e/smoke.js           48 browser checks (Playwright + axe-core)
scripts/               make-admin, backup, decrypt-backup, qa/ (admin, 2FA, verify flow, load, responsive)
docs/launch/           audit, checklist, technical docs, tools, UI review, comparison
DESIGN.md              design system and motion rules
.claude/skills/        the team's Claude skills (ship-secure, ship-legal, ui-craft, ...)
builds/                Lumera-V29.html (offline site + app) and Lumera-Admin-Portal-V29.html (portal on example data)
```

## 3. How to run and test

```bash
npm ci
npm run build                 # Python 3 + Node 22; rebuilds public/ and offline/lumera-offline.html
npm start                     # http://127.0.0.1:8787  (dev: generated encryption key in data/)
# make yourself admin after signing up:
node scripts/make-admin.js you@example.com

npm test                                                   # 43 API/security/regression tests
CHROMIUM_PATH=/path/to/chrome npm run e2e                  # 48 browser checks
CHROMIUM_PATH=/path/to/chrome node security/pentest.js     # 60 attacks (writes docs/launch/pentest-results.md)
CHROMIUM_PATH=/path/to/chrome node scripts/qa/admin-check.js
CHROMIUM_PATH=/path/to/chrome node scripts/qa/admin-2fa-check.js
CHROMIUM_PATH=/path/to/chrome node scripts/qa/verify-flow-check.js
node scripts/qa/load-test.js 1000 50
CHROMIUM_PATH=/path/to/chrome node scripts/qa/responsive.js   # 13 screen sizes
```
Every check starts its **own throwaway server on a temporary database** with
made-up accounts. None touches production or a real third party; email is
stubbed.

**Last results, all actually run on this code:**

| Check | Result |
|---|---|
| `npm test` | 43/43 |
| `npm run e2e` | 48/48 |
| `security/pentest.js` | 60 attacks: 58 blocked, 0 open, 1 partial, 1 info |
| Admin portal tab check | 12/12 tabs |
| Admin two-step flow | 6/6 |
| Email-confirmation flow | 6/6 |
| Load test, 1,000 members, 50 at once | 0 errors |
| Responsive sweep (site, app and portal at 13 sizes) | 1,040 checks, 0 problems |
| `npm audit` | 0 vulnerabilities |

Pentest notes:
- The partial is sign-up enumeration, which only remains while email is off.
- The info item is that the portal HTML is public; all of its data is checked
  on the server.

This is an internal review, **not** an independent penetration test.

## 4. History: what has been done (newest last)

**Design and front end (V21 → V29)**
- **V21** is the visual direction the founder likes: vivid purple and aurora
  gradients, gold accents, lively and colourful, Instrument Serif + Manrope
  type, and mascots.
- **V22** was a calm redesign. It was **rejected**; do not propose a muted
  redesign.
- **V23–V25:**
  - Slightly dimmed dashboard hero; translucent boxes; centred short rows.
  - Brighter, more unique app pages (jars, shield, journey, shelf, twin card,
    quest board, net-worth scale).
  - A seamless background video loop.
- **V26:** the admin portal became server-only and is no longer shipped in
  the public site.
- **V27:**
  - The money home was redrawn as an isometric house that builds from
    blueprint to built as tools are used, with hover hints that use real
    numbers.
  - The website sub-pages were rebuilt as interactive pieces: collectible flip
    cards for worlds and the team, a world orbit, a "what's bugging you"
    feature picker, a savings slider, a 30-day month scrubber, a results
    envelope, sealed plan packs, an FAQ as a chat with Lumi, a before/after
    slider, a bento wall and a persona switch.
  - Fixes: the deck focus box, pricing text centring, community avatars.
- **V28 (launch-candidate pass):**
  - Honest copy: "AI" labels removed, and the privacy page header corrected
    (figures *are* stored, encrypted, on the server).
  - Removed a wrong "Coming soon" banner from Features, How it works and
    Pricing.
  - Fixed layouts across 13 screen sizes.
  - Added a motion system from the founder's research notes: transitions under
    300 ms with ease-out, press scale 0.97, no hover lifts on touch, 16 px
    inputs on phones, reduced motion respected. App routes, portal tabs and
    website pages (View Transitions) now ease in.
  - Async buttons can't double-submit.
- **V29:** an age check at sign-up, email confirmation, admin two-step
  sign-in, automatic backups and CI (details below).

**Security and backend (launch-candidate branch)**
- **F-01 (High), admin takeover:** any address in `ADMIN_EMAILS` became admin
  when someone signed up with it. Fixed: admin is granted only with
  `scripts/make-admin.js` on the server, or by an existing admin.
  `ADMIN_EMAILS` is ignored.
- **Other fixes:**
  - Deleting an account now also removes that person's feedback and contact
    details.
  - Oversized requests get a clean 413.
  - Password hashing is async and capped.
  - A double-tap sign-up no longer gives a 500.
  - Admin portal escaping is fixed.
  - Slowloris connections are cut off at about 19 s.
  - Under load, the home page median went from 318 ms to 16 ms.
- **Added:**
  - Age check from month and year of birth (`MIN_AGE`, default 16; the date is
    never stored).
  - Email confirmation with single-use links. Sign-up gives the same answer for
    new and existing addresses. It is active once Resend is configured.
  - TOTP two-step sign-in for admins, required in production (RFC 6238; secret
    encrypted; codes rate limited and single use).
  - Daily automatic backups and "Back up now" in the portal.
  - Encrypted off-site backups to Backblaze B2.
  - GitHub Actions CI: build check, tests, e2e, Docker build, pentest, flow
    checks, npm audit.
- **Docs:** `docs/launch/` holds the security audit, pentest results, launch
  checklist (P0–P3), technical docs, tool inventory, UI review and
  before/after comparison. Design rules are in `DESIGN.md`.

## 5. Current status and what is still open

**Verdict so far:** ready for an invited preview on staging, **not** a public
launch. The blockers are mostly not code:
- Legal entity and jurisdiction: mainland UAE PDPL vs DIFC vs ADGM, plus UK GDPR
  and the Children's Code if UK users are served.
- Lawyer review of the policies.
- The minimum age to confirm (16 for now).
- The hero video licence: it streams from a CloudFront address that isn't
  Lumera's.
- Render hosting and the production encryption key.
- Resend and Backblaze accounts.
- A community moderator.
- Uptime and error monitoring.
- An independent penetration test.

Known code-side gaps and ideas, the P2 items:
- The CSP still allows `'unsafe-inline'`, because the build inlines scripts.
- Skeleton loaders for API-loaded lists.
- The tool tiles use emoji icons.
- Undo instead of confirm prompts.
- Parental consent, only needed if the age goes below the local age of digital
  consent.

## 6. Founder's standing rules (please respect)

1. **Keep the V21 look:** purple and aurora gradients, gold, mascots, playful
   and lively. Do not recommend a muted or "calm" redesign or removing the
   mascots. Purple gradients are a brand choice even though generic "unslop"
   lists flag them; keep working screens (forms, figures) calm and readable.
2. **Do not rewrite** the privacy, terms, cookies or refund text
   (`legal-content.py`). Suggest changes for a lawyer instead.
3. **Do not invent legal details.** The placeholders `[LEGAL ENTITY NAME]`,
   `[REGISTERED ADDRESS]`, `[COMPANY NUMBER]`, `[CONTACT EMAIL]` and the
   `FILL(...)` values stay until the founder fills them.
4. **No "AI" claims** for rule-based features, and never present content as
   regulated financial advice. Younger users mean privacy and safeguarding
   come first.
5. **Respect `prefers-reduced-motion`.** UI motion stays under 300 ms with
   ease-out (see `DESIGN.md`).
6. **No secrets in the front end, and never expose the admin portal
   publicly.** There are no keys in this package; keep it that way.
7. The demo is **"Alex (example)", score 71**, always labelled as example data.
8. **Never claim a test passed, or a link works, unless you actually ran or
   opened it.** Say plainly what you could not run.
9. British English in the product copy.

## 7. What we want from you

Evaluate this as a new reviewer, as if deciding whether it is ready for launch.
Please return:

1. **Your overall verdict** (ready / ready for preview / not ready) and the
   three to five things that matter most.
2. **Bugs and security issues** you find in the code. For each, give: the
   file and line, severity, how to reproduce, the impact, and a suggested fix.
   Pay particular attention to:
   - `server/routes/auth.js` (sign-up, verification, two-step sign-in)
   - `server/totp.js`
   - `server/backups.js`
   - `server/app.js` (CSRF, sessions, static files)
   - admin authorisation
   - anything a member could use to reach another member's data.
3. **Things our tests could miss.** Gaps in `server/test/`,
   `security/pentest.js` and `e2e/smoke.js`, and tests you would add.
4. **Product and UX critique** within the rules above: confusing flows, weak
   empty or error states, mobile problems, accessibility issues, and anything
   that feels unfinished or untrustworthy for a teen finance product.
5. **Privacy and compliance questions** for the lawyer (UAE/UK, under-18s,
   financial-promotion rules for the markets and investing content). Phrase
   them as questions, not legal conclusions.
6. **What you would build next**, ranked, with a rough size (S/M/L) for each.

Please mark each point **verified** (you ran or read it and confirmed it) or
**suspected** (it needs checking). If you change code, describe each change
and why, and keep the existing tests passing.

## 8. Package contents

- The full Lumera source from the branch `claude/lumera-launch-candidate`
  (GitHub repos `AvyanArya/lumera` and `AvyanArya/69-DOC`). Unrelated
  coursework folders that shared the old repo were left out: `code/`,
  `practice/`, `contributions/`, `data_vis/`, `youtube thumbnails/`, `DSA/`.
- `builds/Lumera-V29.html`: the whole site and app in one offline file (open
  it in a browser; the demo account works without a server).
- `builds/Lumera-Admin-Portal-V29.html`: the admin portal on example data.
- `node_modules/` is not included; run `npm ci`.
