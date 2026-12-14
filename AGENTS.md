# AGENTS.md

## Overview
- MCP server (fastmcp, stdio) managing per-epic kanban boards stored as Markdown
- `SKILL.md` is the initial format/mechanics spec — check back with it but consider that we've made newer decisions since then. Consider as guide if uncertain.
- `adr.md` holds the architecture decision record — check it before proposing design changes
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
- `src/kanban/models.py`: data models, stupid, no behavior beyond look ups
- `src/kanban/server.py`: FastMCP wiring (thin), entry point `main()`
- `src/kanban/io.py`: all IO and parsing logic, no string parsing anywhere else!
- `src/kanban/kanban.py`: pure Kanban board mechanics
- `tests/`: pytest, one test module per source module
- `SKILL.md`: board format + workflow spec — guide when uncertain, not source of truth
- `adr.md`: architecture decision record

## Guardrails
- Always communicate concisely and directly
- Always analyze decisions dialectically to clear up blind spots so the dev has all info to make the best decision.
- Always think within context before you act. If context is missing, ask for it.
- Always reason backwards from goals, weigh tradeoffs between goal and competing concerns
- Always document purpose, args, return values, pre/post conditions, no fluff
- Always use inline comments if and only if you need to pin down intent that is not visible from code (structure, names, convention). Inline-comments shall be as short as possible, mostly 1 succinct line.
- Always push back on poor design choices we'll regret later. State what we'd regret to start a discussion
- Mostly prioritize progress, accept temporary solutions
- Rarely edit more than 2 files at the same time, unless explicitly asked for it. 

## Coding workflow
A linear workflow typically looks like this:
1. Pick a work item from Kanban board together with dev
2. Refine the work item. Wait for approval of the spec with dev.
3. Set up tests that check the spec. Can be skipped if behavior is checked already.
4. Implement the spec'd change. Wait for sign-off by dev.
5. Mark work item done. 

Often we don't work linearly, but work concurrently on specs and implementation. 
A planner agent writes the spec and a separate implementer agent consumes it to produce tests and code.

## Testing
Some general rules you should follow on testing:
1. Write or modify tests before you write the implementation.
2. Test primarily public functions. Only test private functions if they've absorbed substantial complexity that's hard to test through public functions.
3. Prefer black-box tests of the object under test (e.g. unit, interaction, system).
4. Use minimal asserts while covering the test objective.

Special rules that only apply to system tests:
- Write few system tests. If you can extend an existing one with new behavior that covers the same use case, go for it.

## Tech stack
- uv: env, deps, run (`uv run kanban`, `uv run pytest`)
- fastmcp: MCP SDK; filelock: board file lock
- pytest: tests
- ty: type checker, ruff: linter (config in pyproject.toml)

## Tooling
- We're using a Kanban to manage our own development too. Since this is a small project, we're using one board for everything at `.cache/kanban.md`. Use the Kanban MCP to manage it.
- Validation: run command line `./scripts/validate.sh` to match the bash whitelist, no other command chained in. Runs `ty`, `ruff`, and unit tests until first failure.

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