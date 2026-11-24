"""Kanban MCP server backed by a single Markdown board file.

Board format (rigid on purpose):

    # Board Title

    ## To Do
    - [ ] #k1: Buy milk @martin

    ## In Progress
    - [ ] #k2: Draft server

    ## Done
    - [x] #k3: Pick framework

Rules:
- One card = one bullet line.
- Card = `#k<uid>: title` (+ optional `@owner` and space-separated `+tags`).
- UIDs come from a monotonically increasing counter persisted next to the board.
- All read-modify-write cycles are guarded by a file lock.

Run:
    BOARD_PATH=~/kanban/board.md fastmcp run kanban_mcp.py

Dependencies:
    pip install fastmcp filelock
"""

from __future__ import annotations

import os
import re
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

from fastmcp import FastMCP
from filelock import FileLock

BOARD_PATH = Path(
    os.environ.get("BOARD_PATH", str(Path.home() / "kanban" / "board.md"))
).expanduser().resolve()

mcp = FastMCP("kanban")

# --- Board model -----------------------------------------------------------

CARD_RE = re.compile(
    r"^(?P<marker>\[[ xX]\])\s+"
    r"#k(?P<uid>\d+):\s*"
    r"(?P<title>.*?)"
    r"(?:\s+(?P<meta>(?:@\w+|\+\w+)(?:\s+(?:@\w+|\+\w+))*))?\s*$"
)
COLUMN_RE = re.compile(r"^##\s+(?P<title>.+?)\s*$")

DONE_SECTIONS = {"done", "complete", "completed", "finished"}


@dataclass
class Card:
    uid: int
    title: str
    done: bool
    owner: str | None
    tags: list[str]
    column: str


def _counter_path(board: Path) -> Path:
    return board.with_suffix(board.suffix + ".counter")


def _lock_path(board: Path) -> Path:
    return board.with_suffix(board.suffix + ".lock")


@contextmanager
def _board_lock(board: Path = BOARD_PATH) -> Iterator[None]:
    board.parent.mkdir(parents=True, exist_ok=True)
    with FileLock(str(_lock_path(board)), timeout=10):
        yield


def _next_uid(board: Path = BOARD_PATH) -> int:
    """Read-increment-persist the UID counter. Caller must hold the lock."""
    counter_file = _counter_path(board)
    try:
        current = int(counter_file.read_text().strip())
    except (FileNotFoundError, ValueError):
        current = 0
    uid = current + 1
    counter_file.write_text(str(uid))
    return uid


def _parse_board(text: str) -> tuple[str, list[tuple[str, list[str]]]]:
    """Parse into (title, [(column, [raw card lines])])."""
    board_title = "Board"
    columns: list[tuple[str, list[str]]] = []
    current: tuple[str, list[str]] | None = None

    for line in text.splitlines():
        if line.startswith("# ") and current is None:
            board_title = line[2:].strip()
        elif (match := COLUMN_RE.match(line)):
            current = (match.group("title"), [])
            columns.append(current)
        elif current is not None and line.strip():
            current[1].append(line)

    return board_title, columns


def _parse_card(line: str, column: str) -> Card | None:
    match = CARD_RE.match(line.lstrip("- ").strip())
    if not match:
        return None
    meta = match.group("meta") or ""
    owner = next((m[1:] for m in meta.split() if m.startswith("@")), None)
    tags = [m[1:] for m in meta.split() if m.startswith("+")]
    return Card(
        uid=int(match.group("uid")),
        title=match.group("title").strip(),
        done=match.group("marker").lower() == "[x]",
        owner=owner,
        tags=tags,
        column=column,
    )


def _default_columns() -> list[tuple[str, list[str]]]:
    return [("To Do", []), ("In Progress", []), ("Done", [])]


def _render(board_title: str, columns: list[tuple[str, list[str]]]) -> str:
    lines = [f"# {board_title}", ""]
    for title, cards in columns:
        lines += [f"## {title}", ""]
        lines += cards + [""]
    return "\n".join(lines).rstrip() + "\n"


def _load_columns(board: Path) -> list[tuple[str, list[str]]]:
    try:
        text = board.read_text(encoding="utf-8")
    except FileNotFoundError:
        return _default_columns()
    _, columns = _parse_board(text)
    if not columns:
        columns = _default_columns()
    # Ensure the canonical columns exist even on a hand-edited board.
    titles = [c[0].lower() for c in columns]
    for title in ("To Do", "In Progress", "Done"):
        if title.lower() not in titles:
            columns.append((title, []))
    return columns


