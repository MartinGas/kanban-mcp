"""System tests: drive the MCP server in-memory against a real board file."""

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

# After moving T1 -> refined: managed sections are re-rendered from the board
# (casefolded headers), un-managed content (preamble, Info) stays verbatim, and
# the newly created `refined` section is appended at the end.
BOARD_MD_AFTER_MOVE = (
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
    "## refined\n"
    "- T1: write parser\n"
)


def make_board(tmp_path: pathlib.Path) -> pathlib.Path:
    path = tmp_path / "kanban.md"
    path.write_text(BOARD_MD)
    return path


def test_list_tasks_over_mcp(tmp_path):
    path = make_board(tmp_path)

    async def scenario():
        async with Client(server.mcp) as client:
            return (await client.call_tool("list_tasks", {"board_path": str(path)})).data

    assert asyncio.run(scenario()) == {
        "todo": ["T1", "T2"],
        "in progress": ["T3"],
        "done": ["T0"],
    }


def test_move_task_over_mcp_updates_file(tmp_path):
    path = make_board(tmp_path)

    async def scenario():
        async with Client(server.mcp) as client:
            await client.call_tool(
                "move_task", {"board_path": str(path), "id": "t1", "target": "REFINED"}
            )
            return (await client.call_tool("list_tasks", {"board_path": str(path)})).data

    assert asyncio.run(scenario()) == {
        "todo": ["T2"],
        "refined": ["T1"],
        "in progress": ["T3"],
        "done": ["T0"],
    }
    assert path.read_text() == BOARD_MD_AFTER_MOVE


def test_move_task_unknown_target_over_mcp_raises(tmp_path):
    path = make_board(tmp_path)

    async def scenario():
        async with Client(server.mcp) as client:
            await client.call_tool(
                "move_task", {"board_path": str(path), "id": "T1", "target": "info"}
            )

    with pytest.raises(Exception):
        asyncio.run(scenario())


def test_move_task_disallowed_move_over_mcp_raises(tmp_path):
    path = make_board(tmp_path)

    async def scenario():
        async with Client(server.mcp) as client:
            await client.call_tool(
                "move_task", {"board_path": str(path), "id": "T1", "target": "done"}
            )

    with pytest.raises(Exception):
        asyncio.run(scenario())
    assert path.read_text() == BOARD_MD  # board file untouched on error


# After inserting a task: the new bullet is appended to the todo section
# (re-rendered casefolded), un-managed content (preamble, Info) stays verbatim.
# The counter is derived from the highest existing task id: T0..T3 -> new id T4.
BOARD_MD_AFTER_INSERT = (
    "# Demo epic\n"
    "\n"
    "## Info\n"
    "some context\n"
    "\n"
    "## todo\n"
    "- T1: write parser\n"
    "- T2: wire server\n"
    "- T4: add tests\n"
    "## in progress\n"
    "- T3: ship it\n"
    "## done\n"
    "- T0: init\n"
)


def test_insert_task_over_mcp_inserts_and_returns_id(tmp_path):
    path = make_board(tmp_path)

    async def scenario():
        async with Client(server.mcp) as client:
            result = await client.call_tool(
                "insert_task", {"board_path": str(path), "goal": "add tests"}
            )
            listing = (await client.call_tool("list_tasks", {"board_path": str(path)})).data
            return result.data, listing

    new_id, listing = asyncio.run(scenario())

    assert new_id == "T4"
    assert listing == {"todo": ["T1", "T2", "T4"], "in progress": ["T3"], "done": ["T0"]}
    assert path.read_text() == BOARD_MD_AFTER_INSERT
