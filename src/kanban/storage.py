"""Board file locations, locking, and atomic writes."""

from __future__ import annotations

import os
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from filelock import FileLock

from .md import parse_board, render_board
from .models import Board


def resolve_board_path(board: str, root: Path | None = None) -> Path:
    """Resolve a board reference to a kanban.md path.

    A reference ending in '.md' or containing a path separator is treated as
    a path (relative to root); anything else is an epic slug and resolves to
    <root>/.cache/<slug>/kanban.md.
    """
    root = (root or Path.cwd()).resolve()
    ref = Path(board).expanduser()
    if ref.suffix == ".md" or ref.parent != Path("."):
        return (ref if ref.is_absolute() else root / ref).resolve()
    return (root / ".cache" / board / "kanban.md").resolve()


@contextmanager
def board_lock(board: Path, timeout: float = 10) -> Iterator[None]:
    """Hold the board's file lock for a read-modify-write cycle."""
    board.parent.mkdir(parents=True, exist_ok=True)
    with FileLock(str(board.with_name(board.name + ".lock")), timeout=timeout):
        yield


def atomic_write(path: Path, text: str) -> None:
    """Write text to path atomically (tmp file in same dir + os.replace)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
        os.replace(tmp, path)
    except BaseException:
        os.unlink(tmp)
        raise


def load_board(path: Path) -> Board | None:
    """Load and parse a board file; None if it does not exist."""
    if not path.exists():
        return None
    board = parse_board(path.read_text(encoding="utf-8"))
    board.path = path
    return board


def save_board(board: Board) -> None:
    """Render and atomically save a board to its path."""
    if board.path is None:
        raise ValueError("board.path is not set")
    atomic_write(board.path, render_board(board))
