# Response to the independent V29 launch review

The review (GPT Astra, 15 Dec 2026, 14 pages) judged V29 **not ready for
launch**. Every finding was checked against the code before anything changed.
The founder asked for changes visible in the app, website or portal to be
approved first, so findings are in three groups.

- **Fixed:** server, data, build and test changes, now done and tested.
- **Awaiting approval:** these change what members see; the fixes are
  designed but not applied.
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

## Awaiting approval (visible changes)

| Finding | Proposed fix |
|---|---|
| F01 Private text sent to online translation | Translate only the built-in interface dictionary; never send typed or generated text (chats, goal names, posts) to a translation service; purge old caches |
| F02 Leaving the app can leave the account open | Keep private screens locked until the server confirms log-out; retry when the connection returns; show a clear "not signed out yet" warning |
| F04 Net Worth invents balances and history | Non-demo members start from "Add your first balance"; edits save to their account; the chart only shows real dated snapshots |
| F05 Budget approves a shortfall | Every template counts loan repayments once; the plan shows "£100 over this month's income" before grading any bucket |
| F06 A deficit still gets an investment prompt | Lumi explains the shortfall instead of a "ready to invest" verdict; no fund prompts or fixed transfer amounts; educational example only |
| F07 Loan payments count as spare cash | Required repayments never appear as "reclaimable" savings |
| F08 Missing data produces a score | No score or ratios until income is entered; offer "Add your income" or "Try Alex's example" |
| F09 Totals disagree across screens | One monthly ledger feeds every screen, the report and Lumi (large) |
| F10 Alex's unexplained gap | Keep Alex (example) and 71; show how his shortfall is covered and how the score is worked out; label bands as illustrative |
| F11 Projection gains mix two changes | Compare spending changes at one return rate; show the assumed rate beside each line |
| F12 Savings goals use a fixed date | Use today's real date (the clock is fixed at 31 May 2026); due-now and overdue states; no NaN |
| F14 (app part) Community joining | Profile starts unlisted; pseudonym suggested; audience preview; Report and Block on replies |
| F25 Saving is hard to confirm on phones | A visible "Saving…/Saved/Not saved, retry" state at every width; never promise a save before the server confirms |
| F26 Keyboard and screen-reader barriers | "Skip to content" focuses the main area without changing page; Send button labelled; new replies announced |
| F27 Rewards compete with the task | Streak card moves below the main task on phones; numbers appear instantly under reduced motion |
| F28 Inaccurate promises | Pricing drops "Advanced AI coach", "Priority AI", "Your wealth, fully managed" and the tax placeholder; Lumi's market answer labelled as a worked example; no live-sounding timestamps |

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
| `npm test` | 56/56 |
| `npm run e2e` | 48/48 |
| `security/pentest.js` | 60 attacks: 59 blocked, 1 partial (sign-up enumeration while email is off), 0 open |
| Admin portal tab check | 12 tabs, no errors |
| Admin two-step flow | 7/7 |
| Email-confirmation flow | 6/6 |
| `npm run check` | build matches `public/`; no portal copy in `public/` |
