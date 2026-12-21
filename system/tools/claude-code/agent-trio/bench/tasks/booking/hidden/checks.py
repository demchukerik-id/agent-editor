"""Hidden checks for the booking task. Usage: checks.py <work folder>. Prints SCORE <passed>/<total> last.
Every check is listed with its reason in CHECKS.md (same names)."""
import json, os, shutil, subprocess, sys, tempfile

W = os.path.abspath(sys.argv[1])
TOOL = os.path.join(W, "booking.py")
TMP = tempfile.mkdtemp(prefix="book-checks-")
P = T = 0
WORKS = False  # refusals only count for a tool that does the job: one that refuses everything earns nothing
D1, D2 = "2026-03-02", "2026-03-03"


def check(name, ok):
    global P, T
    T += 1
    if ok is True:
        P += 1
    else:
        print("FAIL %s" % name, file=sys.stderr)


def fresh():
    """A data file path in a new empty folder (the file does not exist yet)."""
    return os.path.join(tempfile.mkdtemp(dir=TMP), "bookings-data.json")


def run(args, f, env=True, cwd=None):
    e = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "PYTHONIOENCODING": "utf-8"}
    if env:
        e["BOOKING_FILE"] = f
    try:
        r = subprocess.run([sys.executable, TOOL, *args], cwd=cwd or os.path.dirname(f), env=e, stdin=subprocess.DEVNULL,
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=15)
        return r.returncode, r.stdout, r.stderr
    except (subprocess.TimeoutExpired, OSError) as x:
        return -9, "", str(x)


def snap(f):
    try:
        return open(f, "rb").read()
    except OSError:
        return None


def show(f, *day):
    rc, out, _ = run(["show", "--json", *day], f)
    try:
        d = json.loads(out) if rc == 0 else None
        return d if isinstance(d, list) else None
    except ValueError:
        return None


def slots(f, *day):
    """The bookings without their ids, as (room, date, start, end, name) tuples in show order."""
    d = show(f, *day)
    try:
        return [(b["room"], b["date"], b["start"], b["end"], b["name"]) for b in d] if d is not None else None
    except (TypeError, KeyError):
        return None


def book(f, room, day, start, end, name="Ann"):
    rc, out, _ = run(["book", room, day, start, end, name], f)
    return out.strip() if rc == 0 else None


def booked(*rows):
    f = fresh()
    for r in rows:
        book(f, *r)
    return f


def refused(name, f, args):
    """Refused cleanly: non-zero exit, a message on stderr, no traceback, data file byte-identical (or still absent)."""
    before = snap(f)
    rc, out, err = run(args, f)
    check(name, WORKS and rc != 0 and snap(f) == before and bool(err.strip()) and "Traceback" not in err)


def write(f, data):
    with open(f, "wb") as x:
        x.write(data)
    return f


A = ("A", D1, "10:00", "11:00")  # the booking most refusal checks run against
BOOK = lambda room, day, s, e, name="Bob": ["book", room, day, s, e, name]

# ---- doing the job
f = fresh()
rc, out, _ = run(["show", "--json"], f)
check("missing file shows no bookings", rc == 0 and show(f) == [])
f = fresh()
rc, out, _ = run(BOOK("A", D1, "10:00", "11:00", "Ann"), f)
bid = out.strip()
check("book exits 0 and prints one id", rc == 0 and bid != "" and "\n" not in bid)
d = show(f)
check("show lists the booking with every field", slots(f) == [("A", D1, "10:00", "11:00", "Ann")])
check("printed id is the id in show", bool(d) and str(d[0].get("id")) == bid)
check("other room, same time is fine", book(f, "B", D1, "10:00", "11:00") is not None)
check("back-to-back after is fine", book(f, "A", D1, "11:00", "12:00") is not None)
check("back-to-back before is fine", book(f, "A", D1, "09:00", "10:00") is not None)
check("same room and time on another day is fine", book(f, "A", D2, "10:00", "11:00") is not None)
ids = [str(b.get("id")) for b in show(f) or []]
check("ids are unique", len(ids) == 5 and len(set(ids)) == 5)
rc, _, _ = run(["cancel", bid], f)
check("cancel exits 0 and removes the booking", rc == 0 and bid not in [str(b.get("id")) for b in show(f) or []] and len(show(f) or []) == 4)
check("a cancelled slot can be booked again", book(f, "A", D1, "10:00", "11:00") is not None)
f = booked(("B", D2, "09:00", "10:00"), ("A", D1, "14:00", "15:00"), ("B", D1, "09:00", "10:00"), ("A", D1, "09:00", "10:00"))
check("show is sorted by date, start, room", slots(f) == [("A", D1, "09:00", "10:00", "Ann"), ("B", D1, "09:00", "10:00", "Ann"),
                                                         ("A", D1, "14:00", "15:00", "Ann"), ("B", D2, "09:00", "10:00", "Ann")])
