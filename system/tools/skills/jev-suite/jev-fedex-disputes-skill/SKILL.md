---
name: jev-fedex-disputes-skill
description: "Inspect FedEx Billing invoices and existing duty/tax disputes, plan or file authorized disputes, and verify the ledger. Use for invoice lists, tracking-ID scans, weekly dispute runs or filing requests. Recipient-country rules and paused coverage apply."
---

# jev-fedex-disputes-skill

Inspect FedEx Billing invoices, plan eligible duty/tax disputes, file only with
Erik's authorization, and verify the resulting disputes and ledger entries.
Read the [Jev skill](../jev/SKILL.md) for browser connection and login mechanics.

## Before acting

- Resolve `JEV_HOME` (normally `~/agent-editor/tools/skills/jev-suite/jev-engine`) and `JEV_TRACES`
  (normally `~/projects/mmh/jev-traces`); check the scripts and playbooks exist on this PC.
- Check the live logged-in account `erik@mymagichealer.com`, profile and visible
  tab from the current runner output. Never reuse a saved tab/context ID blindly.
- Read the current invoice list and dispute records. Dates and invoice counts
  in the historical notes are not current work remaining.
- Existing session authorization applies. For an unauthorized real filing,
  give Erik the command or obtain his go. Do not bypass a tool's refusal.
- Use existing bounded DOM/API checks. An uncertain submit requires read-back,
  not another Submit click or a new batch for the same tracking ID.

## Weekly run

`fedex-weekly-disputes` is linked to `jev-engine/scripts/fedex-weekly-disputes.py`.
It checks the newest 40 invoice rows, selects open Duty/Tax invoices with a
balance, plans and confirms through FedEx's Billing API, then writes the ledger.

```bash
fedex-weekly-disputes --dry-run       # plan only, no filing or ledger writes
# With Erik's authorization:
fedex-weekly-disputes
```

Options: `--n N`, `--date YYYY-MM-DD`, `--no-ledger`, `--no-email`. A same-day rerun rebuilds
the date's ledger tab. The job is started by a person, not a timer. The summary
is printed and saved to `$JEV_TRACES/<date>-fedex-disputes/summary.txt` (dry runs
use `<date>-fedex-disputes-dry/`). A real run marks the Monday "FedEx duty disputes"
calendar event ✓ green with a link to the tab, or ✗ red at the end of the day if no
run passed (`run_calendar.py`). Login help uses the Windows popup, not messages.

Step 8, email Harkirat (built 2026-10-27): after the ledger is written, a real run
emails `harkirat@mymagichealer.com` the non-CUSMA parcels it looked at (destination
not US/MX/CA: tracking ID, country, invoice), read from each invoice's `countries.json`.
No non-CUSMA parcel that week means no email. The draft is always written to
`harkirat-email.txt` in the run folder, and `--no-email` skips the send. It goes through
Composio Gmail, so that connection must be active (it was EXPIRED on 2026-10-27).
Not on dry runs.

## Operational rules

1. Profile: always `--account erik@mymagichealer.com`. Use 1Password's saved
   entry, never type or print a password. Login waits and the `jev-notify`
   popup follow the [Jev login rule](../jev/SKILL.md#login-rule-the-windows-popup).
2. Only Duty/Tax invoices qualify. "Last N" means the first N invoice rows in
   FedEx's newest-first list, not N eligible invoices.
3. Every shipment ID must be captured: compare unique shipment IDs with FedEx's
   total, not only the currently rendered rows. "First available invoice"
   means an eligible invoice that still has undisputed shipments.
4. Plan against existing disputes. Air waybill number is the tracking ID.
   A submitted-but-unconfirmed ID is not eligible for automatic retry.
5. Skip and report an invoice page that has not loaded within two minutes.
6. One dispute per tracking ID. Select Incorrect charge, Duty/Tax, leave the
   prefilled amount, and use the recipient country's approved comment. Before
   entering the form, verify its URL contains the intended invoice and ID.
7. Comments come from `$JEV_HOME/playbooks/fedex-dispute-comments.json`.
   US/MX use CUSMA. GB (CUKTCA) and EU (CETA) remain paused under Erik's
   2026-10-02 rule. Other countries are skipped. Never fall back to CUSMA.
   Do not unpause or extend country coverage during a filing request.
8. Read each new dispute ID back against the exact tracking ID through FedEx's
   API or the five-column Dispute activity table. A toast, Jev confidence or
   successful click does not prove filing. Report unconfirmed submissions
   separately and check duplicates before any retry.
9. Ledger: `2026_Logistics_FedExDutyDisputes_Vol1`, spreadsheet
   `10nUZPvYcm0XN-DFQnpXQZS23t6ROfE6PgpNRtPGp370`, one tab per date.
   Read back dispute IDs/counts and compare them with FedEx. Report any skipped,
   unconfirmed or duplicate IDs and any ledger mismatch, with artifact paths.

## Single invoice or tracking ID

Use the existing playbooks and scripts, not a new browser loop:

| Task | Entry point |
| --- | --- |
| List newest rows | `jev_run.py fedex-invoices-last-n --param n=N --param out=PATH` |
| Open invoice | `jev_run.py fedex-open-invoice --param invoice_digits=DIGITS` |
| Plan/read back every shipment | `scripts/fedex-api.py plan` / `confirm` |
| Inspect Dispute activity | `jev_run.py fedex-invoice-dispute-activity` |
| Recipient country/comment | `scripts/fedex-countries.py` |
| File one authorized ID | `jev_run.py fedex-dispute-one` |
| File an authorized batch | `scripts/fedex-dispute-batch.sh INVOICE DIGITS all OUT_DIR` |

These are entry points, not complete invocations. Before a single or batch run,
read the corresponding command/parameter sections in
[operations.md](references/operations.md). It preserves the country rules,
selectors, duplicate handling, ledger format, bounded detached-run watcher and
historical run evidence. Use [flow-from-video.md](references/flow-from-video.md)
for the source workflow. Older `jev-browser/` paths in historical evidence refer
to the engine now installed under `JEV_HOME`.
