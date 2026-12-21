---
name: jev-fedex-invoice-export
description: "Export FedEx Billing invoice CSVs with Jev and verify imports into the MMH reporting connector. Use for weekly exports, billing backfills, connector refreshes or pending Download centre exports."
---

# jev-fedex-invoice-export

Status 2026-09-28 14:03: both halves proven in clean runs.

| run | what | result |
| --- | --- | --- |
| request | `fedex-invoice-csv-download`, since 2026-09-14 | steps 1-11 clean, Jev 1.000 on DOWNLOAD and CREATE DOWNLOAD |
| fetch, logged out | `fedex-download-centre-fetch` | 7/7 verified in 18 s: 1Password login, Download centre, file on disk |
| backfill | since 2026-07-01 | 7,361 rows, 64 invoices (Jul 28 to Sep 28), $85,235.92, 1 charge mismatch |

Recorded deployment (2026-09-29; verify with `systemctl --user list-timers invoice-imports-weekly.timer`): `fedex-weekly.py` in this folder, run by the
systemd user timer `invoice-imports-weekly.timer` every Monday 10:00 America/Vancouver (since 2026-10-07; BC stays on UTC-7 from Nov 1): `jev-suite/jev-engine/scripts/invoice-imports-weekly.py` runs this export, then the Canada Post one, and marks the Monday "Invoice imports · FedEx + Canada Post" calendar event ✓ green when it passes, or ✗ red at the end of the day (Mon 23:30, `run-calendar-check.timer`) if nothing passed (`run_calendar.py`). `fedex-weekly.timer` is disabled; its service still runs this script alone. See
"Weekly run" below. Traces: `jev-traces/<date>-fedex-weekly/`.

FedEx Billing Online, account 2027-4496-7, `erik@mymagichealer.com` profile of
the chrome-debug Chrome (CDP 9334). Read the `jev` skill first for how Jev and
the runner work, and `jev-fedex-disputes-skill` for the FedEx login details.

## Where Jev runs

The verified deployment is `MMH-012`, Windows with WSL Ubuntu, using the
`chrome-debug` Chrome and profile `erik@mymagichealer.com` (WSL CDP port 9334).
On another PC, discover its paths and confirm the account/profile before running.
The bot requires that host, WSL and Chrome to be running, with 1Password unlocked. A weekly job that finds one of those
missing shows Erik the Windows popup (`jev-notify`), then retries.

## Why a browser bot

This workflow uses the billed-package CSV export. The FedEx developer APIs in
project `MMH_FedExReporting` cover tracking, rates and duty estimates only.
The CSV export is the only source of what FedEx actually billed per package.
Longer term, ask the FedEx account rep about electronic invoice delivery (EDI).

FedEx also has REPORTING > Automated settings > Autodownloads (one CSV per new
invoice, into the Download centre only, no email or FTP). Erik decided on
2026-09-28 not to use it. It would still need the login + fetch half of this
skill, and it is off.

## Before running

Confirm the current browser connection and account from the runner's profile/tab
output, not a saved tab ID or a dated run below. Resolve the installed engine with
`JEV_HOME` (normally `~/agent-editor/tools/skills/jev-suite/jev-engine`) and check the requested playbook exists.
Keep retries within the runner's existing deadline. A timeout means the outcome is
unknown until the page or saved artifact is checked; do not repeat a submit blindly.
Report completion from the downloaded file or read-back result, including its path
and counts. A click, success log, or Jev confidence alone is not completion.

## Run it

