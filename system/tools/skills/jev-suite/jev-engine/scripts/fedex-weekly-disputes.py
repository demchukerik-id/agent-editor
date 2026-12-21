#!/usr/bin/env python3
"""The weekly FedEx duty/tax dispute job, start to finish. Erik starts it.

  fedex-weekly-disputes.py [--dry-run] [--n 40] [--date yyyy-mm-dd] [--no-ledger] [--no-email]

1. Invoices: the newest --n rows of FedEx's Invoices list (jev, logs in through
   1Password), kept: Duty/Tax, not Closed, balance above $0.
2. Plan each through FedEx's API (fedex-api.py plan): parcels not disputed yet.
3. --dry-run stops here and prints, per invoice, how many would be filed and
   how many are skipped by country (fedex-countries.py). Nothing is filed.
4. Otherwise fedex-dispute-batch.sh <invoice> all, one invoice after another.
5. Check: today's disputes per invoice from the API, duplicates (a parcel with
   more than one dispute today), parcels submitted but unconfirmed.
6. Ledger: today's disputes from FedEx's records (fedex-ledger-source.py) into
   a new tab named --date of 2026_Logistics_FedExDutyDisputes_Vol1, built by
   fedex-ledger-tab.py; duplicates are marked "cancel" in OUTCOME. Rerun on the
   same day: the tab is rebuilt. Read back and counted.
7. Print the summary and save it to <run dir>/summary.txt (no Slack), and the
   day's "FedEx duty disputes" event in the MMH Data Imports calendar turns
   green ✓ or red ✗ (run_calendar.py).
8. Email Harkirat the non-CUSMA parcels found this run (destination not US/MX/CA:
   tracking ID, country, invoice), read from each invoice's countries.json. Sent
   after the ledger is written, only on a real run, only if there is at least one
   such parcel (no parcels -> no email). The message is always written to
   harkirat-email.txt in the run folder; --no-email skips the send. Sent through
   Composio Gmail (harkirat@mymagichealer.com), so that gmail connection must be
   active.

Run folder: $JEV_TRACES/<date>-fedex-disputes/ (summary.txt, one folder per invoice).
Filing needs Erik's go: the auto-mode classifier blocks an agent from starting
this without --dry-run unless Erik said "you run it yourself".
"""
import argparse, collections, datetime, json, os, re, subprocess, sys, time
from pathlib import Path

J = Path(__file__).resolve().parent.parent            # engine folder
TRACES = Path(os.environ.get("JEV_TRACES", os.path.expanduser("~/projects/mmh/jev-traces")))
ACC = "erik@mymagichealer.com"
SHEET = "10nUZPvYcm0XN-DFQnpXQZS23t6ROfE6PgpNRtPGp370"   # 2026_Logistics_FedExDutyDisputes_Vol1
SHEETS = f"https://sheets.googleapis.com/v4/spreadsheets/{SHEET}"
env = dict(os.environ, JEV_HOME=str(J), JEV_TRACES=str(TRACES))

HARKIRAT = "harkirat@mymagichealer.com"   # weekly non-CUSMA summary goes here (step 8)
# CUSMA covers US and MX; CA is domestic. Everything else is a non-CUSMA (foreign) parcel.
CUSMA_OR_DOMESTIC = {"US", "MX", "CA"}
COUNTRY_NAMES = {
    "US": "United States", "MX": "Mexico", "CA": "Canada", "GB": "United Kingdom",
    "AT": "Austria", "BE": "Belgium", "BG": "Bulgaria", "HR": "Croatia", "CY": "Cyprus",
    "CZ": "Czechia", "DK": "Denmark", "EE": "Estonia", "FI": "Finland", "FR": "France",
    "DE": "Germany", "GR": "Greece", "HU": "Hungary", "IE": "Ireland", "IT": "Italy",
    "LV": "Latvia", "LT": "Lithuania", "LU": "Luxembourg", "MT": "Malta", "NL": "Netherlands",
    "PL": "Poland", "PT": "Portugal", "RO": "Romania", "SK": "Slovakia", "SI": "Slovenia",
    "ES": "Spain", "SE": "Sweden", "CH": "Switzerland", "NO": "Norway", "AU": "Australia",
    "NZ": "New Zealand", "SA": "Saudi Arabia", "JP": "Japan", "SG": "Singapore",
    "AE": "United Arab Emirates", "HK": "Hong Kong", "IL": "Israel",
}


