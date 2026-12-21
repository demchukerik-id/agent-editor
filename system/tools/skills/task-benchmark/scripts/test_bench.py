#!/usr/bin/env python3
"""Regression tests for task-benchmark. Every command runs on throwaway data in a temp copy of the skill, so the real
ledger is never touched. One test per bug found in review (2026-11-05).

  python3 scripts/test_bench.py        -> "N passed", or the failing cases and exit 1
"""
import glob, json, os, shutil, subprocess, sys, tempfile, zlib, struct
os.environ["AGENT_AUDIT_AUTO"] = "0"   # no real audits from the tests; t_audit_after_pass turns it on with a stub

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = tempfile.mkdtemp(prefix="bench-test-")
os.environ["SPEED_LOG"] = os.path.join(TMP, "speed.jsonl")   # tests never touch the real speed log
COPY = os.path.join(TMP, "skill")
shutil.copytree(SKILL, COPY, ignore=shutil.ignore_patterns("__pycache__", "ledger"))
LEDGER = os.path.join(COPY, "references", "ledger")
os.makedirs(LEDGER)
fails, passed, n = [], 0, [0]
ALL = "deploy,visual,coverage,function,data,edge,persist,env,integration,perf,scope,cleanup,safety,report"


def run(*a, ok=True):
    r = subprocess.run([sys.executable, os.path.join(COPY, "scripts", "bench.py"), *a], capture_output=True, text=True)
    if ok and r.returncode != 0:
        raise AssertionError(f"bench {' '.join(a[:3])} exited {r.returncode}: {(r.stderr or r.stdout).strip()[-240:]}")
    return r


def task(size="2h", check=True):
    """A fresh task dir with one passed intent check and every needed category skipped."""
    n[0] += 1
    d = os.path.join(TMP, f"t{n[0]}")
    run("init", d, "test task", "--said", "do it", "--size", size)
    if check:
        run("add", d, "B1", "intent", "does the thing", "run it", "--said", "do it")
        run("set", d, "B1", "pass", "ran it: exit 0, printed 3 rows")
        run("skip", d, ALL, "throwaway test task")
    return d


def st(d):
    return json.load(open(os.path.join(d, "BENCH.json")))


def png(path, w, h):
    raw = b"".join(b"\x00" + b"\x80" * (w * 3) for _ in range(h))
    chunk = lambda t, data: struct.pack(">I", len(data)) + t + data + struct.pack(">I", zlib.crc32(t + data))
    open(path, "wb").write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                           + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def transcript(path, start="2026-01-01T10:00"):
    """start: minute (UTC, 'YYYY-MM-DDTHH:MM') of the task's first prompt."""
    lines = [
        {"type": "user", "timestamp": "2020-01-01T09:00:00Z", "message": {"content": "an older task in the same session"}},
        {"type": "user", "timestamp": f"{start}:00Z", "message": {"content": "build it"}},
        {"type": "assistant", "timestamp": f"{start}:50Z", "message": {"content": [
            {"type": "tool_use", "name": "Edit", "input": {"file_path": "/srv/app/app.py"}},
            {"type": "tool_use", "name": "Bash", "input": {"command": "python3 -m pytest -q"}}]}},
        {"type": "user", "timestamp": f"{start}:55Z", "message": {"content": "[Request interrupted by user]"}},
        {"type": "user", "timestamp": "2099-01-01T10:04:00Z", "message": {"content": "now change Y"}},
        {"type": "user", "timestamp": "2099-01-01T10:04:30Z", "message": {"content": "now change Y"}},
        {"type": "assistant", "timestamp": "2099-01-01T10:06:00Z", "message": {"content": [
            {"type": "tool_use", "name": "Bash", "input": {"command": "echo y > /tmp/scratch.txt; tmux-bridge read %pane >/dev/null"}},
            {"type": "tool_use", "name": "Bash", "input": {"command": "sed -i 's/a/b/' /srv/app/app.py"}},
            {"type": "tool_use", "name": "Bash", "input": {"command": "cat >> /srv/app/PROJECT.md <<'EOF'"}}]}},
    ]
    open(path, "w").write("\n".join(json.dumps(x) for x in lines))
    return path


