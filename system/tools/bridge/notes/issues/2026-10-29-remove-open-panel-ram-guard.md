# Remove the RAM admission check from open-panel

## Symptom

    $ browser-bridge open-panel
    Can't start browser agent: PC is low on memory (1.5 GB free, needs 3 GB). Close some apps.

## Where seen

Pane %50 (claude-pane-50), 2026-10-29, first open-panel call of the session.
Windows reported 1.5 GB free of 15.8 GB (vmmem 3.1 GB, Chrome ~3 GB total).

## Request

The user, verbatim: "remove this limitation completely".

## Evidence

- Message text: `scripts/_bridge_load.py` `admission()`, threshold
  `MIN_AVAILABLE_BYTES = 3 * 1024**3`.
- Call site: `scripts/bridge-open-panel` ~line 240, runs
  `scripts/bridge-ram-check <name>` and shows the `low-memory` popup via
  `bridge-notify`.
- Tests: `tests/test_bridge_load.py` assert the 3 GiB admission.
- Origin: patch-notes #23 "Windows load sampler and RAM admission check".

## Expected behavior

`browser-bridge open-panel` opens a panel regardless of free RAM. No
low-memory refusal, no low-memory popup. Keep the load sampler itself
(bridge-load) if other tools use it; only the admission gate goes.

## Related

patch-notes #23.

Status: fixed, patch-notes #24
