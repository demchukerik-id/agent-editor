#!/usr/bin/env python3
"""One-time seed: turn project-run/references/lessons.md into backfilled SIM problems.

usage: backfill_lessons.py LESSONS_MD SIM_PY [--dry]
Each "## <date> <agent>: <title>" becomes a problem named <title>, with one backfilled
attempt: what = the **Rule:** line, why = the incident text. Personal names are replaced
with "the user". Skips titles that already exist.
"""
import importlib.util
import re
import sys

lessons, sim_py = sys.argv[1], sys.argv[2]
dry = "--dry" in sys.argv
spec = importlib.util.spec_from_file_location("sim", sim_py)
sim = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sim)

text = open(lessons).read()
existing = {sim.norm(p["name"]) for p in sim.load_all()}
made = 0
for block in re.split(r"\n(?=## \d{4}-\d\d-\d\d )", text)[1:]:
    head, _, body = block.partition("\n")
    m = re.match(r"## (\d{4}-\d\d-\d\d) ([^:]+): (.+)", head)
    if not m:
        print("skip header:", head, file=sys.stderr)
        continue
    date, agent, title = m.groups()
    rule = re.search(r"\*\*Rule:\*\*\s*(.+)", body, re.S)
    what = rule.group(1).strip() if rule else body.strip()
    why = body[: rule.start()].strip() if rule else ""
    clean = lambda s: re.sub(r"\bErik's\b", "the user's", re.sub(r"\bErik\b", "the user", " ".join(s.split())))
    title, what, why = clean(title), clean(what), clean(why)
    if sim.norm(title) in existing:
        continue
    pid = "P-" + date[2:].replace("-", "") + "-" + sim.secrets.token_hex(2)
    p = {"id": pid, "name": title, "opened": date, "status": "open", "domain": "project process",
         "attempts": [{"n": 1, "at": date, "by": agent.strip(), "model": "", "domain": "project process",
                       "what": what, "why": why,
                       "files": ["~/agent-editor/tools/skills/project-run/references/lessons.md"],
                       "predicted": [], "observed": None, "backfilled": True}]}
    made += 1
    if dry:
        print(pid, "|", title, "|", what[:80])
    else:
        sim.save(p)
print(f"{'would create' if dry else 'created'} {made} problems", file=sys.stderr)