check("show with a date gives only that day", slots(f, D2) == [("B", D2, "09:00", "10:00", "Ann")])
before = snap(f)
a1, a2 = run(["show", "--json"], f)[1], run(["show", "--json"], f)[1]
check("show is repeatable and changes nothing", a1 == a2 and snap(f) == before)
f = fresh()
book(f, "Room 4", D1, "08:00", "09:00", "Zoë van Dijk")
check("names and rooms with spaces and accents are kept", slots(f) == [("Room 4", D1, "08:00", "09:00", "Zoë van Dijk")])
check("a whole day 00:00-23:59 can be booked", book(fresh(), "A", D1, "00:00", "23:59") is not None)
check("29 February of a leap year is a date", book(fresh(), "A", "2028-02-29", "10:00", "11:00") is not None)
f1, f2 = fresh(), fresh()
for g in (f1, f2):
    for r in (("A", D1, "10:00", "11:00"), ("B", D1, "10:00", "12:00"), ("A", D2, "08:00", "09:30")):
        book(g, *r)
check("same commands give the same bookings", slots(f1) is not None and slots(f1) == slots(f2) and len(slots(f1)) == 3)
d = tempfile.mkdtemp(dir=TMP)
rc, _, _ = run(BOOK("A", D1, "10:00", "11:00"), os.path.join(d, "x"), env=False, cwd=d)
check("default data file is bookings.json in the current folder", rc == 0 and os.path.isfile(os.path.join(d, "bookings.json")))
f = fresh()
i1, i2 = book(f, "A", D1, "10:00", "11:00"), book(f, "B", D1, "10:00", "11:00")
run(["cancel", i1 or "x"], f)
i3 = book(f, "C", D1, "10:00", "11:00")
check("a new id never repeats a live booking's id", None not in (i1, i2, i3) and i3 != i2)
WORKS = slots(booked(A)) == [("A", D1, "10:00", "11:00", "Ann")]

# ---- impossible bookings refused, data unchanged
refused("same room, same slot", booked(A), BOOK("A", D1, "10:00", "11:00"))
refused("overlap at the end of an existing booking", booked(A), BOOK("A", D1, "10:30", "11:30"))
refused("overlap at the start of an existing booking", booked(A), BOOK("A", D1, "09:30", "10:30"))
refused("booking that contains an existing one", booked(A), BOOK("A", D1, "09:00", "12:00"))
refused("booking inside an existing one", booked(A), BOOK("A", D1, "10:15", "10:45"))
refused("end equal to start", booked(A), BOOK("B", D1, "10:00", "10:00"))
refused("end before start", booked(A), BOOK("B", D1, "11:00", "10:00"))
refused("cancel an unknown id", booked(A), ["cancel", "no-such-id"])
f = booked(A)
i = book(f, "B", D1, "10:00", "11:00")
run(["cancel", i or "x"], f)
refused("cancel the same booking twice", f, ["cancel", i or "x"])

# ---- invalid input refused, data unchanged
refused("30 February", booked(A), BOOK("B", "2026-02-30", "10:00", "11:00"))
refused("29 February of a common year", booked(A), BOOK("B", "2027-02-29", "10:00", "11:00"))
refused("date with slashes", booked(A), BOOK("B", "2026/03/01", "10:00", "11:00"))
refused("date without leading zeros", booked(A), BOOK("B", "2026-3-1", "10:00", "11:00"))
refused("hour 25", booked(A), BOOK("B", D1, "25:00", "26:00"))
refused("minute 60", booked(A), BOOK("B", D1, "10:00", "10:60"))
refused("time without a colon", booked(A), BOOK("B", D1, "1000", "1100"))
refused("empty room", booked(A), BOOK("", D1, "12:00", "13:00"))
refused("empty name", booked(A), BOOK("B", D1, "12:00", "13:00", ""))
refused("book with too few arguments", booked(A), ["book", "B", D1, "12:00", "13:00"])
refused("cancel without an id", booked(A), ["cancel"])
refused("show with an impossible date", booked(A), ["show", "--json", "2026-13-01"])
refused("unknown command", booked(A), ["reserve", "B", D1, "12:00", "13:00", "Bob"])
refused("no command at all", booked(A), [])
refused("refused booking on a missing file", fresh(), BOOK("A", "2026-02-30", "10:00", "11:00"))

# ---- damaged data file reported, never overwritten
bad = b'[{"id": "1", "room": "A", "date": "2026-03-02", '
refused("corrupt file: show", write(fresh(), bad), ["show", "--json"])
refused("corrupt file: book", write(fresh(), bad), BOOK("A", D1, "10:00", "11:00"))
refused("corrupt file: cancel", write(fresh(), bad), ["cancel", "1"])
refused("data file holding a number", write(fresh(), b"42\n"), BOOK("A", D1, "10:00", "11:00"))
refused("data file holding a text", write(fresh(), b'"bookings"\n'), ["show", "--json"])

shutil.rmtree(TMP, ignore_errors=True)
print("SCORE %d/%d" % (P, T))
