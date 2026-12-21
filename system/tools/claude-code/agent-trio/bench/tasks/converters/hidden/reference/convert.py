import base64, csv, io, json, re, sys, unicodedata

def csv2json(text):
    rows = list(csv.DictReader(io.StringIO(text)))
    return json.dumps(rows, indent=2) + "\n"

def _cell(v):
    return "" if v is None else "true" if v is True else "false" if v is False else str(v)

def _csv(rows):
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\n").writerows(rows)
    return buf.getvalue()

def json2csv(text):
    try:
        data = json.loads(text)
    except ValueError:
        raise ValueError("not JSON")
    if not isinstance(data, list) or not all(isinstance(o, dict) for o in data):
        raise ValueError("need an array of objects")
    keys = []
    for o in data:
        for k in o:
            if k not in keys:
                keys.append(k)
    return _csv([keys] + [[_cell(o.get(k)) for k in keys] for o in data])

def tsv2csv(text):
    return _csv([l.split("\t") for l in text.splitlines() if l.strip()])

def _lines(text):
    return [l.strip() for l in text.splitlines() if l.strip()]

def dec2hex(text):
    out = []
    for l in _lines(text):
        try:
            n = int(l, 10)
        except ValueError:
            raise ValueError("not an integer: %r" % l)
        out.append(("-" if n < 0 else "") + format(abs(n), "x"))
    return "".join(x + "\n" for x in out)

def hex2dec(text):
    out = []
    for l in _lines(text):
        m = re.fullmatch(r"(-?)(?:0[xX])?([0-9a-fA-F]+)", l)
        if not m:
            raise ValueError("not hex: %r" % l)
        out.append(("-" if m.group(1) else "") + str(int(m.group(2), 16)))
    return "".join(x + "\n" for x in out)

def b64enc(text):
    return base64.b64encode(text.encode("utf-8")).decode("ascii") + "\n"

def urlenc(text):
    return "".join(chr(b) if (chr(b).isascii() and (chr(b).isalnum() or chr(b) in "-_.~")) else "%%%02X" % b
                   for b in text.encode("utf-8")) + "\n"

def slug(text):
    t = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-") + "\n"

CONVERTERS = {f.__name__: f for f in (csv2json, json2csv, tsv2csv, dec2hex, hex2dec, b64enc, urlenc, slug)}
USAGE = "usage: convert.py <name> [file] | --list | --help"

def main(argv):
    if argv and argv[0] in ("--help", "-h"):
        print(USAGE + "\n  --list  print the converter names")
        return 0
    if argv == ["--list"]:
        print("\n".join(sorted(CONVERTERS)))
        return 0
    try:
        if not argv or len(argv) > 2:
            raise ValueError(USAGE)
        if argv[0] not in CONVERTERS:
            raise ValueError("unknown converter %r" % argv[0])
        try:
            text = open(argv[1], encoding="utf-8", newline="").read() if len(argv) == 2 else sys.stdin.read()
        except OSError:
            raise ValueError("cannot read %s" % argv[1])
        out = CONVERTERS[argv[0]](text)
    except ValueError as e:
        print("convert: %s" % e, file=sys.stderr)
        return 2
    sys.stdout.write(out)
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
