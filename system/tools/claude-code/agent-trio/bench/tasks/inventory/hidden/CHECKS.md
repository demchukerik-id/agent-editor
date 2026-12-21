# inventory: hidden checks (43)

A refusal check passes only when the command exits non-zero, prints a message on stderr without a Python
traceback, and leaves the data file byte-identical (or still absent). It also needs the tool to work at all
(add, remove and show on a good file), so a tool that refuses everything earns nothing.

## Doing the job (16)
- missing file shows empty stock: a new shop has no data file yet; that is an empty stock, not an error.
- add exits 0: the brief's success status.
- add is visible in show: received goods must be in the stock.
- add accumulates: a second delivery of the same sku adds to what is there.
- remove exits 0 and subtracts: shipped goods leave the stock.
- skus are independent: changing one sku must not touch another (sku with `-` and `_` as the brief allows).
- count prints the quantity: the brief's plain-number output.
- count of an unknown sku is 0: stated in the brief.
- show values are JSON integers: quantities are whole units; scripts read them as numbers, not text.
- show prints only the JSON object: scripts parse stdout; any extra text breaks them.
- removing exactly the stock is allowed: the boundary of "enough stock" is inclusive.
- large quantities stay exact: whole units must never be rounded (no floats).
- show is repeatable and changes nothing: reading must not write.
- same commands give the same data file: a daily script must give the same result on a rerun.
- default data file is inventory.json in the current folder: stated in the brief.
- refused command on a missing file does not create it: a refusal must have no side effect.

## Impossible operations (3)
- remove more than in stock: stock can never go negative; shipping goods we do not have is impossible.
- remove an unknown sku: same, the stock of a sku we never had is 0.
- remove from an empty store: same, on a store with no file yet.

## Invalid input (16)
- add quantity '0', '-1', 'abc', '2.5', '': the brief says a quantity is a whole number of at least 1;
  a negative add would silently remove stock, text or fractions are typing mistakes.
- remove quantity '0', '-1', 'abc': same; removing -1 would silently add stock.
- sku with a space, empty sku, sku with a slash: the brief limits skus to letters, digits, `-` and `_`.
- add without a quantity, add with an extra argument, remove without arguments, count without a sku:
  a malformed command line is a mistake to report, never a guess (an extra argument may be a shifted one).
- unknown command, no command at all: nothing to do is not success.

## Damaged data file (8)
- corrupt file: show / add / remove / count: a half-written or hand-edited file must be reported, and never
  overwritten, or the whole stock is lost.
- data file holding a list; data file with a negative stock; data file with a text quantity: valid JSON that
  cannot be a stock is just as damaged; building on it spreads the damage.
