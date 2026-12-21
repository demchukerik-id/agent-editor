# Katana and Wasp, mapped by the browser agent (2026-09-20)

Panel /br31 in the erik@mymagichealer.com profile walked both flows end to
end for SKU UFC-4OZ, read-only. This is the source for the Jev playbooks.
Everything below is the agent's report, kept verbatim in substance.

## Answers to the two open questions

**Katana location: MMH Mayfair is correct.** There is no "MMH Marketplace"
anywhere in either system; it was a verbal slip, do not code a lookup for
it. The selector (`data-testid="locationPickerButton"`) holds, in order:
All locations, MMH Mayfair, MMH Kelowna, Storage Warehouse, Amazon USA,
Amazon CA, Amazon AU, Shopify, plus a "Manage locations" navigation entry.
Confirmed by address: Wasp's site record for MMH Mayfair is 1200 Mayfair
Road, 108, Kelowna, British Columbia, V1X 7W7. The selected location lives
in `localStorage.inventoryLocationId = "180597"`, never in the URL. The
two systems' location and site lists are the same 7, so the mapping is 1:1
with no reconciliation table.

**Wasp Working Site: leave it on All Sites.** It is not equivalent to
Katana's per-location scope, and that difference is the main source of the
mismatch being investigated:

| scope | rows |
| --- | --- |
| Katana Inventory Intel, MMH Mayfair only | 2,895 movements |
| Wasp, All Sites, Item Number = UFC-4OZ | 4,113 transactions |
| Wasp, All Sites, no item filter | 4,811 |

The grid carries a `SiteName` column, so filter to Mayfair in the script
after export. That keeps cross-site transfers visible, which is where the
drift shows, and avoids touching a global setting. Setting Working Site to
MMH Mayfair would give a true like-for-like count, but it is a global,
session-wide, persistent setting that changes every screen for that user
and would have to be reverted.

**Wasp counts a transfer as two rows** (Move From and Move To) for one
event. Katana does not decompose the same way. Net those out before
calling anything a mismatch.

## Katana

URL `https://factory.katanamrp.com/inventory`, no query string ever. The
Inventory Intel panel does not change the URL, set a hash or push history,
so it is not deep-linkable and must be clicked into.

**All scoping lives in localStorage, not the URL.** A fresh profile starts
with none of it, a reused profile inherits whatever the last person left.

| key | meaning | observed |
| --- | --- | --- |
| `inventoryLocationId` | selected location | `180597` (MMH Mayfair) |
| `104925inventoryall_historicGridStateV2` | column filters | `{"filter":{"filterModel":{"sku":{"filterType":"text","type":"contains","filter":"UFC-4oz"}}}}` |
| `104925inventoryallGridStateV2` | sort and column widths | `{"version":"32.3.3","sort":{"sortModel":[{"colId":"name","sort":"asc"}]},...}` |

104925 is the tenant id, 32.3.3 the AG Grid version. A script can assert
these instead of scraping.

Controls, all addressed by `data-testid`, none have aria-labels, and the
MUI `jss*` class names are build-generated so never bind to them:

| what | testid |
| --- | --- |
| Stock nav | `MainNavigationWarehouse` |
| Inventory sub-nav | `SubNavigationInventory` |
| location button | `locationPickerButton` |
| location menu items | `locationPickerMenuItem-{0..7}` |
| view switcher | `viewSwitcherTrigger` |
| dirty dot on the view | `viewSwitcherDirtyDot` |
| row count readout | `toolbarCountMessage` |
| clear all filters | `clearIconButton` |
| sort pill | `sortBarPillLabel` |
| grid | `current-inventory-grid` |
| toolbar export | `exportIconButton` |
| panel Export | `IICExport` |
| panel Make | `makeOrderButton` |

`locationPickerMenuItem-N` is index based, so an 8th location reshuffles
it. Match on visible text.

Grid col-ids: `name`, `sku`, `category`, `defaultSupplier`,
`registeredBarcode`, `internalBarcode`, `supplierItemCode`,
`defaultStorageBin`, `mac` (Average cost), `valueInStock`, `inStock`,
`expected`.

