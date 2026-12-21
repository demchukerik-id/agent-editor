#!/usr/bin/env python3
"""sim: self-improvement memory for the agent harness (skills, hooks, rules).

A problem is a root-cause hypothesis (records/<id>.json). Every change tried
against it is its own attempt file (records/<id>~<attempt>.json) with the effect
predicted before the change and the effect observed after it, so two machines
syncing the folder never edit the same file. Agents read the whole memory
before they change the harness (arXiv 2611.18856, "Self-Improvement Memory").

Records folder: see records_dir().
"""
import argparse
import datetime as dt
import json
import os
import re
import secrets
import shlex
import sys
import tempfile

HERE = os.path.dirname(os.path.realpath(__file__))
HOME = os.path.expanduser("~")
LIST_BUDGET = 4000  # tokens; about 4 characters each


def records_dir():
    """$HARNESS_MEMORY_DIR, else records/ beside the skill when that folder exists (a skills repo),
    else ~/.local/share/harness-memory/records (an app install, whose skill folder is replaced on update)."""
    if os.environ.get("HARNESS_MEMORY_DIR"):
        return os.environ["HARNESS_MEMORY_DIR"]
    beside = os.path.join(os.path.dirname(HERE), "records")
    if os.path.isdir(beside):
        return beside
    data = os.environ.get("XDG_DATA_HOME") or os.path.join(HOME, ".local", "share")
    return os.path.join(data, "harness-memory", "records")


def today():
    return dt.date.today().isoformat()


def tilde(path):
    path = os.path.abspath(os.path.expanduser(path))
    return "~" + path[len(HOME):] if path == HOME or path.startswith(HOME + "/") else path


def norm(text):
    return re.sub(r"\s+", " ", str(text).strip().lower().rstrip("."))


# ---------- storage ----------

def _read(path):
    try:
        with open(path) as f:
            d = json.load(f)
        return d if isinstance(d, dict) else None
    except (OSError, ValueError):
        return None


def _write(path, data):
    d = os.path.dirname(path)
    os.makedirs(d, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=d, suffix=".tmp")
    with os.fdopen(fd, "w") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, path)


def _problem(p, attempts):
    """Fill defaults so a hand-edited or partial record never breaks listing."""
    p = dict(p)
    p.setdefault("name", p.get("id", "?"))
    p.setdefault("opened", "")
    p.setdefault("status", "open")
    atts = list(p.pop("attempts", []) or []) + attempts  # inline attempts: older layout
    clean = []
    for a in atts:
        if not isinstance(a, dict):
            continue
        a = dict(a)
        for k, v in (("at", ""), ("what", ""), ("why", ""), ("by", ""), ("files", []), ("predicted", [])):
            a.setdefault(k, v)
        a.setdefault("observed", None)
        clean.append(a)
    clean.sort(key=lambda a: (str(a["at"]), str(a.get("aid", "")), a.get("n", 0)))
    for i, a in enumerate(clean, 1):
        a["n"] = i
    p["attempts"] = clean
    return p


def load_all():
    d = records_dir()
    if not os.path.isdir(d):
        return []
    heads, atts, bad = {}, {}, []
    for name in sorted(os.listdir(d)):
        if not name.endswith(".json"):
            continue
        data = _read(os.path.join(d, name))
        if data is None:
            bad.append(name)
            continue
        pid, sep, _ = name[:-5].partition("~")
        if sep:
            data["file"] = name
            atts.setdefault(pid, []).append(data)
        else:
            data.setdefault("id", pid)
            heads[pid] = data
    if bad:
        print(f"sim: skipped unreadable {', '.join(bad)} (fix or remove)", file=sys.stderr)
    return [_problem(h, atts.get(pid, [])) for pid, h in heads.items()]


def load(pid):
    for p in load_all():
        if p["id"] == pid:
            return p
    sys.exit(f"sim: no problem {pid} (run: sim list)")


def save_head(p):
    # Attempts of the older inline layout move to their own files first, or the head rewrite would drop them.
    for a in p.get("attempts", []):
        if "aid" not in a:
            a["aid"] = f"{str(a.get('at', '')).replace('-', '')[2:]}000000-i{a.get('n', 0):03d}"
            save_attempt(p["id"], a)
    head = {k: v for k, v in p.items() if k != "attempts"}
    _write(os.path.join(records_dir(), p["id"] + ".json"), head)


