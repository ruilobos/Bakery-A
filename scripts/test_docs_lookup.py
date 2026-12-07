"""Tests for the planning-docs lookup (ADR-051; the plan it reads, ADR-057)."""

import io
import os
import tempfile
import unittest

from scripts.docs_lookup import (
    NotFound,
    adr,
    current_wave,
    main,
    next_task,
    old,
    section,
    task,
)

# The shapes the lookup reads: PLAN.md's milestones and current wave (one row with an
# escaped pipe), the frozen backlog's rows, the ADR index and entries, a roadmap row and
# plain sections.
PLAN = """\
# Plan

## Milestones

| ID | Milestone | Done when | Status |
|---|---|---|---|
| M1 | **Safe today** | No known hole | **Now** |

## Current wave: W2 · M1 Safe today

**Goal:** close the holes.

| ID | Task | Status | Done when | Refs |
|---|---|---|---|---|
| W2.1 | Guard `a\\|b` | **Done** 2026-12-09 · PR #80 | It blocks | ADR-038 · from 1.15 |
| W2.2 | Smoke tests | Dropped | Every screen 200 | ADR-034 · from 6.8 |
| W2.3 | Superuser only | Not started | 403 for others | ADR-058 · from 2.7 |
| W2.4 | Tidy up | Not started | Nothing left | No decision cited |
| W2.31 | Not W2.3 | Not started | — | ADR-028 |

## Inbox

- *(empty)*
"""

ARCHIVE = """\
# Bakery Production Backlog

> **FROZEN**

| ID | Task | Status | Notes |
|---|---|---|---|
| 2.7 | Protect admin-only operations | Not started | Reshaped by 2.20 (ADR-028) |
| 2.71 | Not 2.7 | Not started | ADR-028 |
"""

DECISIONS = """\
# Decisions

## Index

| # | Title | Status | Decision |
|---|---|---|---|
| [001](#adr-001) | Branching | **Superseded by 010** | — |
| [010](#adr-010) | Branch model | Accepted (supersedes 001; amended by 037) | main integrates |
| [037](#adr-037) | One task, one PR | Accepted | One PR per task |

## ADR-001: Branching

**Superseded by 010.**

## ADR-010: Branch model

- **Decision:** main integrates.
- **Rejected:** GitFlow — too much ceremony.

## ADR-037: One task, one PR

- **Decision:** one PR per task.
"""

ROADMAP = """\
| # | Question | Why |
|---|---|---|
| 11.1 | What is personal data? | Blocks 2.1 |
"""

REQUIREMENTS = """\
# Requirements

## User roles

Three roles.

### Owner

Owns the tenant.

## Business rules

Costs in Decimal.
"""


class TaskTests(unittest.TestCase):
    def test_row_is_returned_verbatim_with_its_branch(self):
        found = task(PLAN, "W2.1")
        self.assertIn("branch w2.1-<slug>", found)
        self.assertIn("Task:      Guard `a\\|b`", found)
        self.assertIn("Done when: It blocks", found)
        self.assertIn("Refs:      ADR-038 · from 1.15", found)

    def test_a_lowercase_id_is_the_same_task(self):
        self.assertIn("Task W2.3 ", task(PLAN, "w2.3"))

    def test_an_id_matches_exactly_not_as_a_prefix(self):
        self.assertIn("Task:      Superuser only", task(PLAN, "W2.3"))
        self.assertIn("Task:      Not W2.3", task(PLAN, "W2.31"))

    def test_dropped_and_no_adr_are_flagged(self):
        self.assertIn("! Dropped", task(PLAN, "W2.2"))
        self.assertIn("cite no ADR", task(PLAN, "W2.4"))
        self.assertNotIn("!", task(PLAN, "W2.1"))
        self.assertNotIn("!", task(PLAN, "W2.3"))

    def test_an_old_backlog_id_is_refused_as_not_work(self):
        with self.assertRaises(NotFound) as caught:
            task(PLAN, "2.7")
        self.assertIn("frozen backlog", str(caught.exception))
        self.assertIn("`old 2.7`", str(caught.exception))

    def test_a_missing_task_is_not_found(self):
        with self.assertRaises(NotFound):
            task(PLAN, "W9.9")


