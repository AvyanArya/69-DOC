# Lumera technical documentation (Deliverable E)

Launch-candidate branch: `claude/lumera-launch-candidate` (in both
`AvyanArya/69-DOC` and `AvyanArya/lumera`). Deeper detail lives in
`BACKEND.md` (server), `DEPLOY.md` (hosting) and `LAUNCH.md` (go-live steps).

## 1. Architecture

```
Browser ──HTTPS──► host's proxy (Render) ──► Node 22 server (server/index.js)
                                              ├─ static files from public/ (brotli/gzip, ETag)
                                              ├─ JSON API under /api (server/routes/*)
                                              └─ SQLite file DATA_DIR/lumera.db (node:sqlite, WAL)
```

- **No runtime dependencies.** The server uses only Node built-ins: `node:http`,
  `node:sqlite`, `node:crypto`, `node:zlib`. Nothing to `npm install` in production,
  so there is no supply-chain surface at runtime.
- **Front end.** React 18 + Tailwind, compiled at build time (Babel standalone
  and Tailwind run in the Python build), shipped as static files:
  `public/app.html` (member app), `public/index.html` and sub-pages (website),
  `admin-portal.html` (staff; served by the server from `server/static/` to
  signed-in admins only, never from `public/`).
- **Single file build.** `offline/lumera-offline.html` is the whole site and app in one offline
  file (the "Lumera-V…" deliverables and the GitHub Pages demo). It runs on demo
  data in the browser; it has no server and the admin portal in it is a notice
  only. It is not the production app.
- **One instance.** SQLite and in-memory rate limits mean one server process.
  That comfortably serves thousands of members (load test below); the next step
  is Postgres plus Redis-backed limits, only when traffic needs it.

## 2. Database

SQLite, migrations in `server/db.js`, applied in order and recorded in
`schema_migrations`. Foreign keys on; cascades remove a member's rows.

| Table | Holds | Notes |
|---|---|---|
| `users` | email (unique, case-insensitive), name, scrypt hash, role, status; `consent_at`, `age_checked` (the minimum age passed, never the birth date), `email_verified_at`, `verify_required`; encrypted `totp_secret`, `totp_enabled_at`, `totp_last_step` | role `user`/`admin`; admin only via `scripts/make-admin.js` or an existing admin |
| `sessions` | sha256 of the cookie token, user, expiry | raw tokens are never stored |
| `user_state` | the member's figures, goals, subscriptions | **AES-256-GCM encrypted** blob, whitelisted keys only, 512 KB cap |
| `community_profiles`, `posts`, `replies`, `post_likes`, `connections` | community | cascades on account deletion |
| `reports` | member reports and browser error reports | error reports capped at 2,000 rows |
| `feedback` | team-preview feedback | deleted with the account since this release |
| `waitlist` | Pro/Premium "notify me" | |
| `password_resets` | sha256 of reset tokens, expiry, used_at | single use, 60 min |
| `email_tokens` | sha256 of email-confirmation tokens | single use, 24 h (migration 5) |
| `companies` | subscription-logo cache | |
| `app_config` | feature flags and portal content | |
| `audit_log` | admin actions and CLI role changes | |

Indexes cover every lookup and cascade (migration 4). Every query uses bound
parameters (`?` / `:name`); there is no string-built SQL.

## 3. API

All under `/api`. State-changing calls need the `X-Lumera: 1` header and, when
present, a same-host `Origin` (CSRF). Errors are `{ error, code? }`; unexpected
ones return only a `requestId`.

