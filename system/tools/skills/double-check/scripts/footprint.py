#!/usr/bin/env python3
"""Size and connections of a piece of code, to compare before and after a minimizing pass.

  footprint.py <file-or-folder> [...]            -> a table per file and a total
  footprint.py --json <paths>                     -> the same as JSON (save it before, compare after)

Counts code lines (no blanks, no comment-only lines), functions, and every connection the code has to the outside:
non-standard imports, programs it starts, absolute paths it names, network addresses. Fewer connections with the
same behavior is the goal; each one that stays needs a reason ("what breaks without it").
"""
import json, os, re, sys

EXT = {".py": "#", ".js": "//", ".sh": "#", ".css": "/*", ".ts": "//", ".gs": "//"}
STDLIB = set(getattr(sys, "stdlib_module_names", ()))
PATTERNS = {
    "imports": r"^\s*(?:import|from)\s+([\w.]+)|require\(['\"]([^'\"]+)['\"]\)",
    "programs": r"subprocess\.\w+\(\s*\[?\s*['\"]([\w./-]+)|shutil\.which\(['\"]([\w.-]+)|execSync\(['\"]([\w./-]+)",
    "paths": r"['\"](~?/(?:home|mnt|tmp|etc|usr|opt|var)/[^'\"\s]*|~/[^'\"\s]+)",
    "network": r"https?://(?!www\.w3\.org)[\w.-]+",  # the SVG namespace is a name, not a connection
}


def files(paths):
    for p in paths:
        if os.path.isdir(p):
            for root, dirs, fs in os.walk(p):
                dirs[:] = [d for d in dirs if d not in ("__pycache__", ".git", "node_modules", "testdata", "ledger")]
                for f in sorted(fs):
                    if os.path.splitext(f)[1] in EXT:
                        yield os.path.join(root, f)
        elif os.path.isfile(p):
            yield p


def measure(path):
    ext = os.path.splitext(path)[1]
    text = open(path, encoding="utf-8", errors="replace").read()
    lines = [l for l in text.splitlines() if l.strip() and not l.strip().startswith((EXT[ext], "*", '"""'))]
    funcs = len(re.findall(r"^\s*(?:def|function|async function)\s+\w+|^\s*(?:const|let|var)\s+\w+\s*=\s*(?:async\s*)?\(?[\w,\s]*\)?\s*=>", text, re.M))
    conn = {}
    for k, pat in PATTERNS.items():
        hits = {next(g for g in m.groups() if g) if isinstance(m, re.Match) and any(m.groups()) else m.group(0)
                for m in re.finditer(pat, text, re.M)}
        if k == "imports":  # the code's own modules next to it are not outside connections
            own = os.path.dirname(path)
            hits = {h.split(".")[0] for h in hits if h.split(".")[0] not in STDLIB and not h.startswith(".")
                    and not os.path.exists(os.path.join(own, h.split(".")[0] + ".py"))}
        conn[k] = sorted(hits)
    return {"file": path, "lines": len(lines), "functions": funcs, **conn}


def main():
    args = [a for a in sys.argv[1:] if a != "--json"]
    if not args:
        sys.exit(__doc__)
    rows = [measure(f) for f in files(args)]
    tot = {"lines": sum(r["lines"] for r in rows), "functions": sum(r["functions"] for r in rows)}
    for k in PATTERNS:
        tot[k] = sorted({x for r in rows for x in r[k]})
    if "--json" in sys.argv:
        print(json.dumps({"files": rows, "total": tot}, indent=1))
        return
    for r in rows:
        print(f"{r['lines']:6} lines {r['functions']:4} fn  {os.path.relpath(r['file'])}")
    print(f"{tot['lines']:6} lines {tot['functions']:4} fn  TOTAL in {len(rows)} files")
    for k in PATTERNS:
        print(f"  {k:9} {len(tot[k]):3}  {', '.join(tot[k])[:300]}")


if __name__ == "__main__":
    main()
