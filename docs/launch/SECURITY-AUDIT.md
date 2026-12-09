# Lumera security audit (Deliverable C)

**Scope.** The launch-candidate branch: the Node server and API, the member app,
the website and the admin portal. **Method.** Code review against OWASP Top 10
(2021), OWASP API Security Top 10 (2023) and the relevant OWASP ASVS L1/L2
controls, plus adversarial tests run against a throwaway local server with
production settings and made-up accounts (`node security/pentest.js`). Nothing
was run against production, the live GitHub Pages site or any third party.

**What this is not.** It is a thorough internal review by the build team, not
an independent penetration test. Automated checks passing does not make Lumera
"secure"; before handling real members at scale, commission an external test
(see the launch checklist, P1).

## Summary

| | Count |
|---|---|
| Attacks run in the final pass | 60 |
| Blocked | 58 |
| Partial (limited, not closed) | 1 (sign-up enumeration, only while email is off; closed once email is on) |
| Informational | 1 (portal page itself is public; all its data is server-protected) |
| Open vulnerabilities | **0** |
| Findings fixed in this release | 10, plus 3 protections added (table below) |

The full per-attack table with evidence is generated into
[`pentest-results.md`](pentest-results.md) on every run.

## AI-specific tests

Lumera has **no AI model**: the assistant ("Lumi"), Financial Twin and
recommendations are rule-based code running on the member's own figures. Prompt
injection, jailbreaks, system-prompt extraction and token-cost abuse therefore
do not apply and were **not tested** (there is nothing to test). Instead:

- Marketing and app copy were checked for claims of AI that does not exist.
  Fixed in this release: "AI Financial Twin", "AI Assistant", "AI
  recommendations", "AI-powered guidance" and "Receive AI insights" now describe
  what the features really are. "Coming soon" Pro features that mention an AI
  coach are future plans and stay labelled as such.
- The assistant page already says it uses built-in rules and is educational,
  not advice.
- **Before a model is connected**, the AI review in the launch checklist (P0 for
  that feature) must be done: server-side context limited to the signed-in
  member, no tools without server checks, per-member spend caps, a crisis
  response for self-harm messages, and the educational-not-advice framing.

## Findings

