#!/usr/bin/env python3
"""Extract a readable transcript from another agent's session log.

Handles both formats:
  codex   ~/.codex/sessions/YYYY/MM/DD/rollout-*.jsonl
  claude  ~/.claude/projects/<dir-key>/<session-id>.jsonl

usage:
  extract-context.py --list [--cwd PATH]
  extract-context.py --pane %4 [--out FILE]
  extract-context.py --session <id|path> [--out FILE]
  extract-context.py --agent codex-pane-4 [--out FILE]
  extract-context.py --claude [--cwd PATH] [--out FILE]    newest claude session for a cwd

options:
  --cwd PATH       only sessions whose cwd matches (default: $PWD)
  --last N         only the last N turns
  --no-tools       messages only, skip tool calls
  --full           do not truncate tool output (default caps at 1200 chars)
  --out FILE       write here (default: a file in the scratchpad dir, path printed)

Always strips base64 image blobs. A codex log is often 30 MB of embedded
images and 100 KB of actual conversation.
"""
import argparse, json, os, re, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path

CODEX = Path.home() / ".codex" / "sessions"
CLAUDE = Path.home() / ".claude" / "projects"
B64 = re.compile(r"data:image/[a-zA-Z+]+;base64,[A-Za-z0-9+/=\s]{200,}")
B64RAW = re.compile(r"[A-Za-z0-9+/=]{2000,}")


def clean(s):
    if not isinstance(s, str):
        s = str(s)
    s = B64.sub("[image data]", s)
    return B64RAW.sub("[base64 blob]", s)


def local(ts):
    """Session logs store UTC. Show local time or the user reads the wrong hour."""
    if not ts:
        return "--:--:--"
    try:
        d = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        return d.astimezone().strftime("%H:%M:%S")
    except Exception:
        return ts[11:19]


# ---------- finding sessions ----------

def codex_sessions(cwd=None):
    out = []
    for f in CODEX.rglob("rollout-*.jsonl"):
        try:
            with open(f, encoding="utf-8") as fh:
                meta = (json.loads(fh.readline()).get("payload") or {})
        except Exception:
            continue
        c = meta.get("cwd", "")
        if cwd and os.path.normpath(c) != os.path.normpath(cwd):
            continue
        out.append({"kind": "codex", "path": f, "id": meta.get("id", ""), "cwd": c,
                    "mtime": f.stat().st_mtime, "size": f.stat().st_size})
    return sorted(out, key=lambda x: x["mtime"], reverse=True)


def claude_sessions(cwd=None):
    out = []
    for f in CLAUDE.rglob("*.jsonl"):
        c = ""
        try:
            with open(f, encoding="utf-8") as fh:
                for _ in range(60):
                    line = fh.readline()
                    if not line:
                        break
                    d = json.loads(line)
                    if d.get("cwd"):
                        c = d["cwd"]
                        break
        except Exception:
            continue
        if cwd and os.path.normpath(c) != os.path.normpath(cwd):
            continue
        out.append({"kind": "claude", "path": f, "id": f.stem, "cwd": c,
                    "mtime": f.stat().st_mtime, "size": f.stat().st_size})
    return sorted(out, key=lambda x: x["mtime"], reverse=True)


def pane_cwd(pane):
    """Resolve a tmux pane id or session name to its working directory."""
    for fmt in ("#{pane_id}", "#{session_name}"):
        try:
            rows = subprocess.run(["tmux", "list-panes", "-a", "-F", fmt + "\t#{pane_current_path}"],
                                  capture_output=True, text=True, timeout=10).stdout
        except Exception:
            return None
        for row in rows.splitlines():
            if "\t" not in row:
                continue
            key, path = row.split("\t", 1)
            if key == pane:
                return path
    return None


def pane_session_name(pane):
    """A bare pane id like %4 carries no agent kind. Ask tmux for its session name."""
    try:
        rows = subprocess.run(["tmux", "list-panes", "-a", "-F", "#{pane_id}\t#{session_name}"],
                              capture_output=True, text=True, timeout=10).stdout
    except Exception:
        return None
    for row in rows.splitlines():
        if "\t" not in row:
            continue
        pid, name = row.split("\t", 1)
        if pid == pane:
            return name
    return None


