#!/usr/bin/env python3
"""Tests for agent_audit.py. Every file they touch is in a temp folder they create.

  python3 -I scripts/test_agent_audit.py      # PASS: "N passed"
"""
import json, os, shutil, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "agent_audit.py")
passed = failed = 0


def check(name, ok, info=""):
    global passed, failed
    passed += bool(ok)
    failed += not ok
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  -> {info}"))


def iso(t):
    return time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime(t))


class World:
    """A fake machine: pins, Agent Files index, transcripts, one task folder, stub tools on PATH."""

    def __init__(self, root):
        self.root = root
        for d in ("pins", "af", "projects/p", "task", "bin", "cache"):
            os.makedirs(f"{root}/{d}", exist_ok=True)
        self.task = f"{root}/task"
        self.log = f"{root}/calls.log"
        for tool in ("tmux-bridge", "pinned-buddy-note"):
            with open(f"{root}/bin/{tool}", "w") as f:
                f.write(f'#!/bin/sh\necho "{tool} $*" >> "{self.log}"\n')
            os.chmod(f"{root}/bin/{tool}", 0o755)
        with open(f"{root}/bin/tmux", "w") as f:   # every pane is alive except %99999
            f.write('#!/bin/sh\ncase "$*" in *pane_current_command*) printf "%%1 claude\\n%%2 claude\\n";; *list-panes*) echo "%1 %2";; *display*) echo "%1";; esac\n')
        os.chmod(f"{root}/bin/tmux", 0o755)

    def pin(self, sid, name, version, pane="%1"):
        json.dump({"name": name, "version": version, "pane": pane}, open(f"{self.root}/pins/{sid}.json", "w"))

    def index(self, key, sids, paths):
        p = f"{self.root}/af/index.json"
        idx = json.load(open(p)) if os.path.exists(p) else {"agents": {}}
        idx["agents"][key] = {"sessions": sids, "paths": [{"path": x, "isDir": os.path.isdir(x), "when": w} for x, w in paths]}
        json.dump(idx, open(p, "w"))

    def transcript(self, sid, lines):
        with open(f"{self.root}/projects/p/{sid}.jsonl", "w") as f:
            for l in lines:
                f.write(json.dumps(l) + "\n")

    def bench(self, checks, created):
        json.dump({"v": 2, "task": "test task", "size": "30m", "created": iso(created), "checks": checks},
                  open(f"{self.task}/BENCH.json", "w"))

    def run(self, key, *args):
        env = dict(os.environ, AUDIT_PINS=f"{self.root}/pins", AUDIT_AGENT_FILES=f"{self.root}/af",
                   AUDIT_PROJECTS=f"{self.root}/projects", AUDIT_CACHE=f"{self.root}/cache",
                   PATH=f"{self.root}/bin:" + os.environ["PATH"])
        r = subprocess.run([sys.executable, "-I", SCRIPT, key, "--no-llm", "--json", "--dir", self.task, *args],
                           env=env, capture_output=True, text=True, timeout=120)
        if r.returncode:
            raise RuntimeError(r.stderr)
        out = json.loads(r.stdout)
        return out[0] if isinstance(out, list) and len(out) == 1 else out


def bash(t, cmd="ls"):
    return {"type": "assistant", "timestamp": iso(t), "message": {"content": [{"type": "tool_use", "name": "Bash", "input": {"command": cmd}}]}}


def human(t, text):
    return {"type": "user", "timestamp": iso(t), "origin": {"kind": "human"}, "cwd": "/x", "message": {"content": text}}


def check_(cid, status, at, **kw):
    return {"id": cid, "cat": "function", "check": f"check {cid}", "verify": "v", "status": status, "evidence": "e" * 20,
            "at": iso(at), **kw}


def verdicts(rep):
    return {c["id"]: c["verdict"] for c in rep["checks"]}


