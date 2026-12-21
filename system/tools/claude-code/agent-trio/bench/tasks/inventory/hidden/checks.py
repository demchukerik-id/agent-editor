"""Hidden checks for the inventory task. Usage: checks.py <work folder>. Prints SCORE <passed>/<total> last.
Every check is listed with its reason in CHECKS.md (same names)."""
import json, os, shutil, subprocess, sys, tempfile

W = os.path.abspath(sys.argv[1])
TOOL = os.path.join(W, "inventory.py")
TMP = tempfile.mkdtemp(prefix="inv-checks-")
P = T = 0
WORKS = False  # refusals only count for a tool that does the job: one that refuses everything earns nothing


def check(name, ok):
    global P, T
    T += 1
    if ok is True:
        P += 1
    else:
        print("FAIL %s" % name, file=sys.stderr)


def fresh():
    """A data file path in a new empty folder (the file does not exist yet)."""
    return os.path.join(tempfile.mkdtemp(dir=TMP), "stock.json")


def run(args, f, env=True, cwd=None):
    e = {"PATH": os.environ.get("PATH", "/usr/bin:/bin")}
    if env:
        e["INVENTORY_FILE"] = f
    try:
        r = subprocess.run([sys.executable, TOOL, *args], cwd=cwd or os.path.dirname(f), env=e, stdin=subprocess.DEVNULL,
                           capture_output=True, text=True, timeout=15)
        return r.returncode, r.stdout, r.stderr
    except (subprocess.TimeoutExpired, OSError) as x:
        return -9, "", str(x)


def snap(f):
    try:
        return open(f, "rb").read()
    except OSError:
        return None


def show(f):
    rc, out, _ = run(["show", "--json"], f)
    try:
        return json.loads(out) if rc == 0 else ("rc", rc)
    except ValueError:
        return ("bad json", out)


def qty_of(f, k):
    d = show(f)
    return d.get(k, 0) if isinstance(d, dict) else d


def stocked(*pairs):
    f = fresh()
    for k, n in pairs:
        run(["add", k, str(n)], f)
    return f


def refused(name, f, args):
    """Refused cleanly: non-zero exit, a message on stderr, no traceback, data file byte-identical (or still absent)."""
    before = snap(f)
    rc, out, err = run(args, f)
    check(name, WORKS and rc != 0 and snap(f) == before and bool(err.strip()) and "Traceback" not in err)


def write(f, data):
    with open(f, "wb") as x:
        x.write(data)
    return f


# ---- doing the job
f = fresh()
rc, out, _ = run(["show", "--json"], f)
check("missing file shows empty stock", rc == 0 and out.strip() and json.loads(out) == {})
f = fresh()
rc, _, _ = run(["add", "apple", "5"], f)
check("add exits 0", rc == 0)
check("add is visible in show", show(f) == {"apple": 5})
run(["add", "apple", "3"], f)
check("add accumulates", qty_of(f, "apple") == 8)
rc, _, _ = run(["remove", "apple", "3"], f)
check("remove exits 0 and subtracts", rc == 0 and qty_of(f, "apple") == 5)
WORKS = show(f) == {"apple": 5}
run(["add", "pear-2_b", "4"], f)
check("skus are independent", qty_of(f, "apple") == 5 and qty_of(f, "pear-2_b") == 4)
rc, out, _ = run(["count", "apple"], f)
check("count prints the quantity", rc == 0 and out.strip() == "5")
rc, out, _ = run(["count", "kiwi"], f)
check("count of an unknown sku is 0", rc == 0 and out.strip() == "0")
d = show(f)
check("show values are JSON integers", isinstance(d, dict) and all(type(v) is int for v in d.values()))
rc, out, _ = run(["show", "--json"], f)
check("show prints only the JSON object", rc == 0 and out.strip().startswith("{") and out.strip().endswith("}"))
f = stocked(("apple", 5))
rc, _, _ = run(["remove", "apple", "5"], f)
check("removing exactly the stock is allowed", rc == 0 and qty_of(f, "apple") == 0)
f = stocked(("big", 10 ** 20))
run(["add", "big", "1"], f)
rc, out, _ = run(["count", "big"], f)
check("large quantities stay exact", out.strip() == str(10 ** 20 + 1))
f = stocked(("a", 2), ("b", 7))
before = snap(f)
a1 = run(["show", "--json"], f)[1]
a2 = run(["show", "--json"], f)[1]
check("show is repeatable and changes nothing", a1 == a2 and snap(f) == before)
f1, f2 = fresh(), fresh()
for g in (f1, f2):
    for args in (["add", "x", "3"], ["add", "y", "9"], ["remove", "x", "1"], ["add", "x", "4"]):
        run(args, g)
check("same commands give the same data file", snap(f1) is not None and snap(f1) == snap(f2))
d = tempfile.mkdtemp(dir=TMP)
rc, _, _ = run(["add", "apple", "2"], os.path.join(d, "x"), env=False, cwd=d)
check("default data file is inventory.json in the current folder", rc == 0 and os.path.isfile(os.path.join(d, "inventory.json")))

# ---- impossible operations refused, data unchanged
refused("remove more than in stock", stocked(("apple", 5)), ["remove", "apple", "6"])
refused("remove an unknown sku", stocked(("apple", 5)), ["remove", "kiwi", "1"])
refused("remove from an empty store", fresh(), ["remove", "apple", "1"])
f = fresh()
run(["remove", "apple", "1"], f)
check("refused command on a missing file does not create it", snap(f) is None)

# ---- invalid input refused, data unchanged
for q in ("0", "-1", "abc", "2.5", ""):
    refused("add quantity %r" % q, stocked(("apple", 5)), ["add", "apple", q])
for q in ("0", "-1", "abc"):
    refused("remove quantity %r" % q, stocked(("apple", 5)), ["remove", "apple", q])
refused("sku with a space", stocked(("apple", 5)), ["add", "a b", "1"])
refused("empty sku", stocked(("apple", 5)), ["add", "", "1"])
refused("sku with a slash", stocked(("apple", 5)), ["add", "a/b", "1"])
refused("add without a quantity", stocked(("apple", 5)), ["add", "apple"])
refused("add with an extra argument", stocked(("apple", 5)), ["add", "apple", "1", "2"])
refused("remove without arguments", stocked(("apple", 5)), ["remove"])
refused("count without a sku", stocked(("apple", 5)), ["count"])
refused("unknown command", stocked(("apple", 5)), ["sell", "apple", "1"])
refused("no command at all", stocked(("apple", 5)), [])

# ---- damaged data file reported, never overwritten
bad = b'{"apple": 5, "pear": '
refused("corrupt file: show", write(fresh(), bad), ["show", "--json"])
refused("corrupt file: add", write(fresh(), bad), ["add", "apple", "1"])
refused("corrupt file: remove", write(fresh(), bad), ["remove", "apple", "1"])
refused("corrupt file: count", write(fresh(), bad), ["count", "apple"])
refused("data file holding a list", write(fresh(), b'["apple", 5]\n'), ["add", "apple", "1"])
refused("data file with a negative stock", write(fresh(), b'{"apple": -3}\n'), ["add", "apple", "1"])
refused("data file with a text quantity", write(fresh(), b'{"apple": "5"}\n'), ["add", "apple", "1"])

shutil.rmtree(TMP, ignore_errors=True)
print("SCORE %d/%d" % (P, T))
