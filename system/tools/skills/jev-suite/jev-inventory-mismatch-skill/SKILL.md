---
name: jev-inventory-mismatch-skill
description: "Investigate Katana versus Wasp inventory mismatches and export SKU movement histories. Use for quantity gaps, item-history CSVs or batch/site comparisons. Verify account, location, downloaded contents and timestamps."
---

# jev-inventory-mismatch-skill

Status 2026-09-21: runs end to end on this PC (user `Erik Demchuk`). 14 SKUs,
28 CSVs, zero failures, plus seven clean test runs after the fixes below.
Built from the original skill made on the other PC (`C:\Users\demch`), kept in
`references/skill-2026-09-20-other-pc.md`. Its playbook runner (`jev_run.py`,
`inventory-batch.sh`) was never copied here and is not needed.

## Investigate a mismatch

Start with `references/known-causes.md`: confirmed causes, each with its
fingerprint, how to confirm it, and an example order. Then follow
`references/investigation-playbook.md`: the steps in order (Sync Console, Jev
export, running balance, F5 order sheet, Katana sales order, Shopify timeline,
ShipStation order), the tools for each, and the time-zone gotchas. When a new
cause is confirmed, add a row to `known-causes.md`.

## Login rule: the Windows popup

Follow the [Jev login rule](../jev/SKILL.md#login-rule-the-windows-popup):
`jev-notify` shows the Windows popup, secrets stay local, and retries have a deadline.
This skill uses `inventory_mismatch.py`, not the playbook runner. Follow its
sign-in wait below. If it only prints a sign-in request without a popup, call
`jev-notify` for that blocked site; avoid duplicating a popup it already sent.

## Before running

Confirm the current browser connection and account from the runner's profile/tab
output, not a saved tab ID or a dated run below. Locate the Windows inventory runner as described below; do not use a cached
profile/context ID.
Keep retries within the runner's existing deadline. A timeout means the outcome is
unknown until the page or saved artifact is checked; do not repeat a submit blindly.
Report completion from the downloaded file or read-back result, including its path
and counts. A click, success log, or Jev confidence alone is not completion.

## Run it

Windows Python, not WSL (see "Connection" below). Locate the existing
`inventory_mismatch.py` under the actual Windows user workspace and set
`JEV_INVENTORY_SCRIPTS` to its scripts directory. Do not assume the WSL engine
contains this separate runner. Check the script exists before invoking it.

```powershell
# Use the installed Windows runner directory, located before this command.
Set-Location $env:JEV_INVENTORY_SCRIPTS
python inventory_mismatch.py UFC-4OZ WH-8OZ-W TTFC-1OZ
```

| option | default |
| --- | --- |
| `--location` | `MMH Mayfair`, the one Erik means |
| `--account` | `erik@mymagichealer.com` |
| `--out` | `claude-code\jev-traces\<today>-inventory-batch` |

Where the SKU list comes from: the `Katana` tab of
**2026_Inventory_IntegrationSyncConsole** (`174ItPOjIr0vEvMqZMAroGQLNSO3aOt4O7KjI2LCAjRQ`),
rows with `Match = MISMATCH`. Read it with Composio `GOOGLESHEETS_BATCH_GET`,
account `googlesheets_volata-acinus`. Columns: `SKU`, `Location`, `Batch`,
`K. Qty`, `WASP Qty`, `Match`. Location header rows have one cell. The
claude.ai Drive connector may need re-auth, Composio does not.

Output in `--out`:

```
katana/<SKU>_InventoryMovements.csv   wasp/<SKU>_WaspHistory.csv
summary.csv   results.json   run.log   (run.log appends across runs)
```

Exit code 0 only if every SKU is `OK`.

## Sign-in

The runner never signs in. If Katana or Wasp is on its login page it prints
`!! Katana is signed out. Sign in in the erik@mymagichealer.com window` and
waits up to 10 minutes, then carries on by itself. Claude does not click the
1Password entry either, even when asked: tell Erik which tab is waiting and
let him pick the entry. Wasp submits itself once 1Password fills.

Expect this on every run: the debug Chrome is often signed out. Check both sites
before starting, and tell Erik up front if either needs a sign-in. Then keep the
job moving without being asked: watch `run.log`, and if the 10-minute wait ran out
restart the same run as soon as he has signed in, so he never has to tell you to
continue (Erik, 2026-11-09).

## Read the summary first

`summary.csv` has one row per SKU:

| column | meaning |
| --- | --- |
| `katana_in_stock` | grid In stock at `--location`, all batches summed |
| `wasp_rows_at_site` | Wasp history rows for the SKU at that site |
| `wasp_latest_site_utc` | newest Wasp transaction at the site, converted to UTC |
| `katana_net_after_wasp_latest` | Katana's net movement after that moment |

**If `katana_net_after_wasp_latest` equals the sheet's difference (Katana
minus Wasp), the mismatch is lag, not an error:** Wasp simply has not posted
those movements yet. On 2026-09-21 that explained all 14 SKUs exactly,
`-211` in total: Wasp's last entries were `2026-09-18 18:00:0x` on every
SKU (the F5 daily batch, 11:00 PT = 18:00 UTC), while Katana kept deducting
orders through the weekend. That figure was measured with the old Pacific
reading of Wasp times (see Time, below), so treat it as approximate. Check this
column before reading any history line by line.

