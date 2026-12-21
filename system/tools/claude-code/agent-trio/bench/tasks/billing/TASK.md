# billing

Build the Python package `billing/` in this folder (so `import billing` works from this folder, and `python3 -m billing` runs the command line). Python 3, standard library only. All money is integer cents.

## Files

Put the code in these modules (the checks import them by these names):

- `billing/money.py`: `fmt`, `pct`, `allocate`
- `billing/catalog.py`: `Catalog`, `CatalogError`
- `billing/invoice.py`: `build_invoice`, `render`, `InvoiceError`
- `billing/store.py`: `Store`, `StoreError`
- `billing/__main__.py`: the command line

`billing/__init__.py` must exist (it may be empty). `CatalogError`, `InvoiceError` and `StoreError` are subclasses of `ValueError`.

## money.py

- `fmt(cents)`: `"$1,234.50"`, `-7` gives `"-$0.07"`, `0` gives `"$0.00"`, `100000000` gives `"$1,000,000.00"`.
- `pct(cents, bp)`: `cents * bp / 10000` rounded to a whole cent, halves to the even cent (banker's rounding): `pct(5, 5000)` is 2, `pct(7, 5000)` is 4, `pct(1, 5000)` is 0. A negative amount rounds the same way as its absolute value and keeps its sign: `pct(-3, 5000)` is -2. `bp` is in basis points (1% is 100).
- `allocate(total, weights)`: split the non-negative integer `total` over the non-negative integer `weights`, proportionally, so the parts add up to exactly `total`. Each part starts as the floor of its exact share; the leftover cents go one each to the parts with the largest fractional remainder, equal remainders to the lower index first. `total` 0 gives all zeros whatever the weights. Otherwise weights that are empty or all zero raise `ValueError`. A weight of 0 always gets 0.

## catalog.py

`Catalog.load(path)` reads a JSON file:

```json
{"items": {"A1": {"name": "Widget", "price_cents": 1999, "category": "general"}},
 "categories": {"general": {"tax_bp": 825}, "food": {"tax_bp": 0}},
 "coupons": {"SAVE5": {"type": "fixed", "cents": 500},
             "HALF": {"type": "percent", "bp": 5000, "max_cents": 2000}}}
```

`"coupons"` may be missing, `"max_cents"` is optional. Loading raises `CatalogError` for: an unreadable file or invalid JSON, an item whose category is not in `"categories"`, a `price_cents` that is not a non-negative integer, a coupon whose `type` is not `fixed` or `percent`.
- `catalog.item(sku)` returns the item dict (`name`, `price_cents`, `category`); an unknown SKU raises `CatalogError`.
- `catalog.tax_bp(sku)` returns the basis points of the item's category.
- `catalog.coupon(code)` returns the coupon dict. Codes are matched case-insensitively (`"save5"` finds `"SAVE5"`); an unknown code raises `CatalogError`.

## invoice.py

`build_invoice(catalog, lines, coupon=None)`: `lines` is a list of `(sku, qty)` pairs.
1. Lines with the same SKU are merged into one line (quantities added) at the position of the first one. `qty` must be an `int` of at least 1 (a `bool` or a string is not valid), the list must not be empty and every SKU must exist, otherwise `InvoiceError`.
2. `gross = unit price * qty`. A line with `qty >= 10` gets a bulk discount of `pct(gross, 1000)`. `net1 = gross - bulk`.
3. A coupon applies to the sum of all `net1`. A `fixed` coupon discounts `min(cents, sum)`. A `percent` coupon discounts `pct(sum, bp)`, at most `max_cents` when that is given. The discount is shared over the lines with `allocate`, weighted by each line's `net1`. `net = net1 - its share`. An unknown coupon code raises `CatalogError`.
4. `tax = pct(net, tax_bp of the item's category)`, per line.
5. The result is a dict: `"lines"` (a list of dicts with `sku`, `name`, `qty`, `unit_cents`, `gross_cents`, `bulk_discount_cents`, `coupon_discount_cents`, `net_cents`, `tax_cents`), `"coupon"` (the code in upper case, or `None`), `"subtotal_cents"` (sum of gross), `"bulk_discount_cents"`, `"coupon_discount_cents"`, `"tax_cents"`, `"total_cents"` (sum of net plus sum of tax).

`render(invoice, number=None, date=None)` returns text (lines joined with `"\n"`, no trailing newline), with tab-separated columns:
- `Invoice <number>` and `Date <date>` as the first lines, each only when given.
- One row per line: `sku`, `name`, `qty`, `fmt(net_cents)`.
- `Subtotal`, then `Bulk discount` (shown as `-$x.xx`, only when above 0), then `Coupon <CODE>` (`-$x.xx`, only when above 0), then `Tax`, then `Total`; each is the label, a tab and the amount.

Example for one Widget at $19.99 and two Gadgets at $5.00 with coupon `SAVE5` (an 8.25% tax on both):
```
A1	Widget	1	$16.66
B2	Gadget	2	$8.33
Subtotal	$29.99
Coupon SAVE5	-$5.00
Tax	$2.06
Total	$27.05
```

## store.py

`Store(directory)` keeps issued invoices as files in `directory` (created when missing).
- `issue(invoice, date)`: `date` is `"YYYY-MM-DD"` (a real calendar date, otherwise `ValueError`). The number is `INV-<year>-<n>` with `n` counting from 1 per year, 4 digits (`INV-2024-0001`). Numbers are never reused, even when an invoice file is deleted later: keep the counters in `counter.json` in the directory. The invoice is written to `<number>.json` and contains the invoice dict plus `"number"` and `"date"`. Returns the number.
- `load(number)` returns that dict; an unknown number raises `StoreError`.
- `list()` returns all numbers in sorted order (the files named `INV-*.json`).
- `year_total(year)` returns the sum of `total_cents` of the invoices issued in that year (an int year or string).
A new `Store` on the same directory carries on where the old one stopped.

## Command line

`python3 -m billing <command> ...`
- `price <catalog.json> [--coupon CODE] sku:qty ...`: print `render(...)` without number or date.
- `issue --dir D --catalog C --date YYYY-MM-DD [--coupon CODE] sku:qty ...`: build, store and print the invoice number.
- `show --dir D NUMBER`: print the stored invoice rendered with its number and date.
- `list --dir D`: print the numbers, one per line.
- `total --dir D --year YYYY`: print `fmt` of the year total.
- `--help` or `-h`: a usage text that names all five commands, exit 0.
- Any error (bad arguments, a `sku:qty` that is not like `A1:3`, a missing file, any `ValueError` from the library): one line to standard error starting with `billing:`, nothing to standard output, exit status 2.
