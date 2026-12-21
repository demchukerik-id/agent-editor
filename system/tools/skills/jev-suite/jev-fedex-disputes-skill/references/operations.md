> This file contains operational rules and dated implementation/run notes.
> "Rules Erik gave" remains current, subject to later instructions from Erik.
> Only the old run counts, measurements, profile numbers and planned next steps
> are historical, not live state. Start with [SKILL.md](../SKILL.md) for the
> current entry points, paths, authorization, country pauses and completion checks.

# FedEx disputes: operational details and historical runs

Status 2026-09-20 15:10, Erik's estimate: about 80 % done. The full
weekly job now runs end to end: log in through 1Password, pick the
invoice, dispute every tracking ID that is not disputed yet, and record
the result in the Google Sheet. Both open Duty/Tax invoices are finished,
2-748-38493 at 156 of 156 tracking IDs and 2-748-05341 at 67 of 67, and
both are written into the sheet tab `2026-09-20`.

The run that earned the 80 %: 59 disputes on 2-748-05341, unattended,
59 filed, no failures, no re-plans, no intervention after the first two.

Next: stop FedEx recording the odd submit twice (3 duplicates in 225
disputes, see Duplicates below), see a real popup handled, and decide
what the weekly trigger is.

**Status 2026-10-05:** FedEx redesigned the Billing page and the first run
of the week broke in five places (next section). After the fixes, 149 of
149 disputes on 2-750-04563 went through with no failure, by FedEx's own
Shipments search instead of scrolling. Week total: 218 disputes on 4
invoices, tab `2026-10-05`. Planned next (Erik, 2026-10-05): plan and
confirm through FedEx's API instead of the page, then one weekly command.

## FedEx redesign fixes (2026-10-05)

Read this before debugging a stuck run. Each line: symptom, cause, fix.

1. **Country lookup dies at 5 s** (`CDP connection closed while awaiting
   Runtime.evaluate`). The Windows forwarder
   (`%LOCALAPPDATA%\chrome-debug-forwarder.py`, repo copy
   `browser-claude-bridge/windows/`) opened Chrome's socket with
   `create_connection(timeout=5)`, which also timed out every read: any
   awaited call longer than 5 s was cut. Fixed with
   `upstream.settimeout(None)`. Test: an awaited 45 s `setTimeout` promise
   returns.
2. **Row menu never opens** (`.fdx-c-dropdown__menu button ... never held`,
   `the element never settled under the pointer`). FedEx's new site header
   is fixed (~127 px); a row scrolled with `block: 'nearest'` ended at y=0
   under it and the click hit the header. `click_js real` now scrolls the
   page (not the list) when the point is covered.
3. **Wrong row filed** on a 174-row invoice: the virtual list re-rendered
   between measuring and clicking, and two disputes meant for 381061732373
   went to 381720533410. `fedex-dispute-one` no longer scrolls: it clears
   old searches, opens the Shipments search (the magnifier
   `.tabsNav.icon-search`; the box is 10 px wide until clicked, ~730 px
   after; FedEx only searches on real typing + Enter), types the tracking
   ID, and waits for exactly one row. Then a hard check: the form URL must
   be `/create-dispute/{invoice_digits}/{tracking_id}/` before anything is
   typed. Opening that URL directly does not work (FedEx redirects to the
   Billing home).
4. **"There were no results" / plan `no table after 20 s`.** Every search
   stays as a "SEARCHED <id>" pill in `sessionStorage.shipmentTableFilters`,
   across page loads, and pills are ANDed. Both FedEx playbooks now close
   SEARCHED pills first (click the `a` inside `.pill-close`).
5. **Double filing after a missed read-back.** FedEx can be slow to list a
   new dispute; the re-plan saw the ID as undisputed and retried it. The
   batch now never retries an ID whose run reached `SUBMIT DISPUTE`
   (`submitted-unconfirmed.txt`, `skipped.txt`); the final read-back shows
   whether it landed.
6. **First country lookup hangs** after a plan (seen 3 times, retry always
   worked). Each in-page request now aborts after 20 s and the whole call
   after 150 s instead of 600 s.

7. **Plan and confirm through FedEx's API** (same day, Erik's request).
   `engine/scripts/fedex-api.py plan` reads every shipment and every
   dispute of an invoice from the Billing API in the logged-in tab (~2 s,
   identical to the page plan on 2-750-51823 and 2-750-04563), and
   `fedex-api.py confirm` waits for the new dispute ID after a submit. The
   batch now opens the invoice once (`fedex-open-invoice`: login + invoice
   page + clear pills), plans and reads back through the API, and runs
   `fedex-dispute-one` with `--param confirm=api`, which skips the page
   read-back (Dispute activity) at the end. A missing confirm marks the ID
   submitted-unconfirmed, never retried. Tested without filing: a whole
   batch on 2-750-51823 in 10 s. The first real disputes through this path
   are the next weekly run; watch the first two `"dispute_id"` lines.

## The weekly command (2026-10-05)

`fedex-weekly-disputes` (`engine/scripts/fedex-weekly-disputes.py`, linked in
`~/.local/bin`) is the whole Monday job: the newest 40 invoices, every open
Duty/Tax one with a balance, plan through the API, `fedex-dispute-batch.sh`
per invoice that has undisputed parcels, a duplicate and unconfirmed check
from the API, the ledger tab named by the date (rebuilt on a same-day rerun,
read back and counted), a summary printed in the terminal and saved to `summary.txt`, and the Monday "FedEx duty disputes" calendar event turns ✓ green with a link to the tab (red ✗ only at the end of the day if no run passed; `run_calendar.py`). Run folder
`$JEV_TRACES/<date>-fedex-disputes/`, `summary.txt` inside (the invoice import uses `<date>-fedex-weekly/`).

- `fedex-weekly-disputes --dry-run` files nothing: it lists each invoice,
  how many parcels are undisputed, and what the country rules would file or
  skip. 23 s on 2026-10-05 (8 open Duty/Tax invoices, 1 parcel, skipped PL).
- Erik starts the real run (`! fedex-weekly-disputes`), or says "you run it
  yourself". It is not on a timer: Erik declined auto-run.
- Tested 2026-10-05: dry run end to end; the ledger step rebuilt tab
  2026-10-05 (218 rows, read back 218/218, duplicate marked). The filing
  path is the same batch as above; its first full run is the next Monday.

Who launches: Erik said "you run it yourself" on 2026-10-05; without that
sentence the auto-mode classifier blocks the agent from starting a batch.

## Speed (done 2026-09-20 03:15)

| run | before | after |
| --- | --- | --- |
| one dispute (21 steps, 10 Jev calls) | 32 s | 7.7 s |
| plan (open invoice, read Dispute activity) | 14.4 s | 2.4 s |
| read-back | 14.5 s | 5.1 s |

