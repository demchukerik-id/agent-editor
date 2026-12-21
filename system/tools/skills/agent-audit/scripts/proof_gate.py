#!/usr/bin/env python3
"""proof-gate: a Claude Code Stop hook that sends a "done" claim back until it has fresh proof.

A turn that changed files and whose final message claims done/fixed/works needs, after its last
file change, a command run, and for UI changes or visual claims a screenshot the agent read.
Otherwise the stop is blocked with the reason (at most twice per turn). Fails open on any error.
Install: proof_gate.py --install [--mode log|block]; remove: --uninstall (both edit ~/.claude/settings.json,
keeping a .bak copy). Off switch: touch ~/.config/agent-audit/proof-gate-off. Log-only mode (decide and log, never block):
put "log" in ~/.config/agent-audit/proof-gate-mode. Log: ~/.cache/agent-audit/gate.log.
"""
import json, os, re, sys, time

HOME = os.path.expanduser("~")
OFF = f"{HOME}/.config/agent-audit/proof-gate-off"
MODE = f"{HOME}/.config/agent-audit/proof-gate-mode"
STATE = f"{HOME}/.cache/agent-audit/gate"
LOG = f"{HOME}/.cache/agent-audit/gate.log"
TAIL = 4 << 20          # read at most the last 4 MB of the transcript
MAX_BLOCKS = 2
EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
WRITES = re.compile(r"(\bsed -i|\bcp |\bmv |\btee |>\s*[\w\"'$~/.]|<<\s*['\"]?EOF|\bmkdir |\bchmod )")
CODE_WRITE = re.compile(r"\bopen\([^)]*,\s*['\"][wa]|\.write_text\(|\.write_bytes\(")
NOT_PROOF = re.compile(r"^\s*(echo|printf|true|:|cd|sleep|clear)\b|^\s*$")
UNPROVEN = re.compile(r"\bunproven\b|\bnot (yet )?(verified|tested|proven|checked|confirmed|seen)\b|\b(can't|cannot|couldn't|could not) "
                      r"(verify|test|check|see|prove|confirm)\b|\bhaven't (seen|checked|tested|verified|confirmed)\b|"
                      r"\buntested\b|\bnot shown\b", re.I)   # the reply says plainly what it could not prove
NEGATED = re.compile(r"\b(not|n't|never|nothing)\s+(\w+\s+)?$", re.I)
UI = re.compile(r"\.(js|css|html|tsx?|svg|ps1)\b", re.I)
IMG = re.compile(r"\.(png|jpe?g)$", re.I)
# a screen capture whose picture comes back inline counts like a Read PNG; get_latest_screenshot is the user's older picture
SHOT_TOOL = re.compile(r"(^|__)(take_screenshot|screenshot|capture_screenshot)$")
CLAIM = re.compile(r"\b(done|fixed|works|working now|installed|deployed|live now|pushed|passe[sd]|all set|ready|complete[d]?|"
                   r"verified|now shows?|should now (work|show))\b", re.I)
VISUAL = re.compile(r"\b(now (shows?|appears?|visible)|is (now )?visible|on (the|your) screen now|pixels?|px)\b", re.I)
DOC = re.compile(r"\.(md|txt)$|BENCH\.json$", re.I)
PATHS = re.compile(r"[\w~./-]+\.\w{1,5}\b")
QUOTED = re.compile(r"`[^`]*`|\"[^\"\n]*\"|“[^”\n]*”")   # quoted words are mentions, not claims
SCRATCH = re.compile(r"^(/tmp/|" + re.escape(HOME) + r"/\.cache/)")


def human(d):
    if d.get("type") != "user" or (d.get("origin") or {}).get("kind") != "human" or d.get("isMeta"):
        return False
    c = (d.get("message") or {}).get("content")
    return isinstance(c, str) or any(isinstance(b, dict) and b.get("type") == "text" for b in c or [])


def current_turn(path):
    """Tool uses of the turn since Erik's (or a relayed) last prompt, from the transcript tail."""
    with open(path, "rb") as f:
        f.seek(0, 2)
        size = f.tell()
        f.seek(max(0, size - TAIL))
        lines = f.read().splitlines()
    turn = []
    for raw in reversed(lines):
        if b'"tool_use"' not in raw and b'"human"' not in raw:
            continue
        try:
            d = json.loads(raw)
        except ValueError:
            continue
        if human(d):
            return d.get("timestamp") or "", list(reversed(turn))
        if d.get("type") == "assistant":
            turn += [b for b in reversed((d.get("message") or {}).get("content") or []) if isinstance(b, dict) and b.get("type") == "tool_use"]
    return "", list(reversed(turn))


