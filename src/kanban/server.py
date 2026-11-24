"""FastMCP server: thin tool wrappers over ops, stdio transport by default."""

from __future__ import annotations

from fastmcp import FastMCP

mcp = FastMCP("kanban")


@mcp.tool
def list_tasks(board_path: str, sections: list[str] | None = None) -> dict[str, list[str]]:
    """List tasks on a kanban board.

    Args:
        board_path: Path to epic directory.
        sections: List of sections to include. If none are provided, returns tasks for all sections.

    Returns:
        Tasks grouped by section. Section requested that don't exist are dropped.
    """
    section_to_tasks = io.read_markdown(board_path)
    if sections is None:
        return {section: tasks for section, task in section_to_tasks.items()}
    
    return {section: tasks for section, task in section_to_tasks.items() if section in sections}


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
