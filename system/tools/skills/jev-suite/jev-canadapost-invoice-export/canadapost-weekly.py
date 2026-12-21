#!/usr/bin/env python3
"""Weekly Canada Post invoice export: Jev -> invoice PDFs -> Supabase (mmh-fedex-reporting, schema canadapost).

Run by hand or (once Erik approves a timer) weekly:
    canadapost-weekly.py                  # the normal run: every listed invoice not loaded yet
    canadapost-weekly.py --plan           # show what a run would download (no Jev, no upload)
    canadapost-weekly.py --doc 0000095000699347 [--doc ...]   # only these documents (reload)

Steps: check the chrome-debug Chrome -> sign in to Canada Post if the session expired
(canadapost-login: 1Password fills the password, then the security question is answered from
~/.config/api-keys/canadapost-security.env) -> download the activity CSV (one line per
invoice) -> download the PDF of each invoice in the window -> POST each PDF to
canadapost-ingest /invoice with the upload-only token (~/.config/api-keys/canadapost-upload.env).
The loader stores an invoice only if every parcel adds up, and this script also checks the
stored total against the CSV. Re-running is safe: an invoice replaces itself.

Security-question rule: a question whose stored answer is marked skip is never answered; the
script signs in again to be asked a different one (up to MAX_DRAWS). A rejected answer stops
the run for good and alerts Erik, because repeated wrong answers can lock the account.

When a person is needed (Chrome closed, 1Password locked, sign-in stuck) it shows Erik
the Windows popup (jev-notify, Open 1Password button; no Slack), then retries.
Logs: ~/.local/state/canadapost-weekly/.
"""
import argparse, csv, datetime as dt, fcntl, glob, json, os, re, subprocess, sys, time, urllib.error, urllib.request
from pathlib import Path

# Remember why this stopped or waits for Erik: the Monday "Invoice imports" calendar event turns red with
# it at the end of the day if nothing passed by then (run_calendar.py). Green comes from invoice-imports-weekly.py.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "jev-engine" / "scripts"))
try:
    from run_calendar import problem as cal_problem
except ImportError:
    cal_problem = lambda *a, **k: None

ENGINE = Path.home() / "agent-editor/tools/skills/jev-suite/jev-engine"
KEYS = Path.home() / ".config/api-keys"
STATE = Path.home() / ".local/state/canadapost-weekly"
DOWNLOADS = Path(os.environ.get("JEV_DOWNLOADS", "/mnt/c/Users/Erik Demchuk/Downloads"))
TRACES = Path(os.environ.get("JEV_TRACES", "/mnt/c/Users/Erik Demchuk/Desktop/claude-code/jev-traces"))
ACCOUNT = "erik@mymagichealer.com"
CUSTOMER = "0009543439"
MAX_PER_RUN = 20       # a normal week has 1 new invoice; this caps a long catch-up
LOADED = STATE / "loaded.json"   # {document (no leading zeros): {"date", "total", "status": "loaded"|"refused"}}
MAX_DRAWS = 8          # sign-ins to get a question we may answer
RETRY_MIN = 15
HELP_HOURS = 3
LOGIN_KEYS = ("1password", "1password-entry", "canadapost-login")

STATE.mkdir(parents=True, exist_ok=True)
LOG = STATE / "runs.log"


def log(msg):
    line = f"{dt.datetime.now():%F %T} {msg}"
    print(line, flush=True)
    with open(LOG, "a") as f:
        f.write(line + "\n")


def alert(key, problem, fix, then, stopped=False):
    """Windows popup to Erik (jev-notify; no Slack). Never contains secrets."""
    cal_problem("invoice-imports", f"Canada Post: {problem}")
    cmd = ["jev-notify", "--source", "Canada Post export", "--problem", problem, "--fix", fix,
           "--then", then or ("The export stopped." if stopped else ""), "--key", f"canadapost-weekly-{key}", "--every", "10"]
    if key in LOGIN_KEYS:
        cmd.append("--unlock-1password")
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
        if r.returncode:
            log(f"popup {key} FAILED (exit {r.returncode}): {(r.stderr or r.stdout).strip()[-200:]}")
        else:
            log(f"popup {key} sent")
    except Exception as e:
        log(f"popup {key} failed: {e}")