When it does not match, the remainder is the real discrepancy. Then look for
Katana rows (`Caused By` `#order`, `SA-`, `ST-`) with no Wasp counterpart, and
vice versa, per the comparison rules below.

## Batch-tracked items

`WH-8OZ-W` is batch-tracked. The sheet lists one row **per batch**, so its
`K. Qty` is a batch figure, while the Katana grid, panel and export are the
item total: `726` = `AS060226-1` `357` (matched) + `AS080225-1` `369`
(Katana) vs `380` (Wasp). Never compare the sheet's batch row to the item
total. Katana's export for a batch-tracked item is named
`null_InventoryMovements.csv`; the runner ignores site filenames (below), so
this no longer matters. For batch-level quantity use the Batches tab
section below.

## How the runner proves each file

The recurring bug in this skill has been a check that cannot fail. Each step
here can:

| step | proof |
| --- | --- |
| profile | Local State maps `erik@mymagichealer.com` to its profile dir (`Profile 5` now), then each CDP browser context is opened on `chrome://version` and matched by Profile Path. Context ids change on every Chrome restart, never hard-code one |
| Katana location | picker text must read the wanted location, set by visible text, never by menu index |
| Katana filter | first a no-match filter that must empty the grid, then the SKU: every row must contain it and one row must equal it exactly |
| Katana panel | panel location must be the wanted one, newest `Balance After` must equal the grid's In stock |
| Katana file | newest `Balance After` in the CSV must equal the grid's In stock. The CSV has no SKU column, this is the content check |
| Wasp filter | settle (pager unchanged for 2 s), no-match filter must empty the grid, then every rendered row must carry the SKU |
| Wasp file | every row's `Item Number` must be the SKU. Other items are reported |
| download | taken by its CDP guid, never by "newest in Downloads" |

## Downloads

`Browser.setDownloadBehavior` is set with `allowAndName`, per browser context,
on one browser-level CDP session held open for the whole run. Chrome then
saves each file under its download guid, and the runner renames it once
`Browser.downloadProgress` reports that guid `completed`. Two lessons:

1. **The setting dies with the CDP session that set it.** A short-lived
   session sends the next download to the normal Downloads folder. This
   happened on 2026-09-21: one test file and possibly four more landed there.
2. Chrome's download bubble shows guid names like `8ebb4e20-1c62-…`. That is
   expected. The files are already renamed in the run folder, so the bubble's
   open button will not find them.

The behaviour is reset to `default` in a `finally` at the end of every run.

## Connection

