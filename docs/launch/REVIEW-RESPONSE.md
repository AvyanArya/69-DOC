# Response to the independent V29 launch review

The review (GPT Astra, 15 Dec 2026, 14 pages) judged V29 **not ready for
launch**. Every finding was checked against the code before anything changed.
The founder asked for changes visible in the app, website or portal to be
approved first; they were approved and are now done.

- **Fixed:** server, data, build and test changes, now done and tested.
- **Fixed after approval:** changes members see, approved 17 Dec 2026.
- **Needs the founder or a lawyer:** decisions, accounts or legal review.

## Fixed (tested)

| Finding | What changed | Test |
|---|---|---|
| F03 Local history identifies members | Local activity history stores only "member" or "guest"; old entries are rewritten when read; logout and account switches now clear it and the translation cache | code review; e2e |
| F13 Erasure differs by operator | One erasure routine for both paths: feedback and contact removed, reporter reasons cleared, reports about their content closed, account cascade; the audit log records `user #id`, never the email | review.test "F13" (fails on the old code) |
| F14 (server part) Directory listing by default | The API lists a profile only when `listed: true` is sent | review.test "F14", api.test |
| F15 A report can follow the wrong post | Reports store the target's creation time and a copy of its text; moderation acts only on that exact post; deleting a post or reply closes its reports; old ambiguous reports closed by migration 6 | review.test "F15" |
| Community switch needs server support | Every Community API call is refused while the portal switch is off (staff excepted) | api.test |
| F16 Staff authority is inconsistent | One staff policy (admin role + two-step sign-in when required) used by the admin API and Community moderation; any role change, from the portal or the command line, ends the person's sessions; admin sessions expire after 12 hours | review.test "F16", route matrix |
| F17 Recovery links visible to staff | When a reset link is emailed, the staff response contains only the delivery status; a link is shown only when it could not be sent | review.test "F17" |
| F18 The staff interface ships publicly | The portal is no longer in `public/`; the server serves it from `server/static/` to signed-in admins and answers 404 to everyone else; `npm run check` fails if a portal copy reappears in `public/` | security.test "F18"; pentest D4 |
| F19 Email configuration changes account policy | Production sign-up stays closed until email works (`REQUIRE_EMAIL_FOR_SIGNUP`); with email on, older unconfirmed accounts confirm at their next log-in; sends retry up to 3 times and failures are counted in the admin overview | review.test "F19" |
| F20 Single-use operations need an atomic check | Reset links, confirmation links, two-step codes and two-step setup are claimed with one conditional update, so racing requests cannot both succeed | review.test "F20" (two resets at once give 200 and 400) |
| F21 Diagnostic events can contain private context | Error reports keep only the route name; emails, link tokens, query strings and long numbers are removed; kept 30 days at most | review.test "F21" |
| CSRF origin check | The whole origin must match (scheme included): this request's own scheme and host, or `PUBLIC_URL` | review.test "CSRF" |
| F22 Readiness misses a wrong key | The database stores a value encrypted with its key; the server refuses to start with a different key, and `/api/health` fails if it cannot open it; `decrypt-backup.js` checks integrity, foreign keys and the key | review.test "F22" |
| F23 Retention can remove every copy | Bad `BACKUP_KEEP` or `BACKUP_EVERY_HOURS` stops the server at start; at least 2 copies are kept and the new snapshot is never pruned; last backup times survive restarts; the overview flags an overdue backup; docs corrected (local snapshots are only partly encrypted) | review.test "F23" |
| F24 Building can replace the app source | The offline build is now `offline/lumera-offline.html`, no longer `lumera.html` next to `Lumera.html` (one file on macOS and Windows) | build + `npm run check` |
| Tests miss things | New `server/test/review.test.js` (12 tests, incl. a generated matrix of all admin routes × anonymous, member and staff without two-step sign-in); the attack run fails if any attack did not run; the load test strips real credentials, checks each account gets its own data and fails on errors; CI also triggers on website files | `npm test` 56/56 |

## Fixed after approval (visible changes)

The founder approved all app fixes, the full website clean-up and the seven
signature pieces on 17 Dec 2026.