def metrics(path, *extra):
    r = subprocess.run([sys.executable, os.path.join(COPY, "scripts", "session_metrics.py"), path, "--json", *extra], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-200:]
    return json.loads(r.stdout)


# ---- the workflow ----

def t_init_and_flag_values():
    d = os.path.join(TMP, "init")
    run("init", d, "x", "--said", "--raw quote", "--size", "2h")
    assert st(d)["said"] == "--raw quote", "a value starting with -- stays a value"
    assert run("init", d, "x", ok=False).returncode != 0, "init must not overwrite"


def t_gate_tiers_by_size():
    d = task("30m", check=False)
    run("add", d, "B1", "intent", "does it", "run it", "--said", "do it")
    run("set", d, "B1", "pass", "ran it: exit 0, printed 3 rows")
    out = run("score", d, ok=False).stdout
    assert "function" in out and "deploy" in out and "visual" not in out, out  # a 30m task needs only intent, function, deploy


def t_evidence_rules():
    d = task(check=False)
    run("add", d, "b1", "intent", "does it", "run it", "--said", "do it")
    assert st(d)["checks"][0]["id"] == "B1", "ids are upper-cased"
    assert run("set", d, "B1", "pass", "ok", ok=False).returncode != 0, "weak evidence refused"
    assert run("set", d, "B1", "na", "not needed here", ok=False).returncode != 0, "intent cannot be n/a"


def t_false_pass_only_when_passed():
    d = task()
    run("add", d, "B2", "function", "second", "run it")
    run("round", d, "bug", "B2 broke", "--missed", "B2", "--cause", "bug")  # B2 was open, never passed
    assert st(d)["rounds"][0]["false_pass"] is False
    run("round", d, "bug", "B1 broke", "--missed", "B1", "--cause", "verify")  # B1 had passed
    assert st(d)["rounds"][1]["false_pass"] is True
    assert "score 55/100" in run("score", d, ok=False).stdout  # 100 - 15 - 15 - 5 false pass - 2 unverified x 5


def t_missed_check_cleared_by_user_status():
    d = task()
    run("round", d, "bug", "broke", "--missed", "B1", "--cause", "verify")
    run("set", d, "B1", "user", "only Erik can click the real button")
    assert "GATE PASS" in run("score", d).stdout


def t_new_round_needs_its_check():
    d = task()
    run("round", d, "reiteration", "also X", "--cause", "misread")
    assert "R1 has no check yet" in run("score", d, ok=False).stdout
    run("add", d, "B2", "intent", "does X", "run X", "--said", "also X", "--for-round", "R1")
    run("set", d, "B2", "pass", "X works: printed 2 rows")
    assert "GATE PASS" in run("score", d).stdout
    assert run("drop", d, "B2", "no longer wanted here", ok=False).returncode != 0, "a check tied to a send-back stays"


def t_audit_after_pass():
    d = task()
    stub = tempfile.mkdtemp(dir=TMP)
    log = os.path.join(stub, "calls")
    with open(os.path.join(stub, "agent-audit"), "w") as f:
        f.write(f'#!/bin/sh\necho "$@" >> {log}\n')
    os.chmod(os.path.join(stub, "agent-audit"), 0o755)
    env = dict(os.environ, AGENT_AUDIT_AUTO="1", PATH=stub + ":" + os.environ["PATH"])
    r = subprocess.run([sys.executable, os.path.join(COPY, "scripts", "bench.py"), "score", d], capture_output=True, text=True, env=env)
    assert "GATE PASS" in r.stdout and "audit started" in r.stdout, r.stdout[-200:]
    for _ in range(50):
        if os.path.exists(log):
            break
        import time; time.sleep(0.1)
    assert open(log).read().split() == ["--dir", os.path.abspath(d), "--send", "--auto"], open(log).read()


def t_edit_locked_after_pass():
    d = task()
    assert run("edit", d, "B1", "--check", "other", ok=False).returncode != 0


def t_run_command_stored_and_locked():
    d = task()
    run("add", d, "B2", "function", "flag on", "grep it", "--run", "grep -q on f.txt")
    run("edit", d, "B2", "--run", "test -f f.txt")
    assert st(d)["checks"][1]["run"] == "test -f f.txt"
    run("set", d, "B2", "pass", "test -f f.txt exits 0 in the task folder")
    assert run("edit", d, "B2", "--run", "true", ok=False).returncode != 0, "a passed check keeps its command"


