"""Unit tests for kanban.io parsing and board path resolution."""

import pathlib

import filelock
import pytest

from kanban import io, models

CONFIG = models.Config(
    sections=frozenset({"todo", "in progress", "done", "rejected"}),
    permitted_moves={"todo": frozenset({"in progress", "rejected"})},
)


def grouping(board: models.Board) -> dict[str, set[str]]:
    return {title: {t.id for t in s.tasks.values()} for title, s in board.sections.items()}


def test_read_board_loads_existing_board(tmp_path: pathlib.Path):
    # GIVEN a board file with tasks in two sections
    (tmp_path / "kanban.md").write_text("## TODO\n- T1: a\n- T2: b ?T1\n\n## Done\n- T0: init\n")

    # WHEN I read the board
    board = io.read_board(tmp_path, CONFIG)

    # THEN I get the parsed sections, tasks, and dependencies
    assert grouping(board) == {"todo": {"T1", "T2"}, "done": {"T0"}}
    assert board.lookup("T2")[1].after == ["t1"]
    assert board.lookup("T1")[1].after == []


def test_read_board_rejects_invalid_path(tmp_path: pathlib.Path):
    # GIVEN a path that is neither a directory nor a .md file
    # WHEN I read the board
    # THEN I get a helpful error
    with pytest.raises(ValueError, match="epic directory or a .md file"):
        io.read_board(tmp_path / "epic", CONFIG)


def test_read_board_fails_when_board_is_locked(tmp_path: pathlib.Path):
    # GIVEN a board file and its sidecar lock held by someone else
    (tmp_path / "kanban.md").write_text("## TODO\n- T1: a\n")
    lock = filelock.FileLock(tmp_path / "kanban.md.lock")
    lock.acquire()

    # WHEN I read the board
    # THEN I get a lock error
    try:
        with pytest.raises(ValueError, match="locked"):
            io.read_board(tmp_path, CONFIG)
    finally:
        lock.release()


def test_acquire_board_writes_board_on_clean_exit(tmp_path: pathlib.Path):
    # GIVEN a board file with one task
    board_file = tmp_path / "kanban.md"
    board_file.write_text("## TODO\n- T1: a\n")

    # WHEN I mutate the board inside the edit block
    with io.acquire_board(tmp_path, CONFIG) as board:
        todo = board.get_or_create("todo")
        todo.add(models.Task(id="T2", goal="b"))

    # THEN the change is persisted on clean exit
    assert board_file.read_text() == "## TODO\n- T1: a\n- T2: b\n"


def test_acquire_board_does_not_write_on_exception(tmp_path: pathlib.Path):
    # GIVEN a board file with one task
    board_file = tmp_path / "kanban.md"
    board_file.write_text("## TODO\n- T1: a\n")

    # WHEN the edit block raises after mutating the board
    with pytest.raises(RuntimeError, match="boom"), io.acquire_board(tmp_path, CONFIG) as board:
        board.get_or_create("todo").add(models.Task(id="T2", goal="b"))
        raise RuntimeError("boom")

    # THEN the file on disk is unchanged
    assert board_file.read_text() == "## TODO\n- T1: a\n"


def test_acquire_board_fails_when_board_is_locked(tmp_path: pathlib.Path):
    # GIVEN a board file and its sidecar lock held by someone else
    board_file = tmp_path / "kanban.md"
    board_file.write_text("## TODO\n- T1: a\n")
    lock = filelock.FileLock(tmp_path / "kanban.md.lock")
    lock.acquire()

    # WHEN I open an edit block
    # THEN I get a lock error and the file is unchanged
    try:
        with pytest.raises(ValueError, match="locked"), io.acquire_board(tmp_path, CONFIG):
            pass
    finally:
        lock.release()
    assert board_file.read_text() == "## TODO\n- T1: a\n"


def test_resolve_board_path_accepts_board_file(tmp_path: pathlib.Path):
    board_file = tmp_path / "kanban.md"  # not created: the suffix alone decides

    assert io.resolve_board_path(board_file) == board_file


