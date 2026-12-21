"""agent-reaper (A9) with fake tmux/ps: who gets closed, who never does, and
what a close runs and logs. Nothing real is touched.

    python3 tests/test_agent_reaper.py
"""
import importlib.machinery
import importlib.util
import json
import os
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
_loader = importlib.machinery.SourceFileLoader("agent_reaper", str(REPO / "scripts/agent-reaper"))
_spec = importlib.util.spec_from_loader(_loader.name, _loader)
R = importlib.util.module_from_spec(_spec)
_loader.exec_module(R)

NOW = 10_000.0
CLAUDE = ["/home/u/.local/bin/claude", "--resume", "x"]
CODEX = ["node", "/home/u/.npm-global/lib/node_modules/@openai/codex/bin/codex.js"]


def P(ppid, comm, argv):
    return {"ppid": ppid, "comm": comm, "argv": argv}


def snap(sessions, procs):
    return {"sessions": sessions, "procs": procs}


def S(attached, *panes):
    return {"attached": attached, "panes": [{"pane": p, "pid": pid, "title": t} for p, pid, t in panes]}


def test_agent_kind_by_program_only():
    k = R.agent_kind
    assert k("claude", ["claude"]) == "claude"
    assert k("node", ["node", "/x/@anthropic-ai/claude-code/cli.js"]) == "claude"
    assert k("MainThread", CLAUDE) == "claude"
    assert k("node", CODEX) == "codex"
    assert k("codex", ["/home/u/.codex/packages/app-server-daemon/bin/codex", "app-server"]) == "codex"
    assert k("sh", ["/bin/sh", "-c", "cd '/mnt/c/Users/x/claude code' && /bin/sh"]) is None
    assert k("python3", ["python3", "codex_helper.py"]) is None
    assert k("bash", ["-bash"]) is None
    assert k("x", []) is None


def procs_for_world():
    return {
        100: P(1, "bash", ["-bash"]), 101: P(100, "claude", CLAUDE), 102: P(101, "claude", CLAUDE),  # nested child
        200: P(1, "bash", ["-bash"]), 201: P(200, "node", CODEX),
        300: P(1, "bash", ["-bash"]), 301: P(300, "python3", ["python3", "server.py"]),
        400: P(1, "bash", ["-bash"]), 401: P(400, "claude", CLAUDE),
        500: P(1, "bash", ["-bash"]), 501: P(500, "claude", CLAUDE),
        600: P(1, "bash", ["-bash"]), 601: P(600, "claude", CLAUDE),
        700: P(1, "bash", ["-bash"]), 701: P(700, "claude", CLAUDE),
        900: P(1, "codex", ["/x/codex", "app-server"]), 901: P(900, "codex", ["/x/codex", "worker"]),  # outside + its child
        950: P(1, "sh", ["/bin/sh", "-c", "cd '/mnt/c/claude code'"]),
    }


def world():
    return snap({
        "old-claude": S(0, ("%1", 100, "old work")),
        "old-codex": S(0, ("%2", 200, "codex job")),
        "bb-server": S(0, ("%3", 300, "server")),
        "attached": S(1, ("%4", 400, "in vs code")),
        "remote-bridge": S(0, ("%5", 500, "svc")),
        "kept": S(0, ("%6", 600, "keep me")),
        "me": S(0, ("%7", 700, "reaper's own")),
    }, procs_for_world())


def rows_by_name(rows):
    return {r["session"]: r for r in rows}


def test_decide_first_sighting_waits_then_closes():
    rows, state, _ = R.decide(world(), {}, NOW, {"kept"}, "me")
    r = rows_by_name(rows)
    assert r["old-claude"]["action"] == "wait" and r["old-codex"]["action"] == "wait"
    assert state == {"old-claude": NOW, "old-codex": NOW}
    rows, state2, _ = R.decide(world(), state, NOW + 599, {"kept"}, "me")
    assert rows_by_name(rows)["old-claude"]["action"] == "wait"
    rows, state3, _ = R.decide(world(), state2, NOW + 600, {"kept"}, "me")
    r = rows_by_name(rows)
    assert r["old-claude"]["action"] == "close" and r["old-codex"]["action"] == "close"
    assert state3["old-claude"] == NOW   # the first sighting is kept, not refreshed


