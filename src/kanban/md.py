"""kanban.md format: parse, render, and structural helpers.

Round-trip rule: parse keeps every content line verbatim (title, header
lines, section bodies); render canonicalizes blank-line layout only. After
one save the file is stable: parse -> render -> parse is idempotent.
"""

from __future__ import annotations

import re
from typing import Iterator

from .models import SECTIONS, Board, BoardError, Section, Task

TITLE_RE = re.compile(r"^#\s+(?:Kanban:\s*)?(?P<title>.*?)\s*$")
SECTION_RE = re.compile(r"^##\s+(?P<title>.+?)\s*$")
BULLET_RE = re.compile(r"^-\s+`(?P<label>[Tt]\d+)`\s*(?P<goal>.*?)\s*$")
LABEL_RE = re.compile(r"^[Tt](\d+)$")
NEXT_RE = re.compile(r"^Next:\s*`?[Tt](\d+)`?\s*$")


def parse_board(text: str) -> Board:
    """Parse board text into a Board. Unknown lines are kept, never dropped."""
    title = "Kanban"
    header: list[str] = []
    sections: list[Section] = []
    current: Section | None = None
    for i, line in enumerate(text.splitlines()):
        if i == 0 and line.startswith("# "):
            title = (TITLE_RE.match(line).group("title")) or title
            continue
        if match := SECTION_RE.match(line):
            current = Section(match.group("title"))
            sections.append(current)
        elif current is None:
            if line.strip() or header:  # skip leading blanks of the header block
                header.append(line)
        elif line.strip() or current.lines:  # skip leading blanks of a section body
            current.lines.append(line)
    _trim_trailing_blanks(header)
    for section in sections:
        _trim_trailing_blanks(section.lines)
    return Board(title=title, header_lines=header, sections=sections)


def render_board(board: Board) -> str:
    """Render a Board to canonical kanban.md text (single trailing newline)."""
    out = [f"# Kanban: {board.title}", "", *board.header_lines]
    for section in board.sections:
        out += ["", f"## {section.title}", *section.lines]
    return "\n".join(out).rstrip() + "\n"


def parse_bullet(line: str) -> tuple[str, str] | None:
    """Parse a task bullet line into (label, goal); None if not a bullet."""
    if match := BULLET_RE.match(line):
        return normalize_label(match.group("label")), match.group("goal")
    return None


def normalize_label(label: str) -> str:
    """Normalize a task label to canonical 'T<n>' form."""
    if match := LABEL_RE.match(label.strip()):
        return f"T{match.group(1)}"
    raise BoardError(f"Invalid task id {label!r}; expected something like 'T7'")


def normalize_section(name: str) -> str:
    """Match a section name case-insensitively to its canonical title."""
    for section in SECTIONS:
        if section.lower() == name.strip().lower():
            return section
    raise BoardError(
        f"Unknown section {name!r}. Available: {', '.join(SECTIONS)}"
    )


def iter_tasks(board: Board) -> Iterator[tuple[Task, Section, int]]:
    """Yield (Task, section, line index) for every bullet on the board."""
    for section in board.sections:
        for i, line in enumerate(section.lines):
            if parsed := parse_bullet(line):
                yield Task(label=parsed[0], goal=parsed[1], section=section.title), section, i


def find_task(board: Board, label: str) -> tuple[Section, int] | None:
    """Locate a task bullet by label. Returns (section, line index) or None."""
    target = normalize_label(label)
    for task, section, i in iter_tasks(board):
        if task.label == target:
            return section, i
    return None


def next_label(board: Board) -> str | None:
    """The `Next: T<n>` counter value, e.g. 'T7'; None if absent."""
    for line in board.header_lines:
        if match := NEXT_RE.match(line.strip()):
            return f"T{match.group(1)}"
    return None


def ensure_section(board: Board, title: str) -> Section:
    """Return the section with canonical title, creating it in canonical
    position if missing."""
    for section in board.sections:
        if section.title == title:
            return section
    section = Section(title)
    index = SECTIONS.index(title)
    for i, existing in enumerate(board.sections):
        if existing.title in SECTIONS and SECTIONS.index(existing.title) > index:
            board.sections.insert(i, section)
            return section
    board.sections.append(section)
    return section


def _trim_trailing_blanks(lines: list[str]) -> None:
    while lines and not lines[-1].strip():
        lines.pop()
