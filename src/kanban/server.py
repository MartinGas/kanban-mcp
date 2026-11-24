"""FastMCP server: thin tool wrappers over ops, stdio transport by default."""

from __future__ import annotations

from fastmcp import FastMCP

mcp = FastMCP("kanban")


@mcp.tool
def list_tasks(board_name: str, sections: list[str] | None = None) -> dict[str, list[str]]:
    """List tasks on a kanban board.

    Args:
        board_name: Name of the board.
        sections: List of sections to include. If none are provided, returns tasks for all sections.

    Returns:
        Tasks grouped by section. Section requested that don't exist are dropped.
    """
    pass


@mcp.tool
def move_task(board_name: str, id: str, target: str) -> None:
    """Move a task verbatim to another section.

    Args:
        board_name: Name of the board.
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
