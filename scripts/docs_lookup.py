"""
Print one excerpt of the planning docs, so a session never loads them whole (ADR-051).

The task loop used to fetch these excerpts through LLM subagents, which took from
minutes to hours a lookup and could stall on their own. This reads the files directly.

    python -m scripts.docs_lookup next              # the current wave's first open row
    python -m scripts.docs_lookup task W1.3         # current-wave rows, with their branch
    python -m scripts.docs_lookup adr 37 41         # ADR entries in full, following supersession
    python -m scripts.docs_lookup roadmap 11.1      # open-question rows
    python -m scripts.docs_lookup req "User roles"  # a section of project_requirements.md
    python -m scripts.docs_lookup stack Runtime     # a section of tech_stack.md
    python -m scripts.docs_lookup old 2.7           # a frozen backlog row: planning only

Work comes only from PLAN.md's current wave (ADR-057). `task` refuses an ID of the old
backlog, which is frozen; `old` prints one of its rows under a banner saying it is not
work, for `/plan-wave` planning a wave, and for a task reading the rows its Refs name
with `from <id>`. A row whose Refs cite no
ADR is flagged: `/next-task` stops there (ADR-038). The docs' claims about the code are
printed as written, never re-measured; that is `codecheck`'s job (ADR-040).

Standard library only, like the guard hooks whose plan parsing it shares.
"""

import argparse
import os
import re
import sys

from scripts.guard_hooks import PLAN, WAVE_ROW, row_cells, wave_id

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARCHIVE = "docs/archive/PRODUCTION_UPDATE_PLAN.md"
DECISIONS = "docs/decisions.md"
ROADMAP = "docs/roadmap.md"
REQUIREMENTS = "docs/project_requirements.md"
TECH_STACK = "docs/tech_stack.md"

OLD_ID = re.compile(r"\d+\.\d+")
ARCHIVED = (
    "ARCHIVED: a row of the frozen backlog, reference only, never work (ADR-057). Work "
    "comes only from PLAN.md's current wave; a wave row that takes this over says "
    "`from {id}`."
)
ADR_CITATION = re.compile(r"ADR-\d+")
SUPERSEDED_BY = re.compile(r"Superseded by (\d{3})")
ADR_NUMBER = re.compile(r"\b\d{3}\b")
HEADING = re.compile(r"^(#{2,6}) (.*)$", re.MULTILINE)


class NotFound(LookupError):
    pass


def read(name, root=ROOT):
    with open(os.path.join(root, name), encoding="utf-8") as file:
        return file.read()


def _status_is(status, word):
    return status.replace("*", "").strip().startswith(word)


def is_done(status):
    return _status_is(status, "Done")


def is_dropped(status):
    return _status_is(status, "Dropped")


def task(plan, task_id):
    """A current-wave row, verbatim, with its branch and the flags `/next-task` stops at."""
    if OLD_ID.fullmatch(task_id):
        raise NotFound(
            f"{task_id} is a task of the frozen backlog: reference only, never work "
            f"(ADR-057). Work comes only from {PLAN}'s current wave; `old {task_id}` "
            "prints the archived row, for planning a wave."
        )
    key = wave_id(task_id) or task_id
    cells = row_cells(plan, key)
    if not cells or len(cells) < 5:
        raise NotFound(f"no task {task_id} in {PLAN}'s current wave")
    _, text, status, done_when, refs = cells[:5]
    lines = [
        f"Task {key} · branch {key.lower()}-<slug>",
        f"Task:      {text}",
        f"Status:    {status}",
        f"Done when: {done_when}",
        f"Refs:      {refs}",
    ]
    if is_dropped(status):
        lines.append("! Dropped: not work. The next wave review gives the reason.")
    elif not is_done(status) and not ADR_CITATION.search(refs):
        lines.append("! Its Refs cite no ADR: a plan defect, not a task to start.")
    return "\n".join(lines)


def current_wave(plan):
    """The current wave's heading, and its task IDs in table order."""
    _, found, rest = plan.partition("\n## Current wave")
    if not found:
        raise NotFound(
            f"{PLAN} has no `## Current wave` section: run /plan-wave to plan one "
            "(ADR-057). Stop."
        )
    body = rest.partition("\n## ")[0]
    heading = "Current wave" + body.partition("\n")[0]
    return heading, WAVE_ROW.findall(body)


def next_task(plan):
    """The current wave's first row not Done or Dropped (ADR-057), never skipping one."""
    heading, task_ids = current_wave(plan)
    for task_id in task_ids:
        cells = row_cells(plan, task_id)
        status = cells[2] if cells and len(cells) > 2 else ""
        if is_done(status) or is_dropped(status):
            continue
        return f"{heading}\n" + task(plan, task_id)
    raise NotFound(
        f"{heading} is complete: every row is Done or Dropped. Run /plan-wave to review "
        "it and plan the next wave (ADR-057). Stop."
    )


