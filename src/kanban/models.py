"""Data model for a kanban board: config + valid-by-construction board.

General notes:
- Models always maintain casefolded strings for indices. External arguments need to be casefolded for lookup.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field


@dataclass
class Config:
    """What the MCP owns: its sections, the permitted moves, and the fixed-role sections.

    All names are stored casefolded, so matching is case-insensitive by
    construction and the sets can be used directly for computation.

    Attributes:
        sections: Owned section names (stored casefolded).
        permitted_moves: Casefolded source section mapped to the casefolded
            target sections a task may move to.
        todo_section: Entry-point section (casefolded); new tasks spawn here.
            Must be owned and must allow moving out.
        rejected_section: Terminal sink section (casefolded); retired tasks
            park here. Must be owned and must not allow moving out.
    """

    sections: frozenset[str]
    permitted_moves: dict[str, frozenset[str]]
    todo_section: str = "todo"
    rejected_section: str = "rejected"

    def __post_init__(self) -> None:
        self.sections = frozenset(s.casefold() for s in self.sections)
        self.permitted_moves = {
            source.casefold(): frozenset(t.casefold() for t in targets)
            for source, targets in self.permitted_moves.items()
        }
        self.todo_section = self.todo_section.casefold()
        self.rejected_section = self.rejected_section.casefold()
        for name in (self.todo_section, self.rejected_section):
            if name not in self.sections:
                raise ValueError(f"fixed section {name!r} must be one of the owned sections")

        if not self.permitted_moves.get(self.todo_section):
            raise ValueError(f"todo section {self.todo_section!r} must allow moving out of it")
        if self.permitted_moves.get(self.rejected_section):
            raise ValueError(f"rejected section {self.rejected_section!r} must not allow moving out of it")

    def canonize(self, title: str) -> str | None:
        """Canonicalize a section title.

        Args:
            title: Section title as written, any case.

        Returns:
            The casefolded canonical name if `title` is an owned section,
            else None.
        """
        key = title.casefold()
        return key if key in self.sections else None

    def can_move(self, source: str, target: str) -> bool:
        """Check whether a task may move between two sections.

        Args:
            source: Source section title (case-insensitive).
            target: Target section title (case-insensitive).

        Returns:
            True if the move is permitted by the config, else False.
        """
        return target.casefold() in self.permitted_moves.get(source.casefold(), frozenset())


@dataclass
class Task:
    """One task bullet on the board.

    Attributes:
        id: Unique identifier of the task within a board, e.g. 'T7'.
        goal: One-line goal of the task (its acceptance criterion).
        after: Ids of tasks that should be finished first, stored casefolded.
    """

    id: str
    goal: str
    after: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.after = [d.casefold() for d in self.after]


class Section:
    """Owned section of a kanban board; tasks indexed by casefolded task id.

    Construct with a plain list of tasks; mutate via add/pop_task.
    Tasks are kept in insertion order.

    Attributes:
        title: Casefolded canonical section name.
    """

    def __init__(self, title: str, tasks: Iterable[Task] = ()) -> None:
        """Initialize a section.

        Args:
            title: Section title; stored casefolded as the canonical name.
            tasks: Initial tasks of the section.
        """
        self.title = title.casefold()
        # Dicts preserve insertion order.
        self._tasks: dict[str, Task] = {}
        for t in tasks:
            self.add(t)

    @property
    def tasks(self) -> Mapping[str, Task]:
        """Tasks by casefolded id.

        Returns:
            Read-only mapping of casefolded task id to the associated Task. Iteration order
            is task order.
        """
        return self._tasks

    def task(self, id: str) -> Task | None:
        """Look up a task by id.

        Args:
            id: Task id (case-insensitive).

        Returns:
            The task with that id, or None if absent.
        """
        return self._tasks.get(id.casefold())

    def add(self, task: Task) -> None:
        """Insert a task, indexed by casefolded id at the end of the section.

        Args:
            task: The task to add; replaces any existing task with the same id.
        """
        key = task.id.casefold()
        self._tasks[key] = task

    def pop_task(self, id: str) -> Task:
        """Remove and return a task.

        Args:
            id: Task id (case-insensitive).

        Returns:
            The removed task.

        Raises:
            KeyError: If no task with `id` exists.
        """
        return self._tasks.pop(id.casefold())

    def order_by_after(self) -> None:
        """Re-order tasks in place so same-section dependencies come first.

        Sorts tasks into a stable topological order: dependents come after
        their dependencies, and the order of all other tasks remains as is.
        Dependencies on tasks in other sections and unknown ids impose no
        constraint.

        Raises:
            RuntimeError: If the after-relation contains a cycle within
                the section.
        """
        remaining = {id: task for id, task in self._tasks.items()}
        ordered: dict[str, Task] = {}

        def is_ready(task: Task) -> bool:
            return all(dep not in remaining for dep in task.after)

        while len(remaining) > 0:
            try:
                id, task = next(id_to_task for id_to_task in remaining.items() if is_ready(id_to_task[1]))
            except StopIteration:
                conflict = "\n".join(f"{t.id} -> {t.after}" for t in remaining.values())
                raise RuntimeError(f"Caught cycles in section {self.title}:\n{conflict}") from None

            # Dicts iterate in insertion order, so picking the first ready entry keeps the order stable.
            ordered[id] = task
            del remaining[id]

        self._tasks = ordered

    def _find_cycle(self) -> list[str] | None:
        """Detect a cycle in the section's after-graph by DFS.

        Returns:
            The casefolded ids of one cycle with the first id repeated at the
            end (e.g. ['t1', 't2', 't1']), or None if the graph is acyclic.
        """
        edges = {id: task.after for id, task in self._tasks.items()}
        gray, black = 1, 2
        color: dict[str, int] = {}
        stack: list[str] = []

        def visit(node: str) -> list[str] | None:
            color[node] = gray
            stack.append(node)
            for nxt in edges.get(node, ()):
                nxt_color = color.get(nxt)
                if nxt_color == black:
                    continue

                if nxt_color == gray:
                    return stack[stack.index(nxt) :] + [nxt]

                if (found := visit(nxt)) is not None:
                    return found

            stack.pop()
            color[node] = black
            return None

        for node in edges:
            if color.get(node) is not None:
                continue
            if (cycle := visit(node)) is not None:
                return cycle

        return None


class Board:
    """Kanban board: owned sections indexed by casefolded title.

    Attributes:
        next_id: Task id counter (T<n>) for new tasks; the parser initializes
            it from the board's task ids, in-place construction defaults to 1.
    """

    def __init__(self, sections: Iterable[Section] = ()) -> None:
        """Initialize the board.

        The next counter always starts at 1. It needs to be set externally by the parser.

        Args:
            sections: Initial sections of the board.
        """
        self._sections: dict[str, Section] = {s.title: s for s in sections}
        self.next_id = 1

    @property
    def sections(self) -> Mapping[str, Section]:
        """Sections by casefolded title.

        Returns:
            Read-only mapping of casefolded title to Section.
        """
        return self._sections

    def section(self, title: str) -> Section | None:
        """Look up a section by title.

        Args:
            title: Section title (case-insensitive).

        Returns:
            The section with that title, or None if absent.
        """
        return self._sections.get(title.casefold())

    def find_task(self, id: str) -> tuple[Section, Task] | None:
        """Look up a task by id across all sections.

        Args:
            id: Task id (case-insensitive).

        Returns:
            The (section, task) pair of the task with that id, or None if absent.
        """
        for section in self._sections.values():
            if (task := section.task(id)) is not None:
                return section, task
        return None

    def lookup(self, id: str) -> tuple[Section, Task]:
        """Look up a task by id across all sections, expecting it to exist.

        Args:
            id: Task id (case-insensitive).

        Returns:
            The (section, task) pair of the task with that id.

        Raises:
            ValueError: If no task with that id exists on the board.
        """
        found = self.find_task(id)
        if found is None:
            raise ValueError(f"unknown task: {id!r}")
        return found

    def get_or_create(self, title: str) -> Section:
        """Obtain section by title, creating it if absent.
        Args:
            title: Section title (case-insensitive).

        Returns:
            The existing section, or a newly created one.
        """
        key = title.casefold()
        section = self._sections.get(key)
        if section is None:
            section = Section(key)
            self._sections[key] = section
        return section
