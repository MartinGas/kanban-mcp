"""Data model for a kanban board."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

@dataclass
class Task:
    """One task bullet on the board."""

    id: str
    """Unique identifier of the task within a board."""
    
    goal: str
    """Goal of the task as a one-line acceptance criterion."""

@dataclass
class Section:
    """Section within a kanban board that maintains a list of tasks"""

    title: str
    tasks: list[Task] = field(default_factory=list)

@dataclass
class Board:
    """Kanban board."""

    sections: list[Section] = field(default_factory=list)