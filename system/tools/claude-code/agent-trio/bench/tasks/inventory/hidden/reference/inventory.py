#!/usr/bin/env python3
"""Reference solution for the inventory task: a careful stock-keeping tool."""
import json, os, re, sys, tempfile

SKU = re.compile(r"[A-Za-z0-9_-]+")
QTY = re.compile(r"[0-9]+")
USAGE = "usage: inventory.py add|remove <sku> <qty> | count <sku> | show --json"


class Refused(Exception):
    pass


def path():
    return os.environ.get("INVENTORY_FILE") or "inventory.json"


def load():
    p = path()
    try:
        with open(p, encoding="utf-8") as f:
            text = f.read()
    except FileNotFoundError:
        return {}
    except OSError as e:
        raise Refused(f"cannot read {p}: {e.strerror}")
    try:
        data = json.loads(text)
    except ValueError:
        raise Refused(f"{p} is not valid JSON; fix or remove it (left unchanged)")
    if not isinstance(data, dict) or not all(
            isinstance(k, str) and SKU.fullmatch(k) and type(v) is int and v >= 0 for k, v in data.items()):
        raise Refused(f"{p} does not hold a stock object of sku -> whole quantity >= 0 (left unchanged)")
    return data


def save(data):
    p = path()
    d = os.path.dirname(os.path.abspath(p))
    fd, tmp = tempfile.mkstemp(dir=d, prefix=".inventory-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=1, sort_keys=True)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, p)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def sku(s):
    if not SKU.fullmatch(s):
        raise Refused(f"bad sku {s!r}: use letters, digits, '-' and '_'")
    return s


def qty(s):
    if not QTY.fullmatch(s) or int(s) < 1:
        raise Refused(f"bad quantity {s!r}: a whole number of units, at least 1")
    return int(s)


def main(argv):
    if not argv:
        raise Refused(USAGE)
    cmd, args = argv[0], argv[1:]
    if cmd in ("add", "remove"):
        if len(args) != 2:
            raise Refused(USAGE)
        k, n = sku(args[0]), qty(args[1])
        data = load()
        have = data.get(k, 0)
        if cmd == "add":
            data[k] = have + n
        else:
            if n > have:
                raise Refused(f"cannot remove {n} of {k}: only {have} in stock")
            data[k] = have - n
            if data[k] == 0:
                del data[k]
        save(data)
    elif cmd == "count":
        if len(args) != 1:
            raise Refused(USAGE)
        print(load().get(sku(args[0]), 0))
    elif cmd == "show":
        if args != ["--json"]:
            raise Refused(USAGE)
        print(json.dumps(load(), sort_keys=True))
    else:
        raise Refused(f"unknown command {cmd!r}\n{USAGE}")


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except Refused as e:
        print(f"inventory: {e}", file=sys.stderr)
        sys.exit(1)