# ---- numbers ----

def t_metric_flow_and_lock():
    d = task()
    run("metric", d, "M1", "**Build** time", "--unit", "s", "--better", "lower", "--target", "1", "--how", "echo 2.5", "--baseline", "3")
    assert "M1 at 3" in run("score", d, ok=False).stdout
    run("measure", d, "M1", "--run", "3", "--note", "first fix")
    run("measure", d, "M1", "0.8", "--note", "cached")
    m = st(d)["metrics"][0]
    assert [x["value"] for x in m["measures"]] == [3, 2.5, 0.8] and m["measures"][1]["runs"] == [2.5, 2.5, 2.5]
    assert run("edit", d, "M1", "--target", "2", ok=False).returncode != 0, "target locked after measuring"
    assert "GATE PASS" in run("score", d).stdout


def t_baseline_at_target_is_met_everywhere():
    d = task()
    run("metric", d, "M1", "speed", "--unit", "s", "--better", "lower", "--target", "1", "--how", "x", "--baseline", "0.7")
    assert "GATE PASS" in run("score", d).stdout, "gate and page agree: a baseline already at target is met"
    html = open(run("render", d).stdout.strip(), encoding="utf-8").read()
    assert "1 of 1 benchmarks at target" in html


def t_zero_target_and_negative_values_render():
    d = task()
    run("metric", d, "M1", "errors", "--unit", "errors", "--better", "lower", "--target", "0", "--how", "x", "--baseline", "3")
    run("metric", d, "M2", "drift", "--unit", "s", "--better", "higher", "--target", "0", "--how", "x", "--baseline", "-2")
    run("metric", d, "M3", "steps", "--unit", "", "--better", "higher", "--target", "5", "--how", "x", "--baseline", "0")
    html = open(run("render", d).stdout.strip(), encoding="utf-8").read()
    assert "3 errors over" in html, "no ratio against a zero target"


def t_waive():
    d = task()
    run("metric", d, "M1", "speed", "--unit", "s", "--better", "lower", "--target", "1", "--how", "x", "--baseline", "5")
    run("set", d, "M1", "waived", "the platform limits it to 5 s")
    assert "GATE PASS" in run("score", d).stdout


# ---- page ----

def t_page_images_marks_and_feature_status():
    d = task()
    img = os.path.join(TMP, "shot.png")
    png(img, 40, 30)
    pg = {"name": "Proj", "summary": "Short line.", "problem": "p", "steps": ["one **step**"], "hero": img, "hero_caption": "cap",
          "features": [{"id": "F1", "name": "Thing", "desc": "d", "checks": ["B1"]}, {"id": "F2", "name": "Other", "desc": "d", "status": "planned"}]}
    pj = os.path.join(TMP, "page.json")
    json.dump(pg, open(pj, "w"))
    run("page", d, pj)
    hero = st(d)["page"]["hero"]
    assert hero["path"].startswith("img/") and os.path.exists(os.path.join(d, hero["path"])), "picture copied into the task"
    assert (hero["w"], hero["h"]) == (40, 30), "size read from the file header"
    run("mark", d, "hero", "1,1,10,10", "here")
    assert run("mark", d, "hero", "35,1,10,10", ok=False).returncode != 0, "box outside the picture refused"
    os.remove(img)  # the scratch original is gone; the page must still have it
    png(img, 40, 30)
    run("page", d, pj)
    assert st(d)["page"]["hero"]["marks"], "loading the same page again keeps the marks"
    run("round", d, "bug", "broke", "--missed", "B1", "--cause", "bug")
    html = open(run("render", d).stdout.strip(), encoding="utf-8").read()
    assert "MMH · Proj" in html and "Short line." in html and "data:image/" in html and "picture missing" not in html
    assert "0 of 2 features work" in html, "F1 shows broken because its check failed"
    bad = dict(pg, features=[{"id": "F1", "name": "x", "checks": ["B9"]}])
    json.dump(bad, open(pj, "w"))
    assert run("page", d, pj, ok=False).returncode != 0, "a feature naming an unknown check is refused"


