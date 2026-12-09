# Lumera launch-readiness checklist (Deliverable D)

**Verdict: not ready for a public launch yet; ready for a private, invited
preview on staging.** Since the first version of this list, email
confirmation, admin two-step sign-in, the age check, automatic encrypted
backups and CI have been built; what remains is almost entirely accounts,
keys and legal decisions. The code-side security and reliability work is in good
shape (0 open findings in 55 attacks, 0 load-test errors). What blocks a public
launch is mostly outside the code: legal identity, age rules, email, hosting,
keys and the hero video licence. Each is listed below with who does it.

Legend: **You** = needs the founder (decision, account, payment or legal);
**Code** = engineering work; ✅ = done in this release.

## P0: must be done before a public launch

| # | Task | Who | Notes |
|---|---|---|---|
| 1 | Decide the legal entity and jurisdiction; fill `[LEGAL ENTITY NAME]`, `[REGISTERED ADDRESS]`, `[COMPANY NUMBER]`, `[CONTACT EMAIL]` and the policy placeholders (country, data-protection contact, hosting region, response time, liability cap, retention periods) | You + lawyer | 12 `FILL(...)` placeholders in `legal-content.py`; 4 in the footer |
| 2 | Confirm the **minimum age** (`MIN_AGE`, now 16) and whether a typed date of birth is enough | You + lawyer | ✅ Age check built (month and year, never stored); change the number with one setting |
| 3 | Legal review of privacy policy, terms and the "educational, not financial advice" wording for UAE (and UK if applicable) | Lawyer | Do not launch on self-written policies for a teen finance product |
| 4 | Replace or license the **hero video** (streamed from a CloudFront address that isn't Lumera's) | You | Or turn it off: the page works without it |
| 5 | Hosting: create the Render production service from `render.yaml`, a paid instance with a persistent disk | You | `DEPLOY.md` |
| 6 | Generate the production `DATA_ENCRYPTION_KEY` and store it in **two** places (Render secrets and a password manager) | You | Losing it makes every member's figures unreadable, including backups |
| 7 | Make the first admin with `node scripts/make-admin.js <email>` in Render's Shell, then set up two-step sign-in in the portal (an authenticator app on your phone) | You | ✅ Admin takeover fixed; ✅ admin two-step sign-in built and required in production |
| 8 | Domain + HTTPS on Render; set `PUBLIC_URL`, `COOKIE_SECURE=true`, `TRUST_PROXY=true`, `APP_ENV=production` | You | `DEPLOY.md` §3 |
| 9 | ✅ Fix admin takeover, deletion leftovers, 413, blocking hashing, sign-up race, portal escaping, slowloris, load queueing | Code | This release |
| 10 | ✅ Remove "AI" claims for features that are rule-based; correct the privacy page header | Code | This release |
| 11 | Off-site **backups**: create a Backblaze B2 account, a private bucket and an application key; set `B2_KEY_ID`, `B2_APPLICATION_KEY`, `B2_BUCKET_ID` in Render | You | ✅ Daily automatic backups and the encrypted B2 upload are built; they need the keys |
| 12 | Community moderation owner: who reads reports daily, and the response time | You | Portal has Reports and Hide & resolve |
| 13 | Run `LAUNCH.md` "launch day" checks on the real domain | You | Phone + laptop, three browsers |

## P1: strongly recommended before launch

| # | Task | Who | Notes |
|---|---|---|---|
| 14 | **Email** (Resend): domain verification (SPF/DKIM), `RESEND_API_KEY`, `MAIL_FROM` | You | Turns on password-reset emails **and** email confirmation at sign-up |
| 15 | ✅ **Email confirmation at sign-up**, same answer for new and existing addresses | Code | Built; switches on with #14 |
| 16 | ✅ Admin two-step sign-in (TOTP) | Code | Built; required in production |
| 17 | Uptime monitor on `/api/health` (Better Stack free tier or UptimeRobot) with phone alerts | You | 10 minutes to set up |
| 18 | Error tracking: Sentry free tier for the server and browser, PII scrubbing on | You + Code | Currently errors go to the server log and the portal's App errors tab |
| 19 | Independent penetration test (or a student-rate one from a university security society) | You | This audit is internal |
| 20 | Dependabot alerts on both repos, and make sure GitHub Actions is allowed so `.github/workflows/lumera-ci.yml` runs on every push | You | ✅ CI workflow written |
| 21 | Restore drill: restore a backup to staging and log in | You + Code | Untested backups are not backups |
| 22 | Parental-consent flow, if the minimum age chosen in #2 is below the local age of digital consent | Code + lawyer | Depends on #2 |

