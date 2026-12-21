#!/usr/bin/env python3
"""Benchmark one task: write the checks before building, verify each with evidence, pass the gate, log what Erik
sends back, track numbers toward a target, describe the project, render one page, close into the shared ledger.
State: <dir>/BENCH.json (checks, send-backs, numbers) and <dir>/img/ (screenshots). `bench.py <command> -h` for options.

  init DIR "task" --said "Erik's words" --size 2h [--transcript FILE|auto]
  add DIR B1 CAT "check" "how to verify" [--said] [--for-round R2] [--run "<command>"]
  skip DIR CAT[,CAT] "reason"                    a category that cannot apply
  set DIR B1|M1 STATUS "evidence"                checks: pass fail built open na user · numbers: waived "reason"
  round DIR bug|reiteration "his words" --cause C [--missed B1] [--by erik|cotest|agent] [--ref P12] [--prompts 2]
  edit DIR B1|M1 [--check --verify --said | --name --desc --how --target]
  drop DIR B1|M1 "why it does not belong"
  metric DIR M1 "name" --unit s --better lower --target 0.5 --how "<command printing the number>" [--desc] [--baseline]
  measure DIR M1 [value] [--run 3] [--note "what changed"]
  page DIR page.json                             project description, features, system map (references/page.md)
  mark DIR hero|F1 "x,y,w,h" "label" | --clear  highlight a region of a picture; prints a preview PNG
  score DIR                                      score line; exit 1 until GATE PASS
  render DIR [--out F]                           the page, in Erik's MMH design (html-file skill)
  close DIR [--force]                            ledger entry with the global benchmarks S1-S7
  history [--last N]                             past tasks and the global benchmarks
"""
import argparse, contextlib, datetime as dt, fcntl, glob, hashlib, json, os, re, shutil, socket, struct, subprocess, sys, tempfile

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEDGER = os.path.join(SKILL, "references", "ledger")
V = 2
CATS = ["intent", "deploy", "visual", "coverage", "function", "data", "edge", "persist", "env", "integration",
        "perf", "scope", "cleanup", "safety", "report"]
# the gate asks for every category only on big tasks; a 30-minute task would otherwise be a page of skip reasons
TIER = {"30m": ["intent", "function", "deploy"], "2h": ["intent", "function", "deploy", "visual", "persist", "edge", "report"]}
SIZES = ["30m", "2h", "8h", "1d"]
CAUSES = ["verify", "misread", "scope", "bug", "changed-mind", "style", "other"]
STATUSES = ["pass", "fail", "built", "open", "na", "user"]
DONE = ("pass", "na", "user")
PENALTY = {("erik", "bug"): 15, ("erik", "reiteration"): 10, ("cotest", "bug"): 5, ("cotest", "reiteration"): 5}
FALSE_PASS = UNVERIFIED = SHORT = 5


# ---------- small helpers ----------

def now():
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def die(msg):
    print(msg, file=sys.stderr)
    sys.exit(2)


def one_line(s):
    return re.sub(r"\s+", " ", s or "").strip()


def plural(k, w):
    return f"{k} {w}" + ("" if k == 1 else "s")


def fmt(v):
    if v is None:
        return "—"
    if v and abs(v) < 0.01:
        return f"{v:.2g}"  # 0.00042 stays readable instead of rounding to 0
    return f"{v:,.3f}".rstrip("0").rstrip(".")


def reason(text, what="why"):
    if len((text or "").strip()) < 8:
        die(f"say {what} in a real sentence (Erik reads it)")
    return one_line(text)


def erik(b):
    return [r for r in b["rounds"] if r["by"] == "erik"]


# ---------- state ----------

def ts(s):
    """Stored times are ISO with a zone; compare them as times, not text (text misorders across a clock change)."""
    return dt.datetime.fromisoformat(s)


