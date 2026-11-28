"""Unit tests for kanban.models."""

import pytest

from kanban import models


def test_board_append_inserts_new_section():
    board = models.Board()
    section = board.append("todo")

    assert section.title == "todo"
    assert section.tasks == {}
    assert board.sections == {"todo": section}


def test_board_append_duplicate_raises_value_error():
    board = models.Board()
    board.append("todo")

    with pytest.raises(ValueError):
        board.append("todo")


def test_section_task_lookup_is_case_insensitive():
    section = models.Section("todo", [models.Task(id="T1", goal="x")])

    task = section.task("t1")
    assert task is not None
    assert task.id == "T1"


def test_section_pop_task_removes_task():
    section = models.Section("todo", [models.Task(id="T1", goal="x")])
    section.pop_task("T1")

    assert section.task("T1") is None


def test_board_get_or_create_returns_existing_section():
    board = models.Board()
    board.append("todo")

    assert board.get_or_create("TODO") is board.section("todo")


def test_board_get_or_create_creates_missing_section():
    board = models.Board()

    section = board.get_or_create("Rejected")

    assert section.title == "rejected"
    assert board.section("rejected") is section


def test_config_happy_path_casefolds_fixed_section_names():
    config = models.Config(
        sections=frozenset({"TODO", "Rejected", "done"}),
        permitted_moves={"TODO": frozenset({"done"}), "Rejected": frozenset()},
        todo_section="TODO",
        rejected_section="REJECTED",
    )

    assert config.todo_section == "todo"
    assert config.rejected_section == "rejected"


def test_config_rejects_todo_without_outgoing_moves():
    with pytest.raises(ValueError, match="todo"):
        models.Config(
            sections=frozenset({"todo", "rejected"}),
            permitted_moves={"todo": frozenset(), "rejected": frozenset()},
        )


def test_config_rejects_rejected_with_outgoing_moves():
    with pytest.raises(ValueError, match="rejected"):
        models.Config(
            sections=frozenset({"todo", "rejected"}),
            permitted_moves={"todo": frozenset({"rejected"}), "rejected": frozenset({"todo"})},
        )