def save_attempt(pid, a):
    a = {k: v for k, v in a.items() if k not in ("n", "file")}
    _write(os.path.join(records_dir(), f"{pid}~{a['aid']}.json"), a)


def new_aid():
    return dt.datetime.now().strftime("%y%m%d%H%M%S") + "-" + secrets.token_hex(2)


def agent_name():
    sid = session_id()
    return os.environ.get("SIM_AGENT") or ((os.environ.get("USER") or "agent") + (f" (session {sid[:8]})" if sid else ""))


def model_name():
    return os.environ.get("SIM_MODEL") or os.environ.get("ANTHROPIC_MODEL") or ""


def session_id():
    for k in ("SIM_SESSION", "CLAUDE_CODE_SESSION_ID", "CODEX_SESSION_ID", "CODEX_THREAD_ID"):
        if os.environ.get(k):
            return os.environ[k]
    return ""


# ---------- commands ----------

def cmd_open(a):
    for p in load_all():
        if norm(p["name"]) == norm(a.cause):
            print(p["id"])
            print(f"sim: same root cause already open as {p['id']}; add an attempt to it", file=sys.stderr)
            return
    pid = "P-" + dt.date.today().strftime("%y%m%d") + "-" + secrets.token_hex(2)
    save_head({"id": pid, "name": a.cause.strip(), "opened": today(), "status": "open", "domain": a.domain or ""})
    print(pid)


def cmd_attempt(a):
    p = load(a.id)
    if not a.predict:
        sys.exit("sim: write at least one --predict before the change (what should be different after it)")
    att = {"aid": new_aid(), "at": today(), "by": a.by or agent_name(),
           "model": a.model or model_name(), "domain": a.domain or p.get("domain", ""),
           "what": a.what, "why": a.why, "files": [tilde(x) for x in (a.files or [])],
           "predicted": a.predict, "observed": None, "backfilled": False}
    sid = session_id()
    if sid:
        att["session"] = sid
    save_attempt(p["id"], att)
    if sid:  # the Stop hook of this session reminds it once to observe (cmd_stop)
        try:
            os.makedirs(state_dir("pending"), exist_ok=True)
            with open(_session_file(state_dir("pending"), {"session_id": sid}), "a") as f:
                f.write(f"{p['id']} {len(p['attempts']) + 1}\n")
        except OSError:
            pass
    if p["status"] != "open":
        p["status"] = "open"
        save_head(p)
    print(f"{p['id']} attempt {len(p['attempts']) + 1} recorded; after the change run: "
          f"sim observe {p['id']} --fixed ... --missed ...")


def cmd_observe(a):
    p = load(a.id)
    if not p["attempts"]:
        sys.exit("sim: this problem has no attempt yet")
    n = a.attempt or p["attempts"][-1]["n"]
    att = next((x for x in p["attempts"] if x["n"] == n), None)
    if att is None:
        sys.exit(f"sim: no attempt {n} in {p['id']}")
    if not (a.fixed or a.missed or a.reverted):
        # A note alone is an interim remark: the attempt keeps waiting for its real result.
        att.setdefault("notes", []).append(f"{today()} {a.note or ''}".strip())
        state = "noted (still waiting for --fixed/--missed)"
    else:
        att["observed"] = {"at": today(), "fixed": a.fixed or [], "missed": a.missed or [], "note": a.note or ""}
        if a.reverted:
            att["reverted"] = True
        state = "observed"
    if "aid" not in att:  # older inline layout: save_head moves every inline attempt to its own file
        save_head(p)
    else:
        save_attempt(p["id"], att)
    print(f"{p['id']} attempt {n} {state}")
    # Fixed with nothing missed solves the problem: close it, so open keeps meaning unsolved.
    if a.fixed and not a.missed and not a.reverted and not a.keep_open and p.get("status") != "closed":
        p["status"] = "closed"
        p.setdefault("notes", []).append(f"{today()} closed: attempt {n} fixed, nothing missed")
        save_head(p)
        print(f"{p['id']} closed (fixed, nothing missed); sim reopen {p['id']} if it comes back")


