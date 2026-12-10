# Plan

Where the work is going, and the tasks being done now ([ADR-057](docs/decisions.md)). This file is
short on purpose: **read it whole.**

## How it works

- **Milestones** say where we are going. Each is an outcome with a test for "done". Only the one
  marked **Now** has tasks; **Next** and **Later** are direction, not commitments.
- **The current wave** holds the tasks its goal needs — as many as that takes, no fixed count — in
  order. `/next-task` takes the first row not `Done` or `Dropped`; a human may name another row.
- **One task = one branch = one PR**, squash-merged by the human. The branch is
  `w<wave>.<n>-<slug>`, e.g. `w1.3-superuser-only-users` ([ADR-037](docs/decisions.md), as amended
  by 057).
- **A wave ends with a review.** When every row is `Done` or `Dropped`, `/plan-wave` writes the review
  into [`docs/wave_reviews.md`](docs/wave_reviews.md) — what shipped, what surprised us, the risks
  now — triages the Inbox, and replaces the wave below with the next one, in one PR the human
  approves.
- **Tests and docs are part of every task's "done"**, never separate work saved for later.
- **Work that waits on an open question** in [`docs/roadmap.md`](docs/roadmap.md) is not put in a wave;
  the wave plans the decision instead.
- **Status:** `Not started` → `In progress` → `**Done** YYYY-MM-DD · PR #N`, or `Dropped` (the reason
  goes in the next review). **Refs** are the governing ADRs, plus `from <id>` when the task takes over
  a row of the old backlog.
- **The old backlog is frozen** at [`docs/archive/`](docs/archive/PRODUCTION_UPDATE_PLAN.md): reference
  only, never a source of work. `/plan-wave`, and a task for the rows its Refs name with
  `from <id>`, look one row up at a time with `python -m scripts.docs_lookup old <id>`, as
  background that never sets scope; nothing reads it whole, and nothing edits it.

## Milestones

| ID | Milestone | Done when | Status |
|---|---|---|---|
| M0 | **Foundation** | The repository, branch and release plumbing, and CI are in place; the app runs on Django 5.2 LTS and Python 3.13 with hashed locks; every view needs a login; secrets come only from the environment; logins and admin reads are audited; the personal-data inventory exists; `v0.1.0` released | **Done** 2026-12-07 |
| M1 | **Safe today** | The app as it is today has no known hole: the test suite runs in CI and a red check blocks a merge; smoke tests cover login and every main screen; only superusers manage users; deleting a user deactivates the account; the legacy deploy files are gone; `v0.2.0` is released | **Now** |
| M2 | **Bakeries and roles** | Every record belongs to a bakery; a user acts through a membership with a role, and every view checks its permission for that bakery; tests prove two bakeries cannot see each other's data, before a second one exists (ADR-016). M1's superuser-only check is removed, not layered on | Next |
| M3 | **Costing rebuilt** | Supplier → raw material → base recipe → product run on the redesigned schema, each area delivered whole — model, migration, service, form, screen and tests together; cost and margin are computed in one service, with money, units and price history (ADR-018) and cost provenance (ADR-022); search and filters work (ADR-024); the three prototype misspellings are deleted (ADR-039) | Later |
| M4 | **Traceability** | Goods receipts and lots record one step back and one step forward (ADR-017, ADR-033); supplier price comparison works from those receipts (ADR-024) | Later |
| M5 | **Running on the real host** | As late as possible, just before go-live: the app and PostgreSQL 17 run on Railway (ADR-013); HTTPS works end to end behind its proxy; errors reach Sentry with personal data scrubbed; nightly backups are encrypted and one restore has been done; deploy and rollback are written down and tried | Later |
| M6 | **Pilot go-live** | The GDPR obligations for the data actually held are met (retention, subject rights); the pilot bakery is onboarded; the runbooks exist; `v1.0.0` is released | Later |

**Unordered, after go-live unless a review moves one up:** product photos and media uploads, tenant
data export, GDPR personal-data export, AI insights, allergen data. **Django 6.2 LTS** has a window, not
a slot: not before it ships (due April 2027), and done before 5.2's support ends in April 2028
(ADR-025).

## Current wave: W1 · M1 Safe today

**Goal:** close the known holes in the app as it is today, prove it with tests that CI enforces, and
release it — `production` still runs `v0.1.0`, from before the Django 5.2 upgrade.

| ID | Task | Status | Done when | Refs |
|---|---|---|---|---|
| W1.1 | Run the app test suite in CI against PostgreSQL 17, as its own job | **Done** 2026-12-08 · PR #75 | A PR with a failing test shows a red check | ADR-034, ADR-011 · from 6.12, 6.24 |
| W1.2 | Smoke tests for login, the dashboard and each main screen | **Done** 2026-12-08 · PR #76 | A signed-in GET of each screen returns 200, in `pytest` | ADR-034 · from 6.8 |
| W1.3 | Only superusers reach the four user-management views | **Done** 2026-12-08 · PR #77 | A signed-in non-superuser gets 403 from the user list, create, update and delete views; tests pin it | ADR-058 · from 2.7 |
| W1.4 | Deleting a user deactivates the account | **Done** 2026-12-09 · PR #78 | The delete view leaves the user with `is_active=False` and touches no raw material (it deletes a `RawMaterial` today); a regression test pins it | ADR-054 · from 6.7 |
| W1.5 | Remove the legacy deploy files: the Heroku `Procfile` and `initdb/` | **Done** 2026-12-09 · PR #79 | Both are gone, and the launcher and compose still start the app | ADR-015 · from 7.9 |
| W1.6 | Make the CI checks required on `main` and `production` | **Done** 2026-12-10 · PR #82 | A PR with a red check cannot merge, on either branch | ADR-010 · from 6.13 |
| W1.7 | Release `v0.2.0` | Not started | `production` matches the `main` that was verified, and the tag and GitHub Release exist | ADR-042, ADR-050 · from 6.26 |

## Inbox

Things found during a task that are not that task: one line each, with the PR that found it. The next
review plans each one, moves it to [`docs/roadmap.md`](docs/roadmap.md), or drops it with a reason.

- Deleting a base-recipe line never deletes it: `Br_Ingre_Delete` has no `success_url`, a known
  defect `control/tests.py` pins as an `xfail` citing 6.27. M1 promises no known hole. (W1.1)
- `settings.html` shows the Users link, and `users.html` its table, on `is_staff`, not
  `is_superuser`: a staff non-superuser sees a link that answers 403, and a non-staff superuser is
  told they have no permission. Display only; the views decide access. (W1.3)
- Five other `control` delete views delete on an HTTP `DELETE` with no audit event: Django's
  `DeletionMixin.delete()` skips the `post` that `AuditedDeleteMixin` wraps (`Br_Ingre_Delete`
  raises first, on 6.27's missing `success_url`). CSRF still applies, so it takes a signed-in
  user's own script, but ADR-052's trail misses the delete. (W1.4)
- Nothing checks that `ci.yml`'s job names match the required checks in the branch rulesets: a
  new job stays advisory unnoticed, and a renamed one blocks every PR until the ruleset follows.
  ADR-047 wants the settings the ADRs rely on enforced, not remembered. (W1.6)