def pane_kind(pane):
    """codex-pane-4 -> codex, claude-pane-2 -> claude, %4 -> look up its session name."""
    p = pane.lower()
    if "codex" in p:
        return "codex"
    if "claude" in p:
        return "claude"
    name = pane_session_name(pane)
    if name:
        n = name.lower()
        if "codex" in n:
            return "codex"
        if "claude" in n:
            return "claude"
    return None


# ---------- parsing ----------

def text_of(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for c in content:
            if not isinstance(c, dict):
                continue
            t = c.get("type", "")
            if "image" in t or c.get("image_url"):
                parts.append("[image]")
            else:
                v = c.get("text") or c.get("input_text") or ""
                if v:
                    parts.append(v)
        return "\n".join(parts)
    return str(content)


def strip_wrappers(s):
    s = re.sub(r"<user_instructions>.*?</user_instructions>", "[system instructions]", s, flags=re.S)
    s = re.sub(r"<environment_context>.*?</environment_context>", "[env]", s, flags=re.S)
    s = re.sub(r"<system-reminder>.*?</system-reminder>", "", s, flags=re.S)
    return s


def unwrap_codex_cmd(inp):
    """Codex tool input is JS that wraps the real shell command."""
    if isinstance(inp, str):
        try:
            inp = json.loads(inp)
        except Exception:
            pass
    if isinstance(inp, dict):
        cmd = inp.get("command", inp)
    else:
        cmd = inp
    if isinstance(cmd, list):
        cmd = " ".join(str(x) for x in cmd)
    cmd = str(cmd)
    inner = re.findall(r'cmd\s*:\s*"((?:[^"\\]|\\.)*)"', cmd)
    if inner:
        return "\n---\n".join(x.encode().decode("unicode_escape") for x in inner)
    return cmd


def parse_codex(path, cap, tools):
    out = []
    for raw in open(path, encoding="utf-8"):
        try:
            d = json.loads(raw)
        except Exception:
            continue
        if d.get("type") != "response_item":
            continue
        pl = d.get("payload") or {}
        t, role, ts = pl.get("type"), pl.get("role"), local(d.get("timestamp"))
        if t == "message" and role in ("user", "assistant"):
            body = strip_wrappers(text_of(pl.get("content"))).strip()
            if body:
                out.append(f"\n### {ts} {role.upper()}\n{body}\n")
        elif t == "reasoning":
            s = " ".join(x.get("text", "") for x in (pl.get("summary") or []) if isinstance(x, dict))
            if s.strip() and tools:
                out.append(f"_thinking: {s.strip()[:400]}_\n")
        elif t in ("custom_tool_call", "function_call") and tools:
            name = pl.get("name")
            body = unwrap_codex_cmd(pl.get("input") if t == "custom_tool_call" else pl.get("arguments"))
            out.append(f"\n#### {ts} TOOL {name}\n```\n{body[:2000]}\n```\n")
        elif t in ("custom_tool_call_output", "function_call_output") and tools:
            o = pl.get("output") or ""
            if isinstance(o, (dict, list)):
                o = json.dumps(o)
            n = len(o)
            if cap and n > cap:
                o = o[:cap] + f"\n...[{n} chars total]"
            out.append(f"OUTPUT:\n```\n{o}\n```\n")
    return out


def parse_claude(path, cap, tools):
    out = []
    for raw in open(path, encoding="utf-8"):
        try:
            d = json.loads(raw)
        except Exception:
            continue
        t, ts = d.get("type"), local(d.get("timestamp"))
        if d.get("isSidechain"):
            continue
        m = d.get("message") or {}
        if t == "user" and not d.get("isMeta"):
            c = m.get("content", "")
            if isinstance(c, list):
                res = [b for b in c if isinstance(b, dict) and b.get("type") == "tool_result"]
                if res:
                    if tools:
                        for b in res:
                            o = text_of(b.get("content"))
                            n = len(o)
                            if cap and n > cap:
                                o = o[:cap] + f"\n...[{n} chars total]"
                            out.append(f"OUTPUT:\n```\n{o}\n```\n")
                    continue
            body = strip_wrappers(text_of(c)).strip()
            if body:
                out.append(f"\n### {ts} USER\n{body}\n")
        elif t == "assistant":
            for b in m.get("content") or []:
                if not isinstance(b, dict):
                    continue
                if b.get("type") == "text" and b.get("text", "").strip():
                    out.append(f"\n### {ts} ASSISTANT\n{b['text'].strip()}\n")
                elif b.get("type") == "thinking" and tools:
                    s = (b.get("thinking") or "").strip()
                    if s:
                        out.append(f"_thinking: {s[:400]}_\n")
                elif b.get("type") == "tool_use" and tools:
                    inp = b.get("input") or {}
                    body = inp.get("command") or inp.get("file_path") or json.dumps(inp)[:2000]
                    out.append(f"\n#### {ts} TOOL {b.get('name')}\n```\n{str(body)[:2000]}\n```\n")
    return out


# ---------- main ----------

def main():
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--pane")
    ap.add_argument("--agent")
    ap.add_argument("--session")
    ap.add_argument("--codex", action="store_true")
    ap.add_argument("--claude", action="store_true")
    ap.add_argument("--cwd", default=os.getcwd())
    ap.add_argument("--any-cwd", action="store_true")
    ap.add_argument("--last", type=int)
    ap.add_argument("--no-tools", action="store_true")
    ap.add_argument("--full", action="store_true")
    ap.add_argument("--out")
    a = ap.parse_args()

    cwd = None if a.any_cwd else a.cwd
    target = a.pane or a.agent
    kind = None
    if target:
        kind = pane_kind(target)
        p = pane_cwd(target)
        if p:
            cwd = p
        if not kind and not p:
            print(f"'{target}' is not a live tmux pane or session, and its name does not say "
                  f"codex or claude. Run --list to see what exists, or pass --session <id>.",
                  file=sys.stderr)
            sys.exit(2)
    if a.codex:
        kind = "codex"
    if a.claude:
        kind = "claude"

    if a.session and ("/" in a.session or a.session.endswith(".jsonl")):
        path = Path(a.session)
        kind = kind or ("codex" if "codex" in str(path) else "claude")
        chosen = {"kind": kind, "path": path, "id": path.stem, "cwd": "", "mtime": path.stat().st_mtime, "size": path.stat().st_size}
        cands = [chosen]
    else:
        cands = []
        if kind in (None, "codex"):
            cands += codex_sessions(cwd)
        if kind in (None, "claude"):
            cands += claude_sessions(cwd)
        cands.sort(key=lambda x: x["mtime"], reverse=True)
        if a.session:
            cands = [c for c in cands if c["id"].startswith(a.session)]

    if not cands:
        print("no matching session found. try --any-cwd or --list", file=sys.stderr)
        sys.exit(1)

    if a.list:
        for c in cands[:20]:
            when = datetime.fromtimestamp(c["mtime"]).strftime("%Y-%m-%d %H:%M")
            print(f'{c["kind"]:7s} {when}  {c["size"]/1e6:7.1f} MB  {c["id"][:8]}  {c["cwd"]}')
            print(f'         {c["path"]}')
        return

    chosen = cands[0]
    cap = 0 if a.full else 1200
    tools = not a.no_tools
    parts = (parse_codex if chosen["kind"] == "codex" else parse_claude)(chosen["path"], cap, tools)

    if a.last:
        idx = [i for i, p in enumerate(parts) if p.startswith("\n### ")]
        if len(idx) > a.last:
            parts = parts[idx[-a.last]:]

    when = datetime.fromtimestamp(chosen["mtime"]).strftime("%Y-%m-%d %H:%M")
    header = (f"# Transcript: {chosen['kind']} {chosen['id'][:8]}\n"
              f"- file: {chosen['path']}\n- cwd: {chosen['cwd']}\n"
              f"- last activity: {when} local\n- times below are local\n\n")
    body = clean(header + "".join(parts))

    out = a.out
    if not out:
        scratch = os.environ.get("CLAUDE_SCRATCHPAD") or "/tmp"
        out = str(Path(scratch) / f"transcript-{chosen['kind']}-{chosen['id'][:8]}.md")
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text(body, encoding="utf-8")
    turns = sum(1 for p in parts if p.startswith("\n### "))
    calls = sum(1 for p in parts if p.startswith("\n#### "))
    print(f"{out}\n{turns} messages, {calls} tool calls, {len(body)//1024} KB "
          f"(source {chosen['size']/1e6:.1f} MB)")


if __name__ == "__main__":
    main()
