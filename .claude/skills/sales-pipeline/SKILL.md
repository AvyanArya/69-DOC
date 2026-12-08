---
name: sales-pipeline
description: Small B2B sales pipeline: ideal customer, qualified leads, personal emails the user approves, reply triage, follow-ups, tracker. Use to find customers or leads, do outreach, or track a pipeline.
---

# Sales pipeline

Claude researches, drafts and tracks. **The user approves every email before it goes out**:
this is not an optional setting. For web-design prospects, use `redesign-pitch` for the
pitch itself.

## 1. Ideal customer profile (ICP)

Start from `marketing/product.md` if it exists. Ask for, then write down in
`pipeline/icp.md`: what's sold and its price; the buyer (industry,
size, location, role); the trigger that makes them need it now; disqualifiers. Keep it to
10 lines.

## 2. Find and qualify

- Sources: official APIs (Google Places, company registries), the user's own lists or CRM
  exports, public company websites. No scraping that breaks a site's terms, no bought lists.
- For each business, read its website and score 1–5 against the ICP, with one-line evidence
  ("hiring 3 receptionists → busy front desk"). Keep 4s and 5s only.
- Find a published business contact (info@, a named role on the site). Don't guess or
  enumerate personal emails.

## 3. Draft outreach

- One email per prospect, ≤ 120 words: a specific observation from their site, the one
  problem it suggests, what the user offers, one small ask.
- Sender's real name and business, physical address where the law requires it, and a plain
  opt-out line ("Not relevant? Reply 'no' and I won't write again.").
- Save as drafts (Gmail connector `create_draft` when connected, or `pipeline/drafts/`).
  Never send. List the drafts for the user to review, edit and send.

## 4. Replies and follow-ups

- Read only the threads that belong to the pipeline. Classify each reply: interested /
  question / not now / no / out of office.
- Interested or question → draft a reply that answers and proposes a time.
  No → mark do-not-contact; never email again. Not now → follow-up date in 60–90 days.
- No reply → one follow-up after 4–7 days, then stop.

## 5. Track

`pipeline/leads.csv` (or a shared artifact table): business, contact, ICP score, evidence,
stage (found / drafted / sent / replied / meeting / won / lost / do-not-contact), last
action, next action and date. Summarize the funnel counts at the top of each update.

## 6. Run on a schedule (optional)

With `/loop` or a scheduled task, each check: read new replies → classify → draft responses
→ queue follow-ups due today → update the tracker → report only what needs the user's
approval. A check every 15 minutes is plenty during work hours; daily is fine otherwise.

## Limits

Respect anti-spam law (CAN-SPAM, GDPR/PECR, CASL): business contacts only, honest subject
lines, honour opt-outs immediately. Keep volume human (tens per day, not thousands).
