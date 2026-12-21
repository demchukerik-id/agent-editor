import re, sys

def split(total_cents, weights):
    weights = list(weights)
    if not weights or any(w < 0 for w in weights) or sum(weights) == 0:
        raise ValueError("bad weights")
    sign = -1 if total_cents < 0 else 1
    total, s = abs(total_cents), sum(weights)
    shares = [total * w // s for w in weights]
    rem = [(total * w) % s for w in weights]
    left = total - sum(shares)
    for i in sorted(range(len(weights)), key=lambda i: (-rem[i], i))[:left]:
        shares[i] += 1
    return [sign * x for x in shares]

_MONEY = re.compile(r"(?P<neg>-)?\$?(?P<neg2>-)?(?P<int>\d{1,3}(?:,\d{3})+|\d*)(?:\.(?P<dec>\d{1,2}))?")

def parse_money(text):
    s = text.strip()
    paren = s.startswith("(") and s.endswith(")")
    if paren:
        s = s[1:-1].strip()
    m = _MONEY.fullmatch(s)
    if not m or not (m.group("int") or m.group("dec")):
        raise ValueError("bad money: %r" % text)
    if m.group("neg") and m.group("neg2"):
        raise ValueError("bad money")
    cents = int((m.group("int") or "0").replace(",", "")) * 100 + int((m.group("dec") or "0").ljust(2, "0"))
    return -cents if (m.group("neg") or m.group("neg2") or paren) else cents

def format_money(cents):
    sign = "-" if cents < 0 else ""
    c = abs(cents)
    return "%s%s.%02d" % (sign, format(c // 100, ","), c % 100)

USAGE = "usage: ledger.py split <amount> <weight>... | parse <text> | --help"

def main(argv):
    if argv and argv[0] in ("--help", "-h"):
        print(USAGE + "\n  split  share an amount between weights\n  parse  print an amount as cents")
        return 0
    try:
        if not argv:
            raise ValueError(USAGE)
        if argv[0] == "split" and len(argv) >= 3:
            out = [format_money(x) for x in split(parse_money(argv[1]), [int(w) for w in argv[2:]])]
        elif argv[0] == "parse" and len(argv) == 2:
            out = [str(parse_money(argv[1]))]
        else:
            raise ValueError("unknown or incomplete command; " + USAGE)
    except ValueError as e:
        print("ledger: %s" % e, file=sys.stderr)
        return 2
    print("\n".join(out))
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
