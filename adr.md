# ADR — kanban MCP server

Status: accepted, work in progress
Date: 2026-11-24

Pointers, not a spec — details live in `SKILL.md` and the code.

## State of affairs

- MCP server (stdio) for per-epic kanban boards on disk; `SKILL.md` is a guide when uncertain.

## Decisions

### D1 — Tooling: `fastmcp`, Python >=3.10, uv, entry point `kanban.server:main`, deps `fastmcp` + `filelock`
Ergonomic SDK with stdio built in; portable interpreter floor, standard tooling.

### D2 — Persistence: Markdown files, one board per epic
The caller specifies where the board lives (`board` arg = epic dir or `.md` path);
the board file is `kanban.md` inside it, unless the caller provides a file. For explicitly passed files we 
need to introduce some safeguards:
- only allow .md files
- if the file exists, there needs to be at least a TODO section
Boards stay human-readable and diffable.

### D3 — API: minimal and ID-centric
`list_tasks`, `insert_task`, `move_task`, `split_task`; IDs (`T7`) are the currency, passed back and forth. A tool is added only when a board mechanic needs one.

### D4 — Responsibilities
- `server.py` = API + defaults
- `kanban.py` = pure board mechanics (insert/move/split)
- `io.py` = isolates IO + markdown parsing + all file mechanics
- `models.py` = abstract internal data model

### D5 — Support varying sections with varying move-mechanics.
We do not hard-code sections. Section names can be adjusted freely.
We only require few sections to support board mechanics:
- Todo section: to spawn new tasks
- Rejected section: to park tasks after splitting.

### D6 — Managed vs un-managed sections
Managed sections are edited at will by the MCP; un-managed sections are never modified by it. Only managed sections are parsed into the model — un-managed content never enters the model and round-trips verbatim, so the board is valid by construction and the logic never validates sections.

### D7 — IO mechanics: filelock + atomic tmp-write
Safe read-modify-write on local files; locking sits behind the io boundary because we
may want to add/change backends.

### D8 — Board + task-file writes are two atomic writes, not one transaction
Accepted for now.

### D9 — Tool calls are serialized per board via a sidecar lock file (supersedes the filelock part of D7)
Every mutating MCP call locks the markdown file it operates on for the entire duration of the tool call via a sidecar file.
This ensures that the state in main memory remains in sync with the state of the file system.
Assumptions: local processes only, direct access to the local file system — no NFS or
network shares, where filelock guarantees do not hold.

### D10 — No sub-tasks
If a task is too big it must be split into smaller tasks. To group tasks, create a new board (see D2).

### D11 — Op: Split
To split a task:
- Divide it into smaller tasks and move them into TODO
- Reject the split task

### D12 — Op: Move
To move a task:
- Relocate the task bullet verbatim to the target section
- Which moves are allowed stays configurable per board — kept flexible, generally not hard-coded (see D5)

### D13 — Dependencies only order, never block
A task may declare which tasks should be finished first. The sole effect is the sort order within sections, so free tasks surface first in todo. Dependencies never restrict moves and never raise errors. Cross-section IDs impose no constraint. Unknown IDs may be removed at will. Inserting a task that depends on an unknown ID is rejected as a likely typo.

### D14 — Invariant: sections are always sorted by dependency
Tasks within a section are ordered by dependency, and every manipulation respects that order — insert, move, split, and read all leave sections sorted. Reading re-sorts silently — a wrong order on disk is corrected, not reported — and the next write persists it.

### D15 — Task ids: any alphanumeric on disk, `T<n>` only when generated
A task id on the board is any alphanumeric token, unique case-insensitively per board (`Foo` and `foo` are the same task). The MCP only *generates* ids in the `T<n>` format: the counter is one past the highest existing `T<n>` id, so generated ids never collide with board content. Related to D13: a trailing `?<word>` on a bullet is always parsed as a dependency marker, so a goal must not end in `?<word>`.

### D16 — Supported dependency relations
Task insertion supports is_after and is_before relation, but the persisted markdown only supports is_after. This allows flexible use while Markdown format remains minimal.