| ID | Finding | Severity | Component | Status | Retest |
|---|---|---|---|---|---|
| F-01 | **Admin takeover.** Any address in `ADMIN_EMAILS` became admin on sign-up; with no email verification, whoever registered the founder's address first owned the portal. | High | `POST /api/auth/signup`, log-in | **Fixed**: admin only via `scripts/make-admin.js` on the server or an existing admin; `ADMIN_EMAILS` ignored with a warning | B1 blocked; `launch.test.js` F-01 ×3 |
| F-02 | Account deletion left the member's feedback and the contact email they typed. | Medium | `DELETE /api/me` | **Fixed**: feedback deleted in the same transaction; export now includes feedback | E1 blocked; F-02 test |
| F-03 | Sign-up says when an email already has an account. | Medium | `POST /api/auth/signup` | **Fixed when email is on**: sign-up answers the same for every address and emails the owner; while email is off, answered at most 5×/network/hour | A6 partial (email off); launch.test "F-03 closed" (email on) |
| F-04 | Oversized bodies reset the connection instead of a 413. | Low | request body reader | **Fixed**: clean 413 (also checks `Content-Length` up front) | D9, D14 blocked; F-04 test |
| F-05 | `scryptSync` blocked every request while a password was hashed. | Medium (availability) | password hashing | **Fixed**: async scrypt with a capped queue and a 12-thread pool | F-05 test; load test |
| F-06 | Two simultaneous sign-ups for one email gave a 500 (found by this audit; made more likely by F-05's fix). | Low | sign-up | **Fixed**: the unique-index race returns 409 | A18 blocked |
| F-07 | Admin portal `escapeHtml` did not escape `'`; 17 `onclick` handlers built JS strings from ids. | Low (admin-to-admin) | `admin-portal.html` | **Fixed**: `'` escaped; ids passed through `jsArg()` (JSON + HTML escape) | C8 blocked |
| F-08 | Stalled connections (slowloris) were checked only every 30 s. | Low | `server/index.js` | **Fixed**: checked every 5 s; 408 at ~19 s | D15 blocked |
| F-09 | Under sign-up load, file reads queued behind hashing (home page 318 ms median). | Low (availability) | thread pool | **Fixed**: 16 ms median under the same load | load test |
| F-10 | Privacy page header said figures stay in the browser and there is no server; figures are stored, encrypted, on the server. | Medium (legal/trust) | `privacy.html` header | **Fixed**: header now matches the policy text (policy body unchanged) | manual |

### Protections added after the first report

| ID | Protection | Tests |
|---|---|---|
| P-01 | **Email confirmation** at sign-up (on once Resend is configured): single-use 24-hour links, no session until confirmed | launch.test "VERIFY"; `scripts/qa/verify-flow-check.js` |
| P-02 | **Two-step sign-in for admins** (TOTP), required in production; secret encrypted; codes rate limited and single use; server-side reset for a lost phone | launch.test "2FA" and RFC 6238 vector; pentest B11–B15; `scripts/qa/admin-2fa-check.js` |
| P-03 | **Age check** at sign-up (`MIN_AGE`, default 16), birth date never stored | launch.test "AGE"; e2e "sign-up refuses someone under the minimum age" |

### Reproduction notes (fixed findings)

- **F-01.** Before: with `ADMIN_EMAILS=founder@x`, `POST /api/auth/signup
  {email: founder@x, …}` → `role: admin`, `GET /api/admin/overview` → 200.
  After: `role: user`, overview → 403, also after a fresh log-in.
- **F-02.** Before: sign up, `POST /api/feedback {contact: personal@x}`,
  `DELETE /api/me`; the feedback row and contact remained with `user_id NULL`.
  After: zero rows.
- **F-06.** Two `POST /api/auth/signup` for one new email at the same moment →
  `201, 500`. After: `201, 409`.

## What was tested and blocked

Summarised by area (60 checks; see `pentest-results.md` for evidence):

- **Authentication (19):** brute force from one and many addresses, forged
  `X-Forwarded-For`, log-in and reset enumeration, weak/common passwords,
  session fixation, reuse after logout, forged and expired sessions, reset-email
  spam, invented reset tokens, reset links in production logs, Host-header
  poisoning of reset links, cookie flags, email capitals/spaces, double-submit
  sign-up, disabled accounts.
- **Authorisation (15):** admin takeover, two-step sign-in (admin API before setup, password alone, code brute force, code replay, secret at rest), mass assignment of role, IDOR on
  figures and export, deleting others' posts and replies, overwriting others'
  goals, admin API as member and anonymous, self-promotion, emails or hashes in
  the feed/directory, minimal account fields.
- **Injection (8):** SQL injection in log-in, search and filters; `javascript:`
  links; malformed JSON; prototype pollution through saved state; stored XSS in
  posts, names and headlines as seen by another member in the real app, and in
  the admin portal's feedback, posts and members tabs.
- **API and infrastructure (15):** CSRF (missing header, foreign Origin), CORS,
  sensitive files and path traversal, debug endpoints and secrets in config,
  security headers, version banner, verbose errors, oversized bodies, odd HTTP
  methods, crash-report flooding, open redirects, mass account creation,
  oversized saved state, slowloris.
- **Privacy (3):** deletion leaves nothing behind, figures unreadable in the
  database file, no emails/passwords/cookies in request logs.

## Remaining risks

| Risk | Severity | Why it remains | Plan |
|---|---|---|---|
| Sign-up reveals registered emails (5/h per network) | Low | Only while email is off | Closes when Resend is configured (built) |
| Accounts can use someone else's address | Low | Only while email is off | Closes when Resend is configured (built) |
| Self-declared age | Medium | A month and year of birth can be typed wrong on purpose | Lawyer to confirm if stronger age assurance is needed |
| CSP allows `'unsafe-inline'` scripts | Low–Medium | The build inlines scripts | P2: hashes/nonces in the build |
| In-memory rate limits reset on restart and do not span instances | Low | Single instance by design | P3 with Redis when scaling out |
| Admin portal HTML is publicly downloadable | Info | Contains no data or secrets; every API is server-checked | Optional: serve it only to admins |
| `npm audit` covers build-time tools only | Info | The server has no runtime dependencies | Keep Dependabot on |
| Hero video streamed from a CloudFront address that isn't Lumera's | Medium (legal) | Licence and hosting not ours | P0: replace or license (LAUNCH.md) |
| No independent penetration test | Medium | Internal review only | P1 before public launch |
