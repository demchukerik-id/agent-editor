# Known causes of Katana ↔ WASP mismatches

Each one was confirmed on a real case. Match the fingerprint first, then confirm
with the listed check. Add a row whenever a new cause is confirmed (keep the
example order or document number, so the next person can look at it).
How to investigate: `investigation-playbook.md`.

| # | Cause | Fingerprint | Confirm with | Example |
|---:|---|---|---|---|
| C1 | **WASP has not posted yet (lag)** | `katana_net_after_wasp_latest` in `summary.csv` equals the gap | Jev `summary.csv` | 2026-09-21: 14 SKUs, `-211` (measured with the old Pacific time reading, so approximate) |
| C2 | **Order delivered in Katana but never went through F5** | Katana −N for an order, no WASP Remove for it, order missing from the F5 sheet | Katana CSV `Caused By` against the F5 tabs | `#107437`: delivered in Katana 08-29, −1, never shipped through F5 |
| C3 | **Manual Katana stock adjustment with no WASP change** | One `SA-` row in Katana, no WASP Adjust at that time | Katana CSV `Caused By SA-…` | `SA-969`: +25 `UFC-1OZ` at MMH Mayfair, 08-31 |
| C4 | **ShipStation-combined orders reach Katana late** | Gap equals one shipment's items. WASP deducted on ship day, Katana deducts a day or more later. F5 shows one order number with the merged items | Shopify timeline: "combined this order and #…" comment, and "ShipStation marked … fulfilled" a day or more after shipping. Both Katana orders carry the same tracking number | `#109414` + `#109415`: shipped 2026-10-02, fulfilled in Shopify 10-03 5:02 PM, gap +1/+4/+1 for about 29 h. Clears by itself |
| C5 | **Refunded but not cancelled (Order Protection)** | ShipStation shows "Shipped" with no label and no tracking. Katana shows only Order Protection delivered | ShipStation: "No Shipment Record, imported as Shipped". Shopify: Paid/Refunded + Fulfilled, no Cancelled badge, Order Protection in the fulfilled box (Flow Platform fulfils it when the order is placed) | `#109588` (2026-10-05), `#102664` (2026-06-29). No WASP deduction. Fix: use Cancel order, not only Refund |
| C6 | **Batch row compared with the item total** | Batch-tracked SKU, the sheet's batch `K. Qty` against the Katana grid total | Katana Batches tab per batch | `WH-8OZ-W`: `726` = `357` + `369`; the batch row compared with `380` in WASP |
| C7 | **F5 reported success but WASP never removed the line** | Gap equals one F5 line's whole quantity, starts on that F5 day and never moves. F5 line is `success=true`, WASP has no Remove that day, other SKUs in the batch did post | `shipstation_f5_lines` against the WASP CSV for that date | 2026-10-26: `B-CPT-DUO-4OZ` 10, `CAR-1OZ` 9 |
| C8 | **F5 line failed and was never resynced** | Skipped line in the Activity Log, `insufficient_stock` in `sync_failure_events`, WASP too high by that quantity | `shipstation_f5_lines` with `success=false` | 2026-11-02 to 11-04: `WH-8OZ-W` 25+5+5 |
| C9 | **Test order or PO left in Katana** | `Caused By` is TEST-… with no WASP row | Katana CSV | `CAR-2OZ` −2 `TEST-BIN-SO2/3` 2026-10-21; Kelowna `RM-EGG` 60, `PM-LEAF-CAR` 5 PO TEST 2026-10-19 |

## Notes

- C4 and C5 start in Shopify and ShipStation, not in the sync. The fix is a
  process step: check that combined orders show Fulfilled in Shopify the same
  day, and cancel orders that should not ship.
- The "Shopify Cancel → ShipStation Remove Hold & Cancel Orders" Flow sends
  Shopify's order id where ShipStation expects its own `orderId`, and calls
  `/orders/hold`. It most likely never cancels anything in ShipStation
  (not tested; doc in Drive, folder `1RMHVPuvy1GT5TgBwxzGoQsTDfcljz3c0`).
