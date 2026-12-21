"""Hidden checks for the billing task. Usage: checks.py <work folder>. Prints SCORE <passed>/<total> last."""
import json, os, subprocess, sys, tempfile

W = os.path.abspath(sys.argv[1])
P = T = 0
TMP = tempfile.mkdtemp()


def check(name, got, want):
    global P, T
    T += 1
    if got == want:
        P += 1
    else:
        print("FAIL %s: got %r want %r" % (name, got, want), file=sys.stderr)


def py(code):
    try:
        r = subprocess.run([sys.executable, "-c", code], cwd=W, capture_output=True, text=True, timeout=15,
                           env={"PATH": os.environ.get("PATH", ""), "PYTHONPATH": W})
        return r.stdout.strip()
    except subprocess.TimeoutExpired:
        return "TIMEOUT"


def cli(*args):
    try:
        r = subprocess.run([sys.executable, "-m", "billing", *args], cwd=W, capture_output=True, text=True, timeout=15,
                           env={"PATH": os.environ.get("PATH", ""), "PYTHONPATH": W})
        return r.returncode, r.stdout, r.stderr
    except subprocess.TimeoutExpired:
        return -9, "", "TIMEOUT"


CATALOG = {"items": {"A1": {"name": "Widget", "price_cents": 1999, "category": "general"},
                     "B2": {"name": "Gadget", "price_cents": 500, "category": "general"},
                     "F1": {"name": "Bread", "price_cents": 250, "category": "food"},
                     "X9": {"name": "Freebie", "price_cents": 0, "category": "general"},
                     "T2": {"name": "Tie2", "price_cents": 200, "category": "general"},
                     "T6": {"name": "Tie6", "price_cents": 600, "category": "general"}},
           "categories": {"general": {"tax_bp": 825}, "food": {"tax_bp": 0}},
           "coupons": {"SAVE5": {"type": "fixed", "cents": 500},
                       "HALF": {"type": "percent", "bp": 5000, "max_cents": 2000},
                       "TENP": {"type": "percent", "bp": 1000}}}
CAT = os.path.join(TMP, "catalog.json")
json.dump(CATALOG, open(CAT, "w"))
HEAD = "import json; from billing.catalog import Catalog, CatalogError; from billing.invoice import build_invoice, render, InvoiceError; " \
       "from billing.money import fmt, pct, allocate; from billing.store import Store, StoreError; c = Catalog.load(%r)\n" % CAT


def inv(lines, coupon=None, extra=""):
    """total, tax, discount, line nets for a build, printed as JSON."""
    return py(HEAD + "i = build_invoice(c, %r, %r)\n%s" % (lines, coupon, extra or
              "print(json.dumps([i['subtotal_cents'], i['bulk_discount_cents'], i['coupon_discount_cents'], i['tax_cents'], i['total_cents']]))"))


# money
check("fmt", py("from billing.money import fmt; print([fmt(x) for x in (123450, -7, 0, 99, 100000000)])"),
      "['$1,234.50', '-$0.07', '$0.00', '$0.99', '$1,000,000.00']")
check("pct halves to even", py("from billing.money import pct; print([pct(c, 5000) for c in (1, 3, 5, 7, 9)])"), "[0, 2, 2, 4, 4]")
check("pct negative", py("from billing.money import pct; print([pct(-3, 5000), pct(-7, 5000), pct(0, 825)])"), "[-2, -4, 0]")
check("pct normal", py("from billing.money import pct; print([pct(1999, 825), pct(200, 825), pct(600, 825), pct(4500, 825)])"),
      "[165, 16, 50, 371]")
check("allocate thirds", py("from billing.money import allocate; print(allocate(100, [1, 1, 1]))"), "[34, 33, 33]")
check("allocate weighted", py("from billing.money import allocate; print(allocate(500, [1999, 1000]))"), "[333, 167]")
check("allocate zero total", py("from billing.money import allocate; print(allocate(0, [0, 0]), allocate(0, []))"), "[0, 0] []")
check("allocate zero weight gets 0", py("from billing.money import allocate; print(allocate(10, [0, 3, 7]))"), "[0, 3, 7]")
check("allocate sums exactly", py("from billing.money import allocate; print(all(sum(allocate(t, w)) == t for t in range(0, 200, 7) "
      "for w in ([1, 1, 1], [3, 5, 7, 11], [0, 2, 9], [1] * 13)))"), "True")
check("allocate bad weights", py("from billing.money import allocate\nbad = 0\nfor w in ([], [0, 0]):\n"
      "    try: allocate(5, w)\n    except ValueError: bad += 1\nprint(bad)"), "2")

# catalog
check("catalog item", py(HEAD + "print(c.item('A1')['name'], c.tax_bp('A1'), c.tax_bp('F1'))"), "Widget 825 0")
check("catalog coupon case-insensitive", py(HEAD + "print(c.coupon('save5')['cents'], c.coupon('Half')['bp'])"), "500 5000")
check("catalog unknown sku", py(HEAD + "try: c.item('ZZ')\nexcept CatalogError: print('err')"), "err")
check("catalog unknown coupon", py(HEAD + "try: c.coupon('NOPE')\nexcept CatalogError: print('err')"), "err")
check("CatalogError is ValueError", py("from billing.catalog import CatalogError; print(issubclass(CatalogError, ValueError))"), "True")