```bash
export JEV_HOME="${JEV_HOME:-$HOME/agent-editor/tools/skills/jev-suite/jev-engine}"
export JEV_TRACES="${JEV_TRACES:-$HOME/jev-traces}"
. "${BRIDGE_REPO:-$HOME/browser-claude-bridge}/scripts/_winenv.sh"
export JEV_DOWNLOADS="${JEV_DOWNLOADS:-$WSL_USERPROFILE/Downloads}"
cd "$JEV_HOME"
source ~/.config/api-keys/load.sh typesafe
set -o pipefail
D="$JEV_TRACES/$(date +%F)-jev-fedex-invoice-csv"; mkdir -p "$D"
N=mmh-weekly-$(date +%F)

# 1) request the export: tick invoices dated >= since (max 100), Csv + All columns
python3 jev_run.py fedex-invoice-csv-download --account erik@mymagichealer.com \
  --param fname=$N --param since=$(date -d '-14 days' +%F) 2>&1 | tee "$D/request.log"

# 2) fetch it when FedEx is done (safe to re-run; creates no new export)
python3 jev_run.py fedex-download-centre-fetch --account erik@mymagichealer.com \
  --param fname=$N 2>&1 | tee "$D/fetch.log"
ls "$JEV_DOWNLOADS"/"$N"*   # the caller confirms the file: the page shows no trace of a download
```

- `--attach` needs the full 32-hex tab id or a URL substring. An 8-character
  prefix matches nothing (`no open tab whose URL contains ...`).
- Request exits at step 12 when FedEx is slow. That is expected: the file is
  still being prepared. Run the fetch later.
- Both playbooks log in on their own. 1Password must be unlocked in that
  Chrome; the runner picks the saved entry (`FedEx (Erik)`), never types a
  password. A Claude-in-Chrome agent will refuse this login, even with
  1Password; Jev does it.

## Weekly run (automatic)

```
  Mon 10:00 Vancouver  invoice-imports-weekly.timer -> fedex-weekly.py, then canadapost-weekly.py (Persistent: runs at next WSL start if missed; linger on)
  1 check       chrome-debug Chrome answers on CDP 9334
  2 request     fedex-invoice-csv-download, fname=mmh-weekly-<date>, since=today-14d
  3 fetch       fedex-download-centre-fetch every 10 min, up to 2 h, until the file is in Downloads
  4 upload      split into 800-row parts, POST each to fedex-ingest /fbo?name=<part>
                with x-upload-token (~/.config/api-keys/fedex-upload.env; Supabase keeps only its SHA-256)
  5 log         ~/.local/state/fedex-weekly/runs.log, last-success.json; fedex.fbo_imports rows upload/<part>
```

When a person is needed it shows Erik the Windows popup (`jev-notify`, key
`fedex-weekly-<problem>`, with the Open 1Password button for the 1password and
fedex-login rows), and retries every 15 minutes for up to 3 hours:

| key | cause | Erik does |
| --- | --- | --- |
| `chrome` | chrome-debug Chrome not running | open it |
| `chrome-profile` | no erik@mymagichealer.com window | open that profile's window |
| `1password` | 1Password locked, op_fill found no menu | unlock 1Password in that window |
| `1password-entry` | no FedEx entry in the menu | fix the 1Password item |
| `fedex-login` | stuck on secure-login (verification code) | log in once by hand |
| `jev-stop` / `jev-crash` | anything else | read the trace, re-run |
| `fedex-slow` | file not ready after 2 h | `fedex-weekly.py --fetch-only mmh-weekly-<date>` |
| `upload` / `row-count` | Supabase refused a part | check `fedex.fbo_imports` |
| `gave-up` | 3 h passed without a fix | run `fedex-weekly.py` by hand |

By hand: `fedex-weekly.py` (full), `--fetch-only NAME`, `--file PATH` (upload a CSV
already on disk), `--since YYYY-MM-DD`. Timer: `systemctl --user list-timers fedex-weekly.timer`.

## Login rule: the Windows popup

