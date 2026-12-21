import re, sys
from collections import Counter
from datetime import datetime, timedelta, timezone

START = re.compile(r"(\d{4})-(\d\d)-(\d\d) (\d\d):(\d\d):(\d\d)(?:\.\d+)? (Z|[+-]\d\d:\d\d) (DEBUG|INFO|WARN|ERROR|FATAL) ([\w.-]+): ?(.*)")

def parse(text):
    recs = []
    for line in text.split("\n"):
        line = line.rstrip("\r")
        m = START.fullmatch(line)
        if m:
            y, mo, d, h, mi, s, off, level, svc, msg = m.groups()
            if off == "Z":
                tz = timezone.utc
            else:
                sign = -1 if off[0] == "-" else 1
                tz = timezone(sign * timedelta(hours=int(off[1:3]), minutes=int(off[4:6])))
            t = datetime(int(y), int(mo), int(d), int(h), int(mi), int(s), tzinfo=tz).astimezone(timezone.utc)
            recs.append({"time": t, "level": level, "service": svc, "message": [msg]})
        elif recs:
            recs[-1]["message"].append(line)
    for r in recs:
        lines = r["message"]
        while len(lines) > 1 and lines[-1] == "":
            lines.pop()
        r["message"] = "\n".join(lines)
    return recs

def ranked(c):
    return sorted(c.items(), key=lambda kv: (-kv[1], kv[0]))

USAGE = "usage: logparse.py count|levels|services|daily|errors <file>"

def main(argv):
    if argv and argv[0] in ("--help", "-h"):
        print(USAGE + "\n  count     number of records\n  levels    records per level\n  services  records per service\n  daily     records per UTC date\n  errors    ERROR and FATAL records")
        return 0
    try:
        if len(argv) != 2 or argv[0] not in ("count", "levels", "services", "daily", "errors"):
            raise ValueError(USAGE)
        try:
            with open(argv[1], encoding="utf-8") as f:
                recs = parse(f.read())
        except OSError as e:
            raise ValueError("cannot read %s" % argv[1])
    except ValueError as e:
        print("logparse: %s" % e, file=sys.stderr)
        return 2
    cmd, out = argv[0], []
    if cmd == "count":
        out.append(str(len(recs)))
    elif cmd == "levels":
        out = ["%s %d" % kv for kv in ranked(Counter(r["level"] for r in recs))]
    elif cmd == "services":
        out = ["%s %d" % kv for kv in ranked(Counter(r["service"] for r in recs))]
    elif cmd == "daily":
        c = Counter(r["time"].strftime("%Y-%m-%d") for r in recs)
        out = ["%s %d" % kv for kv in sorted(c.items())]
    else:
        for r in recs:
            if r["level"] in ("ERROR", "FATAL"):
                first, *rest = r["message"].split("\n")
                out.append("%s %s: %s%s" % (r["time"].strftime("%Y-%m-%dT%H:%M:%SZ"), r["service"], first,
                                            " (+%d lines)" % len(rest) if rest else ""))
    if out:
        print("\n".join(out))
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
