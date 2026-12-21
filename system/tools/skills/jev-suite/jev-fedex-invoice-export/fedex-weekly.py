#!/usr/bin/env python3
"""Weekly FedEx invoice export: Jev -> CSV -> Supabase (mmh-fedex-reporting).

Run by the systemd user timer fedex-weekly.timer (Monday 10:00 Pacific), or by hand:
    fedex-weekly.py                      # the normal run
    fedex-weekly.py --fetch-only NAME    # skip the request, fetch + upload export NAME
    fedex-weekly.py --file PATH          # skip Jev, upload a CSV already on disk

Steps: check the chrome-debug Chrome -> Jev requests the export (invoices dated in
the last 14 days) -> Jev fetches it from the Download centre once FedEx is done ->
split into parts of PART_ROWS rows -> POST each part to fedex-ingest /fbo with the
upload-only token (~/.config/api-keys/fedex-upload.env).

When a person is needed (Chrome closed, 1Password locked, FedEx login stuck) it
shows Erik a Windows popup (jev-notify) and retries every RETRY_MIN minutes
until HELP_HOURS have passed. Re-running is safe: rows upsert on
(invoice number, tracking number). Logs: ~/.local/state/fedex-weekly/.
"""
import argparse, csv, datetime as dt, fcntl, glob, io, json, os, re, subprocess, sys, time, urllib.error, urllib.request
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
STATE = Path.home() / ".local/state/fedex-weekly"
DOWNLOADS = Path(os.environ.get("JEV_DOWNLOADS", "/mnt/c/Users/Erik Demchuk/Downloads"))
TRACES = Path(os.environ.get("JEV_TRACES", "/mnt/c/Users/Erik Demchuk/Desktop/claude-code/jev-traces"))
INGEST = "https://trcejwpnezjuirkilssl.supabase.co/functions/v1/fedex-ingest/fbo"
ACCOUNT = "erik@mymagichealer.com"
SINCE_DAYS = 14        # overlap is fine, rows upsert
PART_ROWS = 800        # the Edge Function has a 2 s CPU limit per request
RETRY_MIN = 15         # how often to retry while waiting for Erik
HELP_HOURS = 3         # then give up for this week
FEDEX_WAIT_MIN = 120   # how long FedEx may take to prepare the file
FETCH_EVERY_MIN = 10

STATE.mkdir(parents=True, exist_ok=True)
LOG = STATE / "runs.log"


def log(msg):
    line = f"{dt.datetime.now():%F %T} {msg}"
    print(line, flush=True)
    with open(LOG, "a") as f:
        f.write(line + "\n")


def alert(key, problem, fix, then, stopped=False):
    """Windows popup to Erik (jev-notify; no Slack). Never contains secrets."""
    cal_problem("invoice-imports", f"FedEx: {problem}")
    # Login problems get the "Open 1Password" button.
    cmd = ["jev-notify", "--source", "FedEx export", "--problem", problem, "--fix", fix,
           "--then", then or ("The export stopped." if stopped else ""), "--key", f"fedex-weekly-{key}", "--every", "10"]
    if key in ("1password", "1password-entry", "fedex-login"):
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
    def __init__(self, key, problem, fix):
        super().__init__(problem)
        self.key, self.problem, self.fix = key, problem, fix


class FedexNotReady(Exception):
    pass


def check_chrome():
    try:
        urllib.request.urlopen(f"http://{gateway()}:9334/json/version", timeout=5).read()
    except Exception:
        raise NeedsErik("chrome", "Chrome (chrome-debug) is closed.", "Open it.")


def classify(text, playbook):
    """Turn a Jev log into NeedsErik / FedexNotReady, or return None when it is fine."""
    if "1Password's menu never opened" in text or "1Password did not fill" in text:
        raise NeedsErik("1password", "1Password is locked.", "Unlock it in the erik@ Chrome window.")
    if "in 1Password's menu" in text and "no entry" in text:
        raise NeedsErik("1password-entry", "1Password has no FedEx login to offer.", "Check the FedEx (Erik) item.")
    if "no open window for the Chrome profile" in text:
        raise NeedsErik("chrome-profile", "No erik@ Chrome window is open.", "Open one.")
    if re.search(r"Connection refused|URLError|RemoteDisconnected", text):
        raise NeedsErik("chrome", "Lost the connection to Chrome.", "Check it is open.")
    stop = re.search(r"STOP at step (\d+): (.*)", text)
    if not stop:
        if "DONE:" in text:
            return None
        tail = " / ".join(text.strip().splitlines()[-3:])[:300]
        raise NeedsErik("jev-crash", "Jev crashed.", "Check the Jev log.")
    step, why = int(stop[1]), stop[2][:200]
    if step <= 4:
        raise NeedsErik("fedex-login", "FedEx login is stuck, likely a verification code.", "Log in once by hand.")
    if playbook == "fedex-invoice-csv-download" and step >= 12:
        return None  # export created, FedEx is still preparing it; the fetch loop handles that
    if playbook == "fedex-download-centre-fetch" and step == 6 and "timed out" in why:
        raise FedexNotReady(why)
    raise NeedsErik("jev-stop", f"Jev stopped at step {step} ({re.split(r' [(.]', why)[0][:50]}).", "Check the FedEx tab.")


