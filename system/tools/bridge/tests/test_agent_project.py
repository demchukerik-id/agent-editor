"""agent-project against a private tmux server and a temp state file: who may change a
project, membership rules, and renamed sessions. Your real tmux sessions are not touched.

    python3 tests/test_agent_project.py
"""
import json
import os
import subprocess
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
CLI = str(REPO / "scripts/agent-project")
tmp = tempfile.mkdtemp(prefix="agent-project-")
SOCK = os.path.join(tmp, "tmux.sock")
STATE = os.path.join(tmp, "projects.json")


def tmux(*args):
    return subprocess.run(["tmux", "-S", SOCK, *args], capture_output=True, text=True, check=True).stdout.strip()


def run(pane, *args):
    env = dict(os.environ, TMUX=f"{SOCK},0,0", TMUX_PANE=pane, AGENT_PROJECTS_FILE=STATE)
    # Run from a Codex chat, agent-project finds the pane by CODEX_THREAD_ID instead (rollout
    # from Codex Castor failed, 2026-11-03): the fixture is a plain tmux pane.
    for k in ("CODEX_THREAD_ID", "CODEX_SESSION_ID"):
        env.pop(k, None)
    r = subprocess.run([CLI, *args], capture_output=True, text=True, env=env)
    return r.returncode, r.stdout + r.stderr


def state():
    return json.load(open(STATE))["projects"]


panes = {}
for name in ("main-a", "member-b", "other-c"):
    tmux("new-session", "-d", "-s", name, "sleep 600")
    panes[name] = tmux("display-message", "-p", "-t", name, "#{pane_id}")
A, B, C = panes["main-a"], panes["member-b"], panes["other-c"]

failed = 0


def test(name, fn):
    global failed
    try:
        fn()
        print("PASS", name)
    except AssertionError as e:
        failed += 1
        print("FAIL", name, "-", e)


def no_main_cannot_add():
    rc, out = run(A, "add", "member-b")
    assert rc == 1 and "not the main session" in out, out


def main_adds_by_session_and_pane():
    assert run(A, "main", "alpha", "--color", "red")[0] == 0
    assert run(A, "add", "member-b")[0] == 0
    p = state()["alpha"]
    assert p["main"] == A and [m["session"] for m in p["members"]] == ["main-a", "member-b"], p


def member_cannot_change_project():
    rc, out = run(B, "add", "other-c")
    assert rc == 1 and "not the main session" in out, out


def member_cannot_claim_other_project():
    rc, out = run(B, "main", "beta")
    assert rc == 1 and "member of alpha" in out, out


def session_in_one_project_only():
    assert run(C, "main", "beta")[0] == 0
    rc, out = run(C, "add", "member-b")
    assert rc == 1 and "belongs to alpha" in out, out


def live_main_needs_force():
    rc, out = run(B, "main", "alpha")
    assert rc == 1 and "--force" in out, out
    assert run(B, "main", "alpha", "--force")[0] == 0
    assert state()["alpha"]["main"] == B


def renamed_session_follows_pane():
    tmux("rename-session", "-t", "member-b", "member-b2")
    run(B, "list")
    names = [m["session"] for m in state()["alpha"]["members"]]
    assert "member-b2" in names, names


def main_cannot_remove_itself():
    rc, out = run(B, "remove", B)
    assert rc == 1 and "cannot remove itself" in out, out


def end_deletes_project():
    assert run(C, "end")[0] == 0
    assert "beta" not in state()


def ended_session_is_dropped():
    tmux("new-session", "-d", "-s", "short-d", "sleep 600")
    assert run(B, "add", "short-d")[0] == 0
    tmux("kill-session", "-t", "short-d")
    run(B, "list")
    assert "short-d" not in [m["session"] for m in state()["alpha"]["members"]]


# Pane ids start again at %0 after a tmux server restart: a stored id then names another session.
def server_restart_finds_members_by_name():
    subprocess.run(["tmux", "-S", SOCK, "kill-server"], capture_output=True)
    while os.path.exists(SOCK):    # the old server takes a moment to go
        os.unlink(SOCK)
    for name in ("decoy", "member-b2", "main-a"):    # new ids, in a different order
        tmux("new-session", "-d", "-s", name, "sleep 600")
    new = {n: tmux("display-message", "-p", "-t", n, "#{pane_id}") for n in ("decoy", "member-b2", "main-a")}
    run(new["decoy"], "list")
    p = state()["alpha"]
    assert {m["session"]: m["pane"] for m in p["members"]} == {"main-a": new["main-a"], "member-b2": new["member-b2"]}, p
    assert p["main"] == new["member-b2"], p


