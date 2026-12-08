---
name: marketing
description: Marketing from one shared product context: SEO audit, homepage copy, email, ads, pricing, and a marketing-council debate. Use for marketing, SEO, landing copy, conversion, ads, launch plans, pricing or positioning.
---

# Marketing

Claude drafts and recommends; nothing goes live without the user's approval.

## 0. Product context first (every task reads it)

If `marketing/product.md` doesn't exist, create it by asking (one question at a time, see
`grill-me`) and reading the user's site:
- what it is, price, how it's bought;
- the customer: who, their problem in their words, what they use today;
- the pitch in one sentence, and 3 proof points (numbers, testimonials, features);
- competitors and how this differs;
- brand voice (3 adjectives, words to avoid); goal for the next 90 days.
Keep it under one page. Every other task, and `sales-pipeline`, `idea-test` and
`redesign-pitch`, start from it. Update it when facts change.

Before designing a page, email, ad, post or deck, look at real examples first: see the
galleries in `ui-craft` → References (Land-book, Really Good Emails, Adfolio, Deck Gallery…).
Every shared page also needs a link-preview image (Open Graph): title, one visual, brand.

## Tasks

**SEO audit** — why the site isn't ranking. Check: indexability (robots, sitemap, canonical,
noindex), titles and meta descriptions per page, one H1, page speed and Core Web Vitals,
mobile, internal links, thin or duplicate pages, structured data, and whether any page targets
what customers actually search (query + intent). Output: top 10 fixes ranked by impact ÷
effort, with the exact change. Also check:
- **Text is in the HTML**, not only rendered by JavaScript: view the raw HTML (`curl`), and
  pre-render or server-render pages that matter.
- **Every link is a real `<a href="…">`**, not a click handler on a `div`.
- **Real 404 status** for missing pages (not a 200 "not found" page); one URL per page
  with redirects for duplicates (www/non-www, trailing slash, http).
- **Same content on mobile and desktop** (Google indexes the mobile version).
- **Real alt text** on meaningful images.
- **Google Search Console** set up, sitemap submitted, coverage errors read and fixed.
- **AI-written pages fact-checked** and edited (`humanizer`); thin or wrong content hurts
  rankings and trust.
- **Local businesses**: claim and complete the Google Business Profile.

**Homepage / landing rewrite (conversion)** — above the fold: who it's for, the outcome, one
primary call to action, proof. Then: the problem, how it works in 3 steps, objections
answered, social proof, pricing or next step, repeated CTA. Use the customer's words from the
product context. Apply `humanizer`; for layout apply `ui-craft`. Deliver copy plus what to
measure (one primary conversion).

**Find the leak first** — before rewriting anything, look at the funnel in the product's
analytics (PostHog, Plausible, GA): which page or step loses the most people? Fix that
step, measure again.

**Email** — for cold outreach use `sales-pipeline`. For a list: welcome sequence (3–5
emails), launch, and win-back; one idea and one CTA per email, subject lines to A/B test.

**Ads** — channel choice from where the customer already is; 3 angles × 2 creatives; a
small test budget with a kill rule set in advance (e.g. pause anything above 2× target cost
per acquisition after N clicks); weekly keep/kill review.

**Pricing** — anchor on the customer's alternative and its cost, not on our costs. Suggest
2–3 tiers or a single price with a reason, and test it (`idea-test`, then a real pre-order
page).

**Hooks** (first 1–3 seconds of a video, first line of a post):
1. **Context first**: say what it's about in the first line, and say it, show it and write
   it (voice, visuals, on-screen text) at once.
2. **Lean**: make them curious in a direction with shock, a pain point, or proof.
3. **Snapback**: then pull the other way with a contrarian turn ("…but that's not why").
- Check each hook sentence has a **subject** (who), an **action**, an **objective** (the
  result) and **contrast** (versus where they started): "I [did X] and got [result],
  without [usual cost]".
- Test: read the hook alone. Unclear or not curious → rewrite. Ignore "scientifically
  unskippable" claims; test hooks against each other instead.

**Content strategy**:
- Make **application** content (live builds, case studies, "what I'd do if…" scenarios)
  and tactical how-tos on new topics; skip "eduslop" (lists with no opinion or use).
- Build a **visual moat** in six layers so posts are recognisable: you as the character,
  your set, the visuals you choose, layout and how fast you switch, branding and type,
  motion effects. For videos, hand the hook and style to `code-film`.

## Marketing council

For a decision ("should we lower the price?", "TikTok or Google ads?"), run a short debate
among 4–5 distinct viewpoints, e.g. a direct-response copywriter, a brand strategist, a
performance-ads buyer, an SEO lead, and a skeptical CFO. Each gives a position in ≤ 3
sentences grounded in the product context; then one round of rebuttals; then a synthesis:
the recommendation, where they disagreed, and the cheapest test that would settle it. These
are perspectives, not real experts; say so.