## P2: soon after launch

| # | Task | Notes |
|---|---|---|
| 23 | Strict CSP with hashes or nonces instead of `'unsafe-inline'` | Build change |
| 24 | Self-serve "download my data" and "delete account" already exist; add a retention job for error reports and closed feedback | Match the policy's retention periods |
| 25 | Privacy-friendly analytics (Plausible or PostHog with recording off), only after consent and a policy update | Currently there is none, which the policy says |
| 26 | Server-side "remember the device" and session list in Settings | Lets members sign out other devices |
| 27 | Accessibility audit with a screen-reader user | axe-core passes; real use is the test |

## P3: later

| # | Task | Notes |
|---|---|---|
| 28 | Postgres + Redis when one instance is not enough | Load test shows headroom for thousands |
| 29 | Connect a real AI model, only after the AI safety review (below) | |
| 30 | Pro/Premium payments (Stripe), with auto-renewal disclosures and easy cancel | ship-legal §5 |

## Policy updates the lawyer should make (not edited by us)

The legal text was left unchanged on purpose. These new facts need adding:
- Sign-up now asks for month and year of birth **only to check the minimum
  age**; it is not stored (only that the check passed).
- Email confirmation messages are sent through Resend once email is on.
- **Backblaze B2** becomes a processor once backups go off-site (encrypted
  copies; name the region you pick).
- Admin two-step sign-in stores an encrypted authenticator secret for admins.

## Privacy, compliance and younger users

Not legal advice. These are the questions a lawyer must answer, and what the
code already does.

**Laws likely to apply (confirm with a lawyer):**
- **UAE:** Federal Decree-Law No. 45 of 2021 on the Protection of Personal Data
  (PDPL) for onshore UAE. If the company sits in a free zone, that zone's own
  law may apply instead: the **DIFC** Data Protection Law (No. 5 of 2020) or the
  **ADGM** Data Protection Regulations 2021. Which one depends on where the
  company is registered, which is undecided (P0 #1).
- **UK** (if you accept UK members): UK GDPR, the Data Protection Act 2018 and
  the ICO's Age Appropriate Design Code (Children's Code), which applies to
  services likely to be used by under-18s.
- **Financial promotions:** educational content about investing can still
  count as a financial promotion in some places (e.g. UK FCA rules); a lawyer
  should check the Atlas and investing pages before launch.

**What the code already does (verified):**
- Collects only what the features need; figures encrypted at rest.
- No analytics, ad pixels, tag managers or session recording; fonts self-hosted.
- One cookie (session); third-party video and translation can be switched off.
- In-app export (everything held about the member) and account deletion that
  removes their rows, now including feedback.
- Policies name the third parties that receive data (hosting, email,
  translation, CloudFront, logo services).

**Gaps for younger users:**
- ✅ Age check at sign-up (16 until confirmed, P0 #2); no parental consent flow (P1 #22), only needed if the age goes below the local age of digital consent.
- Community lets members post publicly to other members: needs a named
  moderator and response time (P0 #12) and, for under-18s, consider turning
  community off or limiting it to listed-only profiles.
- Marketing email does not exist yet; when it does, opt-in only, unticked,
  separate from terms, with one-click unsubscribe.

## Deployment readiness

| Area | State |
|---|---|
| Environments | ✅ staging and production defined separately in `render.yaml` (own disks, keys, flags) |
| Secrets | ✅ none in the repo; `DATA_ENCRYPTION_KEY` required in production; names in `TECHNICAL.md` |
| Build | ✅ `npm run build` reproduces `public/` exactly; `npm run check` guards it |
| HTTPS + headers | ✅ HSTS, CSP, frame, referrer, permissions, COOP headers from the server |
| Rollback | Render rollback to the previous deploy; migrations only move forward |
| Migrations | ✅ run on start, recorded, transactional; never run against production by hand |
| Backups | ✅ automatic daily + **Back up now** in the portal; encrypted off-site copy ✅ built, needs B2 keys (P0 #11) |
| Monitoring | Health endpoint ✅; uptime and error tracking ❌ (P1 #17, #18) |
| Disaster recovery | Restore steps in `BACKEND.md`; drill not done (P1 #21) |
| Dependencies | ✅ server has none; build tools have 0 known vulnerabilities (`npm audit`) |