def old(archive, task_id):
    """A row of the frozen backlog, under the banner that says it is not work."""
    cells = row_cells(archive, task_id) if OLD_ID.fullmatch(task_id) else None
    if not cells or len(cells) < 4:
        raise NotFound(f"no task {task_id} in {ARCHIVE}")
    _, text, status, notes = cells[:4]
    return "\n".join(
        [
            ARCHIVED.format(id=task_id),
            f"Task {task_id} (archived)",
            f"Task:   {text}",
            f"Status: {status}",
            f"Notes:  {notes}",
        ]
    )


def adr(decisions, number, seen=None):
    """An ADR entry in full, then each one that supersedes it, and its related ADRs."""
    seen = set() if seen is None else seen
    label = f"{int(number):03d}"
    match = re.search(
        rf"^## ADR-{label}:.*?(?=^## |\Z)", decisions, re.MULTILINE | re.DOTALL
    )
    if not match:
        raise NotFound(f"no ADR-{label} in {DECISIONS}")
    seen.add(label)
    parts = [match.group(0).rstrip()]
    status = _index_status(decisions, label)
    for successor in SUPERSEDED_BY.findall(status):
        if successor not in seen:
            parts.append(f"--- ADR-{label} is superseded by ADR-{successor}:")
            parts.append(adr(decisions, successor, seen))
    related = [n for n in dict.fromkeys(ADR_NUMBER.findall(status)) if n not in seen]
    if related:
        parts.append(
            f"--- ADR-{label}'s index status: {status}\n"
            f"Related: {', '.join(related)} (read with `adr {' '.join(related)}`)"
        )
    return "\n\n".join(parts)


def _index_status(decisions, label):
    index = decisions.partition("## Index")[2].partition("\n## ")[0]
    for line in index.splitlines():
        if line.startswith(f"| [{label}]"):
            cells = line.split(" | ")
            return cells[2].strip() if len(cells) > 2 else ""
    return ""


def roadmap(text, question):
    cells = row_cells(text, question)
    if not cells:
        raise NotFound(f"no open question {question} in {ROADMAP}; it may be answered")
    return " | ".join(cells)


def section(text, query, name):
    """Every section whose heading contains `query`, each up to its next sibling."""
    headings = list(HEADING.finditer(text))
    found = []
    for i, heading in enumerate(headings):
        if query.lower() not in heading.group(2).lower():
            continue
        level = len(heading.group(1))
        end = len(text)
        for later in headings[i + 1 :]:
            if len(later.group(1)) <= level:
                end = later.start()
                break
        found.append(text[heading.start() : end].rstrip())
    if not found:
        titles = "\n".join(f"  {h.group(0)}" for h in headings)
        raise NotFound(f"no heading in {name} contains {query!r}. Headings:\n{titles}")
    return "\n\n".join(found)


def lookup(command, args, root=None):
    root = root or ROOT
    if command == "next":
        return next_task(read(PLAN, root))
    if command == "task":
        plan = read(PLAN, root)
        return "\n\n".join(task(plan, task_id) for task_id in args)
    if command == "old":
        archive = read(ARCHIVE, root)
        return "\n\n".join(old(archive, task_id) for task_id in args)
    if command == "adr":
        decisions = read(DECISIONS, root)
        return "\n\n".join(adr(decisions, number) for number in args)
    if command == "roadmap":
        text = read(ROADMAP, root)
        return "\n".join(roadmap(text, question) for question in args)
    name = {"req": REQUIREMENTS, "stack": TECH_STACK}[command]
    return section(read(name, root), " ".join(args), name)


def main(argv=None, stdout=None, stderr=None):
    stdout = stdout or sys.stdout
    stderr = stderr or sys.stderr
    parser = argparse.ArgumentParser(prog="python -m scripts.docs_lookup")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("next", help="the current wave's first row not Done or Dropped")
    commands.add_parser("task", help="current-wave rows by ID").add_argument(
        "ids", nargs="+"
    )
    commands.add_parser(
        "old", help="frozen backlog rows by ID, for planning a wave only"
    ).add_argument("ids", nargs="+")
    commands.add_parser("adr", help="ADR entries by number").add_argument(
        "ids", nargs="+", type=int
    )
    commands.add_parser("roadmap", help="open questions by ID").add_argument(
        "ids", nargs="+"
    )
    commands.add_parser("req", help="a project_requirements.md section").add_argument(
        "ids", nargs="+"
    )
    commands.add_parser("stack", help="a tech_stack.md section").add_argument(
        "ids", nargs="+"
    )
    options = parser.parse_args(argv)
    try:
        print(lookup(options.command, getattr(options, "ids", [])), file=stdout)
    except NotFound as error:
        print(f"docs_lookup: {error}", file=stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
