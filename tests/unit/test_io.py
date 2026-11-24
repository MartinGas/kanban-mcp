"""Unit tests for kanban.io parsing. Pure text in, no files involved."""

from kanban import io


def test_parse_markdown():
    text = """# Epic title

Free text below the top-level header.
Next: T3

## TODO
- T1: write parser
- T2: wire server

## Notes
just some prose
- not a task, no colon

##   In Progress
- T3: ship it
a stray line
"""
    board = io.parse_markdown(text.splitlines())

    # Top-level header and the text below it are not sections.
    # Section titles are normalized to lower case at parse time.
    assert [s.title for s in board.sections] == ["todo", "notes", "in progress"]

    # Section that sticks to the format: all bullets parsed as tasks.
    todo = board.sections[0]
    assert [(t.id, t.goal) for t in todo.tasks] == [
        ("T1", "write parser"),
        ("T2", "wire server"),
    ]

    # Section that doesn't stick to the format: header kept, no tasks.
    assert board.sections[1].tasks == []

    # Wellformed section again: only the good line parsed, stray line ignored.
    in_progress = board.sections[2]
    assert [(t.id, t.goal) for t in in_progress.tasks] == [("T3", "ship it")]


def test_parse_markdown_handles_any_section_case():
    text = """## todo
- T1: lower case header

## In PROGRESS
- T2: mixed case header
"""
    board = io.parse_markdown(text)

    # Section titles are lowercased at parse time, so any input case works.
    assert [s.title for s in board.sections] == ["todo", "in progress"]
    assert [t.id for t in board.sections[0].tasks] == ["T1"]
    assert [t.id for t in board.sections[1].tasks] == ["T2"]
