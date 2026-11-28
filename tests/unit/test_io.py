"""Unit tests for kanban.io parsing and board path resolution."""

import pathlib

import pytest

from kanban import io, models

CONFIG = models.Config(
    sections=frozenset({"todo", "in progress", "done", "rejected"}),
    permitted_moves={"todo": frozenset({"in progress", "rejected"})},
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


def test_resolve_board_path_accepts_epic_directory(tmp_path: pathlib.Path):
    assert io.resolve_board_path(tmp_path) == tmp_path / "kanban.md"


def test_resolve_board_path_accepts_board_file(tmp_path: pathlib.Path):
    board_file = tmp_path / "kanban.md"  # not created: the suffix alone decides

    assert io.resolve_board_path(board_file) == board_file


def test_resolve_board_path_rejects_extensionless_path(tmp_path: pathlib.Path):
    with pytest.raises(ValueError, match="epic directory or a .md file"):
        io.resolve_board_path(tmp_path / "epic")


def test_resolve_board_path_rejects_non_md_file(tmp_path: pathlib.Path):
    with pytest.raises(ValueError, match="epic directory or a .md file"):
        io.resolve_board_path(tmp_path / "server.py")  # not created: non-.md always rejected


def test_load_board_rejects_existing_md_file_without_todo_section(tmp_path: pathlib.Path):
    board_file = tmp_path / "notes.md"
    board_file.write_text("# Notes\n\n## Done\n- T1: x\n")

    with pytest.raises(ValueError, match="no TODO section"):
        io.load_board(board_file, CONFIG)


def test_load_board_accepts_md_file_with_empty_todo_section(tmp_path: pathlib.Path):
    board_file = tmp_path / "kanban.md"
    board_file.write_text("# Epic\n\n## TODO\n\n## Done\n- T1: x\n")

    board = io.load_board(board_file, CONFIG)

    assert grouping(board) == {"todo": set(), "done": {"T1"}}


def test_load_board_accepts_epic_directory(tmp_path: pathlib.Path):
    (tmp_path / "kanban.md").write_text("## TODO\n- T1: a\n")

    board = io.load_board(tmp_path, CONFIG)

    assert grouping(board) == {"todo": {"T1"}}


def test_write_board_accepts_epic_directory(tmp_path: pathlib.Path):
    board = models.Board(sections=[
        models.Section("todo", [models.Task(id="T1", goal="a")]),
    ])

    io.write_board(tmp_path, board)

    assert (tmp_path / "kanban.md").read_text() == "## todo\n- T1: a\n"


def test_load_board_empty_directory_yields_empty_board(tmp_path: pathlib.Path):
    board = io.load_board(tmp_path, CONFIG)

    assert grouping(board) == {}
    assert board.next_id == 1


def test_load_board_md_path_in_missing_directory_yields_empty_board(tmp_path: pathlib.Path):
    board = io.load_board(tmp_path / "nope" / "kanban.md", CONFIG)

    assert grouping(board) == {}
    assert board.next_id == 1


def test_write_board_md_path_in_missing_directory_creates_dirs(tmp_path: pathlib.Path):
    target = tmp_path / "nope" / "kanban.md"
    board = models.Board(sections=[
        models.Section("todo", [models.Task(id="T1", goal="a")]),
    ])

    io.write_board(target, board)

    assert target.read_text() == "## todo\n- T1: a\n"
