"""Unit tests for kanban.models."""

import pytest

from kanban import models


def test_board_append_inserts_new_section():
    board = models.Board()
    section = board.append("todo")

    assert section.title == "todo"
    assert section.tasks == []
    assert board.sections == [section]


def test_board_append_duplicate_raises_value_error():
    board = models.Board()
    board.append("todo")

    with pytest.raises(ValueError):
        board.append("todo")
