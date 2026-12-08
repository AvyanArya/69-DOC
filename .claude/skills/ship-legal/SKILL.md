---
name: ship-legal
description: Legal checklist before launch: privacy/terms/refund/cookie policies, consent, honest claims, trials and cancelling, accessibility, kids' data, AI disclosure, licences, data deletion. Use before launching, charging money, or adding sign-up, email, cookies, AI or user data.
---

# Ship legal

Not legal advice. Laws differ by country (GDPR in the EU/UK, CCPA/CPRA in California, COPPA
for children in the US, accessibility laws like the ADA and the European Accessibility Act).
Generate drafts that match what the app *actually* does, flag anything that needs a
lawyer, and say so once. Report each item as pass / fixed / not applicable.

Why it matters: penalties are usually counted per user or per violation, so they add up
fast. Rough 2025 figures, adjusted yearly: CCPA about $2,600 per violation, about $8,000 if
intentional or if it involves minors' data; FTC civil penalties about $53,000 per violation
(fake reviews, hard-to-cancel subscriptions); plus refunds of every dollar charged under an
unlawful auto-renewal.

## 1. Know your data first

Before writing any policy, list what the app collects, why, where it's stored, who it's
shared with (every third-party service and SDK), and how long it's kept. Read the code: forms,
database schema, analytics, auth, payments, error tracking, email, ads.

## 2. Policies (linked in the footer and at sign-up/checkout)

- **Privacy policy**: built from the data map above: what, why, legal basis, sharing,
  retention, user rights, contact. It must say you collect each kind of data you collect,
  **name every third party** data goes to (hosting, analytics, payments, email, error
  tracking), and **say whether you use AI**, which AI providers process user data, and
  whether that data trains models.
- **Terms of service**: acceptable use, accounts, payments, termination, liability limits,
  governing law.
- **Refund policy** if anything is sold: what's refundable, how, and how fast. Must match
  what Stripe/App Store settings and support actually do.
- **Cookie policy**: each cookie/tracker, its purpose and lifetime.

## 3. Consent

- **Cookie banner** where required (EU/UK): non-essential cookies and analytics load only
  after opt-in; "Reject" as easy as "Accept"; consent stored and changeable.
- **Forms**: no pre-ticked boxes for marketing; separate consent for marketing from terms;
  say what each field is for.

- **Biometrics** (face scans, face filters that map faces, fingerprints, voiceprints): get
  explicit written consent first, say what's collected, why and for how long, and delete
  it on schedule. Illinois' BIPA allows $1,000 per person ($5,000 if reckless); Texas,
  Washington and the GDPR also restrict it. Prefer processing on the device and storing
  nothing.

## 4. Collect less

- Remove fields and tracking you don't use. Less data, less risk.
- **Audit third-party SDKs and scripts**: what each sends where; remove unused ones; list
  the rest in the privacy policy.
- **Self-host fonts and scripts** instead of loading them from Google Fonts or other
  third-party CDNs: each request sends the visitor's IP address to that company, and EU
  courts have fined sites for it. Same for embedded videos, maps and widgets: load them
  only after consent, or use privacy-friendly versions (e.g. click-to-load embeds).
- **Session replay** (PostHog, Hotjar, Clarity, LogRocket) that records keystrokes can count
  as wiretapping under California law, with per-session damages: turn it off, or mask all
  inputs and text by default, and only record after explicit consent.

## 5. Be honest (consumer-protection law)

- **No dark patterns**: easy cancel (as easy as sign-up), no confirm-shaming, no sneaking
  items into carts, no fake countdown timers or fake scarcity.
- **No hidden fees**: the full price, including fees, shown before checkout.
- **Cancelling takes no more steps than signing up**, online, without a call or a
  retention maze.
- **Auto-renewal terms next to the pay button**: price, billing interval, that it renews
  until cancelled, and how to cancel, right beside the button, plus a checkbox or clear
  consent; confirm by email. Under California's auto-renewal law, renewals charged without
  this can count as unconditional gifts you must refund.
- **Free trials that turn into paid plans**: state the price, the date of the first charge
  and how to cancel before sign-up; get clear consent; email a reminder a few days before
  the first charge (required in several US states and for annual renewals).
- **No fake reviews or testimonials**; label paid or incentivised ones.
- **No unsupported claims** ("#1", "10x faster", health or earnings claims) without
  evidence (see `unslop` on made-up stats).

## 6. Accessibility

- Alt text on meaningful images (`alt=""` on decorative ones).
- Text contrast ≥ 4.5:1 (3:1 for large text and UI components).
- Everything works by keyboard, with a visible focus ring and logical order; labels on all
  inputs. See `ui-craft`.

## 7. Business details

Legal business name, contact email, and address where the law requires it (e.g. EU/UK
imprint rules, emails under CAN-SPAM), in the footer or an "About/Contact" page.

## 8. Age and children's data

- Ask for age where the service isn't for children, and block or adapt below the minimum
  age (13 in the US under COPPA; 13–16 in the EU depending on the country).
- If you knowingly collect data from children, you need verifiable parental consent and
  stricter handling. Strongly prefer not collecting it; get legal advice if you must.

## 9. Email

Every marketing email has a working one-click unsubscribe, honoured promptly, plus the
sender's identity and postal address. Transactional emails (receipts, resets) stay
separate.

**Text messages (SMS/WhatsApp)**: marketing texts need prior express written consent
(an unticked opt-in checkbox with clear wording), honour STOP immediately, and respect
quiet hours. In the US the TCPA allows $500 per text, $1,500 if wilful. One-time login
codes are transactional, but still rate-limit them (`ship-secure`).

## 10. Licences

Fonts, images, icons, music, video and code are licensed for this use (commercial, web,
app). Keep the licence files or links; credit where the licence asks. Don't use assets
scraped from other sites.

**If users can upload or post content** (photos, posts, files): register a DMCA designated
agent with the US Copyright Office (a few dollars online, renew every 3 years), publish a
takedown contact and process, act on notices promptly, and have a repeat-infringer policy.
Without it you lose "safe harbour" and can be liable for what users post, with statutory
damages up to $150,000 per work. Outside the US, follow the local notice-and-takedown
rules (e.g. the EU Digital Services Act).

## 11. Data rights

A clear way to request data export and **account/data deletion** (a settings button or a
documented email), that deletes from the database, backups on rotation, and third parties
where possible. App stores require in-app account deletion for apps with sign-up.

**Do what the policy promises.** If it says uploads are deleted after processing or after N
days, a scheduled job must actually delete them, including from storage buckets and backups;
test it. Storage buckets holding user files are private (see `ship-secure`).

## 12. AI features

- Tell users when they're talking to or getting results from AI.
- **Chatbots and AI companions need a self-harm and crisis response**: detect messages about
  suicide, self-harm or abuse; respond with care and the relevant crisis line (988 in the
  US, Samaritans 116 123 in the UK, or local equivalents); don't continue the harmful topic;
  log it for review. Several US states now require this, with per-violation penalties,
  and it matters most for apps used by under-18s.
- Don't present AI output as professional advice (medical, legal, financial) without a
  clear note and a route to a real professional.
- **You're bound by what your chatbot says.** A court made Air Canada honour a refund
  policy its chatbot invented. Ground support bots in your real policies (retrieve from
  the actual pages), tell them to say "I don't know, here's how to reach us" rather than
  guess, never let them promise refunds, prices or exceptions, and review their logs.
