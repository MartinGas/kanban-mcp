"""Operations behind the MCP tools.

Each mutating operation is a read-modify-write on the board file guarded by
the board lock; the task file is updated in the same step (SKILL.md
invariant: never claim a status that isn't on disk).
"""

from __future__ import annotations

import re
from pathlib import Path

from . import md, storage
from .models import TASK_SECTIONS, BoardError

STATUS_RE = re.compile(r"^Status:.*$", re.MULTILINE)


def list_tasks(board_path: Path, section: str | None = None) -> dict[str, object]:
    """List tasks on a board, optionally filtered to one section.

    Args:
        board_path: resolved path to a kanban.md file.
        section: section name (case-insensitive) or None for all sections.

    Returns:
        {"board", "count", "sections": {section: [{"label", "goal", "section"}]}}.
        A missing board file yields empty sections.
    """
    wanted = md.normalize_section(section) if section else None
    board = storage.load_board(board_path)
    sections: dict[str, list[dict[str, str]]] = {}
    count = 0
    if board is not None:
        for task, sec, _ in md.iter_tasks(board):
            if sec.title == "Info":
                continue
            if wanted and task.section != wanted:
                continue
            sections.setdefault(task.section, []).append(
                {"label": task.label, "goal": task.goal, "section": task.section}
            )
            count += 1
    return {"board": str(board_path), "count": count, "sections": sections}


def move_task(board_path: Path, task_id: str, target: str) -> dict[str, object]:
    """Move a task bullet verbatim to a target section.

    The bullet line is moved as-is (never reworded); `Status: <target>` is
    stamped into tasks/<label>.md next to the board when that file exists.

    Pre: board file exists, task_id exists on the board, target is a task
    section (not Info).
    """
    label = md.normalize_label(task_id)
    tgt = md.normalize_section(target)
    if tgt not in TASK_SECTIONS:
        raise BoardError(
            f"Cannot move a task into {tgt!r}; target must be one of: {', '.join(TASK_SECTIONS)}"
        )
    with storage.board_lock(board_path):
        board = storage.load_board(board_path)
        if board is None:
            raise BoardError(f"Board not found: {board_path}")
        located = md.find_task(board, label)
        if located is None:
            raise BoardError(f"No task {label} on board {board_path}")
        section, i = located
        line = section.lines.pop(i)
        md.ensure_section(board, tgt).lines.append(line)
        storage.save_board(board)
        file_state = _stamp_task_status(board_path, label, tgt)
    return {"moved": True, "task": {"label": label, "section": tgt}, "task_file": file_state}


def _stamp_task_status(board_path: Path, label: str, section: str) -> str:
    """Set `Status: <section>` in tasks/<label>.md.

    Lenient: a missing task file or a missing Status line is reported
    ("missing" / appended), never raised.
    """
    task_file = board_path.parent / "tasks" / f"{label}.md"
    if not task_file.exists():
        return "missing"
    text = task_file.read_text(encoding="utf-8")
    if STATUS_RE.search(text):
        text = STATUS_RE.sub(f"Status: {section}", text, count=1)
    else:
        text = text.rstrip() + f"\n\nStatus: {section}\n"
    storage.atomic_write(task_file, text)
    return "updated"
