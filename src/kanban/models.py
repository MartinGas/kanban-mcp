"""Data model for a kanban board: config + valid-by-construction board."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Config:
    """What the MCP owns: its sections and the permitted moves between them.

    All names are stored casefolded, so matching is case-insensitive by
    construction and the sets can be used directly for computation.
    """

    sections: frozenset[str]
    permitted_moves: dict[str, frozenset[str]]

    def __post_init__(self) -> None:
        self.sections = frozenset(s.casefold() for s in self.sections)
        self.permitted_moves = {
            source.casefold(): frozenset(t.casefold() for t in targets)
            for source, targets in self.permitted_moves.items()
        }

    def canonize(self, title: str) -> str | None:
        """Casefolded canonical name for a title; None if not an owned section."""
        key = title.casefold()
        return key if key in self.sections else None

    def can_move(self, source: str, target: str) -> bool:
        """Whether a task may move from `source` to `target` (case-insensitive)."""
        return target.casefold() in self.permitted_moves.get(source.casefold(), frozenset())


@dataclass
class Task:
    """One task bullet on the board."""

    id: str
    """Unique identifier of the task within a board."""

    goal: str
    """Goal of the task as a one-line acceptance criterion."""


@dataclass
class Section:
    """Owned section of a kanban board; title is the casefolded canonical name."""

    title: str
    tasks: list[Task] = field(default_factory=list)


@dataclass
class Board:
    """Kanban board: the sections owned by the MCP (casefolded titles)."""

    sections: list[Section] = field(default_factory=list)

    def append(self, title: str) -> Section:
        """Insert new section with given title.

        Raises:
            ValueError: if section already exists
        """
        if any(s.title == title for s in self.sections):
            raise ValueError(f"Tried to insert duplicate section {title}. Sections must be unique.")
        
        self.sections.append(Section(title, []))
        return self.sections[-1]