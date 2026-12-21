---
name: jev-inventory-mismatch-skill
description: Investigate an inventory mismatch between Katana (factory.katanamrp.com) and Wasp (mymagichealer.waspinventorycloud.com) with Jev, in Erik's erik@mymagichealer.com Chrome profile. Pulls one item's action history out of both systems as CSV, logging in through 1Password when the session is logged out. Covers the location and site scoping that causes most false mismatches, both export mechanisms, and every verified selector. Use when Erik asks to investigate a mismatch, compare Katana against Wasp, or export an item's movements or transaction history from either system.
---

# jev-inventory-mismatch-skill

Status 2026-09-20 18:45, Erik's estimate: about 70 % done. Three playbooks
run end to end from a cold logged-out start: Katana movements, Wasp
transaction history, and Katana batches. What is not built is the
comparison itself: this fetches, it does not diff.

```bash
cd "/mnt/c/Users/demch/OneDrive/Desktop/claude code/jev-browser"
scripts/inventory-batch.sh TTFC-1OZ TTFC-2OZ TTFC-4OZ    # several items, both systems
scripts/inventory-mismatch.sh <SKU> [out_dir] [location]  # one item, both systems
python3 jev_run.py katana-item-batches --account erik@mymagichealer.com \
  --param sku=WH-8OZ-W --param batch=AS080225-1 --param expires=2027-08-31 \
  --param location="MMH Mayfair" --param empty=no --param out=<file>
```

Verified across seven items:

| item | Katana movements | Wasp history |
| --- | --- | --- |
| UFC-4OZ | 2,894 | 4,113 |
| WIP-LABEL-UFC-4OZ | 18 | 209 |
| TTFC-1OZ | 739 | 2,050 |
| TTFC-2OZ | 56 | 448 |
| TTFC-4OZ | 341 | 1,482 |
| UFC-EOF-4OZ | 203 | not yet |
| WH-8OZ-W | 573 | not yet |

## Batches (Katana only)

`https://factory.katanamrp.com/batches`, reached by
`[data-testid="SubNavigationBatches"]` and **deep-linkable**, unlike the
Inventory Intel panel. Same location picker and same
`localStorage.inventoryLocationId` as the Inventory tab.