def test_decide_never_closes_protected_sessions():
    rows, state, _ = R.decide(world(), {"attached": 0.0, "kept": 0.0, "me": 0.0, "bb-server": 0.0}, NOW + 10_000, {"kept"}, "me")
    r = rows_by_name(rows)
    assert r["bb-server"]["action"] == "skip" and "service" in r["bb-server"]["reason"]
    assert r["remote-bridge"]["action"] == "skip" and "service" in r["remote-bridge"]["reason"]
    assert r["attached"]["action"] == "skip" and "attached" in r["attached"]["reason"]
    assert r["kept"]["action"] == "skip" and "keep" in r["kept"]["reason"]
    assert r["me"]["action"] == "skip" and "runs in" in r["me"]["reason"]
    assert set(state) == {"old-claude", "old-codex"}   # protected ones are not tracked


def test_decide_no_agent_session_is_skipped():
    w = world()
    w["sessions"]["shell-only"] = S(0, ("%8", 301, "python"))
    rows, _, _ = R.decide(w, {"shell-only": 0.0}, NOW, set(), None)
    assert rows_by_name(rows)["shell-only"]["action"] == "skip"


def test_decide_reattached_clears_the_clock():
    rows, state, _ = R.decide(world(), {}, NOW, set(), None)
    w = world()
    w["sessions"]["old-claude"]["attached"] = 1
    _, state, _ = R.decide(w, state, NOW + 300, set(), None)
    assert "old-claude" not in state
    w["sessions"]["old-claude"]["attached"] = 0
    rows, state, _ = R.decide(w, state, NOW + 900, set(), None)
    assert rows_by_name(rows)["old-claude"]["action"] == "wait"   # grace starts again


def test_decide_nested_agent_counted_once_and_outside_reported():
    rows, _, outside = R.decide(world(), {}, NOW, set(), None)
    assert [a["agent_pid"] for a in rows_by_name(rows)["old-claude"]["agents"]] == [101]
    assert [(o["pid"], o["kind"]) for o in outside] == [(900, "codex")]   # not its child 901, not the sh 950


def test_close_quits_every_agent_pane_and_logs():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        calls = d / "calls.txt"
        for name in ("tmux", "agent-close"):
            f = d / name
            f.write_text(f'#!/bin/sh\necho "{name} $@" >> {calls}\nexit 0\n')
            f.chmod(0o755)
        old_path, old_close, old_tid, old_sleep = os.environ["PATH"], R.AGENT_CLOSE, R.transcript_id, R.time.sleep
        os.environ["PATH"] = f"{d}:{old_path}"
        R.AGENT_CLOSE = d / "agent-close"
        R.transcript_id = lambda pid, kind: {11: "sess-a", 12: "rollout-b"}.get(pid, "")
        R.time.sleep = lambda s: None
        try:
            row = {"session": "two-agents", "action": "close", "agents": [
                {"pane": "%1", "title": "main", "agent_pid": 11, "kind": "claude"},
                {"pane": "%2", "title": "helper", "agent_pid": 12, "kind": "codex"}]}
            log = d / "closed.log"
            assert R.close(row, log=log)
        finally:
            os.environ["PATH"], R.AGENT_CLOSE, R.transcript_id, R.time.sleep = old_path, old_close, old_tid, old_sleep
        got = calls.read_text().splitlines()
        assert got == ["tmux send-keys -t %2 Escape", "tmux send-keys -t %2 C-c", "tmux send-keys -t %2 C-c",
                       "agent-close %1"], got
        lines = log.read_text().splitlines()
        assert len(lines) == 2
        assert "session=two-agents\ttitle=main\tagent=claude\ttranscript=sess-a\tagent_close_rc=0" in lines[0]
        assert "title=helper\tagent=codex\ttranscript=rollout-b" in lines[1]


