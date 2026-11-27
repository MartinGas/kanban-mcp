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
