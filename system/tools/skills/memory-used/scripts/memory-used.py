#!/usr/bin/env python3
"""One number: total context (memory) this Claude Code session has used, across compactions.

Definition: for the first segment, the peak context size reached before compaction
(system prompt, tools, and every message). For each later segment, only the growth
(peak minus the size right after compaction), so the compaction summary and the
re-sent system prompt are not counted twice. Context sizes come from the API usage
fields on every request (input + cache_read + cache_creation), so each is exact.
Pass -v for the per-segment table. Pass a transcript path or session id to pick a session."""
import json, os, sys, glob, time

WINDOW = 1_000_000

def pick_transcript(arg):
    """This session's transcript. Defaults to $CLAUDE_CODE_SESSION_ID, so it never reads
    another session's file; the newest file in the folder is often a different session."""
    if arg and os.path.isfile(arg): return arg
    sid = arg or os.environ.get("CLAUDE_CODE_SESSION_ID")
    if not sid:
        sys.exit("memory-used: Claude Code only. No CLAUDE_CODE_SESSION_ID; pass a session id or transcript path.")
    base = os.path.expanduser("~/.claude/projects")
    files = [f for f in glob.glob(os.path.join(base, "**", f"{sid}.jsonl"), recursive=True)
             if "/subagents/" not in f.replace("\\", "/")]
    if not files: sys.exit(f"memory-used: no transcript for session {sid} under {base}")
    return max(files, key=os.path.getmtime)

def main():
    args = [a for a in sys.argv[1:] if a != "-v"]; verbose = "-v" in sys.argv
    path = pick_transcript(args[0] if args else None)
    segments, cur, model = [], [], None
    for line in open(path, encoding="utf-8", errors="ignore"):
        try: d = json.loads(line)
        except Exception: continue
        if d.get("subtype") == "compact_boundary":
            segments.append(cur); cur = []; continue
        m = d.get("message") or {}
        u = m.get("usage")
        if not u: continue
        model = m.get("model") or model
        ctx = u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0) + u.get("cache_creation_input_tokens", 0)
        cur.append((ctx, u.get("output_tokens", 0)))
    segments.append(cur)
    segments = [s for s in segments if s] or [[(0, 0)]]
    total = 0
    rows = []
    for i, s in enumerate(segments):
        start, peak, end = s[0][0], max(c for c, _ in s), s[-1][0]
        total += peak - (start if i else 0)
        rows.append((i, start, peak, end))
    if not verbose:
        print(f"{total:,}"); return
    sid = os.path.basename(path).replace(".jsonl", "")
    print(f"session {sid}  model {model}  transcript touched {int(time.time()-os.path.getmtime(path))}s ago")
    h = ("segment", "start", "peak", "end")
    print(f"{h[0]:<22}{h[1]:>12}{h[2]:>12}{h[3]:>12}")
    for i, start, peak, end in rows:
        label = f"segment {i+1}" + (" (compacted)" if i < len(rows) - 1 else " (current)")
        print(f"{label:<22}{start:>12,}{peak:>12,}{end:>12,}")
    now = segments[-1][-1][0]
    print(f"\ncompactions {len(segments)-1}   context now {now:,} / {WINDOW:,} ({now*100/WINDOW:.1f}%)")
    print(f"total memory used {total:,}")

main()