def run(cmd, log=None, timeout=None):
    """Run a command, tee its output to log, return (exit code, output)."""
    p = subprocess.run(cmd, cwd=J, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, timeout=timeout)
    if log:
        Path(log).write_text(p.stdout)
    return p.returncode, p.stdout


def say(msg, out):
    print(msg, flush=True)
    out.append(msg)


def sheets(path, body=None, tries=3):
    """composio proxy to the Sheets API. It hangs now and then (2026-10-05):
    45 s per try, three tries. Large reads hang more often, keep them small."""
    cmd = ["composio", "proxy", SHEETS + path, "--toolkit", "googlesheets"]
    if body is not None:
        f = TRACES / ".sheets-body.json"; f.write_text(json.dumps(body))
        cmd += ["-X", "POST", "-H", "content-type: application/json", "-d", f"@{f}"]
    for n in range(tries):
        try:
            p = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=45)
            return json.loads(p.stdout)
        except (subprocess.TimeoutExpired, ValueError):
            if n == tries - 1:
                raise RuntimeError(f"Sheets call failed 3 times: {path[:80]}")
            time.sleep(3)


def write_ledger(rows, day, dups, R, out):
    meta = sheets("?fields=sheets.properties(sheetId,title,index)")
    tabs = {s["properties"]["title"]: s["properties"]["sheetId"] for s in meta["sheets"]}
    reqs = []
    if day in tabs:   # a rerun the same day rebuilds the tab
        reqs.append({"deleteSheet": {"sheetId": tabs[day]}})
    reqs.append({"addSheet": {"properties": {"title": day, "index": len(tabs) - (1 if day in tabs else 0)}}})
    rep = sheets(":batchUpdate", {"requests": reqs})
    sid = rep["replies"][-1]["addSheet"]["properties"]["sheetId"]
    (R / "ledger-source.json").write_text(json.dumps(rows))
    outcomes = {d: f"Duplicate · cancel, keep {keep}" for tid, keep, extra in dups for d in extra}
    (R / "ledger-outcomes.json").write_text(json.dumps(outcomes))
    code, txt = run([sys.executable, str(J / "scripts/fedex-ledger-tab.py"), str(R / "ledger-source.json"), str(sid), day,
                     str(R / "ledger-tab.json"), "--outcomes", str(R / "ledger-outcomes.json")])
    if code:
        raise RuntimeError("fedex-ledger-tab.py: " + txt[-300:])
    sheets(":batchUpdate", json.loads((R / "ledger-tab.json").read_text()))
    got = []
    for a in range(1, len(rows) + 40, 60):   # read back the dispute-ID column in small pieces
        v = sheets(f"/values/{day}%21F{a}%3AF{a + 59}?majorDimension=COLUMNS").get("values", [[]])
        got += [x for x in (v[0] if v else []) if x.isdigit()]
    ok = sorted(got) == sorted(str(r[5]) for r in rows)
    say(f"Ledger tab {day}: {len(rows)} rows written, read back {len(got)} dispute IDs, "
        f"{'match FedEx' if ok else 'DO NOT MATCH FedEx, check the tab'}", out)
    return ok, f"https://docs.google.com/spreadsheets/d/{SHEET}/edit#gid={sid}"


def noncusma_rows(todo, R):
    """Every parcel this run looked at whose destination is not US/MX/CA, from each
    invoice's countries.json (written by fedex-countries.py during the batch).
    Returns sorted (tracking_id, country_code, invoice_number)."""
    rows = []
    for n, dig, _ in todo:
        f = R / dig / "countries.json"
        if not f.exists():
            continue
        for tid, info in json.loads(f.read_text()).items():
            c = (info.get("country") or "").upper()
            if c and c not in CUSMA_OR_DOMESTIC:
                rows.append((tid, c, n))
    rows.sort(key=lambda x: (x[2], x[0]))
    return rows