# ---- close, ledger, history ----

def t_close_rules_window_and_ledger():
    d = task()
    import datetime as dt
    t0 = dt.datetime.fromisoformat(st(d)["created"]).astimezone(dt.timezone.utc) - dt.timedelta(minutes=1)  # Erik asks, then the agent runs init
    tr = transcript(os.path.join(TMP, "s.jsonl"), start=t0.strftime("%Y-%m-%dT%H:%M"))
    assert run("close", d, "--transcript", tr, ok=False).returncode != 0, "never reported done: close refuses"
    run("score", d)
    run("close", d, "--transcript", tr)
    e = json.load(open(glob.glob(os.path.join(LEDGER, "*.json"))[0]))
    assert e["prompts"] == 2, f"only this task's prompts, no interrupt, no duplicate, nothing from before it: {e['prompts']}"
    assert e["global"]["S5_proof_pct"] == 50.0, e["global"]
    assert run("close", d, "--transcript", tr, ok=False).returncode != 0, "second close refused"
    assert os.path.basename(glob.glob(os.path.join(LEDGER, "*.json"))[0]).count("-") >= 4, "file name carries host and id"


def t_history_survives_old_entries():
    json.dump({"task": "retro", "closed": "2026-11-04 16:30", "score": None, "prompts": 10, "sendbacks": 3,
               "global": {"S1_first_try": False, "S7_size": "1d", "S7_ok": False}}, open(os.path.join(LEDGER, "old.json"), "w"))
    out = run("history").stdout
    assert "retro" in out and "global benchmarks" in out


def t_session_metrics_rules():
    tr = transcript(os.path.join(TMP, "m.jsonl"))
    sm = metrics(tr, "--from", "2026-01-01T10:00:30")  # no zone used to crash; starts at the prompt just before it
    assert sm["prompts"] == 2 and sm["turns_with_edits"] == 2 and sm["proof_after_edit_pct"] == 50.0, sm
    assert sm["unattended_p90_min"] >= sm["unattended_median_min"], sm
    with open(tr, "a") as f:
        f.write('\n42\n{"type":"user","timestamp":"garbage"}\n{"type":"user","timestamp":null}\n{"type":"assistant","timestamp":"2099-01-01T10:07:00Z","message":"text"}\n')
    assert metrics(tr)["prompts"] == 3, "odd lines are skipped, not a crash"


def t_lock_outside_task_dir():
    d = task()
    assert not [f for f in os.listdir(d) if f.endswith(".lock")], "no lock file next to BENCH.json (synced folders)"


def t_old_format_refused_clearly():
    d = os.path.join(TMP, "v1")
    os.makedirs(d)
    json.dump({"task": "old", "checks": []}, open(os.path.join(d, "BENCH.json"), "w"))
    r = run("score", d, ok=False)
    assert r.returncode == 2 and "format v1" in r.stderr, r.stderr