def load_env(name):
    env = {}
    for line in (KEYS / f"{name}.env").read_text().splitlines():
        m = re.match(r"\s*([A-Z0-9_]+)=(.*)$", line)
        if m:
            env[m[1]] = m[2].strip().strip('"').strip("'")
    return env


def gateway():
    out = subprocess.run(["ip", "route", "show", "default"], capture_output=True, text=True).stdout.split()
    return out[2] if len(out) > 2 else "127.0.0.1"


class NeedsErik(Exception):
    """A person can fix it; the script waits and retries."""
    def __init__(self, key, problem, fix):
        super().__init__(problem)
        self.key, self.problem, self.fix = key, problem, fix


class Fatal(NeedsErik):
    """Retrying could make it worse (a rejected security answer): stop the run."""


class Redraw(Exception):
    """Canada Post asked a question we do not answer; sign in again for another."""


def check_chrome():
    try:
        urllib.request.urlopen(f"http://{gateway()}:9334/json/version", timeout=5).read()
    except Exception:
        raise NeedsErik("chrome", "Chrome (chrome-debug) is closed.", "Open it.")


def close_tab(text):
    m = re.search(r"playbook \S+\s+tab ([0-9A-F]{32})", text)
    if m:
        try:
            urllib.request.urlopen(f"http://{gateway()}:9334/json/close/{m[1]}", timeout=10).read()
        except Exception:
            pass


def classify(text, playbook):
    """Turn a Jev log into an exception, or return None when the run finished."""
    if "DONE:" in text:
        return None
    if "1Password's menu never opened" in text or "1Password did not fill" in text:
        raise NeedsErik("1password", "1Password is locked.", "Click Open 1Password and unlock it.")
    if "in 1Password's menu" in text and "no entry" in text:
        raise NeedsErik("1password-entry", "1Password has no Canada Post login to offer.", "Check the Canada Post (Main) item.")
    if "no open window for the Chrome profile" in text:
        raise NeedsErik("chrome-profile", "No erik@ Chrome window is open.", "Open one.")
    if re.search(r"Connection refused|URLError|RemoteDisconnected", text):
        raise NeedsErik("chrome", "Lost the connection to Chrome.", "Check it is open.")
    if "is marked skip" in text:
        raise Redraw()
    stop = re.search(r"STOP at step (\d+): (.*)", text)
    if not stop:
        raise NeedsErik("jev-crash", "Jev crashed.", "Check the Jev log.")
    step, why = int(stop[1]), stop[2][:200]
    if playbook == "canadapost-login":
        if "secret_answer" in why and "no stored answer" in why:
            raise Fatal("canadapost-question", "Canada Post asked a question that has no stored answer.", "Add it to canadapost-security.env and the playbook map.")
        if step >= 9:   # the answer was sent and the question page did not go away
            raise Fatal("canadapost-answer", "Canada Post rejected a security answer.",
                        "Check that answer in 1Password. Do not retry by hand more than once.")
        raise NeedsErik("canadapost-login", "The Canada Post sign-in is stuck.", "Sign in by hand in the Jev Chrome window (reCAPTCHA?).")
    raise NeedsErik("jev-stop", f"Jev stopped at step {step} of {playbook}.", "Check the Canada Post tab.")


LAST = {"text": ""}


def close_last():
    """Close the tab of the last download run, after its file has arrived. Closing it at once
    cancels the download (the CSV is saved a moment after the click)."""
    close_tab(LAST["text"]); LAST["text"] = ""


