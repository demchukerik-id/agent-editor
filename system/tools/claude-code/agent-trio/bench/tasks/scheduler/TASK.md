# scheduler

Write `scheduler.py` in this folder: a dependency-ordering scheduler for build steps, with a command-line interface. Python 3, standard library only.

A graph is a dict that maps a task name (a string) to the list of task names it depends on. A task runs only after everything it depends on.

## Library

`schedule(deps)` returns one list of all task names in a valid run order.
- A name that only appears inside a dependency list and is not a key of `deps` is still a task, with no dependencies, and is part of the result.
- A dependency listed twice counts once.
- The order is deterministic: whenever several tasks are ready (all their dependencies already placed), the one whose name sorts first (plain string comparison) goes first. So `schedule({"b": [], "a": ["b"], "c": []})` is `["b", "a", "c"]` (after `b`, both `a` and `c` are ready and `a` sorts first).
- A cycle (including a task that depends on itself) raises `CycleError`. `CycleError` is a subclass of `ValueError` defined in the module and has an attribute `cycle`: a list of task names where each name depends on the next one and the last depends on the first. It starts with the name that sorts first among the names in the cycle. A self-dependency gives `["a"]`. If the graph holds several cycles, report any one of them.
- The input dict is never modified.

`levels(deps)` groups the same tasks into batches that could run in parallel: a list of lists. Level 0 holds the tasks with no dependencies, level 1 the tasks whose dependencies are all in level 0, and so on (each task is in the first level where all its dependencies are in earlier levels). Names inside a level are sorted. A cycle raises `CycleError` too.

## Command line

`python3 scheduler.py <command> [file]` reads the graph as a JSON object from the file, or from standard input when no file is given.
- `order`: print the result of `schedule`, one name per line.
- `levels`: print the result of `levels`, one level per line, names separated by one space.
- On a cycle: print `scheduler: cycle: a -> b -> c -> a` (the names of `CycleError.cycle` with the first name repeated at the end) to standard error, nothing to standard output, exit status 3.
- Invalid JSON, a JSON value that is not an object of lists of strings, an unreadable file, an unknown command: one line to standard error starting with `scheduler:`, nothing to standard output, exit status 2.
- `--help` or `-h` prints a usage text naming both commands and exits 0.
