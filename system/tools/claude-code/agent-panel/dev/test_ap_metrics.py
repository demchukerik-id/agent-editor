#!/usr/bin/env python3
"""Self-test of dev/ap-metrics on made-up events and one small transcript (tests/metrics/). Touches no real file:
every case runs in a temp folder through AP_DEV_ROOT, AP_DEV_EVENTS, AP_DEV_PROJECTS and SPEED_LOG.

  python3 dev/test_ap_metrics.py        last line "N passed" and exit 0, or the failed cases and exit 1
"""
import json, os, shutil, subprocess, sys, tempfile
sys.dont_write_bytecode = True
from importlib.machinery import SourceFileLoader

HERE = os.path.dirname(os.path.realpath(__file__))
TOOL = os.path.join(HERE, "ap-metrics")
SAMPLES = os.path.join(os.path.dirname(HERE), "tests", "metrics")
T0 = 1797199200.0            # 2026-12-13 15:00 -07:00, the sample round start
SID = "sess-aaaa-0001"
GOOD = [json.loads(l) for l in open(os.path.join(SAMPLES, "events-good.jsonl"))]
WRITER = """#!/usr/bin/env bash
# fake ap-dev: writes one event like the real writer (AP_DEV_EVENTS, AP_DEV_TEST); FAKE_DUR overrides the time it reports
sleep 0.3
python3 - <<PY
import json, os, time
json.dump({"v": 1, "ts": time.time(), "src": "ap-dev", "cmd": "$1", "dur_s": float(os.environ.get("FAKE_DUR", 0.3)), "result": "pass",
           "test": os.environ.get("AP_DEV_TEST") == "1", "session": "", "pane": "", "ext_sha": "x", "d": {"fixtures": 1}},
          open(os.environ["AP_DEV_EVENTS"], "a")); open(os.environ["AP_DEV_EVENTS"], "a").write("\\n")
PY
"""
failed, passed = [], 0


