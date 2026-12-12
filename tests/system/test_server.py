"""System tests: end-to-end workflows driving the MCP server against real board files.

Each test follows GIVEN / WHEN / THEN.
"""

import asyncio
import pathlib

import pytest
from fastmcp import Client

from kanban import server

BOARD_MD = (
    "# Demo epic\n"
    "\n"
    "## Info\n"
    "some context\n"
    "\n"
    "## TODO\n"
    "- T1: write parser\n"
    "- T2: wire server\n"
    "\n"
    "## In Progress\n"
    "- T3: ship it\n"
    "\n"
    "## Done\n"
    "- T0: init\n"
)


def make_board(tmp_path: pathlib.Path) -> pathlib.Path:
    path = tmp_path / "kanban.md"
    path.write_text(BOARD_MD)
    return path


def query_ids(path: pathlib.Path) -> dict[str, list[str]]:
    """WHEN step helper: query the task identifiers via the MCP server."""
    async def run():
        async with Client(server.mcp) as client:
            return (await client.call_tool("list_tasks", {"board_path": str(path)})).data

    return asyncio.run(run())


def test_query_identifiers_of_preexisting_board(tmp_path: pathlib.Path):
    # GIVEN a pre-existing board
    path = make_board(tmp_path)

    # WHEN I query the task identifiers
    listing = query_ids(path)

    # THEN I get the ones on the board
    assert listing == {"todo": ["T1", "T2"], "in progress": ["T3"], "done": ["T0"]}


def test_insert_into_missing_board_then_query(tmp_path: pathlib.Path):
    # GIVEN no pre-existing board
    path = tmp_path / "kanban.md"
    assert not path.exists()

    # WHEN I insert new TODO items and then query the items
    async def run():
        async with Client(server.mcp) as client:
            first = await client.call_tool("insert_task", {"board_path": str(path), "goal": "write parser"})
            second = await client.call_tool("insert_task", {"board_path": str(path), "goal": "wire server"})
            listing = (await client.call_tool("list_tasks", {"board_path": str(path)})).data
            return first.data, second.data, listing

    first_id, second_id, listing = asyncio.run(run())

    # THEN I get what I put in, under ids inferred from the board on disk
    assert (first_id, second_id) == ("T1", "T2")
    assert listing == {"todo": ["T1", "T2"]}
    assert path.read_text() == "## todo\n- T1: write parser\n- T2: wire server\n"


def test_move_task_through_workflow_until_done(tmp_path: pathlib.Path):
    # GIVEN a pre-existing board with T1 in TODO
    path = make_board(tmp_path)

    # WHEN I move T1 from TODO to Refined to In Progress to Blocked to In Progress to Done
    async def run():
        async with Client(server.mcp) as client:
            for target in ["refined", "in progress", "blocked", "in progress", "done"]:
                await client.call_tool(
                    "move_task",
                    {"board_path": str(path), "id": "T1", "target": target},
                )
            return (await client.call_tool("list_tasks", {"board_path": str(path)})).data

    listing = asyncio.run(run())

    # THEN the moves are reflected in the query and on disk
    assert listing == {
        "todo": ["T2"],
        "in progress": ["T3"],
        "done": ["T0", "T1"],
        "refined": [],
        "blocked": [],
    }
    assert path.read_text() == (
        "# Demo epic\n"
        "\n"
        "## Info\n"
        "some context\n"
        "\n"
        "## todo\n"
        "- T2: wire server\n"
        "## in progress\n"
        "- T3: ship it\n"
        "## done\n"
        "- T0: init\n"
        "- T1: write parser\n"
        "## refined\n"
        "## blocked\n"
    )


def test_move_unknown_task_errors_helpfully(tmp_path: pathlib.Path):
    # GIVEN a pre-existing board
    path = make_board(tmp_path)

    # WHEN I try to move a task that doesn't exist on the board
    async def run():
        async with Client(server.mcp) as client:
            await client.call_tool(
                "move_task",
                {"board_path": str(path), "id": "T99", "target": "refined"},
            )

    # THEN I get an error saying the task doesn't exist
    with pytest.raises(Exception, match="unknown task: 'T99'"):
        asyncio.run(run())
    assert path.read_text() == BOARD_MD  # board file untouched on error


def test_move_task_to_disallowed_section_errors_helpfully(tmp_path: pathlib.Path):
    # GIVEN a pre-existing board with T1 in TODO
    path = make_board(tmp_path)

    # WHEN I try to move T1 from TODO directly to DONE
    async def run():
        async with Client(server.mcp) as client:
            await client.call_tool(
                "move_task",
                {"board_path": str(path), "id": "T1", "target": "done"},
            )

    # THEN I get an error saying the move is not allowed by the kanban rules
    with pytest.raises(
        Exception,
        match="cannot move task 'T1' from section 'todo' to section 'done': not permitted by kanban rules",
    ):
        asyncio.run(run())
    assert path.read_text() == BOARD_MD  # board file untouched on error

