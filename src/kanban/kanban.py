"""Pure kanban logic: free-standing rules acting on the board data model."""

from __future__ import annotations

from . import models


def move_task(config: models.Config, board: models.Board, id: str, target: str) -> None:
    """Move task ``id`` to section ``target``; the task itself is moved verbatim.

    IDs and section names match case-insensitively; the task keeps its
    original ID. If the target section is owned but not on the board yet,
    it is created.

    Args:
        config: Owned sections and permitted moves between them.
        board: Board to modify in place.
        id: Task identifier, e.g. 'T7' (case-insensitive).
        target: Target section (case-insensitive); must be an owned section.

    Raises:
        ValueError: If the target is not an owned section, the task is
            unknown, or the move is not permitted by the config.
    """
    target_key = config.canonize(target)
    if target_key is None:
        raise ValueError(f"unknown target section: {target!r}")
    
    matches = [(s, t) for s in board.sections for t in s.tasks if t.id.casefold() == id.casefold()]
    if not matches:
        raise ValueError(f"unknown task: {id!r}")
    
    source, task = matches[0]
    if not config.can_move(source.title, target_key):
        raise ValueError(f"move {source.title!r} -> {target_key!r} not permitted")
    
    source.tasks.remove(task)
    destination = next((s for s in board.sections if s.title == target_key), None)
    if destination is None:
        destination = board.append(target_key)
    destination.tasks.append(task)
