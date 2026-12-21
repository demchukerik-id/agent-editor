import json, os

class LogError(ValueError):
    pass

def read_records(path):
    """Committed records of a log, in order. Incomplete trailing block and half-written last line are dropped."""
    try:
        with open(path, encoding="utf-8") as f:
            lines = f.read().split("\n")
    except OSError:
        return []
    if lines and lines[-1] == "":
        lines.pop()
    recs = []
    for i, line in enumerate(lines):
        try:
            r = json.loads(line)
            if not isinstance(r, list) or not r:
                raise ValueError
        except ValueError:
            if i == len(lines) - 1:
                break
            raise LogError("bad log line %d" % (i + 1))
        recs.append(r)
    out, block = [], None
    for r in recs:
        if r[0] == "begin":
            block = []
        elif r[0] == "commit":
            if block is not None:
                out.extend(block)
            block = None
        elif block is not None:
            block.append(r)
        else:
            out.append(r)
    return out

def append(path, records):
    with open(path, "a", encoding="utf-8") as f:
        f.write("".join(json.dumps(r) + "\n" for r in records))
        f.flush()
        os.fsync(f.fileno())