def test_add_move_split(tmp_path: pathlib.Path):
    # GIVEN a pre-existing board (T1, T2 in TODO; T3 in progress; T0 done)
    path = make_board(tmp_path)

    # WHEN I add a task, walk it todo -> refined -> in progress, split it, then walk one child to in progress
    async def run():
        async with Client(server.mcp) as client:
            added = await client.call_tool("insert_task", {"board_path": str(path), "goal": "big task"})
            for target in ["refined", "in progress"]:
                await client.call_tool("move_task", {"board_path": str(path), "id": added.data, "target": target})
            split = await client.call_tool(
                "split_task", {"board_path": str(path), "id": added.data, "goals": ["part a", "part b"]}
            )
            child = split.data[0]
            for target in ["refined", "in progress"]:
                await client.call_tool("move_task", {"board_path": str(path), "id": child, "target": target})
            listing = (await client.call_tool("list_tasks", {"board_path": str(path)})).data
            return added.data, split.data, listing

    added_id, new_ids, listing = asyncio.run(run())

    # THEN the added task got a fresh id, the split seeded todo and rejected the parent, and the listing reflects it
    assert added_id == "T4"
    assert new_ids == ["T5", "T6"]
    assert listing == {
        "todo": ["T1", "T2", "T6"],
        "refined": [],
        "in progress": ["T3", "T5"],
        "done": ["T0"],
        "rejected": ["T4"],
    }


def test_insert_with_epic_directory_creates_kanban_md_inside_it(tmp_path: pathlib.Path):
    # GIVEN an empty epic directory (no board file yet)

    # WHEN I insert a task passing the directory
    async def run():
        async with Client(server.mcp) as client:
            new_id = await client.call_tool("insert_task", {"board_path": str(tmp_path), "goal": "write parser"})
            listing = (await client.call_tool("list_tasks", {"board_path": str(tmp_path)})).data
            return new_id.data, listing

    new_id, listing = asyncio.run(run())

    # THEN the board file is created inside the directory and holds the task
    assert new_id == "T1"
    assert listing == {"todo": ["T1"]}
    assert (tmp_path / "kanban.md").read_text() == "## todo\n- T1: write parser\n"


def test_insert_with_dependency_orders_todo_and_persists_marker(tmp_path: pathlib.Path):
    # GIVEN a pre-existing board with T1 in todo
    path = tmp_path / "kanban.md"
    path.write_text("## todo\n- T1: write parser\n")

    # WHEN I insert one task before T1 and one after T1 via the MCP tool
    async def run():
        async with Client(server.mcp) as client:
            await client.call_tool(
                "insert_task", {"board_path": str(path), "goal": "plan epic", "is_before": ["T1"]}
            )
            await client.call_tool(
                "insert_task", {"board_path": str(path), "goal": "wire server", "is_after": ["T1"]}
            )

    asyncio.run(run())

    # THEN the new tasks wrap T1 and both markers are persisted on disk, surviving a fresh load
    assert path.read_text() == "## todo\n- T2: plan epic\n- T1: write parser ?t2\n- T3: wire server ?t1\n"


def test_insert_with_unknown_dependency_errors_and_leaves_file_untouched(tmp_path: pathlib.Path):
    # GIVEN a pre-existing board
    path = tmp_path / "kanban.md"
    path.write_text("## TODO\n- T1: write parser\n")

    # WHEN I insert a task depending on, or preceding, a task that doesn't exist
    async def run(relation: dict):
        async with Client(server.mcp) as client:
            await client.call_tool("insert_task", {"board_path": str(path), "goal": "ship it", **relation})

    # THEN I get a helpful error for both relations and the board file is untouched
    with pytest.raises(Exception, match="unknown task: 'T99'"):
        asyncio.run(run({"is_after": ["T99"]}))
    with pytest.raises(Exception, match="unknown task: 'T99'"):
        asyncio.run(run({"is_before": ["T99"]}))
    assert path.read_text() == "## TODO\n- T1: write parser\n"


def test_insert_with_cycle_closing_dependency_errors_and_leaves_file_untouched(tmp_path: pathlib.Path):
    # GIVEN a pre-existing board where T2 depends on T1
    path = tmp_path / "kanban.md"
    path.write_text("## TODO\n- T1: write parser\n- T2: wire server ?T1\n")

    # WHEN I insert a task after T2 but before T1, closing a cycle
    async def run():
        async with Client(server.mcp) as client:
            await client.call_tool(
                "insert_task",
                {"board_path": str(path), "goal": "ship it", "is_after": ["T2"], "is_before": ["T1"]},
            )

    # THEN I get a cycle error and the board file is untouched despite the in-memory mutation
    with pytest.raises(Exception, match="dependency cycle detected"):
        asyncio.run(run())
    assert path.read_text() == "## TODO\n- T1: write parser\n- T2: wire server ?T1\n"
