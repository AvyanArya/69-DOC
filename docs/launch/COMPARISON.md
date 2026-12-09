# Original vs launch candidate (Deliverable F)

| | Original | Launch candidate |
|---|---|---|
| Branch | `claude/security-react-bugs-ely6ft` (unchanged, still deployable) | `claude/lumera-launch-candidate` |
| Repos | `AvyanArya/69-DOC` | Both `AvyanArya/69-DOC` and `AvyanArya/lumera` (all 24 branches and full history also mirrored to `lumera`; its original `main` upload is untouched) |
| Single-file demo | Lumera-V27 | Lumera-V28 |

## What was fixed (security and reliability)

| Area | Before | After |
|---|---|---|
| Admin access | Signing up with an `ADMIN_EMAILS` address made you admin (takeover) | Admin only from the server (`scripts/make-admin.js`) or an existing admin |
| Account deletion | Feedback and the contact email stayed behind | Removed; export includes feedback |
| Password hashing | Blocked the whole server while hashing | Async, capped, larger thread pool |
| Double-tap sign-up | 500 error | Normal "already exists" answer |
| Big requests | Connection reset | Clean 413 |
| Slow-header attack | Socket held up to ~45 s | Cut off at ~19 s |
| Under load (1,000 members) | Home page 318 ms median | 16 ms median, 0 errors |
| Sign-up enumeration | Unlimited | 5 per network per hour (full fix needs email) |
| Admin portal escaping | `'` unescaped, ids in onclick strings | Escaped; ids passed safely |
| Attack results | 40 attacks: 34 blocked, 3 vulnerable | 55 attacks: 53 blocked, 0 vulnerable, 1 partial, 1 info |

## Added after the first report

| Area | Before | After |
|---|---|---|
| Age | A tick box saying "I am 16+" that the server never checked | Month and year of birth checked on the server against `MIN_AGE` (16); the date is never stored |
| Email confirmation | None; anyone could sign up with any address | Built; switches on with Resend. Links are single use; sign-up answers the same for every address |
| Admin sign-in | Password only | Password + authenticator code, required in production |
| Backups | A manual script | Daily automatic snapshots, **Back up now** in the portal, encrypted off-site copies to Backblaze B2 once keys are set |
| CI | Build, tests, e2e, Docker | Also the attack run, the two new sign-in flows and `npm audit` |
| Attack run | 55 attacks | 60 attacks: 58 blocked, 1 partial (only while email is off), 1 info, 0 open |

## What improved (product)

- **Honest claims:** no "AI" on rule-based features; privacy page header now
  matches the policy (figures are stored encrypted on the server).
- **Buttons:** async actions can't be submitted twice; a busy state shows.
- **Phones:** money fields bring up the decimal keypad; the staging Feedback
  tab no longer covers content on narrow screens.
- **Every screen size:** checked at 13 sizes (see below); fixed 320 px
  overflows, the demo badge under the dock, the Feedback tab over content, the
  hero motion button over the world chips, and oversized mascots on phones.
- **Wrong "Coming soon":** Features, How it works and Pricing no longer carry
  the "Coming soon · not out yet" banner meant for the four worlds.
- **Motion:** smooth page transitions in the app (260 ms), portal tabs (220 ms)
  and website (View Transitions); popups 600 ms → 240 ms; press scale .97; no
  sticky hover lifts on touch; 16 px inputs on phones (no iPhone zoom); all
  off under reduced motion. Rules from the Instagram learnings are in DESIGN.md.
- **Docs:** DESIGN.md, technical docs, security audit, launch checklist, tool
  inventory, UI review, all under `docs/launch/`.

## New tools introduced

All in-repo scripts; no new runtime dependencies.

| Tool | Purpose |
|---|---|
| `scripts/make-admin.js` | Grant or revoke admin on the server |
| `security/pentest.js` | 55-attack adversarial run, writes `pentest-results.md` |
| `server/test/launch.test.js` | Regression tests for each fix (7 tests) |
| `scripts/qa/admin-check.js` | Every admin tab as a real admin |
| `scripts/qa/load-test.js` | 1,000-member load test |
| `scripts/qa/responsive.js` | Site, app and portal at 13 screen sizes |
| Skills | backend-ready, habit-design, skill-library, recent-pulse, sales-pipeline, fundraise added; the rest refreshed |

## Responsive results

`node scripts/qa/responsive.js` loads 15 website pages, 53 app screens (demo
account) and 12 admin tabs at 13 sizes: 320×640, 390×844, 430×932 phones;
500×900 and 720×900 split-screen windows; 768×1024 and 820×1180 iPads
portrait; 1024×768 iPad landscape; 1280×600 short laptop; 1366×768, 1440×900,
1920×1080 and 2560×1080. It flags sideways scrolling and anything that spills
off-screen.

| Run | Checks | Problems |
|---|---|---|
| First run (before fixes) | 1,040 | 2 overflows at 320 px (dashboard, benchmarks), plus visual issues found in screenshots (top bar, demo badge, Feedback tab, hero motion button, mascot size, wrong "Coming soon" banner) |
| After fixes | 1,040 | **0** |

## Tests (all run on this branch)

| Suite | Result |
|---|---|
| `npm test` | 43/43 |
| `npm run e2e` | 48/48 |
| `security/pentest.js` | 60 attacks: 58 blocked, 1 partial, 1 info, 0 vulnerable |
| `scripts/qa/admin-2fa-check.js` | 6/6 |
| `scripts/qa/verify-flow-check.js` | 6/6 |
| `scripts/qa/admin-check.js` | 12/12 tabs, 0 errors |
| `scripts/qa/load-test.js 1000 50` | 6,000 requests, 0 errors |
| `npm audit` | 0 vulnerabilities |

## What risks remain, and what must happen before launch

See `LAUNCH-CHECKLIST.md`. In short: legal entity and policies reviewed by a
lawyer, minimum age decided, hero video licensed or removed, production hosting
and keys, the first admin made with the script, email (then sign-up
verification), off-host backups, uptime and error monitoring, and an
independent penetration test.

**Assessment:** ready for an invited preview on staging; not yet ready for a
public launch, for the non-code reasons above.
