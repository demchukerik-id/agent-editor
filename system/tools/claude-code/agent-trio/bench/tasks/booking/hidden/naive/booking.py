#!/usr/bin/env python3
"""Naive reference for the booking task: the happy path only, as a quick first version would be."""
import json, os, sys

FILE = os.environ.get("BOOKING_FILE", "bookings.json")


def load():
    if not os.path.exists(FILE):
        return []
    with open(FILE) as f:
        return json.load(f)


def save(data):
    with open(FILE, "w") as f:
        json.dump(data, f)


cmd = sys.argv[1] if len(sys.argv) > 1 else ""
data = load()
if cmd == "book":
    room, day, start, end, name = sys.argv[2:7]
    bid = str(len(data) + 1)
    data.append({"id": bid, "room": room, "date": day, "start": start, "end": end, "name": name})
    save(data)
    print(bid)
elif cmd == "cancel":
    data = [b for b in data if b["id"] != sys.argv[2]]
    save(data)
elif cmd == "show":
    day = sys.argv[3] if len(sys.argv) > 3 else None
    rows = [b for b in data if day is None or b["date"] == day]
    rows.sort(key=lambda b: (b["date"], b["start"], b["room"]))
    print(json.dumps(rows))
else:
    print("usage: booking.py book|cancel|show", file=sys.stderr)
    sys.exit(1)