def _save_board(board: Path, board_title: str, columns: list[tuple[str, list[str]]]) -> None:
    """Atomic write: temp file in the same directory, then os.replace."""
    board.parent.mkdir(parents=True, exist_ok=True)
    content = _render(board_title, columns)
    fd, tmp = tempfile.mkstemp(dir=board.parent, prefix=".board-", suffix=".md")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
        os.replace(tmp, board)
    except BaseException:
        os.unlink(tmp)
        raise


def _normalize_column(name: str, columns: list[tuple[str, list[str]]]) -> str:
    for title, _ in columns:
        if title.lower() == name.strip().lower():
            return title
    raise ValueError(
        f"Unknown column {name!r}. Available: " + ", ".join(t for t, _ in columns)
    )


def _iter_cards(columns: list[tuple[str, list[str]]]) -> Iterator[tuple[Card, str]]:
    for title, lines in columns:
        for line in lines:
            card = _parse_card(line, title)
            if card:
                yield card, line


def _find_card(uid: int, columns: list[tuple[str, list[str]]]) -> tuple[Card, int] | None:
    flat = list(_iter_cards(columns))
    for i, (card, _) in enumerate(flat):
        if card.uid == uid:
            return card, i
    return None


def _card_to_dict(card: Card) -> dict[str, object]:
    return {
        "uid": f"k{card.uid}",
        "title": card.title,
        "column": card.column,
        "done": card.done,
        "owner": card.owner,
        "tags": card.tags,
    }


def _board_response(board_title: str, columns: list[tuple[str, list[str]]]) -> dict[str, object]:
    return {
        "board": board_title,
        "columns": {
            title: [_card_to_dict(c) for c, _ in _iter_cards([(title, lines)])]
            for title, lines in columns
        },
    }


class BoardError(Exception):
    """User-visible board error."""


def _read_board(board: Path) -> tuple[str, list[tuple[str, list[str]]]]:
    if not board.exists():
        return "Board", _default_columns()
    return _parse_board(board.read_text(encoding="utf-8"))


# --- Tools -----------------------------------------------------------------


@mcp.tool
def list_cards(column: str | None = None) -> dict[str, object]:
    """List all cards, optionally filtered by column (e.g. 'To Do')."""
    board_title, columns = _read_board(BOARD_PATH)
    if column:
        _normalize_column(column, columns)
    cards = [
        _card_to_dict(card)
        for card, _ in _iter_cards(columns)
        if column is None or card.column.lower() == column.strip().lower()
    ]
    return {"board": board_title, "count": len(cards), "cards": cards}


@mcp.tool
def get_card(uid: str) -> dict[str, object]:
    """Get a single card by its uid, e.g. 'k3'."""
    board_title, columns = _read_board(BOARD_PATH)
    found = _find_card(_uid_int(uid), columns)
    if not found:
        raise BoardError(f"No card with uid #k{_uid_int(uid)}")
    card, _ = found
    return _card_to_dict(card)


@mcp.tool
def create_card(
    title: str,
    column: str = "To Do",
    owner: str | None = None,
    tags: list[str] | None = None,
) -> dict[str, object]:
    """Create a card in a column and return it with its new uid."""
    with _board_lock():
        board_title, columns = _read_board(BOARD_PATH)
        target = _normalize_column(column, columns)
        uid = _next_uid()
        meta = " ".join(
            ([f"@{owner}"] if owner else [])
            + [f"+{t.lstrip('+')}" for t in (tags or [])]
        )
        done = target.lower() in DONE_SECTIONS
        marker = "[x]" if done else "[ ]"
        line = f"- {marker} #k{uid}: {title}"
        if meta:
            line += f" {meta}"
        for name, lines in columns:
            if name == target:
                lines.append(line)
                break
        _save_board(BOARD_PATH, board_title, columns)
    return {
        "created": True,
        "card": {
            "uid": f"k{uid}",
            "title": title,
            "column": target,
            "done": done,
            "owner": owner,
            "tags": [t.lstrip("+") for t in (tags or [])],
        },
    }


