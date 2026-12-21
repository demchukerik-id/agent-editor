#!/usr/bin/env python3
"""Global benchmarks read from one Claude Code session transcript (the .jsonl under ~/.claude/projects/<project>/).

  session_metrics.py <transcript.jsonl> [--from ISO] [--to ISO] [--json]

S3  Erik's minutes per turn: time from the agent's last message to his next prompt (capped at 10 min: longer is a
    break, not reading), plus about 1 min per prompt for writing it.
S5  Proof after the last edit: share of turns that changed project files (Edit/Write or a file-writing shell
    command; scratch files in /tmp and notes/docs .md/.txt don't count) and then ran a check (tests, a screenshot
    read back, a dry run, cmp/diff, curl) before the turn ended. Hand-checked on 22 sampled turns, 2026-11-04.
S6  Unattended run length: how long the agent worked on its own after each of Erik's prompts (median and p90).
Also: Erik's prompts, agent turns. Agent relays (tmux-bridge, subagent hand-backs) and system notices are not counted
as Erik's prompts. Read-only; streams the file, so a large transcript is fine.
"""
import argparse, datetime as dt, json, re, statistics, sys

CHECK = re.compile(r"pytest|unittest|node --check|py_compile|npm (?:run )?test|bun test|shot\.sh|screenshot|\bcurl\b|"
                   r"check_skill|test_bench|bench(?:\.py)? score|dry-run|bash -n|\bcmp\s|\bdiff\s|grep -c|playwright", re.I)
SCRATCH = ("/tmp/", "/dev/")  # scratch and test copies are not deliverables; so is $VAR/ when the command set VAR=/tmp/...


def bash_targets(cmd):
    """Files a shell command writes: redirect targets, sed -i files, the last argument of cp/mv/install/rsync."""
    out = re.findall(r"(?<![0-9&>])>>?\s*([^\s;&|)]+)", cmd)
    out += [m.split()[-1] for m in re.findall(r"\bsed -i\S*\s+(?:'[^']*'|\"[^\"]*\"|\S+)\s+([^;&|\n]+)", cmd)]
    out += [m.split()[-1] for m in re.findall(r"(?:^|[;&|]\s*)(?:cp|mv|install|rsync)\s+([^;&|\n]+)", cmd)]
    if re.search(r"open\([^)]*,\s*['\"][wa]|\.write_text\(|json\.dump\(|\btee\b", cmd):
        if not all(t.startswith(SCRATCH) or "scratchpad" in t for t in re.findall(r"[~/$][\w./${}-]+", cmd)):
            out.append("<script>")  # a script writing files counts unless it only touches scratch paths
    tmpvars = re.findall(r"\b(\w+)=[\"']?/tmp/", cmd)
    for v in tmpvars:  # S=/tmp/x; echo > $S/a  -> $S is scratch here
        out = [("/tmp/" + t.split("/", 1)[-1]) if re.match(rf"\$\{{?{v}\}}?/", t.strip("'\"")) else t for t in out]
    out = [t.strip("'\"") for t in out]
    # a '>' inside code ("x > groups.length") is a comparison, not a file: keep only path-shaped targets
    path = re.compile(r"^(<script>|[~$\w./{}-]*/[~$\w./{}-]*|[\w.-]+\.[A-Za-z0-9]{1,5})$")
    return [t for t in out if path.match(t) and not t.startswith(SCRATCH) and "scratchpad" not in t]


def is_doc(path):
    return str(path).lower().endswith((".md", ".txt"))


CAP = 600  # seconds
DUP = 120  # the same text again within 2 minutes is one prompt recorded twice, not a repeat by Erik
# lines in the user role that Erik did not type: relays from agents and other PCs, interrupt notices, compaction summaries
NOT_ERIK = ("[tmux-bridge", "[browser-bridge", "[remote-bridge", "[Request interrupted", "Start now: act on the spawner brief",
            "This session is being continued from a previous conversation", "Caveat: The messages below")


# tmux-bridge messages since 2026-11-28: "[" + the sender's mascot (Private Use Area-B) or a robot icon + name
AGENT_MSG = re.compile(r"\[[\U0001F916\U00100000-\U0010FFFD]")


def ts(s):
    d = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    return d if d.tzinfo else d.astimezone()  # a date without a zone means local time


