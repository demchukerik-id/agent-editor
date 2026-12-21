---
name: jev-canadapost-invoice-export
description: "Download Canada Post invoice PDFs with Jev and import verified totals into the MMH reporting connector. Use for weekly refreshes, invoice backfills, sign-in or security-question blockers."
---

# jev-canadapost-invoice-export

Status 2026-09-30: the full weekly run works by hand (3 invoices, 0.9 min, every total matched
Canada Post's own list). Timer `canadapost-weekly.timer` installed (user unit, Mondays 10:30
America/Los_Angeles, Persistent, linger on), 30 min after `fedex-weekly.timer`.
Since 2026-10-07 it runs from `invoice-imports-weekly.timer` (Mon 10:00 America/Vancouver, right after the FedEx export, `jev-suite/jev-engine/scripts/invoice-imports-weekly.py`), which marks the Monday "Invoice imports · FedEx + Canada Post" calendar event ✓ green when it passes, or ✗ red at the end of the day (Mon 23:30, `run-calendar-check.timer`) if nothing passed; `canadapost-weekly.timer` is disabled. Check the current next run with `systemctl --user list-timers invoice-imports-weekly.timer`.

Canada Post has **no invoice API** and emails only a "your invoice is ready" notice. The final
billed cost per parcel exists only in the invoice PDF, in Billing and Payments of the MMH
business profile (customer `0009543439`). The activity CSV has one line per invoice (date,
document, type, amount) and is used to check totals. The connector is described in
`mmh-shipping-reporting/canada-post-reporting-project/` (repo `MMH-IT-DEV`).

Read the `jev` skill first for how Jev and the runner work. Account: `erik@mymagichealer.com`
profile of the chrome-debug Chrome (CDP 9334).

## Where Jev runs

The verified deployment is `MMH-012`, Windows with WSL Ubuntu, using the
`chrome-debug` Chrome and profile `erik@mymagichealer.com` (WSL CDP port 9334).
On another PC, discover its paths and confirm the account/profile before running.
The bot requires that host, WSL and Chrome to be running, with 1Password unlocked. A weekly job that finds one of those
missing shows Erik the Windows popup (`jev-notify`), then retries.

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
canadapost-weekly.py                  # the normal run (the timer runs this)
canadapost-weekly.py --plan           # which invoices a run would download; no Jev, no upload
canadapost-weekly.py --doc 0000095000699347     # reload exactly this document (16 digits)
```

## Which invoices it downloads

Every invoice on Canada Post's own list (the activity CSV, Paid tab, the last 18 months) that
is **not loaded yet**, oldest first, at most 20 per run. A normal Monday that is 1 invoice (dated
the Saturday before). If the PC was off for weeks, the next run catches up by itself.

"Loaded" is kept in `~/.local/state/canadapost-weekly/loaded.json`: document number (no leading
zeros) -> date, total, `loaded` or `refused`. It is written only after the loader stored the
invoice and its total equals Canada Post's list. An invoice the loader refuses is marked
`refused` and not retried (Erik gets the alert; fix the parser, then `--doc` it).
Seeded 2026-09-30 from `cleared-invoices-2025-03-30-2026-09-30.csv`: 64 loaded ($65,604.23, equal
to `canadapost.invoice_imports`), 1 refused (`9962469055`, the migrated 2025-06-25 invoice, old
layout). The 16 archive invoices (Mar-Jun 2025) are not on this list and are not handled here.

Steps: check Chrome -> `canadapost-login` (does nothing when already signed in) ->
`canadapost-activity-csv` -> `canadapost-invoice-pdf` per invoice -> POST each PDF to
`canadapost-ingest /invoice` with the upload-only token
(`~/.config/api-keys/canadapost-upload.env`). The script also checks each stored total against
the CSV. Re-running is safe: an invoice replaces itself. Logs:
`~/.local/state/canadapost-weekly/`, traces `~/projects/mmh/jev-traces/<date>-canadapost-weekly/`.

Playbooks (`~/agent-editor/tools/skills/jev-suite/jev-engine/playbooks/`):

| playbook | what |
| --- | --- |
| `canadapost-login` | sign-in page -> 1Password -> Sign in -> Verify your identity -> security question -> account |
| `canadapost-activity-csv` | Paid tab -> Download activity (CSV) |
| `canadapost-invoice-pdf` | `doc=<16 digits>`: finds the row (pages forward), row menu -> Download PDF of invoice |

## Sign-in and the security question

1. `#f-username` / `#f-password`: Jev clicks Username, picks the **Canada Post (Main)** entry in
   1Password's own menu, clicks Sign in. Jev never types the password. (The hidden
   `signinFormMobile` form has `#username`/`#password`: do not use those.)