TARGET = re.compile(r">>?\s*[\"']?([^\s\"'<>|;&]+)|\btee\s+(?:-a\s+)?[\"']?([^\s\"'|;&]+)")


def written_text_dropped(cmd):
    """The command without the text that cat or tee writes from a heredoc (notes that mention file names)."""
    return re.sub(r"(\b(?:cat|tee)\b[^\n]*<<-?\s*['\"]?(\w+)['\"]?)\n.*?^\2$", r"\1", cmd, flags=re.S | re.M)


LITERAL = re.compile(r"'([^'\n]*)'|\"([^\"\n]*)\"")
FILE = re.compile(r"[\w~./{}$-]+\.\w{1,5}")


def targets(cmd):
    """Files a shell command writes or names: its redirect and tee targets, plus file names outside quoted
    strings and outside heredoc text that cat or tee writes. Inline code (python -c, heredocs) still counts."""
    head = written_text_dropped(cmd)
    found = [a or b for a, b in TARGET.findall(head) if not (a or b).startswith(("/dev/", "&"))]
    names = PATHS.findall(unquoted(head))
    if CODE_WRITE.search(head):   # code names the files it writes as whole strings ('x.js'), not inside longer text
        names += [x for a, b in LITERAL.findall(head) if FILE.fullmatch(x := a or b)]
    return found + [f for f in names if f not in found]


INLINE = re.compile(r"\b(python3?|node|perl|ruby|bash|sh|pwsh|powershell(\.exe)?)\b[^|;&]*\s-(c|e|Command)\b", re.I)


def unquoted(cmd):
    """The command with the text of its quoted strings removed: words in a message are not files it writes.
    Inline code (python -c, node -e, bash -c) keeps its quotes, since it can write files."""
    if INLINE.search(cmd):
        return cmd
    return re.sub(r"'[^']*'|\"(?:[^\"\\]|\\.)*\"", "''", cmd)


def is_write(cmd):
    head = written_text_dropped(cmd)
    return bool((WRITES.search(unquoted(head)) or CODE_WRITE.search(head)) and targets(cmd))


HEREDOC = re.compile(r"<<-?\s*['\"]?(\w+)['\"]?\n(.*?)^\1$", re.S | re.M)


def proves(cmd):
    """True when the command runs something after its last write that is more than an echo. A heredoc body
    belongs to the command that reads it, so code writing a file inside it is that command's write."""
    bodies = []
    flat = HEREDOC.sub(lambda m: bodies.append(m.group(2)) or f"<<BODY{len(bodies) - 1}", cmd)
    parts = re.split(r"&&|\|\||;|\n|\|", flat)
    def writes(p):
        return bool(WRITES.search(unquoted(p))) or any(CODE_WRITE.search(bodies[int(n)]) for n in re.findall(r"<<BODY(\d+)", p)) \
            or bool(CODE_WRITE.search(p))
    last_w = max((i for i, p in enumerate(parts) if writes(p)), default=-1)
    return any(not NOT_PROOF.search(p) for p in parts[last_w + 1:])


def missing(uses, claim):
    """What proof is missing after the last real file change, or [] when none is needed."""
    last, ui = None, False
    for i, b in enumerate(uses):
        inp = b.get("input") or {}
        if b.get("name") in EDIT_TOOLS and not SCRATCH.match(inp.get("file_path", "")) and not DOC.search(inp.get("file_path", "")):
            last, ui = i, ui or bool(UI.search(inp.get("file_path", "")))
        elif b.get("name") == "Bash" and is_write(c := inp.get("command", "")) and not re.search(r"\bscratchpad/|/tmp/", c):
            t = targets(c)
            if not all(DOC.search(f) for f in t):
                last, ui = i, ui or any(UI.search(f) for f in t)
    if last is None:
        return []
    cmd = lambda b: (b.get("input") or {}).get("command", "")
    ran = (uses[last].get("name") == "Bash" and proves(cmd(uses[last]))) or \
        any(b.get("name") == "Bash" and proves(cmd(b)) for b in uses[last + 1:])
    saw = any((b.get("name") == "Read" and IMG.search((b.get("input") or {}).get("file_path", "")))
              or SHOT_TOOL.search(b.get("name") or "") for b in uses[last:])
    gaps = []
    if not ran:
        gaps.append("no command ran after your last file change")
    if (ui or VISUAL.search(claim)) and not saw:
        gaps.append("a UI or visual claim, but no screenshot read after the last change")
    return gaps


