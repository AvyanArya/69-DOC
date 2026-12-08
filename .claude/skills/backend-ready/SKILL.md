---
name: backend-ready
description: Take a front-end-only website (localStorage, mock data, browser-side logins) to a real back-end and a publishable launch: audit, architecture, data model, API, auth, data layer, tests, deploy, go-live checks. Use when a site needs a back-end, accounts or a real launch.
---

# Back-end ready

Goal: the same site, now with real data, real accounts and a real deploy, without breaking
what works. Build it in slices (`eng-process`), each one shipped and tested before the next.

## 1. Audit the front-end (write `docs/backend-plan.md`)

Read the code and list:
- **Pages and features**, and for each: what data it reads and writes, and where that lives
  today (localStorage, sessionStorage, IndexedDB, hard-coded JSON, mock arrays).
- **Fake back-end behaviour**: logins or roles checked in the browser, passwords or key
  hashes in the page, prices/scores/limits computed in the browser, "admin" screens with
  no server check. These are security holes once real users arrive (see `ship-secure`).
- **Secrets in the client**: API keys, tokens, service URLs with credentials.
- **Forms and actions** that need to persist, email someone, take payment or call AI.
- **Placeholders**: lorem ipsum, fake stats, `[PLACEHOLDER]`, demo accounts.
- **What does NOT need a back-end**: content pages and calculators can stay static. Don't
  build a server for them.

## 2. Decide the architecture (ask, don't assume)

Use `grill-me` for the decisions that are the user's: who has accounts, what data is
personal or sensitive (and whether any users are under 18), payments, AI, budget, and
where it's hosted. Then pick the **simplest option that fits** and write why:

| Situation | Choice |
| --- | --- |
| Accounts + per-user data, small team | Static front-end + a back-end-as-a-service (Supabase or Firebase): auth, Postgres with row-level security, storage |
| A few server-only actions (payments, AI, email, secrets) | Static front-end + serverless functions (Vercel/Netlify/Cloudflare) |
| Complex logic, jobs, websockets, an existing server folder | A real server (e.g. Node + Express/Fastify or Hono) and Postgres |

Keep the existing front-end framework; don't rewrite the UI to add a back-end.

## 3. Data model and API contract

- Turn the audit's data into **tables**: fields, types, relations, owner (`user_id`),
  timestamps. Write migrations (never edit the database by hand). Add row-level security
  or ownership checks for every table.
- List every **operation** the UI needs (e.g. `getMonthlyReview`, `saveBudget`,
  `listPosts`, `createPost`) with input, output and who may call it. Share the types
  between front-end and back-end (one `shared/` types file, or OpenAPI), and use one
  error shape (`{ error: { code, message } }`).
- Validate every input on the server (zod or equivalent).

## 4. A data layer in the front-end

- Route **all** reads and writes through one module (e.g. `src/data/`), so no component
  touches localStorage or `fetch` directly.