def cmd_status(a, status):
    p = load(a.id)
    p["status"] = status
    if a.note:
        p.setdefault("notes", []).append(f"{today()} {status}: {a.note}")
    save_head(p)
    print(f"{p['id']} {status}")


def fmt_attempt(x, full=False):
    head = f"  #{x['n']} {x['at']} {x.get('by', '')}"
    if x.get("model"):
        head += f" [{x['model']}]"
    if x.get("domain"):
        head += f" ({x['domain']})"
    if x.get("backfilled"):
        head += " backfilled"
    if x.get("reverted"):
        head += " REVERTED"
    lines = [head, f"     what: {x['what']}"]
    if x.get("why") and (full or len(x["why"]) < 160):
        lines.append(f"     why: {x['why']}")
    if x.get("files"):
        lines.append(f"     files: {', '.join(map(str, x['files']))}")
    if x.get("predicted"):
        lines.append(f"     predicted: {'; '.join(map(str, x['predicted']))}")
    o = x.get("observed")
    if isinstance(o, dict):
        res = []
        if o.get("fixed"):
            res.append("fixed: " + "; ".join(o["fixed"]))
        if o.get("missed"):
            res.append("missed: " + "; ".join(o["missed"]))
        if o.get("note"):
            res.append(o["note"])
        lines.append(f"     observed {o.get('at', '')}: {' | '.join(res) or '-'}")
    else:
        lines.append("     observed: WAITING" + (" (backfilled: check it still works)" if x.get("backfilled") else ""))
    for note in x.get("notes", []):
        lines.append(f"     note {note}")
    return lines


def touches(p, path):
    if not path:
        return False
    t = tilde(path)
    return any(f == t or t.startswith(f.rstrip("/") + "/") or f.startswith(t.rstrip("/") + "/")
               for x in p["attempts"] for f in map(str, x.get("files", [])))


def render(probs, match=None, budget=LIST_BUDGET):
    def last(p):
        return max([str(x["at"]) for x in p["attempts"]] or [str(p["opened"])])
    # matching first, open before closed, newest activity first
    probs = sorted(probs, key=lambda p: p["id"])
    probs = sorted(probs, key=last, reverse=True)
    probs = sorted(probs, key=lambda p: (not touches(p, match), p["status"] != "open"))
    out, used, shown = [], 0, 0
    for p in probs:
        flag = " *matches*" if touches(p, match) else ""
        title = f"{p['id']} [{p['status']}] {p['name']}{flag}"
        block = [title] + [l for x in p["attempts"] for l in fmt_attempt(x)]
        size = sum(len(l) + 1 for l in block) // 4
        if used + size > budget:
            block = [f"{title} ({len(p['attempts'])} attempts, sim show {p['id']})"]
            size = len(block[0]) // 4 + 1
        if used + size > budget:
            out.append(f"... {len(probs) - shown} more problems not shown (sim list --all)")
            break
        out += block
        used += size
        shown += 1
    return out


def cmd_list(a):
    probs = load_all()
    if not probs:
        print("sim: memory is empty")
        return
    print(f"Harness memory: {len(probs)} problems, {sum(p['status'] == 'open' for p in probs)} open")
    print("\n".join(render(probs, a.match, budget=10**9 if a.all else a.budget)))


def cmd_show(a):
    p = load(a.id)
    print(f"{p['id']} [{p['status']}] {p['name']}  (opened {p['opened']})")
    for n in p.get("notes", []):
        print(f"  note: {n}")
    for x in p["attempts"]:
        print("\n".join(fmt_attempt(x, full=True)))


def waiting(probs):
    return [(p, x) for p in probs for x in p["attempts"]
            if x.get("observed") is None]


def cmd_due(a):
    w = waiting(load_all())
    if not w:
        print("sim: no attempt is waiting for a result")
    for p, x in w:
        tag = " backfilled" if x.get("backfilled") else ""
        print(f"{p['id']} #{x['n']} {x['at']}{tag} {x['what'][:90]}  predicted: {'; '.join(x['predicted'])[:120]}")


# ---------- hook ----------

ROOTS_DEFAULT = ["~/agent-editor/tools/skills", "~/.claude/skills", "~/.agents/skills", "~/.claude/hooks",
                 "~/.claude/scripts", "~/.claude/global-rules.md", "~/.claude/CLAUDE.md",
                 "~/.claude/settings.json", "~/.codex/hooks.json", "~/.codex/config.toml",
                 "~/.codex/AGENTS.md"]
