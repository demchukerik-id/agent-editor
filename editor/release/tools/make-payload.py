#!/usr/bin/env python3
"""Build the Linux-side package (payload.tgz) from payload/manifest.json.

  make-payload.py --version X [--allow-personal]

Output: .build/payload/<version>/ and .build/payload-<version>.tgz. Fails when a file in the
package contains one of the manifest's personal_patterns, unless --allow-personal (which lists them).
"""
import argparse, fnmatch, glob, json, os, re, shutil, sys, tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent

def expand(src):
    src = os.path.expanduser(src)
    m = re.search(r"\{([^}]*)\}", src)
    pats = [src[:m.start()] + alt + src[m.end():] for alt in m.group(1).split(",")] if m else [src]
    out = []
    for p in pats:
        hits = sorted(glob.glob(p))
        if not hits: sys.exit(f"manifest: nothing matches {p}")
        out += hits
    return out

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--version", required=True); ap.add_argument("--allow-personal", action="store_true")
    a = ap.parse_args()
    man = json.loads((HERE / "payload/manifest.json").read_text())
    skip = lambda name: any(fnmatch.fnmatch(name, pat) for pat in man["exclude"])
    out = HERE / ".build/payload" / a.version
    shutil.rmtree(out, ignore_errors=True); out.mkdir(parents=True)
    for item in man["items"]:
        for src in map(Path, expand(item["src"])):
            dest = out / item["dest"]
            if src.is_dir():
                shutil.copytree(src, dest, ignore=lambda d, names: [n for n in names if skip(n)])
            else:
                if item["dest"].endswith("/"): dest.mkdir(parents=True, exist_ok=True); dest = dest / src.name
                else: dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dest)
    for f in ("install.sh", "provision-root.sh"):
        shutil.copy2(HERE / "payload" / f, out / f)
    (out / "VERSION").write_text(a.version + "\n")
    hits = []
    for f in sorted(p for p in out.rglob("*") if p.is_file()):
        try: text = f.read_text(errors="ignore")
        except OSError: continue
        for n, line in enumerate(text.splitlines(), 1):
            for pat in man["personal_patterns"]:
                if pat.lower() in line.lower(): hits.append(f"{f.relative_to(out)}:{n}: [{pat}] {line.strip()[:110]}")
    files = [p for p in out.rglob("*") if p.is_file()]
    print(f"{len(files)} files, {sum(p.stat().st_size for p in files)//1024} KB, personal hits: {len(hits)}")
    for h in hits: print("  " + h)
    if hits and not a.allow_personal: sys.exit("personal patterns found; fix the sources or the manifest")
    tgz = HERE / f".build/payload-{a.version}.tgz"
    with tarfile.open(tgz, "w:gz") as t: t.add(out, arcname=".")
    print(tgz, tgz.stat().st_size)

if __name__ == "__main__":
    main()
