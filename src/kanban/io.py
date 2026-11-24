"""All file IO for boards: reference resolution, locking, atomic writes, and
the markdown format (parse/render).

Board file: `<epic dir>/kanban.md`. Format:
- Lines before the first `##` are the preamble (title, `Next:` counter) — kept raw.
- A line starting with `##` starts a section; the section name is the rest of
  the line, stripped.
- Below a section header, bullet lines `- ID: goal` are tasks; all other lines
  are kept verbatim but are not tasks.
"""

from __future__ import annotations

import os
import re
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from filelock import FileLock

import models

BOARD_FILE = "kanban.md"
SECTION_RE = re.compile(r"^##(?P<title>.*)$")
BULLET_RE = re.compile(r"^-\s*(?P<id>[^:\s]+):(?P<goal>.*)$")

def parse_board(board_dir: Path) -> models.Board:
    """Parse tasks and group by sections.

    Format: sections are lvl2 headings, tasks are dash-bullets.

    Args:
        board_dir: Epic directory where board lives.

    Returns:
        Mapping from lower case section name to task list. 
    """
    sections: list[tuple[str, list[str]]] = []
    current: list[str] | None = None
    for line in text.splitlines():
        if match := SECTION_RE.match(line):
            current = []
            sections.append((match.group("title").strip(), current))
        elif current is None:
            preamble.append(line)
        else:
            current.append(line)
    return preamble, sections


def parse_task(line: str) -> tuple[str, str] | None:
    """Parse a bullet line `- ID: goal` into (id, goal); None if not a task."""
    if match := BULLET_RE.match(line):
        return match.group("id"), match.group("goal").strip()
    return None
