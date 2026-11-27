"""Markdown IO for boards.

Board file: `<epic dir>/kanban.md`. Expected format:

    # Epic title          <- optional preamble, passed through verbatim
    ## TODO               <- a `##` line starts a section (name = rest of line)
    - T1: write parser    <- a task bullet: `- <id>: <goal>`
    - T2: wire server

Loading parses only sections owned by the MCP (per the Config); everything
else (preamble, non-owned sections) is ignored. A duplicate owned header is a
load error. A board location is an epic directory or a `.md` file
(resolve_board_path); an existing board file without a TODO section is
rejected as not a board. Writing re-reads the file immediately before writing
and merges: owned sections are rendered from the Board, un-managed content
verbatim.
"""

from __future__ import annotations

import os
import pathlib
import re
from typing import Iterable

from . import models

SECTION_RE = re.compile(r"^##(?P<title>.*)$")
BULLET_RE = re.compile(r"^-\s*(?P<id>[^:\s]+):(?P<goal>.*)$")
TASK_ID_RE = re.compile(r"^[Tt](\d+)$")

BOARD_FILENAME = "kanban.md"


def resolve_board_path(path: pathlib.Path) -> pathlib.Path:
    """Resolve a board location to its kanban.md file (ADR D2).

    Args:
        path: Epic directory or a direct path to a `.md` board file.

    Returns:
        `<dir>/kanban.md` for directories, else `path` unchanged.

    Raises:
        ValueError: If `path` is neither an existing directory nor a `.md`
            file — arbitrary files are never treated as boards.
    """
    if path.is_dir():
        return path / BOARD_FILENAME
    if path.suffix == ".md":
        return path
    raise ValueError(f"board path must be an epic directory or a .md file: {path}")


def load_board(path: pathlib.Path, config: models.Config) -> models.Board:
    """Load a board file into a Board (owned sections only).

    Args:
        path: Epic directory or path to the kanban.md file.
        config: Owned sections; everything else in the file is ignored.

    Returns:
        The board initialized with the parsed state; an empty board if the
        file does not exist.

    Raises:
        ValueError: If the path resolves to neither a directory nor a `.md`
            file, or the existing file has no TODO section (not a board).
    """
    path = resolve_board_path(path)
    if not path.exists():
        return models.Board()
    with path.open() as file:
        board = _parse_markdown(file.readlines(), config)
    todo_key = config.canonize("todo")
    if todo_key is not None and board.section(todo_key) is None:
        raise ValueError(f"not a kanban board (no TODO section): {path}")
    return board


def _parse_markdown(lines: Iterable[str], config: models.Config) -> models.Board:
    """Parse markdown lines into a Board of owned sections.

    The task counter (`board.next_id`) is set to one past the highest task
    id on the board (1 if there are no tasks).

    Args:
        lines: Lines of text the board was persisted to.
        config: Specifies which sections to parse.

    Returns:
        The parsed board.
    """
    board = models.Board()
    current: models.Section | None = None
    max_id = 0

    for line in lines:
        if match := SECTION_RE.match(line):
            title = match.group("title").strip()
            if title := config.canonize(title):
                current = board.append(title)
            else:
                current = None
        elif current is not None and (task := parse_task(line)):
            current.add(task)
            if id_num := TASK_ID_RE.match(task.id):
                max_id = max(max_id, int(id_num.group(1)))

    board.next_id = max_id + 1
    return board


def parse_task(line: str) -> models.Task | None:
    """Parse a task bullet line (format: see module docstring).

    Args:
        line: A single line of a board file.

    Returns:
        The parsed Task if `line` is a task bullet, else None.
    """
    if match := BULLET_RE.match(line):
        return models.Task(id=match.group("id").strip(), goal=match.group("goal").strip())
    
    return None


def render_board(board: models.Board) -> str:
    """Render a Board to markdown (format: see module docstring).

    Args:
        board: The board to render.

    Returns:
        The board rendered as markdown text.
    """
    out: list[str] = []
    for section in board.sections.values():
        out.append(f"## {section.title}\n")
        out.extend(f"- {task.id}: {task.goal}\n" for task in section.tasks.values())
    return "".join(out)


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
        yield from (f"- {t.id}: {t.goal}\n" for t in section.tasks.values())

    for line in lines:
        if match := SECTION_RE.match(line):
            if managed_key is not None:  # managed section completed: write it out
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


def write_board(path: pathlib.Path, board: models.Board) -> None:
    """Write a board file atomically.

    Re-reads the file immediately before writing and streams the merge (owned
    sections overlaid from the board, un-managed content verbatim) into a tmp
    file, then atomic os.replace. No locking (ADR D9). Creates the file (and
    parent directories) if it does not exist yet.

    Args:
        path: Epic directory or path to the kanban.md file.
        board: Board state to write.
    """
    path = resolve_board_path(path)
    tmp = path.with_name(path.name + ".tmp")
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True) if path.exists() else []
    with tmp.open("w", encoding="utf-8") as dst:
        for line in _merged_lines(lines, board):
            dst.write(line)
    os.replace(tmp, path)
