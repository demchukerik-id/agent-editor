#!/usr/bin/env python3
"""Check a skill folder against Anthropic's skill layout.

Usage: check_skill.py <skill-dir>
       check_skill.py --all <folder-of-skills>
Prints FAIL/WARN lines, then PASS or FAIL as the last line.
"""
import re
import sys
from pathlib import Path

ALLOWED_DIRS = {"references", "scripts", "assets", "examples", "evals", "agents"}
ALLOWED_TOP_FILES = {"SKILL.md", "LICENSE.txt", "LICENSE", "README.md"}
BODY_WARN, BODY_FAIL = 150, 500
DESC_MAX = 1024
TOC_LINES = 300
SPECIFIC = [  # values that differ per PC or per run, so they make a skill fit one machine
    ("user path", r"(?:/home/(?!<|user\b)[a-z][\w.-]*/|/mnt/c/Users/(?!<)[\w .-]+/|C:\\\\?Users\\\\?(?!<)[\w .-]+)"),
    ("pane id", r"(?<![\w%])%\d{1,4}\b(?![\w%])"),
    ("session id", r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b"),
]


def check(skill: Path) -> int:
    fails = 0

    def fail(msg):
        nonlocal fails
        fails += 1
        print(f"  FAIL {msg}")

    def warn(msg):
        print(f"  WARN {msg}")

    print(f"{skill.name}/")
    md = skill / "SKILL.md"
    if not md.is_file():
        fail("no SKILL.md")
        return fails
    text = md.read_text(encoding="utf-8", errors="replace")
    m = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S)
    if not m:
        fail("SKILL.md has no YAML frontmatter")
        return fails
    front, body = m.groups()

    name = re.search(r"^name:\s*(.+)$", front, re.M)
    desc = re.search(r"^description:\s*(.+?)(?=^\w+:|\Z)", front, re.M | re.S)
    if not name:
        fail("frontmatter has no name")
    else:
        n = name.group(1).strip().strip("\"'")
        if n != skill.name:
            fail(f"name '{n}' does not match folder '{skill.name}'")
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", n):
            fail(f"name '{n}' is not kebab-case")
    if not desc:
        fail("frontmatter has no description")
    else:
        d = " ".join(desc.group(1).split()).strip("\"'")
        if len(d) > DESC_MAX:
            fail(f"description is {len(d)} chars (max {DESC_MAX})")
        if not re.search(r"\b(use (this )?(skill )?(when|whenever|for|to)|triggers?)\b", d, re.I):
            warn("description does not say when to use the skill")

    lines = body.count("\n") + 1
    if lines > BODY_FAIL:
        fail(f"body is {lines} lines (max {BODY_FAIL}); move detail to references/")
    elif lines > BODY_WARN:
        warn(f"body is {lines} lines (target {BODY_WARN}); move detail to references/")

    musts = len(re.findall(r"\b(MUST|NEVER|ALWAYS)\b", body))
    if musts > 5:
        warn(f"{musts} MUST/NEVER/ALWAYS; give reasons instead")

    for p in skill.iterdir():
        if p.name.startswith(".") or p.name == "__pycache__":
            if p.name == "__pycache__":
                warn("__pycache__/ in skill folder")
            continue
        if p.is_dir() and p.name not in ALLOWED_DIRS:
            hint = " (rename to references/)" if p.name == "reference" else ""
            warn(f"folder '{p.name}/' is not a standard resource folder{hint}")
        if p.is_file() and p.name not in ALLOWED_TOP_FILES:
            where = "scripts/" if p.suffix in {".py", ".sh", ".js", ".ts"} else "references/"
            warn(f"loose file '{p.name}' at top level; move it to {where}")

    # Per-PC or per-run values in the method (body and scripts). examples.md and lessons may hold them.
    sources = [("SKILL.md", body)] + [(p.relative_to(skill).as_posix(), p.read_text(encoding="utf-8", errors="replace"))
                                      for p in sorted((skill / "scripts").rglob("*")) if p.is_file() and p.suffix in {".py", ".sh", ".js", ".ts", ""}] \
        if (skill / "scripts").is_dir() else [("SKILL.md", body)]
    for where, src in sources:
        for what, rx in SPECIFIC:
            hit = re.search(rx, src)
            if hit:
                warn(f"specific value in {where}: {what} '{hit.group(0)}'; use ~, a variable or a placeholder (general.md rule 4)")

    refs = skill / "references"
    if refs.is_dir():
        for f in sorted(refs.rglob("*.md")):
            rel = f.relative_to(skill).as_posix()
            if rel not in text and f.name not in text:
                warn(f"{rel} is never mentioned in SKILL.md, so no agent will read it")
            n = f.read_text(encoding="utf-8", errors="replace").count("\n")
            if n > TOC_LINES:
                head = f.read_text(encoding="utf-8", errors="replace").splitlines()[:30]
                if not any(re.search(r"contents|^\s*[-*\d.]+\s*\[", l, re.I) for l in head):
                    warn(f"{rel} is {n} lines with no contents list at the top")

    for ref in set(re.findall(r"`((?:references|scripts|assets|examples)/[^`\s]+)`", body)):
        if "<" in ref or "{" in ref or "*" in ref:
            continue
        if not (skill / ref).exists():
            warn(f"SKILL.md points to {ref}, not in this skill (fine if it is another repo's)")

    return fails


def main(argv):
    if len(argv) == 3 and argv[1] == "--all":
        skills = sorted(p for p in Path(argv[2]).expanduser().iterdir() if (p / "SKILL.md").is_file())
    elif len(argv) == 2:
        skills = [Path(argv[1]).expanduser().resolve()]
    else:
        print(__doc__.strip())
        return 2
    total = sum(check(s) for s in skills)
    print("PASS" if total == 0 else f"FAIL ({total})")
    return 0 if total == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