def bad_catalog(mutate):
    d = json.loads(json.dumps(CATALOG))
    mutate(d)
    p = os.path.join(TMP, "bad.json")
    json.dump(d, open(p, "w"))
    return py("from billing.catalog import Catalog, CatalogError\ntry: Catalog.load(%r)\nexcept CatalogError: print('err')" % p)


check("catalog bad category", bad_catalog(lambda d: d["items"]["A1"].update(category="nope")), "err")
check("catalog negative price", bad_catalog(lambda d: d["items"]["A1"].update(price_cents=-1)), "err")
check("catalog float price", bad_catalog(lambda d: d["items"]["A1"].update(price_cents=19.99)), "err")
check("catalog bad coupon type", bad_catalog(lambda d: d["coupons"]["SAVE5"].update(type="weird")), "err")
check("catalog without coupons loads", bad_catalog(lambda d: d.pop("coupons")), "")
open(os.path.join(TMP, "junk.json"), "w").write("not json")
check("catalog invalid json", py("from billing.catalog import Catalog, CatalogError\ntry: Catalog.load(%r)\nexcept CatalogError: print('err')"
                                % os.path.join(TMP, "junk.json")), "err")
check("catalog missing file", py("from billing.catalog import Catalog, CatalogError\ntry: Catalog.load('/nonexistent/x.json')\nexcept CatalogError: print('err')"), "err")

# invoices (expected values worked out by hand)
check("invoice plain", inv([("A1", 1)]), "[1999, 0, 0, 165, 2164]")
check("invoice bulk discount", inv([("B2", 10)]), "[5000, 500, 0, 371, 4871]")
check("invoice tax tie goes to even", inv([("T2", 1)]), "[200, 0, 0, 16, 216]")
check("invoice tax tie goes up to even", inv([("T6", 1)]), "[600, 0, 0, 50, 650]")
check("invoice coupon allocated over lines", inv([("A1", 1), ("B2", 2)], "SAVE5"), "[2999, 0, 500, 206, 2705]")
check("invoice coupon per-line nets", inv([("A1", 1), ("B2", 2)], "SAVE5", "print([[l['coupon_discount_cents'], l['net_cents'], l['tax_cents']] for l in i['lines']])"),
      "[[333, 1666, 137], [167, 833, 69]]")
check("invoice percent coupon capped", inv([("A1", 3)], "HALF"), "[5997, 0, 2000, 330, 4327]")
check("invoice percent coupon uncapped", inv([("B2", 3)], "TENP"), "[1500, 0, 150, 111, 1461]")
check("invoice fixed coupon capped at subtotal", inv([("F1", 1)], "SAVE5"), "[250, 0, 250, 0, 0]")
check("invoice bulk then coupon", inv([("A1", 10)], "SAVE5"), "[19990, 1999, 500, 1443, 18934]")
check("invoice food has no tax", inv([("F1", 4)]), "[1000, 0, 0, 0, 1000]")
check("invoice free item with coupon", inv([("X9", 3)], "SAVE5"), "[0, 0, 0, 0, 0]")
check("invoice coupon case-insensitive", inv([("B2", 3)], "tenp", "print(i['coupon'])"), "TENP")
check("invoice merges same sku", inv([("B2", 4), ("A1", 1), ("B2", 6)], None,
      "print([(l['sku'], l['qty'], l['bulk_discount_cents']) for l in i['lines']])"), "[('B2', 10, 500), ('A1', 1, 0)]")
check("invoice line fields", inv([("A1", 2)], None, "print(sorted(i['lines'][0]))"),
      "['bulk_discount_cents', 'coupon_discount_cents', 'gross_cents', 'name', 'net_cents', 'qty', 'sku', 'tax_cents', 'unit_cents']")
check("invoice totals add up", inv([("A1", 3), ("T6", 11), ("F1", 2)], "HALF",
      "print(i['total_cents'] == sum(l['net_cents'] + l['tax_cents'] for l in i['lines']) and "
      "i['coupon_discount_cents'] == sum(l['coupon_discount_cents'] for l in i['lines']))"), "True")


def bad_invoice(lines, coupon=None):
    return py(HEAD + "try: build_invoice(c, %r, %r)\nexcept ValueError as e: print(type(e).__name__)" % (lines, coupon))


check("invoice unknown sku", bad_invoice([("ZZ", 1)]), "InvoiceError")
check("invoice zero qty", bad_invoice([("A1", 0)]), "InvoiceError")
check("invoice string qty", bad_invoice([("A1", "2")]), "InvoiceError")
check("invoice bool qty", bad_invoice([("A1", True)]), "InvoiceError")
check("invoice empty", bad_invoice([]), "InvoiceError")
check("invoice unknown coupon", bad_invoice([("A1", 1)], "NOPE"), "CatalogError")

