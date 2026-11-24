"""Unit tests for kanban.move_task (pure logic, boards built in place)."""

import pytest

from kanban import kanban, models

CONFIG = models.Config(
    sections=frozenset({"todo", "refined", "in progress", "done"}),
    permitted_moves={
        "todo": frozenset({"refined"}),
        "refined": frozenset({"in progress", "done"}),
        "in progress": frozenset({"done"}),
        "done": frozenset(),
    },
)

T1 = models.Task(id="T1", goal="write parser")


def grouping(board: models.Board) -> dict[str, set[str]]:
    return {title: {t.id for t in s.tasks.values()} for title, s in board.sections.items()}


def test_move_task_moves_to_permitted_section():
    board = models.Board(sections=[models.Section("refined"), models.Section("todo", [T1])])

    kanban.move_task(CONFIG, board, "T1", "refined")

    assert grouping(board) == {"todo": set(), "refined": {"T1"}}


def test_move_task_creates_missing_target_section():
    board = models.Board(sections=[models.Section("todo", [T1])])

    kanban.move_task(CONFIG, board, "T1", "refined")

    assert grouping(board) == {"todo": set(), "refined": {"T1"}}


def test_move_task_target_is_case_insensitive():
    board = models.Board(sections=[models.Section("todo", [T1])])

    kanban.move_task(CONFIG, board, "T1", "REFINED")

    assert grouping(board) == {"todo": set(), "refined": {"T1"}}


def test_move_task_id_is_case_insensitive():
    board = models.Board(sections=[models.Section("todo", [T1])])

    kanban.move_task(CONFIG, board, "t1", "refined")

    assert grouping(board) == {"todo": set(), "refined": {"T1"}}


def test_move_task_unknown_target_raises():
    board = models.Board(sections=[models.Section("todo", [T1])])

    with pytest.raises(ValueError):
        kanban.move_task(CONFIG, board, "T1", "info")


def test_move_task_not_permitted_raises():
    board = models.Board(sections=[models.Section("todo", [T1])])

    with pytest.raises(ValueError):
        kanban.move_task(CONFIG, board, "T1", "done")


def test_move_task_unknown_id_raises():
    board = models.Board(sections=[models.Section("todo", [T1])])

    with pytest.raises(ValueError):
        kanban.move_task(CONFIG, board, "T99", "refined")
