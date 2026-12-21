#!/usr/bin/env python3
"""List, then optionally delete, every file a Claude Code or Codex session left on this PC.

  python3 -I scripts/session_files.py --cwd <folder>      sessions started in that folder (and below)
  python3 -I scripts/session_files.py --id <session id>   one session (repeat --id for more)
  ... --delete                                            remove what was listed

Prints one path per line, then "N paths". With --delete it removes them and lists again: the last
line must be "0 paths". Skips a session whose transcript changed in the last 10 min (--force
includes it). Reads only the
first line of each transcript, so it never scans the gigabytes in ~/.claude/projects.
"""
import argparse, glob, json, os, re, shutil, subprocess, sys

HOME = os.path.expanduser("~")
CLAUDE, CODEX = os.path.join(HOME, ".claude"), os.path.join(HOME, ".codex")


def first_cwd(path):
    """The cwd recorded near the top of a transcript, or None."""
    try:
        with open(path) as f:
            for _ in range(20):
                line = f.readline()
                if not line:
                    break
                m = re.search(r'"cwd":\s*"([^"]+)"', line)
                if m:
                    return m.group(1)
    except OSError:
        pass
    return None


def sessions_in(folder):
    """{session id: kind} of every Claude or Codex session whose cwd is folder or below it."""
    folder, out = os.path.realpath(folder), {}
    under = lambda c: c and (c == folder or c.startswith(folder + "/"))
    enc = re.sub(r"[^A-Za-z0-9]", "-", folder)  # Claude's project dir name for a cwd
    for d in glob.glob(os.path.join(CLAUDE, "projects", enc + "*")):
        for t in glob.glob(os.path.join(d, "*.jsonl")):
            if under(first_cwd(t)):
                out[os.path.basename(t)[:-6]] = "claude"
    for t in glob.glob(os.path.join(CODEX, "sessions", "*", "*", "*", "rollout-*.jsonl")):
        if under(first_cwd(t)):
            out[re.search(r"([0-9a-f]{8}-[0-9a-f-]{27})\.jsonl$", t).group(1)] = "codex"
    return out


def files_of(sid):
    """Every path on this PC that belongs to one session id."""
    s8, paths = sid[:8], []
    for pat in (f"projects/*/{sid}.jsonl", f"projects/*/{sid}", f"session-env/{sid}", f"file-history/{sid}",
                f"tasks/session-{s8}", f"teams/session-{s8}", f"chats-by-name/*/*{s8}.jsonl"):
        paths += glob.glob(os.path.join(CLAUDE, pat))
    paths += glob.glob(os.path.join(CODEX, "sessions", "*", "*", "*", f"rollout-*{sid}.jsonl"))
    for pat in (f".cache/agent-files/{sid}.json", f".cache/agent-files/stats/{sid}.json",
                f".local/state/pinned-buddy/{sid}.json"):
        paths += glob.glob(os.path.join(HOME, pat))
    return sorted(set(paths))


def active_ids(ids, minutes=10):
    """Sessions whose transcript changed in the last minutes: probably still open. A Claude chat
    does not keep its transcript open, so tmux and /proc cannot tell; recent writes can."""
    import time
    cut = time.time() - minutes * 60
    return {sid for sid in ids for t in files_of(sid) if t.endswith(".jsonl") and "chats-by-name" not in t
            and os.path.getmtime(t) > cut}


def main():
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("--cwd")
    a.add_argument("--id", action="append", default=[])
    a.add_argument("--delete", action="store_true")
    a.add_argument("--force", action="store_true", help="include sessions written in the last 10 min")
    o = a.parse_args()
    if not o.cwd and not o.id:
        sys.exit(__doc__)
    ids = dict.fromkeys(o.id, "?")
    if o.cwd:
        ids.update(sessions_in(o.cwd))
    live = set() if o.force else active_ids(ids)
    for sid in live:
        print(f"skip {sid}: its transcript changed in the last 10 min, so it may still be open "
              f"(close it with agent-close, or pass --force)", file=sys.stderr)
    paths = [p for sid in ids if sid not in live for p in files_of(sid)]
    if o.delete:
        for p in paths:
            shutil.rmtree(p) if os.path.isdir(p) and not os.path.islink(p) else os.remove(p)
        paths = [p for sid in ids if sid not in live for p in files_of(sid)]
    for p in paths:
        print(p)
    print(f"{len(paths)} paths ({len(ids) - len(live)} sessions{', ' + str(len(live)) + ' active, skipped' if live else ''})")


if __name__ == "__main__":
    main()