2. "Verify your identity": **Security question** (`value=SECRET`) is already selected; Continue.
3. "Your question: ...": the runner's `secret_answer` step reads the question, takes the matching
   answer from `~/.config/api-keys/canadapost-security.env` (local, owner-only, git-ignored; the
   answers never change and are **not** in this repo) and types it into `#f-secretAnswer`.
   The value is never printed. The four variables are `CP_Q1_MAKE_OF_FIRST_CAR`,
   `CP_Q2_FIRST_CITY_VISITED`, `CP_Q3_NAME_OF_OLDEST_COUSIN`, `CP_Q4_WHERE_PARENTS_MET`.
4. Continue.

**Rules learned on 2026-09-30 (two wrong answers were sent to the real account):**

- **Q4 "Where parents met?" is marked `skip`.** Its stored answer was rejected by Canada Post
  (code 7101). It is never answered. A page refresh restarts the sign-in, and Canada Post then
  asks a question again, sometimes the same one (it took 4 sign-ins to get "First city visited?",
  Q2, which was accepted). The weekly script redraws up to 8 times.
- **A submit is clicked once.** `Sign in` and `Continue` have `reclick: false`. The runner's default
  re-click sent the wrong answer twice. Repeated wrong answers can lock the account.
- **A rejected answer stops the run for good** and alerts Erik (Fatal). Do not submit that rejected answer again. To learn what Canada Post has for Q4, look at the item in 1Password.
- `JEV_SECRET_DRY_RUN=1` signs in and stops at the question without typing anything.
- A new question (none of the four) stops with "no stored answer": add it to the env file and the
  playbook `map`.

## Login rule

Follows the `jev` skill: when a person is needed (1Password locked, sign-in stuck, Chrome
closed) the script shows the Windows popup (`jev-notify`, **Open
1Password** button), then waits (`op-unlocked --wait` for a 1Password stop) and retries. The
runner stays quiet because the script sets `JEV_NOTIFY_BY_CALLER=1`.

## Traps

| symptom | cause | fix |
| --- | --- | --- |
| CSV bot says DONE but no file | the tab was closed right after the click, which cancels the download; also a click before the list finished loading | the script closes a download tab only after the file arrived; the CSV playbook settles 2.5 s first; the script tries the CSV 3 times |
| Chrome saves `name (1).pdf` | the file already existed | the script accepts it and deletes the numbered copy after upload |
| PDF opens in a tab, nothing saved | Chrome shows PDFs inline | `chrome://settings/content/pdfDocuments` = **Download PDFs** |
| `Download PDF of invoice` not found by Jev | the menu floats outside the page | direct `click_js` on `[role=menuitem]` |
| wrong button on migrated rows | a footnote button sits before the kebab | select the kebab by `aria-label="Action Button"` |
| `CDP connection closed` | the tab switched process on a page change | the script retries the playbook up to 3 times at once |
| the list opens on Unpaid | the URL has no tab parameter | the playbooks click **Paid** |
| the Windows popup never shows when the timer runs it | under systemd `powershell.exe` is not on PATH, so `jev-notify` crashed, and the script hid the error (the terminal always worked) | `jev-notify` uses the full path; both weekly scripts now log `popup <key> sent` or `FAILED` in `runs.log` |
| the old archive (Mar-Jun 2025) | separate page, closes **2027-01-01** | not loaded yet; the parser needs the old layout |

Selectors and page facts are in the repo doc `docs/jev-canada-post-invoice-download.md`.