Follow the [Jev login rule](../jev/SKILL.md#login-rule-the-windows-popup):
`jev-notify` shows the Windows popup, secrets stay local, and retries have a deadline.
The weekly wrapper sets `JEV_NOTIFY_BY_CALLER=1` and owns the popup with
its retry time. Check `runs.log` for popup failures, including under systemd.

## The flow (surveyed 2026-09-28 by a Claude-in-Chrome agent plus a DOM read)

| page | element | action | settles when |
| --- | --- | --- | --- |
| `secure-login/.../#/credentials` | `#username`, `#password`, LOG IN | op_fill, Jev clicks LOG IN | url leaves secure-login (about 3 s) |
| `/cbs/invoices` | table, header checkbox `#check_head` | clear any ticks, tick rows with INVOICE DATE >= since | `N Selected` equals the rows wanted |
| same | `DOWNLOAD (UP TO 100)` (disabled at 0 selected) | Jev click | `.fdx-c-modal` "Prepare your report for download" |
| dialog | two native `<select>`: File type, Column set; `input#default` file name | runner sets Csv, All columns, `{fname}` | selects read back |
| dialog | `CREATE DOWNLOAD` | Jev click | url `/cbs/reporting/download-centre` |
| `/reporting/download-centre` | row for `{fname}`, `REFRESH` button | poll: click REFRESH every 15 s | row reads COMPLETED |
| same | file-name button in that row | click_js | row still COMPLETED; caller checks Downloads |

Download centre columns: FILE NAME, FILE TYPE, STATUS, REPORT COLUMNS,
GENERATED BY, CREATED, EXPIRES. Files expire after 14 days. Other people's
exports (Luan Nguyen, Boris Baranov) share the list, so always match your own
file name.

## Traps hit, and the fix in the playbook

| symptom | cause | fix |
| --- | --- | --- |
| DOWNLOAD clicked, no dialog, STOP at 0.59 | header select-all ticks every invoice on the account (157 on 2026-09-28), and DOWNLOAD refuses more than 100 | tick rows by INVOICE DATE >= `since`, capped at 100 |
| wait for COMPLETED times out while the page shows it | a COMPLETED name renders in CAPITALS (text-transform), a PENDING one as typed | match on `textContent`, lower-cased |
| wait for COMPLETED times out, reload also PENDING | FedEx itself is slow: 20 s for one export, 13 min for another, no message on the page | request and fetch are separate playbooks; re-run fetch later |
| last step STOP at 0.53 | a browser download leaves no trace in the page for Jev to see | runner settles it on the row still being COMPLETED; the caller checks the file |
| crash `KeyError: 'result'` right after LOG IN | the click navigates and Chrome answers the next evaluate with an error | `jev_agent.ev()` returns None in that case (fixed 2026-09-28) |
| the row menu | has only Pay Invoice / Show Invoice (PDF) on Invoices, Delete file in the Download centre | never used by these playbooks |

Also on the page: a 3-5 s spinner on every load, the "Ask FedEx" chat bubble
bottom right, the FILTERS panel covering the top rows while open. The address
`.../reporting/create-report` (no s) bounces to Summary; the real one is
`create-reports`.

## The CSV and the connector

The export is FedEx Billing Online "All columns": about 203 columns, charges as
up to 51 repeated `Air Waybill Charge Label` / `Air Waybill Charge Amount` pairs.
The connector's importer (`fedex-reporting-project/supabase/functions/_shared/fbo.ts`)
parses it and checks every row's charges against `Air Waybill Total Amount`.

Check a file before importing:

```bash
deno run --allow-read check.ts   # parseFbo(file): rows, invoices, dates, totals, mismatches
```

FedEx puts shipping and duties on separate invoices, so one export mixes
shipping rows (with a transportation charge) and duty-only rows. The connector
splits them per shipment.

Import: split files over about 1,000 rows (the Edge Function has a 2 s CPU
limit) into parts that each keep the header, then place them in Storage bucket
`fbo-uploads`; a 15-minute sweep imports them and logs to `fedex.fbo_imports`.
Re-imports are safe: rows upsert on (invoice number, tracking number).
The 2026-09-28 backfill (7,361 rows) was uploaded on 2026-09-29 with `fedex-weekly.py --file`.

## Open items

- Felippe's note "Dont give Jev 1password" is still open. Jev never reads the
  password, it only picks the 1Password entry. A view-only FBO user would narrow it.
- The one backfill mismatch: `274084090/874838548660`, charges 67.50 vs total
  241.41. Probably a charge label the importer does not map.
