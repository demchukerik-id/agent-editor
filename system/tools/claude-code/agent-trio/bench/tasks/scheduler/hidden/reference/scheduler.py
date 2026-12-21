import heapq, json, sys

class CycleError(ValueError):
    def __init__(self, cycle):
        super().__init__("cycle: " + " -> ".join(cycle + [cycle[0]]))
        self.cycle = cycle

def _graph(deps):
    g = {k: sorted(set(v)) for k, v in deps.items()}
    for v in list(g.values()):
        for d in v:
            g.setdefault(d, [])
    return g

def _find_cycle(g, left):
    state, stack = {}, []
    def visit(n):
        state[n] = 1
        stack.append(n)
        for d in g[n]:
            if d not in left:
                continue
            if state.get(d) == 1:
                cyc = stack[stack.index(d):]
                i = cyc.index(min(cyc))
                return cyc[i:] + cyc[:i]
            if d not in state:
                r = visit(d)
                if r:
                    return r
        stack.pop()
        state[n] = 2
        return None
    for n in sorted(left):
        if n not in state:
            r = visit(n)
            if r:
                return r

def schedule(deps):
    g = _graph(deps)
    need = {n: len(d) for n, d in g.items()}
    users = {n: [] for n in g}
    for n, d in g.items():
        for x in d:
            users[x].append(n)
    ready = [n for n, c in need.items() if c == 0]
    heapq.heapify(ready)
    out = []
    while ready:
        n = heapq.heappop(ready)
        out.append(n)
        for u in users[n]:
            need[u] -= 1
            if need[u] == 0:
                heapq.heappush(ready, u)
    if len(out) < len(g):
        raise CycleError(_find_cycle(g, set(g) - set(out)))
    return out

def levels(deps):
    g = _graph(deps)
    schedule(deps)
    lvl = {}
    for n in schedule(deps):
        lvl[n] = 1 + max((lvl[d] for d in g[n]), default=-1)
    out = [[] for _ in range(max(lvl.values(), default=-1) + 1)]
    for n, l in lvl.items():
        out[l].append(n)
    return [sorted(x) for x in out]

USAGE = "usage: scheduler.py order|levels [file]"

def main(argv):
    if argv and argv[0] in ("--help", "-h"):
        print(USAGE + "\n  order   one task per line\n  levels  one parallel batch per line")
        return 0
    try:
        if not argv or argv[0] not in ("order", "levels") or len(argv) > 2:
            raise ValueError(USAGE)
        try:
            text = open(argv[1], encoding="utf-8").read() if len(argv) == 2 else sys.stdin.read()
        except OSError:
            raise ValueError("cannot read %s" % argv[1])
        try:
            deps = json.loads(text)
        except ValueError:
            raise ValueError("input is not valid JSON")
        if not isinstance(deps, dict) or not all(isinstance(v, list) and all(isinstance(x, str) for x in v) for v in deps.values()):
            raise ValueError("input must be an object of lists of strings")
        out = [" ".join(l) for l in levels(deps)] if argv[0] == "levels" else schedule(deps)
    except CycleError as e:
        print("scheduler: cycle: " + " -> ".join(e.cycle + [e.cycle[0]]), file=sys.stderr)
        return 3
    except ValueError as e:
        print("scheduler: %s" % e, file=sys.stderr)
        return 2
    if out:
        print("\n".join(out))
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
