#!/usr/bin/env python3
"""Monday invoice imports, one run: FedEx, then Canada Post. Started by
invoice-imports-weekly.timer (Mon 10:00 America/Vancouver) on Erik's PC.

  invoice-imports-weekly.py [--dry-run]

1. fedex-weekly.py      FedEx invoices (CSV) -> FedEx reporting connector
2. canadapost-weekly.py Canada Post invoices (PDF) -> Canada Post connector
   Runs even when FedEx stopped. One after the other, so the two never share
   the Jev Chrome window (they used to be two timers, 30 min apart).
3. Both passed: the day's "Invoice imports · FedEx + Canada Post" event turns ✓
   green with both results (run_calendar.py). Otherwise the failure is only
   remembered: the end-of-day check turns the event ✗ red if no rerun passed.
Each script keeps its own Windows popups (jev-notify), retries, logs and state (~/.local/state/<name>/).
--dry-run checks the scripts and settings and prints what would run; nothing runs.
"""
import datetime as dt, json, subprocess, sys, time
from pathlib import Path

HOME = Path.home()
SKILLS = HOME / "agent-editor/tools/skills/jev-suite"
JOBS = [   # (name in the calendar, script, state folder)
    ("FedEx", SKILLS / "jev-fedex-invoice-export/fedex-weekly.py", HOME / ".local/state/fedex-weekly"),
    ("Canada Post", SKILLS / "jev-canadapost-invoice-export/canadapost-weekly.py", HOME / ".local/state/canadapost-weekly"),
]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_calendar import mark, failed  # noqa: E402


def result(name, state, since):
    """Short result from the script's last-success.json, if it was written by this run."""
    try:
        s = json.loads((state / "last-success.json").read_text())
        if dt.datetime.strptime(s["finished"], "%Y-%m-%d %H:%M:%S").timestamp() < int(since):   # finished is saved to the second
            return None
    except (OSError, ValueError, KeyError):
        return None
    if name == "FedEx":
        return f"{s.get('imported', 0)} rows"
    inv = s.get("invoices", [])
    return f"{len(inv)} invoice{'s' if len(inv) != 1 else ''}" if inv else "no new invoices"


def main():
    dry = "--dry-run" in sys.argv[1:]
    parts, ok = [], True
    for name, script, state in JOBS:
        if dry:
            print(f"would run {name}: {script} ({'found' if script.exists() else 'MISSING'})")
            continue
        start = time.time()
        code = subprocess.run([sys.executable, str(script)], stdin=subprocess.DEVNULL).returncode
        r = result(name, state, start) if code == 0 else None
        ok &= r is not None
        parts.append(f"{name} {r}" if r else f"{name} stopped")
        print(f"{name}: exit {code}, {r or 'no result'}", flush=True)
    if dry:
        conf = json.load(open(HOME / ".config/mmh/run-calendar.json"))
        print("calendar event copies:", len(conf["events"].get("invoice-imports", [])))
        return 0
    if ok:
        mark("invoice-imports", "ok", " · ".join(parts))
    else:   # red only at the end of the day, if no rerun passed by then
        failed("invoice-imports", " · ".join(parts))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
