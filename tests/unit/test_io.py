"""Unit tests for kanban.io: BoardSession interface first, markdown helpers last."""

import pathlib

import filelock
import pytest

from kanban import io, models

CONFIG = models.Config(
    sections=frozenset({"todo", "in progress", "done", "rejected"}),
    permitted_moves={"todo": frozenset({"in progress", "rejected"})},
)

io.BoardSession.LOCK_TIMEOUT_SECONDS = 1  # shorten time to fail for tests


def grouping(board: models.Board) -> dict[str, set[str]]:
    return {title: {t.id for t in s.tasks.values()} for title, s in board.sections.items()}


def test_enter_loads_board_from_directory(tmp_path: pathlib.Path):
    # GIVEN a regular board file with an unowned section
    (tmp_path / "kanban.md").write_text(
        "# Epic\n\n## TODO\n- T1: write parser\n- T2: wire server ?T1\n- T9a: manual\n"
        "\n## Info\n- note: not owned\n\n## Done\n- T0: init\n"
    )

    # WHEN I enter a session
    board = io.BoardSession(tmp_path, CONFIG).__enter__()

    # THEN owned sections load casefolded, unowned content is dropped, markers parse
    assert grouping(board) == {"todo": {"T1", "T2", "T9a"}, "done": {"T0"}}
    assert board.lookup("T2")[1].after == ["t1"]
    assert board.next_id == 3  # T9a is a valid id but does not feed the counter


def test_enter_accepts_md_file_path(tmp_path: pathlib.Path):
    # GIVEN a board at a direct .md file path
    (tmp_path / "epic.md").write_text("## TODO\n- T1: a\n")

    # WHEN I enter a session on the file
    board = io.BoardSession(tmp_path / "epic.md", CONFIG).__enter__()

    # THEN the task is loaded
    assert grouping(board) == {"todo": {"T1"}}


def test_enter_yields_empty_board(tmp_path: pathlib.Path):
    # GIVEN no board file at all, and a .md file without any owned section
    info_only = tmp_path / "notes.md"
    info_only.write_text("## Info\n- T9: not owned\n")

    # WHEN I enter a session
    from_dir = io.BoardSession(tmp_path, CONFIG).__enter__()

    # THEN it yields an empty board
    assert grouping(from_dir) == {}


def test_enter_orders_tasks_by_dependencies(tmp_path: pathlib.Path):
    # GIVEN a board where a dependent (with an unknown id in its marker) is listed before its dependency
    (tmp_path / "kanban.md").write_text("## TODO\n- T2: wire server ?T1,T99\n- T1: write parser\n")

    # WHEN I enter a session
    board = io.BoardSession(tmp_path, CONFIG).__enter__()

    # THEN dependency order is restored
    todo = board.section("todo")
    assert todo is not None
    assert [t.id for t in todo.tasks.values()] == ["T1", "T2"]


def test_enter_rejects_invalid_path(tmp_path: pathlib.Path):
    # GIVEN a path that is neither a directory nor a .md file
    # WHEN I construct a session
    with pytest.raises(ValueError, match="epic directory or a .md file"):
        io.BoardSession(tmp_path / "epic", CONFIG)


def test_enter_fails_when_board_locked(tmp_path: pathlib.Path):
    # GIVEN the sidecar lock is held by someone else
    (tmp_path / "kanban.md").write_text("## TODO\n- T1: a\n")
    lock = filelock.FileLock(tmp_path / "kanban.md.lock")
    lock.acquire()
    try:
        # WHEN I enter a session
        with pytest.raises(ValueError, match="locked"):
            io.BoardSession(tmp_path, CONFIG).__enter__()
    finally:
        lock.release()


