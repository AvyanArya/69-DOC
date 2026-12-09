# Technology and skills inventory (Deliverable B)

Judged against what Lumera actually is: a dependency-free Node 22 server with
SQLite, and a React app compiled at build time into static files. The bar for
adding anything is "solves a real problem we have", not "popular".

Cost: **Free**, **Free tier** (free up to a limit), **Paid**. Effort: S (an
hour or two), M (a day), L (several days). **Before launch?** is the
recommendation.

## 1. Frontend polish

| Tool | What it does | Why for Lumera | Cost | Effort | Before launch? |
|---|---|---|---|---|---|
| Motion (formerly Framer Motion) | Declarative React animation | Page/route transitions and list re-ordering; but the app already has CSS motion that respects reduced motion, and the build has no bundler for npm imports | Free | M | **No**: adds ~50 KB and a bundling step for little gain |
| Lucide icons | Consistent open-source icon set | The app has its own `Icon` set already, drawn in the same style | Free | M | No |
| Sonner | Toast notifications | The app has its own toasts; Sonner would be nicer, but needs the bundler | Free | S | No (P3) |
| Skeleton loaders | Placeholder shapes while loading | Most screens render from local state instantly; the community feed and admin lists load from the API and would benefit | Free (CSS) | S | P2, CSS only |
| View Transitions API | Browser-native page transitions | Smooth route changes with no library, falls back gracefully | Free | S | P2 |

## 2. UI/UX and accessibility

| Tool | What it does | Why | Cost | Effort | Before launch? |
|---|---|---|---|---|---|
| Radix UI / shadcn/ui | Accessible primitives (dialogs, menus, tooltips) | Would fix focus trapping in custom modals properly; but means moving to a bundled React build | Free | L | No; revisit if the app moves to Vite |
| axe-core | Automated accessibility checks | ✅ already in `npm run e2e` | Free | done | ✅ |
| `scripts/qa/responsive.js` | Layout check at 13 screen sizes | ✅ added in this release | Free | done | ✅ |
| Screen-reader pass (VoiceOver/NVDA) | Real-use accessibility | Automated checks miss flow problems | Free | M | P2 |

## 3. Backend architecture

| Tool | What it does | Why | Cost | Effort | Before launch? |
|---|---|---|---|---|---|
| Keep: Node built-ins only | No runtime dependencies | Smallest attack surface; nothing to patch at runtime | Free | — | ✅ keep |
| Render (current plan) | Hosting with disks, health checks, rollbacks | Already configured in `render.yaml`; Vercel suits static sites but not a long-running server with a SQLite disk | Paid (starter ~$7/mo + disk) | S | **Yes** |
| Built-in scheduled backups | Daily snapshot from inside the server | ✅ built (`BACKUP_EVERY_HOURS`); no cron service needed | Free | done | ✅ |

## 4. Database management

| Tool | What it does | Why | Cost | Effort | Before launch? |
|---|---|---|---|---|---|
| SQLite (current) | Embedded database | Measured: 1,000 members in 20 s with no errors on 4 cores | Free | — | ✅ keep |
| Litestream | Continuous SQLite replication to S3/B2 | Point-in-time recovery instead of daily snapshots | Free + storage | M | P1 alternative to cron backups |
| Backblaze B2 | Off-site backup storage | ✅ upload built (encrypted copies); needs an account and key | Free tier (10 GB) | S | **Yes** |
| Postgres (Neon/Supabase) | Managed database | Only when one instance is not enough | Free tier | L | No (P3) |

## 5. Authentication and security

| Tool | What it does | Why | Cost | Effort | Before launch? |
|---|---|---|---|---|---|
| Resend | Transactional email | Password resets and sign-up verification (closes enumeration and fake sign-ups); code integrated, including email confirmation at sign-up | Free tier (3k/mo) | S | **Yes** |
| TOTP 2FA for admins (node:crypto, no library) | Second factor | ✅ built (`server/totp.js`), required in production | Free | done | ✅ |
| `security/pentest.js` | Repeatable attack run | ✅ added; run before every release | Free | done | ✅ |
| Dependabot | Dependency alerts | Build tools only, still worth it | Free | S | P1 |
| External pen test | Independent check | Internal audit is not independent | Paid (or student society) | — | P1 |

