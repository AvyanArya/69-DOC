---
name: ship-secure
description: Security checklist before launch: RLS, secrets, storage, auth in every route, webhooks, AI spend limits, fake packages, patches, DDoS resilience, and common attacks. Use before deploying, when adding auth, payments, AI, a database or uploads, or when asked if an app is secure.
---

# Ship secure

Go through every item that applies, fix what fails, and report pass / fixed / not applicable
for each. Examples use Supabase, Next.js and Stripe; the same checks apply to any stack.

## Data

1. **Row-level security on every table.** In Supabase, `alter table … enable row level
   security;` on all tables, with policies like `using (auth.uid() = user_id)` for reads and
   `with check (auth.uid() = user_id)` for writes. A table with RLS off is readable by anyone
   with the public anon key, which ships in the browser.
2. **Lock down file storage.** Buckets private by default; storage policies scoped to the
   owner's folder (`(storage.foldername(name))[1] = auth.uid()::text`); signed URLs with
   short expiry for private files; check file type and size on upload.
3. **Users can't edit their own role, credits, plan or balance.** Keep those columns out of
   anything the client can update: a separate table with no client write policy, or
   column privileges (`revoke update (role, credits) on profiles from authenticated`).
   Change them only on the server, after verifying the action that earns them.

## Secrets

4. **Secret keys never in browser code.** Only public keys may use `NEXT_PUBLIC_` (or
   `VITE_`) prefixes. Service-role keys, Stripe secret keys and AI API keys stay
   server-side. Search the built client bundle for `sk_`, `service_role`, `-----BEGIN`.
5. **Leaked a key? Rotate it.** Deleting it from the code isn't enough: it's in git history,
   caches and forks. Revoke and reissue at the provider, update env vars, then remove it from
   history if needed. Keep `.env` in `.gitignore`; commit `.env.example` with placeholders
   only.

## Server

6. **Check auth inside every server action and API route**, not only in middleware or the
   UI: get the user from the session on the server, then check they own the resource
   they're touching. Never trust a `userId` sent by the client.
7. **Verify every Stripe webhook signature** with
   `stripe.webhooks.constructEvent(rawBody, sig, webhookSecret)` on the raw body. Grant
   paid features from verified webhook events, never from a client redirect like
   `?success=true`. Handle duplicate events idempotently.
8. **Rate-limit AI calls and cap the spend.** Per-user rate limits (e.g. N requests a
   minute), a per-user daily quota, a max-tokens limit on each call, and a hard monthly
   budget alert/limit at the provider. Require login before any paid API call.

## Dependencies

9. **Check every package Claude installs is real.** AI can invent package names, and
   attackers register them ("slopsquatting"). Before installing: does it exist on the
   registry, is it the well-known one (downloads, repo, maintainer), is the spelling exact?
   Commit the lockfile.
