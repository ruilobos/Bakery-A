# Wave reviews

One review per wave, **newest first** ([ADR-057](decisions.md)). `/plan-wave` writes each one when its
wave's last row is `Done` or `Dropped`, in the same PR that plans the next wave in
[`PLAN.md`](../PLAN.md). At most a page each, measured rather than remembered: what shipped, what
surprised us or turned out wrong, the risks now, where the milestone stands, and what happened to each
Inbox line. A review is history: never edited after its PR merges.

---

## W0 · The re-plan — 2026-12-07

**What shipped (M0, Foundation).** 53 tasks of the old backlog, from 2026-09-10 to 2026-12-07 — about
four a week, each its own PR, up to #73: Epic 1 (the repository, branch and release plumbing, CI —
closed 2026-10-22), Epic 19 (Django 5.2 LTS on Python 3.13, hashed locks), Epic 2's first part
(secrets from the environment, HTTPS settings, audited logins and admin reads, login throttling, a
login required on every view, key rotation), 11.1's personal-data inventory, and `Release v0.1.0`
(PR #45).

**Why the plan changed.** The old backlog's run order ran out at 2.18, and the next step owed one
written over Epic 3's 75 tasks. Measured on 2026-12-07, the backlog held 326 task rows in 19 epics:
252 still open (245 `Not started`, 7 `Blocked`), and 21 already `Absorbed`, `Superseded`,
`Cancelled`, `Deferred` or `Rescoped`. Everything was planned to the same depth, from next week to
2028, so the far end went stale and its Notes grew to explain each reshape. Its epics were layers —
database, backend, frontend, tests, docs — so nearly every change crossed three or four of them, and
the dependencies between them became the run order's main work. The owner found it impossible to
follow. ADR-057 replaces it with milestones and waves, and freezes it as reference.

**What the re-plan surfaced.**

- **A live privilege escalation waited behind the redesign.** `User_Create` and `User_Update` use
  `fields = "__all__"` behind only a login, so any signed-in user can make themselves superuser. Its
  fix belonged to 2.7 and 4.7, which waited on 3.58 inside the 75-task epic. ADR-058 closes it now
  with a temporary superuser-only check (W1.3), which M2 replaces.
- **The user-delete view deletes a raw material.** `User_Delete` has `model = RawMaterial`. The old
  backlog left the fix to 5.19's rebuilt screens; W1.4 fixes it now, the ADR-054 way: deactivate,
  never delete.
- **Tests exist but CI never runs them.** CI has Django checks, lint, the Docker build, the tooling
  tests and lock drift, but no `pytest` job (W1.1).
- **6.24 was mostly done already.** `CLAUDE.md` documents `pytest`, and the README names no test
  command at all, so what is left of it is CI's half, inside W1.1.
- **`production` still holds Django 3.2.** It is `v0.1.0`, 28 commits behind `main` and from before
  the upgrade. Nothing is hosted, so nothing runs it, but it is the release a host would deploy
  (W1.7).

**Risks now.**

- Until W1.1 and W1.6 land, a change can break a screen with every check green.
- **Hosting is deliberately last** (M5, by the owner's decision). Surprises in the deploy path
  arrive late — 2.24's redirect loop behind Railway's proxy is one already known — so M5 must leave
  room for them.

**What W1 takes from the archive:** 6.12 and 6.24 (W1.1), 6.8 (W1.2), 2.7's interim half (W1.3), 6.7
(W1.4), 7.9 (W1.5), 6.13 (W1.6), 6.26's release gate (W1.7). Their rows are read with
`docs_lookup old <id>` when each task starts.

**Inbox:** new, empty.