| Area | Endpoints | Access |
|---|---|---|
| Public | `GET health`, `GET config`, `GET companies/resolve`, `GET companies/logo[/:key]`, `POST reports/error` | anyone (rate limited) |
| Auth | `POST auth/signup`, `auth/login`, `auth/logout`, `auth/forgot`, `auth/reset`, `auth/verify`, `auth/resend-verification`; `GET auth/session`, `auth/me` | anyone; limits per address and per email |
| Two-step | `POST auth/2fa/setup`, `auth/2fa/enable` | signed-in admin |
| Me | `GET/PUT me/state`, `GET/PUT me/waitlist`, `GET me/export`, `PUT me/password`, `DELETE me` | signed-in member, own data only (no ids in these routes) |
| Community | `GET/PUT community/profile`, `GET stats`, `GET feed`, `POST posts`, `DELETE posts/:id`, `POST posts/:id/like`, `GET/POST posts/:id/replies`, `DELETE replies/:id`, `POST report`, `GET members`, `GET connections`, `POST connections/:id` | signed-in member; delete only your own (admins any) |
| Feedback | `POST feedback` | anyone while `FEEDBACK_ENABLED` (off in production) |
| Admin | `overview`, `backup` (POST, back up now), `waitlist`, `users` (+ `PATCH/DELETE :id`, `POST :id/reset-link`), `posts`, `reports`, `companies`, `config`, `feedback`, `audit` | role `admin`, checked on the server for every call |

## 4. Authentication

- Passwords: scrypt (N=16384, r=8, p=1, 64-byte key, random salt), **async** on
  the thread pool with at most `UV_THREADPOOL_SIZE − 2` hashes at once. 10+
  characters, common passwords refused. Unknown emails are compared against a
  dummy hash so timing does not reveal accounts.
- Sessions: 32 random bytes in an `HttpOnly; SameSite=Lax; Secure` cookie
  (`lm_sid`), stored as sha256, 30-day expiry, removed on logout, on password
  change (other devices), on reset (all) and when an account is disabled.
- Limits: 30/min per address; 8/min and 40/h per email for login; 5 reset emails
  per address per hour; 20 sign-ups per network per hour; "email already used"
  answered at most 5 times per network per hour.
- Admin: never from an email address. `node scripts/make-admin.js <email>`
  on the server, or **Make admin** by an existing admin in the portal.
- **Age:** sign-up asks for month and year of birth and refuses anyone under
  `MIN_AGE` (default 16). Only the fact that the check passed is stored.
- **Email confirmation:** switches on by itself once email (Resend) is
  configured. New accounts confirm their address from a single-use 24-hour
  link before they can sign in, and sign-up answers the same way for new and
  already-registered addresses (the owner gets an email instead).
- **Two-step sign-in (TOTP)** for admins, required in production
  (`REQUIRE_ADMIN_2FA`): any authenticator app; the secret is encrypted at rest;
  codes are rate limited and can't be replayed. Lost phone: `make-admin.js <email> --reset-2fa`.

## 5. Environment variables (names only)

`NODE_ENV`, `APP_ENV`, `PORT`, `HOST`, `PUBLIC_DIR`, `DATA_DIR`, `PUBLIC_URL`,
`DATA_ENCRYPTION_KEY` (required in production), `SESSION_TTL_DAYS`,
`COOKIE_SECURE`, `TRUST_PROXY`, `LOGO_DEV_SECRET_KEY`, `LOGO_DEV_PUBLISHABLE_KEY`,
`BRANDFETCH_CLIENT_ID`, `LOGO_LOOKUPS`, `RESEND_API_KEY`, `MAIL_FROM`,
`SUPPORT_EMAIL`, `SITE_PASSWORD`, `NOINDEX`, `FEEDBACK_ENABLED`,
`SERVE_PREVIEWS`, `LOG_REQUESTS`, `UV_THREADPOOL_SIZE` (defaults to 12), `MIN_AGE`,
`REQUIRE_ADMIN_2FA`, `BACKUP_EVERY_HOURS`, `BACKUP_KEEP`, `B2_KEY_ID`,
`B2_APPLICATION_KEY`, `B2_BUCKET_ID`.
`ADMIN_EMAILS` is retired and ignored (the server warns if it is set).

## 6. Third-party services

