"""Data model for a kanban board.

Format semantics come from SKILL.md: a `# Kanban: <epic>` title, a
`Next: T<n>` counter, then `##` sections in canonical order. Task bullets
have the fixed shape ``- `T<n>` <goal>``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

# Canonical section order. `Info` holds epic-wide context, not tasks.
SECTIONS: tuple[str, ...] = (
    "Info",
    "TODO",
    "Refined",
    "In Progress",
    "Rejected",
    "Blocked",
    "Done",
)
TASK_SECTIONS: tuple[str, ...] = tuple(s for s in SECTIONS if s != "Info")


class BoardError(Exception):
    """User-visible board error (bad label, unknown section, missing board)."""


@dataclass
class Task:
    """One task bullet on the board."""

    label: str  # canonical form "T<n>"; unique per board, never reused
    goal: str  # one-line acceptance criterion
    section: str  # title of the section the bullet sits in


@dataclass
class Section:
    """A `## <title>` section. Body lines are kept raw (verbatim on disk)."""

    title: str
    lines: list[str] = field(default_factory=list)


@dataclass
class Board:
    """A parsed kanban.md file."""

    title: str  # epic title, without the "Kanban:" prefix
    header_lines: list[str]  # raw lines between title and first section (holds `Next: T<n>`)
    sections: list[Section] = field(default_factory=list)
    path: Path | None = None  # set by storage when loaded from disk
