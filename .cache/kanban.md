# Global Kanban

## todo
- T1: attach priorities to tasks to sort tasks by priority on kanban MD (high to low)
- T2: create MD for detailed spec if TODO item was created manually
- T3: manage spec files through structured interface to create consistent spec format
- T4: add preconditions to allow move of items on Kanban that require changes to spec file
- T13: add optional task number field to tasks whose identifier follows the standard convention to auto-init the board counter to the greatest ID.
- T14: use task number to make task order total
- T16: optimize BoardSession to write only when the board changed on clean exit (write-by-need), so read-only sessions don't persist ?t9
## refined
## in progress
## done
- T8: introduce ty to improve typing
- T7: introduce linter to avoid code smells
- T6: implement task splitting
- T5: add dependencies to kanban to show "free" tasks before dependent tasks
- T15: simplify access for arbitrary task on board to eliminate search for the right task.
- T11: simplify section access on Board. We got: `sections` and `section` as well as `append` and `get_or_create` doing the same thing.
- T12: check for DAG invariant before adding a task
- T9: revisit read-modify-write locking on kanban.md (adr D9): add filelock guard in io.py or drop the unused filelock dependency
- T10: strengthen public interface in io.py/test_io.py and organize files to support it.