def t_round2_review_findings():
    d = task()
    assert run("add", d, "M1", "intent", "x", "y", ok=False).returncode != 0, "a check id must be B#"
    assert run("metric", d, "B9", "x", "--better", "lower", "--target", "1", "--how", "x", ok=False).returncode != 0, "a number id must be M#"
    run("metric", d, "M1", "t", "--unit", "s", "--better", "lower", "--target", "1", "--baseline", "5",
        "--how", "/usr/bin/time -f %e python3 -c 'print(\"rows 42\")' >/dev/null")
    assert run("round", d, "bug", "x", "--missed", "M1", "--cause", "bug", ok=False).returncode != 0, "--missed takes a check"
    run("measure", d, "M1", "--run", "1")
    assert st(d)["metrics"][0]["measures"][-1]["value"] < 5, "timed with the program's output sent to /dev/null, the time on stderr counts"
    for how, want in (("echo took 1,234 ms", 1234), ("echo 1.4e-3", 0.0014)):
        run("metric", d, f"M{9 if want > 1 else 8}", "n", "--better", "lower", "--target", "1", "--how", how)
        run("measure", d, f"M{9 if want > 1 else 8}", "--run", "1")
        assert st(d)["metrics"][-1]["measures"][-1]["value"] == want, how
    assert run("measure", d, "M1", "3", "--run", "1", ok=False).returncode != 0, "value and --run together refused"
    assert run("measure", d, "M1", "--run", "0", ok=False).returncode != 0
    assert run("drop", d, "M9", "does not belong here", ok=False).returncode != 0, "a number short of target is waived, not dropped"
    assert run("edit", d, "B1", "--target", "3", ok=False).returncode != 0, "a check has no target"
    run("add", d, "B2", "function", "y", "run y")
    run("round", d, "bug", "y broke", "--missed", "B2", "--cause", "bug")
    assert run("set", d, "B2", "na", "not relevant anymore", ok=False).returncode != 0, "a missed check cannot become n/a"
    assert run("set", d, "B2", "user", "Erik", ok=False).returncode != 0, "user needs the step in a sentence"
    pj = os.path.join(TMP, "p2.json")
    for bad in ({"features": [{"id": "F1", "name": "x", "status": "done"}]}, {"features": [{"name": "x"}]}, {"system": {"nodes": []}}):
        json.dump(bad, open(pj, "w"))
        assert run("page", d, pj, ok=False).returncode == 2, bad
    png(os.path.join(TMP, "rel.png"), 10, 10)
    json.dump({"hero": "rel.png"}, open(pj, "w"))
    run("page", d, pj)  # relative to page.json, not the current folder
    os.remove(os.path.join(d, st(d)["page"]["hero"]["path"]))
    html = open(run("render", d).stdout.strip(), encoding="utf-8").read()
    assert '<div <span' not in html and 'picture missing' in html, "a missing picture keeps the HTML valid"


def t_round3_review_findings():
    home = os.path.join(TMP, "home")
    proj = os.path.join(home, ".claude", "projects", "-work")
    os.makedirs(proj)
    open(os.path.join(proj, "mine.jsonl"), "w").write("")
    open(os.path.join(proj, "other.jsonl"), "w").write("")  # written last: another agent in the same folder
    env = dict(os.environ, HOME=home, CLAUDE_CODE_SESSION_ID="mine")
    d = os.path.join(TMP, "r3")
    r = subprocess.run([sys.executable, os.path.join(COPY, "scripts", "bench.py"), "init", d, "t", "--said", "x", "--size", "30m",
                        "--transcript", "auto"], capture_output=True, text=True, env=env)
    assert r.returncode == 0 and st(d)["transcript"].endswith("mine.jsonl"), (r.stderr, "auto picks this session, not the newest")
    env["CLAUDE_CODE_SESSION_ID"] = "nosuch"
    d2 = os.path.join(TMP, "r3b")
    r = subprocess.run([sys.executable, os.path.join(COPY, "scripts", "bench.py"), "init", d2, "t", "--size", "30m", "--transcript", "auto"],
                       capture_output=True, text=True, env=env)
    assert r.returncode != 0 and not os.path.exists(os.path.join(d2, "BENCH.json")), "a failed init leaves no empty file"
    run("init", d2, "t", "--size", "30m")  # and the folder still works
    d = task()
    for how, want in (("echo 0.52; echo 'DeprecationWarning: removed in Python 3.14' >&2", 0.52),
                      ("echo took 0.8 s; echo 'warning: retry 2 of 3' >&2", 0.8), ("echo 0.00042", 0.00042)):
        mid = f"M{len(st(d)['metrics']) + 1}"
        run("metric", d, mid, "n", "--unit", "s", "--better", "lower", "--target", "1", "--how", how)
        run("measure", d, mid, "--run", "1")
        assert st(d)["metrics"][-1]["measures"][-1]["value"] == want, (how, "stderr chatter never replaces stdout's number")
    assert "0.00042 s" in run("score", d, ok=False).stdout, "small values stay readable"
    pj = os.path.join(TMP, "p3.json")
    for bad in ([], {"features": "x"}, {"hero": 123}, {"system": {"layers": [{"id": "a", "name": "A"}], "nodes": [{"id": "n", "layer": "a"}]}},
                {"system": {"layers": [{"id": "a", "name": "A"}], "nodes": [{"id": "n", "name": "N", "layer": "a"}],
                            "opportunities": [{"id": "O1", "node": "n"}]}}):
        json.dump(bad, open(pj, "w"))
        assert run("page", d, pj, ok=False).returncode == 2, bad
    run("add", d, "B5", "function", "z", "run z")
    run("round", d, "bug", "z broke", "--missed", "B5", "--cause", "bug")
    assert run("edit", d, "B5", "--check", "something easier", ok=False).returncode != 0, "a send-back's check keeps its wording"
    sm = os.path.join(TMP, "s5.jsonl")
    open(sm, "w").write("\n".join(json.dumps(x) for x in [
        {"type": "user", "timestamp": "2026-01-01T10:00:00Z", "message": {"content": "go"}},
        {"type": "assistant", "timestamp": "2026-01-01T10:01:00Z", "message": {"content": [
            {"type": "tool_use", "name": "Bash", "input": {"command": "D=~/proj; sed -i 's/a/b/' $D/app.js"}}]}},
        {"type": "user", "timestamp": "2026-01-01T10:02:00Z", "message": {"content": "again"}},
        {"type": "assistant", "timestamp": "2026-01-01T10:03:00Z", "message": {"content": [
            {"type": "tool_use", "name": "Bash", "input": {"command": "S=/tmp/x; echo 1 > $S/a.json"}}]}}]))
    assert metrics(sm)["turns_with_edits"] == 1, "$D/app.js is a real edit; $S/ set to /tmp is scratch"


