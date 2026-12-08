---
name: recent-pulse
description: Research what people are saying about a topic in the last 30 days across Reddit, Hacker News, YouTube, X, forums and news, with dated links, themes and sentiment. Use for "what are people saying about X", trend checks, competitor or launch research.
---

# Recent pulse

Deeper than one web search: what real people said recently, with evidence.

## 1. Scope

Topic, time window (default 30 days), and why it matters (choosing a tool, a product
launch, competitor research, content ideas). List 5–10 search terms, including product
names, common misspellings and the problem in plain words.

## 2. Gather (dated sources only)

- **Reddit**: `https://www.reddit.com/search.json?q=TERM&sort=new&t=month` and the
  relevant subreddits; read top comments, not just titles.
- **Hacker News**: `https://hn.algolia.com/api/v1/search_by_date?query=TERM&tags=story`
  (filter `created_at_i` to the window), then the comment threads.
- **YouTube**: recent videos and their comments (titles and descriptions via
  `video-to-skill`'s script).
- **X/Twitter, TikTok, LinkedIn, forums, news**: web search with the date range; many
  of these block scripts, so cite what search results show and say what couldn't be read.
- **GitHub**: recent issues and discussions for tools.
Respect each site's terms and rate limits; use official or public JSON endpoints; no
logins or scraping behind walls.

## Big questions: run it as a team

For anything broader than one topic (a market, several competitors, a launch), the lead
agent coordinates and subagents search in parallel:
1. **Plan first, on disk**: write `research/plan.md` (question, sub-questions, sources,
   what "done" looks like) before any search, so the plan survives context compaction.
2. **Brief every subagent**: objective, output format, tools/sources to use, the time
   window, and a **"do not cover"** line naming the other subagents' areas, so two of
   them don't run the same searches.
3. **Run 3–5 at once**, one per sub-question or platform.
4. **Findings go to files**: each subagent writes `research/<topic>.md` (claims, quotes,
   links, dates) and returns only the path and a 3-line summary.
5. **Citation pass**: before the report ships, check every claim against its source link;
   drop or flag anything unsupported.
6. The lead reads the files and writes the report below.

If the `deep-research` skill is available, it follows the same pattern.

## 3. Report

- **Top themes** (3–7), each with how often it came up, 2–3 short quotes with links and
  dates, and the sentiment (positive / mixed / negative).
- **What changed** in the window (launches, price changes, controversies).
- **Who's saying it**: users, developers, creators, press.
- **Gaps and caveats**: platforms not reachable, small samples, likely astroturfing or
  promotional posts (like "comment LINK" videos), anything unverified.
- **So what**: 3 takeaways for the user's goal (feeds `marketing`, `idea-test`,
  `fundraise`).

Every claim links to a dated source. No source, no claim.
