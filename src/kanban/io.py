"""Markdown IO for boards.

Board file: `<epic dir>/kanban.md`. Expected format:

    # Epic title          <- optional preamble, passed through verbatim
    ## TODO               <- a `##` line starts a section (name = rest of line)
    - T1: write parser    <- a task bullet: `- <id>: <goal>` (id: alphanumeric; ids are
                             case-insensitive and unique per board; MCP-generated ids are `T<n>`)
    - T2: wire server ?T1 <- optional trailing `?id1,id2` marker: finish those first.
                             A goal must not end in `?<word>`: it is always parsed as a marker
"""

from __future__ import annotations

import os
import pathlib
import re
from collections.abc import Iterable
from types import TracebackType

import filelock

from . import models

SECTION_RE = re.compile(r"^##(?P<title>.*)$")
TASK_ID_PATTERN = r"[A-Za-z0-9]+"
AUTO_ID_RE = re.compile(r"^[Tt](\d+)$")  # format of MCP-generated ids; feeds the next_id counter
DEPS_PATTERN = rf"{TASK_ID_PATTERN}(?:\s*,\s*{TASK_ID_PATTERN})*"
TASK_RE = re.compile(
    rf"^-\s*(?P<id>{TASK_ID_PATTERN}):(?P<goal>.*?)"
    rf"(?:\s*\?(?P<deps>{DEPS_PATTERN}))?\s*$"
)

BOARD_FILENAME = "kanban.md"


class BoardSession:
    """Context manager for one board session: lock, load, persist on clean exit.

    Abstracts out file handling including locking to prevent race conditions.
    The board is written back only if the context closes without exception,
    so a failed edit never touches the file.

    For now: read-only access also writes the file.
    """

    LOCK_TIMEOUT_SECONDS: int = 10
    """Time in seconds after which an error will be raised if the lock isn't acquired."""

    def __init__(self, path: pathlib.Path, config: models.Config) -> None:
        """Create new session.

        Args:
            path: Epic directory or path to the kanban.md file.
            config: Configuration for the board.
        """
        if path.is_dir():
            self._board_file = path / BOARD_FILENAME
        elif path.suffix == ".md":
            self._board_file = path
        else:
            raise ValueError(f"board path must be an epic directory or a .md file: {path}")

        self._config = config
        self._lock = filelock.FileLock(
            self._board_file.with_name(self._board_file.name + ".lock"), timeout=self.LOCK_TIMEOUT_SECONDS
        )
        self._board: models.Board | None = None

    def __enter__(self) -> models.Board:
        """Acquire the board's lock and load it.

        Returns:
            The parsed board.

        Raises:
            ValueError: If the board is locked by another process or the file
                is not a board.
        """
        try:
            self._lock.acquire()
        except filelock.Timeout:
            raise ValueError(f"board is locked by another process: {self._board_file}") from None
        try:
            self._board = self._load()
        except BaseException:
            self._lock.release()
            raise
        return self._board

    def _load(self) -> models.Board:
        """Load the board file into a Board (owned sections only).

        Returns:
            The parsed board; an empty board if the file does not exist.

        Raises:
            ValueError: If the existing file has no TODO section (not a board).
        """
        if not self._board_file.exists():
            return models.Board()
        with self._board_file.open() as file:
            board = _parse_markdown(file.readlines(), self._config)
        todo_key = self._config.canonize("todo")
        if todo_key is not None and board.section(todo_key) is None:
            raise ValueError(f"not a kanban board (no TODO section): {self._board_file}")
        return board

    def _write(self) -> None:
        """Write the board file atomically (called on clean exit, under lock).

        Re-reads the file immediately before writing and streams the merge
        (owned sections overlaid from the board, un-managed content verbatim)
        into a tmp file, then atomic os.replace. Creates the file (and parent
        directories) if it does not exist yet.
        """
        board = self._board
        assert board is not None
        path = self._board_file
        tmp = path.with_name(path.name + ".tmp")
        path.parent.mkdir(parents=True, exist_ok=True)
        lines = path.read_text(encoding="utf-8").splitlines(keepends=True) if path.exists() else []
        with tmp.open("w", encoding="utf-8") as dst:
            for line in _merged_lines(lines, board):
                dst.write(line)
        os.replace(tmp, path)

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> bool:
        try:
            if exc_type is None and self._board is not None:
                self._write()
        finally:
            self._lock.release()
        return False


