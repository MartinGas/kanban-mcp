"""Pure kanban logic: free-standing rules acting on the board data model.

The rules own the dependency-order invariant: every mutation of the board restores it.
"""

from __future__ import annotations

from . import models


def move_task(config: models.Config, board: models.Board, id: str, target: str) -> None:
    """Move task ``id`` to section ``target``; the task itself is moved verbatim.

    IDs and section names match case-insensitively; the task keeps its
    original ID and is looked up in all owned sections. If the target section
    is owned but not on the board yet, it is created. Restores order of the target section
    by dependency after the move.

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
    section = board.get_or_create(target_key)
    section.add(task)
    section.order_by_after()


def insert_task(
    config: models.Config, board: models.Board, goal: str, is_after: list[str], is_before: list[str]
) -> str:
    """Insert a new task with `goal` into the TODO section and restores order.

    The id is taken from the board's counter (`board.next_id`, initialized at
    load) and the counter is incremented. Duplicates are not checked:
    an identical goal already on the board is inserted again under a fresh id.
    The new task is placed at its dependency-correct position immediately, so
    the section stays sorted.

    Args:
        config: Owned sections, permitted moves, and fixed-role sections.
        board: Board to modify in place.
        goal: One-line goal of the task (its acceptance criterion).
        is_after: Ids of tasks that should be finished before the new task first.
            Each must already be on the board.
        is_before: Ids of tasks that should be finished after the new task.
            Each must already be on the board. Expressed through after-marker
            on the target.

    Returns:
        The id assigned to the new task, e.g. 'T7'.

    Raises:
        ValueError: If no task with a dependency id exists on the board.
    """
    for dep in is_after + is_before:
        if not any(s.task(dep) is not None for s in board.sections.values()):
            raise ValueError(f"unknown dependency id: {dep!r} (no such task on the board)")

    section = board.get_or_create(config.todo_section)
    task = models.Task(id=f"T{board.next_id}", goal=goal, after=is_after)
    board.next_id += 1
    section.add(task)

    for dep in is_before:
        target_section = next(s for s in board.sections.values() if s.task(dep) is not None)
        target = target_section.task(dep)
        assert target is not None
        target.after.append(task.id.casefold())

    section.order_by_after()
    return task.id


def split_task(config: models.Config, board: models.Board, id: str, goals: list[str]) -> list[str]:
    """Split task ``id``: move parent verbatim to rejected, one fresh task per goal into todo.

    IDs and section names match case-insensitively. The parent keeps its ID
    and goal, retired in rejected; each goal becomes a fresh task with a new ID
    appended to todo in the given order, inheriting the parent's dependencies.
    Splitting is only allowed from sections where a move to
    the rejected section is permitted (e.g. not done or rejected). Everything is validated before
    the board is mutated, so a failed split leaves the board untouched. Re-stores board order after
    the split

    Creates the todo or rejected section if missing.

    Args:
        config: Owned sections, permitted moves, and fixed-role sections.
        board: Board to modify in place.
        id: Task identifier.
        goals: One-line goals of the new tasks, in order; must be non-empty.

    Returns:
        The IDs assigned to the new tasks, in order.

    Raises:
        ValueError: If `goals` is empty, the task is unknown, or the split is
            not permitted from the task's section.
    """
    if len(goals) == 0:
        raise ValueError(f"cannot split task {id!r} into zero tasks: goals must be non-empty")

    source = next((s for s in board.sections.values() if s.task(id) is not None), None)
    if source is None:
        raise ValueError(f"unknown task: {id!r}")

    if not config.can_move(source.title, config.rejected_section):
        raise ValueError(
            f"cannot split task {id!r} from section {source.title!r}: "
            f"moving to {config.rejected_section!r} is not permitted by kanban rules"
        )

    rejected_section = board.get_or_create(config.rejected_section)
    todo = board.get_or_create(config.todo_section)

    parent = source.pop_task(id)
    rejected_section.add(parent)
    rejected_section.order_by_after()

    new_ids: list[str] = []
    for goal in goals:
        task = models.Task(id=f"T{board.next_id}", goal=goal, after=list(parent.after))  # children inherit dependencies
        board.next_id += 1
        todo.add(task)
        new_ids.append(task.id)

    todo.order_by_after()
    return new_ids
