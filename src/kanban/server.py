"""FastMCP server: thin tool wrappers over ops, stdio transport by default."""

from __future__ import annotations
from . import io
import pathlib

from fastmcp import FastMCP


# Canonical section order. `Info` holds epic-wide context, not tasks.
SECTION_NAMES: set[str] = {
    "todo",
    "refined",
    "in progress",
    "rejected",
    "blocked",
    "done",
}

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
    markdown = io.load_markdown(pathlib.Path(board_path))
    board = io.parse_markdown(markdown)
    
    canonical = {name.casefold() for name in SECTION_NAMES}
    if sections is None:
        wanted = canonical
    else:
        wanted = {s.casefold() for s in sections} & canonical

    return {s.title: [t.id for t in s.tasks] for s in board.sections if s.title.casefold() in wanted}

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
    pass

def main() -> None:
    """Run the MCP server (stdio)."""
    mcp.run()


if __name__ == "__main__":
    main()