def test_exit_persists_mutations(tmp_path: pathlib.Path):
    # GIVEN a board with two tasks
    board_file = tmp_path / "kanban.md"
    board_file.write_text("## TODO\n- T1: a\n- T3: c\n")

    # WHEN I add a dependent task and exit cleanly
    session = io.BoardSession(tmp_path, CONFIG)
    board = session.__enter__()
    board.get_or_create("todo").add(models.Task(id="T2", goal="b", after=["t1", "t3"]))
    session.__exit__(None, None, None)

    # THEN the mutation is persisted with a compact marker and casefolded header
    assert board_file.read_text() == "## todo\n- T1: a\n- T3: c\n- T2: b ?t1,t3\n"


def test_exit_does_not_write_on_exception(tmp_path: pathlib.Path):
    # GIVEN a board file
    board_file = tmp_path / "kanban.md"
    board_file.write_text("## TODO\n- T1: a\n")

    # WHEN I mutate but exit with an exception
    session = io.BoardSession(tmp_path, CONFIG)
    board = session.__enter__()
    board.get_or_create("todo").add(models.Task(id="T2", goal="b"))
    session.__exit__(RuntimeError, RuntimeError("boom"), None)

    # THEN the file is unchanged
    assert board_file.read_text() == "## TODO\n- T1: a\n"


def test_exit_releases_lock(tmp_path: pathlib.Path):
    # GIVEN a board
    (tmp_path / "kanban.md").write_text("## TODO\n- T1: a\n")

    # WHEN a session enters and exits cleanly
    session = io.BoardSession(tmp_path, CONFIG)
    session.__enter__()
    session.__exit__(None, None, None)

    # THEN another session can acquire the lock
    io.BoardSession(tmp_path, CONFIG).__enter__()


def test_exit_creates_missing_file_and_dirs(tmp_path: pathlib.Path):
    # GIVEN a session on a .md path in a missing directory
    target = tmp_path / "nope" / "kanban.md"
    session = io.BoardSession(target, CONFIG)

    # WHEN I add a task and exit cleanly
    board = session.__enter__()
    board.get_or_create("todo").add(models.Task(id="T1", goal="a"))
    session.__exit__(None, None, None)

    # THEN the file and parent dirs were created
    assert target.read_text() == "## todo\n- T1: a\n"


def test_exit_preserves_unmanaged_content_and_appends_missing_sections(tmp_path: pathlib.Path):
    # GIVEN a board file with a preamble, an unowned section, and an outdated todo
    board_file = tmp_path / "kanban.md"
    board_file.write_text("# Epic\n\n## TODO\n- T1: old\n\n## Info\nsome prose\n")

    # WHEN I overlay todo, add a done section, and exit cleanly
    session = io.BoardSession(tmp_path, CONFIG)
    board = session.__enter__()
    board.get_or_create("todo").add(models.Task(id="T2", goal="new"))
    board.get_or_create("done").add(models.Task(id="T0", goal="init"))
    session.__exit__(None, None, None)

    # THEN unmanaged content passes through verbatim, owned sections are overlaid, new ones appended
    assert board_file.read_text() == (
        "# Epic\n\n## todo\n- T1: old\n- T2: new\n## Info\nsome prose\n## done\n- T0: init\n"
    )


def test_parse_task_parses_dependency_marker():
    # GIVEN a task bullet with a multi-id marker and trailing whitespace
    # WHEN I parse the line
    task = io._parse_task("- T2: wire server ?T1, T3 ")

    # THEN the goal is stripped of the marker and deps are stored casefolded
    assert task is not None
    assert task.goal == "wire server"
    assert task.after == ["t1", "t3"]


def test_parse_task_trailing_word_after_question_is_a_dependency_marker():
    # GIVEN a marker with a non-T id
    task = io._parse_task("- T1: a ?foo")

    # THEN any word after ? counts as a dependency
    assert task is not None
    assert task.after == ["foo"]


def test_parse_task_keeps_bare_trailing_question_in_goal():
    # GIVEN a goal ending in a bare question mark
    task = io._parse_task("- T1: is this really?")

    # THEN it stays in the goal, no dependency
    assert task is not None
    assert task.goal == "is this really?"
    assert task.after == []


def test_parse_task_returns_none_for_non_task_line():
    assert io._parse_task("some prose") is None