def jev(playbook, run_dir, tag, close=True, **params):
    # JEV_NOTIFY_BY_CALLER: this script sends its own popup, so the runner stays quiet.
    env = {**os.environ, **load_env("typesafe"), "JEV_DOWNLOADS": str(DOWNLOADS), "JEV_NOTIFY_BY_CALLER": "1"}
    cmd = [sys.executable, "jev_run.py", playbook, "--account", ACCOUNT]
    for k, v in params.items():
        cmd += ["--param", f"{k}={v}"]
    log(f"jev {playbook} {params}")
    for attempt in (1, 2, 3):      # a dropped browser connection (page change) is worth an instant retry
        r = subprocess.run(cmd, cwd=ENGINE, env=env, capture_output=True, text=True, timeout=1800)
        text = r.stdout + r.stderr
        (run_dir / f"{tag}-try{attempt}.log").write_text(text)
        if "DONE:" not in text and "CDP connection closed" in text and "STOP at step" not in text:
            close_tab(text); log(f"{playbook}: the browser connection dropped, trying again"); time.sleep(5); continue
        break
    if close:
        close_tab(text)
    else:
        LAST["text"] = text
    return classify(text, playbook)


def with_help(what, fn, deadline):
    """Run fn; while it needs Erik, alert and retry every RETRY_MIN minutes until deadline."""
    while True:
        try:
            return fn()
        except Fatal as e:
            log(f"{what}: FATAL ({e.key}): {e.problem}")
            alert(e.key, e.problem, e.fix, "", stopped=True)
            raise SystemExit(1)
        except NeedsErik as e:
            log(f"{what}: needs Erik ({e.key}): {e.problem}")
            if time.time() + RETRY_MIN * 60 > deadline:
                alert("gave-up", e.problem, e.fix.rstrip(".") + ", then run `canadapost-weekly.py`.", "", stopped=True)
                raise SystemExit(1)
            alert(e.key, e.problem, e.fix, f"Retrying until {time.strftime('%H:%M', time.localtime(deadline))}.")
            if e.key in ("1password", "1password-entry"):
                subprocess.run(["op-unlocked", "--account", ACCOUNT, "--wait", str(RETRY_MIN * 60), "--every", "30"],
                               capture_output=True, text=True, timeout=RETRY_MIN * 60 + 180)
            else:
                time.sleep(RETRY_MIN * 60)


def sign_in(run_dir):
    """canadapost-login until it reaches the account. Does nothing when already signed in."""
    for draw in range(1, MAX_DRAWS + 1):
        try:
            jev("canadapost-login", run_dir, f"login-{int(time.time()) % 100000}-{draw}")
            if draw > 1:
                log(f"signed in after {draw} draws of the security question")
            return
        except Redraw:
            log(f"security question {draw} is one we skip, signing in again for another")
    raise Fatal("canadapost-question", f"Canada Post asked only questions we skip in {MAX_DRAWS} draws.", "Check canadapost-security.env.")


def find_download(pattern, since_ts):
    for _ in range(12):
        hits = [Path(p) for p in glob.glob(str(DOWNLOADS / pattern))
                if not p.endswith(".crdownload") and os.path.getmtime(p) >= since_ts - 30]   # "name (1).pdf" is the re-download of an existing file
        if hits:
            f = max(hits, key=os.path.getmtime)
            size = f.stat().st_size
            time.sleep(2)
            if f.stat().st_size == size and size > 0:
                return f
        time.sleep(4)
    return None


def read_activity(path):
    """[(date, document, amount)] from 'Download activity (CSV)'; skips the title lines."""
    rows = []
    for r in csv.reader(path.read_text(encoding="utf-8-sig").splitlines()):
        if len(r) == 4 and re.match(r"\d{4}-\d{2}-\d{2}$", r[0]) and r[2] == "Invoice":
            rows.append((r[0], r[1], float(r[3])))
    if not rows:
        raise NeedsErik("bad-csv", f"{path.name} has no invoices.", "Check the Canada Post file.")
    return rows