## 6. AI safety and infrastructure (when a model is added)

| Tool / practice | What it does | Why | Cost | Effort | Before launch? |
|---|---|---|---|---|---|
| Server-side model calls only | Keys never in the browser | Required | — | — | When AI ships |
| Per-member token and spend caps | Stops cost abuse | Required | — | S | When AI ships |
| Context limited to the signed-in member's own figures | No cross-member leakage | Enforced in code, not in the prompt | — | M | When AI ships |
| Crisis-response handling | Detects self-harm messages, points to help | Required for a teen audience | — | M | When AI ships |
| Eval set (e.g. promptfoo) | Regression tests for answers, refusals and injections | Catches hallucinated figures and unsafe advice | Free | M | When AI ships |

## 7. Monitoring and analytics

| Tool | What it does | Why | Cost | Effort | Before launch? |
|---|---|---|---|---|---|
| Better Stack Uptime (or UptimeRobot) | Pings `/api/health`, alerts your phone | You find out before members do | Free tier | S | **Yes** |
| Sentry | Error tracking with stack traces | Faster than reading logs; scrub PII | Free tier | S | P1 |
| Better Stack Logs | Searchable server logs | Request log is already one JSON line per call | Free tier | S | P2 |
| PostHog / Plausible | Product analytics | Only after consent and a policy update; recording off | Free tier | M | P2 |

## 8. Testing and QA

| Tool | Status |
|---|---|
| node:test (37 API, security and regression tests) | ✅ in use; Vitest not needed (no bundler) |
| Playwright (47 browser checks, axe-core, admin check, responsive sweep, XSS checks) | ✅ in use |
| Load test (`scripts/qa/load-test.js`) | ✅ added |
| GitHub Actions (`.github/workflows/lumera-ci.yml`) | ✅ in use: build check, tests, e2e, Docker build, and now the attack run, the admin two-step and email-confirmation flows, and `npm audit` |

## 9. Deployment and DevOps

| Item | Status / recommendation |
|---|---|
| Render staging + production | Defined; create the services (P0) |
| Preview deploys per branch | Render preview environments (paid) or staging only; staging is enough now |
| Rollback | Render one-click rollback |
| Secrets | Render environment; never in git |
| GitHub Pages | Offline demo only; not the product |

## 10. Privacy and compliance

| Item | Recommendation |
|---|---|
| Lawyer review (UAE PDPL / DIFC / ADGM, UK if applicable) | **P0** |
| Age gate and parental consent | P0 decision, then code |
| Cookie banner | Not needed today (one essential cookie, optional third parties already behind a switch); needed if analytics is added |
| Records of processing / data map | Start from `TECHNICAL.md` §6 |

## Skills in `.claude/skills` and when to use them

| Skill | Use next for |
|---|---|
| ship-secure | Before every release; done for this one (see SECURITY-AUDIT.md) |
| ship-legal | With the lawyer: placeholders, age, AI disclosure; done as a gap list |
| backend-ready | 7b/7c done (normal-user checks in the pentest, 1,000-user load test) |
| ui-craft, unslop | Any new screen; DESIGN.md captures the rules |
| habit-design | The monthly money review (fresh-start on the 1st, no guilt, nothing aimed at under-18s) |
| eng-process | Launching Leaf; email verification; admin 2FA |
| grill-me | Minimum age, moderator, preview vs public launch |
| idea-test, recent-pulse | Pricing and Pro-before-Leaf questions |
| marketing, humanizer | Website copy rewrite in a student voice (legal pages excluded) |
| sales-pipeline | Schools as customers (you approve every email) |
| fundraise | Only if you decide to raise |
| code-film | The 20-second reel of the money home building itself |
| skill-library | "Which skill should I use?" |
| token-saver | Not in the Claude-Course repo; not installed |