The chrome-debug Chrome runs both profiles in one process, launched with
`--user-data-dir=%LOCALAPPDATA%\chrome-debug --remote-debugging-port=9333`.
`Profile 3` is `demchukerik@gmail.com` (the bridge), `Profile 5` is
`erik@mymagichealer.com`.

| route | use |
| --- | --- |
| Windows Python to `127.0.0.1:9333` | **use this.** Stable for full runs |
| WSL to `<gateway>:9334` via `chrome-debug-forwarder.py` | drops the socket every few minutes. It killed a run mid-batch and took the download session with it |

`cdp.py` in the scripts folder is a copy of the bridge's stdlib client
(`~/agent-editor/tools/bridge/daemon/cdp.py` in WSL), so nothing needs pip.
`cdp_util.py` picks `9333` on Windows and `9334` in WSL. Each SKU step retries
up to 3 times on a dropped page socket and reconnects.

## Katana

`https://factory.katanamrp.com/inventory`, no query string. Logged out it
redirects to `katanamrp.com/login/`. The Inventory Intel panel does not change
the URL. Scoping lives in localStorage: `inventoryLocationId` is `180597` for
MMH Mayfair. A fresh or reused profile may sit on any location: on
2026-09-21 it was `MMH Kelowna`.

Selectors are `data-testid`; the MUI `jss*` classes are build-generated.

| testid | what |
| --- | --- |
| `current-inventory-grid`, `toolbarCountMessage` | grid is ready when the count has a digit |
| `locationPickerButton`, `locationPickerMenuItem-{0..7}` | index-based, match on text |
| `skuFilterInput` | Contains, ~500 ms debounce, no Enter. Set with React's native value setter plus an `input` event |
| row cells | `[col-id=sku]`, `[col-id=inStock]` inside `.ag-grid-scrolling-container .ag-row` (`.ag-center-cols-container` before Nov 2026) |
| `in-stock-value-<variantId>` | click opens the Inventory Intel panel (`[role=dialog]`) |
| `IICExport` | CSV built client-side, 1 to 2 s |
| `number-renderer-value-balanceAfter` | first one in the panel is the newest balance |
| `headerInventoryIntelCloseButton` | close the panel before the next filter |

Filtering `UFC-4OZ` matches 7 rows (`PM-BOX-UFC-4OZ`, `VB-UFC-4OZ-WH`, ...).
Always key on the exact `sku` cell, never row index. Never send Escape: the
panel is a dialog.

Katana CSV header: `Movement Date` (ISO UTC), `Caused By`, `Quantity Change`
(signed, 10 decimals), `Cost/price per unit`, `Balance After`,
`Value In Stock After`, `Average Cost After`. Newest first.

### Batches tab

`https://factory.katanamrp.com/batches`, deep-linkable. Columns by col-id:
`variantNameWithoutSku`, `variantSku`, `batchNumber`,
`batchInventoryLevelsInStock`, `batchExpirationDate`, `batchCreatedDate`,
`recall`. Filters `variantSkuFilterInput`, `batchNumberFilterInput`. Empty
batches are hidden until the "Show empty batches" MUI switch is on; its only
stable handle is the label text. Clicking a row opens the product page and
wipes the grid, so read first, click last. Not in the runner yet.

## Wasp

History at `/Transaction/ViewTransactionHistory`, a Kendo grid. Logged out it
redirects to `/Account/Login` (`#UserName`, `#UserPassword`, `#btnLogin`).

| element | what |
| --- | --- |
| `input[aria-label="Item Number Filter"]` | Kendo autocomplete, `startswith`, holds its value across sessions |
| `.k-pager-info` | `1 - 500 of 787 items`, or `No items to display` |
| `td.emptyRow` | placeholder row in an empty grid, not a data row |
| `th[data-field=AssetTag]` | Item Number column; find its index, do not assume it |
| `#dropDownFileTypeMenu1` then `#dropDownCSVOption a` | the `onclick` is on the `<a>`. Clicking the `<li>` does nothing |

Filter: set the value, then press Enter on the focused input via
`Input.dispatchKeyEvent`. Never Escape: it clears the applied filter and
leaves the text, so the screen looks filtered and is not.

