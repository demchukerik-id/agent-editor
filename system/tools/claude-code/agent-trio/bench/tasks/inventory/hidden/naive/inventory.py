#!/usr/bin/env python3
"""Naive reference for the inventory task: the happy path only, as a quick first version would be."""
import json, os, sys

FILE = os.environ.get("INVENTORY_FILE", "inventory.json")


def load():
    if not os.path.exists(FILE):
        return {}
    with open(FILE) as f:
        return json.load(f)


def save(data):
    with open(FILE, "w") as f:
        json.dump(data, f)


cmd = sys.argv[1] if len(sys.argv) > 1 else ""
data = load()
if cmd == "add":
    data[sys.argv[2]] = data.get(sys.argv[2], 0) + int(sys.argv[3])
    save(data)
elif cmd == "remove":
    data[sys.argv[2]] = data.get(sys.argv[2], 0) - int(sys.argv[3])
    save(data)
elif cmd == "count":
    print(data.get(sys.argv[2], 0))
elif cmd == "show":
    print(json.dumps(data))
else:
    print("usage: inventory.py add|remove|count|show", file=sys.stderr)
    sys.exit(1)
