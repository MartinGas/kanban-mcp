"""FastMCP server: thin tool wrappers over kanban logic + io, stdio transport by default."""

from __future__ import annotations
from . import io, kanban, models
import pathlib

from fastmcp import FastMCP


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
        board_path: Path to epic directory.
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
def move_task(board_path: str, id: str, target: str) -> None:
    """Move a task verbatim to another section.

    Args:
        board_path: Path to epic directory.
        id: task identifier, e.g. 'T7'.
        target: target section to move ID to.
    
    Raises:
        ValueError: If task cannot be moved to targeted section.
    """
    path = pathlib.Path(board_path)
    board = io.load_board(path, config)
    kanban.move_task(config, board, id, target)
    io.write_board(path, board)

def main() -> None:
    """Run the MCP server (stdio)."""
    mcp.run()


if __name__ == "__main__":
    main()
