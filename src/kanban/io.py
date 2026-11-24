"""Markdown IO for boards.

Board file: `<epic dir>/kanban.md`. Format:
- A line starting with `##` starts a section; the section name is the rest of
  the line, stripped.
- Below a section header, bullet lines `- ID: goal` are tasks.

Only sections owned by the MCP (per the Config) are parsed into the model;
everything else (preamble, non-owned sections) is ignored. A duplicate owned
header is a load error.
"""

from __future__ import annotations

import os
import pathlib
import re
from typing import Iterable

from . import models

SECTION_RE = re.compile(r"^##(?P<title>.*)$")
BULLET_RE = re.compile(r"^-\s*(?P<id>[^:\s]+):(?P<goal>.*)$")


def load_board(path: pathlib.Path, config: models.Config) -> models.Board:
    """Load a board file into a Board (owned sections only)."""
    with path.open() as file:
        return _parse_markdown(file.readlines(), config)


def _parse_markdown(lines: Iterable[str], config: models.Config) -> models.Board:
    """Parse markdown lines into a Board of owned sections."""
    board = models.Board()
    current: models.Section | None = None

    for line in lines:
        if match := SECTION_RE.match(line):
            title = match.group("title").strip()
            if title := config.canonize(title):
                current = board.append(title)
            else:
                current = None
        elif current is not None and (task := parse_task(line)):
            current.tasks.append(models.Task(id=task[0], goal=task[1]))

    return board


def parse_task(line: str) -> tuple[str, str] | None:
    """Parse a bullet line `- ID: goal` into (id, goal); None if not a task."""
    if match := BULLET_RE.match(line):
        return match.group("id"), match.group("goal").strip()
    return None
