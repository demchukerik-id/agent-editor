"""agent-freeze against a private tmux server and fake agents (a copy of python3 named claude,
so its process name is claude). Erik's real sessions are not touched.

    python3 tests/test_agent_freeze.py
"""
import json
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
CLI = str(REPO / "scripts/agent-freeze")
tmp = Path(tempfile.mkdtemp(prefix="agent-freeze-"))
SOCK = str(tmp / "tmux.sock")
WG = tmp / "agent-workgroups.json"
CLAUDE = tmp / "claude"
shutil.copy("/usr/bin/python3", CLAUDE)
ENV = dict(os.environ, TMUX=f"{SOCK},0,0", HOME=str(tmp), AGENT_WORKGROUPS_FILE=str(WG))


def tmux(*args):
    return subprocess.run(["tmux", "-S", SOCK, *args], capture_output=True, text=True).stdout.strip()


def run(*args):
    r = subprocess.run([CLI, *args], capture_output=True, text=True, env=ENV)
    return r.stdout + r.stderr


def agent(name, state="waiting", script="import time; time.sleep(600)", interactive=False):
    """A session whose pane runs bash -> claude (fake), with the hook's state set. interactive:
    claude is a job of an interactive bash, as agent-spawn starts it."""
    if interactive:
        tmux("new-session", "-d", "-s", name, "bash", "--norc", "-i")
        own = Path("/proc/self/cgroup").read_text()
        root = tmux("display-message", "-p", "-t", f"={name}:", "#{pane_pid}")
        for _ in range(100):             # this test server moves its pane into a scope a moment later
            if Path(f"/proc/{root}/cgroup").read_text() != own:
                break
            time.sleep(0.02)
        tmux("send-keys", "-t", f"={name}:", f"{CLAUDE} -c '{script}'", "Enter")
    else:
        # After a moment, as in a real pane: tmux moves the pane into its own cgroup just after the fork.
        tmux("new-session", "-d", "-s", name, "bash", "-c", f"sleep 0.3; {CLAUDE} -c '{script}'; sleep 600")
    set_state(name, state)
    for _ in range(50):                  # wait for the fake agent to start
        if pid_of(name):
            break
        time.sleep(0.05)


def set_state(name, state):
    tmux("set-option", "-p", "-t", f"={name}:", "@tmax-agent", json.dumps({"state": state}))


def pid_of(name):
    root = tmux("display-message", "-p", "-t", f"={name}:", "#{pane_pid}")
    r = subprocess.run(["pgrep", "-P", root, "-x", "claude"], capture_output=True, text=True).stdout.split()
    return int(r[0]) if r else None


def stopped(name):
    """Frozen by its cgroup (cgroup.events), or stopped by a signal."""
    pid = pid_of(name)
    scope = Path("/sys/fs/cgroup") / Path(f"/proc/{pid}/cgroup").read_text().strip().split("::")[1].lstrip("/")
    frozen = "frozen 1" in (scope / "cgroup.events").read_text()
    return frozen or Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0] == "T"


def foreground(name):
    """The agent owns the terminal (its process group is the terminal's foreground group)."""
    f = Path(f"/proc/{pid_of(name)}/stat").read_text().rsplit(")", 1)[1].split()
    return f[2] == f[5]


def hide(*names):
    WG.write_text(json.dumps({"current": "group-01", "groups": {}, "hiddenSessions": list(names)}))


def status():
    return json.loads(run("status"))


failed = 0


def test(name, fn):
    global failed
    try:
        fn()
        print("PASS", name)
    except AssertionError as e:
        failed += 1
        print("FAIL", name, "-", e)
    finally:
        for s in tmux("list-sessions", "-F", "#S").split():
            tmux("kill-session", "-t", f"={s}")
        (tmp / ".local/state/agent-freeze.json").unlink(missing_ok=True)


def idle_freezes_and_thaws():
    agent("a")
    hide("a")
    out = run("freeze", "a")
    assert "frozen: a" in out and stopped("a"), out
    t = time.time()
    run("thaw", "a")
    assert not stopped("a") and time.time() - t < 1
    assert status() == {"frozen": [], "pending": [], "why": {}}


# Review 2026-11-07: with SIGSTOP an interactive bash took the terminal back, and after SIGCONT
# the agent stayed in the background; the next message ran as a bash command.
def interactive_job_keeps_the_terminal():
    agent("i", interactive=True)
    hide("i")
    run("freeze", "i")
    assert stopped("i") and foreground("i")
    run("thaw", "i")
    time.sleep(0.2)
    assert not stopped("i") and foreground("i")