- Give it two adapters with the same interface: the **local** one (today's behaviour) and
  the **remote** one (the API). Switch with a config flag, so the site keeps working while
  the back-end is built, and tests can use the local adapter.
- Every screen handles loading (skeletons), empty, error and offline states; use
  optimistic updates where safe (`ui-craft` → States and behaviour).
- **Migrate existing local data**: on first sign-in, offer to upload what's in the browser
  to the new account, then clear it.

## 5. Auth and permissions

- Use the provider's auth (Supabase/Firebase/Auth.js/Clerk); no hand-rolled password
  storage. Email verification on.
- Delete browser-side role checks, key hashes and "admin mode" flags; every protected
  action is checked on the server against the session. Admin routes check the role on the
  server and need MFA.
- Under-18 users: age check, consent wording, data rules (`ship-legal`).

## 6. Move trust to the server

Anything a user could tamper with moves server-side: prices and totals, scores, credits,
limits, roles, moderation, sending email/SMS, AI calls (with per-user caps), payment
fulfilment (from verified webhooks only). Secrets live only in server env vars.

## 7. Project hygiene

- Layout: `web/` (or the existing front-end), `server/` or `functions/`, `shared/`,
  `migrations/`, `e2e/`.
- `.env.example` with every variable (no values), separate dev / staging / production
  projects and keys; `.env` git-ignored.
- Lint, type-check, unit tests for logic, API tests for each operation (including "user B
  can't read user A's data"), and a Playwright smoke test of the main flow against the
  remote adapter. All run in CI on every push.
- Server basics: health endpoint, structured logs, error tracking (e.g. Sentry), CORS
  allowlist, security headers, request size limits and timeouts, rate limits.

## 7b. Test like a normal user (not a hacker)

Run each of these against staging, and add the ones that apply to the e2e tests:

| What people do | What must hold |
| --- | --- |
| Double-tap Pay / Submit | One order, one charge: button disables, idempotency key on the server |
| Type `Me@Gmail.com ` | Emails trimmed and compared case-insensitively for sign-up, login and uniqueness |
| Name like O'Brien, José, 李, or with an emoji | Accepted, stored and shown correctly (UTF-8 throughout, parameterized queries, no over-strict validation) |
| Upload a photo straight from an iPhone | HEIC accepted or converted, large files resized, EXIF rotation applied, **GPS location stripped** |
| Reset a forgotten password | Email arrives (not spam), link works once and expires, old sessions end |
| Use it from another time zone | Times stored in UTC, shown in the user's zone; daylight-saving days don't break bookings or streaks |
| Lose signal right after paying | Payment confirmed by webhook, not the browser; on reload the order shows as paid or pending, never charged-but-missing |
| Delete their account | It works in-app, removes their data (and from third parties), and can't be half-done |
| Sign in with Apple using "Hide My Email" | Private relay addresses work as normal emails (and you can send to them once configured); the email can change while the account stays the same |
| 10,000 people arrive at once (a post goes viral) | Load-tested at the expected peak; pages cached, rate limits and queues in place (`ship-secure` → DDoS resilience); a friendly "busy" state, not a crash |

Also: back button and refresh mid-flow, two tabs open, slow 3G, a very long input, an
empty submit, and screen readers on the main flow.

**Persona test pass (parallel)**: run 6–20 subagents at once, each a first-time user on a
different setup, using Playwright device emulation against staging:

| Persona | Catches |
| --- | --- |
| iPhone SE (small screen) | Overflow, hidden buttons, cramped layouts |
| Pixel 7 with text at 200% | Text that clips or overlaps, fixed heights |
| German or Finnish locale (long words) | Labels and buttons that break |
| Arabic or Hebrew (right-to-left) | Mirrored layouts, icons pointing the wrong way |
| iPad landscape, and a 4K desktop | In-between and very wide layouts |
| Dark mode + reduced motion | Contrast, missing dark styles, motion that ignores the setting |
| Slow 3G + offline mid-flow | Missing loading/error states, lost data |
| Keyboard-only / screen reader | Focus traps, unlabelled controls |

Each one completes the main flow (sign up → core task → pay or save → sign out),
screenshots every screen, and reports bugs with steps, screenshot and severity. Merge
duplicates into one ranked list. Mobile apps (Flutter, React Native, Expo) can use the
Mobile Agent Testers project for real device emulators.

## 7c. Ready for 1,000 people at once

- **Real email service** (Resend, Postmark, Amazon SES) with SPF/DKIM/DMARC set up. Default
  auth email from a back-end-as-a-service is rate-limited to a handful per hour, so sign-ups
  and password resets silently stop at launch.
- **Index every column you filter, sort or join on**, including `user_id`; check slow
  queries with `EXPLAIN ANALYZE`.
- **Fast row-level security**: index the columns policies use, wrap `auth.uid()` as
  `(select auth.uid())` so it's evaluated once per query, avoid joins inside policies.
- **Use the connection pooler** (Supabase's pooler / PgBouncer) from serverless functions,
  so a traffic spike doesn't exhaust database connections.
- **No N+1 queries**: load lists with one query (joins or `in (...)`), not one query per
  row.
- **Paginate every list** (cursor-based for feeds), with a maximum page size.
- **Cache what's the same for everyone** (public pages, settings, leaderboards) at the
  edge or in memory, with a sensible expiry.
- **AI and third-party calls**: timeouts, retries with exponential backoff and jitter, and
  a friendly fallback when they fail or hit rate limits.
- **Slow jobs go in a queue** (emails, exports, image processing, AI batches), not inside
  the request.
- **Know your plan's limits**: realtime connections, database size, function invocations,
  email and storage quotas; upgrade or design around them before launch.
- **Load-test before launch** (k6 or Artillery) at the expected peak on staging; watch
  error rates, response times and database CPU.

## 8. Ready to publish (go-live checklist)

- **Security**: `ship-secure`, including DDoS resilience and spend caps.
- **Legal**: `ship-legal` (privacy policy matching the real data flows, terms, cookies,
  deletion, age rules).
- **Content**: no placeholders, fake stats or AI-sounding copy (`unslop`, `humanizer`).
- **SEO and sharing**: titles, meta descriptions, sitemap, robots.txt, Open Graph images,
  real 404 page (`marketing` → SEO audit).
- **UI**: `ui-craft` checks with screenshots at phone and desktop sizes, light and dark.
- **Performance**: Lighthouse ≥ 90 on the main pages; images sized and lazy-loaded.
- **Ops**: custom domain with HTTPS, migrations run, database backups on and one restore
  tested, uptime monitoring, alerts, analytics with consent.
- **Release**: deploy to staging, run the smoke test there, then production; know how to
  roll back (previous deploy + down migration or restore).

## 9. Hand-off

Update `README.md` (run locally, environment variables, deploy, run tests) and write a
short `ARCHITECTURE.md` (diagram of front-end → API → database and third parties, where
each kind of data lives, how auth works). Report what was done per section, what's left,
and anything the user must decide or do themselves (accounts, domains, payments setup).