def lines_off_keeps_projects():
    assert run(A, "lines", "off")[0] == 0
    assert json.load(open(STATE))["lines"] == "off" and "alpha" in state()
    assert "lines off" in run(A, "list")[1]
    assert run(A, "lines", "on")[0] == 0 and json.load(open(STATE))["lines"] == "on"
    assert run(A, "lines", "toggle")[0] == 0 and json.load(open(STATE))["lines"] == "off"
    assert run(A, "lines", "toggle")[0] == 0 and json.load(open(STATE))["lines"] == "on"
    assert run(A, "lines", "maybe")[0] == 1


# 2026-11-14 (Erik): a session that left its project because its tab or chat closed must come back
# with its outline. agent-resume opens a chat in a new pane and session; the chat id stays. The
# test marks chats as Codex does (@chat on the pane).
def resumed_chat_keeps_its_project():
    main = new_pane("res-main", chat="chat-main")
    assert run(main, "main", "gamma")[0] == 0
    old = new_pane("res-old", chat="chat-x")
    assert run(main, "add", "res-old")[0] == 0
    tmux("kill-session", "-t", "res-old")
    run(main, "list")
    m = [x for x in state()["gamma"]["members"] if x.get("chat") == "chat-x"][0]
    assert m["session"] is None and m["last_session"] == "res-old", m   # kept, closed, outlines nothing
    assert "res-old (closed" in run(main, "list")[1]
    new = new_pane("res-new", chat="chat-x")
    run(main, "list")
    m = [x for x in state()["gamma"]["members"] if x.get("chat") == "chat-x"][0]
    assert (m["session"], m["pane"]) == ("res-new", new) and "gone" not in m, m


def resumed_main_keeps_its_crown():
    tmux("kill-session", "-t", "res-main")
    other = new_pane("res-other")
    run(other, "list")
    assert state()["gamma"]["main"] == ""
    back = new_pane("res-main2", chat="chat-main")
    run(other, "list")
    assert state()["gamma"]["main"] == back


def closed_member_without_a_chat_is_dropped_and_old_ones_expire():
    new_pane("res-plain")
    main = tmux("display-message", "-p", "-t", "res-main2", "#{pane_id}")
    assert run(main, "add", "res-plain")[0] == 0
    tmux("kill-session", "-t", "res-plain")
    run(main, "list")
    assert "res-plain" not in json.dumps(state()["gamma"])
    tmux("kill-session", "-t", "res-new")
    run(main, "list")
    data = json.load(open(STATE))
    for x in data["projects"]["gamma"]["members"]:
        if x.get("chat") == "chat-x":
            x["gone"] -= 15 * 86400
    json.dump(data, open(STATE, "w"))
    run(main, "list")
    assert "chat-x" not in json.dumps(state()["gamma"])


# 2026-11-14: a member saved before chats were recorded, whose pane runs a known chat, was
# dropped on the first load that could see chats (the three members of a live project).
def member_saved_without_a_chat_is_kept_and_gets_it():
    pane = new_pane("res-legacy", chat="chat-legacy")
    data = json.load(open(STATE))
    data["projects"]["delta"] = {"color": "teal", "main": pane, "members": [{"pane": pane, "session": "res-legacy"}]}
    json.dump(data, open(STATE, "w"))
    run(pane, "list")
    assert state()["delta"]["members"] == [{"pane": pane, "session": "res-legacy", "chat": "chat-legacy"}], state()["delta"]


def new_pane(name, chat=None):
    tmux("new-session", "-d", "-s", name, "sleep 600")
    pane = tmux("display-message", "-p", "-t", name, "#{pane_id}")
    if chat:
        tmux("set-option", "-p", "-t", pane, "@chat", chat)
    return pane


for t in (no_main_cannot_add, main_adds_by_session_and_pane, member_cannot_change_project,
          member_cannot_claim_other_project, session_in_one_project_only, live_main_needs_force,
          renamed_session_follows_pane, main_cannot_remove_itself, end_deletes_project,
          ended_session_is_dropped, server_restart_finds_members_by_name, lines_off_keeps_projects,
          resumed_chat_keeps_its_project, resumed_main_keeps_its_crown,
          closed_member_without_a_chat_is_dropped_and_old_ones_expire,
          member_saved_without_a_chat_is_kept_and_gets_it):
    test(t.__name__.replace("_", " "), t)

subprocess.run(["tmux", "-S", SOCK, "kill-server"], capture_output=True)
subprocess.run(["rm", "-rf", tmp])
print(f"{failed} failed" if failed else "all passed")
raise SystemExit(1 if failed else 0)
