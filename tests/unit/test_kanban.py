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

    with pytest.raises(
        ValueError,
        match="cannot move task 'T1' from section 'todo' to section 'done': not permitted by kanban rules",
    ):
        kanban.move_task(CONFIG, board, "T1", "done")


def test_move_task_unknown_id_raises():
    board = models.Board(sections=[models.Section("todo", [T1])])

    with pytest.raises(ValueError):
        kanban.move_task(CONFIG, board, "T99", "refined")


def test_insert_task_happy_path():
    board = models.Board(sections=[models.Section("todo")])

    new_id = kanban.insert_task(CONFIG, board, "write parser")

    assert new_id == "T1"
    assert grouping(board) == {"todo": {"T1"}}
    todo = board.section("todo")
    assert todo is not None
    task = todo.task("T1")
    assert task is not None
    assert task.goal == "write parser"


def test_insert_task_creates_missing_todo_section():
    board = models.Board()

    new_id = kanban.insert_task(CONFIG, board, "write parser")

    assert new_id == "T1"
    assert grouping(board) == {"todo": {"T1"}}


def test_insert_task_assigns_fresh_id_when_goal_duplicated():
    board = models.Board(sections=[models.Section("todo")])

    first = kanban.insert_task(CONFIG, board, "write parser")
    second = kanban.insert_task(CONFIG, board, "write parser")

    assert (first, second) == ("T1", "T2")  # duplicates not handled: inserted again under a new id
    assert grouping(board) == {"todo": {"T1", "T2"}}
    assert board.next_id == 3