def _parse_markdown(lines: Iterable[str], config: models.Config) -> models.Board:
    """Parse markdown lines into a Board of owned sections.

    Args:
        lines: Lines of text the board was persisted to.
        config: Specifies which sections to parse.

    Returns:
        The parsed board.
    """
    board = models.Board()
    current: models.Section | None = None

    for line in lines:
        if match := SECTION_RE.match(line):
            title = match.group("title").strip()
            if title := config.canonize(title):
                current = board.get_or_create(title)
            else:
                current = None
        elif current is not None and (task := _parse_task(line)):
            current.add(task)

    board.next_id = _determine_next_id(board)

    # Drop unknown dependency ids and restore dependency order
    known_ids = {t.id.casefold() for s in board.sections.values() for t in s.tasks.values()}
    for section in board.sections.values():
        for task in section.tasks.values():
            task.after = [d for d in task.after if d in known_ids]

        section.order_by_after()

    return board


def _determine_next_id(board: models.Board) -> int:
    """Determine task ID number that's 1 greater then the greatest conformant task ID on the board.

    Conformant task ID matches regex format in `AUTO_ID_RE`.

    Args:
        board: Provides task identifiers.
    """
    task_ids = [t.id for s in board.sections.values() for t in s.tasks.values()]
    matching_task_numbers = [int(match.group(1)) for id in task_ids if (match := AUTO_ID_RE.match(id)) is not None]
    return max(matching_task_numbers, default=0) + 1


def _parse_task(line: str) -> models.Task | None:
    """Parse a task bullet line.

    See module docstring for details on format.

    Args:
        line: A single line of a board file.

    Returns:
        The parsed Task if `line` is a task bullet, else None.
    """
    if match := TASK_RE.match(line):
        deps = match.group("deps")
        after = [d.strip() for d in deps.split(",")] if deps is not None else []
        return models.Task(id=match.group("id"), goal=match.group("goal").strip(), after=after)

    return None


def _render_task(task: models.Task) -> str:
    """Render a task bullet line (format: see module docstring).

    Args:
        task: The task to render.

    Returns:
        The bullet line, with the `?T1,T2` marker if the task has dependencies.
    """
    line = f"- {task.id}: {task.goal}"
    if task.after:
        line += f" ?{','.join(task.after)}"
    return line + "\n"


def _merged_lines(lines: Iterable[str], board: models.Board) -> Iterable[str]:
    """Stream merged file lines, preserving their order.

    Un-managed content passes through verbatim; a managed (owned) section is
    consumed without streaming and written out from the board once it
    completes. Board sections not present in the file are appended at the end.

    Args:
        lines: Current board lines.
        board: Board state overlaid onto the owned sections.

    Yields:
        The merged file lines, in order.
    """
    seen: set[str] = set()
    managed_key: str | None = None

    def render(key: str) -> Iterable[str]:
        section = board.sections[key]
        yield f"## {section.title}\n"
        yield from (_render_task(t) for t in section.tasks.values())

    for line in lines:
        if match := SECTION_RE.match(line):
            if managed_key is not None:  # managed section completed: write
                yield from render(managed_key)
                seen.add(managed_key)
                managed_key = None

            key = match.group("title").strip()
            if (section := board.section(key)) is not None:
                managed_key = section.title  # casefolded key, as stored on the board
                continue

        if managed_key is None:
            yield line if line.endswith("\n") else line + "\n"

    # flush remaining bit
    if managed_key is not None:
        yield from render(managed_key)
        seen.add(managed_key)
    # output sections created
    for key in board.sections:
        if key not in seen:
            yield from render(key)
