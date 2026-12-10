"""FastMCP server: thin tool wrappers over kanban logic + io, stdio transport by default."""

from __future__ import annotations

import pathlib

from fastmcp import FastMCP

from . import io, kanban, models

# Canonical section order. `Info` holds epic-wide context, not tasks.
SECTION_NAMES = frozenset([
    "todo",
    "refined",
    "in progress",
    "rejected",
    "blocked",
    "done",
])
PERMITTED_MOVES = {
    "todo": frozenset(["refined", "rejected"]),
    "refined": frozenset(["in progress", "rejected"]),
    "in progress": frozenset(["done", "blocked", "rejected"]),
    "rejected": frozenset([]),
    "blocked": frozenset(["in progress", "rejected"]),
    "done": frozenset([]),
}

config = models.Config(SECTION_NAMES, PERMITTED_MOVES)

mcp = FastMCP("kanban")


@mcp.tool
def list_tasks(board_path: str, sections: list[str] | None = None) -> dict[str, list[str]]:
    """List tasks on a kanban board.

    Args:
        board_path: Path to the epic directory or to the kanban.md file itself.
        sections: List of sections to include. If none are provided, returns tasks for all sections.

    Returns:
        Tasks grouped by lowercased section. Section requested that don't exist are dropped.
    """
    board = io.load_board(pathlib.Path(board_path), config)

    if sections is None:
        wanted = config.sections
    else:
        wanted = {canonized for s in sections if (canonized := config.canonize(s)) is not None}
    return {
        title: [t.id for t in s.tasks.values()]
        for title, s in board.sections.items()
        if title in wanted
    }

@mcp.tool
def insert_task(
    board_path: str, goal: str, is_after: list[str] | None = None, is_before: list[str] | None = None
) -> str:
    """Insert task as TODO into board.

    Tasks are characterized by their goal.
    Good goals are easy to verify and offer a clear path how to achieve them.

    Args:
        board_path: Path to the epic directory or to the kanban.md file itself.
        goal: Describes the goal of the task.
        is_after: Ids of tasks that should be finished first. Ppersisted as a
            `?T1,T2` marker on the new task's bullet. Each must exist on the board already.
        is_before: Ids of tasks that should be finished after the new task. Persisted as a marker on 
            the existing dependent task. Each must exist on the board already.

    Returns:
        Task ID for the newly inserted task.
    """
    path = pathlib.Path(board_path)
    board = io.load_board(path, config)
    new_id = kanban.insert_task(config, board, goal, is_after or [], is_before or [])
    io.write_board(path, board)
    return new_id

@mcp.tool
def move_task(board_path: str, id: str, target: str) -> None:
    """Move a task verbatim to another section.

    Args:
        board_path: Path to the epic directory or to the kanban.md file itself.
        id: Task identifier, e.g. 'T7'.
        target: Target section to move ID to.

    Raises:
        ValueError: If the task cannot be moved to the targeted section.
    """
    path = pathlib.Path(board_path)
    board = io.load_board(path, config)
    kanban.move_task(config, board, id, target)
    io.write_board(path, board)


@mcp.tool
def split_task(board_path: str, id: str, goals: list[str]) -> list[str]:
    """Split a task into new tasks.

    The task moves verbatim to the rejected section (its id is retired, never
    reused) and one new task per goal is inserted into the todo section under
    a fresh id, so the dev loop restarts on the parts. Only allowed from
    sections where a move to rejected is permitted.

    Args:
        board_path: Path to the epic directory or to the kanban.md file itself.
        id: Task identifier, e.g. 'T7'.
        goals: One-line goals of the new tasks, in order; must be non-empty.

    Returns:
        The ids assigned to the new tasks, in order.

    Raises:
        ValueError: If the task is unknown, goals are empty, or the split is
            not permitted from the task's section.
    """
    path = pathlib.Path(board_path)
    board = io.load_board(path, config)
    new_ids = kanban.split_task(config, board, id, goals)
    io.write_board(path, board)
    return new_ids


def main() -> None:
    """Run the MCP server (stdio)."""
    mcp.run()


if __name__ == "__main__":
    main()