def erik_prompt(d):
    """A prompt Erik typed: a user line with text, not a tool result, not a relay or a system notice."""
    if d.get("type") != "user" or d.get("isMeta") or d.get("isSidechain"):
        return None
    c = d.get("message", {}).get("content")
    if isinstance(c, list):
        if any(isinstance(b, dict) and b.get("type") == "tool_result" for b in c):
            return None
        c = " ".join(b.get("text", "") for b in c if isinstance(b, dict) and b.get("type") == "text")
    c = (c or "").strip()
    if not c or c.startswith("<") or c.startswith(NOT_ERIK) or AGENT_MSG.match(c) or "Another Claude session sent a message" in c[:200]:
        return None
    return c


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("transcript")
    ap.add_argument("--from", dest="frm")
    ap.add_argument("--to")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    lo = ts(a.frm) if a.frm else None
    hi = ts(a.to) if a.to else None

    def records():
        """Transcript lines with a type and a readable time; anything else (odd or broken lines) is skipped."""
        with open(a.transcript, encoding="utf-8") as fh:
            for line in fh:
                try:
                    d = json.loads(line)
                    if not isinstance(d, dict) or d.get("type") not in ("user", "assistant"):
                        continue
                    if not isinstance(d.get("message"), dict):
                        d["message"] = {}
                    yield d, ts(d["timestamp"])
                except (ValueError, TypeError, AttributeError, KeyError):
                    continue

    if lo:  # the task began with Erik's prompt just before its start was recorded: count that turn too
        starts = [t for d, t in records() if t <= lo and erik_prompt(d) is not None]
        lo = starts[-1] if starts else lo
    turns, cur, last_agent, last_p = [], None, None, None
    for d, t in records():
        if (lo and t < lo) or (hi and t > hi):
            continue
        p = erik_prompt(d)
        if p is not None and last_p and p == last_p[0] and (t - last_p[1]).total_seconds() < DUP:
            continue
        if p is not None:
            last_p = (p, t)
            if cur:
                turns.append(cur)
            cur = {"start": t, "wait": (t - last_agent).total_seconds() if last_agent else None,
                   "end": t, "edited": False, "checked_after_edit": False, "tools": 0}
            continue
        if cur is None or d["type"] != "assistant":
            continue
        cur["end"] = last_agent = t
        for b in d.get("message", {}).get("content", []) or []:
            if not (isinstance(b, dict) and b.get("type") == "tool_use"):
                continue
            cur["tools"] += 1
            name, inp = b.get("name", ""), b.get("input", {}) or {}
            cmd = inp.get("command", "") if name == "Bash" else ""
            if name in ("Edit", "Write", "NotebookEdit"):
                targets = [str(inp.get("file_path", ""))]
                targets = [t for t in targets if not t.startswith(SCRATCH) and "scratchpad" not in t]
            elif cmd and not CHECK.search(cmd):
                targets = bash_targets(cmd)
            else:
                targets = []
            # notes and docs (PROJECT.md, lessons, README) have nothing to test, so they neither need nor undo proof
            if [t for t in targets if not is_doc(t)]:
                cur["edited"], cur["checked_after_edit"] = True, False
            elif cur["edited"] and ((cmd and CHECK.search(cmd)) or (name == "Read" and str(inp.get("file_path", "")).lower().endswith((".png", ".jpg")))):
                cur["checked_after_edit"] = True
    if cur:
        turns.append(cur)

    waits = [min(t["wait"], CAP) for t in turns if t["wait"] is not None]
    runs = sorted((t["end"] - t["start"]).total_seconds() for t in turns if t["tools"])
    edited = [t for t in turns if t["edited"]]
    p90 = runs[min(len(runs) - 1, -(-9 * len(runs) // 10) - 1)] if runs else 0  # nearest rank: never below the median
    out = {
        "prompts": len(turns),
        "erik_minutes": round((sum(waits) + 60 * len(turns)) / 60, 1),
        "erik_minutes_per_prompt": round((sum(waits) + 60 * len(turns)) / 60 / max(1, len(turns)), 2),
        "proof_after_edit_pct": round(100 * sum(t["checked_after_edit"] for t in edited) / len(edited), 1) if edited else None,
        "turns_with_edits": len(edited),
        "unattended_median_min": round(statistics.median(runs) / 60, 2) if runs else 0,
        "unattended_p90_min": round(p90 / 60, 2),
    }
    if a.json:
        print(json.dumps(out))
    else:
        print(f"prompts by Erik      {out['prompts']}")
        print(f"S3 Erik's minutes    {out['erik_minutes']} total, {out['erik_minutes_per_prompt']} per prompt")
        pct = "—" if out["proof_after_edit_pct"] is None else f"{out['proof_after_edit_pct']}%"
        print(f"S5 proof after edit  {pct} of {out['turns_with_edits']} turns that changed files")
        print(f"S6 unattended run    median {out['unattended_median_min']} min, p90 {out['unattended_p90_min']} min")


if __name__ == "__main__":
    sys.exit(main())