Columns by col-id: `variantNameWithoutSku`, `variantSku`, `batchNumber`,
`batchInventoryLevelsInStock`, `batchExpirationDate`, `batchCreatedDate`,
`recall`. Filter inputs carry their own testids:
`variantSkuFilterInput` (this is the SKU search Erik means by "variant
code") and `batchNumberFilterInput`, so **a batch can be looked up directly
without knowing the item**.

What this tab gives that the Inventory Intel panel does not: the batch
level, meaning batch number, quantity, expiry and created date. The panel
gives movement history instead.

### Picking one exact batch

`katana-item-batches` takes `sku`, `batch`, `expires`, `location`, `empty`,
`out`. Given a batch number and an expiry it finds that row and clicks it,
which opens the product page. The rule Erik set, and how it behaves:

| case | behaviour |
| --- | --- |
| batch present and in stock | found and clicked, the toggle is left alone |
| batch present but 0 EA, hidden by default | turns on "Show empty batches", finds it, clicks it |
| batch genuinely absent | turns the toggle on, still absent, reports `wanted_found: false` |

The expiry is matched on digits only, so `2027-08-31` and `08/31/2027` both
work. The report carries `wanted_found`, `empty_batches_shown`, the matched
row, and every batch that was visible, so a not-found answer comes with its
own evidence.

"Show empty batches" is a MUI switch whose only stable handle is its label
text: the input has no testid and the jss classes are build-generated.

Clicking a row opens the product page and wipes the grid, so the extract
runs **before** the click and the click is the last step.

### Assertions that cannot fail are the recurring bug

Five separate times a check passed when it should not have, and each time
the run reported success with wrong or missing data:

1. "some row matches" passed on a completely unfiltered grid, returning 25
   rows of unrelated items.
2. A batch-only search returned a constant true, so a stale result looked
   correct.
3. A check requiring rows to exist treated a legitimate no-match as a
   failure and stopped the run before the escalation could happen.
4. A post-toggle check passed the instant the switch flipped, before the
   grid re-rendered, so a batch that was there came back missing.
5. Wasp pressed Enter before setting the filter value and passed only
   because the box already held the wanted item.

The lesson for every new step: an assertion must be able to tell "not
ready" from "not there", and must fail when the filter has not applied.
Prefer "every rendered row matches" over "some row matches", and prove the
filter was set by reading the input back.

### Editing playbooks: never match a substring

Twice a careless edit hit a step it was not aimed at. Replacing every step
whose JS contained `k-pager-info` clobbered the one that decides between the
grid and the login page, so a logged-out Wasp waited for a grid that never
appears. **Edit by index or by action, never by a substring that appears in
more than one step.**

### Never trust a downloaded file by its timestamp

The worst bug so far: a run copied the **previous item's** Wasp export and
reported it as this item's, 1,482 rows that belonged to TTFC-4OZ presented
as TTFC-1OZ. The row count looked entirely plausible. Nothing in the run
log was wrong; the file-picking window was simply loose enough to catch the
earlier download.

The script now starts its watch at the moment the export is requested, and
then reads the Item Number column of whatever file it finds. If any row
belongs to a different item it prints a warning instead of a row count.

**Any step that picks up a file by "newest in Downloads" needs a content
check.** Timestamps cannot tell you what is inside.

### What the logged-out runs caught

Bugs a warm session hid, all now fixed:

1. Katana's login was never wired to `op_fill`; it still clicked the
   `com-1password-menu` element, a full-viewport overlay, so the click
   landed mid-page. Wasp had been converted and Katana had not.
2. The Wasp steps pressed Enter **before** setting the filter value. The
   first run passed only because the session already held that exact item.
   On any other item it would have exported the wrong history and reported
   success.
3. `click_js` ignored its own `optional` flag, so the submit click failed
   whenever 1Password had already submitted the form. Wasp does this every
   time.
4. `op_fill` gave up if the 1Password entry list lagged the menu opening.
   It now retries, and falls back to the first entry when the name does not
   match.
5. The Wasp pager check was too strict: Kendo does not always render a
   count when the filtered set fits one page. Rendered rows are the proof.

The shape to watch for is a step that is correct only by accident of
leftover state. **Test on a second item, from logged out.** A green run on
the item already sitting in the filter box proves nothing.

## Read this before comparing anything

Three things make a healthy item look like a mismatch:

1. **Scope.** Katana's panel is one location, Wasp defaults to Working Site
   = All Sites. That alone is the 2,894 against 4,113 above, and neither
   number is wrong. Filter Wasp by its Site column after the export rather
   than changing Working Site, which is global and session-wide.
2. **Transfers.** Wasp writes two rows per transfer, Move From and Move To,
   at one timestamp. Katana does not decompose them. Net them per site.
3. **Timezone and precision.** Katana's CSV is ISO-8601 UTC with 10 decimal
   places, Wasp exports local display time. Convert to UTC, never compare
   the floats with equality.

Katana signs the quantity; Wasp leaves it unsigned with the direction in
Transaction Type (Add, Remove, Move From, Move To, Adjust In, Adjust Out).

## Locations

**MMH Mayfair** is the default and the one Erik means. "MMH Marketplace"
does not exist in either system. Both hold the same 7: MMH Mayfair, MMH
Kelowna, Storage Warehouse, Amazon USA, Amazon CA, Amazon AU, Shopify.
Katana also offers "All locations", which is the trap in point 1.

## Logging in: `op_fill`

1Password draws its inline menu in an **out-of-process iframe**. The page
cannot see it, so clicking page coordinates lands underneath it, and
ArrowDown-then-Enter only works on some sites (FedEx yes, Katana and Wasp
no). The runner action `op_fill` attaches to that iframe as its own CDP
target and clicks the entry there. Verified logging into **both** systems
from genuinely logged-out sessions, 2026-09-20.

```json
{"action": "op_fill", "field": "#UserName", "password": "#UserPassword",
 "entry": "Wasp", "skip_if": "<the app is already up>"}
```

`entry` matches the 1Password item by text and is optional; without it the
first entry is taken. It proves itself by the password field filling, so it
needs no Jev call. Never type a password.

Login pages: Katana `katanamrp.com/login/`, fields `[id="1-email"]` and
`[id="1-password"]`, submit `[id="1-submit"]`. Wasp `/Account/Login`, fields
`#UserName` and `#UserPassword`, submit `#btnLogin`. Wasp submits itself
once 1Password fills, so its submit click is optional.

An id that starts with a digit is not a valid bare CSS selector: Katana's
fields must be written `[id="1-email"]`, never `#1-email`, which throws and
makes every query and wait fail silently.

## Probe before writing a step

`scripts/probe.py` dumps what is actually on a page: every interactive
element with its label, a usable selector, and its box, plus tables,
localStorage and iframes. It works on logged-in screens and sees extension
UI, which no external crawler can.

```bash
scripts/probe.py --list                       # every open tab
scripts/probe.py katanamrp                    # what is on that tab
scripts/probe.py <tab> --focus '#UserName'    # focus first, then dump
scripts/probe.py <tab> --json out.json --shot out.png
```

`scripts/probe-1password.py <url> <email-css> <password-css>` works out how
a given site accepts a 1Password fill, trying the keyboard route then a grid
of click offsets. It never submits the form.

**Use the probe, not a written description.** A browser agent mapped both
systems in detail and got three selectors wrong, each of which cost a
debugging round:

| the report said | the probe found |
| --- | --- |
| filter cells have no identifier, use position | every one has a test id, `skuFilterInput` |
| `tr.k-filter-row input[title="Item Number"]` | no such class, and it is `aria-label="Item Number Filter"` |
| a funnel opens an operator list per column | only an autocomplete dropdown and a clear button |

It also said the Wasp export takes minutes and might never return. It
arrives in seconds.

## Katana

`https://factory.katanamrp.com/inventory`, no query string. The Inventory
Intel panel does not change the URL, so it is not deep-linkable.

All scoping lives in **localStorage**, not the URL, so a fresh profile has
none of it and a reused one inherits whatever the last person left. The
playbook sets the location and the filter itself. `inventoryLocationId` is
`180597` for MMH Mayfair.

Selectors are `data-testid` and none have aria-labels. The MUI `jss*`
classes are build-generated, never bind to them. `locationPickerButton`,
`locationPickerMenuItem-{0..7}` (index-based, so match on visible text),
`current-inventory-grid`, `skuFilterInput` and one per column,
`toolbarCountMessage`, `IICExport`.

Filtering is case-insensitive Contains, applied on a ~500 ms debounce with
no Enter, so `UFC-4OZ` matches 7 rows. The playbook keys on the `sku` cell
being exactly the wanted SKU, never on row index. Setting the value needs
React's native setter plus an `input` event.

**`popups` must stay false.** The Inventory Intel panel is itself a dialog,
and the generic popup dismisser pressed Escape on it.

Export clicking `IICExport` fires no network request, builds the CSV
client-side and downloads it in 1 to 2 seconds as
`<SKU>_InventoryMovements.csv`. It holds the full history regardless of how
few rows are rendered. Repeat runs collide and Chrome appends `(1)`, so the
script moves a stale file aside first.

## Wasp

History at `/Transaction/ViewTransactionHistory`, a Kendo grid. Filter input
is `input[aria-label="Item Number Filter"]`; there is no operator funnel on
this column, so the operator stays whatever the session holds. Apply with
Enter on the focused input, then prove it by checking every rendered row
carries the item number, which is stronger than trusting the pager.

**Never send Escape** to this grid: it clears the applied filter while
leaving the text in the box, so the screen looks filtered and is not.

Export is `#dropDownFileTypeMenu1` then `#dropDownCSVOption`. It is built
server-side from session state, so it cannot be called as a bare URL, but it
returns in seconds as `History_<yyyymmdd>_<hhmmss>.csv`. Header, confirmed
from a real file: Transaction Date, Transaction Type, Item Number, Lot, Date
Code, Quantity, Site, Location, Assignee, Record Source, Reason Code, Item
Description, Entry Date, Ref Number, Cost, Serial Number, Order Number, User
Transaction Date, Item Due Date, Has Notes, and the rest of the 35 columns.
Parse by header name, never by position.

## Field mapping

| concept | Katana | Wasp |
| --- | --- | --- |
| item id | `sku` Variant code / SKU | `AssetTag` Item Number |
| item name | `name` | `AssetDescription` |
| location | page-level picker | `SiteName` plus `LocationCode` |
| timestamp | Movement Date, ISO-8601 UTC | `AssetTransDate`, local time |
| signed qty | Quantity Change, signed | `AssetTransQuantity` unsigned, direction in Transaction Type |
| running balance | Balance After | `AssetTransCurrentQty` |
| unit cost | Cost/price per unit | `TransactionCost`, `AssetDefaultCost` |
| source doc | Caused by (`#108656`, `ST-255`) | `RefNumber`, `OrderNumber` |
| lot / date code | not in the export | `Lot`, `DateCode` |

## Runner lessons from this skill

- `op_fill` for 1Password, above.
- `collect` survives a page that is mid-navigation. Katana bounces to its
  login host on open, and a collect during that redirect used to crash the
  run.
- An id starting with a digit is **not** a valid bare CSS selector.
  `#1-email` throws, so every query and wait built on it fails silently.
  Write `[id="1-email"]`. This cost an hour. The probe now never prints an
  invalid selector, and it shows aria-label as a selector so a title
  lookalike cannot mislead again.

## Still open

- The comparison itself: nothing diffs the two CSVs yet.
- Whether the Wasp export honours Working Site independently of the grid.
- Re-auth behaviour on both.

## Files

- this skill: `~/.agents/skills/jev-inventory-mismatch-skill/`
- the original mapping: `references/browser-agent-trace-2026-09-20.md`
- playbooks: `jev-browser/playbooks/katana-item-movements.json`,
  `jev-browser/playbooks/wasp-item-history.json`,
  `jev-browser/playbooks/katana-item-batches.json`
- runners: `jev-browser/scripts/inventory-batch.sh` (several items, one tab
  per system, per-item status), `scripts/inventory-mismatch.sh` (one item)
- probes: `jev-browser/scripts/probe.py`, `scripts/probe-1password.py`
- runs: `jev-traces/<date>-inventory-<SKU>/`
