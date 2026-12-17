# A signature piece for every page

Each page gets one illustrated, interactive piece that is about *that page's
job* and is drawn from the member's real figures, like the money home on the
dashboard and the collectible card on the Financial Twin. Same rules as
those: real numbers, a hover or tap hint, keyboard access, and no motion
under reduced motion.

## Already have one (8)

| Page | Signature |
|---|---|
| Dashboard | Money home (isometric house built part by part) |
| Financial Twin | Collectible personality card |
| Budget | Jars filling for Needs, Wants and Savings |
| Goals | Journey path with flags |
| Net worth | Balance scale (own vs owe) |
| Recommendations | Quest board |
| Emergency fund | Shield that thickens with months saved |
| Subscriptions | Shelf of subscription boxes |

## Phase 1: the live hub pages (7), built 17 Dec 2026

| Page | Signature | What makes it useful |
|---|---|---|
| Monthly review | **Till receipt** that prints your month line by line (income, then each category), with a torn-off total and a "Reviewed" stamp | Reads like a real receipt; tap a line to edit it |
| Benchmarks | **Race lanes**: each category is a running lane with the typical range marked by flags and you as a runner | Instantly shows which categories are ahead of or behind people like you |
| Wealth Simulator | **Postcard from future you**: a postcard dated 10 years ahead showing the projected figure, which redraws as you drag the habits | Makes the projection personal; the assumed return is printed as the stamp |
| Lumi / Chat history | **Lumi's notebook**: answers sit on Lumi's desk with a notepad that pins the figures Lumi used ("show your working") | Fits the review's honesty fixes: every answer shows its inputs |
| Community | **Corkboard** of pinned posts with polaroid avatars and string between connections | Warmer than a feed; tap a photo to jump to the post |
| Achievements | **Collectible binder**: badges as foil trading cards in binder pockets; locked ones as silhouettes with how to earn them | Extends the card idea you liked |
| Settings | **Your money passport**: profile as a passport with stamps for currency, language and region | Makes the boring page memorable; stamps are the actual settings |

## Phase 2: the four worlds, as each launches

| World | Page ideas |
|---|---|
| Leaf (learning) | Learn: a skill tree that grows leaves; Quiz: a flashcard deck; Habits: plant pots you water daily; Challenges: an arcade ticket strip; Glossary: a pocket dictionary |
| Atlas (markets) | Market: a weather map of sectors (sunny = up, rain = down); News: a folded front page; Invest: greenhouse beds for diversification; Exchanges: the globe (already there) |
| Shield (protection) | Debt: a mountain climb (avalanche vs snowball routes); Credit: a car-style gauge cluster; Insurance: an umbrella whose panels are your covers; Retirement: a tree that adds a ring each decade |
| Forge (careers) | Careers: a constellation of paths; Salary: a pay slip; Universities: a campus map with pins; CV lab: a typewriter page |

Built as components in `Lumera.html`: `MonthReceipt`, `RaceLanes`, `FuturePostcard`,
`LumiNotebook` (+ `lumiFigures`), `Corkboard`, the `.binder` styles on Badges, and
`MoneyPassport`. Each uses the member's own figures, has a hover or tap hint,
works with the keyboard, and does not move under reduced motion.