def test_resolve_board_path_accepts_epic_directory(tmp_path: pathlib.Path):
    assert io.resolve_board_path(tmp_path) == tmp_path / "kanban.md"


def test_resolve_board_path_rejects_extensionless_path(tmp_path: pathlib.Path):
    with pytest.raises(ValueError, match="epic directory or a .md file"):
        io.resolve_board_path(tmp_path / "epic")


def test_resolve_board_path_rejects_non_md_file(tmp_path: pathlib.Path):
    with pytest.raises(ValueError, match="epic directory or a .md file"):
        io.resolve_board_path(tmp_path / "server.py")  # not created: non-.md always rejected


def test_load_board_accepts_epic_directory(tmp_path: pathlib.Path):
    (tmp_path / "kanban.md").write_text("## TODO\n- T1: a\n")

    board = io.load_board(tmp_path, CONFIG)

    assert grouping(board) == {"todo": {"T1"}}


def test_load_board_accepts_manual_ids_and_excludes_them_from_next_id(tmp_path: pathlib.Path):
    board_file = tmp_path / "kanban.md"
    board_file.write_text("## TODO\n- T1a: manual\n- T3: auto\n")

    board = io.load_board(board_file, CONFIG)

    todo = board.section("todo")
    assert todo is not None
    task = todo.task("T1a")
    assert task is not None
    assert task.goal == "manual"
    assert board.next_id == 4  # T1a is a valid id but does not feed the counter


def test_load_board_accepts_md_file_with_empty_todo_section(tmp_path: pathlib.Path):
    board_file = tmp_path / "kanban.md"
    board_file.write_text("# Epic\n\n## TODO\n\n## Done\n- T1: x\n")

    board = io.load_board(board_file, CONFIG)

    assert grouping(board) == {"todo": set(), "done": {"T1"}}


def test_load_board_drops_unknown_dependency_ids(tmp_path: pathlib.Path):
    board_file = tmp_path / "kanban.md"
    board_file.write_text("## TODO\n- T1: a ?T99\n- T2: b\n")

    board = io.load_board(board_file, CONFIG)
    todo = board.section("todo")
    assert todo is not None
    task = todo.task("T1")
    assert task is not None

    assert task.after == []


def test_load_board_empty_directory_yields_empty_board(tmp_path: pathlib.Path):
    board = io.load_board(tmp_path, CONFIG)

    assert grouping(board) == {}
    assert board.next_id == 1


def test_load_board_keeps_bare_trailing_question_in_goal(tmp_path: pathlib.Path):
    board_file = tmp_path / "kanban.md"
    board_file.write_text("## TODO\n- T1: is this really?\n")

    board = io.load_board(board_file, CONFIG)
    todo = board.section("todo")
    assert todo is not None
    task = todo.task("T1")
    assert task is not None

    assert task.goal == "is this really?"


def test_load_board_md_path_in_missing_directory_yields_empty_board(tmp_path: pathlib.Path):
    board = io.load_board(tmp_path / "nope" / "kanban.md", CONFIG)

    assert grouping(board) == {}
    assert board.next_id == 1


def test_load_board_parses_dependency_marker(tmp_path: pathlib.Path):
    board_file = tmp_path / "kanban.md"
    board_file.write_text("## TODO\n- T1: write parser\n- T3: c\n- T2: wire server ?T1, T3 \n")

    board = io.load_board(board_file, CONFIG)
    todo = board.section("todo")
    assert todo is not None
    t1 = todo.task("T1")
    t2 = todo.task("T2")
    assert t1 is not None and t2 is not None

    assert t1.after == []  # no marker, no dependencies
    assert t2.goal == "wire server"  # whitespace around the marker is stripped
    assert t2.after == ["t1", "t3"]  # stored casefolded: case-insensitive by construction


