"""Unit tests for kanban.move_task (pure logic, boards built in place)."""

import pytest

from kanban import kanban, models

CONFIG = models.Config(
    sections=frozenset({"todo", "refined", "in progress", "done", "rejected"}),
    permitted_moves={
        "todo": frozenset({"refined", "rejected"}),
        "refined": frozenset({"in progress", "done", "rejected"}),
        "in progress": frozenset({"done", "rejected"}),
        "done": frozenset(),
        "rejected": frozenset(),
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


def test_split_task_rejects_parent_and_seeds_todo():
    board = models.Board(sections=[models.Section("todo", [T1])])
    board.next_id = 2

    new_ids = kanban.split_task(CONFIG, board, "T1", ["write spec", "write code"])

    assert new_ids == ["T2", "T3"]
    assert grouping(board) == {"todo": {"T2", "T3"}, "rejected": {"T1"}}
    rejected = board.section("rejected")
    assert rejected is not None
    parent = rejected.task("T1")
    assert parent is not None
    assert parent.goal == "write parser"  # parent moved verbatim
    assert board.next_id == 4


def test_split_task_seeds_todo_even_from_other_sections():
    board = models.Board(sections=[models.Section("refined", [T1]), models.Section("todo")])
    board.next_id = 2

    new_ids = kanban.split_task(CONFIG, board, "T1", ["only part"])

    assert new_ids == ["T2"]
    assert grouping(board) == {"refined": set(), "todo": {"T2"}, "rejected": {"T1"}}

def test_split_task_appends_children_after_existing_todo_tasks():
    board = models.Board(sections=[models.Section("todo", [T1, models.Task(id="T2", goal="other")])])
    board.next_id = 3

    new_ids = kanban.split_task(CONFIG, board, "T1", ["a", "b", "c"])

    assert new_ids == ["T3", "T4", "T5"]
    assert grouping(board) == {"todo": {"T2", "T3", "T4", "T5"}, "rejected": {"T1"}}

def test_split_task_creates_missing_sections():
    board = models.Board(sections=[models.Section("todo", [T1])])
    board.next_id = 2

    kanban.split_task(CONFIG, board, "T1", ["a"])

    assert set(board.sections) == {"todo", "rejected"}


def test_split_task_unknown_id_raises_and_leaves_board_untouched():
    board = models.Board(sections=[models.Section("todo", [T1])])
    board.next_id = 2

    with pytest.raises(ValueError, match="unknown task: 'T99'"):
        kanban.split_task(CONFIG, board, "T99", ["a"])

    assert grouping(board) == {"todo": {"T1"}}


def test_split_task_empty_goals_raises_and_leaves_board_untouched():
    board = models.Board(sections=[models.Section("todo", [T1])])

    with pytest.raises(ValueError, match="non-empty"):
        kanban.split_task(CONFIG, board, "T1", [])

    assert grouping(board) == {"todo": {"T1"}}


def test_split_task_from_done_raises_and_leaves_board_untouched():
    board = models.Board(sections=[models.Section("done", [T1]), models.Section("todo")])

    with pytest.raises(ValueError, match="cannot split task 'T1'"):
        kanban.split_task(CONFIG, board, "T1", ["a"])

    assert grouping(board) == {"done": {"T1"}, "todo": set()}
    assert board.section("rejected") is None
