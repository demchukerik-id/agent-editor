#!/usr/bin/env python3
"""Readable names for Claude Code chats, without touching the chats.

Builds ~/.claude/chats-by-name/:
  <project>/<date> · <name> · <id8>.jsonl   hard link to the real chat (same file, no extra space;
                                            Windows Explorer can open hard links, not WSL symlinks)
  INDEX.md                                  every chat: date, name, project, size, resume command

The real files in ~/.claude/projects keep their ID names, so --resume and running sessions are
unaffected. Only the start and end of each chat are read, and only for files that changed since
the last run, so a run costs a few hundred KB of reads instead of the whole 11 GB.

Run: python3 ~/.claude/scripts/chats-by-name.py   (cron runs it hourly)
"""
import json
import os
import re
import time
from datetime import datetime
from pathlib import Path

HOME = Path.home()
PROJECTS = HOME / ".claude" / "projects"
OUT = HOME / ".claude" / "chats-by-name"
CACHE = OUT / ".cache.json"
HEAD = 512 * 1024
TAIL = 256 * 1024
NOISE = re.compile(r"^<(local-command-|bash-|task-notification|cross-session|system-reminder|command-message)")


def read_part(path: Path, start: int, size: int) -> list[dict]:
    with open(path, "rb") as f:
        f.seek(start)
        chunk = f.read(size).decode("utf-8", "replace")
    lines = chunk.split("\n")
    if start > 0:
        lines = lines[1:]  # first line is cut
    out = []
    for line in lines:
        try:
            out.append(json.loads(line))
        except ValueError:
            pass  # cut last line, or a line longer than the window
    return out


def user_text(rec: dict) -> str:
    if rec.get("type") != "user" or rec.get("isMeta") or rec.get("isSidechain"):
        return ""
    content = (rec.get("message") or {}).get("content")
    if isinstance(content, list):
        content = " ".join(c.get("text", "") for c in content if c.get("type") == "text")
    if not isinstance(content, str):
        return ""
    command = re.search(r"<command-name>([^<]*)</command-name>", content)
    if command:
        return ""  # slash commands make poor titles
    text = content.strip()
    if NOISE.match(text):
        return ""
    return re.sub(r"\s+", " ", text)


def describe(path: Path) -> dict:
    size = path.stat().st_size
    head = read_part(path, 0, HEAD)
    tail = read_part(path, max(0, size - TAIL), TAIL) if size > HEAD else []
    info = {"cwd": "", "started": "", "first": "", "title": "", "last": ""}
    for rec in head:
        info["cwd"] = info["cwd"] or rec.get("cwd", "")
        info["started"] = info["started"] or rec.get("timestamp", "")
        if not info["first"]:
            info["first"] = user_text(rec)
    for rec in head + tail:
        if rec.get("type") == "custom-title" and rec.get("customTitle"):
            info["title"] = rec["customTitle"]
        if rec.get("timestamp"):
            info["last"] = rec["timestamp"]
    return info


def safe(text: str, limit: int) -> str:
    text = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", text)
    text = re.sub(r"\s+", " ", text).strip(" .")
    return text[:limit].rstrip(" .") or "untitled"


def local(ts: str) -> str:
    """ISO UTC timestamp from the chat → 'YYYY-MM-DD HH:MM' in local time."""
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone().strftime("%Y-%m-%d %H:%M")
    except ValueError:
        return ts[:16].replace("T", " ")


def human(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit in ("B", "KB") else f"{n:.1f} {unit}"
        n /= 1024
    return str(n)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    try:
        cache = json.loads(CACHE.read_text())
    except (OSError, ValueError):
        cache = {}

    chats = []
    for path in sorted(PROJECTS.glob("*/*.jsonl")):
        st = path.stat()
        key = str(path)
        hit = cache.get(key)
        if not hit or hit["mtime"] != st.st_mtime or hit["size"] != st.st_size:
            hit = {"mtime": st.st_mtime, "size": st.st_size, **describe(path)}
            cache[key] = hit
        chats.append((path, hit))
    live = {str(p) for p, _ in chats}
    cache = {k: v for k, v in cache.items() if k in live}

    wanted = {}
    rows = []
    for path, info in chats:
        sid = path.stem
        project = Path(info["cwd"]).name if info["cwd"] else path.parent.name
        date = local(info["started"])[:10] if info["started"] else time.strftime("%Y-%m-%d", time.localtime(info["mtime"]))
        name = info["title"] or info["first"] or "untitled"
        link = OUT / safe(project, 40) / f"{date} · {safe(name, 60)} · {sid[:8]}.jsonl"
        wanted[link] = path
        rows.append((info["last"] or info["started"], date, name, project, info["size"], info["cwd"], sid, link))

    # Make every wanted link point at its chat; drop links whose chat is gone or renamed.
    for link, target in wanted.items():
        link.parent.mkdir(parents=True, exist_ok=True)
        try:
            if link.exists() and os.path.samefile(link, target):
                continue
            link.unlink(missing_ok=True)
        except OSError:
            pass
        os.link(target, link)
    for old in OUT.glob("*/*.jsonl"):
        if old not in wanted:
            old.unlink()
    for folder in OUT.iterdir():
        if folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()

    rows.sort(reverse=True)
    total = sum(r[4] for r in rows)
    lines = [
        "# Claude Code chats",
        "",
        f"{len(rows)} chats, {human(total)}. Updated {time.strftime('%Y-%m-%d %H:%M')}. Newest activity first.",
        "",
        "Open a chat file from the project folders next to this file. To continue a chat, run its resume command.",
        "",
        "| Last active | Name | Project | Size | Resume |",
        "|---|---|---|---|---|",
    ]
    for last, date, name, project, size, cwd, sid, link in rows:
        when = local(last) if last else date
        title = safe(name, 80).replace("|", "/")
        resume = f"`cd \"{cwd}\" && claude --resume {sid}`" if cwd else f"`claude --resume {sid}`"
        rel = f"{link.parent.name}/{link.name}".replace(" ", "%20")
        lines.append(f"| {when} | [{title}]({rel}) | {project} | {human(size)} | {resume} |")
    (OUT / "INDEX.md").write_text("\n".join(lines) + "\n")
    CACHE.write_text(json.dumps(cache))
    print(f"{len(rows)} chats indexed in {OUT}")


if __name__ == "__main__":
    main()
