#!/usr/bin/env python3
"""Mark the Monday runs in Erik's Google Calendar: ✓ green as soon as a run
passes, ✗ red only when the day ended without a pass (Erik, 2026-10-07: a run
that stops can still be retried or fixed the same day).

  run_calendar.py <job> ok "<short result>" [--date yyyy-mm-dd]   mark green now
  run_calendar.py end-of-day [--date yyyy-mm-dd]                   red for every job of that day without a ✓
  from run_calendar import mark, problem, failed
    mark("invoice-imports", "ok", "FedEx 1456 rows · Canada Post 1 invoice")
    problem("invoice-imports", "FedEx: 1Password is locked.")     a script waits for Erik / stopped
    failed("invoice-imports", "FedEx 1456 rows · Canada Post stopped")   the run ended without a pass

Jobs and events: ~/.config/mmh/run-calendar.json (invoice-imports, fedex-disputes),
one copy in the "MMH Data Imports" calendar and one in Erik's own, both marked.
Only that day's occurrence changes, never the series. The result goes on top of
the description with the time, and an optional link (the week's ledger tab).
problem() and failed() only write ~/.local/state/run-calendar/<job>.json; the
end-of-day check (run-calendar-check.timer, Mon 23:30) turns the event red with
that text, or "didn't run" when nothing was recorded (PC off).

Never raises: a calendar problem must not fail a run. Calendar API through
`composio proxy` (Erik's connected account), 25 s per try, two tries.
"""
import datetime as dt, html, json, os, re, subprocess, sys, time, urllib.parse
from pathlib import Path
from zoneinfo import ZoneInfo

CONF = os.environ.get("RUN_CALENDAR_CONF") or os.path.expanduser("~/.config/mmh/run-calendar.json")   # env var: tests only
STATE = Path(os.environ.get("RUN_CALENDAR_STATE") or os.path.expanduser("~/.local/state/run-calendar"))
TZ = ZoneInfo("America/Vancouver")
API = "https://www.googleapis.com/calendar/v3"
LOOK = {"ok": ("✓", "10"), "fail": ("✗", "11")}   # colorId 10 Basil (green), 11 Tomato (red)


def _call(path, body=None):
    cmd = ["composio", "proxy", API + path, "--toolkit", "googlecalendar"]
    if body is not None:
        cmd += ["-X", "PATCH", "-H", "content-type: application/json", "-d", json.dumps(body)]
    for n in (1, 2):
        try:
            p = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=25)
            d = json.loads(p.stdout)
            if "error" in d:
                raise RuntimeError(str(d["error"])[:200])
            return d
        except Exception as e:
            if n == 2:
                raise RuntimeError(f"calendar call failed: {e}")
            time.sleep(2)


def _today():
    return dt.datetime.now(TZ).date()


def _copies(job):
    return json.load(open(CONF))["events"][job]   # [{calendar, id}]


def _instance(c, day):
    cal = urllib.parse.quote(c["calendar"])
    t0 = dt.datetime.combine(day, dt.time(0), TZ)
    q = urllib.parse.urlencode({"timeMin": t0.isoformat(), "timeMax": (t0 + dt.timedelta(days=1)).isoformat()})
    inst = _call(f"/calendars/{cal}/events/{c['id']}/instances?{q}").get("items", [])
    return cal, (inst[0] if inst else None)


def mark(job, state, text, day=None, link=None, link_text="Open the ledger tab"):
    """Colour and title the day's occurrence of <job> in every copy. True when all worked."""
    try:
        copies = _copies(job)
    except Exception as e:
        print(f"run_calendar: {job} {state} not marked: {e!r}", file=sys.stderr)
        return False
    day = day or _today()
    icon, color = LOOK[state]
    line = f"{icon} {dt.datetime.now(TZ):%H:%M} {html.escape(text, quote=False)}"
    if link:
        line += f' · <a href="{html.escape(link)}">{html.escape(link_text, quote=False)}</a>'
    done = 0
    for c in copies:
        try:   # never let the calendar break a run
            cal, e = _instance(c, day)
            if not e:
                print(f"run_calendar: no {job} event on {day} in {c['calendar'][:20]}", file=sys.stderr)
                continue
            title = _call(f"/calendars/{cal}/events/{c['id']}").get("summary", "")   # the series title, never a marked one
            desc = re.sub(r"^(✓|✗) \d\d:\d\d .*?(\n\n|<br><br>)", "", e.get("description", ""), count=1, flags=re.S)
            _call(f"/calendars/{cal}/events/{urllib.parse.quote(e['id'])}",
                  {"summary": f"{icon} {title} · {text}"[:200], "colorId": color, "description": f"{line}\n\n{desc}"})
            done += 1
        except Exception as e:
            print(f"run_calendar: {job} {state} not marked in {c['calendar'][:20]}: {e}", file=sys.stderr)
    return done == len(copies)


def _save(job, **kw):
    try:
        STATE.mkdir(parents=True, exist_ok=True)
        f = STATE / f"{job}.json"
        s = json.loads(f.read_text()) if f.exists() else {}
        if s.get("day") != str(_today()):
            s = {"day": str(_today())}
        s.update(kw)
        f.write_text(json.dumps(s, ensure_ascii=False))
    except Exception as e:
        print(f"run_calendar: state for {job} not saved: {e}", file=sys.stderr)


def problem(job, text):
    """A script stopped or waits for Erik. Remembered for the end-of-day check; the event stays as it is."""
    _save(job, problem=text)


def failed(job, text):
    """The run ended without a pass. The end-of-day check turns the event red with this text."""
    _save(job, failed=text)


def end_of_day(day=None):
    """Red ✗ for every job whose occurrence on <day> has no ✓. Default day: the last Monday,
    so a check that ran late (PC off at 23:30, Persistent timer) still marks the right day."""
    day = day or (_today() - dt.timedelta(days=_today().weekday()))
    for job in json.load(open(CONF))["events"]:
        try:
            _, e = _instance(_copies(job)[0], day)
        except Exception as x:
            print(f"run_calendar: {job}: {x}", file=sys.stderr); continue
        if not e or e.get("summary", "").startswith("✓"):
            continue
        f = STATE / f"{job}.json"
        s = json.loads(f.read_text()) if f.exists() else {}
        s = s if s.get("day") == str(day) else {}
        text = " · ".join(x for x in (s.get("failed"), s.get("problem")) if x) or "didn't run"   # what ended + why
        print(f"{job} {day}: ✗ {text}")
        mark(job, "fail", text, day)


if __name__ == "__main__":
    a = sys.argv[1:]
    day = None
    if "--date" in a:
        i = a.index("--date"); day = dt.date.fromisoformat(a[i + 1]); del a[i:i + 2]
    if a == ["end-of-day"]:
        end_of_day(day); sys.exit(0)
    if len(a) != 3 or a[1] != "ok":
        sys.exit(__doc__)
    sys.exit(0 if mark(a[0], "ok", a[2], day) else 1)
