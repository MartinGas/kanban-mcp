"""Data model for a kanban board: config + valid-by-construction board."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass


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


class Section:
    """Owned section of a kanban board; tasks indexed by casefolded task id.

    Construct with a plain list of tasks; mutate via add/pop_task.
    """

    def __init__(self, title: str, tasks: Iterable[Task] = ()) -> None:
        self.title = title  # casefolded canonical name
        self._tasks: dict[str, Task] = {t.id.casefold(): t for t in tasks}

    @property
    def tasks(self) -> Mapping[str, Task]:
        """Tasks by casefolded id (read-only; mutate via add/pop_task)."""
        return self._tasks

    def task(self, id: str) -> Task | None:
        """Task by id (case-insensitive); None if absent."""
        return self._tasks.get(id.casefold())

    def add(self, task: Task) -> None:
        """Insert task, indexed by casefolded id."""
        self._tasks[task.id.casefold()] = task

    def pop_task(self, id: str) -> Task:
        """Remove and return the task with id (case-insensitive)."""
        return self._tasks.pop(id.casefold())


class Board:
    """Kanban board: owned sections indexed by casefolded title."""

    def __init__(self, sections: Iterable[Section] = ()) -> None:
        """Initialize a board.

        Args:
            sections: Initial sections of the board.
        """
        self._sections: dict[str, Section] = {s.title.casefold(): s for s in sections}
        self.next_id = 1  # task id counter (T<n>); the parser initializes it from the board file

    @property
    def sections(self) -> Mapping[str, Section]:
        """Sections by casefolded title (read-only; mutate via append)."""
        return self._sections

    def section(self, title: str) -> Section | None:
        """Section by title (case-insensitive); None if absent."""
        return self._sections.get(title.casefold())

    def append(self, title: str) -> Section:
        """Insert new section with given title.

        Raises:
            ValueError: if section already exists
        """
        key = title.casefold()
        if key in self._sections:
            raise ValueError(f"Tried to insert duplicate section {title}. Sections must be unique.")
        section = Section(key)
        self._sections[key] = section
        return section
