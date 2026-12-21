#!/usr/bin/env python3
"""Tests for setup-restore's work-group handling: python3 test_setup.py

Pure functions only, against a throwaway work-groups state (never the real
agent-workgroups.json): what tabs a restore opens, and what the saver keeps.
"""
import importlib.util, json, os, sys, tempfile

sys.dont_write_bytecode = True
os.environ["AGENT_WORKGROUPS_FILE"] = os.path.join(tempfile.mkdtemp(), "agent-workgroups.json")
spec = importlib.util.spec_from_file_location("setup", os.path.join(os.path.dirname(os.path.realpath(__file__)), "setup.py"))
setup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(setup)

col = lambda n, *tabs: {"viewColumn": n, "active": tabs[0] if tabs else None, "tabs": list(tabs)}
tab = lambda name, kind="tmux": {"kind": kind, "name": name}
SNAP = {"layout": {"groups": [{}, {}]}, "workgroup": "group-01",
        "groups": [col(1, "a", "hidden"), col(2, "b")]}
WG = {"current": "group-01", "hiddenSessions": ["hidden"],
      "groups": {"group-01": {}, "group-02": {"layout": {"groups": [{}]},
                                               "columns": [{"viewColumn": 1, "tabs": [tab("c"), tab("pwsh", "shell"), tab("x.md", "file")]}]}}}
NAMES = {"a", "b", "c", "hidden"}


def plan(snap=SNAP, wg=WG, attached=(), own="shell-1", touched=NAMES):
    req, expect = setup.tab_plan(snap, wg, NAMES, set(attached), own, touched)
    return expect, req["replace"], req["closeCaller"]


CASES = [
    ("same group: its tabs, never a hidden session's", plan(attached={"b"}),
     (["a", "b"], ["a"], True)),
    # 2026-11-01 10:17:29: restore ran in group-02 and opened claude-pane-165, hidden in group-01,
    # then closed group-02's PowerShell as its caller tab.
    ("another group shows now: its own saved tabs (agent tabs only), not the snapshot's",
     plan(wg={**WG, "current": "group-02"}), (["c"], ["c"], True)),
    ("a hidden session in the shown group's columns stays without a tab",
     plan(wg={**WG, "current": "group-02", "hiddenSessions": ["c"]}), ([], [], False)),
    ("no tab to open: the caller tab stays open", plan(wg={**WG, "current": "group-02", "groups": {}}), ([], [], False)),
    ("no work groups file: the snapshot as before", plan(wg={}), (["a", "hidden", "b"], ["a", "hidden", "b"], True)),
    ("the saver keeps the last layout with its work group when an empty group shows",
     setup.keep_layout({"groups": [], "layout": None, "sessions": [], "workgroup": "group-02"},
                       {"groups": SNAP["groups"], "layout": SNAP["layout"], "workgroup": "group-01"})["workgroup"], "group-01"),
]

# Which Codex thread a pane's TUI runs. 2026-11-01: newer Codex keeps rollouts open in its shared
# app-server, not under the TUI, so castor-codex and codex-pane-203 were never saved.
ROLL = os.path.join(tempfile.mkdtemp(), "rollout-x-held.jsonl")
with open(ROLL, "w") as f:
    f.write('{"type":"session_meta","payload":{"id":"t-held","cwd":"/w"}}\n')
tui = lambda args="codex", cwd="/w", held=(): (1, args, cwd, set(held))
SERVED = {"t-served": "/w", "t-other": "/elsewhere"}
pick = lambda t, chat="", served=SERVED, cwds=("/w",), claimed=(): setup.pick_codex(t, chat, served, list(cwds), set(claimed))
CASES += [
    ("codex: a rollout the TUI holds open wins", pick(tui(held=[ROLL]), chat="t-chat"), "t-held"),
    ("codex: else the window's @chat (pinned-buddy-pin)", pick(tui(), chat="t-chat"), "t-chat"),
    ("codex: else a thread id in its arguments", pick(tui("codex resume 01a19807-5e45-7d21-bd61-6a3dac324ba3")),
     "01a19807-5e45-7d21-bd61-6a3dac324ba3"),
    ("codex: else the one app-server thread started in its folder", pick(tui()), "t-served"),
    ("codex: two TUIs in that folder: no guess", pick(tui(), cwds=("/w", "/w")), None),
    ("codex: a thread another pane claims by @chat is not taken", pick(tui(), claimed=["t-served"]), None),
]


def pruned():
    """2026-11-02: layout files of closed windows hold their tabs for agent-tabs to reopen for a
    day; prune deleted all but the newest, so after a full close only one window came back."""
    import time
    d = tempfile.mkdtemp()
    real = setup.STATE, setup.STORE
    setup.STATE, setup.STORE = d, d
    for name, age in (("layout-1.json", 3600), ("layout-2.json", 2 * 86400), ("layout-3.json", 3 * 86400),
                      ("layout-4.json", 60), ("tabs-3.json", 0), ("tabs-5.json", 2 * 86400), ("layout-5.json", 2 * 86400)):
        open(os.path.join(d, name), "w").close()
        os.utime(os.path.join(d, name), (time.time() - age,) * 2)
    # 2026-11-19: a two-day-old record whose session still runs is kept for the next window.
    with open(os.path.join(d, "layout-6.json"), "w") as f:
        json.dump({"groups": [{"tabs": ["claude-pane-2"]}]}, f)
    os.utime(os.path.join(d, "layout-6.json"), (time.time() - 2 * 86400,) * 2)
    try:
        setup.prune({"claude-pane-2"})
        return sorted(os.listdir(d))
    finally:
        setup.STATE, setup.STORE = real


CASES.append(("prune keeps closed windows' layouts for a day, and open windows' always",
              pruned(), ["layout-1.json", "layout-3.json", "layout-4.json", "layout-6.json", "tabs-3.json"]))

failed = 0
for name, got, expected in CASES:
    if got != expected:
        failed += 1
        print(f"FAIL {name}\n  got      {got}\n  expected {expected}")
print(f"{len(CASES) - failed}/{len(CASES)} passed")
sys.exit(1 if failed else 0)
