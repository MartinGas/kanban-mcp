"""FastMCP server: thin tool wrappers over ops, stdio transport by default."""

from __future__ import annotations

from fastmcp import FastMCP

from . import ops, storage

mcp = FastMCP("kanban")


@mcp.tool
def list_tasks(board: str, section: str | None = None) -> dict[str, object]:
    """List tasks on a kanban board.

    Args:
        board: epic slug (resolves to .cache/<slug>/kanban.md under the
            project root) or a path to a kanban.md file.
        section: optional section filter (TODO, Refined, In Progress,
            Rejected, Blocked, Done); omit for all sections.

    Returns:
        Dict with board path, total count, and tasks grouped by section.
    """
    return ops.list_tasks(storage.resolve_board_path(board), section)


@mcp.tool
def move_task(board: str, id: str, target: str) -> dict[str, object]:
    """Move a task to another section.

    The board bullet is moved verbatim and `Status:` in the task's file
    (tasks/<id>.md next to the board) is stamped in the same step.

    Args:
        board: epic slug or path to a kanban.md file (see list_tasks).
        id: task label, e.g. 'T7'.
        target: target section, one of TODO, Refined, In Progress, Rejected,
            Blocked, Done.

    Returns:
        Dict with the moved task; "task_file" reports "updated" or "missing".
    """
    return ops.move_task(storage.resolve_board_path(board), id, target)


def main() -> None:
    """Run the MCP server (stdio)."""
    mcp.run()


if __name__ == "__main__":
    main()