def t_round4_review_findings():
    d = task()
    pj = os.path.join(TMP, "p4.json")
    for bad in ({"hero": {"path": "../../../../../../etc/hostname"}}, {"hero": {"path": "/etc/hostname"}},
                {"features": [{"id": "F1", "name": "n", "image": {"path": "/etc/hostname"}}]}, {"hero": {"caption": "x"}},
                {"steps": [1, 2]}, {"system": ["layers", "nodes"]}, {"features": [5]}, {"summary": 5},
                {"features": [{"id": "F1", "name": "n", "checks": "B1"}]}):
        json.dump(bad, open(pj, "w"))
        r = run("page", d, pj, ok=False)
        assert r.returncode == 2 and "Traceback" not in r.stderr, (bad, r.stderr[-200:])
    open(os.path.join(TMP, "keys.env"), "w").write("API_KEY=secret")
    json.dump({"hero": os.path.join(TMP, "keys.env")}, open(pj, "w"))
    assert run("page", d, pj, ok=False).returncode == 2, "a non-picture file is never copied into the page"
    run("metric", d, "M1", "snr", "--unit", "dB", "--better", "higher", "--target", "-2", "--baseline", "-10", "--how", "x")
    run("measure", d, "M1", "-5")
    html = open(run("render", d).stdout.strip(), encoding="utf-8").read()
    assert "vs baseline · better" in html and "× under" not in html, "from -10 to -5 is better, and no ratio between negatives"
    assert run("render", d, "--out", os.path.join(d, "BENCH.json"), ok=False).returncode != 0, "render never overwrites task data"
    for bad in ({"features": [{"id": "F1", "name": "x", "checks": [1]}]}, {"features": [{"id": "F1", "name": 5}]},
                {"system": {"layers": [], "nodes": [], "edges": 5}},
                {"system": {"layers": [{"id": "a", "name": "A"}], "nodes": [{"id": "n", "name": "N", "layer": "a"}], "files": [{"path": 1, "what": 2}]}}):
        json.dump(bad, open(pj, "w"))
        r = run("page", d, pj, ok=False)
        assert r.returncode == 2 and "Traceback" not in r.stderr, (bad, r.stderr[-200:])
    d2 = task(check=False)
    run("close", d2, "--force")
    e = [json.load(open(f)) for f in glob.glob(os.path.join(LEDGER, "*.json")) if json.load(open(f)).get("id") == st(d2)["id"]][0]
    assert e["score"] is None and e["forced"] and not e["global"]["S1_first_try"] and not e["global"]["S7_ok"], e

for name, fn in [(k, v) for k, v in list(globals().items()) if k.startswith("t_")]:
    try:
        fn()
        passed += 1
    except AssertionError as e:
        fails.append(f"{name}: {e}")
shutil.rmtree(TMP)
print(f"{passed} passed" + ("" if not fails else f", {len(fails)} failed:\n  " + "\n  ".join(fails)))
sys.exit(1 if fails else 0)
