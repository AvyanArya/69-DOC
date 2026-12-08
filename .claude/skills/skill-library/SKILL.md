---
name: skill-library
description: Show the user's skill library - every installed skill grouped by category - and recommend the ones that fit the current conversation, with an example prompt for each. Use when asked what skills exist, which skill to use, or "show my skills".
---

# Skill library

## 1. Gather the library

Run the lister (it reads project, personal and plugin skills; the descriptions only):

```bash
python3 -I .claude/skills/skill-library/scripts/list_skills.py           # table
python3 -I .claude/skills/skill-library/scripts/list_skills.py --json    # for sorting
```

(From another project, use the path where this skill is installed, e.g.
`~/.claude/skills/skill-library/scripts/list_skills.py`.) Also include skills already
listed in this session's own skill list (built-in ones like `pdf`, `docx`, `xlsx`,
`skill-creator`), marked "built-in". Don't open every SKILL.md; descriptions are enough.

## 2. Recommend for right now

Look at what the user is working on in this conversation. Pick the **3 most relevant**
skills and give, for each: the name, one line on why it fits now, and an exact prompt to
try ("Use ship-secure on the admin portal"). If nothing fits, say so and suggest the
closest one.

## 3. Show the library

Group every skill into shelves, one compact table per shelf (name · what it does in ≤ 12
words · scope: project / personal / plugin / built-in):

| Shelf | Typical skills |
| --- | --- |
| Design and UI | ui-craft, unslop, habit-design |
| Building | eng-process, grill-me, backend-ready, cli-bridge, reference-game |
| Before launch | ship-secure, ship-legal |
| Business and growth | marketing, sales-pipeline, idea-test, fundraise, redesign-pitch, trade-lab |
| Research | recent-pulse |
| Content and writing | humanizer, code-film |
| Working with Claude | lean, token-saver, video-to-skill, skill-library, personal-assistant |
| Built-in documents | pdf, docx, xlsx, pptx, skill-creator… |

Skills not in this table go on the shelf their description fits best (add a shelf if
needed). End with one line: "Use one by asking for it by name, or `/name` for slash-command
skills."

Keep it scannable: no full descriptions, no file paths unless asked. If the user asks about
one skill in detail, then read its SKILL.md and summarise it in 5 lines.