**Filtering:** inputs are `input.ag-floating-filter-input[aria-label="filterInput"]`.
The floating-filter cells carry no col-id, so address them positionally
against the header order. No Enter needed, it applies on a ~500 ms
debounce. Case-insensitive, operator is Contains and matches anywhere, so
`UFC-4OZ` returns 7 rows, not 1. Setting the value programmatically needs
the React native setter plus an `input` event; `el.value = x` does not
register. The count reads `7 / 188 items filtered`.

The target row is `sku` exactly `UFC-4OZ`, name UNIVERSAL FLARE CARE /
4OZ / PURPLE, category FINISHED GOODS, average cost 3.14705 CAD, in stock
22243 EA, `row-id="e24f6891-e123-4773-8a80-74cf22e9fbb5"`. Do not key on
row-index, it shifts with sort and filter.

**The panel** opens by clicking the `mac` cell's link. It has its own
Location dropdown pre-set from the page. Assert it: if the grid was left
on "All locations" the panel opens aggregated and the export silently
covers all 7 sites. Panel col-ids: `movementDate`, `causedBy`,
`quantityChange`, `valuePerUnit`, `balanceAfter`, `valueInStockAfter`,
`averageCostAfter`. Rows are virtualised in blocks of ~100.

**Export is the good news.** Clicking `IICExport` fires zero network
requests, builds the CSV client-side into a blob and downloads it. File
`UFC-4OZ_InventoryMovements.csv`, deterministic, SKU-prefixed, no
timestamp, no dialog, ready in 1 to 2 seconds. It contains the full
history regardless of how few rows are rendered: 2,895 data rows with only
~301 on screen. Repeat runs collide and Chrome appends `(1)`, so clear the
target first or read the newest match.

Header, all values double-quoted:

```
"Movement Date","Caused By","Quantity Change","Cost/price per unit","Balance After","Value In Stock After","Average Cost After"
"2026-09-18T18:07:18.000Z","#108656","-2.0000000000","3.1470489687","22243.0000000000","69999.8102109745","3.1470489687"
```

Two parser requirements: dates are ISO-8601 UTC while the UI shows
America/Vancouver, and numbers carry 10 decimal places while the UI shows
5.

The toolbar download icon is a different, server-side export (Inventory
list xlsx/csv, Barcodes) that queues an async job. Not the movement
history, was not triggered.

There is no "Filter/Sorting Applied" warning in Katana. That banner is
Wasp only.

## Wasp

Landing `https://mymagichealer.waspinventorycloud.com/Items/ViewItems`,
history at `/Transaction/ViewTransactionHistory` via Actions then History.

**The export is server-side and reads session state.** Export then CSV
calls `window.open("/Transaction/ExportCSV?fileName=History")`, and that
URL carries no filter, sort, site or paging parameters. So it cannot be
invoked statelessly: the filter has to be applied in the live session
first. The state survives a full page reload, because it is server-side
per session rather than localStorage.

**It is slow.** The triggered export plus two probes of the same endpoint
all sat pending for over 2.5 minutes without returning. Budget minutes,
never fire a second export while one is in flight, and verify the file
rather than sleeping a fixed time. Because it never returned, the
filename, Content-Disposition and header row are unverified. `History.csv`
is the likely name from `fileName=History`. Assert it on the first real
run.

State observed: Working Site All Sites, Item Number `UFC-4oz` with
operator Is equal to, sort Transaction Date descending, page size 500,
Group by off. The two toolbar dropdowns, Inventory Add Receipt and Date
Code Label, are label and print templates, not data filters.

**"Filter/Sorting Applied"** opens a popover listing the applied filters
and sorts, here exactly `Item Number is equal to UFC-4oz` and
`Transaction Date has been sorted desc`. It reports leftover state from a
previous session the same way, so opening it and asserting the contents is
the cheapest correctness check on either system.

Controls: Export button `#dropDownFileTypeMenu1`, XLSX
`#dropDownExcelOption`, CSV `#dropDownCSVOption`, the item filter input
`tr.k-filter-row input[title="Item Number"]`, pager readout `.k-pager-info`.
It is a Kendo grid: header cells carry `data-field`, filter-row cells do
not, and column id attributes are runtime GUIDs regenerated per render, so
address the filter row by the input's `title`.

