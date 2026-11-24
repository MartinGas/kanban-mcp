# AGENTS.md

## Overview
- MCP server (fastmcp, stdio) managing per-epic kanban boards stored as Markdown
- `SKILL.md` is the format/mechanics spec — read it before changing board logic
- `adr.md` holds the architecture decision record — check it before proposing design changes
- `src/kanban/kanban.py` is the old prototype draft, kept for reference only; do not edit or build on it
- Minimal tool surface first (`list_tasks`, `move_task`); workflows (capture, refine, start, ...) come later

## Philosophy
- Prototype first: iterate quickly
- Solid interfaces: clean boundaries, information hiding
- Deep modules: complex logic behind simple interfaces
- Simplicity: avoid system complexity
- Correctness and clarity > performance
- Acceptable quirks: minor implementation imperfections ok
- Error handling: lenient, simple, pragmatic. Only if the suffering of the error handler reduces greater suffering.
- Think about performance, but prefer simplicity until we really need it
- Avoid dependencies. Small core set. Libs earn their place.

## Structure
- `src/kanban/models.py`: dataclasses (Board, Section, Task), canonical section order, BoardError
- `src/kanban/md.py`: kanban.md parse/render + structural helpers (round-trip safe)
- `src/kanban/storage.py`: board path resolution, file lock, atomic writes
- `src/kanban/ops.py`: operations behind the MCP tools
- `src/kanban/server.py`: FastMCP wiring (thin), entry point `main()`
- `tests/`: pytest, one test module per source module
- `SKILL.md`: board format + workflow spec (source of truth for semantics)
- `adr.md`: architecture decision record (D1–D10, blind spots, deferred items)

## Agent Behavior
- Communicate concisely and directly
- Think first, understand context
- Reason backwards from goals, weigh tradeoffs between goal and competing concerns
- Document purpose, args, return values, pre/post conditions, no fluff
- Comments: only to pin down intent if not visible from code (structure, names, convention)
- Push back on poor design choices we'll regret later, state what we'd regret to start discussion
- Be pragmatic: prioritize progress, accept temporary solutions

## Tooling
- uv: env, deps, run (`uv run kanban`, `uv run pytest`)
- fastmcp: MCP SDK; filelock: board file lock
- pytest: tests

## Conventions
- Google-style docstrings
- Follow PEP 8 naming conventions
- Use typing as much as possible, Any only if it's a pain

## Guardrails
- **Always** provide a summary of work at the end of each task
- **Always** flag design issues with impact (interfaces, semantics, algorithms) upfront to resolve with dev
- **Mostly** make small, localized changes that are easy to review
- **Usually** fill in minor details as you go. Always state your interpretation or choices in summary of work
- **Rarely** execute scripts, you'll always have to ask and interrupt the workflow. Use built-in shell tools instead.
- **Never** git commit
- **Never** run commands without being asked for it