def a_visible_or_shown_session_is_not_frozen():
    agent("shown")
    hide()
    run("freeze", "shown")                    # not in a hidden group
    assert not stopped("shown")


def working_is_pending_then_frozen_by_tick():
    agent("w", state="working")
    hide("w")
    assert "pending: w" in run("freeze", "w") and not stopped("w")
    set_state("w", "waiting")
    run("tick")
    assert stopped("w")


# Argus 2026-11-07: an agent idle at its prompt with a background shell still running.
def background_shell_is_not_frozen():
    hide("b")
    agent("b", script="import subprocess, time; subprocess.Popen([\"bash\", \"-c\", \"sleep 600; true\"]); time.sleep(600)")
    time.sleep(0.3)
    run("freeze", "b")
    assert not stopped("b") and "shell" in status()["why"]["b"], status()


def caller_and_plain_are_skipped():
    agent("me")
    agent("ended", state="plain")
    hide("me", "ended")
    run("freeze", "me", "ended", "--except", "me")
    assert not stopped("me") and not stopped("ended")


def message_thaws_and_tick_refreezes():
    agent("m")
    hide("m")
    run("freeze", "m")
    pane = tmux("display-message", "-p", "-t", "=m:", "#{pane_id}")
    run("thaw-pane", pane)
    assert not stopped("m") and status()["pending"] == ["m"]
    run("tick")                               # it may still be answering: left running
    assert not stopped("m") and status()["why"]["m"] == "answering a message"


def tick_thaws_a_visible_session_and_forgets_ended_ones():
    agent("v")
    agent("gone")
    hide("v", "gone")
    run("freeze", "v", "gone")
    hide()
    tmux("kill-session", "-t", "=gone")
    run("tick")
    assert not stopped("v") and status()["frozen"] == []


def thaw_visible_after_reload():
    agent("x")
    agent("h")
    hide("x", "h")
    run("freeze", "x", "h")
    hide("h")
    run("thaw", "--visible")
    assert not stopped("x") and stopped("h")
    run("thaw", "h")


def nothing_frozen_leaves_no_state_file():
    agent("n")
    hide("n")
    run("freeze", "n")
    run("thaw", "n")
    assert not (tmp / ".local/state/agent-freeze.json").exists()


# Argus 2026-11-07: the other two background rules, on a fake process table (no waiting).
def _module():
    import importlib.machinery, importlib.util
    loader = importlib.machinery.SourceFileLoader("agent_freeze", CLI)
    spec = importlib.util.spec_from_loader(loader.name, loader)
    m = importlib.util.module_from_spec(spec)
    loader.exec_module(m)
    return m


def late_child_and_subagent_count_as_background():
    F, hz = _module(), 100
    # pane bash 10 -> claude 11 (start 0) -> MCP server 12 (start 5 s) and a tool 13 (start 90 s)
    procs = {10: (1, "bash", 0), 11: (10, "claude", 0), 12: (11, "node", 5 * hz)}
    assert F.background(10, procs, hz) is None
    procs[13] = (11, "ffmpeg", 90 * hz)
    assert "started after" in F.background(10, procs, hz)
    del procs[13]
    home = Path(os.environ["HOME"])
    old_home, os.environ["HOME"] = os.environ.get("HOME"), str(tmp)
    try:
        (tmp / ".claude/sessions").mkdir(parents=True, exist_ok=True)
        (tmp / ".claude/sessions/11.json").write_text(json.dumps({"sessionId": "sid1"}))
        sub = tmp / ".claude/projects/p/sid1/subagents/a.jsonl"
        sub.parent.mkdir(parents=True, exist_ok=True)
        sub.write_text("{}")
        assert "subagent" in F.background(10, procs, hz)
        os.utime(sub, (time.time() - 600,) * 2)          # finished ten minutes ago
        assert F.background(10, procs, hz) is None
    finally:
        os.environ["HOME"] = old_home or str(home)


for fn in (late_child_and_subagent_count_as_background, idle_freezes_and_thaws, interactive_job_keeps_the_terminal, a_visible_or_shown_session_is_not_frozen, working_is_pending_then_frozen_by_tick, background_shell_is_not_frozen,
           caller_and_plain_are_skipped, message_thaws_and_tick_refreezes,
           tick_thaws_a_visible_session_and_forgets_ended_ones, thaw_visible_after_reload,
           nothing_frozen_leaves_no_state_file):
    test(fn.__name__.replace("_", " "), fn)
tmux("kill-server")
shutil.rmtree(tmp, ignore_errors=True)
print("all passed" if not failed else f"{failed} failed")
raise SystemExit(1 if failed else 0)