def main():
    root = tempfile.mkdtemp(prefix="agent-audit-test-")
    try:
        now = time.time()
        w = World(root)
        code = f"{w.task}/tool.py"
        open(code, "w").write("print(1)\n")
        os.utime(code, (now - 3000, now - 3000))
        w.pin("s1", "Kit", "v1.0")
        w.pin("s2", "Kit", "v1.0", pane="%2")          # a second session for the same key
        w.index("Kit v1.0", ["s1"], [(code, now - 3000)])
        w.transcript("s1", [human(now - 5000, "build the tool"), bash(now - 2000)])
        w.transcript("s2", [human(now - 4000, "[tmux-bridge from:%4] not Erik"), bash(now - 1500)])
        w.bench([check_("B1", "pass", now - 4000),                 # before the last write -> stale
                 check_("B2", "pass", now - 1000),                 # after the write, command ran between -> confirmed
                 check_("B3", "user", now - 1000),                 # unverified, still counted
                 check_("B4", "na", now - 1000),
                 check_("B5", "open", now - 1000)], now - 6000)
        r = w.run("Kit v1.0", "--dry-run")
        v = verdicts(r)
        check("stale pass before last code write", v["B1"] == "stale", v)
        check("fresh pass with a command after the write is confirmed", v["B2"] == "confirmed", v)
        check("user stays in the total as unverified, na leaves it", v["B3"] == "unverified" and v["B4"] == "na", v)
        check("complete % = 1 confirmed of 4 (na out of the total)", r["complete"] == 25, r["complete"])
        check("two sessions of one key are both read", len(r["transcripts"]) == 2, r["transcripts"])
        check("dry run writes nothing", not os.path.exists(f"{w.task}/AUDIT.json") and not os.path.exists(f"{root}/af/audits.json"))

        # pass after the write but no command in between -> stale
        w.transcript("s2", [bash(now - 3500)])
        w.transcript("s1", [human(now - 5000, "build the tool")])
        check("pass with no command after the write is stale", verdicts(w.run("Kit v1.0", "--dry-run"))["B2"] == "stale")
        w.transcript("s1", [human(now - 5000, "build the tool"), bash(now - 2000)])

        # write mode: AUDIT.json + index keyed by the pin key, then a removed check is caught by the freeze
        r = w.run("Kit v1.0")
        idx = json.load(open(f"{root}/af/audits.json"))
        e = idx["agents"].get("Kit v1.0", {})
        check("index keyed 'Name vX.Y' with ints", e.get("complete") == r["complete"] and isinstance(e.get("audited_at"), int), e)
        check("AUDIT.json written in the task folder", os.path.exists(f"{w.task}/AUDIT.json"))
        check("index path is the task's AUDIT.json", e.get("audit", "").endswith("AUDIT.json"), e)
        check("top failure is plain words under 70 chars", e.get("top_failure") == "1 of 5 checks not done or failing", e.get("top_failure"))
        b = json.load(open(f"{w.task}/BENCH.json"))
        b["checks"] = [c for c in b["checks"] if c["id"] != "B5"]
        json.dump(b, open(f"{w.task}/BENCH.json", "w"))
        v = verdicts(w.run("Kit v1.0"))
        check("check removed after the first audit counts as failed", v.get("B5") == "failed", v)

        # started by bench after GATE PASS: the owner comes from the index, an unchanged checklist is skipped
        w.index("Kit v1.0", ["s1"], [(code, now - 3000), (f"{w.task}/BENCH.json", now - 100)])
        env = dict(os.environ, AUDIT_PINS=f"{root}/pins", AUDIT_AGENT_FILES=f"{root}/af", AUDIT_PROJECTS=f"{root}/projects",
                   AUDIT_CACHE=f"{root}/cache", PATH=f"{root}/bin:" + os.environ["PATH"])
        auto = lambda: subprocess.run([sys.executable, "-I", SCRIPT, "--dir", w.task, "--no-llm", "--auto"], env=env,
                                      capture_output=True, text=True, timeout=120)
        b = json.load(open(f"{w.task}/BENCH.json"))
        b["checks"][0]["status"] = "fail"                 # the checklist changed since the last audit
        json.dump(b, open(f"{w.task}/BENCH.json", "w"))
        before = os.path.getmtime(f"{w.task}/AUDIT.json")
        r1 = auto()
        check("--dir alone finds the agent that wrote BENCH.json", r1.returncode == 0 and "Kit v1.0" in r1.stdout, r1.stdout[-200:] + r1.stderr[-200:])
        mid = os.path.getmtime(f"{w.task}/AUDIT.json")
        r2 = auto()
        check("--auto skips a checklist already audited", r2.stdout == "" and os.path.getmtime(f"{w.task}/AUDIT.json") == mid and mid >= before,
              r2.stdout[-100:])

        # daily sweep: an agent over the threshold with new work is audited, then skipped until it writes again
        os.makedirs(f"{root}/af/sessions", exist_ok=True)
        json.dump({"sessions": [{"name": "Kit", "version": "v1.0", "files": 3 << 20}, {"name": "Tiny", "version": "", "files": 10}]},
                  open(f"{root}/af/sessions/2026-11-06.json", "w"))
        sw = lambda: subprocess.run([sys.executable, "-I", SCRIPT, "--sweep", "--mb", "1", "--dry-run"], env=env,
                                    capture_output=True, text=True, timeout=120).stdout
        first = sw()
        check("sweep audits the agent over the threshold only", "Kit v1.0: " in first and "Tiny" not in first, first)
        os.utime(code, (time.time() - 5, time.time() - 5))
        json.dump(json.load(open(f"{w.task}/AUDIT.json")) | {"audited_at": int(time.time())}, open(f"{w.task}/AUDIT.json", "w"))
        check("sweep skips an agent with no new work since its audit", "no new work" in sw(), "")
        check("sweep log written", os.path.exists(f"{root}/cache/sweep.log"))

        # reviewer findings: writes elsewhere, missing pass time, bad time, no category, sandbox outside the copy
        elsewhere = f"{root}/other-project/x.py"
        os.makedirs(os.path.dirname(elsewhere)); open(elsewhere, "w").write("x")
        os.utime(code, (now - 3000, now - 3000))              # the sweep test above touched it
        w.index("Kit v1.0", ["s1"], [(code, now - 3000), (elsewhere, now)])
        bb = json.load(open(f"{w.task}/BENCH.json"))
        bb["checks"] = [check_("B1", "pass", now - 1000), {"id": "B2", "status": "pass", "check": "no time or category"},
                        check_("B3", "pass", now - 1000) | {"at": "07/11/2026"}]
        json.dump(bb, open(f"{w.task}/BENCH.json", "w"))
        v = verdicts(w.run("Kit v1.0", "--dry-run"))
        check("a write in another project does not make passes stale (F4)", v.get("B1") == "confirmed", v)
        check("a pass with no time is stale, not confirmed (F6)", v.get("B2") == "stale", v)
        check("a time in an unknown format does not crash (F12)", v.get("B3") == "stale", v)
        sys.path.insert(0, HERE)
        import agent_audit as A
        esc = f"{root}/escape"
        rc, _ = A.sandbox(f"touch {esc}", w.task)
        check("the sandbox blocks writes to /tmp outside its copy (F5)", rc != 0 and not os.path.exists(esc), rc)

        # every project of the agent: two task folders give two rows and summed totals; quick reuses the last full audit
        t2 = f"{root}/task2"
        os.makedirs(t2)
        json.dump({"v": 2, "task": "second", "size": "30m", "created": iso(now - 6000),
                   "checks": [check_("B1", "pass", now - 1000), check_("B2", "open", now - 1000)]}, open(f"{t2}/BENCH.json", "w"))
        w.index("Kit v1.0", ["s1"], [(code, now - 3000), (f"{w.task}/BENCH.json", now - 100), (f"{t2}/BENCH.json", now - 50)])
        r = subprocess.run([sys.executable, "-I", SCRIPT, "Kit v1.0", "--no-llm", "--json"], env=env, capture_output=True, text=True, timeout=120)
        reps = json.loads(r.stdout)
        row = json.load(open(f"{root}/af/audits.json"))["agents"]["Kit v1.0"]
        c = [sum(x["counts"][i] for x in reps) for i in range(4)]
        check("all of the agent's projects are audited", len(reps) == 2 and len(row["tasks"]) == 2, [x["task"] for x in reps])
        check("card totals add every project's counts", row["complete"] == round(100 * c[0] / c[1]), (row["complete"], c))
        prev = json.load(open(f"{t2}/AUDIT.json"))
        prev["asks"] = [{"ask": "x", "quote": "build x", "on_task": True, "checks": []}]
        json.dump(prev, open(f"{t2}/AUDIT.json", "w"))
        os.utime(f"{t2}/BENCH.json", (now, now))
        open(f"{t2}/new.py", "w").write("x")                     # a code change after the last audit
        r = subprocess.run([sys.executable, "-I", SCRIPT, "Kit v1.0", "--quick", "--json"], env=env, capture_output=True, text=True, timeout=120)
        q = [x for x in json.loads(r.stdout) if x["task"] == t2]
        check("quick refresh reuses the last full audit's asks, no headless call", q and q[0]["asks_missing"] == 1 and q[0]["llm_cost_usd"] == 0, q[:1])
        os.remove(f"{t2}/new.py")

        # a folder whose BENCH.json another agent wrote is that agent's project, not this one's
        w.index("Other v1.0", [], [(f"{t2}/BENCH.json", now + 10)])
        r = subprocess.run([sys.executable, "-I", SCRIPT, "Kit v1.0", "--quick", "--json", "--dry-run"], env=env, capture_output=True, text=True, timeout=120)
        check("another agent's benchmarked project is not scored for this agent", t2 not in [x["task"] for x in json.loads(r.stdout)], r.stdout[:200])

        # 5-minute refresh: an open agent is re-scored once, then skipped while nothing changed
        rf = lambda: subprocess.run([sys.executable, "-I", SCRIPT, "--refresh"], env=env, capture_output=True, text=True, timeout=120).stdout
        first, second = rf(), rf()
        check("refresh re-scores an open agent, then skips it while unchanged", "Kit v1.0:" in first and second.strip() == "no agent changed",
              (first[-120:], second[-60:]))

        # second review: a test run re-proves only code checks; a reload counts as a restart; status words close items
        os.utime(code, (now - 3000, now - 3000))
        bb = json.load(open(f"{w.task}/BENCH.json"))
        bb["checks"] = [check_("B1", "pass", now - 4000) | {"cat": "function"}, check_("B2", "pass", now - 4000) | {"cat": "intent"}]
        bb["size"] = "2h"                                      # the restart step applies to tasks over 30 min
        json.dump(bb, open(f"{w.task}/BENCH.json", "w"))
        runs = [{"type": "assistant", "timestamp": iso(now - 2000), "message": {"content": [
            {"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": "python3 -I tests/test_tool.py"}}]}},
                {"type": "user", "timestamp": iso(now - 1990), "message": {"content": [{"type": "tool_result", "tool_use_id": "t1", "content": "12 passed, 0 failed"}]}},
                {"type": "assistant", "timestamp": iso(now - 1900), "message": {"content": [
            {"type": "tool_use", "id": "t2", "name": "Bash", "input": {"command": "agent-tabs reload: Reload Window"}}]}}]
        w.transcript("s1", [human(now - 5000, "build the tool")] + runs)
        w.index("Kit v1.0", ["s1"], [(code, now - 3000)])
        r = w.run("Kit v1.0", "--dry-run")
        v = verdicts(r)
        check("a passing test run after the change re-proves a code check", v.get("B1") == "confirmed", v)
        check("a test run does not re-prove an intent check", v.get("B2") == "stale", v)
        prev = json.load(open(f"{w.task}/AUDIT.json")) if os.path.exists(f"{w.task}/AUDIT.json") else {}
        json.dump(prev | {"one_time": ["B2"]}, open(f"{w.task}/AUDIT.json", "w"))
        q = subprocess.run([sys.executable, "-I", SCRIPT, "Kit v1.0", "--quick", "--json", "--dry-run", "--dir", w.task], env=env,
                           capture_output=True, text=True, timeout=120)
        qv = {c["id"]: c["verdict"] for c in json.loads(q.stdout)[0]["checks"]}
        check("a check marked one-time is not made stale by a later code change", qv.get("B2") == "confirmed", qv)
        c5 = [p for p in r["cleanup"] if p["pass"] == 5]
        check("no review before the change means the review step fails", c5 and c5[0]["verdict"] == "fail", c5)
        rv = [{"type": "assistant", "timestamp": iso(now - 3300), "message": {"content": [
            {"type": "tool_use", "id": "rv1", "name": "Agent", "input": {"description": "review the code"}}]}}]
        w.transcript("s1", [human(now - 5000, "build the tool")] + rv + runs)
        c5 = [p for p in w.run("Kit v1.0", "--dry-run")["cleanup"] if p["pass"] == 5]
        check("a review whose fixes were written within 30 min counts (Oliver's case)", c5 and c5[0]["verdict"] == "pass", c5)
        sys.path.insert(0, HERE); import agent_audit as A4
        late = f"{w.task}/nested/deep/late.py"; os.makedirs(os.path.dirname(late), exist_ok=True); open(late, "w").write("x")
        agl = {"paths": [{"path": late, "dir": False, "when": now - 9000}], "key": "Kit v1.0"}
        check("a file's own time counts when the index lags behind a write (Oliver's sessions.js)",
              (A4.last_write(agl, w.task, deep=False) or 0) >= now - 60, A4.last_write(agl, w.task, deep=False))
        __import__("shutil").rmtree(f"{w.task}/nested")
        c6 = [p for p in r["cleanup"] if p["pass"] == 6]
        check("a reload after the change counts as the restart check", c6 and c6[0]["verdict"] == "pass", c6)

        sys.path.insert(0, HERE)
        import agent_audit as A2
        cut = A2.short("Last report unproven: the restart check after the newest install was not shown at all")
        check("top failure is cut at a word with an ellipsis", len(cut) <= 70 and cut.endswith("\u2026") and " " + cut[:-1].split()[-1] + " " in
              " the restart check after the newest install was not shown at all ", cut)

        # agents' own checks (round 3): a benchmark found from bench.py commands, a retired folder skipped, no checklist = not measurable
        real = f"{root}/real-home"; os.makedirs(real)
        json.dump({"v": 2, "task": "moved", "size": "30m", "created": iso(now - 6000), "checks": [check_("B1", "pass", now - 100)]},
                  open(f"{real}/BENCH.json", "w"))
        old_home = f"{root}/old-home"; os.makedirs(old_home)
        open(f"{old_home}/PROJECT.md", "w").write("# old\nRetired 2026-11-07: moved to the real folder.\n")
        w.pin("s9", "Mover", "v1.0")
        w.index("Mover v1.0", ["s9"], [])
        w.transcript("s9", [{"type": "assistant", "timestamp": iso(now - 200), "cwd": real, "message": {"content": [
            {"type": "tool_use", "id": "b9", "name": "Bash", "input": {"command": "python3 bench.py set . B1 pass 'ok ok ok ok ok ok'"}}]}}] +
            [{"type": "user", "cwd": old_home, "timestamp": iso(now - 300), "message": {"content": "x"}}] * 25)
        r = subprocess.run([sys.executable, "-I", SCRIPT, "Mover v1.0", "--no-llm", "--json", "--dry-run"], env=env, capture_output=True, text=True, timeout=120)
        mv = json.loads(r.stdout)
        mv = mv if isinstance(mv, list) else [mv]
        check("a benchmark found through bench.py commands is audited, the retired folder is not",
              [x["task"] for x in mv] == [real], [x["task"] for x in mv])
        w.pin("s8", "Nolist", "v1.0"); w.index("Nolist v1.0", ["s8"], [])
        w.transcript("s8", [{"type": "user", "cwd": real, "timestamp": iso(now - 300), "message": {"content": "x"}}])
        r = subprocess.run([sys.executable, "-I", SCRIPT, "Nolist v1.0", "--no-llm", "--json", "--dry-run", "--dir", old_home], env=env,
                           capture_output=True, text=True, timeout=120)
        nl = json.loads(r.stdout)
        nl = nl[0] if isinstance(nl, list) else nl
        check("a project with no checklist has no completeness score, not 0", nl["complete"] is None, nl["complete"])
        check("a project with no checklist adds nothing to the card's completeness total", nl["counts"][:2] == [0, 0], nl["counts"])

        sub = f"{w.task}/subproj"; os.makedirs(sub, exist_ok=True)
        open(f"{sub}/PROJECT.md", "w").write("# another agent's project\n"); open(f"{sub}/code.py", "w").write("x")
        lw_files = [f for f in __import__("glob").glob(f"{w.task}/**", recursive=True)]
        sys.path.insert(0, HERE); import agent_audit as A3
        check("a sub-project folder with its own PROJECT.md is not walked as this project's code",
              not any("subproj" in f for f in A3.walk(w.task)), [f for f in A3.walk(w.task) if "subproj" in f])
        __import__("shutil").rmtree(sub)
        # two agents in one folder never read each other's verdicts (Oliver v4.1/v6.0 got v5.1's)
        w.pin("s7", "Twin2", "v1.0"); w.index("Twin2 v1.0", ["s7"], [])
        w.transcript("s7", [{"type": "user", "cwd": w.task, "timestamp": iso(now - 300), "message": {"content": "x"}}] * 25)
        r = subprocess.run([sys.executable, "-I", SCRIPT, "Twin2 v1.0", "--no-llm", "--json", "--dir", w.task], env=env,
                           capture_output=True, text=True, timeout=120)
        t2r = json.loads(r.stdout); t2r = t2r[0] if isinstance(t2r, list) else t2r
        shared = json.load(open(f"{w.task}/AUDIT.json"))
        stale = f"{root}/af/audits/Twin2 v1.0/AUDIT.json"
        os.makedirs(os.path.dirname(stale), exist_ok=True); open(stale, "w").write("{}")
        subprocess.run([sys.executable, "-I", SCRIPT, "Twin2 v1.0", "--no-llm", "--json", "--dir", w.task], env=env, capture_output=True, timeout=120)
        check("an old private audit file no project points to is removed", not os.path.exists(stale))
        check("a second agent in the same folder writes its own audit file", t2r["path"] != f"{w.task}/AUDIT.json" and shared["agent"] == "Kit v1.0",
              (t2r["path"], shared.get("agent")))

        # done time: safe leftovers cleaned, judge verdicts used and reused, the 70% send threshold, disputes and grades
        cache = f"{w.task}/pkg/__pycache__"; os.makedirs(cache, exist_ok=True); open(f"{cache}/m.pyc", "w").write("x")
        oldbak, newbak = f"{w.task}/old.bak", f"{w.task}/new.bak"
        open(oldbak, "w").write("x"); open(newbak, "w").write("x"); os.utime(oldbak, (now - 9 * 86400, now - 9 * 86400))
        outside = f"{root}/elsewhere.bak"; open(outside, "w").write("x"); os.utime(outside, (now - 9 * 86400, now - 9 * 86400))
        with open(f"{root}/bin/claude", "w") as f:
            f.write("#!/bin/sh\necho '" + json.dumps({"total_cost_usd": 0.01, "structured_output": {"passes": [
                {"name": "docs current", "verdict": "pass", "why": "README describes the change"}]}}) + "'\n")
        os.chmod(f"{root}/bin/claude", 0o755)
        r = subprocess.run([sys.executable, "-I", SCRIPT, "Kit v1.0", "--judge", "--json", "--dir", w.task], env=env,
                           capture_output=True, text=True, timeout=120)
        jr = json.loads(r.stdout); jr = jr[0] if isinstance(jr, list) else jr
        check("done time deletes the cache folder and the old untracked backup only",
              not os.path.exists(cache) and not os.path.exists(oldbak) and os.path.exists(newbak) and os.path.exists(outside),
              (os.path.exists(cache), os.path.exists(oldbak), os.path.exists(newbak), os.path.exists(outside)))
        check("every automatic deletion is logged", "old.bak" in open(f"{root}/cache/cleaned.log").read())
        docs = [p for p in jr["cleanup"] if p["name"] == "docs current"]
        check("the judge's verdict replaces the script's for a judged step", docs and docs[0].get("judged") and docs[0]["verdict"] == "pass", docs)
        q = subprocess.run([sys.executable, "-I", SCRIPT, "Kit v1.0", "--quick", "--json", "--dir", w.task], env=env,
                           capture_output=True, text=True, timeout=120)
        qd = [p for p in json.loads(q.stdout)[0]["cleanup"] if p["name"] == "docs current"]
        check("a quick pass keeps the judgment while nothing new was written", qd and qd[0].get("judged"), qd)
        with open(f"{root}/bin/claude", "w") as f:      # like Claude Code: a project folder for the run's cwd
            f.write('#!/bin/sh\nd=$(pwd | sed "s/[^A-Za-z0-9]/-/g"); mkdir -p "$HOME/.claude/projects/$d/memory"\n'
                    "echo '" + json.dumps({"total_cost_usd": 0.01, "structured_output": {"passes": [], "asks": [], "one_time": []}}) + "'\n")
        envh = dict(env, HOME=f"{root}/home")
        os.makedirs(f"{root}/home/.claude/projects", exist_ok=True)
        subprocess.run([sys.executable, "-I", SCRIPT, "Kit v1.0", "--judge", "--json", "--dry-run", "--dir", w.task], env=envh,
                       capture_output=True, text=True, timeout=120)
        left = os.listdir(f"{root}/home/.claude/projects")
        check("a judged audit leaves no project folders from its headless runs", left == [], left)
        os.remove(f"{root}/bin/claude"); os.remove(newbak); os.remove(outside)
        subprocess.run([sys.executable, "-I", SCRIPT, "Kit v1.0", "--dispute", "C2", "the folder is untracked"], env=env, capture_output=True, timeout=60)
        subprocess.run([sys.executable, "-I", SCRIPT, "Kit v1.0", "--grade", "docs current", "pass"], env=env, capture_output=True, timeout=60)
        w.run("Kit v1.0", "--dir", w.task)
        ix = json.load(open(f"{root}/af/audits.json"))
        check("disputes are counted and Erik's grades give an agreement number", ix.get("disputes") == 1 and ix["agreement"]["n"] == 1, ix.get("agreement"))

        # Erik 2026-11-08: committing is not a rule; uncommitted files are information, never a failed step
        gitd = f"{root}/gitproj"; os.makedirs(gitd); subprocess.run(["git", "init", "-q", gitd])
        open(f"{gitd}/PROJECT.md", "w").write("# p\n"); open(f"{gitd}/new.py", "w").write("x")
        w.pin("s6", "Gitty", "v1.0"); w.index("Gitty v1.0", ["s6"], [(f"{gitd}/new.py", now - 100)])
        w.transcript("s6", [{"type": "user", "cwd": gitd, "timestamp": iso(now - 300), "message": {"content": "x"}}] * 25)
        r = subprocess.run([sys.executable, "-I", SCRIPT, "Gitty v1.0", "--no-llm", "--json", "--dry-run", "--dir", gitd], env=env,
                           capture_output=True, text=True, timeout=120)
        gr = json.loads(r.stdout); gr = gr[0] if isinstance(gr, list) else gr
        g = [p for p in gr["cleanup"] if p["name"] == "uncommitted files"]
        check("uncommitted files are shown as information and not counted", g and g[0]["verdict"] == "info"
              and gr["counts"][3] == len([p for p in gr["cleanup"] if p["verdict"] not in ("na", "info")]), (g, gr["counts"]))

        # Oliver: another agent's write to a shared file is not this agent's; an editor reload counts for editor code
        sys.path.insert(0, HERE); import agent_audit as A5
        shf = f"{w.task}/shared.js"; open(shf, "w").write("x")
        A5._OTHERS["Kit v1.0"] = {shf}
        ag5 = {"key": "Kit v1.0", "paths": [{"path": shf, "dir": False, "when": now - 5000}]}
        check("a shared file's newer time from another agent is not credited to this agent",
              abs((A5.last_write(ag5, None) or 0) - (now - 5000)) < 2, A5.last_write(ag5, None))
        logd = f"{root}/elogs/20261107T000000/window1/exthost"; os.makedirs(logd)
        stamp = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now - 10)) + ".000"
        open(f"{logd}/exthost.log", "w").write(f"{stamp} [info] Extension host with pid 1 started\n")
        A5.EDITOR_LOGS = f"{root}/elogs"
        check("an editor extension-host start after the last write is found", A5.editor_reload_after(now - 100) is not None)
        os.remove(shf)

        # a checklist deep inside the agent's repo that names its session is found, and the repo is its scope
        repo = f"{root}/repo2"; card = f"{repo}/notes/deep/card"; os.makedirs(card)
        subprocess.run(["git", "init", "-q", repo]); open(f"{repo}/README.md", "w").write("# r\n")
        code5 = [f"{repo}/src{i}.js" for i in range(5)]
        for c5 in code5:
            open(c5, "w").write("x")
        json.dump({"v": 2, "task": "card", "size": "30m", "created": iso(now - 6000), "transcript": f"{root}/projects/p/s5.jsonl",
                   "checks": [check_("B1", "pass", now - 100)]}, open(f"{card}/BENCH.json", "w"))
        w.pin("s5", "Deep", "v1.0"); w.index("Deep v1.0", ["s5"], [(c, now - 200) for c in code5])
        w.transcript("s5", [{"type": "user", "cwd": repo, "timestamp": iso(now - 300), "message": {"content": "x"}}])
        r = subprocess.run([sys.executable, "-I", SCRIPT, "Deep v1.0", "--no-llm", "--json", "--dry-run"], env=env, capture_output=True, text=True, timeout=120)
        dr = json.loads(r.stdout); dr = dr if isinstance(dr, list) else [dr]
        check("a checklist five folders deep in the agent's repo is found (Oliver's agent-card)", card in [x["task"] for x in dr], [x["task"] for x in dr])

        # Oliver's 0% after a one-line change: the card keeps the last proven score, and the builder gets one nudge
        pk = f"{root}/proven"; os.makedirs(pk)
        pcode = f"{pk}/app.py"; open(pcode, "w").write("x"); os.utime(pcode, (now - 4000, now - 4000))
        json.dump({"v": 2, "task": "p", "size": "30m", "created": iso(now - 6000), "checks": [check_("B1", "pass", now - 3000)]},
                  open(f"{pk}/BENCH.json", "w"))
        w.pin("s4", "Prov", "v1.0", pane="%1"); w.index("Prov v1.0", ["s4"], [(pcode, now - 4000)])
        w.transcript("s4", [{"type": "assistant", "timestamp": iso(now - 3500), "cwd": pk, "message": {"content": [
            {"type": "tool_use", "id": "p1", "name": "Bash", "input": {"command": "ls"}}]}}])
        q = lambda: json.loads(subprocess.run([sys.executable, "-I", SCRIPT, "Prov v1.0", "--quick", "--json", "--dir", pk], env=env,
                                              capture_output=True, text=True, timeout=120).stdout)[0]
        first = q()
        os.utime(pcode, (now - 1200, now - 1200))                  # a one-line change 20 min ago, after the pass
        open(w.log, "w").close()
        second, third = q(), q()
        check("after a later code change the last proven score is kept", first["complete"] == 100 and second["complete"] == 0
              and second["complete_proven"] == 100 and second["stale"] == 1, (first["complete"], second["complete"], second.get("complete_proven")))
        # A task seen for the first time already stale still gets its proven score (computed, not remembered).
        pk2 = f"{root}/proven2"; os.makedirs(pk2)
        pcode2 = f"{pk2}/tool.py"; open(pcode2, "w").write("x"); os.utime(pcode2, (now - 1200, now - 1200))
        json.dump({"v": 2, "task": "p2", "size": "2h", "created": iso(now - 6000), "checks": [check_("B1", "pass", now - 3000),
                   check_("B2", "open", now - 3000)]}, open(f"{pk2}/BENCH.json", "w"))
        w.pin("s6", "Fresh", "v1.0", pane="%2"); w.index("Fresh v1.0", ["s6"], [(pcode2, now - 1200)])
        w.transcript("s6", [{"type": "assistant", "timestamp": iso(now - 1300), "cwd": pk2, "message": {"content": [
            {"type": "tool_use", "id": "p2", "name": "Bash", "input": {"command": "ls"}}]}}])
        fresh = json.loads(subprocess.run([sys.executable, "-I", SCRIPT, "Fresh v1.0", "--quick", "--json", "--dir", pk2], env=env,
                                          capture_output=True, text=True, timeout=120).stdout)[0]
        check("a task first seen already stale shows its proven score (1 of 2 checks: 50)", fresh["complete_proven"] == 50 and fresh["stale"] == 1,
              (fresh.get("complete_proven"), fresh.get("stale")))
        rs = {c["name"]: c for c in fresh.get("cleanup", [])}.get("restart check after last fix", {})
        check("a command-line script nothing is running needs no restart", rs.get("verdict") == "pass" and "loads fresh" in rs.get("why", ""), rs)
        check("editor code still needs a reload", A2.needs_restart(["/x/ext/sessions.js"]) is True and A2.needs_restart(["/x/tool.py"]) is False)

        nud = [l for l in open(w.log).read().splitlines() if "tmux-bridge message %1 " in l and "went stale" in l]
        check("one stale-check nudge per burst of code changes, not every refresh", len(nud) == 1, nud)

        # unversioned pin key
        w.pin("s3", "Desktop", "")
        w.index("Desktop", ["s3"], [])
        w.transcript("s3", [])
        check("unversioned pin key 'Desktop' resolves", w.run("Desktop", "--dry-run")["agent"] == "Desktop")

        # leftovers and dead-pane state files
        open(f"{w.task}/old.bak", "w").write("x")
        os.makedirs(f"{w.task}/state", exist_ok=True)
        open(f"{w.task}/state/%99999.json", "w").write("{}")
        open(f"{w.task}/state/%1.json", "w").write("{}")
        c2 = [p for p in w.run("Kit v1.0", "--dry-run")["cleanup"] if p["name"] == "no leftovers"][0]
        check("leftover .bak and dead-pane file found, live pane kept", c2["verdict"] == "fail" and "1 dead-pane" in c2["why"]
              and "1 leftovers" in c2["why"], c2)
        for f in ("old.bak", "state/%99999.json", "state/%1.json"):
            os.remove(f"{w.task}/{f}")

        # gate mode: message to the builder, then Erik after 3 rounds
        open(w.log, "w").close()
        for _ in range(3):
            w.run("Kit v1.0", "--send")
        log = open(w.log).read()
        check("rounds 1-3 go to the builder pane", log.count("tmux-bridge message") == 3 and "pinned-buddy-note" not in log, log)
        r = w.run("Kit v1.0", "--send")
        check("round 4 goes to Erik as a note", "pinned-buddy-note" in open(w.log).read() and r["rounds"] == 4, r["rounds"])
        msg = [l for l in open(w.log).read().splitlines() if "tmux-bridge message" in l][0]
        check("gate message has the scores", "complete" in msg and "Round 1 of 3" in msg, msg)

        # run commands: fail-before/pass-after, in a git repo
        g = f"{root}/repo"
        os.makedirs(g)
        subprocess.run(["git", "init", "-q", g])
        subprocess.run(["git", "-C", g, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "old",
                        "--date", iso(now - 9000)], env=dict(os.environ, GIT_COMMITTER_DATE=iso(now - 9000)))
        open(f"{g}/feature.txt", "w").write("on\n")
        os.utime(f"{g}/feature.txt", (now - 3000, now - 3000))
        w.task = g
        w.index("Kit v1.0", ["s1"], [(f"{g}/feature.txt", now - 3000)])
        w.bench([check_("B1", "pass", now - 1000, run="grep -q on feature.txt"),
                 check_("B2", "pass", now - 1000, run="true"),
                 check_("B3", "pass", now - 1000, run="grep -q off feature.txt")], now - 6000)
        v = verdicts(w.run("Kit v1.0", "--dry-run"))
        check("run command that fails on the old version and passes now is confirmed", v["B1"] == "confirmed", v)
        check("hollow run command (passes on old version too) fails", v["B2"] == "failed", v)
        check("run command that fails now fails", v["B3"] == "failed", v)

        # sandbox: real folders are read-only for run commands
        target = os.path.expanduser("~/.cache/agent-audit-test-ro")
        os.makedirs(target, exist_ok=True)
        w.bench([check_("B1", "pass", now - 1000, run=f"touch {target}/written")], now - 6000)
        v = verdicts(w.run("Kit v1.0", "--dry-run"))
        check("sandbox blocks writes to $HOME", v["B1"] == "failed" and not os.path.exists(f"{target}/written"), v)
        shutil.rmtree(target, ignore_errors=True)
    finally:
        shutil.rmtree(root, ignore_errors=True)
    print(f"{passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
