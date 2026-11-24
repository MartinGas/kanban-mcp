---
name: kanban
description: >-
  Load this skill whenever work is managed on the on-disk kanban board:
  capturing, refining, starting, blocking, rejecting, or completing tasks
  for an epic/goal, or when the user asks what to work on next. The user
  points to the board (.cache/<epic-slug>/kanban.md in the project root);
  boards persist across sessions.
---

# Kanban task board

Per-epic board on disk, persists across sessions. `kanban.md` is the source of truth for status.

## Layout

```
.cache/<epic-slug>/
├── kanban.md
└── tasks/
    ├── T<n>.md         # task file, created from templates/task.md
    └── T<n>/           # optional extra work files for the task
```

## kanban.md

Title, then the task counter, then sections in this order:
`Info`, `TODO`, `Refined`, `In Progress`, `Rejected`, `Blocked`, `Done`.

```markdown
# Kanban: <epic title>

Next: T7

## Info
...
```

- `Info`: epic-wide context, constraints, decisions. Not a task list.
- Task bullet, fixed shape:

  ```markdown
  - `T7` <goal>
  ```

  - `<goal>`: one line stating what must be accomplished to complete the task — the checkable acceptance criterion. No title/note split.
  - Label `T<n>`: sequential per board, taken from the `Next:` counter. Unique per board only; never reused or renamed within a board.
- Moving a task = moving its bullet verbatim. Never reword, never duplicate.
- All details (plan, blockers, reasons, outcomes, links) live in the task's work files.

## Task file `tasks/T<n>.md`

Created from `templates/task.md` at capture time; its `Status` mirrors the bullet's
section. The file doubles as a save-for-later bin: dump anything already known
(paths, links, snippets, constraints) into `Captured info` right away — raw is
fine, refinement organizes it into a `Plan`.
TODO → Refined only with a complete `Plan` in the file — Refined = build-ready
(plan/build split). The board bullet itself is the acceptance criterion.

## Workflows

- **Resume / "what next?"**: the user points to the board (path or epic slug); read that `kanban.md`, report counts per section. Resume In Progress; else take the first Refined; else refine a TODO.
- **Capture**: take label from `Next: T<n>` → create `tasks/T<n>.md` from template → dump any known info (paths, links, snippets) into its `Captured info` → bullet in TODO → bump counter to `T<n+1>`.
- **Refine**: fill Plan in the task file → move bullet TODO → Refined.
- **Start**: Refined → In Progress, set Status + date in the file. One In Progress per session unless told otherwise.
- **Block**: → Blocked; blocker in the task file.
- **Reject**: → Rejected; reason in the task file. Keep bullet and task file for history.
- **Done**: → Done; outcome/link in the task file, tick plan checkboxes, Status: Done.

## Invariants

- Board and task files are updated in the same step as the work — never claim a status that isn't on disk.
- Never delete or rename a task file or label; Rejected/Done stay on the board.
- Board edits stay minimal (add/move one bullet verbatim, bump the counter); everything else goes in the task files.