def upload(pdf, doc, amount, token, base):
    name = pdf.name
    for attempt in (1, 2, 3):
        req = urllib.request.Request(f"{base}/invoice?name={urllib.request.quote(name)}", data=pdf.read_bytes(), method="POST",
                                     headers={"x-upload-token": token, "Content-Type": "application/pdf"})
        try:
            res = json.loads(urllib.request.urlopen(req, timeout=180).read())
            break
        except urllib.error.HTTPError as e:
            body = {}
            try:
                body = json.loads(e.read())
            except Exception:
                pass
            if e.code == 422:   # the invoice did not add up: nothing was stored
                raise Fatal("upload-refused", f"The loader refused invoice {doc.lstrip('0')}: {'; '.join(body.get('problems', []))[:150]}",
                            "The parser needs a fix for this invoice.")
            if e.code < 500 or attempt == 3:
                raise NeedsErik("upload", f"Supabase refused invoice {doc.lstrip('0')} (HTTP {e.code}).", "Check the canadapost-ingest logs.")
        except Exception:
            if attempt == 3:
                raise NeedsErik("upload", "Can't reach Supabase.", "Check the internet.")
        time.sleep(20 * attempt)
    if not res.get("stored") or abs(float(res.get("invoice_total_cad") or 0) - amount) > 0.005:
        raise Fatal("total-mismatch", f"Invoice {doc.lstrip('0')} stored as {res.get('invoice_total_cad')} but Canada Post lists {amount}.",
                    "Check the parser.")
    return res


def load_loaded():
    try:
        return json.loads(LOADED.read_text())
    except Exception:
        return {}


def save_loaded(rec):
    LOADED.write_text(json.dumps(rec, indent=1, sort_keys=True))