def email_harkirat(rows, day, R, out, send=True):
    """Write and (optionally) send the weekly non-CUSMA summary to Harkirat.
    No parcels -> no email. The draft is always written to the run folder."""
    if not rows:
        say("Harkirat email: no non-CUSMA parcels this run, no email sent.", out)
        return
    body_lines = [f"  {'Tracking ID':<15} {'Country':<14} Invoice"]
    for tid, c, inv in rows:
        body_lines.append(f"  {tid:<15} {COUNTRY_NAMES.get(c, c):<14} {inv}")
    body = ("Hi Harkirat,\n\nNon-CUSMA parcels from this week's run:\n\n"
            + "\n".join(body_lines) + "\n\nThanks,\nErik\n")
    subject = f"FedEx weekly disputes — non-CUSMA parcels ({day})"
    (R / "harkirat-email.txt").write_text(f"To: {HARKIRAT}\nSubject: {subject}\n\n{body}")
    say(f"Harkirat email: {len(rows)} non-CUSMA parcel(s), draft at {R / 'harkirat-email.txt'}", out)
    if not send:
        say("  --no-email: draft only, not sent.", out)
        return
    import base64, email.message
    msg = email.message.EmailMessage()
    msg["To"] = HARKIRAT
    msg["Subject"] = subject
    msg.set_content(body)
    bf = R / ".gmail-body.json"
    bf.write_text(json.dumps({"raw": base64.urlsafe_b64encode(msg.as_bytes()).decode()}))
    p, r = None, {}
    try:
        p = subprocess.run(["composio", "proxy", "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
                            "--toolkit", "gmail", "-X", "POST", "-H", "content-type: application/json", "-d", f"@{bf}"],
                           stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60)
        r = json.loads(p.stdout)
    except (subprocess.TimeoutExpired, ValueError):
        pass
    if isinstance(r, dict) and r.get("id"):
        say(f"  emailed Harkirat ({HARKIRAT}): message {r['id']}", out)
    else:
        reply = ((p.stdout or p.stderr) if p else "no response").strip()
        say(f"  EMAIL NOT SENT to Harkirat — check the Composio gmail connection. Reply: {reply[:200]}", out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="plan and report only, file nothing")
    ap.add_argument("--n", type=int, default=40, help="how many of the newest invoices to look at")
    ap.add_argument("--date", default=datetime.date.today().isoformat())
    ap.add_argument("--no-ledger", action="store_true"); ap.add_argument("--no-slack", action="store_true", help=argparse.SUPPRESS)  # no-op: Slack removed
    ap.add_argument("--no-email", action="store_true", help="do not email Harkirat the non-CUSMA parcels (draft is still written)")
    ap.add_argument("--invoices-json", help="load the invoice list from this JSON file (rows with invoiceNumber/invoiceType/invoiceStatus/currentBalance/invoiceDate) instead of reading FedEx's Invoices view; bypasses the saved-view filter")
    a = ap.parse_args()
    day = a.date
    R = TRACES / f"{day}-fedex-disputes{'-dry' if a.dry_run else ''}"; R.mkdir(parents=True, exist_ok=True)
    out = []
    say(f"FedEx weekly disputes {day}{' (dry run, nothing filed)' if a.dry_run else ''} · run folder {R}", out)

    # 1. invoices
    if a.invoices_json:
        say(f"invoice list from {a.invoices_json} (bypassing FedEx's saved-view filter)", out)
        rows = json.loads(open(a.invoices_json).read())
        rows = rows if isinstance(rows, list) else rows.get("rows", [])
    else:
        code, txt = run([sys.executable, "jev_run.py", "fedex-invoices-last-n", "--account", ACC, "--param", f"n={a.n}",
                         "--param", f"out={R / 'invoices.json'}"], R / "invoices.log", timeout=600)
        if code:
            say("STOPPED: could not read the Invoices list (see invoices.log). Is 1Password unlocked?", out)
            return finish(out, R, a, ok=False)
        rows = json.loads((R / "invoices.json").read_text())
        rows = rows if isinstance(rows, list) else rows.get("rows", [])
    money = lambda s: float(re.sub(r"[^0-9.]", "", s or "0") or 0)
    invs = [r for r in rows if r["invoiceType"] == "Duty/Tax" and r["invoiceStatus"] != "Closed" and money(r["currentBalance"]) > 0]
    say(f"{len(rows)} newest invoices (back to {rows[-1]['invoiceDate'] if rows else '?'}), {len(invs)} open Duty/Tax", out)

    if a.invoices_json and invs:
        # --invoices-json skips fedex-invoices-last-n, which is what normally logs in and opens a
        # FedEx tab. The API plan loop below needs a logged-in Billing tab, so open the first invoice
        # to establish one (also sets the jev window). Without this the plans time out (2026-11-09).
        code, txt = run([sys.executable, "jev_run.py", "fedex-open-invoice", "--account", ACC,
                         "--param", f"invoice_digits={invs[0]['invoiceNumber'].replace('-', '')}"], R / "login.log", timeout=300)
        if code:
            say("STOPPED: could not open a logged-in FedEx tab (see login.log). Is 1Password unlocked?", out)
            return finish(out, R, a, ok=False)

    # 2. plan through the API
    todo = []
    for r in invs:
        n, dig = r["invoiceNumber"], r["invoiceNumber"].replace("-", "")
        f = R / f"plan-{dig}.json"
        code, txt = run([sys.executable, "scripts/fedex-api.py", "plan", "--invoice", dig, "--out", str(f)], timeout=120)
        if code:
            say(f"  {n}: plan failed ({txt.strip()[-120:]}), skipped this run", out); continue
        p = json.loads(f.read_text()); left = sorted(set(p["shipments_loaded_ids"]) - {x["tracking_id"] for x in p["rows"]})
        say(f"  {n}  {r['invoiceDate']}  {r['invoiceStatus']}  {r['currentBalance']}: {p['shipments_total']} parcels, {len(left)} not disputed", out)
        if left:
            todo.append((n, dig, left))

    if a.dry_run:   # 3. what would be filed, by country
        for n, dig, left in todo:
            # fedex-countries.py reads from the invoice's own page
            run([sys.executable, "jev_run.py", "fedex-open-invoice", "--account", ACC, "--param", f"invoice_digits={dig}"],
                R / f"open-{dig}.log", timeout=300)
            (R / f"cand-{dig}.txt").write_text("\n".join(left) + "\n")
            code, txt = run([sys.executable, "scripts/fedex-countries.py", "--invoice", dig, "--ids", str(R / f"cand-{dig}.txt"),
                             "--out", str(R / f"countries-{dig}.json"), "--tab", tab_id()], timeout=300)
            line = next((l for l in txt.splitlines() if l.startswith("countries:")), txt.strip()[-160:])
            say(f"  would file on {n}: {line}", out)
        say("Dry run: nothing filed, no ledger.", out)
        return finish(out, R, a, ok=True)

    # 4. dispute
    for n, dig, left in todo:
        say(f"Disputing {n}: {len(left)} parcels ...", out)
        try:
            code, txt = run(["bash", "scripts/fedex-dispute-batch.sh", n, dig, "all", str(R / dig)], R / f"{dig}.log", timeout=4 * 3600)
        except subprocess.TimeoutExpired:
            say(f"  {n}: batch ran over 4 h and was stopped", out); continue
        tail = [l for l in txt.splitlines() if l.startswith("=== ") and any(k in l for k in ("disputes on", "STOPPED", "SKIPPED", "NOT FILED", "PLAN FAILED"))]
        for l in tail:
            say("  " + l.strip("= ").strip(), out)

    # 5. check every invoice we touched, from the API
    led_invs, dups, unconfirmed, filed = [], [], [], 0
    for n, dig, _ in todo:
        f = R / dig / "after.json"
        if not f.exists():
            continue
        p = json.loads(f.read_text())
        today = [x for x in p["rows"] if x["date"].startswith(day)]
        filed += len(today)
        if today:
            led_invs.append(n)
        per = collections.defaultdict(list)
        for x in today:
            per[x["tracking_id"]].append(x["dispute_id"])
        for tid, ids in per.items():
            if len(ids) > 1:
                ids = sorted(ids, key=int); dups.append((tid, ids[0], ids[1:]))
        u = R / dig / "submitted-unconfirmed.txt"
        if u.exists():
            unconfirmed += [t for t in u.read_text().split() if t not in per]
        left = set(p["shipments_loaded_ids"]) - {x["tracking_id"] for x in p["rows"]}
        sc = R / dig / "skipped-country.txt"
        skipped_c = {l.split("\t")[0] for l in sc.read_text().splitlines()} if sc.exists() else set()
        if left - skipped_c:
            say(f"  {n}: {len(left - skipped_c)} parcels still not disputed (rerun to retry): {' '.join(sorted(left - skipped_c)[:10])}", out)
        if skipped_c:
            say(f"  {n}: {len(skipped_c)} skipped by country (see {sc})", out)
    say(f"Filed today: {filed} disputes on {len(led_invs)} invoices", out)
    for tid, keep, extra in dups:
        say(f"  DUPLICATE {tid}: keep {keep}, cancel {', '.join(extra)}", out)
    for tid in unconfirmed:
        say(f"  UNCONFIRMED {tid}: submitted, FedEx shows no dispute for it, check by hand", out)

    # 6. ledger
    link = ""
    if led_invs and not a.no_ledger:
        code, txt = run([sys.executable, "scripts/fedex-ledger-source.py", json.dumps(led_invs), day, str(R / "ledger-rows.json")], timeout=600)
        if code:
            say(f"Ledger NOT written: {txt.strip()[-200:]}", out)
        else:
            try:
                _, link = write_ledger(json.loads((R / "ledger-rows.json").read_text()), day, dups, R, out)
            except RuntimeError as e:
                say(f"Ledger NOT written: {e}", out)

    # 7b. email Harkirat the non-CUSMA parcels found this run (after the ledger is written)
    email_harkirat(noncusma_rows(todo, R), day, R, out, send=not a.no_email)

    return finish(out, R, a, ok=True, link=link, filed=filed, dups=dups, unconfirmed=unconfirmed, n_invs=len(led_invs))


