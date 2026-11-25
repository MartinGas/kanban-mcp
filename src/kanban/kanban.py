"""Pure kanban logic: free-standing rules acting on the board data model."""

from __future__ import annotations

from . import models


def move_task(config: models.Config, board: models.Board, id: str, target: str) -> None:
    """Move task ``id`` to section ``target``; the task itself is moved verbatim.

    IDs and section names match case-insensitively; the task keeps its
    original ID and is looked up in all owned sections. If the target section
    is owned but not on the board yet, it is created.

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
    source = next((s for s in board.sections.values() if s.task(id) is not None), None)
    if source is None:
        raise ValueError(f"unknown task: {id!r}")
    if not config.can_move(source.title, target_key):
        raise ValueError(
            f"cannot move task {id!r} from section {source.title!r} to section {target_key!r}: "
            "not permitted by kanban rules"
        )
    task = source.pop_task(id)
    destination = board.section(target_key)
    if destination is None:
        destination = board.append(target_key)
    destination.add(task)


def insert_task(config: models.Config, board: models.Board, goal: str) -> str:
    """Insert a new task with `goal` into the TODO section.

    The id is taken from the board's counter (`board.next_id`, initialized by
    the parser) and the counter is incremented. Duplicates are not checked:
    an identical goal already on the board is inserted again under a fresh id.

    Args:
        config: Owned sections and permitted moves; must own 'todo'.
        board: Board to modify in place.
        goal: One-line goal of the task (its acceptance criterion).

    Returns:
        The id assigned to the new task, e.g. 'T7'.

    Raises:
        ValueError: If the config does not own a 'todo' section.
    """
    todo_key = config.canonize("todo")
    if todo_key is None:
        raise ValueError("config does not own a 'todo' section")
    
    section = board.section(todo_key)
    if section is None:
        section = board.append(todo_key)
    
    task = models.Task(id=f"T{board.next_id}", goal=goal)
    board.next_id += 1
    section.add(task)
    return task.id