SEP = {";", "&&", "||", "|", "&", "(", ")", "\n", ";;", "|&"}
ALL_ARGS = {"rm", "mkdir", "touch", "truncate", "chmod", "chown", "rmdir", "unlink"}
LAST_ARG = {"cp", "mv", "rsync", "install", "ln"}
GIT_WRITE = {"apply", "checkout", "restore", "reset", "rm", "mv", "clean", "stash", "pull", "merge", "rebase"}
CODE_WRITE = re.compile(r"open\([^)]*['\"][wax]\+?b?['\"]|write_text|write_bytes|\.write\(|writeFileSync|"
                        r"shutil\.(copy|move|rmtree)|os\.(remove|unlink|rename|replace)")
INTERP = re.compile(r"^(python[\d.]*|node|perl|ruby|bun|deno)$")
HEREDOC = re.compile(r"(?<!<)<<(?!<)-?\s*(['\"]?)(\w+)\1")
PATH_RE = re.compile(r"(?:\$\{?HOME\}?|~)?/[\w./-]+|[\w.-]+/[\w./-]+")
# Files whose hook commands and plugins add roots; hook.sh refreshes its cache when one is newer.
ROOT_SOURCES = ["~/.claude/settings.json", "~/.codex/hooks.json", "~/.claude/plugins/installed_plugins.json"]
SCRIPT_EXT = {".py", ".sh", ".bash", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".rb", ".pl"}
GENERIC_DIRS = {"/", "/bin", "/sbin", "/usr/bin", "/usr/sbin", "/usr/local/bin", "~", "~/bin", "~/.local/bin"}


def _hook_commands(d):
    for groups in ((d or {}).get("hooks") or {}).values():
        for g in groups if isinstance(groups, list) else []:
            for h in (g.get("hooks") or []) if isinstance(g, dict) else []:
                if isinstance(h, dict) and isinstance(h.get("command"), str):
                    yield h["command"]


def derived_roots():
    """Roots outside the defaults: the folders of scripts the hook settings run, and plugins installed from a folder."""
    generic = {os.path.expanduser(g) for g in GENERIC_DIRS}
    out = []
    def add(path):
        path = path.rstrip("/")
        if path and path not in out and not path.startswith(("/usr/", "/etc/", "/bin/")):
            out.append(path)
    for src in ROOT_SOURCES[:2]:
        for cmd in _hook_commands(_read(os.path.expanduser(src))):
            for tok in re.findall(r"[^\s'\"\[\]();&|]*/[^\s'\"\[\]();&|]*|'[^']*/[^']*'|\"[^\"]*/[^\"]*\"", cmd):
                p = _expand(tok.strip("'\""), HOME)
                ext = os.path.splitext(p)[1]
                if os.path.isfile(p) and (ext in SCRIPT_EXT or not ext and os.access(p, os.X_OK)):  # scripts, not logs
                    for f in {p, os.path.realpath(p)}:
                        add(f if os.path.dirname(f) in generic else os.path.dirname(f))
    inst = _read(os.path.join(HOME, ".claude", "plugins", "installed_plugins.json")) or {}
    markets = _read(os.path.join(HOME, ".claude", "plugins", "known_marketplaces.json")) or {}
    for key in inst.get("plugins") or {}:
        name, _, market = key.partition("@")
        m = markets.get(market) if isinstance(markets.get(market), dict) else {}
        if (m.get("source") or {}).get("source") != "directory" or not m.get("installLocation"):
            continue
        loc = m["installLocation"]
        for pl in (_read(os.path.join(loc, ".claude-plugin", "marketplace.json")) or {}).get("plugins") or []:
            if isinstance(pl, dict) and pl.get("name") == name and isinstance(pl.get("source"), str):
                add(os.path.normpath(os.path.join(loc, pl["source"])))
    return [r for r in out if not any(r.startswith(x + "/") for x in out)]


def roots():
    env = os.environ.get("HARNESS_MEMORY_ROOTS")
    if env:
        return [os.path.expanduser(r).rstrip("/") for r in env.split(":") if r]
    rs = [os.path.expanduser(r).rstrip("/") for r in ROOTS_DEFAULT]
    return rs + [r for r in derived_roots() if not any(r == x or r.startswith(x + "/") for x in rs)]


