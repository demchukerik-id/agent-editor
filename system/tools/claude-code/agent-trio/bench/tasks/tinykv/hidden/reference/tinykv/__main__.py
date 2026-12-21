import os, sys, time
from .db import DB

if len(sys.argv) != 2:
    print("tinykv: usage: python3 -m tinykv <logfile>", file=sys.stderr)
    sys.exit(2)
now = os.environ.get("TINYKV_NOW")
db = DB(sys.argv[1], (lambda: float(now)) if now else time.time)
for line in sys.stdin:
    out = db.execute(line.rstrip("\n"))
    if out != "":
        print(out)
db.close()