@mcp.tool
def move_card(uid: str, to_column: str) -> dict[str, object]:
    """Move a card to another column, e.g. move 'k2' to 'Done'."""
    uid_int = _uid_int(uid)
    with _board_lock():
        board_title, columns = _read_board(BOARD_PATH)
        target = _normalize_column(to_column, columns)
        found = _find_card(uid_int, columns)
        if not found:
            raise BoardError(f"No card with uid #k{uid_int}")
        card, index = found
        # Remove from source column.
        flat_count = 0
        for ci, (name, lines) in enumerate(columns):
            for li, line in enumerate(lines):
                if _parse_card(line, name) and flat_count == index:
                    del columns[ci][1][li]
                    break
                flat_count += 1
            else:
                continue
            break
        # Re-render the card line for the target column.
        done = target.lower() in DONE_SECTIONS
        marker = "[x]" if done else "[ ]"
        meta = " ".join(
            ([f"@{card.owner}"] if card.owner else []) + [f"+{t}" for t in card.tags]
        )
        line = f"- {marker} #k{card.uid}: {card.title}"
        if meta:
            line += f" {meta}"
        for name, lines in columns:
            if name == target:
                lines.append(line)
                break
        _save_board(BOARD_PATH, board_title, columns)
    card.column = target
    card.done = done
    return {"moved": True, "card": _card_to_dict(card)}


@mcp.tool
def toggle_card_done(uid: str) -> dict[str, object]:
    """Toggle the checkbox of a card (marks done / undone in place)."""
    uid_int = _uid_int(uid)
    with _board_lock():
        board_title, columns = _read_board(BOARD_PATH)
        changed = False
        for name, lines in columns:
            for li, line in enumerate(lines):
                card = _parse_card(line, name)
                if card and card.uid == uid_int:
                    new = line.replace("[ ]", "[x]", 1) if "[ ]" in line else line.replace("[x]", "[ ]", 1)
                    lines[li] = new
                    changed = True
        if not changed:
            raise BoardError(f"No card with uid #k{uid_int}")
        _save_board(BOARD_PATH, board_title, columns)
    return {"toggled": True, "uid": f"k{uid_int}"}


@mcp.tool
def delete_card(uid: str) -> dict[str, object]:
    """Delete a card by uid. Returns what was deleted."""
    uid_int = _uid_int(uid)
    with _board_lock():
        board_title, columns = _read_board(BOARD_PATH)
        found = _find_card(uid_int, columns)
        if not found:
            raise BoardError(f"No card with uid #k{uid_int}")
        card, index = found
        flat_count = 0
        for ci, (name, lines) in enumerate(columns):
            for li, line in enumerate(lines):
                if _parse_card(line, name) and flat_count == index:
                    del columns[ci][1][li]
                    break
                flat_count += 1
            else:
                continue
            break
        _save_board(BOARD_PATH, board_title, columns)
    return {"deleted": True, "card": _card_to_dict(card)}


@mcp.tool
def rename_card(uid: str, new_title: str) -> dict[str, object]:
    """Rename a card by uid."""
    uid_int = _uid_int(uid)
    with _board_lock():
        board_title, columns = _read_board(BOARD_PATH)
        changed = False
        for name, lines in columns:
            for li, line in enumerate(lines):
                card = _parse_card(line, name)
                if card and card.uid == uid_int:
                    marker = "[x]" if card.done else "[ ]"
                    meta = " ".join(
                        ([f"@{card.owner}"] if card.owner else [])
                        + [f"+{t}" for t in card.tags]
                    )
                    new = f"- {marker} #k{card.uid}: {new_title}"
                    if meta:
                        new += f" {meta}"
                    lines[li] = new
                    changed = True
        if not changed:
            raise BoardError(f"No card with uid #k{uid_int}")
        _save_board(BOARD_PATH, board_title, columns)
    return {"renamed": True, "uid": f"k{uid_int}", "title": new_title}


# --- Helpers ----------------------------------------------------------------


def _uid_int(uid: str) -> int:
    cleaned = uid.lower().lstrip("#").removeprefix("k").rstrip(":")
    try:
        return int(cleaned)
    except ValueError:
        raise BoardError(f"Invalid uid {uid!r}; expected something like 'k3' or '#k3'") from None


if __name__ == "__main__":
    mcp.run()