def roots_cache():
    base = os.environ.get("XDG_STATE_HOME") or os.path.join(HOME, ".local", "state")
    return os.path.join(base, "harness-memory", "roots.txt")


def cmd_roots(a):
    """Print the roots; --refresh writes the substrings hook.sh matches (paths under HOME without the HOME part)."""
    rs = roots()
    if a.refresh:
        lines = [r[len(HOME) + 1:] if r.startswith(HOME + "/") else r for r in rs]
        f = roots_cache()
        os.makedirs(os.path.dirname(f), exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(f))
        with os.fdopen(fd, "w") as fh:
            fh.write("\n".join(lines) + "\n")
        os.replace(tmp, f)
    else:
        print("\n".join(tilde(r) for r in rs))


def _split_heredocs(text):
    """The shell text without heredoc bodies, and each body with the line that opened it."""
    lines, shell, docs, i = text.split("\n"), [], [], 0
    while i < len(lines):
        line = lines[i]
        shell.append(line)
        i += 1
        for m in HEREDOC.finditer(line):
            body = []
            while i < len(lines) and lines[i].strip() != m.group(2):
                body.append(lines[i])
                i += 1
            i += 1
            docs.append((line, "\n".join(body)))
    return "\n".join(shell), docs


def _expand(tok, cwd):
    tok = re.sub(r"^\$\{?HOME\}?(?=/|$)", HOME, tok)
    tok = os.path.expanduser(tok)
    return os.path.normpath(tok if os.path.isabs(tok) else os.path.join(cwd, tok))


def _hit(path, rs, rec):
    real = os.path.realpath(path)
    if real == rec or real.startswith(rec + "/") or path.startswith(rec + "/"):
        return None  # the memory itself is written by sim
    for r in rs:
        if any(p == r or p.startswith(r + "/") for p in (path, real)):
            return path
    return None


def _shell_targets(cmd, cwd):
    """Paths a shell command writes to (best effort, no execution)."""
    cmd = re.sub(r"\\\n", " ", cmd).replace("\n", " ;\n")  # shlex reads a newline as a space, not a command end
    cmd = re.sub(r"\b\d*>&\s*\d+|\b[02-9]>>?\s*\S+|<<-?\s*'?\"?\w+'?\"?", " ", cmd)  # fd dups, stderr, heredoc tags
    try:
        lx = shlex.shlex(cmd, posix=True, punctuation_chars=";&|()<>")
        lx.whitespace_split = True
        toks = list(lx)
    except ValueError:
        toks = cmd.split()
    out, seg, codes = [], [], []
    def flush(seg, cwd):
        words = [t for t in seg if not re.match(r"^\w+=", t)]
        while words and words[0] in ("sudo", "command", "env", "nice", "time", "xargs"):
            words = words[1:]
        if not words:
            return cwd
        c, args = os.path.basename(words[0]), [w for w in words[1:] if not w.startswith("-")]
        if INTERP.match(c):
            for j, w in enumerate(words[1:-1], 1):
                if re.match(r"^-[A-Za-z]*[ce]$|^--eval$", w):
                    codes.append((words[j + 1], " ".join(words[j + 2:])))
                    break
        if c == "cd" and args:
            return _expand(args[0], cwd)
        if c in ALL_ARGS:
            out.extend(args)
        elif c in LAST_ARG and args:
            out.append(args[-1])
        elif c == "tee":
            out.extend(args)
        elif c in ("sed", "perl") and any(re.match(r"^-[a-zA-Z]*i", w) or w.startswith("--in-place") for w in words[1:]):
            out.extend(args[1:] if c == "sed" and not any(w in ("-e", "-f") for w in words) else args)
        elif c == "git" and args and args[0] in GIT_WRITE:
            out.extend(args[1:] or [cwd])
        elif c in ("patch",):
            out.extend(args or [cwd])
        return cwd
    i = 0
    paths = []
    while i < len(toks):
        t = toks[i]
        if t in (">", ">>", ">|") and i + 1 < len(toks):
            paths.append(_expand(toks[i + 1], cwd))
            i += 2
            continue
        if t in SEP or set(t) <= set(";&|()"):
            cwd2 = flush(seg, cwd)
            paths += [_expand(p, cwd) for p in out]
            out.clear()
            cwd, seg = cwd2, []
        elif t not in ("<",):
            seg.append(t)
        i += 1
    flush(seg, cwd)
    paths += [_expand(p, cwd) for p in out]
    return paths, codes


