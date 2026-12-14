"""Unit tests for kanban.models."""

import pytest

from kanban import models


def test_section_task_lookup_is_case_insensitive():
    section = models.Section("todo", [models.Task(id="T1", goal="x")])

    task = section.task("t1")
    assert task is not None
    assert task.id == "T1"


def test_section_add_inserts_task():
    section = models.Section("todo", tasks=[models.Task(id="T2", goal="x")])
    task = models.Task(id="T1", goal="y")

    section.add(task)

    assert section.task("T1") is task
    assert section.task("t1") is task
    assert list(section.tasks) == ["t2", "t1"]


def test_section_add_replaces_existing_task_with_same_id():
    section = models.Section("todo", [models.Task(id="T1", goal="old")])
    replacement = models.Task(id="t1", goal="new")

    section.add(replacement)

    assert section.task("T1") is replacement
    assert len(section.tasks) == 1


def test_section_pop_task_removes_task():
    section = models.Section("todo", [models.Task(id="T1", goal="x")])
    section.pop_task("T1")

    assert section.task("T1") is None


def test_board_get_or_create_returns_existing_section():
    # GIVEN a board with a todo section
    board = models.Board()
    board.get_or_create("todo")

    # WHEN I get_or_create the same section, any case
    # THEN I get the existing section back
    assert board.get_or_create("TODO") is board.section("todo")


def test_board_get_or_create_creates_missing_section():
    # GIVEN an empty board
    board = models.Board()

    # WHEN I get_or_create a missing section
    # THEN it is created and registered casefolded
    section = board.get_or_create("Rejected")

    assert section.title == "rejected"
    assert board.section("rejected") is section


def test_board_find_task_returns_section_and_task_case_insensitively():
    # GIVEN a board with tasks in two sections
    t1 = models.Task(id="T1", goal="x")
    t2 = models.Task(id="T2", goal="y")
    board = models.Board(sections=[models.Section("todo", [t1]), models.Section("done", [t2])])

    # WHEN I look up a task by id
    # THEN I get its section and the task
    assert board.find_task("T2") == (board.section("done"), t2)


def test_board_find_task_returns_none_for_unknown_id():
    # GIVEN a board with T1 in todo
    board = models.Board(sections=[models.Section("todo", [models.Task(id="T1", goal="x")])])

    # WHEN I look up a task that doesn't exist
    # THEN I get None
    assert board.find_task("T99") is None


def test_board_lookup_returns_section_and_task():
    # GIVEN a board with T1 in todo
    t1 = models.Task(id="T1", goal="x")
    board = models.Board(sections=[models.Section("todo", [t1])])

    # WHEN I look up an existing task
    # THEN I get its section and the task
    assert board.lookup("t1") == (board.section("todo"), t1)


def test_board_lookup_raises_for_unknown_id():
    # GIVEN an empty board
    board = models.Board()

    # WHEN I look up a task that doesn't exist
    # THEN I get a helpful error
    with pytest.raises(ValueError, match="unknown task: 'T99'"):
        board.lookup("T99")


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


def test_task_after_defaults_to_empty():
    assert models.Task(id="T1", goal="x").after == []


def test_task_after_is_casefolded_at_entry():
    assert models.Task(id="T1", goal="x", after=["T2", "t3"]).after == ["t2", "t3"]


def test_section_order_by_after_puts_dependencies_first():
    t1 = models.Task(id="T1", goal="a")
    t2 = models.Task(id="T2", goal="b", after=["T1"])
    t3 = models.Task(id="T3", goal="c", after=["T2"])
    section = models.Section("todo", [t3, t1, t2])  # wrong order on purpose

    section.order_by_after()

    assert [t.id for t in section.tasks.values()] == ["T1", "T2", "T3"]


def test_section_order_by_after_is_stable():
    # Once T1 is placed, T2 is ready and must keep its original position ahead
    # of the free task T3 (a free-tasks-first order would give T1, T3, T2).
    section = models.Section(
        "todo",
        [
            models.Task(id="T2", goal="b", after=["T1"]),
            models.Task(id="T1", goal="a"),
            models.Task(id="T3", goal="c"),
        ],
    )

    section.order_by_after()

    assert [t.id for t in section.tasks.values()] == ["T1", "T2", "T3"]


def test_section_order_by_after_ignores_unknown_ids():
    section = models.Section(
        "todo",
        [
            models.Task(id="T1", goal="a", after=["T99"]),
            models.Task(id="T2", goal="b"),
        ],
    )

    section.order_by_after()

    assert [t.id for t in section.tasks.values()] == ["T1", "T2"]


def test_section_find_cycle_empty_section_has_no_cycle():
    # GIVEN a section without tasks
    section = models.Section("todo")

    # WHEN I look for a cycle
    # THEN there is none
    assert section._find_cycle() is None


def test_section_find_cycle_acyclic_tasks_have_no_cycle():
    # GIVEN a chain (T1->T2->T3) and a diamond (T4->T5,T6->T7), both acyclic
    section = models.Section(
        "todo",
        [
            models.Task(id="T1", goal="a", after=["T2"]),
            models.Task(id="T2", goal="b", after=["T3"]),
            models.Task(id="T3", goal="c"),
            models.Task(id="T4", goal="d", after=["T5", "T6"]),
            models.Task(id="T5", goal="e", after=["T7"]),
            models.Task(id="T6", goal="f", after=["T7"]),
            models.Task(id="T7", goal="g"),
        ],
    )

    # WHEN I look for a cycle
    # THEN there is none
    assert section._find_cycle() is None


def test_section_find_cycle_detects_self_loop():
    # GIVEN a task that depends on itself
    section = models.Section("todo", [models.Task(id="T1", goal="a", after=["T1"])])

    # WHEN I look for a cycle
    # THEN the self-loop is reported
    assert section._find_cycle() == ["t1", "t1"]


def test_section_find_cycle_detects_two_task_cycle():
    # GIVEN T1 and T2 depending on each other
    section = models.Section(
        "todo",
        [
            models.Task(id="T1", goal="a", after=["T2"]),
            models.Task(id="T2", goal="b", after=["T1"]),
        ],
    )

    # WHEN I look for a cycle
    # THEN the loop is reported, closed (first id repeated at the end)
    assert section._find_cycle() == ["t1", "t2", "t1"]


def test_section_find_cycle_detects_cycle_hidden_among_other_tasks():
    # GIVEN a mostly acyclic section with one 3-cycle among it
    section = models.Section(
        "todo",
        [
            models.Task(id="T1", goal="a", after=["T2"]),
            models.Task(id="T2", goal="b", after=["T3"]),
            models.Task(id="T3", goal="c", after=["T1"]),  # cycle t1 -> t2 -> t3 -> t1
            models.Task(id="T4", goal="d", after=["T1"]),
            models.Task(id="T5", goal="e"),
        ],
    )

    # WHEN I look for a cycle
    # THEN it is found
    cycle = section._find_cycle()

    assert cycle is not None and cycle[0] == cycle[-1] and set(cycle) == {"t1", "t2", "t3"}