35 grid columns, the ones that matter: `AssetTransDate` Transaction Date,
`TransTypeDescription` Transaction Type, `AssetTag` Item Number, `Lot`,
`DateCode`, `AssetTransQuantity` Quantity, `SiteName` Site,
`LocationCode` Location, `AssetDescription` Item Description,
`AssetTransCurrentQty` Inventory Quantity, `TransactionCost`,
`AssetDefaultCost` Cost, `RefNumber`, `OrderNumber`,
`AssetTransRecordSource` Record Source. This is the grid model, not a
confirmed file header; Kendo usually emits only visible columns in display
order. Parse by header name, never by position.

**Filtering differs materially from Katana.** Operator is Is equal to,
exact match: `UFC-` with Is equal to returns nothing, where Katana would
match everything. The operator is persisted session state, not a request
parameter, and Kendo's usual default is Starts with, so set it explicitly
every run. Case-insensitive. Enter is required, typing alone does nothing.
An autocomplete dropdown can swallow the first Enter. The deterministic
sequence is: clear the field, type the value, click the funnel, click Is
equal to, then assert the pager count.

**Never send Escape to this grid.** It clears the applied filter while
leaving the text in the box, so the screen looks filtered and is not. The
count jumps from 4,113 to 4,811 with `UFC-4oz` still displayed.

Paging is server-side, 500 per page, 9 pages at 4,113 rows. The export
covers the whole filtered set regardless, but scraping would need all 9.

The 7 sites: MMH Kelowna, Storage Warehouse (Fripp), Amazon USA, MMH
Mayfair, Amazon CA, Amazon AU, Shopify.

## Field mapping

| concept | Katana | Wasp |
| --- | --- | --- |
| item id | `sku` Variant code / SKU | `AssetTag` Item Number |
| item name | `name` | `AssetDescription` |
| location | page-level picker, not a column | `SiteName` plus `LocationCode` |
| timestamp | Movement Date, ISO-8601 UTC | `AssetTransDate`, local display time |
| signed qty | Quantity Change, signed | `AssetTransQuantity` unsigned, direction in Transaction Type |
| running balance | Balance After | `AssetTransCurrentQty` |
| unit cost | Cost/price per unit, Average Cost After | `TransactionCost`, `AssetDefaultCost` |
| stock value | Value In Stock After | no equivalent |
| source doc | Caused by (`#108656`, `ST-255`) | `RefNumber`, `OrderNumber`, Record Source |
| lot / date code | not in the export | `Lot`, `DateCode` |

Four normalisations the join needs: convert both timestamps to UTC; derive
a sign from Wasp's transaction type; do not compare the 10 dp floats with
equality; net each transfer's two Wasp rows per site before diffing.

## What breaks an unattended run

Katana: scoping lives in localStorage so set location and filter
explicitly; bind only to `data-testid`; match locations by text not index;
floating-filter cells are positional; do not save the dirty view; a
transient `dataProcessingBanner` shifts the whole page and kills
fixed-coordinate clicks; repeat exports collide on filename; the Intercom
widget can overlay controls at narrow widths; the panel is not
deep-linkable.

Wasp: the export reads session state so configure the session first; it is
slow and appears to queue, so one at a time with a generous timeout and a
file check; never send Escape; the autocomplete can eat Enter; set the
operator every run; use `data-field` or the input title, never the GUID
ids; Working Site is global and must be reverted if changed; View Archive
sits next to the filter area and switches dataset entirely.

Neither login flow was exercised, both sessions were already
authenticated, so re-auth handling is unverified on both sides. No session
timeout was seen in roughly 20 minutes, but idle was not tested.

## Still unverified, close these on the first real run

- The Wasp CSV's actual filename, header row, and which of the 35 columns
  it emits.
- Whether the Wasp export honours Working Site independently of the grid.
- Re-auth behaviour on both systems.

## Side effects from this run

Two Katana exports were clicked, so Downloads likely holds both
`UFC-4OZ_InventoryMovements.csv` and `UFC-4OZ_InventoryMovements (1).csv`.
