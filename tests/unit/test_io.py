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


def test_merge_preserves_unmanaged_content_and_overlays_owned():
    lines = [
        "# Epic\n",
        "\n",
        "## TODO\n", "- T1: old\n",
        "## Info\n", "some prose\n", "- note: not owned\n", 
        "\n",
    ]
    board = models.Board(sections=[
        models.Section("todo", [models.Task(id="T1", goal="new"), models.Task(id="T2", goal="added")]),
    ])

    assert "".join(io._merged_lines(lines, board)) == (
        "# Epic\n\n## todo\n- T1: new\n- T2: added\n## Info\nsome prose\n- note: not owned\n\n"
    )


def test_merge_appends_board_sections_missing_from_file():
    lines = ["## todo\n", "- T1: x\n"]
    board = models.Board(sections=[
        models.Section("todo", [models.Task(id="T1", goal="x")]),
        models.Section("done", [models.Task(id="T1", goal="x")]),
    ])

    assert "".join(io._merged_lines(lines, board)) == "## todo\n- T1: x\n## done\n- T1: x\n"


def test_parse_markdown_initializes_counter_one_past_highest_task_id():
    text = "## TODO\n- T1: a\n- T3: b\n"

    board = io._parse_markdown(text.splitlines(), CONFIG)

    assert board.next_id == 4


def test_parse_markdown_counter_defaults_to_one_without_tasks():
    board = io._parse_markdown([], CONFIG)

    assert board.next_id == 1