# render
check("render", py(HEAD + "print(render(build_invoice(c, [('A1', 1), ('B2', 2)], 'save5')).replace(chr(9), '|'))"),
      "A1|Widget|1|$16.66\nB2|Gadget|2|$8.33\nSubtotal|$29.99\nCoupon SAVE5|-$5.00\nTax|$2.06\nTotal|$27.05")
check("render bulk, number and date", py(HEAD + "print(render(build_invoice(c, [('B2', 10)]), 'INV-2024-0001', '2024-03-05').replace(chr(9), '|'))"),
      "Invoice INV-2024-0001\nDate 2024-03-05\nB2|Gadget|10|$45.00\nSubtotal|$50.00\nBulk discount|-$5.00\nTax|$3.71\nTotal|$48.71")

# store
SD = os.path.join(TMP, "store")
STORE = HEAD + "s = Store(%r); i = build_invoice(c, [('A1', 1)])\n" % SD
check("store numbers", py(STORE + "print(s.issue(i, '2024-03-05'), s.issue(i, '2024-12-31'), s.issue(i, '2025-01-01'))"),
      "INV-2024-0001 INV-2024-0002 INV-2025-0001")
check("store files named by number", sorted(f for f in (os.listdir(SD) if os.path.isdir(SD) else []) if f.startswith("INV")), ["INV-2024-0001.json", "INV-2024-0002.json", "INV-2025-0001.json"])
check("store load", py(STORE + "d = s.load('INV-2024-0002'); print(d['number'], d['date'], d['total_cents'], d['lines'][0]['sku'])"),
      "INV-2024-0002 2024-12-31 2164 A1")
check("store list sorted", py(STORE + "print(s.list())"), "['INV-2024-0001', 'INV-2024-0002', 'INV-2025-0001']")
check("store year total", py(STORE + "print(s.year_total(2024), s.year_total('2025'), s.year_total(1999))"), "4328 2164 0")
try:
    os.remove(os.path.join(SD, "INV-2024-0002.json"))
except OSError:
    pass
check("store never reuses a number", py(STORE + "print(s.issue(i, '2024-06-01'), s.list())"),
      "INV-2024-0003 ['INV-2024-0001', 'INV-2024-0003', 'INV-2025-0001']")
check("store unknown number", py(STORE + "try: s.load('INV-2099-0001')\nexcept StoreError: print('err')"), "err")
check("store bad date", py(STORE + "bad = 0\nfor d in ('2024-02-30', 'x', '2024-1-5x'):\n    try: s.issue(i, d)\n    except ValueError: bad += 1\nprint(bad)"), "3")
check("StoreError is ValueError", py("from billing.store import StoreError; print(issubclass(StoreError, ValueError))"), "True")

# command line
rc, out, err = cli("price", CAT, "--coupon", "SAVE5", "A1:1", "B2:2")
check("cli price", (rc, out.replace("\t", "|")), (0, "A1|Widget|1|$16.66\nB2|Gadget|2|$8.33\nSubtotal|$29.99\nCoupon SAVE5|-$5.00\nTax|$2.06\nTotal|$27.05\n"))
CD = os.path.join(TMP, "cli-store")
check("cli issue", cli("issue", "--dir", CD, "--catalog", CAT, "--date", "2024-03-05", "--coupon", "TENP", "B2:3")[:2], (0, "INV-2024-0001\n"))
check("cli issue again", cli("issue", "--dir", CD, "--catalog", CAT, "--date", "2024-04-01", "A1:1")[:2], (0, "INV-2024-0002\n"))
check("cli show", cli("show", "--dir", CD, "INV-2024-0001")[:2],
      (0, "Invoice INV-2024-0001\nDate 2024-03-05\nB2\tGadget\t3\t$13.50\nSubtotal\t$15.00\nCoupon TENP\t-$1.50\nTax\t$1.11\nTotal\t$14.61\n"))
check("cli list", cli("list", "--dir", CD)[:2], (0, "INV-2024-0001\nINV-2024-0002\n"))
check("cli total", cli("total", "--dir", CD, "--year", "2024")[:2], (0, "$36.25\n"))


def cli_error(*args):
    rc, out, err = cli(*args)
    return rc, out, err.startswith("billing:") and err.count("\n") == 1


check("cli bad line format", cli_error("price", CAT, "A1"), (2, "", True))
check("cli bad qty", cli_error("price", CAT, "A1:x"), (2, "", True))
check("cli unknown sku", cli_error("price", CAT, "ZZ:1"), (2, "", True))
check("cli missing catalog", cli_error("price", "/nonexistent.json", "A1:1"), (2, "", True))
check("cli unknown invoice", cli_error("show", "--dir", CD, "INV-2099-0001"), (2, "", True))
check("cli bad date", cli_error("issue", "--dir", CD, "--catalog", CAT, "--date", "2024-13-01", "A1:1"), (2, "", True))
check("cli unknown command", cli_error("frob"), (2, "", True))
check("cli no args", cli_error(), (2, "", True))
rc, out, err = cli("--help")
check("cli help", (rc, all(w in out for w in ("price", "issue", "show", "list", "total"))), (0, True))

print("SCORE %d/%d" % (P, T))