class Box:
    """One temp copy of everything ap-metrics reads."""

    def __init__(self, events=GOOD, apdev=WRITER, hub="def dev_event(): pass\n", baseline=None, raw_events=None):
        self.dir = tempfile.mkdtemp(prefix="ap-metrics-test-")
        for d in ("root/dev", "root/hub", "projects/p"):
            os.makedirs(os.path.join(self.dir, d))
        self.events = os.path.join(self.dir, "dev-events.jsonl")
        self.write(events, raw_events)
        open(self.p("root/dev/ap-dev"), "w").write(apdev)
        os.chmod(self.p("root/dev/ap-dev"), 0o755)
        os.utime(self.p("root/dev/ap-dev"), (T0 - 1000, T0 - 1000))      # the writer exists since before the round
        open(self.p("root/hub/hub.py"), "w").write(hub)
        base = json.load(open(os.path.join(SAMPLES, "baseline.json")))
        if baseline:
            baseline(base)
        if baseline is not False:
            json.dump(base, open(self.p("root/dev/baseline.json"), "w"))
        shutil.copy(os.path.join(SAMPLES, "transcript-small.jsonl"), self.p(f"projects/p/{SID}.jsonl"))
        open(self.p("speed.jsonl"), "w").close()

    def p(self, rel):
        return os.path.join(self.dir, rel)

    def write(self, events, raw=None):
        with open(self.events, "w") as f:
            f.write(raw if raw is not None else "".join(json.dumps(e) + "\n" for e in events))

    def run(self, *args, session=SID, hub_start=T0 + 7, **env):
        e = dict(os.environ, AP_DEV_ROOT=self.p("root"), AP_DEV_EVENTS=self.events, AP_DEV_PROJECTS=self.p("projects"),
                 SPEED_LOG=self.p("speed.jsonl"), AP_DEV_NOW=str(T0 + 7200), AP_DEV_HUB_START=str(hub_start),
                 CLAUDE_CODE_SESSION_ID=session, **env)
        r = subprocess.run([sys.executable, TOOL, *args], env=e, capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def close(self):
        shutil.rmtree(self.dir, ignore_errors=True)


def case(name, fn):
    global passed
    box = []
    try:
        fn(box)
        passed += 1
    except AssertionError as e:
        failed.append(f"{name}: {e}")
    finally:
        for b in box:
            b.close()


def new(box, **kw):
    box.append(Box(**kw))
    return box[-1]


def expect(result, code, *texts, absent=()):
    rc, out = result
    assert rc == code, f"exit {rc}, expected {code}\n{out}"
    for t in texts:
        assert t in out, f"missing {t!r}\n{out}"
    for t in absent:
        assert t not in out, f"unexpected {t!r}\n{out}"
    return out


def ev(dt, cmd="install", dur=14.0, result="pass", src="ap-dev", test=False, session=SID, sha="aaaa1111", **d):
    if cmd == "install" and not d:
        d = dict(changed=2, hub="unchanged,", reload="done", connect="ok")
    return {"v": 1, "ts": T0 + dt, "src": src, "cmd": cmd, "dur_s": dur, "result": result, "test": test,
            "session": session if src == "ap-dev" else "", "pane": "", "ext_sha": sha, "d": d}


def line(out, start):
    return next((l for l in out.splitlines() if l.startswith(start)), "")


def good(box):
    out = expect(new(box).run("--no-canary"), 0, "17 s (n=6", "2 no-op left out", "1 test runs left out", "7 s (n=5",
                 "transcripts 1 sessions")
    assert out.strip().splitlines()[-1] == "OK", out
    assert "0 (1 sessions)" in line(out, "M1 manual installs"), out      # the cp before the round start is not counted
    assert line(out, "M2 one-off scripts").split()[3] == "1", out
    assert "100 %" in line(out, "M5 proof after edits"), out
    assert "other agents 2.0 min in 1 asks" in line(out, "M3 waiting on a person"), out


def empty(box):
    out = expect(new(box, events=[]).run("--no-canary", session="", hub_start="none"), 0, "no data yet", "ap-dev no events yet",
                 "hub not running")
    rows = [l for l in out.splitlines() if l[:2] in ("M1", "M2", "M3", "M4")]
    assert len(rows) == 9 and all("no data yet" in l and l.rstrip().endswith("NO DATA") for l in rows), out


def bad_line_middle(box):
    raw = json.dumps(GOOD[0]) + "\n{not json\n" + "".join(json.dumps(e) + "\n" for e in GOOD[1:])
    expect(new(box, raw_events=raw).run("--no-canary"), 0, "WARN 1 unreadable lines, not counted", "dev-events.jsonl:2", "17 s (n=6")


def bad_line_last(box):
    raw = "".join(json.dumps(e) + "\n" for e in GOOD) + "{torn li"
    expect(new(box, raw_events=raw).run("--no-canary"), 2, "BROKEN: the newest line of the events file is unreadable")
    expect(box[0].run("quick"), 2, "BROKEN: the newest line")


def unknown_schema(box):
    expect(new(box, events=GOOD + [dict(ev(2000), v=2)]).run("--no-canary"), 2, "schema this tool does not understand", "schema v2")


def invalid_event(box):
    e = ev(2000)
    del e["result"]
    expect(new(box, events=GOOD + [ev(1950, dur=-5.0), ev(1960, dur=9000.0), ev(1990)]).run("--no-canary"), 0,
           "2 invalid lines, not counted", "16 s (n=7")
    expect(new(box, events=GOOD + [e]).run("--no-canary"), 2, "BROKEN: the newest ap-dev event is invalid")


def noop_and_test_left_out(box):
    more = [ev(2000 + i, dur=1.0, changed=0, hub="unchanged,", reload="skipped", connect="ok") for i in range(10)]
    more += [ev(2100 + i, dur=900.0, test=True) for i in range(10)]
    expect(new(box, events=GOOD + more).run("--no-canary"), 0, "17 s (n=6", "12 no-op left out", "11 test runs left out")


def error_not_in_median(box):
    out = expect(new(box, events=GOOD + [ev(2000, dur=0.1, result="error")]).run("--no-canary"), 1, "17 s (n=6", "1 errored (in M4)",
                 "1 of 15 runs: install")
    assert out.strip().splitlines()[-1].startswith("WORSE M4 tool errors 6.7 %"), out


def hub_without_start(box):
    expect(new(box).run("--no-canary", hub_start=T0 + 5000), 2, "logged no start event for that start", "hub NOT WRITING")
    expect(box[0].run("quick", hub_start=T0 + 5000), 2, "BROKEN: the hub runs since")


def events_missing(box):
    other = [dict(e, session="sess-bbbb-0002") if e["src"] == "ap-dev" else e for e in GOOD]
    expect(new(box, events=other).run("--no-canary"), 2, "ap-dev events missing: session sess-aaa ran ap-dev 2 times", "0 events")
    hub_only = [e for e in GOOD if e["src"] == "hub"]      # no ap-dev event at all: the writer's file date is the start
    expect(new(box, events=hub_only).run("--no-canary"), 2, "ap-dev events missing")


def regression(box):
    slow = [ev(100 + i * 10, dur=40.0 + i) for i in range(6)]
    b = new(box, events=slow)
    out = expect(b.run("--no-canary", hub_start="none"), 1, "WORSE")
    assert out.strip().splitlines()[-1].startswith("WORSE M1 install round 42.5 s (target <= 30 s)"), out
    rc, q = b.run("quick", hub_start="none")
    assert rc == 1 and len(q.strip().splitlines()) == 1 and q.startswith("WORSE M1 install round"), q
    rc, q = new(box).run("quick")
    assert rc == 0 and q == "", f"quick must print nothing when ok: {rc} {q!r}"


def miss_is_not_worse(box):      # above the target but better than the baseline: MISS, exit 1
    def base(b):
        b["metrics"]["install_s"]["baseline"] = 78
    slow = [ev(100 + i * 10, dur=40.0) for i in range(6)]
    out = expect(new(box, events=slow, baseline=base).run("--no-canary", hub_start="none"), 1)
    assert line(out, "M1 install round").rstrip().endswith("MISS") and out.strip().splitlines()[-1].startswith("MISS M1"), out


def too_few(box):
    out = expect(new(box, events=[ev(100, dur=99.0), ev(200, dur=99.0), ev(300, dur=99.0)]).run("--no-canary", session="", hub_start="none"), 0)
    assert line(out, "M1 install round").rstrip().endswith("TOO FEW (n=3)"), out


def rules_mismatch(box):
    def base(b):
        b["rules_v"] = 0
    expect(new(box, baseline=base).run("--no-canary"), 2, "computed with rules v0", "recompute the baseline")


def baseline_missing_or_short(box):
    expect(new(box, baseline=False).run("--no-canary"), 2, "baseline.json is missing")
    expect(box[0].run("quick"), 2, "baseline.json is missing")

    def base(b):
        del b["metrics"]["panel_s"]
    expect(new(box, baseline=base).run("--no-canary"), 2, "baseline.json lacks 'panel_s'")


def rotated(box):
    b = new(box, events=GOOD[10:])
    open(b.events[:-6] + ".1.jsonl", "w").write("".join(json.dumps(e) + "\n" for e in GOOD[:10]))
    expect(b.run("--no-canary"), 0, "17 s (n=6", "7 s (n=5")


def no_data_since(box):
    old = ev(-86400, cmd="task", dur=5.0, src="hub", test=True, agent="ap1", secs=5.0, actions=1)      # a test task a day before
    old["d"]["test"] = True
    quiet = [old] + [e for e in GOOD if not (e["src"] == "hub" and e["cmd"] != "start")]
    out = expect(new(box, events=quiet).run("--no-canary"), 0)
    assert "no data since 2026-12-12 15:00" in line(out, "M3 waiting on a person"), out
    out = expect(new(box, events=quiet[1:]).run("--no-canary"), 0)      # never seen: "yet", and no date of another kind of event
    assert "no data yet" in line(out, "M3 waiting on a person"), out


def flaky(box):
    twin = ev(2000, cmd="panel-shot", dur=6.0, result="fail", fixtures=4, passed=3, failed=["ask"])      # same ext_sha as the passes
    out = expect(new(box, events=GOOD + [twin]).run("--no-canary", "--raw", "M4"), 1, "WORSE M4 flaky checks 1")
    assert "1 (ask)" in line(out, "M4 flaky checks"), out


def blocked(box):
    more = [ev(2000, cmd="open", dur=1.0, result="error", src="hub", test=True, ok=False, error="no browser"),
            ev(2001, cmd="test-browser", dur=30.0, result="error", action="start")]
    more[0]["d"]["test"] = True
    expect(new(box, events=GOOD + more).run("--no-canary"), 1, "MISS M4 blocked live tests 2 (target <= 0)")


def ask_wait(box):
    more = [ev(2000, cmd="ask", dur=60.0, result="fail", src="hub", test=True, agent="ap1", auto=False, waited_s=60.0, answer="timeout")]
    more[0]["d"]["test"] = True
    expect(new(box, events=GOOD + more).run("--no-canary"), 1, "MISS M3 waiting on a person 1 min")


def raw_refs(box):
    out = expect(new(box).run("--no-canary", "--raw", "M1"), 0, "raw M1 install round = 17, from:", "raw M1 manual installs")
    assert sum("dev-events.jsonl:" in l for l in out.splitlines() if l.startswith("  ")) == 6, out
    expect(box[0].run("--no-canary", "--raw", "M3"), 0, f"{SID}.jsonl:17  60 s")
    expect(box[0].run("--no-canary", "--raw", "M9"), 0, "raw: no metric 'M9'")


def as_json(box):
    rc, out = new(box).run("--no-canary", "--json")
    j = json.loads(out)
    assert rc == 0 and j["status"] == 0 and j["metrics"]["install_s"]["value"] == 17 and j["metrics"]["install_s"]["state"] == "OK", out


def validate(box):
    b = new(box)
    expect(b.run("validate", b.events), 0, "21 valid schema v1 events, 0 lines not valid")
    b.write(None, raw=json.dumps(GOOD[0]) + "\nnope\n" + json.dumps(dict(GOOD[1], src="cron")) + "\n")
    expect(b.run("validate", b.events), 2, "unreadable: ", "invalid: ", "1 valid schema v1 events, 2 lines not valid")
    b.write([])
    expect(b.run("validate", b.events), 2, "0 valid")
    expect(b.run("validate", b.p("nope.jsonl")), 2, "no such events file")


def canary(box):
    b = new(box, events=[])
    expect(b.run("check"), 0, "canary ok (0.3 s in the event")
    assert json.loads(open(b.events).read().splitlines()[-1])["test"] is True
    expect(b.run("check", FAKE_DUR="30"), 2, "canary FAILED: the event says 30.0 s", "event times are off")
    quiet = new(box, events=[], apdev="#!/usr/bin/env bash\n# AP_DEV_EVENTS is named but nothing is written\necho 'tools PASS 8/8'\n")
    expect(quiet.run("check"), 2, "no valid test event arrived", "tools PASS 8/8")
    expect(new(box, apdev="#!/usr/bin/env bash\necho old\n").run("check"), 2, "writer not installed in dev/ap-dev")
    expect(box[-1].run("--no-canary"), 2, "BROKEN: writer not installed in dev/ap-dev", "ap-dev NO WRITER")
    expect(new(box, hub="print('old hub')\n").run("--no-canary"), 2, "writer not installed in hub/hub.py")
    out = expect(new(box).run(), 0, "canary ok")      # stats runs the canary; its test event changes no number
    assert "17 s (n=6" in out, out


def verify(box):
    expect(new(box).run("verify", "20"), 0, f"{SID}.jsonl:9  tool call 15.0 s  ok", "(compound command)", "0 mismatches",
           "no matching tool call")
    wrong = [dict(e, dur_s=60.0) if e["ts"] == T0 + 114.5 else e for e in GOOD]
    expect(new(box, events=wrong).run("verify", "20"), 1, "tool call 15.0 s  MISMATCH", "1 mismatches")
    expect(new(box, events=[]).run("verify"), 2, "no ap-dev events")


def session(box):
    b = new(box)
    t = b.p(f"projects/p/{SID}.jsonl")
    j = json.loads(b.run("session", t, "--json")[1])
    assert (j["tool_calls"], j["manual_installs"], j["oneoff_scripts"], j["longest_wait_min"], j["wait_calls"]) == (10, 1, 1, 1.0, 1), j
    j = json.loads(b.run("session", t, "--json", "--from", "2026-12-13T15:00:00-07:00")[1])
    assert (j["tool_calls"], j["manual_installs"], j["s5_pct"]) == (8, 0, 100.0), j
    d = json.loads(b.run("session", t, "--to", "2026-12-13T15:00:00-07:00", "--baseline")[1])
    assert d["rules_v"] == 1 and d["metrics"]["manual_installs"]["baseline"] == 1 and len(d["metrics"]) == 11, d
    assert d["round_start"] == "2026-12-13T15:00:00" or d["round_start"].startswith("2026-12-1"), d
    expect(b.run("session", b.p("nope.jsonl")), 2, "no such transcript")


def rules(box):
    m = SourceFileLoader("ap_metrics", TOOL).load_module()
    runs = lambda c: m.RULES["apdev"].findall(c)
    assert runs("ap-dev install") == ["install"] and runs("cd /tmp && ap-dev panel-shot all") == ["panel-shot"]
    assert runs("AP_DEV_TEST=1 ap-dev panel-shot tools") == ["panel-shot"] and runs("for i in 1 2; do ap-dev clean; done") == ["clean"]
    assert runs('tmux-bridge message %2 "run ap-dev install"') == [] and runs("grep -n 'ap-dev install' x") == []
    assert runs("ap-dev stats") == [] and runs("time ap-dev install 2>&1 | tail -6") == ["install"]
    assert m.RULES["wait"].search('browser-agent say /ap1 "x"') and not m.RULES["wait"].search("browser-agent list")
    assert m.RULES["open_test"].search("agent-panel open-panel --url https://example.com --test")
    assert not m.RULES["open_test"].search("agent-panel open-panel --url https://example.com")
    s = m.is_scratch
    assert s("/tmp/a/x.mjs") and s("/mnt/c/Users/u/AppData/Local/Temp/x.html") and not s("/home/u/project/tests/x.mjs")
    assert s("$T/x.mjs", "T=/mnt/c/Users/u/AppData/Local/Temp; cat > $T/x.mjs <<'E'") and s("$T/x.mjs", "cat > $T/x.mjs <<'E'")
    assert not s("$AP/x.mjs", "AP=/home/u/agent-panel; cat > $AP/x.mjs <<'E'")
    assert s("run.mjs", "cd /tmp/w && cat > run.mjs <<'E'") and not s("run.mjs", "cat > run.mjs <<'E'")
    assert not s("run.mjs", "cd /home/u/project && cat > run.mjs <<'E'")
    assert m.event_problem(dict(GOOD[2], test=1)) and m.event_problem(dict(GOOD[2], ts=True)) and not m.event_problem(GOOD[2])


def other_session(box):      # a caller that did no agent-panel work adds nothing; one that did counts without events
    b = new(box, events=[e for e in GOOD if e["src"] == "hub"])
    idle = [{"type": "assistant", "timestamp": "2026-12-13T22:05:00.000Z", "message": {"content": [{"type": "tool_use", "id": "a", "name": "Bash", "input": {"command": "ls"}}]}},
            {"type": "user", "timestamp": "2026-12-13T22:05:01.000Z", "message": {"content": [{"type": "tool_result", "tool_use_id": "a", "content": ""}]}}]
    open(b.p("projects/p/sess-cccc-0003.jsonl"), "w").write("".join(json.dumps(l) + "\n" for l in idle))
    expect(b.run("--no-canary", session="sess-cccc-0003"), 0, "transcripts 0 sessions")


def file_gone(box):
    b = new(box)
    os.remove(b.events)
    expect(b.run("quick"), 2, "BROKEN: no events file at", "the file was moved or deleted")
    expect(b.run("--no-canary", hub_start="none"), 2, "ap-dev events missing: session sess-aaa", absent=("17 s",))


def cli(box):
    expect(new(box).run("--help"), 0, "ap-metrics [stats]")
    expect(box[0].run("statz"), 2, "unknown command statz")


CASES = [good, empty, bad_line_middle, bad_line_last, unknown_schema, invalid_event, noop_and_test_left_out, error_not_in_median,
         hub_without_start, events_missing, regression, miss_is_not_worse, too_few, rules_mismatch, baseline_missing_or_short,
         rotated, no_data_since, other_session, file_gone, flaky, blocked, ask_wait, raw_refs, as_json, validate, canary, verify, session, rules, cli]

if __name__ == "__main__":
    only = sys.argv[1:]
    for c in CASES:
        if not only or c.__name__ in only:
            case(c.__name__, c)
    for f in failed:
        print("FAIL " + f + "\n")
    print(f"{passed} passed" + (f", {len(failed)} failed" if failed else ""))
    sys.exit(1 if failed else 0)
