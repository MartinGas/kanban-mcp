# kanban

MCP server for per-epic kanban boards stored as Markdown files. The board
format and workflow semantics are specified in `SKILL.md` — that file is
the source of truth for board mechanics.

## Board location

Every tool takes a `board` argument: an epic slug (`my-epic` resolves to
`.cache/my-epic/kanban.md` under the project root) or a path to a `kanban.md`
file.

## Tools

- `list_tasks(board, section=None)` — list tasks, optionally filtered to one
  section; without `section`, returns all sections with counts.
- `move_task(board, id, target)` — move a task bullet verbatim to another
  section and stamp `Status:` in its task file (`tasks/T<n>.md`).

## Run

```sh
uv run kanban   # stdio MCP server
```

Client config (e.g. Vibe, Claude Code):

```json
{"mcpServers": {"kanban": {"command": "uv", "args": ["run", "--project", "/path/to/kanban", "kanban"]}}}
```
