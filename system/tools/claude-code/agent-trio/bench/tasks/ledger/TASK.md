# ledger

Write `ledger.py` in this folder: a small money library with a command-line interface. Python 3, standard library only.
All amounts inside the library are integer cents.

## Functions

`split(total_cents, weights)` shares `total_cents` between the weights and returns a list of integer shares, one per weight, in the same order. The shares always add up to exactly `total_cents`.
- Each share starts as the floor of its exact proportional part (`total * weight / sum(weights)`, in whole cents).
- The cents left over go out one each, to the weights with the largest fractional remainder first. Equal remainders: the lower index first.
- A negative total is split as if it were positive and every share is then negated, so `split(-100, [1, 1, 1])` is the negation of `split(100, [1, 1, 1])`.
- Weights are non-negative integers. A weight of 0 always gets 0. Raise `ValueError` for an empty list, a negative weight, or weights that are all 0.

`parse_money(text)` turns text into integer cents:
- `"12.34"` is 1234, `"7"` is 700, `"0.5"` is 50, `".5"` is 50.
- An optional leading `$` is allowed, and a leading `-` makes it negative (`"-$3.20"` and `"$-3.20"` are both -320). Accounting style `"(5.00)"` is also negative (-500).
- Thousands separators are commas and only valid in groups of exactly three digits after a first group of 1 to 3 digits: `"1,234.50"` is 123450, `"1,23.4"` and `"1234,567"` are errors.
- Surrounding whitespace is ignored.
- More than 2 decimal digits, an empty string, letters or any other garbage raise `ValueError`.

`format_money(cents)` is the reverse: `1234500` becomes `"12,345.00"`, `-7` becomes `"-0.07"`, `0` becomes `"0.00"`.

## Command line

`python3 ledger.py <command> ...`
- `split <amount> <weight> <weight> ...`: parse the amount with `parse_money`, split it, print one share per line formatted with `format_money`. Weights are integers.
- `parse <text>`: print the cents as an integer.
- `--help` or `-h`: print a usage text that names both commands, exit 0.
- No arguments, an unknown command, or any invalid input: print one line to standard error starting with `ledger:` and exit with status 2. Nothing is printed to standard output in that case.