def test_transcript_id_claude_and_codex():
    with tempfile.TemporaryDirectory() as d:
        home = Path(d)
        (home / ".claude/sessions").mkdir(parents=True)
        (home / ".claude/sessions/4242.json").write_text(json.dumps({"sessionId": "abc-123"}))
        old = R.HOME
        R.HOME = home
        try:
            assert R.transcript_id(4242, "claude") == "abc-123"
            assert R.transcript_id(4243, "claude") == ""
        finally:
            R.HOME = old
    # codex: this process holds no rollout file, so the id is empty, not an error
    assert R.transcript_id(os.getpid(), "codex") == ""


def test_rollout_near_matches_codex_start():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        start = R.time.mktime(R.time.strptime("2026-10-25T19-40-18", "%Y-%m-%dT%H-%M-%S"))
        day = root / "2026/10/25"
        day.mkdir(parents=True)
        for name in ("rollout-2026-10-25T15-06-07-01a17519-8011-78e2-af59-fdd6d02019a4.jsonl",   # hours before
                     "rollout-2026-10-25T19-42-20-01a17616-6026-7fb3-ad9b-77226abffbd3.jsonl",   # 2 min after: this one
                     "rollout-2026-10-25T19-50-00-01a17616-0000-0000-0000-000000000000.jsonl"):  # 10 min after
            (day / name).write_text("")
        assert R.rollout_near(start, root) == "01a17616-6026-7fb3-ad9b-77226abffbd3"
        assert R.rollout_near(start + 3600, root) == ""



# 2026-11-01: a hidden work group's agent tabs are closed on purpose; the reaper killed such
# sessions after 10 minutes unattached.
def test_hidden_work_group_sessions_are_kept():
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "agent-workgroups.json"
        f.write_text(json.dumps({"current": "group-02", "groups": {}, "hiddenSessions": ["hid-a"]}))
        os.environ["AGENT_WORKGROUPS_FILE"] = str(f)
        try:
            keep = R.load_keep()
        finally:
            del os.environ["AGENT_WORKGROUPS_FILE"]
        assert "hid-a" in keep
        f.write_text("{not json")
        os.environ["AGENT_WORKGROUPS_FILE"] = str(f)
        try:
            assert "hid-a" not in R.load_keep()
        finally:
            del os.environ["AGENT_WORKGROUPS_FILE"]

# 2026-11-02: VS Code closed means nothing closes; a closed window's tabs live on for 24 h, so
# the window can open them again. Read from agent-tabs' state files, no Windows call.
def test_windows_from_state_files():
    with tempfile.TemporaryDirectory() as d:
        D = Path(d)
        def layout(pid, **o):
            (D / f"layout-{pid}.json").write_text(json.dumps({"key": "empty", "ts": NOW * 1000,
                "groups": [{"viewColumn": 1, "tabs": [f"t{pid}"]}], **o}))
        def beat(pid, at):
            f = D / f"tabs-{pid}.json"
            f.write_text("{}")
            os.utime(f, (at, at))
        layout(1); beat(1, NOW)                              # open window
        layout(2, closed=NOW * 1000)                         # closed
        layout(3); beat(3, NOW - 600)                        # died: no heartbeat
        layout(4, closed=(NOW - 90_000) * 1000)              # closed a day ago: its sessions still count
        layout(8, ts=(NOW - 45 * 3600) * 1000)               # 2026-11-19: died, heartbeat file pruned, layout 45 h old
        layout(9, closed=(NOW - 8 * 86400) * 1000)           # closed over a week ago
        layout(7, ts=(NOW - 3 * 86400) * 1000); beat(7, NOW - 3600)   # died an hour ago, layout unchanged for days
        (D / "layout-5.json").write_text(json.dumps({"ts": NOW * 1000, "groups": [{"tabs": ["t5"]}]}))   # old format
        (D / "layout-6.json").write_text("{half")
        os.environ["AGENT_TABS_STATE"] = d
        try:
            assert R.windows(NOW + 60) == (True, {"t2", "t3", "t4", "t7", "t8"})
            assert R.windows(NOW + 600) == (False, {"t1", "t2", "t3", "t4", "t7", "t8"})
        finally:
            del os.environ["AGENT_TABS_STATE"]