def test_load_board_rejects_existing_md_file_without_todo_section(tmp_path: pathlib.Path):
    board_file = tmp_path / "notes.md"
    board_file.write_text("# Notes\n\n## Done\n- T1: x\n")

    with pytest.raises(ValueError, match="no TODO section"):
        io.load_board(board_file, CONFIG)


def test_load_board_restores_dependency_order_silently(tmp_path: pathlib.Path):
    board_file = tmp_path / "kanban.md"
    board_file.write_text("## TODO\n- T2: wire server ?T1\n- T1: write parser\n")

    board = io.load_board(board_file, CONFIG)
    todo = board.section("todo")
    assert todo is not None

    assert [t.id for t in todo.tasks.values()] == ["T1", "T2"]


def test_load_board_trailing_word_after_question_is_a_dependency_marker(tmp_path: pathlib.Path):
    board_file = tmp_path / "kanban.md"
    board_file.write_text("## TODO\n- foo: dep\n- T1: a ?foo\n")

    board = io.load_board(board_file, CONFIG)
    todo = board.section("todo")
    assert todo is not None
    task = todo.task("T1")
    assert task is not None

    assert task.after == ["foo"]


def test_write_board_accepts_epic_directory(tmp_path: pathlib.Path):
    board = models.Board(
        sections=[
            models.Section("todo", [models.Task(id="T1", goal="a")]),
        ]
    )

    io.write_board(tmp_path, board)

    assert (tmp_path / "kanban.md").read_text() == "## todo\n- T1: a\n"


def test_write_board_md_path_in_missing_directory_creates_dirs(tmp_path: pathlib.Path):
    target = tmp_path / "nope" / "kanban.md"
    board = models.Board(
        sections=[
            models.Section("todo", [models.Task(id="T1", goal="a")]),
        ]
    )

    io.write_board(target, board)

    assert target.read_text() == "## todo\n- T1: a\n"


def test_write_board_renders_dependency_marker_compactly(tmp_path: pathlib.Path):
    board = models.Board(
        sections=[
            models.Section(
                "todo",
                [
                    models.Task(id="T1", goal="a"),
                    models.Task(id="T3", goal="c"),
                    models.Task(id="T2", goal="wire server", after=["T1", "T3"]),
                ],
            ),
        ]
    )

    io.write_board(tmp_path / "kanban.md", board)

    assert (tmp_path / "kanban.md").read_text() == "## todo\n- T1: a\n- T3: c\n- T2: wire server ?t1,t3\n"


def test_write_board_writes_tasks_in_section_order(tmp_path: pathlib.Path):
    board = models.Board(
        sections=[
            models.Section(
                "todo",
                [
                    models.Task(id="T1", goal="write parser"),
                    models.Task(id="T2", goal="wire server", after=["T1"]),
                ],
            ),
        ]
    )

    io.write_board(tmp_path / "kanban.md", board)

    assert (tmp_path / "kanban.md").read_text() == "## todo\n- T1: write parser\n- T2: wire server ?t1\n"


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


def test_merge_appends_board_sections_missing_from_file():
    lines = ["## todo\n", "- T1: x\n"]
    board = models.Board(
        sections=[
            models.Section("todo", [models.Task(id="T1", goal="x")]),
            models.Section("done", [models.Task(id="T1", goal="x")]),
        ]
    )

    assert "".join(io._merged_lines(lines, board)) == "## todo\n- T1: x\n## done\n- T1: x\n"


def test_merge_preserves_unmanaged_content_and_overlays_owned():
    lines = [
        "# Epic\n",
        "\n",
        "## TODO\n",
        "- T1: old\n",
        "## Info\n",
        "some prose\n",
        "- note: not owned\n",
        "\n",
    ]
    board = models.Board(
        sections=[
            models.Section("todo", [models.Task(id="T1", goal="new"), models.Task(id="T2", goal="added")]),
        ]
    )

    assert "".join(io._merged_lines(lines, board)) == (
        "# Epic\n\n## todo\n- T1: new\n- T2: added\n## Info\nsome prose\n- note: not owned\n\n"
    )