def jev(playbook, run_dir, tag, **params):
    # JEV_NOTIFY_BY_CALLER: this script sends its own popup (with the retry time), so the runner stays quiet.
    env = {**os.environ, **load_env("typesafe"), "JEV_DOWNLOADS": str(DOWNLOADS), "JEV_NOTIFY_BY_CALLER": "1"}
    cmd = [sys.executable, "jev_run.py", playbook, "--account", ACCOUNT]
    for k, v in params.items():
        cmd += ["--param", f"{k}={v}"]
    log(f"jev {playbook} {params}")
    r = subprocess.run(cmd, cwd=ENGINE, env=env, capture_output=True, text=True, timeout=1800)
    text = r.stdout + r.stderr
    (run_dir / f"{tag}.log").write_text(text)
    return classify(text, playbook)


def with_help(what, fn, deadline):
    """Run fn; while it needs Erik, DM him and retry every RETRY_MIN minutes until deadline."""
    while True:
        try:
            return fn()
        except NeedsErik as e:
            log(f"{what}: needs Erik ({e.key}): {e.problem}")
            if time.time() + RETRY_MIN * 60 > deadline:
                alert("gave-up", e.problem, e.fix.rstrip(".") + ", then run `fedex-weekly.py`.", "", stopped=True)
                raise SystemExit(1)
            until = time.strftime("%H:%M", time.localtime(deadline))
            alert(e.key, e.problem, e.fix, f"Retrying until {until}.")
            if e.key in ("1password", "1password-entry"):
                # Carry on the moment Erik unlocks it (op-unlocked is the shared check), not up to 15 min later.
                subprocess.run(["op-unlocked", "--account", ACCOUNT, "--wait", str(RETRY_MIN * 60), "--every", "30"],
                               capture_output=True, text=True, timeout=RETRY_MIN * 60 + 180)
            else:
                time.sleep(RETRY_MIN * 60)


def find_download(fname, since_ts):
    for _ in range(12):  # a finished row can take a few seconds to land on disk
        hits = [Path(p) for p in glob.glob(str(DOWNLOADS / "*"))
                if Path(p).name.lower().startswith(fname.lower()) and not p.endswith(".crdownload")
                and os.path.getmtime(p) >= since_ts - 60]
        if hits:
            f = max(hits, key=os.path.getmtime)
            size = f.stat().st_size
            time.sleep(2)
            if f.stat().st_size == size and size > 0:
                return f
        time.sleep(5)
    return None


def read_csv(path):
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "cp1252"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    rows = list(csv.reader(io.StringIO(text, newline="")))
    if not rows or "Invoice Number" not in rows[0]:
        raise NeedsErik("bad-csv", f"{path.name} isn't a FedEx invoice export.", "Check the file.")
    return rows[0], rows[1:]