10. **Patch the framework the day a security fix drops.** Watch Next.js (and other core
    dependencies') security advisories; `npm audit`; turn on Dependabot or Renovate.

## Common attacks and their fixes

From a list of 20 ways AI-built apps get hacked. Check each that applies.

| Attack | Fix |
| --- | --- |
| Next.js middleware bypass (a crafted `x-middleware-subrequest` header skipped auth; CVE-2025-29927) | Patch Next.js; re-check auth in each route/action (item 6), never in middleware alone |
| Exposed `.git` folder | Deploy only build output; block `/.git` and other dotfiles at the server/CDN |
| Public storage buckets | Item 2 |
| Price sent from the browser | Look up prices and recalculate totals on the server; never trust client amounts |
| Credential stuffing | Rate-limit and slow down logins per account and IP; reject breached passwords; offer MFA; CAPTCHA after failures |
| Open database | Item 1; databases (Postgres, Mongo, Redis, Elastic) never on a public port without auth; firewall to the app only |
| Compromised third-party script (polyfill.io) | Self-host scripts or pin with Subresource Integrity; Content-Security-Policy `script-src` allowlist |
| SMS pumping (fake OTP texts billed to you) | Rate-limit SMS per number/IP, allowlist countries, CAPTCHA before sending, enable the provider's fraud guard |
| Prompt injection | Treat model output and fetched content as untrusted; least-privilege tools; human approval for actions; no secrets in prompts |
| Weak JWT secret | 256-bit random secret (or asymmetric keys); reject `alg: none`; short expiry |
| Race conditions (redeem a coupon or spend credits twice) | Atomic updates (`update … set credits = credits - 1 where credits > 0`), transactions, unique constraints, idempotency keys |
| Account pre-hijacking | Require email verification before an account works; link OAuth only to verified emails; end other sessions on verification |
| Subdomain takeover | Delete DNS records pointing at services you've removed (old Vercel, Heroku, S3, GitHub Pages) |
| SSRF (server fetches a URL the user gave) | Allowlist hosts; block private and link-local IPs incl. `169.254.169.254`; re-check after redirects; IMDSv2 on AWS |
| Path traversal | Never build file paths from user input; use IDs; resolve and confirm the path stays in the allowed directory |
| Password-reset poisoning | Build reset links from a configured base URL, never the request's `Host` header |
| Public source maps | Don't serve production source maps (upload them privately to your error tracker); nothing secret in client code anyway |
| Clickjacking | `Content-Security-Policy: frame-ancestors 'none'` (or `X-Frame-Options: DENY`) |
| Open redirect (`?next=https://evil.com`) | Only allow relative paths or an allowlist of destinations |

### More gaps AI-built apps leave open

| Gap | Fix |
| --- | --- |
| Change `/orders/123` to `/orders/124` and see someone else's data (IDOR) | Every read/write checks the record belongs to the session user (item 6, RLS); prefer unguessable IDs (UUIDs) too, but never rely on them alone |
| Admin page at `/admin` protected only by being hidden | Server-side role check on every admin route and API; no admin keys or role checks in browser code; MFA for admins |
| Anyone can sign up as admin | Roles assigned only by the server or an existing admin, never from sign-up input (item 3) |
| Test accounts and default passwords (`test@…` / `123`) left live | Delete them before launch; seed data only in dev; no default credentials |
| Passwords stored in plain text | Use the auth provider, or hash with argon2id/bcrypt; never log or email passwords |
| Code copied from the internet or AI that nobody read | Read and understand anything security-relevant before merging (auth, payments, uploads, SQL); run `/code-review` |
| Forgotten pages, old API routes, preview deployments still online | List every route and deployment; delete what's unused; protect preview URLs |
| File uploads accept anything | Allowlist types by content (not just extension), cap size, store outside the web root, serve with `Content-Disposition`, scan if users share files |
| Trusting whatever's typed into a box | Validate every input on the server (zod); parameterized queries; escape output |
| No backups | Automatic daily database backups with point-in-time recovery; test a restore once |
| You'd never know you were hacked | Log sign-ins, admin actions, payment events and errors; alerts on spikes and failed logins; error tracking |

## DDoS resilience

No site is immune; the goal is that floods hit infrastructure built to absorb them, the
app degrades gracefully, and an attack can't run up the bill ("denial of wallet").

1. **Put everything behind a CDN/edge network** with DDoS protection: Cloudflare (free plan
   includes unmetered DDoS mitigation), or host on Vercel, Netlify, GitHub Pages or
   Cloudflare Pages, which sit behind one already. Static pages served from the edge
   are the hardest thing to knock over.
2. **Hide and lock the origin**: the server's real IP isn't in DNS, old records or email
   headers; the firewall only accepts traffic from the CDN's IP ranges (or use Cloudflare
   Tunnel). Otherwise attackers skip the CDN.
3. **Cache aggressively**: static assets with long `Cache-Control` and hashed filenames;
   cache public pages and GET API responses at the edge (`s-maxage`,
   `stale-while-revalidate`) so most requests never reach the server.
4. **Rate-limit at two layers**: edge rules per IP/path (e.g. login, sign-up, search, API),
   and in the app per user/API key/IP with `429` + `Retry-After`. Tighter limits on
   expensive endpoints.
5. **Protect expensive endpoints** (AI calls, search, exports, image processing, SMS,
   email, login): require sign-in, add a CAPTCHA/Turnstile where anonymous, queue heavy
   work, cap per-user daily usage (item 8).
6. **Bot and WAF rules**: block known-bad bots, challenge suspicious traffic, geo or ASN
   rules if traffic should only come from certain places; keep an "under attack" mode
   ready to switch on.
7. **Bound every request**: max body size, request and DB query timeouts, pagination
   limits, connection limits; no endpoint that does unbounded work for one request.
8. **Cap the bill**: hard spending limits and budget alerts on hosting, serverless,
   database and every paid API; autoscaling with a maximum, not unlimited.
9. **Monitor and alert**: uptime checks, alerts on traffic and error spikes, edge analytics
   to see who's hitting what.
10. **Have a runbook**: who turns on "under attack" mode, how to tighten rate limits, how
    to switch the site to a static fallback, and the provider's support contact.

For a static site plus a small API: the static part is mostly covered by the host's CDN;
spend the effort on items 2, 4, 5 and 8 for the API.

## Before shipping

11. **Run your platform's checks**: Supabase → Advisors → Security Advisor (and Performance);
    fix every error-level item.
12. **Run `/security-review`** on the branch, and fix what it finds before deploying.

Also worth a minute: HTTPS only; secure, `httpOnly`, `sameSite` cookies; validate all input
on the server (e.g. zod); no detailed error messages or stack traces to users.
