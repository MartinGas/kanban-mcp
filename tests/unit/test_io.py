"""Unit tests for kanban.io parsing. Pure text in, no files involved."""

from kanban import io, models

CONFIG = models.Config(
    sections=frozenset({"todo", "in progress", "done"}),
    permitted_moves={},
)


def grouping(board: models.Board) -> dict[str, set[str]]:
    return {title: {t.id for t in s.tasks.values()} for title, s in board.sections.items()}


def test_parse_markdown_extracts_correct_headings_orderless():
    text = """# Epic title
Next: T3

## TODO

## Info
not an owned section

## In PROGRESS

## DONE
"""
    board = io._parse_markdown(text.splitlines(), CONFIG)

    assert set(board.sections) == {"todo", "in progress", "done"}


def test_parse_markdown_groups_tasks_correctly_unordered():
    text = """## TODO
- T1: write parser
- T2: wire server
a stray line

## In PROGRESS
- T3: ship it
"""
    board = io._parse_markdown(text.splitlines(), CONFIG)

    assert grouping(board) == {
        "todo": {"T1", "T2"},
        "in progress": {"T3"},
    }


def test_parse_markdown_ignores_tasks_under_non_owned_section():
    text = """## TODO
- T1: write parser

## Info
- T9: not a task of any owned section
"""
    board = io._parse_markdown(text.splitlines(), CONFIG)

    assert grouping(board) == {"todo": {"T1"}}