def harness_target(data):
    """Return the harness path this tool call writes to, or None."""
    tool = data.get("tool_name", "")
    ti = data.get("tool_input") or {}
    if not isinstance(ti, dict):
        return None
    cwd = data.get("cwd") or os.getcwd()
    rs, rec = roots(), os.path.realpath(records_dir())
    if tool in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        p = ti.get("file_path") or ti.get("notebook_path") or ""
        return _hit(_expand(p, cwd), rs, rec) if p else None
    text = ti.get("command") or ti.get("patch") or ti.get("input") or ti.get("cmd") or ""
    if isinstance(text, list):
        text = " ".join(map(str, text))
    if not isinstance(text, str) or not text:
        return None
    if tool == "apply_patch" or "*** Begin Patch" in text:
        for m in re.finditer(r"\*\*\* (?:Update File|Add File|Delete File|Move to): (.+)", text):
            h = _hit(_expand(m.group(1).strip(), cwd), rs, rec)
            if h:
                return h
        return None
    shell, docs = _split_heredocs(text)
    codes = []
    for opener, body in docs:  # a heredoc is data, code for an interpreter, or shell for sh/bash
        cmds = [os.path.basename(w) for w in re.findall(r"[^\s;&|()<>]+", opener.split("<<")[0])]
        if any(INTERP.match(w) for w in cmds):
            codes.append((body, opener))
        elif any(w in ("sh", "bash", "dash", "zsh") for w in cmds):
            shell += "\n" + body
    paths, inline = _shell_targets(shell, cwd)
    for code, context in codes + inline:  # inline scripts: paths named in the script or on its own command line
        if CODE_WRITE.search(code):
            paths += [_expand(t, cwd) for t in PATH_RE.findall(code + "\n" + context)]
    for p in paths:
        h = _hit(p, rs, rec)
        if h:
            return h
    return None


def state_dir(*sub):
    base = os.environ.get("XDG_STATE_HOME") or os.path.join(HOME, ".local", "state")
    return os.path.join(base, "harness-memory", *sub)


def seen_dir():
    return state_dir("seen")


def _session_file(d, data):
    return os.path.join(d, re.sub(r"[^\w.-]", "_", data.get("session_id") or f"ppid-{os.getppid()}"))


def _aid_time(a):
    m = re.match(r"(\d{12})-", str(a.get("aid", "")))
    try:
        return dt.datetime.strptime(m.group(1), "%y%m%d%H%M%S") if m else dt.datetime.strptime(str(a.get("at")), "%Y-%m-%d")
    except ValueError:
        return dt.datetime.min


def recent_files(hours):
    """Files listed by attempts recorded in the last `hours` (absolute, plus their real paths)."""
    cutoff, out = dt.datetime.now() - dt.timedelta(hours=hours), set()
    for p in load_all():
        for a in p["attempts"]:
            if _aid_time(a) >= cutoff:
                for f in a.get("files") or []:
                    f = os.path.expanduser(str(f)).rstrip("/")
                    out.update({f, os.path.realpath(f)})
    return out


def covered(path, files):
    qs = (path, os.path.realpath(path))
    for f in files:
        if any(q == f or q.startswith(f + "/") for q in qs):
            return True
        tail = f[len(HOME):] if f.startswith(HOME + "/") and not os.path.exists(f) else None
        if tail and tail.count("/") >= 2 and any(q.endswith(tail) or (tail + "/") in q for q in qs):
            return True  # a record written with a guessed folder (~/project/... for a project elsewhere)
    return False


def prune_seen(d, days=7):
    cutoff = dt.datetime.now().timestamp() - days * 86400
    try:
        for n in os.listdir(d):
            fp = os.path.join(d, n)
            if os.path.getmtime(fp) < cutoff:
                os.remove(fp)
    except OSError:
        pass


