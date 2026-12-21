# logparse

Write `logparse.py` in this folder: a parser for application log files and a command-line report tool. Python 3, standard library only.

## Log format

A record starts with a line of this exact shape:

    YYYY-MM-DD HH:MM:SS[.fraction] <offset> <LEVEL> <service>: <message>

- `<offset>` is `Z` or `+HH:MM` or `-HH:MM` (the time zone of that timestamp).
- `<LEVEL>` is one of `DEBUG`, `INFO`, `WARN`, `ERROR`, `FATAL`.
- `<service>` is one word (letters, digits, `-`, `_`, `.`), followed directly by a colon and one space, then the message (it may be empty).
- Every following line that is not itself the start of a record belongs to the same record as a continuation. Continuation lines are joined to the message with `\n`, unchanged (leading spaces kept). A blank line inside a record is kept as an empty continuation line, but trailing blank lines at the end of a record are dropped.
- A line only starts a record when it matches the shape above completely. A line that looks like a timestamp but has no offset, or an unknown level, is a continuation line.
- Lines before the first record are ignored.

## Library

`parse(text)` returns a list of records in file order. Each record is a dict with keys `time` (a timezone-aware `datetime` converted to UTC, fractions of a second dropped), `level`, `service` and `message`.

## Command line

`python3 logparse.py <command> <file>`. All times in the output are UTC. Every command reads the whole file, then prints:

- `count`: the number of records.
- `levels`: one line `<LEVEL> <count>` per level that occurs, most frequent first, equal counts in alphabetical order of level.
- `services`: one line `<service> <count>` per service, most frequent first, equal counts alphabetical.
- `daily`: one line `<YYYY-MM-DD> <count>` per UTC date that has records, oldest first. The date is the UTC date, so a record at `2024-03-01 00:30:00 +02:00` counts for `2024-02-29`.
- `errors`: one line per record of level `ERROR` or `FATAL`, in file order: `<YYYY-MM-DDTHH:MM:SSZ> <service>: <first line of the message>`, followed by ` (+N lines)` when the message has N more lines.

Errors (unreadable file, unknown command, missing arguments): print one line to standard error starting with `logparse:`, nothing to standard output, exit status 2. `--help` or `-h` prints a usage text naming all five commands and exits 0.
