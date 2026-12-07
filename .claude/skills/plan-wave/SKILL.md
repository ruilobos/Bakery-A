---
name: plan-wave
description: Close the current wave in PLAN.md and plan the next one — measure what shipped, write the wave review, triage the Inbox, update the milestones, draft the next wave's tasks, get the human's approval, open one PR, then stop. Use when /next-task says the wave is complete, or when asked to review the wave, re-plan, or plan the next wave.
---

# Review the wave and plan the next one

The loop's planning half ([ADR-057](../../../docs/decisions.md)): **a wave ends with a review, and
the next wave is planned from what the review found.** The human approves every plan — this skill
**always** goes through Plan Mode — and merges the PR. You never merge and never promote.

Lookups, one command each:

```bash
python -m scripts.docs_lookup next            # says whether the wave is complete
python -m scripts.docs_lookup adr 57          # ADRs in full, following supersession
python -m scripts.docs_lookup roadmap 10.8    # an open question
python -m scripts.docs_lookup old 3.58        # one archived row: reference, never work
git grep -n -i "<keyword>" -- docs/archive/   # find archived rows by keyword, never read the file
```

`PLAN.md` is short: read it whole. Of [`docs/wave_reviews.md`](../../../docs/wave_reviews.md),
read only the newest review.

## 1 · Sync

```bash
git switch main && git pull --prune
git status --short          # must be empty
gh pr list --state open     # an open task PR means the wave is not finished
```

## 2 · Confirm the wave is finished

`docs_lookup next` must say the wave is complete: every row `Done` or `Dropped`. A release row
(`Release vX.Y.Z`) counts as done once its release PR is merged and its tag exists
(`gh pr list --base production --state merged`, `git tag -l`); set its status here.

If rows are still open, stop and report — **unless the human asks to stop the wave**. Then each
open row becomes `Dropped`, and the review says why and where its work goes.

## 3 · Measure what shipped

From git and GitHub, never from memory: each row's PR (`gh pr view <n> --json state,mergedAt,title`),
`git log --oneline` since the last review's PR, and anything merged that no row planned. Note
each premise that turned out wrong, and each surprise.

## 4 · Check the milestone against the code

Take the **Now** milestone's **Done when** clause by clause and find evidence in the code for each
— a command and what it showed ([ADR-040](../../../docs/decisions.md)). A clause with no evidence
is still open, whatever the rows say.

## 5 · Draft the review

Newest first, at most a page, in the shape of the existing reviews: **what shipped** (rows and
PRs), **what surprised us or turned out wrong**, **risks now**, **where the milestone stands**, and
**the Inbox**: each line planned as a row, moved to [`docs/roadmap.md`](../../../docs/roadmap.md)
as a question, or dropped with its reason.

## 6 · Update the milestones

If the Now milestone is met, mark it `**Done** YYYY-MM-DD` and make the next one **Now**. Propose
any change to a milestone's order or wording that the review argues for, with its reason in the
review. A change that reverses an ADR — moving hosting earlier, say — needs an ADR first
([ADR-057](../../../docs/decisions.md)).

## 7 · Draft the next wave

`## Current wave: W<n> · M<k> <name>`, a **Goal** line, then the rows the goal needs, **as many as
it takes, no fixed count**. Each row is one line:

| Cell | What goes in it |
|---|---|
| **ID** | `W<n>.<i>`, numbered from 1; never reuse an ID |
| **Task** | What gets done, in a few words |
| **Status** | `Not started` |
| **Done when** | One testable sentence: what someone can check when it is finished |
| **Refs** | At least one ADR, plus `from <id>` for each archived task the row takes over |

Where rows come from: the milestone's open **Done when** clauses, the review's risks and the
Inbox. The archive is a quarry, not a list to work through: find related rows with
`git grep -n -i` over `docs/archive/`, read each one with `docs_lookup old <id>`, and take only
what the milestone needs now. Re-measure each claim that sets a row's scope (ADR-040).

Work that waits on an open question in `docs/roadmap.md` is not a row. Plan the decision
instead: a row such as "Decide roadmap 10.8 and log its ADR", whose Refs name the question.

## 8 · Plan Mode — **always**

Enter Plan Mode and put the draft review, the milestone changes and the wave in the plan. Wait for
approval. Planning is the human's call; never skip this gate.

## 9 · Write, branch, commit, open the PR

After approval:

- Add the review at the top of `docs/wave_reviews.md`, under the header.
- In `PLAN.md`, update the milestones, replace the whole `## Current wave` section with the new
  wave, and empty the Inbox.
- Leave `docs/archive/` untouched. CI's `Frozen archive` job fails a PR that changes it.

```bash
git switch -c chore-plan-w<n>
git add PLAN.md docs/wave_reviews.md docs/roadmap.md   # roadmap only if the Inbox moved a line there
git commit                                             # message file via a Bash heredoc
git push -u origin chore-plan-w<n>
gh pr create --base main --title "Plan W<n>: <goal>" --body-file <scratchpad>/pr-body.md
```

The body is the review's summary and the wave's rows; the PR template's checklist lines about a
task's branch do not apply, so drop them.

## 10 · Stop

Report the PR URL and stop. Once it is merged, the next session runs `/next-task`. Tell the human
to `/clear` first.

## Notes

- This file holds **procedure and pointers only**; the reasons are in
  [ADR-057](../../../docs/decisions.md).