| Finding | What changed | Test |
|---|---|---|
| F01 Private text sent to online translation | Online machine translation removed. Only the reviewed built-in dictionary translates menus and headings; nothing typed or calculated leaves the browser. Old `lumera_mt_*` caches are deleted on load; the CSP no longer allows the translation hosts | signout-check: Arabic selected, zero translation requests; caches purged |
| F02 Leaving the app can leave the account open | Sign-out locks the screen at once and waits for the server; three retries, then a "couldn't confirm you're signed out" lock with Try again. The lock survives reloads (it finishes sign-out before restoring any session) and spreads to other tabs | signout-check: lost request, other tab, reload, retry (12/12) |
| F04 Net Worth invents balances and history | Alex keeps the example figures; members start from their own balances with no debts filled in, edits are saved with the account (`netWorth`), and the line is drawn only from monthly snapshots | review.test "F04"; screenshots |
| F05 Budget approves a shortfall | Required payments count once on every template (in Debt, or inside Needs when there is no Debt bucket). The signed month balance is shown first; a short month never reads "on track" | money-fixtures: the review's month on all 6 templates |
| F06 A deficit still gets an investment prompt | Lumi gives no verdict and no fund prompt; it shows the three rules of thumb against your figures and explains a shortfall. The fixed 200 transfer floor is gone from Lumi and the Twin | money-fixtures F06 |
| F07 Loan payments count as spare cash | Obligations never count as reclaimable; aggressive is never below realistic | money-fixtures F07 |
| F08 Missing data produces a score | One rule (`hasIncome`): no score or ratio anywhere without income; "Add your income" / "Try Alex's example" | money-fixtures F08 |
| F09 Totals disagree across screens | Custom categories count once inside the model; Budget, dashboard, Lumi and the downloaded report all use it (spending, saving, left over or short) | money-fixtures F09 (ledger balances to the penny) |
| F10 Alex's unexplained gap | Alex stays 71. "How this score is worked out" shows each pillar, the weights, the 38-point base and the assumed stability, and states the AED 1,509 gap and how the example covers it. Bands labelled illustrative | money-fixtures F10 |
| F11 Projection gains mix two changes | Dashboard comparison uses one 5% rate for both lines; the Twin no longer adds a 300 minimum | code review |
| F12 Savings goals use a fixed date | Calendar months from today; due-this-month and overdue states; validation; no NaN. Alex's goal dates move with the calendar | money-fixtures F12 |
| F14 (app part) Community joining | Nickname (no real name pre-filled), unlisted by default, a "Who will see this" preview; Report and Hide member on posts and replies (hiding is saved with the account and only affects you) | e2e community; screenshots |
| F25 Saving is hard to confirm on phones | Save status visible at every width with Retry; saves are bound to the account and refused if stale (409), so an old tab cannot overwrite newer figures; the log-out and crash messages no longer promise a save | review.test "F25"; signout-check |
| F26 Keyboard and screen-reader barriers | Skip link focuses main without changing page; Send labelled; the conversation is a polite live region | signout-check; e2e axe |
| F27 Rewards compete with the task | On phones the streak card sits after the dashboard; count-ups and the globe stop under reduced motion | 390 px screenshot |
| F28 Inaccurate promises | Pricing (app, home page, pricing page) drops AI coach, priority AI, tax and "fully managed". Lumi's market answer is a labelled worked example; the market page says "Example data, not live prices" and has no buy/sell ratings | grep of built files |

Website clean-up: real screens from Alex's example on the home page, plain
and varied headings, gradient only on the hero and the closing band, no
mascot over every heading, no glow behind every section, sentence case,
"Coming soon" once per page, concrete trust lines.

Signature pieces: till receipt (monthly review), race lanes (benchmarks),
postcard from future you (simulator), Lumi's working (assistant), corkboard
(community), card binder (achievements), money passport (settings).

**Still open:** `legal-content.py` (privacy notice) still lists Google
Translate and MyMemory as processors. The rule is not to edit legal text,
so this needs the founder or counsel to update.

## Needs the founder or a lawyer

- The questions for counsel (review page 13): controller and jurisdiction;
  16- and 17-year-olds; social features for minors; disclosures and
  retention; education versus financial promotion.
- Whether to keep Community closed for the first preview (the review
  recommends it). It can now be switched off in the portal and the server
  enforces it.
- Accounts: Resend (sign-up stays closed in production without it),
  Backblaze B2, Render, and an independent penetration test.

## Results after the fixes

| Check | Result |
|---|---|
| `npm test` | 58/58 |
| `npm run e2e` | 48/48 |
| `scripts/qa/money-fixtures.js` | 24/24 |
| `scripts/qa/signout-check.js` | 12/12 |
| Load test (300 accounts, 30 at once) | 0 errors |
| Responsive sweep (13 sizes, app, site and portal) | 1,040 checks, no problems |
| `security/pentest.js` | 60 attacks: 59 blocked, 1 partial (sign-up enumeration while email is off), 0 open |
| Admin portal tab check | 12 tabs, no problems (live server and V30 preview) |
| Admin two-step flow | 7/7 |
| Email-confirmation flow | 6/6 |
| `npm run check` | build matches `public/`; no portal copy in `public/` |