def pick(invoices, loaded, only=None, max_n=MAX_PER_RUN):
    """Which invoices to download: every invoice on Canada Post's list that is not loaded yet
    (and not known to be refused), oldest first, at most max_n. A missed week catches up by
    itself. --doc overrides and takes exactly those documents."""
    if only:
        want = {d.lstrip("0") for d in only}
        return [i for i in invoices if i[1].lstrip("0") in want]
    todo = [i for i in invoices if i[1].lstrip("0") not in loaded]
    return sorted(todo)[:max_n]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--doc", action="append", help="only this document number (16 digits), repeatable")
    ap.add_argument("--plan", metavar="CSV", nargs="?", const="latest",
                    help="print which invoices a run would download, from an activity CSV on disk (default: the newest), without Jev")
    ap.add_argument("--seed", metavar="CSV", help="mark every invoice in this activity CSV as loaded (first setup)")
    ap.add_argument("--refused", action="append", default=[], help="with --seed: a document the loader refuses, repeatable")
    a = ap.parse_args()

    if a.seed or a.plan:
        path = Path(a.seed or a.plan) if (a.seed or a.plan) != "latest" else max(DOWNLOADS.glob("cleared-invoices-*.csv"), key=os.path.getmtime)
        invoices = read_activity(path)
        loaded = load_loaded()
        if a.seed:
            refused = {d.lstrip("0") for d in a.refused}
            for d, doc, amt in invoices:
                k = doc.lstrip("0")
                loaded[k] = {"date": d, "total": amt, "status": "refused" if k in refused else "loaded"}
            save_loaded(loaded)
            print(f"seeded {len(invoices)} invoices from {path.name} ({len(refused)} refused)")
        todo = pick(invoices, loaded, a.doc)
        print(f"{path.name}: {len(invoices)} invoices on the list, {len(loaded)} already recorded, "
              f"{len(todo)} to download:" + "".join(f"\n  {d} {doc} {amt:.2f}" for d, doc, amt in todo))
        return

    lock = open(STATE / "lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        sys.exit("another canadapost-weekly run is active")

    env = load_env("canadapost-upload")
    token, base = env.get("CP_UPLOAD_TOKEN", ""), env.get("CP_INGEST_URL", "")
    if len(token) < 32 or not base:
        alert("token", "The upload token is missing.", "Ask Claude for a new one.", "", stopped=True)
        sys.exit(1)

    start = time.time()
    deadline = start + HELP_HOURS * 3600
    today = dt.date.today()
    run_dir = TRACES / f"{today}-canadapost-weekly"
    run_dir.mkdir(parents=True, exist_ok=True)
    log("=== start")

    csv_path = None
    for attempt in (1, 2, 3):      # the click sometimes saves nothing; try again before alerting
        mark = time.time()
        def signed_in_and_csv():
            check_chrome()
            sign_in(run_dir)
            jev("canadapost-activity-csv", run_dir, f"csv-{attempt}", close=False)
        with_help("sign-in and csv", signed_in_and_csv, deadline)
        csv_path = find_download("cleared-invoices-*.csv", mark)
        close_last()
        if csv_path:
            break
        log(f"csv attempt {attempt}: no file arrived")
    if not csv_path:
        alert("no-csv", "The activity CSV never reached Downloads.", "Check the Jev Chrome.", "", stopped=True)
        sys.exit(1)
    invoices = read_activity(csv_path)
    if re.search(r" \(\d+\)\.csv$", csv_path.name):
        csv_path.unlink()   # numbered re-download of the same day's list
    loaded = load_loaded()
    wanted = pick(invoices, loaded, a.doc)
    log(f"activity csv: {len(invoices)} invoices, {len(loaded)} already loaded, {len(wanted)} to download")

    done = []
    for d, doc, amt in sorted(wanted):
        mark = time.time()
        def get_pdf():
            check_chrome()
            jev("canadapost-invoice-pdf", run_dir, f"pdf-{doc}", close=False, doc=doc)
        with_help(f"pdf {doc}", get_pdf, deadline)
        pdf = find_download(f"invoice-{CUSTOMER}-{doc}*.pdf", mark)
        close_last()
        if not pdf:
            alert("no-pdf", f"The PDF for invoice {doc.lstrip('0')} never reached Downloads.", "Check that Chrome is set to Download PDFs.", "", stopped=True)
            sys.exit(1)
        try:
            res = upload(pdf, doc, amt, token, base)
        except Fatal as e:
            if e.key == "upload-refused":   # remember it, so next week does not retry it forever
                loaded[doc.lstrip("0")] = {"date": d, "total": amt, "status": "refused"}; save_loaded(loaded)
            alert(e.key, e.problem, e.fix, "", stopped=True)
            sys.exit(1)
        except NeedsErik as e:
            alert(e.key, e.problem, e.fix, "", stopped=True)
            sys.exit(1)
        loaded[doc.lstrip("0")] = {"date": d, "total": amt, "status": "loaded"}; save_loaded(loaded)
        if re.search(r" \(\d+\)\.pdf$", pdf.name):
            pdf.unlink()   # Chrome's numbered copy of a file we already had; the loader has the data
        log(f"uploaded {doc.lstrip('0')} ({d}): {sum(res['rows'].values())} rows, {amt:.2f} matches the list")
        done.append({"date": d, "invoice": doc.lstrip("0"), "total": amt, "rows": sum(res["rows"].values())})

    summary = {"finished": f"{dt.datetime.now():%F %T}", "csv": csv_path.name, "invoices": done,
               "minutes": round((time.time() - start) / 60, 1)}
    (STATE / "last-success.json").write_text(json.dumps(summary, indent=2))
    log(f"=== done: {len(done)} invoices in {summary['minutes']} min")


if __name__ == "__main__":
    try:
        main()
    except (SystemExit, KeyboardInterrupt):
        raise
    except Exception as e:
        log(f"crashed: {e!r}")
        alert("crash", "The script crashed.", "Check `~/.local/state/canadapost-weekly/runs.log`.", "", stopped=True)
        raise