def upload(path, token):
    header, body = read_csv(path)
    parts = [body[i:i + PART_ROWS] for i in range(0, len(body), PART_ROWS)] or [[]]
    stem = re.sub(r"[^A-Za-z0-9._-]", "-", path.stem)[:100]
    totals = {"rows": len(body), "imported": 0, "skipped": 0, "mismatches": 0, "invoices": set()}
    for n, part in enumerate(parts, 1):
        buf = io.StringIO()
        csv.writer(buf, lineterminator="\r\n").writerows([header, *part])
        name = f"{stem}-p{n:02d}"
        for attempt in (1, 2, 3):
            req = urllib.request.Request(f"{INGEST}?name={name}", data=buf.getvalue().encode(), method="POST",
                                         headers={"x-upload-token": token, "Content-Type": "text/csv"})
            try:
                res = json.loads(urllib.request.urlopen(req, timeout=180).read())
                break
            except urllib.error.HTTPError as e:
                detail = e.read().decode(errors="replace")[:300]
                if e.code < 500 or attempt == 3:
                    raise NeedsErik("upload", f"Supabase refused part {n} of {len(parts)} (HTTP {e.code}).", "Check the fedex-ingest logs.")
            except Exception as e:
                if attempt == 3:
                    raise NeedsErik("upload", "Can't reach Supabase.", "Check the internet.")
            time.sleep(20 * attempt)
        log(f"uploaded {name}: {res['imported']} rows, {len(res['invoices'])} invoices, {res['mismatches']} mismatches")
        totals["imported"] += res["imported"]
        totals["skipped"] += res["skipped"]
        totals["mismatches"] += res["mismatches"]
        totals["invoices"].update(res["invoices"])
    totals["invoices"] = sorted(totals["invoices"])
    return totals


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fetch-only", metavar="NAME")
    ap.add_argument("--file", type=Path)
    ap.add_argument("--since", help="YYYY-MM-DD, default today-14d")
    a = ap.parse_args()

    lock = open(STATE / "lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        sys.exit("another fedex-weekly run is active")

    token = load_env("fedex-upload").get("FEDEX_UPLOAD_TOKEN", "")
    if len(token) < 32:
        alert("token", "The upload token is missing.", "Ask Claude for a new one.", "", stopped=True)
        sys.exit(1)

    start = time.time()
    help_deadline = start + HELP_HOURS * 3600
    today = dt.date.today()
    fname = a.fetch_only or f"mmh-weekly-{today:%Y-%m-%d}"
    run_dir = TRACES / f"{today}-fedex-weekly"
    run_dir.mkdir(parents=True, exist_ok=True)
    log(f"=== start {fname}")

    if a.file:
        path = a.file
    else:
        existing = find_download(fname, 0) if a.fetch_only else None
        if not a.fetch_only:
            since = a.since or f"{today - dt.timedelta(days=SINCE_DAYS)}"
            def request():
                check_chrome()
                jev("fedex-invoice-csv-download", run_dir, "request", fname=fname, since=since)
            with_help("request", request, help_deadline)
            log("export requested")
        path = existing or find_download(fname, start)
        fedex_deadline = time.time() + FEDEX_WAIT_MIN * 60
        n = 0
        while not path:
            n += 1
            def fetch():
                check_chrome()
                try:
                    jev("fedex-download-centre-fetch", run_dir, f"fetch-{n}", fname=fname)
                    return True
                except FedexNotReady:
                    return False
                except NeedsErik as e:
                    # A browser download leaves no trace in the page, so the last
                    # step can STOP even though the file arrived.
                    if e.key == "jev-stop" and find_download(fname, start if not a.fetch_only else 0):
                        return True
                    raise
            if with_help("fetch", fetch, max(help_deadline, fedex_deadline)):
                path = find_download(fname, start if not a.fetch_only else 0)
            if path:
                break
            if time.time() > fedex_deadline:
                alert("fedex-slow", f"FedEx hasn't finished the file after {FEDEX_WAIT_MIN // 60} h.",
                      f"Later, run `fedex-weekly.py --fetch-only {fname}`.", "", stopped=True)
                sys.exit(1)
            log(f"file not ready yet, next try in {FETCH_EVERY_MIN} min")
            time.sleep(FETCH_EVERY_MIN * 60)

    log(f"file {path} ({path.stat().st_size} bytes)")
    try:
        t = upload(path, token)
    except NeedsErik as e:
        alert(e.key, e.problem, e.fix, "", stopped=True)
        sys.exit(1)
    if t["imported"] + t["skipped"] != t["rows"]:
        alert("row-count", f"Only {t['imported']} of {t['rows']} rows imported.", "Check `fedex.fbo_imports`.", "")
    summary = {"finished": f"{dt.datetime.now():%F %T}", "file": str(path), **t,
               "invoice_count": len(t["invoices"]), "minutes": round((time.time() - start) / 60, 1)}
    (STATE / "last-success.json").write_text(json.dumps(summary, indent=2))
    log(f"=== done: {t['imported']} rows, {len(t['invoices'])} invoices, {t['mismatches']} mismatches")


if __name__ == "__main__":
    try:
        main()
    except (SystemExit, KeyboardInterrupt):
        raise
    except Exception as e:  # a bug in this script must still reach Erik
        log(f"crashed: {e!r}")
        alert("crash", "The script crashed.", "Check `~/.local/state/fedex-weekly/runs.log`.", "", stopped=True)
        raise