def cmd_hook(a):
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return
    if not isinstance(data, dict):
        return
    target = harness_target(data)
    if not target:
        return
    try:  # for the end-of-turn check (sim stop)
        os.makedirs(state_dir("touched"), exist_ok=True)
        with open(_session_file(state_dir("touched"), data), "a") as f:
            f.write(target + "\n")
    except OSError:
        pass
    d = seen_dir()
    mark = _session_file(d, data)
    if os.path.exists(mark):
        return
    probs = load_all()
    due = waiting(probs)
    msg = [f"[harness-memory] You are about to change the agent harness ({tilde(target)}).",
           "Before this change: read the records below (skill: harness-memory). Cite the problem it addresses or open one "
           "(sim open \"<root cause>\"), then record it with a prediction: sim attempt <ID> --what ... --why ... "
           "--files ... --predict \"<what will be different>\". After it is tested: sim observe <ID> --fixed/--missed.",
           "Keep a change another record explains unless new evidence says otherwise; do not retry a failed direction without new evidence."]
    if due:
        msg.append(f"{len(due)} earlier attempt(s) still WAITING for an observed result (sim due).")
    msg.append("")
    intro = sum(len(l) + 1 for l in msg) // 4
    msg += render(probs, target, budget=max(200, a.budget - intro)) or ["(memory is empty)"]
    os.makedirs(d, exist_ok=True)
    try:  # O_EXCL: parallel tool calls in one session remind once
        os.close(os.open(mark, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
    except FileExistsError:
        return
    prune_seen(d)
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                             "additionalContext": "\n".join(msg)}}))


def cmd_stop(a):
    """Stop hook: name the harness files this session wrote that no recent attempt lists. Once per batch of files."""
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return
    if not isinstance(data, dict):
        return
    d = state_dir("touched")
    prune_seen(d)
    f = _session_file(d, data)
    try:
        with open(f) as fh:
            paths = list(dict.fromkeys(l.strip() for l in fh if l.strip()))
        os.remove(f)
    except OSError:
        paths = []
    files = recent_files(24) if paths else set()
    left = [p for p in paths if os.path.exists(p) and not covered(p, files)]
    if not left:
        remind_observe(data)
        return
    names = ", ".join(tilde(p) for p in left[:8]) + (f" and {len(left) - 8} more" if len(left) > 8 else "")
    print(json.dumps({"decision": "block", "reason":
        f"[harness-memory] This session changed harness files that no sim attempt lists: {names}. "
        "Record them before you finish: if they belong to an attempt you already made, run "
        "sim files <ID> [--attempt N] <paths>; otherwise sim attempt <ID> --what ... --why ... --files ... --predict ... "
        "(sim = python3 ~/.claude/skills/harness-memory/scripts/sim.py). This reminder is shown once; then finish your reply."}))


def remind_observe(data):
    """Stop hook: once per attempt, ask the session that recorded it to observe it (the owner is gone after the chat ends)."""
    d = state_dir("pending")
    prune_seen(d, days=14)
    f = _session_file(d, data)
    try:
        with open(f) as fh:
            ids = list(dict.fromkeys(l.strip() for l in fh if l.strip()))
        os.remove(f)
    except OSError:
        return
    open_ = {(p["id"], str(x["n"])) for p, x in waiting(load_all())}
    ids = [i for i in ids if tuple(i.split()) in open_]
    if not ids:
        return
    names = ", ".join(i.replace(" ", " #") for i in ids)
    print(json.dumps({"decision": "block", "reason":
        f"[harness-memory] Your attempt {names} still waits for its observed result. If you tested it, record it now: "
        "sim observe <ID> --attempt N --fixed \"...\" --missed \"...\". If it can only be seen later (a live run, the user's next use), "
        "add --missed \"not seen yet: <what will show it>\" so the next agent knows what to check. This reminder is shown once; then finish your reply."}))


SKIP_DIRS = {"synced", ".git", "node_modules", "__pycache__", ".venv", "records", "dist", "out"}


