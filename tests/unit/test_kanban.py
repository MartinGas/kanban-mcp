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


def grouping(board: models.Board) -> dict[str, set[str]]:
    return {title: {t.id for t in s.tasks.values()} for title, s in board.sections.items()}


def test_move_task_moves_to_permitted_section():
    t1 = models.Task(id="T1", goal="write parser")
    board = models.Board(sections=[models.Section("refined"), models.Section("todo", [t1])])

    kanban.move_task(CONFIG, board, "T1", "refined")

    assert grouping(board) == {"todo": set(), "refined": {"T1"}}


def test_move_task_creates_missing_target_section():
    t1 = models.Task(id="T1", goal="write parser")
    board = models.Board(sections=[models.Section("todo", [t1])])

    kanban.move_task(CONFIG, board, "T1", "refined")

    assert grouping(board) == {"todo": set(), "refined": {"T1"}}


def test_move_task_target_is_case_insensitive():
    t1 = models.Task(id="T1", goal="write parser")
    board = models.Board(sections=[models.Section("todo", [t1])])

    kanban.move_task(CONFIG, board, "T1", "REFINED")

    assert grouping(board) == {"todo": set(), "refined": {"T1"}}


def test_move_task_id_is_case_insensitive():
    t1 = models.Task(id="T1", goal="write parser")
    board = models.Board(sections=[models.Section("todo", [t1])])

    kanban.move_task(CONFIG, board, "t1", "refined")

    assert grouping(board) == {"todo": set(), "refined": {"T1"}}


def test_move_task_unknown_target_raises():
    t1 = models.Task(id="T1", goal="write parser")
    board = models.Board(sections=[models.Section("todo", [t1])])

    with pytest.raises(ValueError):
        kanban.move_task(CONFIG, board, "T1", "info")


def test_move_task_not_permitted_raises():
    t1 = models.Task(id="T1", goal="write parser")
    board = models.Board(sections=[models.Section("todo", [t1])])

    with pytest.raises(
        ValueError,
        match="cannot move task 'T1' from section 'todo' to section 'done': not permitted by kanban rules",
    ):
        kanban.move_task(CONFIG, board, "T1", "done")


def test_move_task_unknown_id_raises():
    t1 = models.Task(id="T1", goal="write parser")
    board = models.Board(sections=[models.Section("todo", [t1])])

    with pytest.raises(ValueError):
        kanban.move_task(CONFIG, board, "T99", "refined")


def test_insert_task_happy_path():
    board = models.Board(sections=[models.Section("todo")])

    new_id = kanban.insert_task(CONFIG, board, "write parser", is_after=[], is_before=[])

    assert new_id == "T1"
    assert grouping(board) == {"todo": {"T1"}}
    todo = board.section("todo")
    assert todo is not None
    task = todo.task("T1")
    assert task is not None
    assert task.goal == "write parser"


def test_insert_task_creates_missing_todo_section():
    board = models.Board()

    new_id = kanban.insert_task(CONFIG, board, "write parser", is_after=[], is_before=[])

    assert new_id == "T1"
    assert grouping(board) == {"todo": {"T1"}}


def test_split_task_rejects_parent_and_seeds_todo():
    t1 = models.Task(id="T1", goal="write parser")
    board = models.Board(sections=[models.Section("todo", [t1])])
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
    t1 = models.Task(id="T1", goal="write parser")
    board = models.Board(sections=[models.Section("refined", [t1]), models.Section("todo")])
    board.next_id = 2

    new_ids = kanban.split_task(CONFIG, board, "T1", ["only part"])

    assert new_ids == ["T2"]
    assert grouping(board) == {"refined": set(), "todo": {"T2"}, "rejected": {"T1"}}


