# ADR — kanban MCP server

Status: accepted, work in progress
Date: 2026-11-24

Pointers, not a spec — details live in `SKILL.md` and the code.

## State of affairs

- MCP server (stdio) for per-epic kanban boards on disk; `SKILL.md` is the semantics spec.
- Coming up next, in order: tests, `capture` (Next counter + task-file template), the
  remaining workflow verbs, then caching / alternative backends behind the io boundary.

## Decisions

### D1 — Tooling: `fastmcp`, Python >=3.10, uv, entry point `kanban.server:main`, deps `fastmcp` + `filelock`
Ergonomic SDK with stdio built in; portable interpreter floor, standard tooling.

### D2 — Persistence: Markdown files, one board per epic
The caller specifies where the board lives (`board` arg = epic dir or `.md` path);
the board file is `kanban.md` inside it. Boards stay human-readable and diffable.
Name-based resolution (`.cache/<name>/`) dropped for now — simpler for the caller to
pass the location.

### D3 — API: minimal and ID-centric
`list_tasks` and `move_task`; IDs (`T7`) are the currency, passed back and forth.

### D4 — Responsibilities
- `server.py` = API + defaults
- `board.py` = models + pure logic
- `io.py` = isolates IO + markdown parsing + all file mechanics
- `models.py` = abstract internal data model

### D5 — Sections: data on the board, not constants in logic
Extra sections are allowed even if the mechanics don't use them; they remain untouched.
Sections are matched case-insensitively against the board's own sections. An unknown
section on read is treated as empty; on modify (e.g. a move target) it is an error.

### D6 — IO mechanics: filelock + atomic tmp-write
Safe read-modify-write on local files; locking sits behind the io boundary because we
may want to add/change backends.

### D7 — Board + task-file writes are two atomic writes, not one transaction
Accepted for now.

### D8 — MCP has full control over owned sections
The board model is valid by construction: io parses only owned sections (config passed in), so the logic never validates sections — unknown content never enters the model and round-trips as raw text.

### D9 — Race conditions are not handled for now (no locking around read-modify-write; supersedes the filelock part of D6)
Single-user local files for now; revisit if concurrent access appears.