**The late-load race (fixed 2026-09-21).** On a freshly loaded page the grid
first binds the filter value left in the box by the last session. If our
filter lands before that load finishes, the load repaints the old rows and
re-pressing Enter with the same value sends no query. The runner waits for
the pager to hold still, and on a stall clears the box, presses Enter, then
sets the value again.

Export is built server-side from session state and returns in seconds.
Header: Transaction Date (`2026-09-18T18:00:03.1830000`, **UTC**, no offset), Transaction Type, Item Number, Lot, Date Code, Quantity (unsigned),
Site, Location, ... 35 columns. Parse by header name.

Working Site is `All Sites` and global. Do not change it; the runner filters
by the `Site` column after export.

## Comparing the two

1. **Scope.** Katana's panel is one location, Wasp's export is all sites.
   Compare against `wasp_rows_at_site`, not all rows.
2. **Transfers.** Wasp writes two rows per transfer, Move From and Move To,
   at one timestamp. Katana does not. Net them per site.
3. **Time.** Both are UTC. Wasp's export has no offset, but its times are UTC,
   not Pacific: checked 2026-10-02, the 11:00 PT F5 batch (`WK-8788`) is
   stamped `18:00` and a 15:33 PT move `22:33`. `wasp_to_utc()` only attaches
   UTC. Until 2026-10-02 the runner read them as Pacific, 7-8 h late, which
   hid Katana movements made in that window from the lag column. The runner
   now logs `!! ... newest WASP time ... is in the future` if this ever breaks.
4. **Sign.** Katana signs the quantity. Wasp is unsigned with direction in
   Transaction Type (Add, Remove, Move From, Move To, Adjust In, Adjust Out).
5. **Precision.** Katana has 10 decimals. Never compare floats with equality.

| concept | Katana | Wasp |
| --- | --- | --- |
| item id | SKU (not in the CSV) | Item Number |
| timestamp | Movement Date, UTC | Transaction Date, UTC (no offset) |
| quantity | Quantity Change, signed | Quantity, unsigned |
| running balance | Balance After | Inventory Quantity |
| source doc | Caused By (`#108656`, `ST-255`, `SA-969`) | Ref Number, Order Number |
| lot / date code | not in the export | Lot, Date Code |

## Probing

Before writing a new step, look at the page, never trust a description.

```powershell
python cdp_eval.py --tabs                       # this profile's tabs and ids
python cdp_eval.py <targetId> "document.title"  # evaluate JS, or pass a .js file
```

## Still open

- A Wasp export can come back short and still pass the content check (2026-11-09: `UFC-1OZ` 67 rows, then 2881 on re-run; `CAR-1OZ` 22, then 319). Check each file's earliest date before trusting a gap.
- Batch-level quantities from the Batches tab are not in the runner.
- Wasp's daily `18:00` entries are the F5 ShipStation batch (11:00 PT), e.g.
  `WK-8788` on 2026-10-02. Why none ran after 2026-09-18 that week is not confirmed.
- Signed-out start on this PC was tested only by Erik signing in by hand, not
  by a run that waited for him.

## Files

| path | what |
| --- | --- |
| `claude-code\jev-browser\scripts\inventory_mismatch.py` | the runner |
| `...\scripts\cdp_util.py` | host/port choice, `browser()`, `page()`, `ev()` |
| `...\scripts\cdp.py` | stdlib CDP client, copied from the bridge |
| `...\scripts\cdp_eval.py` | probe helper |
| `claude-code\jev-traces\<date>-inventory-batch\` | runs |
| `references/skill-2026-09-20-other-pc.md` | the original skill, other PC, playbook runner |
| `references/browser-agent-trace-2026-09-20.md` | the first mapping of both systems |
| `references/investigation-playbook.md` | how to investigate: steps, where to look, tools, gotchas |
| `references/known-causes.md` | confirmed causes, fingerprints, examples. Add new ones here |