| Service | What it receives | When |
|---|---|---|
| Render (hosting) | everything the server stores | always, once deployed |
| Resend (email) | member's email and name, reset and confirmation links | password reset and email confirmation (not configured yet) |
| Backblaze B2 | the database file, **encrypted** with `DATA_ENCRYPTION_KEY` before upload | daily off-site backup (not configured yet) |
| open.er-api.com | nothing personal | currency rates |
| MyMemory / Google Translate | interface text only | when a member picks another language (can be switched off) |
| Amazon CloudFront | visitor IP | home-page background video (**not our licence yet**, see LAUNCH.md) |
| logo.dev / Brandfetch / DuckDuckGo / Google favicons | company names and domains | subscription logos, server-side, cached |

No analytics, tag managers, ad pixels or session recording.

## 7. Deployment

`render.yaml` defines separate staging and production services with their own
disks and keys. Push the branch, Render builds with `npm run build` and starts
`node server/index.js`. Health check: `/api/health`. Rollback: Render's
**Rollback** to the previous deploy (database migrations only move forward, so
roll back code only to builds from the same migration level). The GitHub Pages
site (`gh-pages` branch) is the offline single-file demo only. Full steps: `DEPLOY.md`.

## 8. Testing

| Command | What it runs | Result on this branch |
|---|---|---|
| `npm test` | 43 API, security and regression tests (node:test), incl. the RFC 6238 test vector | 43/43 pass |
| `CHROMIUM_PATH=… npm run e2e` | 48 browser checks incl. the age check, 390/1440 px layouts and axe-core | 48/48 pass |
| `node security/pentest.js` | 60 attacks on a throwaway server; writes `docs/launch/pentest-results.md` | 58 blocked, 1 partial, 1 info, 0 open |
| `node scripts/qa/admin-2fa-check.js` | admin two-step setup and sign-in in a browser | 6/6 |
| `node scripts/qa/verify-flow-check.js` | email confirmation in a browser (email stubbed) | 6/6 |
| GitHub Actions (`.github/workflows/lumera-ci.yml`) | all of the above on every push | runs once Actions is enabled for the repo |
| `node scripts/qa/admin-check.js` | every admin-portal tab as a real admin | 12/12 tabs, no errors |
| `node scripts/qa/load-test.js 1000 50` | 1,000 members, 50 at once | 0 errors; see section 10 |
| `node scripts/qa/responsive.js` | site, app and portal at 13 screen sizes | see RESPONSIVE section of the comparison |
| `npm run check` | public/ matches the build, plus `npm test` | pass |

## 9. Backup and recovery

`node scripts/backup.js [dir]` writes a consistent `VACUUM INTO` snapshot and
keeps the newest 14 (`KEEP=` to change, at least 2; the snapshot just made is
never pruned). **Local snapshots are ordinary SQLite files:** members' figures
and two-step secrets inside them are encrypted, but emails, names, posts and
feedback are readable, so protect the disk like the live database. Restoring
needs the same `DATA_ENCRYPTION_KEY`, stored separately (password manager plus
the host's secret store); the server refuses to start if the key does not match
the database. Restore: stop the server,
replace `DATA_DIR/lumera.db`, delete the `-wal`/`-shm` files, start.

**Automatic:** the server snapshots itself every `BACKUP_EVERY_HOURS` (24 in
production) into `DATA_DIR/backups`, keeps `BACKUP_KEEP`, and the portal shows
the last backup with a **Back up now** button. With the three `B2_*` values
set, each snapshot is encrypted with `DATA_ENCRYPTION_KEY` and uploaded to a
private Backblaze B2 bucket (`lumera/<env>/lumera-<time>.db.enc`). To restore
one: download it, run `DATA_ENCRYPTION_KEY=… node scripts/decrypt-backup.js
file.db.enc lumera.db`, then follow the steps above.

## 10. Capacity (measured)

`node scripts/qa/load-test.js 1000 50` on a 4-core container: 6,000 requests
in about 20 s, no errors. Medians: saving or reading figures 4 ms, community
feed 4 ms, home page 16 ms, sign-up and log-in about 0.5 s (deliberately slow
password hashing). Before the thread-pool fix the home page took 318 ms under
the same load because file reads queued behind password hashing.