class NextTaskTests(unittest.TestCase):
    def test_the_wave_is_read_in_table_order(self):
        heading, task_ids = current_wave(PLAN)
        self.assertEqual(heading, "Current wave: W2 · M1 Safe today")
        self.assertEqual(task_ids, ["W2.1", "W2.2", "W2.3", "W2.4", "W2.31"])

    def test_done_and_dropped_rows_are_passed_over(self):
        found = next_task(PLAN)
        self.assertTrue(found.startswith("Current wave: W2 · M1 Safe today\n"))
        self.assertIn("Task W2.3 ", found)

    def test_a_complete_wave_stops_and_names_plan_wave(self):
        complete = PLAN.replace("| Not started |", "| **Done** 2026-12-10 · PR #81 |")
        with self.assertRaises(NotFound) as caught:
            next_task(complete)
        self.assertIn("/plan-wave", str(caught.exception))

    def test_a_plan_with_no_current_wave_stops(self):
        with self.assertRaises(NotFound) as caught:
            next_task(PLAN.replace("## Current wave", "## Last wave"))
        self.assertIn("/plan-wave", str(caught.exception))


class OldTests(unittest.TestCase):
    def test_an_archived_row_comes_under_the_not_work_banner(self):
        found = old(ARCHIVE, "2.7")
        self.assertTrue(found.startswith("ARCHIVED:"))
        self.assertIn("never work", found)
        self.assertIn("`from 2.7`", found)
        self.assertIn("Task:   Protect admin-only operations", found)
        self.assertIn("Notes:  Reshaped by 2.20 (ADR-028)", found)

    def test_an_id_matches_exactly_not_as_a_prefix(self):
        self.assertIn("Task:   Not 2.7", old(ARCHIVE, "2.71"))

    def test_only_old_ids_are_looked_up(self):
        for task_id in ("W2.3", "9.9"):
            with self.subTest(task_id=task_id), self.assertRaises(NotFound):
                old(ARCHIVE, task_id)


class AdrTests(unittest.TestCase):
    def test_an_entry_is_returned_in_full(self):
        found = adr(DECISIONS, 37)
        self.assertTrue(found.startswith("## ADR-037: One task, one PR"))
        self.assertNotIn("ADR-010", found)

    def test_supersession_is_followed(self):
        found = adr(DECISIONS, 1)
        self.assertIn("superseded by ADR-010", found)
        self.assertIn("GitFlow — too much ceremony", found)

    def test_related_adrs_from_the_index_are_named(self):
        self.assertIn("Related: 001, 037", adr(DECISIONS, 10))

    def test_a_missing_adr_is_not_found(self):
        with self.assertRaises(NotFound):
            adr(DECISIONS, 999)


class SectionTests(unittest.TestCase):
    def test_a_section_runs_to_its_next_sibling_and_keeps_subsections(self):
        found = section(REQUIREMENTS, "user roles", "req")
        self.assertIn("Owns the tenant.", found)
        self.assertNotIn("Business rules", found)

    def test_a_missing_heading_lists_the_headings(self):
        with self.assertRaises(NotFound) as caught:
            section(REQUIREMENTS, "nothing", "req")
        self.assertIn("## Business rules", str(caught.exception))


class MainTests(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.root, "docs", "archive"))
        for name, text in (
            ("PLAN.md", PLAN),
            ("docs/archive/PRODUCTION_UPDATE_PLAN.md", ARCHIVE),
            ("docs/decisions.md", DECISIONS),
            ("docs/roadmap.md", ROADMAP),
            ("docs/project_requirements.md", REQUIREMENTS),
        ):
            with open(os.path.join(self.root, name), "w", encoding="utf-8") as file:
                file.write(text)

    def run_main(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        import scripts.docs_lookup as module

        original = module.ROOT
        module.ROOT = self.root
        try:
            code = main(list(argv), out, err)
        finally:
            module.ROOT = original
        return code, out.getvalue(), err.getvalue()

    def test_roadmap_row(self):
        code, out, _ = self.run_main("roadmap", "11.1")
        self.assertEqual(code, 0)
        self.assertIn("What is personal data?", out)

    def test_next_reads_plan_md(self):
        code, out, _ = self.run_main("next")
        self.assertEqual(code, 0)
        self.assertIn("Task W2.3 ", out)

    def test_old_reads_the_archive(self):
        code, out, _ = self.run_main("old", "2.7")
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("ARCHIVED:"))

    def test_task_refuses_an_old_id_with_exit_1(self):
        code, out, err = self.run_main("task", "2.7")
        self.assertEqual((code, out), (1, ""))
        self.assertIn("frozen backlog", err)

    def test_not_found_exits_1_with_a_reason(self):
        code, out, err = self.run_main("roadmap", "11.9")
        self.assertEqual((code, out), (1, ""))
        self.assertIn("no open question 11.9", err)


if __name__ == "__main__":
    unittest.main()