def test_split_task_appends_children_after_existing_todo_tasks():
    t1 = models.Task(id="T1", goal="write parser")
    board = models.Board(sections=[models.Section("todo", [t1, models.Task(id="T2", goal="other")])])
    board.next_id = 3

    new_ids = kanban.split_task(CONFIG, board, "T1", ["a", "b", "c"])

    assert new_ids == ["T3", "T4", "T5"]
    assert grouping(board) == {"todo": {"T2", "T3", "T4", "T5"}, "rejected": {"T1"}}


def test_split_task_unknown_id_raises_and_leaves_board_untouched():
    t1 = models.Task(id="T1", goal="write parser")
    board = models.Board(sections=[models.Section("todo", [t1])])
    board.next_id = 2

    with pytest.raises(ValueError, match="unknown task: 'T99'"):
        kanban.split_task(CONFIG, board, "T99", ["a"])

    assert grouping(board) == {"todo": {"T1"}}


def test_split_task_empty_goals_raises_and_leaves_board_untouched():
    t1 = models.Task(id="T1", goal="write parser")
    board = models.Board(sections=[models.Section("todo", [t1])])

    with pytest.raises(ValueError, match="non-empty"):
        kanban.split_task(CONFIG, board, "T1", [])

    assert grouping(board) == {"todo": {"T1"}}


def test_split_task_from_done_raises_and_leaves_board_untouched():
    t1 = models.Task(id="T1", goal="write parser")
    board = models.Board(sections=[models.Section("done", [t1]), models.Section("todo")])

    with pytest.raises(ValueError, match="cannot split task 'T1'"):
        kanban.split_task(CONFIG, board, "T1", ["a"])

    assert grouping(board) == {"done": {"T1"}, "todo": set()}
    assert board.section("rejected") is None


def test_insert_task_with_is_after_sorts_as_expected():
    t2 = models.Task(id="T2", goal="wire server", after=["T1"])
    t1 = models.Task(id="T1", goal="write parser")
    board = models.Board(sections=[models.Section("todo", [t1, t2])])
    board.next_id = 3

    new_id = kanban.insert_task(CONFIG, board, "ship it", is_after=["T1"], is_before=[])

    todo = board.section("todo")
    assert todo is not None
    assert new_id == "T3"
    assert [t.id for t in todo.tasks.values()] == ["T1", "T2", "T3"]


def test_insert_task_rejects_cycle_closing_insert():
    # GIVEN T2 depends on T1 in todo
    t1 = models.Task(id="T1", goal="a")
    t2 = models.Task(id="T2", goal="b", after=["T1"])
    board = models.Board(sections=[models.Section("todo", [t1, t2])])
    board.next_id = 3

    # WHEN I insert a task after T2 but before T1 (closing a cycle)
    # THEN I get a helpful error (the in-memory board may be mutated; the server won't write it)
    with pytest.raises(ValueError, match="dependency cycle detected"):
        kanban.insert_task(CONFIG, board, "ship it", is_after=["T2"], is_before=["T1"])


def test_insert_task_allows_non_closing_before_and_after():
    # GIVEN T1 in todo
    t1 = models.Task(id="T1", goal="a")
    board = models.Board(sections=[models.Section("todo", [t1])])
    board.next_id = 2

    # WHEN I insert before T1 with a dependency on a task in another section (no cycle possible)
    board.get_or_create("done").add(models.Task(id="T0", goal="init"))
    new_id = kanban.insert_task(CONFIG, board, "ship it", is_after=["T0"], is_before=["T1"])

    # THEN the insert succeeds
    assert new_id == "T2"
    todo = board.section("todo")
    assert todo is not None
    assert [t.id for t in todo.tasks.values()] == ["T2", "T1"]


def test_insert_task_unknown_dependency_id_raises_and_leaves_board_untouched():
    t1 = models.Task(id="T1", goal="write parser")
    board = models.Board(sections=[models.Section("todo", [t1])])

    with pytest.raises(ValueError, match="unknown task: 'T99'"):
        kanban.insert_task(CONFIG, board, "ship it", is_after=["T99"], is_before=[])

    assert grouping(board) == {"todo": {"T1"}}
    assert board.next_id == 1