def cmd_gaps(a):
    """Harness files changed in the last --hours that no attempt lists (attempts from 24 h before the window count)."""
    cutoff = dt.datetime.now().timestamp() - a.hours * 3600
    files, changed = recent_files(a.hours + 24), []
    for r in dict.fromkeys(os.path.realpath(r) for r in roots()):
        walk = [(r, [], [os.path.basename(r)])] if os.path.isfile(r) else os.walk(r)
        for top, dirs, names in walk:
            dirs[:] = [x for x in dirs if x not in SKIP_DIRS]
            for n in names:
                fp = top if os.path.isfile(r) else os.path.join(top, n)
                if n.endswith((".pyc", ".log", ".lock")) or fp.endswith("/.codex/config.toml"):  # Codex rewrites it itself
                    continue
                try:
                    if os.path.getmtime(fp) >= cutoff:
                        changed.append(fp)
                except OSError:
                    pass
    left = [p for p in changed if not covered(p, files)]
    for p in left:
        print(tilde(p))
    print(f"sim: {len(changed)} harness file(s) changed in {a.hours} h, {len(left)} without a record", file=sys.stderr)


def cmd_files(a):
    p = load(a.id)
    n = a.attempt or (p["attempts"][-1]["n"] if p["attempts"] else 0)
    att = next((x for x in p["attempts"] if x["n"] == n), None)
    if att is None:
        sys.exit(f"sim: no attempt {n} in {p['id']}")
    att["files"] = list(dict.fromkeys((att.get("files") or []) + [tilde(os.path.abspath(os.path.expanduser(x))) for x in a.paths]))
    if "aid" not in att:
        save_head(p)
    else:
        save_attempt(p["id"], att)
    print(f"{p['id']} attempt {n}: {len(att['files'])} file(s)")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="sim", description=__doc__.split("\n\n")[0])
    sp = ap.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("list", help="the whole memory, compact; records touching --match first")
    s.add_argument("--match"); s.add_argument("--all", action="store_true")
    s.add_argument("--budget", type=int, default=LIST_BUDGET)
    s = sp.add_parser("show", help="one problem in full"); s.add_argument("id")
    s = sp.add_parser("open", help="open a problem (root-cause hypothesis); prints its id")
    s.add_argument("cause"); s.add_argument("--domain")
    s = sp.add_parser("attempt", help="record a change before testing it")
    s.add_argument("id"); s.add_argument("--what", required=True); s.add_argument("--why", required=True)
    s.add_argument("--files", nargs="*"); s.add_argument("--predict", action="append")
    s.add_argument("--model"); s.add_argument("--domain"); s.add_argument("--by")
    s = sp.add_parser("observe", help="record what the change actually did")
    s.add_argument("id"); s.add_argument("--attempt", type=int)
    s.add_argument("--fixed", action="append"); s.add_argument("--missed", action="append")
    s.add_argument("--note"); s.add_argument("--reverted", action="store_true")
    s.add_argument("--keep-open", action="store_true", help="do not close the problem on a fixed-only result")
    for name in ("close", "reopen"):
        s = sp.add_parser(name, help=f"{name} a problem"); s.add_argument("id"); s.add_argument("--note")
    sp.add_parser("due", help="attempts still waiting for an observed result")
    s = sp.add_parser("hook", help="PreToolUse hook (reads the tool call on stdin)")
    s.add_argument("--budget", type=int, default=1500)
    s = sp.add_parser("roots", help="the folders and files the hook watches"); s.add_argument("--refresh", action="store_true")
    sp.add_parser("stop", help="Stop hook: name harness files this session changed without a record (reads stdin)")
    s = sp.add_parser("gaps", help="harness files changed recently that no attempt lists"); s.add_argument("--hours", type=float, default=24)
    s = sp.add_parser("files", help="add files to an attempt"); s.add_argument("id"); s.add_argument("paths", nargs="+")
    s.add_argument("--attempt", type=int)
    a = ap.parse_args(argv)
    if a.cmd == "close":
        return cmd_status(a, "closed")
    if a.cmd == "reopen":
        return cmd_status(a, "open")
    {"list": cmd_list, "show": cmd_show, "open": cmd_open, "attempt": cmd_attempt,
     "observe": cmd_observe, "due": cmd_due, "hook": cmd_hook, "roots": cmd_roots,
     "stop": cmd_stop, "gaps": cmd_gaps, "files": cmd_files}[a.cmd](a)


if __name__ == "__main__":
    try:
        main()
        sys.stdout.flush()
    except BrokenPipeError:  # the reader (head, grep -m) closed early: not an error
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
