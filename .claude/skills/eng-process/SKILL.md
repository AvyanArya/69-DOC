---
name: eng-process
description: Engineering process for features: interview, one-page spec, thin vertical slices, test-first build, review, refactor. Use when starting a feature or app, asked for a plan or PRD, or when work goes in circles.
---

# Engineering process

Small steps that each end in working, tested code. Skip steps only for trivial changes.

**Goal first.** The user describes the end result (who it's for, what "done" looks like,
constraints); Claude proposes the plan and picks the skills. Don't wait to be told every
step, and don't follow a dictated step that clearly works against the goal: say why and
offer the better route.

## 1. Understand (grill)

Run `grill-me` until the goal, users, scope, non-goals and edge cases are clear. Read the
codebase for anything it can answer.

## 2. Spec (one page, `docs/specs/<feature>.md`)

Problem · users and the job they're doing · what "done" looks like (acceptance criteria as a
checklist a test could verify) · out of scope · decisions made · open questions. Agree on
the words: one name per concept, used the same in the spec, code and UI.

## 2b. Attack the plan (critic loop)

Before building, have an independent critic try to break the spec and plan: a fresh
subagent that sees only the spec and the relevant code (not this conversation), told to
find missing requirements, wrong assumptions, edge cases, security and data risks, and
simpler alternatives. Fix or answer each objection, then send the revised plan back. Stop
when the critic has no blocking objections, or after 3 rounds (then list what's still
disputed for the user to decide). A second model the user has access to (e.g. another
provider's coding agent) can play the critic; never send it secrets.

## 3. Plan in vertical slices

Break the spec into slices that each cut through every layer (data → server → UI) and leave
the app working and demoable: "a user can see one flight's altitude", then "…and its
speed", not "build all the database tables first". Order by risk: the slice most likely
to change the design goes first. Each slice is small enough to finish and review in one
sitting. List them as a checklist (or as GitHub issues if the user wants).
Slices that don't touch the same files can be built in parallel, each by a subagent in its
own git worktree (`isolation: "worktree"`), then reviewed and merged one at a time.

## 4. Build each slice test-first

- Red: write a failing test for the next acceptance criterion, run it, see it fail for the
  right reason.
- Green: the simplest code that passes (see `lean`).
- Refactor: clean up with the tests green.
- Test behaviour through public interfaces, not implementation details. Use the repo's test
  runner and conventions.
- Commit at each green step with a message saying what now works.

## 5. Review

Run the tests, types and linter. Run `/code-review` on the diff, `ship-secure` if it touches
auth, data, payments or secrets, and `ui-craft` checks for UI. Try the feature in the real
app (`run` skill). Fix before moving on.

## 6. Improve the architecture (periodically)

When a slice was harder than it should have been, look for the cause: shallow modules with
leaky interfaces, logic duplicated across layers, names that don't match the spec. Propose
one focused refactor, behind passing tests.

## Rewrites, migrations and big refactors

Use a recorded safety net, not hope:
1. **Record current behaviour** (golden master): run the existing code on hundreds or
   thousands of real and generated inputs (including edge cases from `backend-ready` 7b)
   and save every output.
2. **Change one piece at a time** (a function, module or endpoint), behind the same
   interface.
3. **Compare** the new piece's output with the recording for every input; it ships only
   when all cases match (or each difference is a deliberate, approved fix).
4. Repeat until the old code can be deleted.

Use it for moving logic from the browser to a server, swapping a library, changing
frameworks, or porting to another language. **Rewriting for speed** (e.g. into Rust):
profile first and port only the measured hot spot; most apps are slow because of
network, database or rendering, not the language.

## Stuck or going in circles?

Stop editing. Write down what's known, what was tried and the exact failure; reproduce it
with the smallest test; form one hypothesis and test it. Don't make the same change twice.
