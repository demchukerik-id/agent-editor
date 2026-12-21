import re
from .store import StoreError

def tokens(line):
    out, i, n = [], 0, len(line)
    while i < n:
        if line[i].isspace():
            i += 1
        elif line[i] == '"':
            i += 1
            buf = []
            while True:
                if i >= n:
                    raise ValueError("unbalanced quotes")
                c = line[i]
                if c == "\\" and i + 1 < n:
                    buf.append({"n": "\n", "t": "\t"}.get(line[i + 1], line[i + 1]))
                    i += 2
                elif c == '"':
                    i += 1
                    break
                else:
                    buf.append(c)
                    i += 1
            out.append("".join(buf))
        else:
            j = i
            while j < n and not line[j].isspace():
                j += 1
            out.append(line[i:j])
            i = j
    return out

def isint(s):
    return re.fullmatch(r"-?\d+", s) is not None

def execute(db, line):
    try:
        t = tokens(line)
    except ValueError as e:
        return "ERR %s" % e
    if not t:
        return ""
    name, a = t[0].upper(), t[1:]
    bad = "ERR wrong number of arguments for '%s'" % name
    try:
        if name == "SET":
            if len(a) == 2:
                db.set(a[0], a[1])
            elif len(a) == 4 and a[2].upper() == "EX":
                if not isint(a[3]) or int(a[3]) <= 0:
                    return "ERR invalid expire time"
                db.set(a[0], a[1], int(a[3]))
            else:
                return bad
            return "OK"
        if name == "GET":
            if len(a) != 1:
                return bad
            v = db.get(a[0])
            return "(nil)" if v is None else v
        if name == "DEL":
            if not a:
                return bad
            return "(integer) %d" % sum(1 for k in a if db.delete(k))
        if name == "EXISTS":
            return bad if len(a) != 1 else "(integer) %d" % (1 if db.store.exists(a[0]) else 0)
        if name == "INCR":
            if len(a) not in (1, 2):
                return bad
            if len(a) == 2 and not isint(a[1]):
                return "ERR value is not an integer"
            return "(integer) %d" % db.incr(a[0], int(a[1]) if len(a) == 2 else 1)
        if name == "KEYS":
            if len(a) > 1:
                return bad
            ks = db.store.keys(a[0] if a else "*")
            return "\n".join(ks) if ks else "(empty)"
        if name == "TTL":
            if len(a) != 1:
                return bad
            v = db.store.ttl(a[0])
            return "(integer) %d" % (-2 if v is None else v)
        if name == "EXPIRE":
            if len(a) != 2:
                return bad
            if not isint(a[1]):
                return "ERR value is not an integer"
            return "(integer) %d" % (1 if db.expire(a[0], int(a[1])) else 0)
        if name in ("BEGIN", "COMMIT", "ROLLBACK"):
            if a:
                return bad
            getattr(db, name.lower())()
            return "OK"
    except StoreError as e:
        return "ERR %s" % e
    return "ERR unknown command '%s'" % t[0]
