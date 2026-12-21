import sys
from .catalog import Catalog
from .invoice import build_invoice, render
from .money import fmt
from .store import Store

USAGE = "usage: billing price|issue|show|list|total ... (see --help)"

def lines_of(args):
    out = []
    for a in args:
        sku, sep, q = a.partition(":")
        if not sep or not sku:
            raise ValueError("bad line %r, want sku:qty" % a)
        out.append((sku, int(q)))
    return out

def opts(args, names):
    o, rest, i = {}, [], 0
    while i < len(args):
        if args[i] in names:
            if i + 1 >= len(args):
                raise ValueError("%s needs a value" % args[i])
            o[args[i]] = args[i + 1]
            i += 2
        else:
            rest.append(args[i])
            i += 1
    return o, rest

def run(argv):
    if argv and argv[0] in ("--help", "-h"):
        print(USAGE + "\n  price  issue  show  list  total")
        return
    if not argv:
        raise ValueError(USAGE)
    cmd, args = argv[0], argv[1:]
    if cmd == "price":
        o, rest = opts(args, ("--coupon",))
        if not rest:
            raise ValueError("price needs a catalog")
        cat = Catalog.load(rest[0])
        print(render(build_invoice(cat, lines_of(rest[1:]), o.get("--coupon"))))
    elif cmd == "issue":
        o, rest = opts(args, ("--dir", "--catalog", "--date", "--coupon"))
        if not all(k in o for k in ("--dir", "--catalog", "--date")):
            raise ValueError("issue needs --dir, --catalog and --date")
        inv = build_invoice(Catalog.load(o["--catalog"]), lines_of(rest), o.get("--coupon"))
        print(Store(o["--dir"]).issue(inv, o["--date"]))
    elif cmd == "show":
        o, rest = opts(args, ("--dir",))
        if "--dir" not in o or len(rest) != 1:
            raise ValueError("show needs --dir and a number")
        d = Store(o["--dir"]).load(rest[0])
        print(render(d, d["number"], d["date"]))
    elif cmd == "list":
        o, rest = opts(args, ("--dir",))
        if "--dir" not in o or rest:
            raise ValueError("list needs --dir")
        for n in Store(o["--dir"]).list():
            print(n)
    elif cmd == "total":
        o, rest = opts(args, ("--dir", "--year"))
        if "--dir" not in o or "--year" not in o or rest:
            raise ValueError("total needs --dir and --year")
        print(fmt(Store(o["--dir"]).year_total(o["--year"])))
    else:
        raise ValueError("unknown command %r" % cmd)

try:
    run(sys.argv[1:])
except ValueError as e:
    print("billing: %s" % e, file=sys.stderr)
    sys.exit(2)
