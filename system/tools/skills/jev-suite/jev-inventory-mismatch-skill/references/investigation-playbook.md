# Investigating a Katana ↔ WASP mismatch

The order to work in, where to look, and how. Read-only throughout: never edit
Katana, WASP, Shopify or ShipStation while investigating. Confirmed causes and
their fingerprints are in `known-causes.md`. Check that file first, because most
mismatches are a cause we have already seen.

## The model in one paragraph

WASP and Katana are moved by different events, so they can drift apart.
**WASP** is deducted by F5, which reads ShipStation shipments (labels) once a
day: the batch runs about 11:00 PT and is stamped `18:00` UTC in WASP.
**Katana** is deducted only when the sales order goes Delivered, which happens
when ShipStation marks the order fulfilled in Shopify. Stock adjustments (`SA-`)
and transfers (`ST-`) move each system on their own. A mismatch is one of these
events reaching one system and not the other, or reaching it late.

## Steps

| # | Step | Where | What to note |
|---:|---|---|---|
| 1 | List the mismatched rows | Sync Console `Katana` tab, `Match = MISMATCH`. Also the `Wasp` tab for `SPLIT MISMATCH`, `DATE MISMATCH`, `KATANA NEGATIVE` | SKU, location, batch, `K. Qty`, `WASP Qty`, gap = K − W, and `Last synced` (Wasp tab row 2) |
| 2 | Is it only lag? | Jev export (`SKILL.md` › Run it), then `summary.csv` | If `katana_net_after_wasp_latest` equals the gap, WASP just hasn't posted yet. Stop here |
| 3 | When did the gap start? | The two CSVs, as one running balance (below) | The first event after which K − W stays at the gap. Usually an F5 batch, an `SA-` or an `ST-` |
| 4 | Match that window order by order | `F5 ShipStation Daily Order Details` (one tab per day) against Katana CSV `Caused By` | Orders shipped by F5 with no Katana movement, and the reverse. The gap usually equals one order's items |
| 5 | Open the suspect order in Katana | Sales › Sales orders › Done tab, filter `Order #` or `Customer` | Status, Picked date, tracking number, line items, other orders from the same customer |
| 6 | Open it in Shopify | Katana's "Open in Shopify" link, then the Timeline | Flow holds, "combined this order" comments, "ShipStation marked … fulfilled" time, refund versus cancel, Order Protection fulfilled by Flow Platform |
| 7 | Open it in ShipStation | Order search by number | "No Shipment Record / imported as Shipped" means no label: Shopify reported it fulfilled |
| 8 | Check whether it was reported before | `known-causes.md` and earlier reports supplied by Erik | The same pattern has often been reported already (e.g. refund vs cancel, Jun 2026) |

### Step 3: the running balance

Walk both CSVs oldest first, keep Katana's `Balance After` and WASP's signed
cumulative sum at the site, and print each point where K − W changes. The
change that leaves the final gap is the cause.

```python
SIGN = {'Add': 1, 'Remove': -1, 'Move To': 1, 'Move From': -1, 'Adjust In': 1, 'Adjust Out': -1}
# Katana: Movement Date (UTC), Quantity Change (signed), Balance After, Caused By
# WASP:   Transaction Date (UTC, no offset), Transaction Type, Quantity (unsigned), Site
# keep only WASP rows where Site == the location being checked
```

### Step 4: the F5 order sheet

`F5 ShipStation Daily Order Details - Active`
(`1mb0lzVGtr50lN44jcC7PZlxjdGuH_NC5fuKZtpQD_0Q`), one tab per ship day
(`2026-10-02`). Rows: a header row per order (`#`, `Time`, `Person`,
`<order> | Shopify | ship @ …`), then `├─ SKU  xQTY` lines. The `Time` column is
the batch time, not the label time. A combined order shows the merged items
under one order number, often as repeated `x1` lines.

## Tools

| Need | Use |
|---|---|
| Read the Sync Console, F5 sheet, Activity Log | `composio proxy <sheets api url> --toolkit googlesheets` (the CLI's default account is erik@; `googlesheets_volata-acinus` is not on the CLI) |
| Full Katana + WASP history per SKU | Jev runner `inventory_mismatch.py` (Windows Python, port 9333) |
| Katana / Shopify / ShipStation pages | The browser agent (Claude for Chrome): `browser-bridge open-panel --account erik@mymagichealer.com --url <page>`, then `browser-bridge message /brN "<read-only task>"`. Erik prefers it for page reading. `cdp_eval.py` on Profile 5 is the fallback |
| Earlier reports | Check `known-causes.md` and any earlier reports Erik supplies. If a report is unavailable, mark that history as unconfirmed. |
| What F5 does | `katana-wasp-project\…Activity_Log_Backend\supabase\functions\shipstation-f5-daily\index.ts`. It only calls WASP, never Katana |

## Gotchas

- **Time.** Katana CSV and WASP CSV are both UTC (WASP has no offset, checked
  2026-10-02). In the browser, Katana and Shopify can show the same moment an
  hour apart, e.g. 4:02 PM versus 5:02 PM, because their display time zones differ.
- **Scope.** Katana is one location, WASP's export is every site. Filter WASP by `Site`.
- **Transfers.** WASP writes Move From + Move To at one timestamp; they net to 0 within a site.
- **Batch-tracked SKUs.** The sheet row is one batch, the Katana grid is the item total.
- **Sign-in.** If any site asks for a login, send `jev-notify` and wait for Erik. Never type a password.
- **Refunded is not cancelled.** In Shopify a refund alone leaves the order open; only Cancel order closes it.
