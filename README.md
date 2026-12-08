# Kanban-MCP

Organize agentic development like any other form of development: a kanban board keeps track of what your agents are working on. 
Everything stays in your editor as plain Markdown inside your repo, so the board versions along with your code. 
The MCP helps your agent maintain the board's structure and prevents unwanted changes.

The board does not push any workflow, though at the moment we only support fixed sections.

## How to use
Run the server over stdio:

```sh
uv run kanban
```

Register it in your harness's MCP client config.

## Tools
The MCP mostly provides tools to udpate the Kanban board safely. 
- `list_tasks`: returns task-IDs grouped by section.
- `insert_task`: add a new task with a fresh ID with an optional dependency. Returns the new task's ID.
- `move_task`: move a task from one section to another, according to the usual rules.
- `split_task`: split the parent task into smaller tasks and retire the parent.