def test_insert_task_may_depend_on_task_in_another_section():
    board = models.Board(
        sections=[
            models.Section("todo"),
            models.Section("done", [models.Task(id="T0", goal="init")]),
        ]
    )

    new_id = kanban.insert_task(CONFIG, board, "ship it", is_after=["T0"], is_before=[])

    todo = board.section("todo")
    assert todo is not None
    assert new_id == "T1"
    assert [t.id for t in todo.tasks.values()] == ["T1"]  # cross-section dependency imposes no order


def test_insert_task_with_is_before_sorts_as_expected():
    # GIVEN a board with T1 in todo
    t1 = models.Task(id="T1", goal="write parser")
    board = models.Board(sections=[models.Section("todo", [t1])])
    board.next_id = 2

    # WHEN I insert a task that should come before T1
    new_id = kanban.insert_task(CONFIG, board, "plan epic", is_after=[], is_before=["T1"])

    # THEN the new task sorts before T1 and the marker lands on T1
    todo = board.section("todo")
    assert todo is not None
    assert new_id == "T2"
    assert [t.id for t in todo.tasks.values()] == ["T2", "T1"]
    t1 = todo.task("T1")
    assert t1 is not None
    assert t1.after == ["t2"]  # marker lands on the existing task


def test_insert_task_unknown_before_id_raises_and_leaves_board_untouched():
    # GIVEN a board with T1 in todo
    t1 = models.Task(id="T1", goal="write parser")
    board = models.Board(sections=[models.Section("todo", [t1])])

    # WHEN I insert a task preceding a task that doesn't exist
    with pytest.raises(ValueError, match="unknown task: 'T99'"):
        kanban.insert_task(CONFIG, board, "plan epic", is_after=[], is_before=["T99"])

    # THEN the board and id counter are untouched
    assert grouping(board) == {"todo": {"T1"}}
    assert board.next_id == 1


def test_insert_task_may_precede_task_in_another_section():
    # GIVEN a board with T0 in done and an empty todo
    board = models.Board(
        sections=[
            models.Section("todo"),
            models.Section("done", [models.Task(id="T0", goal="init")]),
        ]
    )

    # WHEN I insert a task that should come before T0
    new_id = kanban.insert_task(CONFIG, board, "plan epic", is_after=[], is_before=["T0"])

    # THEN todo order is unconstrained and the marker lands on T0
    todo = board.section("todo")
    assert todo is not None
    assert new_id == "T1"
    assert [t.id for t in todo.tasks.values()] == ["T1"]  # cross-section dependency imposes no order
    done = board.section("done")
    assert done is not None
    t0 = done.task("T0")
    assert t0 is not None
    assert t0.after == ["t1"]


def test_move_task_keeps_dependencies_and_resorts_target_section():
    t2 = models.Task(id="T2", goal="wire server", after=["T1"])
    t1 = models.Task(id="T1", goal="write parser")
    board = models.Board(sections=[models.Section("todo", [t1]), models.Section("refined", [t2])])

    kanban.move_task(CONFIG, board, "T1", "refined")

    refined = board.section("refined")
    assert refined is not None
    moved = refined.task("T2")
    assert moved is not None
    assert moved.after == ["t1"]  # dependencies move verbatim with the task (casefolded)
    assert [t.id for t in refined.tasks.values()] == ["T1", "T2"]


def test_split_task_children_inherit_parent_dependencies():
    parent = models.Task(id="T1", goal="big", after=["T0"])
    board = models.Board(sections=[models.Section("todo", [models.Task(id="T0", goal="base"), parent])])
    board.next_id = 2

    new_ids = kanban.split_task(CONFIG, board, "T1", ["part a", "part b"])

    todo = board.section("todo")
    assert todo is not None
    assert new_ids == ["T2", "T3"]
    for i in new_ids:
        child = todo.task(i)
        assert child is not None
        assert child.after == ["t0"]
    assert [t.id for t in todo.tasks.values()] == ["T0", "T2", "T3"]