def test_nothing_closes_while_vscode_is_closed():
    calls = []
    real = (R.windows, R.save_state, R.tmux, R.close)
    R.windows, R.save_state = (lambda: (False, set())), calls.append
    R.tmux = lambda *a: "old-claude: 1 windows\n"
    R.close = lambda row: calls.append(("close", row))
    import sys
    argv, sys.argv = sys.argv, ["agent-reaper"]
    try:
        assert R.main() == 0
    finally:
        R.windows, R.save_state, R.tmux, R.close = real
        sys.argv = argv
    assert calls == [{}]   # the clock is reset, nothing closed


# 2026-11-03: run.log grew about 0.5 MB a day with no cap.
def test_run_log_is_trimmed():
    with tempfile.TemporaryDirectory() as d:
        log = Path(d) / "run.log"
        log.write_text("".join(f"line {i}\n" for i in range(5000)))
        R.trim(log, max_bytes=100, keep=10)
        assert log.read_text().splitlines() == [f"line {i}" for i in range(4990, 5000)]
        R.trim(log, max_bytes=10_000, keep=1)
        assert len(log.read_text().splitlines()) == 10   # under the cap: untouched


# 2026-11-03: agent-peers kept 82 files back to 2026-09-26; after a reboot pane %9 read a file
# from 2026-10-15 written for another session and named the wrong spawner.
def test_stale_peer_files():
    with tempfile.TemporaryDirectory() as d:
        real, R.PEER_DIR = R.PEER_DIR, Path(d)
        try:
            (Path(d) / "%1.json").write_text(json.dumps({"server": "77"}))
            (Path(d) / "%2.json").write_text(json.dumps({"server": "12"}))
            (Path(d) / "%3.json").write_text(json.dumps({"self_pane": "%3"}))
            names = ["%1.json", "%1.kickoff.log", "%2.json", "%3.json", "%4.json", "%4.kickoff.log", "notes.txt"]
            assert sorted(R.stale_peer_files(names, {"%1", "%2", "%3"}, "77")) == \
                ["%2.json", "%3.json", "%4.json", "%4.kickoff.log"]
        finally:
            R.PEER_DIR = real


def test_decide_skips_a_session_tagged_reaper_keep():
    w = world()
    w["sessions"]["old-claude"]["tag"] = "2026-11-12/a@07:00"
    rows, state, _ = R.decide(w, {"old-claude": 0.0, "old-codex": 0.0}, NOW + 10_000, set(), "me")
    r = rows_by_name(rows)
    assert r["old-claude"]["action"] == "skip" and "@reaper-keep" in r["old-claude"]["reason"]
    assert r["old-codex"]["action"] == "close"                 # an untagged one is still closed
    assert "old-claude" not in state


def test_snapshot_reads_the_reaper_keep_option():
    real = R.tmux
    try:
        R.tmux = lambda *a: "s1\t0\tday/a@07:00\ns2\t1\t\n" if a[0] == "list-sessions" else ""
        R.read_procs, real_procs = (lambda: {}), R.read_procs
        snap_ = R.snapshot()
    finally:
        R.tmux, R.read_procs = real, real_procs
    assert snap_["sessions"]["s1"]["tag"] == "day/a@07:00" and snap_["sessions"]["s2"]["tag"] == ""

if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