def tab_id():
    return json.load(open(os.path.expanduser("~/.cache/jev/jev-window.json")))["target"]


def finish(out, R, a, ok, link="", filed=0, dups=(), unconfirmed=(), n_invs=0):
    """Write the run summary to <run dir>/summary.txt, print where it is (no Slack),
    and mark the day's event in the "MMH Data Imports" calendar green/red."""
    head = f"FedEx disputes {a.date}: {filed} filed on {n_invs} invoices" if ok else f"FedEx disputes {a.date}: stopped"
    lines = [head]
    lines += [f"Duplicate {t}: cancel {', '.join(x)} (keep {k})" for t, k, x in dups]
    lines += [f"Unconfirmed {t}: check by hand" for t in unconfirmed]
    if link:
        lines.append(f"Ledger tab {a.date}: {link}")
    (R / "summary.txt").write_text("\n".join(out + [""] + lines) + "\n")
    print("\n".join(lines))
    print(f"Summary: {R / 'summary.txt'}")
    if not a.dry_run:   # green/red on the day's event in the "MMH Data Imports" calendar
        from run_calendar import mark, failed
        if ok:
            text = (f"{filed} filed on {n_invs} invoice{'s' if n_invs != 1 else ''}" if filed else "nothing to dispute") + \
                   (f" · {len(dups)} to cancel" if dups else "") + (f" · {len(unconfirmed)} unconfirmed" if unconfirmed else "")
        else:
            text = next((l for l in out if l.startswith("STOPPED")), "stopped").replace("STOPPED: ", "")[:80]
        if ok:
            mark("fedex-disputes", "ok", text, datetime.date.fromisoformat(a.date), link=link or None, link_text=f"Ledger tab {a.date}")
        else:   # red only at the end of the day, if no rerun passed by then
            failed("fedex-disputes", text)
    return 0 if ok else 1

if __name__ == "__main__":
    sys.exit(main())