@contextlib.contextmanager
def state(d, write=False):
    """BENCH.json under a lock. The lock file lives in /tmp, not next to BENCH.json, so synced folders stay clean."""
    p = os.path.join(d, "BENCH.json")
    if not os.path.exists(p):
        die(f"no {p}; start with: bench.py init {d} \"<task>\" --said \"<Erik's words>\" --size 2h")
    lock = os.path.join(tempfile.gettempdir(), "bench-" + hashlib.sha1(os.path.abspath(p).encode()).hexdigest()[:12] + ".lock")
    with open(lock, "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        b = json.load(open(p, encoding="utf-8"))
        if b.get("v") != V:
            die(f"{p} is format v{b.get('v', 1)}; this script reads v{V}")
        yield b
        if write:
            tmp = f"{p}.{os.getpid()}.tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(b, f, indent=2, ensure_ascii=False)
            os.replace(tmp, p)


def item(b, ref, kind="BM"):
    """A check (B#) or a number (M#) by id; kind limits which one is allowed here."""
    ref = ref.upper()
    if not re.fullmatch(f"[{kind}]\\d+", ref):
        die(f"{ref}: expected {' or '.join(k + '#' for k in kind)} (B for checks, M for numbers)")
    pool = b["metrics"] if ref.startswith("M") else b["checks"]
    return next((x for x in pool if x["id"] == ref), None) or die(f"no {ref}; ids: {', '.join(x['id'] for x in pool) or 'none'}")


def push_history(c):
    c["history"].append({"status": c["status"], "evidence": c["evidence"], "at": c["at"]})


def strong(ev):
    """Evidence points at something checkable: a number, a path or quoted output."""
    return len(ev) >= 15 and bool(re.search(r"\d|/|`|\"|'", ev))


# ---------- numbers ----------

def m_now(m):
    return m["measures"][-1]["value"] if m["measures"] else None


def m_state(m):
    """ok (at target, a baseline already there counts), bad (short of it), waived, none (no measurement). One answer for
    the page, the gate, the score and the ledger."""
    v = m_now(m)
    if v is None:
        return "none"
    if (v <= m["target"]) if m["better"] == "lower" else (v >= m["target"]):
        return "ok"
    return "waived" if m.get("waived") else "bad"


def m_progress(m):
    if m_state(m) == "ok":
        return 100
    if len(m["measures"]) < 2:
        return 0
    base, span = m["measures"][0]["value"], m["target"] - m["measures"][0]["value"]
    return 100 if span == 0 else max(0, min(100, round(100 * (m_now(m) - base) / span)))


# ---------- the gate ----------

def score(b):
    lost = sum(PENALTY.get((r["by"], r["kind"]), 0) + (FALSE_PASS if r.get("false_pass") and r["by"] != "agent" else 0)
               for r in b["rounds"])
    unver = [c["id"] for c in b["checks"] if c["status"] not in DONE]
    short = [m["id"] for m in b["metrics"] if m_state(m) in ("bad", "none")]
    return 100 - lost - UNVERIFIED * len(unver) - SHORT * len(short), unver


def gate(b):
    """Every reason the task is not ready to report as done. Empty = GATE PASS."""
    if not b["checks"]:
        return ["no checks written"]
    why = []
    if not any(c["cat"] == "intent" and c.get("said") for c in b["checks"]):
        why.append("no intent check quoting Erik (--said)")
    need = TIER.get(b.get("size"), CATS)
    missing = [c for c in need if c not in {c["cat"] for c in b["checks"]} | set(b["skips"])]
    if missing:
        why.append("categories neither checked nor skipped: " + ", ".join(missing))
    for m in b["metrics"]:
        st = m_state(m)
        if st == "none":
            why.append(f"{m['id']} has no measurement")
        elif st == "bad":
            why.append(f"{m['id']} at {fmt(m_now(m))} {m['unit']}, target {fmt(m['target'])} (keep optimizing, or set {m['id']} waived)")
    open_ = score(b)[1]
    if open_:
        why.append("not verified: " + ", ".join(open_))
    covered = {c.get("for_round") for c in b["checks"]}
    for r in b["rounds"]:
        if r["by"] == "agent":
            continue
        if r.get("missed"):
            c = next((c for c in b["checks"] if c["id"] == r["missed"]), None)
            if c and c["status"] not in DONE:
                why.append(f"{r['id']} ({r['missed']}) not re-verified after the send-back")
        elif r["id"] not in covered:
            why.append(f"{r['id']} has no check yet: add one with --for-round {r['id']}")
    return why


# ---------- images ----------

def img_size(path):
    """Width and height from the file header (PNG, JPEG, WebP), so no image tool is needed."""
    with open(path, "rb") as f:
        h = f.read(32)
        if h[:8] == b"\x89PNG\r\n\x1a\n":
            return struct.unpack(">II", h[16:24])
        if h[:4] == b"RIFF" and h[8:12] == b"WEBP":
            if h[12:16] == b"VP8X":
                return 1 + int.from_bytes(h[24:27], "little"), 1 + int.from_bytes(h[27:30], "little")
            if h[12:16] == b"VP8L":
                bits = int.from_bytes(h[21:25], "little")
                return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
            f.seek(26)
            w, hh = struct.unpack("<HH", f.read(4))
            return w & 0x3FFF, hh & 0x3FFF
        if h[:2] == b"\xff\xd8":
            f.seek(2)
            while True:
                m = f.read(4)
                if len(m) < 4 or m[0] != 0xFF:
                    break
                if 0xC0 <= m[1] <= 0xCF and m[1] not in (0xC4, 0xC8, 0xCC):
                    hh, w = struct.unpack(">xHH", f.read(5))
                    return w, hh
                f.seek(struct.unpack(">H", m[2:])[0] - 2, 1)
    return None, None


def add_image(d, path, caption=""):
    """Copy a screenshot into <dir>/img/ when it is added, as lossless WebP when that is smaller (about 60% for
    screenshots), so the page never loses it when a scratch folder is cleaned."""
    path = os.path.abspath(os.path.expanduser(path))
    if not os.path.isfile(path):
        die(f"image not found: {path}")
    if os.path.getsize(path) > 15 * 1024 * 1024:
        die(f"{path} is over 15 MB; a page with it would be too heavy to open (resize it first)")
    raw = open(path, "rb").read()
    if not (raw[:8] == b"\x89PNG\r\n\x1a\n" or raw[:2] == b"\xff\xd8" or raw[:4] == b"RIFF" and raw[8:12] == b"WEBP" or raw[:4] == b"GIF8"):
        die(f"{path} is not a PNG, JPEG, WebP or GIF picture; only pictures go into the page")  # never embed a text or key file
    os.makedirs(os.path.join(d, "img"), exist_ok=True)
    name = hashlib.sha1(raw).hexdigest()[:12]
    ext = os.path.splitext(path)[1].lower() or ".png"
    dst = os.path.join(d, "img", name + ext)
    if shutil.which("ffmpeg"):
        webp = os.path.join(d, "img", name + ".webp")
        enc = ["-quality", "90"] if ext in (".jpg", ".jpeg") else ["-lossless", "1", "-compression_level", "6"]
        w, _ = img_size(path)
        scale = ["-vf", "scale=1920:-2"] if w and w > 1920 else []
        r = subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", path, *scale, "-c:v", "libwebp", *enc, webp], capture_output=True)
        if r.returncode == 0 and os.path.getsize(webp) < len(raw):
            dst = webp
        elif os.path.exists(webp):
            os.remove(webp)
    if not os.path.exists(dst):
        shutil.copyfile(path, dst)
    w, h = img_size(dst)
    return {"path": os.path.relpath(dst, d), "caption": one_line(caption), "w": w, "h": h, "marks": []}


# ---------- commands ----------

def find_transcript():
    """This session's transcript. Claude Code names it after CLAUDE_CODE_SESSION_ID; the newest file in the folder can be
    another agent's chat when several run in the same folder, so it is only the fallback when the id is not set."""
    proj = os.path.expanduser("~/.claude/projects/" + re.sub(r"[^A-Za-z0-9]", "-", os.getcwd()))
    sid = os.environ.get("CLAUDE_CODE_SESSION_ID")
    if sid:
        hits = glob.glob(os.path.expanduser(f"~/.claude/projects/*/{sid}.jsonl"))
        return hits[0] if hits else die(f"no transcript for session {sid}; pass the path instead of auto")
    js = sorted(glob.glob(os.path.join(proj, "*.jsonl")), key=os.path.getmtime)
    return js[-1] if js else die(f"no transcript in {proj}; pass the path instead of auto")


def speed(*args):
    """Feature-speed log (`speed` tool, ~/.claude/scripts/speed): a task's start, a bug after it was reported done,
    and its close are recorded there too, under the task folder, so request -> done and bugs after install are counted
    without a separate step. Skipped where the tool is missing; never fails a bench command."""
    if shutil.which("speed"):
        subprocess.run(["speed", *args], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def c_init(a):
    p = os.path.join(a.dir, "BENCH.json")
    if os.path.exists(p):
        die("BENCH.json exists; not overwriting")
    transcript = find_transcript() if a.transcript == "auto" else os.path.abspath(a.transcript) if a.transcript else None
    b = {"v": V, "id": hashlib.sha1(f"{a.task}{now()}".encode()).hexdigest()[:6], "host": socket.gethostname().lower(),
         "task": one_line(a.task), "said": a.said, "size": a.size, "created": now(), "delivered": None, "transcript": transcript,
         "checks": [], "rounds": [], "metrics": [], "skips": {}, "dropped": [], "page": {}}
    os.makedirs(a.dir, exist_ok=True)
    try:  # everything is ready before the file appears, and two agents starting the same task: one wins
        fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL)
    except FileExistsError:
        die("BENCH.json exists; not overwriting")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(b, f, indent=2, ensure_ascii=False)
    print(f"created {os.path.abspath(p)}" + ("" if a.size else "  (no --size: the gate asks for all 15 categories)")
          + (f"  transcript {transcript}" if transcript else "  (no --transcript: close will ask for it)"))
    speed("start", os.path.abspath(a.dir), one_line(a.task))


def c_add(a):
    cat = a.cat.lower()
    if cat not in CATS:
        die(f"category must be one of: {', '.join(CATS)}")
    if not a.check.strip() or not a.verify.strip():
        die("check and verify must not be empty")
    if len(a.check.replace("**", "")) > 70:
        print(f"note: keep a check under 70 characters; move detail into verify")
    cid = a.id.upper()
    if not re.fullmatch(r"B\d+", cid):
        die(f"{cid}: a check id is B and a number, like B4")
    with state(a.dir, True) as b:
        if any(c["id"] == cid for c in b["checks"]):
            die(f"{cid} exists (use edit)")
        c = {"id": cid, "cat": cat, "check": one_line(a.check), "verify": one_line(a.verify), "said": a.said,
             "status": "open", "evidence": "", "history": [], "at": now()}
        if a.run:
            c["run"] = a.run.strip()
        if a.for_round:
            if not any(r["id"] == a.for_round.upper() for r in b["rounds"]):
                die(f"no round {a.for_round.upper()}")
            c["for_round"] = a.for_round.upper()
        b["checks"].append(c)
    print(f"added {cid}")


def c_skip(a):
    cats = [c.strip().lower() for c in a.cats.split(",") if c.strip()]
    bad = [c for c in cats if c not in CATS]
    if bad:
        die(f"unknown categories: {', '.join(bad)}")
    why = reason(a.reason, "why it cannot apply")
    with state(a.dir, True) as b:
        b["skips"].update({c: why for c in cats})
    print("skipped " + ", ".join(cats))


def c_set(a):
    ev = one_line(a.evidence)
    with state(a.dir, True) as b:
        x = item(b, a.id)
        if x["id"].startswith("M"):
            if a.status != "waived":
                die("a number is set by measuring it; the only status to set is: waived \"<real reason>\"")
            x["waived"] = reason(ev, "the real reason the target is not reached")
            print(f"{x['id']} waived")
            return
        if a.status not in STATUSES:
            die(f"status must be one of {', '.join(STATUSES)}")
        if a.status in ("pass", "fail", "na", "user") and not ev:
            die(f"{a.status} needs evidence: output, numbers, a path, or the reason")
        if a.status == "pass" and not strong(ev):
            die("weak evidence: quote the output, a number or a path (at least 15 characters)")
        if a.status == "na" and x["cat"] == "intent":
            die("an intent check cannot be n/a: Erik asked for it. Use user if only he can verify it")
        if a.status in ("na", "user") and len(ev) < 15:
            die(f"{a.status} needs the reason in a sentence: {'why it cannot apply' if a.status == 'na' else 'the one step only Erik can do'}")
        if a.status == "na" and any(r.get("missed") == x["id"] for r in b["rounds"]):
            die(f"{x['id']} caught one of Erik's send-backs; it cannot become n/a. Fix it and set pass")
        if x["evidence"]:
            push_history(x)
        x.update(status=a.status, evidence=ev, at=now())
    if len(ev) > 220:
        print("note: evidence is long; say what was seen and the result in 1-2 plain sentences")
    print(f"{x['id']} -> {a.status}")


def c_round(a):
    with state(a.dir, True) as b:
        rid = f"R{len(b['rounds']) + 1}"
        r = {"id": rid, "kind": a.kind, "by": a.by, "cause": a.cause, "said": one_line(a.said), "ref": a.ref,
             "prompts": a.prompts, "missed": None, "false_pass": False, "at": now()}
        if a.missed:
            c = item(b, a.missed, "B")
            r.update(missed=c["id"], false_pass=c["status"] == "pass")
            push_history(c)
            c.update(status="fail", evidence=f"{rid}: {r['said']}", at=now())
        b["rounds"].append(r)
        delivered = b.get("delivered")
    if a.cause == "bug" and delivered:
        speed("bug", os.path.abspath(a.dir), r["said"] or "bug after done")
    print(f"logged {rid} {a.kind} ({a.cause}) by {a.by}. " + (f"{r['missed']} set to fail: fix it, re-verify, set pass." if r["missed"]
          else f"Add the check that would have caught it: bench.py add {a.dir} B<n> <cat> \"...\" \"...\" --for-round {rid}"))


def c_edit(a):
    given = {k for k in ("check", "verify", "said", "run", "name", "desc", "how", "target") if getattr(a, k) is not None}
    if not given:
        die("nothing to change: give --check/--verify/--said for a check, --name/--desc/--how/--target for a number")
    if given - ({"check", "verify", "said", "run"} if a.id.upper().startswith("B") else {"name", "desc", "how", "target"}):
        die(f"{a.id.upper()} has no {', '.join(sorted(given))}: --check/--verify/--said are for B#, --name/--desc/--how/--target for M#")
    with state(a.dir, True) as b:
        x = item(b, a.id)
        if x["id"].startswith("B"):
            if x["status"] in ("pass", "na"):
                die(f"{x['id']} is already {x['status']}; changing its wording would hide what was verified")
            if any(r.get("missed") == x["id"] for r in b["rounds"]) or x.get("for_round"):
                die(f"{x['id']} is tied to one of Erik's send-backs; its wording stays as it was")
            for k in ("check", "verify", "said", "run"):
                if getattr(a, k) is not None:
                    x[k] = getattr(a, k) if k in ("said", "run") else one_line(getattr(a, k))
        else:
            for k in ("name", "desc", "how"):
                if getattr(a, k) is not None:
                    x[k] = one_line(getattr(a, k))
            if a.target is not None:
                if len(x["measures"]) > 1:
                    die("the target is fixed once a measurement after the baseline exists; moving it would hide a miss")
                x["target"] = a.target
    print(f"edited {x['id']}")


def c_drop(a):
    why = reason(a.reason, "why it does not belong to this task")
    with state(a.dir, True) as b:
        x = item(b, a.id)
        if x["id"].startswith("B"):
            if any(x["id"] == r.get("missed") for r in b["rounds"]) or x.get("for_round"):
                die(f"{x['id']} is tied to one of Erik's send-backs; it matters, keep it")
            if x["cat"] == "intent":
                die("intent checks are what Erik asked for; they stay")
            b["checks"].remove(x)
        else:
            if m_state(x) == "bad":
                die(f"{x['id']} is short of its target; that is shown, not hidden: bench.py set {a.dir} {x['id']} waived \"<real reason>\"")
            b["metrics"].remove(x)
        b["dropped"].append({**x, "kind": "check" if x["id"].startswith("B") else "metric", "reason": why, "dropped": now()})
    print(f"dropped {x['id']}")


def c_metric(a):
    mid = a.id.upper()
    if not re.fullmatch(r"M\d+", mid):
        die(f"{mid}: a number id is M and a number, like M2")
    with state(a.dir, True) as b:
        if any(m["id"] == mid for m in b["metrics"]):
            die(f"{mid} exists")
        m = {"id": mid, "name": one_line(a.name), "unit": a.unit, "better": a.better, "target": a.target,
             "how": one_line(a.how), "desc": one_line(a.desc or ""), "measures": [], "waived": None}
        if a.baseline is not None:
            m["measures"].append({"value": a.baseline, "at": now(), "note": "baseline"})
        b["metrics"].append(m)
    print(f"added {mid}" + ("" if a.baseline is not None else f"; measure the baseline before changing anything: bench.py measure {a.dir} {mid} --run 3"))


def run_how(how, n):
    """Run the number's command n times; the last number on stdout's last line counts, or on stderr's when stdout has
    none. 1,234 and 1.4e-3 are read whole. Returns the median."""
    vals = []
    for _ in range(n):
        r = subprocess.run(how, shell=True, capture_output=True, text=True)
        num = r"-?\d+(?:,\d{3})*(?:\.\d+)?(?:[eE][-+]?\d+)?"
        last = lambda out: re.findall(num, (out.strip().splitlines() or [""])[-1])
        # stdout's last line; stderr only when stdout has no number (/usr/bin/time writes there, so do warnings)
        nums = [n.replace(",", "") for n in (last(r.stdout) or last(r.stderr))]
        if r.returncode != 0 or not nums:
            die(f"measure command failed or printed no number (exit {r.returncode}): {how}\n{(r.stderr or r.stdout)[-400:]}")
        vals.append(float(nums[-1]))
    return sorted(vals)[len(vals) // 2], vals


def c_measure(a):
    # the command may use this task itself (render, score), so it runs while the lock is NOT held
    with state(a.dir) as b:
        how = item(b, a.id)["how"]
    if a.run is not None and a.value is not None:
        die("give a value or --run N, not both")
    if a.run is not None and a.run < 1:
        die("--run needs 1 or more")
    if a.run:
        v, runs = run_how(how, a.run)
    elif a.value is not None:
        v, runs = a.value, None
    else:
        die("give a value or --run N")
    with state(a.dir, True) as b:
        m = item(b, a.id)
        m["measures"].append({"value": v, "at": now(), "note": one_line(a.note or ("baseline" if not m["measures"] else "")),
                              **({"runs": runs} if runs else {})})
    print(f"{m['id']} {fmt(v)} {m['unit']}: {m_state(m)}, {m_progress(m)}% of the way to {fmt(m['target'])}")


def c_page(a):
    """Load the page content (references/page.md) and check it against this task: check ids, node ids, images."""
    try:
        pg = json.load(open(a.file, encoding="utf-8"))
    except (OSError, ValueError) as e:
        die(f"cannot read {a.file}: {e}")
    typ = {"name": str, "summary": str, "problem": str, "does": str, "hero_caption": str, "steps": list, "features": list, "system": dict}
    if not isinstance(pg, dict):
        die("page.json must be an object (references/page.md)")
    bad = [k for k, t in typ.items() if k in pg and not isinstance(pg[k], t)]
    bad += ["steps"] if isinstance(pg.get("steps"), list) and any(not isinstance(x, str) for x in pg["steps"]) else []
    bad += ["features"] if isinstance(pg.get("features"), list) and any(
        not isinstance(f, dict) or not isinstance(f.get("checks", []), list) or any(not isinstance(c, str) for c in f.get("checks", []))
        or any(not isinstance(f.get(k, ""), str) for k in ("id", "name", "desc", "status")) for f in pg["features"]) else []
    if bad:
        die(f"wrong type in page.json: {', '.join(sorted(set(bad)))} (text fields are strings; steps, features and checks are lists)")
    img_dir = os.path.realpath(os.path.join(a.dir, "img"))
    for ref in [pg.get("hero")] + [f.get("image") for f in pg.get("features", [])]:
        if ref is None or isinstance(ref, str):
            continue
        # a picture object must already be one of this task's own pictures: never embed another file from disk
        if not isinstance(ref, dict) or not isinstance(ref.get("path"), str) or \
                os.path.dirname(os.path.realpath(os.path.join(a.dir, ref["path"]))) != img_dir:
            die("a picture is a path to add, or a picture object from this task's img/ folder")
    base = os.path.dirname(os.path.abspath(a.file))  # picture paths are relative to page.json
    for f in pg.get("features", []):
        if not f.get("id") or not f.get("name"):
            die(f"every feature needs an id and a name: {f}")
        if f.get("status") not in (None, "works", "partial", "planned", "broken"):
            die(f"{f['id']}: status must be works, partial, planned or broken")
    sysd = pg.get("system")
    if sysd:
        if any(not isinstance(sysd.get(k, []), list) for k in ("layers", "nodes", "edges", "files", "opportunities")):
            die("system: layers, nodes, edges, files and opportunities are lists")
        need = {"layers": ("id", "name"), "nodes": ("id", "name", "layer"), "edges": ("from", "to"),
                "files": ("path", "what"), "opportunities": ("id", "node", "title", "now", "gain")}
        if not all(k in sysd for k in ("layers", "nodes")):
            die("system needs layers and nodes (references/page.md)")
        for part, keys in need.items():
            for x in sysd.get(part, []):
                miss = [k for k in keys if not isinstance(x, dict) or not isinstance(x.get(k), str)]
                if miss:
                    die(f"system {part}: {x} needs text in {', '.join(miss)}")
    with state(a.dir, True) as b:
        ids = {c["id"] for c in b["checks"]}
        bad = [f"{f['id']}→{c}" for f in pg.get("features", []) for c in f.get("checks", []) if c.upper() not in ids]
        if sysd:
            layers, nodes = {l["id"] for l in sysd["layers"]}, {n["id"] for n in sysd["nodes"]}
            bad += [n["id"] for n in sysd["nodes"] if n.get("layer") not in layers]
            bad += [f'{e["from"]}->{e["to"]}' for e in sysd.get("edges", []) if e["from"] not in nodes or e["to"] not in nodes]
            bad += [o["id"] for o in sysd.get("opportunities", []) if o.get("node") not in nodes]
            bad += [f.get("path", "?") for f in sysd.get("files", []) if f.get("node") and f["node"] not in nodes]
        if bad:
            die("unknown check/layer/node in: " + ", ".join(bad))
        if len(pg.get("summary", "").split()) > 20:
            die("summary: keep it under 20 words; it is the first thing Erik reads")
        old = b["page"]
        for key, ref in [("hero", pg.get("hero"))] + [(f["id"], f.get("image")) for f in pg.get("features", [])]:
            if isinstance(ref, str):  # a path to add; an object means it is already in img/
                im = add_image(a.dir, os.path.join(base, os.path.expanduser(ref)))
                prev = old.get("hero") if key == "hero" else next((f.get("image") for f in old.get("features", []) if f["id"] == key), None)
                if isinstance(prev, dict) and prev.get("path") == im["path"]:
                    im["marks"] = prev.get("marks", [])  # same picture again keeps its marks
                if key == "hero":
                    pg["hero"] = {**im, "caption": one_line(pg.get("hero_caption", ""))}
                else:
                    next(f for f in pg["features"] if f["id"] == key)["image"] = im
        b["page"] = pg
    print(f"page loaded: {len(pg.get('features', []))} features" + (f", system with {len(sysd['nodes'])} parts" if sysd else ""))


def preview(d, im, out):
    """Draw the marks onto a PNG (needs ffmpeg) so the agent can look at it before Erik does."""
    if not shutil.which("ffmpeg"):
        return None
    lw, fs = max(3, (im.get("w") or 1000) // 400), max(16, (im.get("w") or 1000) // 60)
    vf = []
    for m in im["marks"]:
        vf.append(f"drawbox=x={m['x']}:y={m['y']}:w={m['w']}:h={m['h']}:color=0x63549b:t={lw}")
        if m.get("label"):
            txt = m["label"].replace("\\", "").replace(":", "\\:").replace("'", "")
            ty = m["y"] - fs - 14 if m["y"] > fs + 18 else m["y"] + m["h"] + 8
            vf.append(f"drawtext=text='{txt}':x='max(6,min({m['x']},W-text_w-12))':y={ty}:fontsize={fs}:fontcolor=white:box=1:boxcolor=0x63549b:boxborderw=6")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", os.path.join(d, im["path"]), "-vf", ",".join(vf) or "null", out], check=True)
    return out


def c_mark(a):
    with state(a.dir, True) as b:
        pg = b["page"]
        im = pg.get("hero") if a.ref.lower() == "hero" else next((f.get("image") for f in pg.get("features", []) if f["id"] == a.ref.upper()), None)
        if not isinstance(im, dict):
            die(f"{a.ref} has no picture; add one in page.json (hero / features[].image) and run bench.py page")
        if not os.path.isfile(os.path.join(a.dir, im["path"])):
            die(f"{im['path']} is missing; load page.json again with the picture")
        if a.clear:
            im["marks"] = []
        else:
            try:
                x, y, w, h = [int(float(v)) for v in a.box.split(",")]
            except (AttributeError, ValueError):
                die('box must be "x,y,w,h" in pixels of the original image')
            if x < 0 or y < 0 or w <= 0 or h <= 0 or (im.get("w") and (x + w > im["w"] or y + h > im["h"])):
                die(f"box outside the image ({im.get('w')}x{im.get('h')})")
            im["marks"].append({"x": x, "y": y, "w": w, "h": h, "label": one_line(a.label or "")})
    out = preview(a.dir, im, os.path.abspath(os.path.join(a.dir, f"preview-{a.ref.lower()}.png")))
    print(f"{a.ref}: {plural(len(im['marks']), 'mark')}" + (f"; look at it: {out}" if out else " (no ffmpeg: no preview)"))


def c_score(a):
    with state(a.dir, True) as b:
        s, unver = score(b)
        why = gate(b)
        rs = erik(b)
        print(f"score {s}/100 · checks {len(b['checks'])} · unverified {len(unver)} · from Erik: "
              f"{plural(sum(r['kind'] == 'bug' for r in rs), 'bug')}, {plural(sum(r['kind'] == 'reiteration' for r in rs), 're-iteration')}"
              f" · self-caught {sum(r['by'] == 'agent' for r in b['rounds'])}")
        for c in b["checks"]:
            if c["status"] in ("na", "user"):
                print(f"  {c['status']:4} {c['id']}: {c['evidence']}")
        for k, v in b["skips"].items():
            print(f"  skip {k}: {v}")
        for x in b["dropped"]:
            print(f"  dropped {x['id']}: {x['reason']}")
        for m in b["metrics"]:
            print(f"  {m['id']} {m['name'].replace('**', '')}: {fmt(m_now(m))} {m['unit']} (target {fmt(m['target'])}) {m_state(m)}")
        if why:
            print("GATE FAIL: " + " | ".join(why))
            return 1
        b["delivered"] = b.get("delivered") or now()  # S4 counts send-backs after the first pass
    print("GATE PASS")
    audit_after_pass(a.dir)
    return 0


def audit_after_pass(d):
    """Start an independent audit in the background (agent-audit skill); it skips a checklist it already audited.
    AGENT_AUDIT_AUTO=0 turns this off."""
    exe = shutil.which("agent-audit")
    if not exe or os.environ.get("AGENT_AUDIT_AUTO") == "0":
        return
    subprocess.Popen(["nice", "-n19", "timeout", "600", exe, "--dir", os.path.abspath(d), "--send", "--auto"],
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    print("audit started in the background: failures come to this pane")


def c_render(a):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import render
    with state(a.dir) as b:
        out = os.path.abspath(a.out or os.path.join(a.dir, "benchmarks.html"))
        if not out.endswith(".html"):
            die("--out must be an .html file (never a task's BENCH.json)")
        render.page(b, a.dir, out, score(b)[0], gate(b))
    print(out)


def ledger_entries(last=None):
    out = []
    for f in sorted(os.listdir(LEDGER)) if os.path.isdir(LEDGER) else []:
        if f.endswith(".json"):
            try:
                out.append(json.load(open(os.path.join(LEDGER, f), encoding="utf-8")))
            except ValueError:
                print(f"note: unreadable ledger entry {f}")
    out.sort(key=lambda e: e.get("closed", ""))
    return out[-last:] if last else out


def c_close(a):
    with state(a.dir) as b:
        if b.get("closed") and not a.force:
            die(f"already closed {b['closed']}; --force writes it again")
        why = gate(b)
        if why and not a.force:
            die("gate fails (" + " | ".join(why) + "); fix it or close with --force to record it as is")
        if not b.get("delivered") and not a.force:
            die("never reported done: run bench.py score until GATE PASS first (S4 counts send-backs after that moment)")
        transcript, created = a.transcript or b.get("transcript"), b["created"]
    sm = None
    if transcript:  # S3, S5, S6 cover only this task: from the task's start
        r = subprocess.run([sys.executable, os.path.join(SKILL, "scripts", "session_metrics.py"), transcript, "--json",
                            "--from", created], capture_output=True, text=True)
        if r.returncode != 0 and not a.force:
            die(f"transcript metrics failed ({r.stderr.strip()[-200:]}); fix the path, or --force to close without S3/S5/S6")
        sm = json.loads(r.stdout) if r.returncode == 0 else None
    elif not a.force:
        die("no transcript: pass --transcript ~/.claude/projects/<project>/<session>.jsonl (or init --transcript), or --force")
    with state(a.dir, True) as b:
        s, unver = score(b)
        rs = erik(b)
        after = [r for r in rs if b.get("delivered") and ts(r["at"]) >= ts(b["delivered"])]
        forced = bool(why) or not b.get("delivered")
        clean = not rs and not forced  # a forced close (failing gate, or never scored) earns no first-try credit
        g = {"S1_first_try": clean, "S2_causes": {c: n for c in CAUSES if (n := sum(r["cause"] == c for r in rs))},
             "S4_bugs_after_done": sum(r["kind"] == "bug" for r in after), "S7_size": b.get("size"), "S7_ok": len(rs) <= 1 and not forced}
        if sm:
            g.update(S3_erik_minutes=sm["erik_minutes"], S5_proof_pct=sm["proof_after_edit_pct"],
                     S6_unattended_median_min=sm["unattended_median_min"], S6_unattended_p90_min=sm["unattended_p90_min"])
        b["closed"] = now()
        entry = {"v": V, "id": b["id"], "host": b["host"], "task": b["task"], "closed": b["closed"], "score": None if forced else s, "forced": forced,
                 "checks": len(b["checks"]), "unverified": len(unver), "prompts": sm["prompts"] if sm else None,
                 "sendbacks": sum(r.get("prompts") or 1 for r in rs),
                 "metrics": [{"name": m["name"], "unit": m["unit"], "baseline": m["measures"][0]["value"] if m["measures"] else None,
                              "final": m_now(m), "target": m["target"], "state": m_state(m)} for m in b["metrics"]],
                 "misses": [{"kind": r["kind"], "by": r["by"], "cause": r["cause"], "said": r["said"]} for r in b["rounds"]], "global": g}
        os.makedirs(LEDGER, exist_ok=True)
        # one file per task, named so two tasks or two PCs never overwrite each other
        p = os.path.join(LEDGER, f"{b['created'][:10]}-{b['host']}-{b['id']}.json")
        with open(p, "w", encoding="utf-8") as f:
            json.dump(entry, f, indent=2, ensure_ascii=False)
    print(f"ledger entry {p}")
    speed("done", os.path.abspath(a.dir))


def c_history(a):
    es = ledger_entries(a.last)
    if not es:
        print("ledger is empty")
        return
    for e in es:
        rate = f", {e['sendbacks']}/{e['prompts']} prompts sent back" if e.get("prompts") else ""
        sc = "—" if e.get("score") is None else e["score"]
        task = e["task"] if len(e["task"]) <= 80 else e["task"][:79] + "…"
        print(f"{e.get('closed', '')[:10]} {sc:>4}/100  {task}{rate}")
    g = [e["global"] for e in es if e.get("global")]
    if not g:
        return
    avg = lambda k: (lambda v: round(sum(v) / len(v), 1) if v else "—")([x[k] for x in g if x.get(k) is not None])
    causes = {}
    for x in g:
        for c, n in (x.get("S2_causes") or {}).items():
            causes[c] = causes.get(c, 0) + n
    sizes = {}
    for x in g:
        if x.get("S7_size"):
            sizes.setdefault(x["S7_size"], []).append(x["S7_ok"])
    horizon = max((s for s in SIZES if s in sizes and sum(sizes[s]) / len(sizes[s]) >= 0.8), key=SIZES.index, default="none yet")
    rate = [e["sendbacks"] / e["prompts"] * 100 for e in es if e.get("prompts") and e.get("global")]
    print(f"\nglobal benchmarks over {plural(len(g), 'task')}:")
    print(f"S1 first-try acceptance   {round(100 * sum(x['S1_first_try'] for x in g) / len(g))}%   (target 75%)")
    print(f"S2 send-back causes       " + (", ".join(f"{c} {n}" for c, n in sorted(causes.items(), key=lambda kv: -kv[1])) or "none"))
    print(f"S3 Erik's minutes / task  {avg('S3_erik_minutes')}   (falling)")
    print(f"S4 bugs after done        {round(100 * sum(1 for x in g if x.get('S4_bugs_after_done')) / len(g))}% of tasks   (target 10% or less)")
    print(f"S5 proof after edits      {avg('S5_proof_pct')}%   (target 90%)")
    print(f"S6 unattended run         median {avg('S6_unattended_median_min')} min, p90 {avg('S6_unattended_p90_min')} min   (rising)")
    print(f"S7 delegation size        {horizon}   (largest size done with at most 1 send-back in 80% of tasks)")
    if rate:
        print(f"   re-iteration rate      {round(sum(rate) / len(rate), 1)}% of Erik's prompts sent work back   (target 10%)")


def main():
    p = argparse.ArgumentParser(prog="bench.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = p.add_subparsers(dest="cmd", required=True)

    def cmd(name, fn, *args, dir_=True):
        q = sp.add_parser(name)
        q.set_defaults(fn=fn)
        if dir_:
            q.add_argument("dir")
        for names, kw in args:
            q.add_argument(*names, **kw)

    o = lambda *n, **kw: (list(n), kw)
    cmd("init", c_init, o("task"), o("--said"), o("--size", choices=SIZES), o("--transcript"))
    cmd("add", c_add, o("id"), o("cat"), o("check"), o("verify"), o("--said"), o("--for-round"), o("--run"))
    cmd("skip", c_skip, o("cats"), o("reason"))
    cmd("set", c_set, o("id"), o("status"), o("evidence", nargs="?", default=""))
    cmd("round", c_round, o("kind", choices=["bug", "reiteration"]), o("said"), o("--cause", choices=CAUSES, required=True),
        o("--by", choices=["erik", "cotest", "agent"], default="erik"), o("--missed"), o("--ref"), o("--prompts", type=int, default=1))
    cmd("edit", c_edit, o("id"), o("--check"), o("--verify"), o("--said"), o("--run"), o("--name"), o("--desc"), o("--how"), o("--target", type=float))
    cmd("drop", c_drop, o("id"), o("reason"))
    cmd("metric", c_metric, o("id"), o("name"), o("--unit", default=""), o("--better", choices=["lower", "higher"], required=True),
        o("--target", type=float, required=True), o("--how", required=True), o("--desc"), o("--baseline", type=float))
    cmd("measure", c_measure, o("id"), o("value", type=float, nargs="?"), o("--run", type=int), o("--note"))
    cmd("page", c_page, o("file"))
    cmd("mark", c_mark, o("ref"), o("box", nargs="?"), o("label", nargs="?"), o("--clear", action="store_true"))
    cmd("score", c_score)
    cmd("render", c_render, o("--out"))
    cmd("close", c_close, o("--transcript"), o("--force", action="store_true"))
    cmd("history", c_history, o("--last", type=int, default=20), dir_=False)
    # a flag value that starts with "-" (Erik quoting "--force didn't work") must stay a value
    flags = {s for q in sp.choices.values() for x in q._actions if x.option_strings and x.nargs is None
             and not isinstance(x, (argparse._StoreTrueAction, argparse._HelpAction)) for s in x.option_strings}
    argv, raw = [], sys.argv[1:]
    while raw:
        t = raw.pop(0)
        argv.append(f"{t}={raw.pop(0)}" if t in flags and raw else t)
    a = p.parse_args(argv)
    return a.fn(a) or 0


if __name__ == "__main__":
    sys.exit(main())
