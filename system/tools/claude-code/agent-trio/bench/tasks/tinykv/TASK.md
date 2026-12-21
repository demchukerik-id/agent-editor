# tinykv

Build the Python package `tinykv/` in this folder: a small key-value store with expiry, nested transactions, a write-ahead log and a text command language. `import tinykv` and `python3 -m tinykv` must work from this folder. Python 3, standard library only. Keys and values are strings.

## Files

- `tinykv/store.py`: `Store`, `StoreError`
- `tinykv/wal.py`: `LogError`, plus whatever log helpers you need
- `tinykv/commands.py`: `execute(db, line)`
- `tinykv/db.py`: `DB`
- `tinykv/__main__.py`: the command line
- `tinykv/__init__.py` exports `Store`, `StoreError`, `DB`, `LogError`.

`StoreError` and `LogError` are subclasses of `ValueError`.

## Store (store.py)

`Store(clock=time.time)`: all time comes from `clock()`, a function returning seconds as a float.
- `set(key, value, ttl=None)`: stores the value. With `ttl` (seconds, above 0) the key expires at `clock() + ttl`. A `set` without `ttl` removes any existing expiry.
- A key is expired when `expires_at <= clock()`. Expired keys behave as if they did not exist in every method.
- `get(key)` returns the value or `None`. `exists(key)` returns a bool.
- `delete(key)` returns `True` when a live key was removed, else `False`.
- `incr(key, by=1)` adds to the integer stored in the key and returns the new integer. A missing key counts as 0. The stored value must be a decimal integer string (an optional leading `-`), otherwise `StoreError`. The result is stored as a string and an existing expiry is kept.
- `expire(key, ttl)` sets the expiry to `clock() + ttl` and returns `True` for a live key, `False` for a missing one. A `ttl` of 0 or less deletes the key at once (returns `True` when it existed).
- `ttl(key)` returns `None` for a missing key, `-1` for a key without expiry, otherwise the remaining seconds rounded up to a whole number.
- `keys(pattern="*")` returns the sorted list of live keys matching the pattern. In the pattern `*` matches any run of characters (also none), `?` matches exactly one character and every other character, including `[`, matches itself.
- Transactions: `begin()`, `commit()`, `rollback()`, and `depth()` (the number of open transactions). They nest. Changes inside a transaction are visible to reads at once. `rollback()` restores the state (values and expiry times) from when that `begin()` was called. `commit()` of an inner transaction keeps its changes but they are undone if an outer transaction rolls back. `commit()` or `rollback()` with no open transaction raises `StoreError`.

## Write-ahead log (wal.py and db.py)

`DB(path=None, clock=time.time)` wraps a `Store`. With a `path`, every change is appended to that file and the log is replayed when the DB is opened. `db.store` is the underlying `Store`. `db.execute(line)` runs one text command (see below). `db.begin()`, `db.commit()`, `db.rollback()`, `db.set(...)`, `db.get(...)`, `db.delete(...)`, `db.incr(...)`, `db.expire(...)` do what the Store methods do and log the changes. `db.close()` flushes and closes the file.

Log format: one JSON array per line, UTF-8:
- `["set", key, value, expires_at]` where `expires_at` is the absolute time (a number) or `null`.
- `["del", key]`
- `["expireat", key, expires_at]`

What is logged:
- Only operations that changed something. A `delete` of a missing key, or an `expire` of a missing key, writes nothing. `incr` is logged as a `set` with the new value and the key's current `expires_at`. `expire` is logged as `expireat` (a `ttl` of 0 or less is logged as a `del`).
- Outside a transaction each change is written (and flushed) as its own line right away.
- Inside a transaction nothing is written until the outermost `commit()`. Then the committed changes are written in the order they happened as one block: a line `["begin"]`, the change lines, a line `["commit"]`. Changes that were rolled back are not written; changes of an inner committed transaction are part of the outer block. A transaction without any change writes nothing.

Replaying on open:
- Change lines outside a block are applied as they come. A block is applied only when its `["commit"]` line is present: a block at the end of the file without `["commit"]` (a crash in the middle of a write) is ignored completely.
- A last line that is not valid JSON (a half-written line) is ignored. An invalid line anywhere else raises `LogError`.
- After the replay, keys whose `expires_at` is not above `clock()` are dropped. The log file is not rewritten.
- Opening with a `path` that does not exist yet starts empty and creates the file on the first write.

## Commands (commands.py)

`execute(db, line)` runs one command line and returns the response as a string; it never raises. Commands are case-insensitive. A line is split on whitespace; a token may be written in double quotes, which keeps spaces inside it, with the escapes `\"`, `\\`, `\n` and `\t`. A quote that is not closed gives `ERR unbalanced quotes`. A blank line returns `""`.

| Command | Response |
|---|---|
| `SET key value [EX seconds]` | `OK`. `EX` needs an integer above 0, else `ERR invalid expire time` |
| `GET key` | the value as it is, or `(nil)` |
| `DEL key [key ...]` | `(integer) N`, N = number of keys deleted |
| `EXISTS key` | `(integer) 1` or `(integer) 0` |
| `INCR key [by]` | `(integer) N`. A value or `by` that is not an integer: `ERR value is not an integer` |
| `KEYS [pattern]` | the matching keys, one per line, or `(empty)` |
| `TTL key` | `(integer) N`, `(integer) -1` without expiry, `(integer) -2` for a missing key |
| `EXPIRE key seconds` | `(integer) 1` or `(integer) 0` |
| `BEGIN`, `COMMIT`, `ROLLBACK` | `OK`. `COMMIT` or `ROLLBACK` without `BEGIN`: `ERR no transaction` |

Unknown command: `ERR unknown command 'NAME'` with NAME as typed. Wrong number of arguments: `ERR wrong number of arguments for 'NAME'` with NAME in upper case.

## Command line

`python3 -m tinykv <logfile>` opens a `DB` on the file, reads commands from standard input, one per line, and prints each response on its own line (nothing for a blank line). It exits with status 0 at the end of the input. When the environment variable `TINYKV_NOW` is set, the clock is the constant float in it, otherwise `time.time`. Without an argument: print `tinykv: usage: python3 -m tinykv <logfile>` to standard error, nothing to standard output, exit status 2.
