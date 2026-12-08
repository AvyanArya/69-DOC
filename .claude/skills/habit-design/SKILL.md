---
name: habit-design
description: Use behavioural psychology (progress, framing, social proof, habits, rewards) to help users build habits and finish what they came for, with a line not to cross for each. Use for onboarding, retention, streaks, notifications, pricing pages and engagement features.
---

# Habit design (ethical behavioural design)

The test for every technique: **does it help the user do something they already want to
do?** If it works by making them act against their own interest (spend more, stay longer,
share more data than they meant to), don't ship it. Apps for under-18s get the strictest
reading: the UK Children's Code and EU rules ban nudges that work against children's
interests, and consumer law bans dark patterns for everyone (`ship-legal`).

| Principle | Helpful use | Don't cross |
| --- | --- | --- |
| **Endowed progress** (a head start helps people finish) | Onboarding checklist that starts with step 1 already done ("account created ✓") | Fake progress that isn't real |
| **IKEA effect** (we value what we helped build) | Let users set up and personalise their plan, dashboard or goal | Making setup longer than needed |
| **Identity-based habits** | "You're someone who checks in monthly", badges for real behaviour | Shaming people who stop |
| **Fresh start effect** | Prompt new goals on Mondays, the 1st of the month, New Year, birthdays | Spamming every date |
| **Loading the trigger** | Let users pick their own reminder time; respect quiet hours | Default-on notifications, guilt messages |
| **Framing** | Show cost per month *and* per year honestly ("£4/month · £48/year") | Hiding the yearly total |
| **Price anchoring** | Show the real plans side by side, most popular marked honestly | Invented "was £99" prices |
| **Decoy effect** | — (rarely helpful) | Adding a deliberately bad plan to push another |
| **Social proof** | Real, recent numbers and named testimonials | Fake counts or reviews (illegal) |
| **Social currency** | Make results worth sharing (a nice summary card), opt-in | Auto-posting, contact-list mining |
| **Status** | Personal bests, progress against your own goal | Public leaderboards for minors or for money |
| **Reciprocity** | Give real value free first (a useful report, a template) | "Free" that silently becomes paid |
| **Commitment and consistency** | Small first step ("save £5 this week") that grows | Locking people in, hard cancellation |
| **Curiosity gap** | Honest teasers ("your report is ready") | Clickbait notifications |
| **Variable reward** | Occasional surprise insights or celebrations | Loot-box mechanics, random rewards for spending money (avoid entirely for under-18s) |
| **Loss aversion** | Show what a user keeps by continuing ("your 3 saved goals") | Streaks that punish a missed day; "you'll lose everything" on cancel |
| **FOMO / scarcity** | Real deadlines (an event date) stated plainly | Fake countdown timers or "only 2 left" |
| **Sunk cost** | — | Using past effort to keep people in something that no longer helps them |
| **Tamagotchi effect** | A mascot that reflects real progress and cheers people on | A pet that "dies" or guilts users for not opening the app |

## How to apply it

1. Write the user's real goal for the feature (e.g. "finish my first monthly money
   review").
2. Pick 2–3 principles from the helpful column that move people toward that goal. Fewer is
   better.
3. Check each against the right column and against `ship-legal` §5 (honesty) and §8 (age).
4. Measure the user's outcome (reviews completed, goals reached), not just time in app.
5. Give people control: snooze, mute, turn off streaks, easy cancel.

Streaks: allow a freeze or a grace day, never threaten loss, and let users hide them.