def log(rec):
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    if os.path.exists(LOG) and os.path.getsize(LOG) > 512 << 10:
        keep = open(LOG, encoding="utf-8", errors="replace").read().splitlines()[-2000:]
        open(LOG, "w", encoding="utf-8").write("\n".join(keep) + "\n")
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")


def decide(inp):
    msg = inp.get("last_assistant_message") or ""
    path = inp.get("transcript_path") or ""
    if os.path.exists(OFF) or not path or not os.path.exists(path):
        return None, "off or no transcript"
    msg = QUOTED.sub(" ", msg[-1500:])
    claim = " ".join(m.group(0) for m in CLAIM.finditer(msg) if not NEGATED.search(msg[max(0, m.start() - 24):m.start()]))
    if not claim:
        return None, "no done claim"
    if UNPROVEN.search(msg):
        return None, "unproven part stated"
    start, uses = current_turn(path)
    gaps = missing(uses, msg)
    if not gaps:
        return None, "proof present or no file change"
    sid = re.sub(r"[^A-Za-z0-9-]", "", inp.get("session_id", "x"))
    os.makedirs(STATE, exist_ok=True)
    st_path = f"{STATE}/{sid}.json"
    st = json.load(open(st_path)) if os.path.exists(st_path) else {}
    n = st.get("blocks", 0) if st.get("turn") == start else 0
    if n >= MAX_BLOCKS:
        return None, f"cap reached: {'; '.join(gaps)}"
    json.dump({"turn": start, "blocks": n + 1, "at": int(time.time())}, open(st_path, "w"))
    for f in os.listdir(STATE):                      # state of sessions idle for a day goes
        p = f"{STATE}/{f}"
        if time.time() - os.path.getmtime(p) > 86400:
            os.remove(p)
    reason = ("proof-gate: you report this as done, but " + "; ".join(gaps) + ". Prove it now: run the check that would "
              "fail if it were broken" + (", and for anything on screen capture the real screen after the change and Read "
              "the PNG" if any("screenshot" in g for g in gaps) else "") + ". Then report with what you saw. If it cannot "
              "be proven from here, say exactly what is unproven instead of calling it done.")
    return reason, "; ".join(gaps)


HOOK = '[ -f "$HOME/agent-editor/tools/skills/agent-audit/scripts/proof_gate.py" ] || exit 0; python3 -I "$HOME/agent-editor/tools/skills/agent-audit/scripts/proof_gate.py"'


def install(on, mode):
    p = f"{HOME}/.claude/settings.json"
    s = json.load(open(p))
    stop = s.setdefault("hooks", {}).setdefault("Stop", [])
    keep = [e for e in stop if not any("proof_gate.py" in h.get("command", "") for h in e.get("hooks", []))]
    if on:
        keep.append({"hooks": [{"type": "command", "command": HOOK, "timeout": 5}]})
        os.makedirs(os.path.dirname(MODE), exist_ok=True)
        open(MODE, "w").write(mode + "\n")
    s["hooks"]["Stop"] = keep
    open(p + ".bak", "w").write(open(p).read())
    tmp = p + ".tmp"
    json.dump(s, open(tmp, "w"), indent=2)
    json.load(open(tmp))
    os.replace(tmp, p)
    print(f"proof-gate {'installed, mode ' + mode if on else 'removed'}; {len(keep)} Stop hooks; backup {p}.bak")


def main():
    if sys.argv[1:2] in (["--install"], ["--uninstall"]):
        mode = sys.argv[sys.argv.index("--mode") + 1] if "--mode" in sys.argv else "log"
        return install(sys.argv[1] == "--install", mode)
    t0 = time.time()
    try:
        inp = json.load(sys.stdin)
        reason, why = decide(inp)
    except Exception as e:                            # never block an agent because the gate broke
        reason, why, inp = None, f"error {type(e).__name__}: {e}", {}
    shadow = os.path.exists(MODE) and open(MODE).read().strip() == "log"
    try:
        log({"at": int(t0), "sid": inp.get("session_id", ""), "block": bool(reason), "mode": "log" if shadow else "block",
             "why": why, "ms": round(1000 * (time.time() - t0))})
    except OSError:
        pass
    if reason and not shadow:
        print(json.dumps({"decision": "block", "reason": reason}))


if __name__ == "__main__":
    main()
