#!/usr/bin/env python3
"""Reference solution for the booking task: a careful meeting-room booking tool."""
import json, os, re, sys, tempfile
from datetime import date

DATE = re.compile(r"(\d{4})-(\d{2})-(\d{2})")
TIME = re.compile(r"(\d{2}):(\d{2})")
FIELDS = ("id", "room", "date", "start", "end", "name")
USAGE = "usage: booking.py book <room> <date> <start> <end> <name> | cancel <id> | show --json [<date>]"


class Refused(Exception):
    pass


def path():
    return os.environ.get("BOOKING_FILE") or "bookings.json"


def valid_date(s):
    m = DATE.fullmatch(s)
    if not m:
        return False
    try:
        date(int(m[1]), int(m[2]), int(m[3]))
        return True
    except ValueError:
        return False


def valid_time(s):
    m = TIME.fullmatch(s)
    return bool(m) and int(m[1]) < 24 and int(m[2]) < 60


def valid_text(s):
    return isinstance(s, str) and s.strip() != "" and "\n" not in s


def valid_booking(b):
    return (isinstance(b, dict) and set(b) == set(FIELDS) and all(isinstance(b[k], str) for k in FIELDS)
            and valid_text(b["room"]) and valid_text(b["name"]) and valid_date(b["date"])
            and valid_time(b["start"]) and valid_time(b["end"]) and b["start"] < b["end"])


def load():
    p = path()
    try:
        with open(p, encoding="utf-8") as f:
            text = f.read()
    except FileNotFoundError:
        return {"next_id": 1, "bookings": []}
    except OSError as e:
        raise Refused(f"cannot read {p}: {e.strerror}")
    try:
        data = json.loads(text)
    except ValueError:
        raise Refused(f"{p} is not valid JSON; fix or remove it (left unchanged)")
    ok = (isinstance(data, dict) and type(data.get("next_id")) is int and isinstance(data.get("bookings"), list)
          and all(valid_booking(b) for b in data["bookings"]))
    if ok:
        ids = [b["id"] for b in data["bookings"]]
        ok = len(set(ids)) == len(ids) and all(i.isdigit() and int(i) < data["next_id"] for i in ids)
    if not ok:
        raise Refused(f"{p} does not hold valid bookings (left unchanged)")
    return data


def save(data):
    p = path()
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(os.path.abspath(p)), prefix=".booking-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=1, ensure_ascii=False)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, p)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def book(room, day, start, end, name):
    if not valid_text(room):
        raise Refused("room must not be empty")
    if not valid_text(name):
        raise Refused("name must not be empty")
    if not valid_date(day):
        raise Refused(f"bad date {day!r}: use a real date as YYYY-MM-DD")
    for t in (start, end):
        if not valid_time(t):
            raise Refused(f"bad time {t!r}: use HH:MM, 00:00 to 23:59")
    if not start < end:
        raise Refused(f"the end {end} must be after the start {start}")
    data = load()
    for b in data["bookings"]:
        if b["room"] == room and b["date"] == day and start < b["end"] and b["start"] < end:
            raise Refused(f"{room} is already booked {b['start']}-{b['end']} on {day} (booking {b['id']})")
    bid = str(data["next_id"])
    data["next_id"] += 1
    data["bookings"].append({"id": bid, "room": room, "date": day, "start": start, "end": end, "name": name})
    save(data)
    print(bid)


def cancel(bid):
    data = load()
    keep = [b for b in data["bookings"] if b["id"] != bid]
    if len(keep) == len(data["bookings"]):
        raise Refused(f"no booking with id {bid!r}")
    data["bookings"] = keep
    save(data)


def show(day=None):
    if day is not None and not valid_date(day):
        raise Refused(f"bad date {day!r}: use a real date as YYYY-MM-DD")
    rows = [{k: b[k] for k in FIELDS} for b in load()["bookings"] if day is None or b["date"] == day]
    rows.sort(key=lambda b: (b["date"], b["start"], b["room"], int(b["id"])))
    print(json.dumps(rows, ensure_ascii=False))


def main(argv):
    cmd, args = (argv[0], argv[1:]) if argv else ("", [])
    if cmd == "book" and len(args) == 5:
        book(*args)
    elif cmd == "cancel" and len(args) == 1:
        cancel(args[0])
    elif cmd == "show" and args[:1] == ["--json"] and len(args) <= 2:
        show(args[1] if len(args) == 2 else None)
    else:
        raise Refused(USAGE)


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except Refused as e:
        print(f"booking: {e}", file=sys.stderr)
        sys.exit(1)