Jev itself was never the slow part (0.2 s per call). The runner used to
sleep a fixed 2 s after every step; now it polls the step's `done_if`
every 0.2 s (up to `done_wait`, default 8 s) and moves on the moment the
fact holds, falls back to a Jev verify only if it never holds, and sleeps
0.5 s only before a Jev-judged step with no fact of its own. JS waits poll
at 0.2 s. Same picks, same checks. One race surfaced and is fixed: the
read-back ran as soon as the Dispute activity header rendered, before its
rows had loaded, so both playbooks now wait for the rows (or NO RECORDS
LOADED) before reading. Verified: `jev-traces/2026-09-20-jev-fedex-speed1/`
(dispute 25630472, read-back raced) and `-speed2/` (dispute 25630496,
clean).

## Login rule: the Windows popup

**Erik's rule (2026-09-30): any Jev run that needs him to log in, or to unlock 1Password,
must send him the Windows popup. Never fail silently.**

- It is a Windows notification, "Jev needs you", with one button, **Open 1Password**, which
  opens the 1Password app so he can unlock it. Sent by `jev-notify`
  (`engine/scripts/jev-notify`, linked at `~/.local/bin/jev-notify`).
- `jev_run.py` does it for every playbook: when a run STOPs and the page is a sign-in page
  (or the STOP mentions 1Password), it sends the popup, at most once per 10 minutes per site.
  New playbooks get this for free. Do not add per-playbook code for it.
- **The bot that asked sees the unlock and carries on by itself.** After the popup, the runner
  waits (up to `JEV_LOGIN_WAIT`, 15 min by default): for a 1Password stop it polls
  `op-unlocked`, for a sign-in page it waits until the page is no longer a login page. Then it
  repeats the same step. Nobody has to re-run it.
- **Any agent or script can check 1Password**: `op-unlocked` prints `unlocked` or `locked`
  (exit 0 or 1), and `op-unlocked --wait 600` waits for the unlock. It reads a hidden
  1Password extension page, never vault text. While 1Password is locked, that check makes the
  1Password app show its "trying to unlock the browser extension" prompt, which is the
  prompt Erik types his password into.
- A wrapper that retries (like `fedex-weekly.py`) sets `JEV_NOTIFY_BY_CALLER=1`, so the runner
  stays quiet, and calls `jev-notify` itself with the retry time. While it waits for a
  1Password unlock it uses `op-unlocked --wait`, so it
  resumes the moment Erik unlocks.
- Never put a password or secret in the popup text. Jev still never types a password.
- Test: `jev-notify --test`. See `engine/scripts/jev-notify` for the options.

## Opening the tab in the right profile (2026-09-20 03:05)

`Target.createTarget` with a `browserContextId` only works for the
profile Chrome currently treats as its default context, and that flips
with the window Erik last used: at 00:30 it worked for the Work profile
and not the gmail one, at 03:00 the reverse, and a run died with "no open
window for the Chrome profile". The runner now identifies each context
and opens tabs with three tries: `createTarget`, then `window.open(url)`
run with a user gesture inside a page that already lives in that context
(this is what works when createTarget is refused), then reusing one of
the context's New Tab pages. The context-to-profile map is cached per
browser session in `~/.cache/jev/contexts.json` (0.1 s instead of up to
16 s of probing). The log says which way the tab was opened.

FedEx Billing Online, account 2027-4496-7, driven by `jev-browser/jev_run.py`
playbooks in the `erik@mymagichealer.com` profile of the chrome-debug Chrome.
Read `~/.agents/skills/jev/SKILL.md` first for how Jev and the runner work.

## Rules Erik gave (video 2026-09-19, `flow-from-video.md`)

1. Profile: always `--account erik@mymagichealer.com`. The chrome-debug
   Chrome runs two profiles in one process and a new tab lands in whichever
   window Erik last clicked unless the profile is chosen on purpose.
2. Login is 1Password. When logged out, any billing URL redirects to
   `fedex.com/secure-login/en-ca/#/credentials` (input#username labelled
   "User ID", input#password labelled "Password", button LOG IN). Jev
   picks "User ID", the runner gives it a trusted click, then ArrowDown and
   Enter select 1Password's suggestion (FedEx, erik@mymagichealer.com):
   1Password fills both fields and submits on its own, about 2 s. If the
   fields stay empty for 12 s the run stops. LOG IN is clicked only if the
   page is still on the login after the fill. Never type a password.
   Verified 2026-09-20 00:52 (`jev-traces/2026-09-20-jev-fedex-login/`):
   whole run 16.4 s, 2 Jev calls, User ID picked at 0.99.
3. Only Duty/Tax invoices matter. Transportation invoices are skipped.
4. "Last N invoices" means the first N rows of the Invoices table as FedEx
   sorts it (newest invoice date first). Erik says N in the request (10 or 7).
5. Inside an invoice, every tracking ID in Shipments must be captured:
   the count must equal the N in "Viewing X of N". FedEx skips rows when
   the list is scrolled fast, so the set of unique IDs is checked against N,
   and the search (magnifier next to VIEWS) finds a single ID when needed.
6. Dispute activity (under Payments and charges) lists what is already
   disputed: columns DISPUTE ID, DISPUTE REASON, DATE, NAME, AIR WAYBILL
   NUMBER. Air waybill number is the tracking ID. "NO RECORDS LOADED" means
   nothing disputed yet.
7. An invoice page that is still loading after about two minutes is
   skipped, and the skip is reported.
8. A dispute is filed per tracking ID: row's three-dot menu, Dispute, then
   Dispute type "Incorrect charge", Dispute reason "Duty/Tax", Additional
   dispute comments **chosen by the parcel's recipient country** (approved by
   Harkirat and Erik 2026-10-02), then SUBMIT DISPUTE. Dispute amount stays
   as prefilled (the balance due). The texts live in
   `engine/playbooks/fedex-dispute-comments.json`:

   | Recipient country | Comment key | Text starts |
   | --- | --- | --- |
   | US, MX | CUSMA | `Reason for dispute- Products are CUSMA compliant. COO is Canada. FTN CCP 10221998 / PWDBW 7702060 Database and USMCA on file.` |
   | GB | CUKTCA (**paused**) | `Reason for dispute- Products qualify for preferential tariff treatment under CUKTCA (Canada-UK Trade Continuity Agreement). COO is Canada. Origin statement on file.` |
   | the 27 EU members (DE, DK, FR, NL, IE, IT, ...) | CETA (**paused**) | `Reason for dispute- Products qualify for preferential tariff treatment under CETA (Canada-EU agreement). COO is Canada. Origin statement on file.` |
   | anything else (AU, CH, NO, NZ, CA, ...) | none | **not filed**, listed in `skipped-country.txt` for review |

   Why: FedEx rejected `382172049160` (GB) and `382171942634` (DE) on
   2-749-48660 because CUSMA only covers Canada to US/Mexico. Never fall back
   to CUSMA for a country that is not in the file. To cover a new country,
   add one line to `countries` (and a new entry in `comments` if it needs its
   own text). How the country is read: "Destination country" below.

   **UK and EU are paused (2026-10-02).** Both texts say "Origin statement on
   file", and MMH has none yet (Harkirat, 2026-10-02). Both agreements only
   cover goods made in Canada: the Salve qualifies, the Witch Hazel (made in
   the USA) never does. The `paused` block in the comments file makes the
   planner skip GB and EU parcels with that reason, and `--comment` refuses
   them. Harkirat is asking FedEx what they need on file. To turn them back on:
   an origin statement exists (exporter's sentence on the commercial invoice
   with MMH's CRA Business Number, may cover 12 months, may be made after
   export within 2 years of import), a check that the parcel holds only
   Canadian-made products, then delete the key from `paused`. The UK key was
   renamed CUKFTA -> CUKTCA, the official short name; the two disputes filed
   on 2026-10-02 carry the old name.
