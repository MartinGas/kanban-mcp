"""Markdown parsing for boards.

Board file: `<epic dir>/kanban.md`. Format:
- A line starting with `##` starts a section; the section name is the rest of
  the line, stripped.
- Below a section header, bullet lines `- ID: goal` are tasks. Everything
  before the first section header and every non-bullet line is ignored.
"""

from __future__ import annotations
import pathlib
from typing import Iterable

import re

from . import models

SECTION_RE = re.compile(r"^##(?P<title>.*)$")
BULLET_RE = re.compile(r"^-\s*(?P<id>[^:\s]+):(?P<goal>.*)$")

def load_markdown(path: pathlib.Path) -> models.Board:
    """Load Markdown file into list of lines"""
    with path.open() as file:
        return parse_markdown(file.readlines())

def parse_markdown(markdown: str | Iterable[str]) -> models.Board:
    """Parse markdown into a Board.

    Accepts raw text or an iterable of lines. Sections are lvl2 headings
    (`## ...`), tasks are dash-bullets (`- ID: goal`).
    """
    lines = markdown.splitlines() if isinstance(markdown, str) else markdown
    board = models.Board()
    current: models.Section | None = None
    for line in lines:
        if match := SECTION_RE.match(line):
            current = models.Section(title=match.group("title").strip().lower())
            board.sections.append(current)
        elif current is not None and (task := parse_task(line)):
            current.tasks.append(models.Task(id=task[0], goal=task[1]))
    return board


def parse_task(line: str) -> tuple[str, str] | None:
    """Parse a bullet line `- ID: goal` into (id, goal); None if not a task."""
    if match := BULLET_RE.match(line):
        return match.group("id"), match.group("goal").strip()
    return None