9. The ledger is the Google Sheet "2026_Logistics_FedExDutyDisputes_Vol1" (renamed 2026-10-02 from "2026_FedEx Disputes_Vol 1" to the `2026_<Department>_<Name>` standard; Operations drive › FedEx Duties & Taxes Invoice Disputes; a new file in the sequence is `..._Vol2`)
   (`docs.google.com/spreadsheets/d/10nUZPvYcm0XN-DFQnpXQZS23t6ROfE6PgpNRtPGp370`),
   one tab per date, columns Tracking ID, Ship Date, Service, Charge Type,
   Payor, Amount, Ship Status, Match, Dispute ID, Dispute Reason, Dispute
   Date, Filed By, Destination, Outcome (M and N since 2026-10-02), with a
   green header row per invoice
   ("Invoice 2-747-51341 (2) — 50 shipments · 0 already disputed · 50 queued · 0 missed").

## Playbooks (in `$JEV_HOME/playbooks/`)

| playbook | params | what |
| --- | --- | --- |
| `fedex-invoices-last-n` | `n`, `out` | log in if needed, open the Invoices page, wait for the table, write the newest N rows to `out` (JSON). Rows are read by the runner and never sent to Jev. |
| `fedex-invoice-dispute-activity` | `invoice_number` (dashed, as shown, e.g. 2-748-38493), `out` | log in if needed, open Invoices, Jev clicks that invoice number (scope `table`, `include_lists`, so Jev sees the first rows' buttons: KebabMenu, expanded-button, the invoice number, Available), wait for Shipments, Jev expands Dispute activity unless it is already open, the runner writes the dispute rows (dispute_id, reason, date, name, tracking_id), the shipment counts, status and balance to `out`. Verified 2026-09-20 01:07: 14.5 s, 3 Jev calls, picks 1.000, found 2 disputes on 2-748-38493 (50 of 156 shipments loaded). "First invoice" means row 1 of `fedex-invoices-last-n`'s output. |
| `fedex-dispute-one` | `invoice_digits` (invoice number without dashes), `tracking_id`, `comment`, `out` | one dispute on one tracking ID from the invoice details page (since 2026-10-05 the row is found with FedEx's Shipments search, and the form URL is checked against the tracking ID before anything is typed), dispute ID read back from Dispute activity into `out`. Every run files a real dispute: run it only when Erik names the invoice and tracking ID, and run it yourself through `! <run.sh>` because the auto-mode classifier refuses to let the agent launch it. Verified 2026-09-20 00:32: 33.2 s wall, 11 Jev calls, picks 0.91 to 1.000, dispute 25630235 on 383506747909. |

Run:

```bash
cd "${JEV_HOME:-$HOME/agent-editor/tools/skills/jev-suite/jev-engine}"
D="${JEV_TRACES:-$HOME/jev-traces}/<date>-jev-fedex-<slug>"; mkdir -p "$D"
python3 jev_run.py fedex-invoices-last-n --account erik@mymagichealer.com \
  --param n=10 --param "out=$D/invoices.json" 2>&1 | tee "$D/run.log"
```

The log's first lines say `profile: Profile 3 (erik@mymagichealer.com)` and
`tab is visible`. Anything else, stop and read the jev skill's hidden-tab
and profile notes.

Verified 2026-09-20 00:08: 8.2 s wall, 1 Jev call (it verified the Invoices
page at 0.86 from the navigation labels alone), 10 rows identical to the
browser agent's list. The first attempt stopped because Jev was asked to
confirm "the table has rows" while private mode hides rows from it (0.51);
JS waits are now settled by the runner and never sent to Jev. The login
steps were skipped in that run; the logged-out run of 00:52 verified them.

Run (the comment comes from the recipient country, rule 8; look it up
first with the invoice open in the attached tab):

```bash
D="${JEV_TRACES:-$HOME/jev-traces}/<date>-jev-fedex-dispute"; mkdir -p "$D"
echo 383506747909 > "$D/ids.txt"
python3 scripts/fedex-countries.py --tab <tab id> --invoice 274838493 --ids "$D/ids.txt" --out "$D/countries.json"
COMMENT=$(python3 scripts/fedex-countries.py --comment 383506747909 --out "$D/countries.json") || { echo "no comment for this country, do not file"; exit 1; }
python3 jev_run.py fedex-dispute-one --account erik@mymagichealer.com --attach <tab id> \
  --param invoice_digits=274838493 --param tracking_id=383506747909 \
  --param "comment=$COMMENT" --param "out=$D/dispute.json" 2>&1 | tee "$D/run.log"
```

What each side does: the runner waits for Shipments, checks the tracking ID
is among the loaded rows, clicks that row's "extra options" button itself
(every row's kebab has the same label, Jev cannot tell them apart). Jev
picks Dispute, Select, Incorrect charge, Select, Duty/Tax, the comments box
and SUBMIT DISPUTE, and verifies the menu and the two lists. The runner
settles the steps that have a DOM fact (form url, the dependent field
appearing, the textarea, the toast plus url change) so a borderline Jev
score never re-clicks Submit. Then Jev expands Dispute activity and the
runner reads the row for the tracking ID. Steps run 2.0 to 3.3 s each.
The read-back matches only 5-column rows (DISPUTE ID, DISPUTE REASON,
DATE, NAME, AIR WAYBILL NUMBER) whose last cell is the tracking ID. The
first version matched any 7-to-9-digit cell in a row holding the tracking
ID and returned the Shipments row's METER value (262366054) instead of the
dispute ID, caught on the verified run.

Reference run: `jev-traces/2026-09-20-jev-fedex-dispute/run.log`, result
`dispute.json`: {"tracking_id": "383506747909", "dispute_id": "25630235"}.

## Disputing many tracking IDs on one invoice (verified 2026-09-20)

`jev-browser/scripts/fedex-dispute-batch.sh <invoice_number> <invoice_digits> <target|+N|all> <out_dir>`
(with `scripts/fedex-plan.py`) is the reusable form; the first version was
`jev-traces/2026-09-20-jev-fedex-batch20/run-batch.sh`. Steps:

1. Plan: `fedex-invoice-dispute-activity` on the invoice gives the loaded
   shipment IDs and the disputes already there; `plan.py` picks enough
   undisputed IDs (from the first 50 loaded rows) to reach the target
   count.
2. Loop: `fedex-dispute-one --attach <the plan run's tab>` per ID, in the
   same tab. After each submit FedEx returns to Invoice Details with the
   list reset to the first 50 rows, so the next run finds its row at once.
   `set -o pipefail` and a `|| break` stop the batch at the first failed
   step, so a stuck form is never clicked past.
3. Read back: `fedex-invoice-dispute-activity` again, print every row.

Result: 19 disputes in 10 minutes on 2-748-38493, 31.5 to 32.8 s each, no
stop, every Jev pick 0.91 or higher. Second run, 02:25: 3 disputes on
2-748-05341 (the second open Duty/Tax invoice, 67 shipments, Dispute
activity empty before), no stop. Third run, 02:45, from a logged-out
session: the plan run logged in through 1Password on its own (User ID
picked at 0.99, fill and submit by 1Password), found the 22 existing
disputes on 2-748-38493 and filed 3 more (25630456, 25630459, 25630460),
no stop. The whole chain from logged out to read-back is verified. "Second available invoice" was read as
the second row that is Duty/Tax and Open; closed $0.00 invoices and
Transportation rows are skipped. Erik launches the script himself (`! nohup bash
run-batch.sh > batch.log 2>&1 &`) and the agent watches `batch.log`.

Two batch-only failures, both fixed in the runner and playbook:

- The row menu (kebab, aria-label "extra options") is a single
  `ul.fdx-c-dropdown__menu` FedEx keeps outside the table rows
  (`div.fdx-u-position--absolute` inside `app-shipment-table`), 0x0 until
  opened. A "menu inside this row" check can never hold. The kebab step
  gets a trusted mouse click, proves the menu by a visible "Dispute"
  button anywhere in that element (polls 3 s, re-clicks once, stops with a
  clear error), and the Dispute pick is scoped to the visible menu.
- Before that, Jev had passed a closed menu at 0.60 because nothing in
  its element list showed the menu either way. A step whose outcome is
  invisible to Jev gets a `done_if` DOM fact, never a Jev verify.
- Scopes resolve to the first visible match, since FedEx leaves closed
  menu shells in the DOM.

## Destination country (2026-10-02)

`engine/scripts/fedex-countries.py` reads every candidate's recipient
country in one pass, read-only, right after the plan and before anything is
filed. The batch script runs it inside `plan()`, so re-plans are covered too,
and passes each ID its own `--param comment=`.

- It runs in the plan run's tab (logged in, on Invoice Details) and calls the
  two FedEx Billing APIs the page itself uses, with the page's own session
  token (`sessionStorage.cbs_apif_token`, never printed or saved):
  `POST api.fedex.com/bill/v1/invoices/shipments/retrieve` once (every
  shipment with its `revItemId`, all of them in one answer, no 50-row pages),
  then `.../shipments/summaries/retrieve` per ID, 6 at a time, for
  `billingInformation.recipientAddress.address.countryCode`. Each answer must
  echo the tracking ID asked for, a failed call is retried once, and an ID
  with no answer is skipped. Measured: 174 shipments in 30 s, 12 in 3.3 s.
- `invoiceId` comes from the page URL; a page opened by invoice number alone
  has none, so the script gets it from `invoices/summaries/retrieve`. The URL
  also drops `accountNo` after an in-page move to another invoice, so the
  account defaults to 202744967.
- Output: `countries.json` (`{tracking id: {country, rule, why}}`),
  `candidates.txt` rewritten to the IDs that can be filed,
  `skipped-country.txt` (ID, country, reason) for the rest.
- `fedex-invoice-dispute-activity` now opens the invoice by its URL as the
  start page (new param `invoice_digits`, like `fedex-dispute-one`). It used
  to scroll the Invoices list, which only shows Open and Past Due, so an
  invoice that is "Open in Dispute" or Closed was never found (stopped the
  2-749-48660 test at step 7, 2026-10-02). Its table wait now checks real
  Shipments rows, not just the "Viewing X OF N" text.
- `fedex-dispute-one` reads back the **highest** dispute ID for the tracking
  ID (`all_ids_for_tracking` lists the rest): an ID disputed before has
  several rows, and the first one is the old dispute.
- Its step 21 now waits for a Dispute activity row for the tracking ID dated
  **today**, closing and reopening the section every 6 s to refetch: right
  after a submit FedEx can still return only the older rows. First test
  (2026-10-02, `jev-traces/2026-10-02-fedex-country-test/`): GB
  382172049160 -> CUKFTA, dispute 25931941; DE 382171942634 -> CETA,
  dispute 25931948. The saved comment was checked in FedEx's own dispute
  record (`bill/v1/invoices/activities/retrieve`, field `comments`).
- Do not read the country by opening shipment-details URLs: FedEx ignores the
  `trackingId` in the URL (even after a reload) and keeps showing the
  previous shipment, so the wrong parcel's country would be read. The
  "Shipment X of N" arrows have the same problem for the Charges section.
- `isShipmentInDipute` in the shipment list stayed false on 12 IDs that
  Dispute activity lists as disputed, so the duplicate check stays on
  Dispute activity.
- Where else the country shows, for a person checking by hand: the
  shipment-details page (click the tracking ID; last line of "Recipient
  information", a 2-letter code), and REPORTING > Create report > Tracking ID
  ("Recipient Address Country/Territory"). Not in the Shipments table, EDIT
  COLUMNS, the Shipments search or the Dispute form (browser agent check,
  2026-10-02).

## Whole invoice: every undisputed tracking ID (2026-09-20 05:20)

`fedex-dispute-batch.sh ... all <out_dir>` disputes everything on the
invoice that Dispute activity does not list yet. What changed for it:

- The plan run now scrolls the whole Shipments list (`scroll_load` step,
  `sweep: true`) and hands every tracking ID to `fedex-plan.py`, so
  `all` = all loaded IDs minus the disputed ones. Verified: 156 of 156
  IDs on 2-748-38493 in a fresh tab, 27 s.
- `fedex-dispute-one` scrolls to its row before the kebab click
  (`scroll_load` with `step: 100`, until the row sits inside the visible
  part of the list), so rows past the first 50 work.
- A failed dispute is never retried blind (that could file twice): the
  script re-reads Dispute activity, drops what is disputed by now, and
  goes on with the rest. Three failures in a row stop it.
- Both FedEx playbooks run with `"popups": true`: before every step the
  runner looks for a visible dialog (`[role=dialog]`, `[aria-modal]`,
  `.fdx-c-modal`, modal/overlay classes) and asks Jev for the control
  that only closes it (Escape if Jev is unsure). Written, not yet seen
  firing: FedEx showed no popup in any run so far.
- The launch that worked: the agent ran the script itself with
  `nohup bash scripts/fedex-dispute-batch.sh 2-748-38493 274838493 all "$B" > "$B/batch.log" 2>&1 &`,
  watched `batch.log` until the fifth `"dispute_id"` (`grep -m5`), then
  left it alone, as Erik asked. First five: 25630922, 25630924,
  25630926, 25630927, 25630928, 10.8 to 14.3 s each. Run folder
  `jev-traces/2026-09-20-jev-fedex-whole-38493/` (attempt1 and attempt2
  are the runs that failed before the fixes below, 0 filed).

Invoice 2-748-38493 is fully disputed as of 2026-09-20 08:10: 156 of 156
tracking IDs, 158 dispute rows. Two IDs carry two disputes each
(383304284393 -> 25631034 and 25631035, 383425297041 -> 25631136 and
25631137). Both came from single runs that reported one submit, so FedEx
recorded the submit twice; the batch never asked for them twice. Watch
for it and cancel the extra dispute by hand.

### Reaching rows past ~115 (2026-09-20 07:30)

The viewport's spacer is 1560 px for 156 rows, so CDK assumes 10 px per
row while they render at 51 px. Two consequences, both of which stopped
the first whole-invoice run at 97 of 128:

- A row moves ~5 px for every px of scroll, so it sits inside the visible
  box for only ~70 px of the scroll range and is in the DOM at all for
  only ~340 px. Blind stepping misses it, and testing the condition in
  the same tick as the scroll tests a layout Angular has not rendered yet.
- The step `scroll_to_row` (runner) does it by measurement instead:
  `container`, `row` (JS for the element), `id` (a param name, looked up
  in `window.__jevSeenIds` for the row's index). It reads the assumed row
  size off the spacer, jumps to `(index - 3) * that`, then corrects using
  the ratio it measures on the page. `fedex-dispute-one` runs
  `scroll_load` (sweep, to fill the index) then `scroll_to_row`.

With that, the last 31 IDs went in at 19 to 27 s each.

The Shipments list is an Angular CDK virtual scroll, and that broke four
things in one afternoon (all fixed in `jev_run.py` and the playbooks):

1. Only ~60 rows exist in the DOM at a time. `tbody tr` counts and
   "is the row in the DOM" checks say nothing about the whole list. IDs
   are harvested into `window.__jevSeenIds` on every scroll pass.
2. The viewport's row size is wrong (it assumes ~27 px, rows are ~54 px),
   so `scrollIntoView({block: 'center'})` on a row moves the viewport past
   the rendered range and the row leaves the DOM 0.4 s later. The click
   went to another row's kebab. Now: scroll the viewport in 100 px steps
   until the row's box is inside the viewport's box (below the sticky
   header), then click with `block: 'nearest'`, re-finding the element by
   the step's JS each time (never by a mark: nodes get recycled) and
   hit-testing the point before the mouse events.
3. The next chunk of 50 arrives a few seconds after the bottom is reached,
   sometimes only after a nudge (scroll up 120 px). Stall budget is 15 s
   of no progress, not 8 polls. Rows that render while a chunk is loading
   get skipped (rows 114 to 145 were missed once), so the plan run sweeps
   the finished list once more from the top.
4. A list left at the bottom by the previous run never shows a row above
   the fold when you only scroll down, so `scroll_load` starts by
   scrolling to the top when its condition does not hold yet.

Two more runner fixes from the same afternoon: `{param}` placeholders are
now substituted in `until`, `done_if` and `skip_if` (the dispute row's
condition had a literal `{tracking_id}` in it), and a hidden tab is
brought to the front before the run (a background tab rendered the
Invoices page too slowly and Jev scored it 0.58). The goto-invoices step
proves itself by URL plus rows instead of a Jev verify.

## Recording into the weekly Google Sheet (2026-09-20)

**New design from tab 2026-09-28 on (Erik, 2026-10-02).** One tab per week in
the MMH sheet design code (`references/sheet-design-code.md`, read from the
API registry, Composio Access and Thermostat sheets), same ledger colours:
title bar, one-line subtitle, header row, one green group row per invoice
(links to the invoice), then 9 columns in three zones: TRACKING ID, SHIPPED,
AMOUNT | COUNTRY, AGREEMENT, REASON SENT TO FEDEX | DISPUTE ID, FILED,
OUTCOME. Columns that never vary (Express, DT, Shipper, Open, Duty/Tax, filed
by Erik) live in the subtitle. Data comes from FedEx's own records, including
the exact comment FedEx saved. Get the rows with
`engine/scripts/fedex-ledger-source.py '["<invoice>", ...]' <yyyy-mm-dd> rows.json`
(today's disputes only, from FedEx's Billing API in the logged-in jev tab). Build it with
`engine/scripts/fedex-ledger-tab.py` and apply the body in one
`composio proxy ... :batchUpdate` call (the script's docstring has the
commands). Rejected disputes grey their row, re-filings show green.
The 12/14-column notes below describe the older tabs.

Sheet `2026_Logistics_FedExDutyDisputes_Vol1`, id
`10nUZPvYcm0XN-DFQnpXQZS23t6ROfE6PgpNRtPGp370`, one tab per week named by
date (2026-09-14, 2026-09-20). Columns A to N: Tracking ID, Ship Date,
Service, Charge Type, Payor, Amount, Ship Status, Match, Dispute ID,
Dispute Reason, Dispute Date, Filed By, Destination, Outcome. M and N were
added on 2026-10-02 (tabs before 2026-09-28 have only A to L): Destination
is the recipient country from `countries.json`, Outcome is filled by hand
when FedEx answers (e.g. "Rejected 2026-09-30: CUSMA not valid for GB,
CUKFTA applies", the first two, on tab 2026-09-28 rows 3 and 4). IDs not
filed because their country has no comment get a "skipped_country" row,
Match "SKIPPED: no comment for AU". Each invoice starts with a green
bold row: `Invoice <number>  —  N shipments  ·  N disputed  ·  N no
charge  ·  N missed`.

Who does what: Jev files the disputes, because FedEx has no API. The
sheet is written with the Composio Google Sheets tools on the
**erik@mymagichealer.com** account (the older note that only the personal
account was connected is out of date). Do not drive Sheets through the
browser: its grid is a canvas, so values cannot be read back, and a
mis-aimed paste lands on whichever tab is active. That happened once on
2026-09-20 and overwrote two header cells.

Steps:

1. `fedex-invoice-dispute-activity` per invoice. Its extract now carries
   `shipment_rows`, every column of every shipment row, harvested while
   the rows pass through the DOM during the scroll sweep. That is where
   Ship Date, Service, Charge Type, Payor, Amount and Ship Status come
   from; the dispute columns come from Dispute activity.
2. `scripts/fedex-sheet-rows.py [--date=MM/DD/YYYY] <activity.json> ...`
   builds one block per invoice, ready for the sheet.
3. `GOOGLESHEETS_ADD_SHEET` (14 columns, 1 frozen row), then
   `GOOGLESHEETS_BATCH_UPDATE` in chunks of about 60 rows with
   `value_input_option: RAW` so tracking IDs stay text, then
   `GOOGLESHEETS_FORMAT_CELL` per range: header `#fce5cd` bold, invoice
   rows `#b7e1cd` bold, A to G `#fdead1`, H `#d9ead3`, I to N `#e9e2f3`.
4. Column widths, copied from the previous tab and widened where the text
   is longer: 130, 105, 95, 95, 80, 90, 115, 150, 110, 140, 115, 120, 100, 380 px
   via `GOOGLESHEETS_UPDATE_DIMENSION_PROPERTIES`, one call per column.
5. Read the boundaries back with `GOOGLESHEETS_BATCH_GET`.

Two things Erik corrected on the first tab (2026-09-20):

- **Always pass `background_color`.** `GOOGLESHEETS_FORMAT_CELL` defaults
  the background to grey (0.9, 0.9, 0.9), so a call that only sets text
  properties wipes the colour underneath. That greyed the whole tracking
  column.
- The tracking column is plain black text, no blue, no underline. The
  green invoice row carries a link to its invoice
  (`invoice-details?...invoiceNumber=<digits>`) with
  `hyperlink_display_type: PLAIN_TEXT`, so it links without looking like
  a hyperlink.

When an invoice is disputed further later in the same day, rewrite its
whole block in place from a fresh read-back rather than appending a
second block for the same invoice.

First run: tab `2026-09-20`, 169 rows, invoice 2-748-38493 (158 dispute
rows) and 2-748-05341 (8).

## Watching a run (Erik, 2026-09-20)

Do not sit in a poll loop over the batch log. Check the first dispute or
two, then wait on the process itself and pick the job back up when it
exits: `nohup bash scripts/fedex-dispute-batch.sh ... &`, keep the pid,
then use the bounded watcher under "Before a batch" below. Polling
costs Erik tokens and keeps the agent busy when it could be doing
something else, and he treats the unattended run as the test of whether
Jev is reliable. Record the sheet after the run finishes, not during.

## Before a batch, and what can stop one (MMH-012, 2026-09-21)

First run on the second machine, invoices 2-747-89255 (121 shipments)
and 2-747-72927 (75). Everything below was hit on that run. Check this
list before you debug from scratch.

Before launching:

1. **Paths.** Use `$JEV_HOME` (normally `~/agent-editor/tools/skills/jev-suite/jev-engine`) and
   `$JEV_TRACES` (normally `~/projects/mmh/jev-traces`); confirm both exist on this host.
   `fedex-dispute-batch.sh` already reads `$JEV_HOME`.
2. **Profile.** `--account erik@mymagichealer.com` resolves by email, so
   the directory name does not matter (`Profile 3` on the main machine,
   `Profile 5` on MMH-012). The run log's first line shows which one.
3. **Is there anything left to dispute?** "First available invoice" means
   the first Open Duty/Tax row that still has undisputed tracking IDs. On
   2026-09-21 the first Open Duty/Tax row was 2-748-38493, already 156 of
   156. Run `fedex-invoice-dispute-activity` first and count
   `shipments_loaded_ids` minus the `rows` tracking IDs.
4. **Who launches.** The auto-mode classifier refuses to let the agent
   start `fedex-dispute-batch.sh` (Real-World Transactions), and it also
   refused a launcher file written for it. It went through once Erik said
   in chat "you run it yourself". Without that sentence, give Erik the
   one-line `!` command and do not look for another way around the
   refusal.
5. **1Password in a fresh profile.** The first login run in a new Chrome
   profile stopped at step 1 ("target element vanished") and then at step
   4 (fields never filled, 12 s). Once Erik had unlocked 1Password in that
   profile's window, the same run logged in in 16 s. Ask Erik to unlock
   1Password, do not retry blind.

Launch from the installed engine, retaining the real chain PID and exit code.
Use a fresh run directory so an old exit-code cannot satisfy the watcher.
Quote paths and pass values as arguments, not interpolated shell code:

```bash
mkdir -p "${JEV_TRACES:-$HOME/jev-traces}"
R=$(mktemp -d "${JEV_TRACES:-$HOME/jev-traces}/$(date +%F)-jev-fedex-whole-XXXXXX")
S="${JEV_HOME:-$HOME/agent-editor/tools/skills/jev-suite/jev-engine}/scripts/fedex-dispute-batch.sh"
setsid nohup bash -c '
  echo "$$" > "$1/chain.pid"
  bash "$2" "$3" "$4" all "$1/invoice" > "$1/invoice.log" 2>&1
  rc=$?
  printf "%s\n" "$rc" > "$1/exit-code"
' _ "$R" "$S" '<invoice>' '<digits>' >/dev/null 2>&1 </dev/null &
```

Use the tool's running-process notification when available. For a detached run,
start one bounded background watcher (four hours matches the weekly wrapper's
batch timeout). Do other work while it waits and give progress updates:

```bash
deadline=$((SECONDS + 4 * 3600))
while [[ ! -s "$R/exit-code" && $SECONDS -lt $deadline ]]; do sleep 20; done
if [[ -s "$R/exit-code" ]]; then
  cat "$R/exit-code"
else
  echo "Watch deadline reached; inspect the chain and run artifacts before any retry."
fi
```

A deadline ends observation, not the job. Do not launch a second batch because the
watch timed out. A zero exit code still needs FedEx read-back and ledger counts.

What stopped the runs, and what handles it now:

| symptom in the log | cause | handled by |
| --- | --- | --- |
| `STOP at step 9: could not bring the row inside ... after 40 moves`, every invoice, first ID | row 1 of the list sits right under the 50 px header; `scroll_to_row` wanted it 8 px lower, which the list cannot scroll to | fixed in `jev_run.py`: a row whose top is at or below the header's bottom edge counts as inside |
| the same STOP now and then on rows 9, 11, 14, 24, often `visibility=hidden` and no `found` in the last measurement | the batch tab went to the background (Erik opened another tab in the same Chrome window) and a hidden tab does not redraw the virtual list, so the row never renders | `scroll_to_row` brings the tab to the front whenever it reads `hidden`. The message carries `visibility`, `ratio` and the last measurement. `fedex-dispute-batch.sh` skips an ID after its second failure (`skipped.txt`, printed at the end) and goes on. Rerun `all` later for the skipped ones. Tell Erik not to use the batch's window while it runs: open side panels and other work in the other profile's window |
| the same STOP on the same rows every run, `visibility=visible`, no `found` (2-747-89255 rows 15 and 16) | the row moves 1 px per px until the list re-renders near scrollTop 200, is inside the box only from ~200 to ~340, and is gone from the DOM at 383. The measured-ratio jump (1.96) landed on 383 every time | `scroll_to_row` falls back to a sweep from the top in 30 px steps when the fast seek misses (logs `fast seek missed the row, sweeping`). Verified: row 15 disputed as 25660027 on the first try |
| batch goes straight from a dispute to `=== READ BACK ===` with IDs still in `candidates.txt`, no failure line | a child process read the loop's stdin (the candidates file): `powershell.exe` from the quiet restore swallowed the other 41 IDs | the dispute runner gets `< /dev/null` in the batch and the restore passes `stdin=DEVNULL`. Any new command inside that `while read` loop needs the same |
| a row whose in-view window is ~5 px (2-747-89255 `383364606123`, row 24) | the list re-renders just past it | the sweep steps 2 px while the row is in the DOM. That row still failed, so it is left for a hand dispute |
| `click_js: location.href.includes('invoiceNumber=...') never held` on the Invoices list, row found and in view | two things stopped FedEx's invoice link from opening: the step's lookup called `scrollIntoView({block:'center'})`, which re-rendered the virtual list and recycled the node, and the synthetic pointer/mouse down/up sequence before `click()` | the lookup no longer scrolls, and the click step uses `plain: true` (bare `element.click()`). Verified 2026-09-28: 2-748-85206 and 2-748-71382 opened first try and 135 disputes followed |
| every dispute of a batch fails at the row menu (`.fdx-c-dropdown__menu button ... never held`), log shows `tab is hidden` and `unhide  no minimized window` | the saved jev tab sat in Erik's own window behind his tabs, so it was a background tab (hidden but not minimized) and FedEx never drew the menu (2026-09-30) | `reuse_jev_tab` only reuses the jev tab when it is alone in its window, else a fresh jev window is opened (`jev tab shares its window with N other tab(s)`). Verified: the 23 failed disputes on 2-749-88185 and 2-749-69596 all filed after the fix |
| an invoice that still will not open from the list | a row far down (row 15+) can time out in the in-view step | open the invoice by its saved URL (any earlier read-back's `url`, which carries `invoiceId`) with `Page.navigate` on the jev tab, then `fedex-dispute-one --attach` that tab |
| `STOP at step 11: scrolling stalled at 50 of 121 rows` in a plan, then `RE-PLAN FAILED, batch stopped` | FedEx did not load the second chunk of 50 | `plan_retry`: one more plan after 10 s before the batch stops |
| `ConnectionError: CDP client not connected` in `dismiss_popup`, same ID 3 times | the tab's socket closed between two commands | `jev_agent.ev` reconnects and resends. Only for this error, which is raised before sending. A socket lost while awaiting a reply still stops the run, because that command may have run |

### Runs stay out of Erik's way (2026-09-21, Erik's request)

All three FedEx playbooks carry `"own_window": true`. The runner opens the
first tab with `Target.createTarget {newWindow: true, background: true}`,
so a batch runs in a separate Chrome window of the erik@mymagichealer.com
profile and never switches the window Erik is using. Every later dispute
`--attach`es to that tab. "Bring to front" (used when the tab goes hidden)
then only switches tabs inside that window. The flag is per playbook, so other jev skills keep their old behaviour.

Three more pieces were needed before it stopped popping up (all verified
2026-09-21 14:31: jev window minimized before the run, 72 foreground
samples over 15 s, a FedEx window in front in 0 of them, 121 of 121
loaded, all steps passed):

1. **The bridge Chrome must run with**
   `--disable-features=CalculateNativeWinOcclusion --disable-backgrounding-occluded-windows`.
   Without them a window covered by other windows counts as hidden, stops
   drawing, and the runner had to raise it. All five launchers carry the
   flags (`bridge-profiles.cmd`, `scripts/bridge-profiles`, `bridge-ready`,
   `bridge-up`). Check with the chrome-debug process command line; a Chrome
   started before 2026-09-21 14:25 needs one restart.
2. **One jev window, reused.** Chrome raises a new window for ~0.3 s even
   with `background: true`, so the first own_window run creates it and
   records its tab in `~/.cache/jev/jev-window.json`; later runs navigate
   that tab (`tab via reused the jev window`). The batch no longer closes
   its tab.
3. **Never Page.bringToFront in own_window runs.** The only way the page is
   hidden now is a minimized jev window, and bringToFront restores it by
   activating it. `unhide()` runs `engine/scripts/win-unminimize-quiet.ps1`,
   which restores it with `ShowWindow(SW_SHOWNOACTIVATE)` and sends it to
   the back (`unhide  restored without focus: 0x...` in the log).

Erik can minimize the jev window, cover it, or leave it on the other
monitor. Closing it only costs one ~0.3 s flash on the next run.

Login in that background window: ArrowDown+Enter never reaches 1Password's
menu without window focus, so the login is one `op_fill` step
(`field #username`, `password #password`, `entry FedEx`), which clicks
the entry inside 1Password's own frame. Verified logged out to invoice
list in 17 s, all 7 steps, focus unchanged.

The plan's list load (`scrolling stalled at 50 of N`) failed twice in a
row 10 s apart and then worked minutes later, and a direct scroll to the
bottom loaded 121 of 121 in the same window, so it is transient on
FedEx's side. `plan_retry` makes three tries, 30 s apart.

None of these failures submitted anything. Every one stopped before
SUBMIT DISPUTE, the re-plan re-read Dispute activity each time, and the
read-backs showed no duplicate dispute IDs. Three failures in a row still
stop the batch, so a fault that hits every row is caught.

## Duplicates (open problem)

Three tracking IDs out of 225 disputes carry two dispute IDs each:
383304284393 (25631034, 25631035), 383425297041 (25631136, 25631137) and
383460768636 (25633632, 25633633). Each came from a single run that
reported one submit and returned one ID, so FedEx recorded the submission
twice; the batch never asked twice, and the re-plan after a failure
always re-reads Dispute activity first. The extra disputes have to be
cancelled by hand, and the rows stay in the sheet so they are visible.

Found later: 383340269987 (25665699, 25665700, 2026-09-21, same cause) and
381720533410 (25992173, 25992212, 2026-10-05): the second one was a
wrong-row filing, fixed by the search method (fix 3 above). Both extras
(25665700, 25992212) were waiting for Erik to cancel on 2026-10-05.

## Privacy

Invoice numbers, amounts and tracking IDs are Erik's business data. The
playbooks run `private: true` and the runner drops table body rows from
what Jev sees, so Jev only ever gets navigation labels (INVOICES, User ID,
SUBMIT DISPUTE) and page facts (title, url). Extraction happens in the page
and is written to disk by the runner. Erik authorized this on 2026-09-19.

## DOM facts (verified 2026-09-19)

- Invoices page: `https://www.fedex.com/online/billing/cbs/invoices`, title
  "Account Summary | FedEx". A plain `<table class="fdx-c-table">` inside a
  `cdk-virtual-scroll-viewport` (Angular CDK): 64 rows in the DOM for the
  default view (filters INVOICE STATUS: OPEN, INVOICE STATUS: PAST DUE, +1).
  Header cells: ACCOUNT NUMBER, INVOICE NUMBER, DUE DATE, INVOICE DATE,
  INVOICE STATUS, PDF STATUS, INVOICE TYPE, ORIGINAL AMOUNT DUE, CURRENT
  BALANCE, PAYMENT STATUS, CURRENCY, ADJUSTED. The first five cells of a row
  are controls (three-dot menu, checkbox, expander). The invoice number is
  not an `<a>`.
- Invoice details: `.../cbs/invoices/invoice-details?accountNo=202744967&countryCode=CA&invoiceNumber=<digits>&invoiceId=...`.
  Sections: Invoice details, Shipments (Viewing X OF N, loads in pages of
  50 as the list scrolls), Payments and charges (Transaction history,
  Dispute activity), Historical Reference, Messages.
- Invoices page, from the panel run (`references/browser-agent-trace-2026-09-19.md`):
  all 64 rows of the default view are in the DOM at once (not lazy). Default
  chips INVOICE STATUS: OPEN, PAST DUE, and a hidden third one, CLOSED,
  behind "+1 FILTERS" (which turns into COLLAPSE FILTERS). The invoice number
  is a button. The account holds 172 invoices in total (the details page's
  pager says "Invoice 1 of 172"), the filtered grid 64.
- Invoice details: the billing fields populate 1 to 2 s after the spinner,
  poll for the "Invoice status" label, 10 s ceiling. Shipments is infinite
  scroll inside the table's own container, chunks of 50 (50, 150, 156 of
  156), N never changes, no button. A wheel event over the table scrolls the
  table, over the margin it scrolls the document. The magnifier next to
  VIEWS swaps the toolbar for one input, placeholder "Search (e.g. tracking
  number)", which searches this invoice's shipments; clicking it again
  restores the toolbar.
- Dispute activity: an accordion under Payments and charges. Empty state is
  the bare text NO RECORDS LOADED. With records: DISPUTE ID (link), DISPUTE
  REASON, DATE, NAME, AIR WAYBILL NUMBER. After a submit every accordion
  collapses again and the shipments list resets to the first 50.
- Row menu (kebab, leftmost cell): custom, `ul.fdx-c-dropdown__menu > li >
  button`, no role=menu, items by button text "Dispute" and "Pay Shipment".
  Not in the DOM until the kebab is clicked, one menu open at a time.
- Dispute form: a full page, not a dialog:
  `.../cbs/invoices/shipment-details/create-dispute/{invoice digits}/{tracking id}/DT`,
  heading "Dispute shipment". Read-only Tracking ID, Account number, Invoice
  number, Total original charges, Balance Due. Fields: "Required: Dispute
  amount*" (text, prefilled with the shipment's own balance, e.g. 72.82, not
  the invoice balance), "Required: Dispute type*" (custom list, not a select:
  Incorrect account, Incorrect charge, Payment previously sent, more), then
  "Required: Dispute reason*" appears only after a type is chosen (Dimensions,
  Duplicate shipment, Duty/Tax, more), then "Additional dispute comments"
  (textarea, 0/1000 counter) appears only after a reason is chosen. One
  click on an option sets it, no Enter or Tab. Buttons are lowercase in the
  DOM ("submit dispute", "back"), uppercase by CSS. No `<select>` on the page.
- Submit: URL loses /create-dispute/ and a green toast reads exactly
  "You have successfully submitted your dispute." (about 3 s). No dispute ID
  anywhere in the confirmation: re-expand Dispute activity (dismiss the
  toast first, it overlaps the chevron) and read the row whose AIR WAYBILL
  NUMBER is the tracking ID. Filed as NAME "Erik Demchuk", DATE the
  submission date.
- Verified 2026-09-20 00:04 by the panel: dispute 25630186 on tracking ID
  383506709974, invoice 2-748-38493, $72.82.
- Element names Jev sees (2026-09-20 probe): row kebab `button.fdx-c-dropdown__button`
  aria-label "extra options"; menu items are buttons "Dispute", "Pay
  Shipment"; both dropdown triggers are `button.fdx-c-form__select` reading
  "Select" until set (only one "Select" exists at a time, so the target
  "Select" is unambiguous); amount input `name="disputeAmount"` named by a
  `<label for>` "Required: Dispute amount*" (no aria-label, so the runner
  now takes label text into account for typable fields); textarea labelled
  "Additional dispute comments"; buttons "BACK" and "SUBMIT DISPUTE" (upper
  case in innerText); accordion buttons "Transaction history" and "Dispute
  activity" with aria-expanded.

## Last 10 invoices as of 2026-09-19 (panel run, matches the video)

2-748-38493 Duty/Tax Open $5,306.62 · 2-748-38494 Duty/Tax Closed · 2-748-21740
Transportation Open $11,230.62 · 2-748-05341 Duty/Tax Open $2,574.75 ·
2-748-05340 Duty/Tax Closed · 2-747-89256 Duty/Tax Closed · 2-747-89255
Duty/Tax Open $4,118.84 · 2-747-72928 Duty/Tax Closed · 2-747-72927 Duty/Tax
Open $2,678.98 · 2-747-51342 Duty/Tax Closed. Invoice dates 09/21 down to
09/15/2026.

## Runner lessons from this skill (all in `jev_run.py`)

- FedEx's left bar is a `role="menu"`. The collector used to make any
  visible menu the root, which hid the invoices table from Jev (3 to 7 nav
  elements, `none_of_these 1.000`). Now only a positioned menu (fixed or
  absolute within four ancestors, a real popup) becomes the root.
- Fields named by a `<label for>` (FedEx's amount input and comments box)
  are labelled that way for Jev.
- JS waits and extracts are settled by the runner. Asking Jev to confirm a
  fact that lives in table rows it cannot see scored 0.51 and stopped a run.
- Read-backs must match the table shape (5 columns for Dispute activity),
  not "a number in a row with the tracking ID".
- `scroll_load` (playbook step): `table`, `until` (JS), `step` px, `stall` s, `sweep`; settled by its own condition, never by Jev. See the virtual-scroll list above.
- `click_js` with `real: true` re-finds the element by the step's JS and hit-tests the point before every trusted click.
- Every long list of the day's disputes and IDs: `jev-traces/2026-09-20-jev-fedex-batch20/report.md`, whole-invoice run: `jev-traces/2026-09-20-jev-fedex-whole-38493/batch.log`.

## Guide page (for people)

Short web guide to this system: how a run works, the Jev API key, how to
start a run, reasons by country, what to do when FedEx changes its site
(browser-agent prompt), rules, fixes. Source `guide-webapp/` (clasp, login
`--user erik`), Apps Script project `1cFFaIONDu7xrHuF0iwU2uRvyg1k0596HkXjH6sn7pQ-uMlvQ-doAaA4o`,
deployment `AKfycbxmZASVXBMscGPCRhGmIq5qfSSzNQlMjGgBKeOSnb1Ky_NwvIAYg9h1su_TbeHg57YRxw`
(@mymagichealer.com only). Update: edit `guide-webapp/src/*`, run `python3 build.py`, then
`clasp --user erik push --force && clasp --user erik create-deployment -i <deployment id>`.

## Files

- source of truth: `~/agent-editor/tools/skills/jev-suite/jev-fedex-disputes-skill/`; discovery folders are symlinks. Edit the repo, not an old mirror.
- video, transcript, frames: `mmh-slackcommand-use-video/raw/2026-09-19 23-27-17.{mp4,txt}`
- runner and playbooks: `jev-browser/jev_run.py`, `jev-browser/playbooks/fedex-*`
- runs: `jev-traces/<date>-jev-fedex-<slug>/`
