"""bridge-close-panel without Chrome: --no-raise never raises (A3F1), busy
and chat identity are re-checked right before the Delete click (A3F2), and a
group close never takes another panel's tab (A3F5, the real JS run in node
against a fake chrome API)."""
import importlib.machinery
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))
_loader = importlib.machinery.SourceFileLoader("close_panel", str(REPO / "scripts/bridge-close-panel"))
_spec = importlib.util.spec_from_loader(_loader.name, _loader)
g = importlib.util.module_from_spec(_spec)
_loader.exec_module(g)

URL = "https://claude.ai/cic/task/cse_abc"
WINDOW = json.dumps({"focused": False, "active": True, "state": "normal"})


class Fake:
    def close(self):
        pass

    def send_command(self, *a, **k):
        return {}


def run(ev, wait=True, window=WINDOW, **kw):
    """delete_chat with every Chrome call faked. Returns (result or exit code, keys pressed)."""
    keys = []
    with patch.object(g, "chat_frame", return_value={"id": "F"}), \
            patch.object(g, "connect", return_value=Fake()), \
            patch.object(g, "in_worker", return_value=window), \
            patch.object(g, "evaluate", side_effect=lambda c, js: ev(js)), \
            patch.object(g, "wait_for", side_effect=lambda fn, *a, **k: fn() if wait is None else wait), \
            patch.object(g, "key", side_effect=lambda c, name, *a: keys.append(name)), \
            patch.object(g, "window_keys", side_effect=AssertionError("window raised")):
        try:
            return g.delete_chat("fake", 11, "test", **kw), keys
        except SystemExit as e:
            return e.code, keys


def test_a3f1_no_raise_never_raises_when_drawing_stops():
    # Codex repro: DRAWS true, then false.
    frames = iter([True, False, False, False])

    def ev(js):
        if js == "location.href":
            return URL
        if js == g.DRAWS:
            return next(frames)
        return False
    res, _ = run(ev, wait=False, no_raise=True)
    assert res != 0 and res is not None  # gave up (menu did not open), window never raised


def test_a3f1_no_raise_not_drawing_in_focused_window_defers():
    def ev(js):
        return URL if js == "location.href" else False
    res, _ = run(ev, wait=False, no_raise=True,
                 window=json.dumps({"focused": True, "active": False, "state": "normal"}))
    assert res == g.DEFERRED


def test_a3f1_no_raise_defers_when_user_looks_at_the_tab():
    res, _ = run(lambda js: URL, no_raise=True,
                 window=json.dumps({"focused": True, "active": True, "state": "normal"}))
    assert res == g.DEFERRED


def busy_after(n_checks):
    """An ev() whose stop button appears after n_checks idle reads."""
    state = {"checks": 0, "clicks": 0}

    def ev(js):
        if js == "location.href":
            return URL
        if "chat-input-stop" in js:
            state["checks"] += 1
            return state["checks"] > n_checks
        if js.endswith(".click()"):
            state["clicks"] += 1
            return None
        return True
    return ev, state


def test_a3f2_reply_started_during_menu_blocks_delete():
    ev, state = busy_after(1)  # idle at start, answering by the Delete dialog
    res, keys = run(ev, no_raise=True)
    assert res == g.DEFERRED and state["clicks"] == 0 and state["checks"] == 2
    assert keys[-1] == "Escape"  # dialog closed again


def test_a3f2_idle_throughout_deletes():
    ev, state = busy_after(99)

    def ev2(js):
        if js == "location.href":  # the chat leaves the panel once Delete is clicked
            return URL if state["clicks"] == 0 else "https://claude.ai/cic/new"
        return ev(js)
    res, _ = run(ev2, wait=None, no_raise=True, expect_chat="cse_abc")
    assert res == "deleted cse_abc" and state["clicks"] == 1 and state["checks"] == 2


def test_a3f2_other_chat_is_not_deleted():
    ev, state = busy_after(99)
    res, _ = run(ev, no_raise=True, expect_chat="cse_other")
    assert res == g.DEFERRED and state["clicks"] == 0


def test_a3f2_attended_delete_still_dies_when_busy():
    ev, state = busy_after(0)
    res, _ = run(ev)
    assert res == 1 and state["clicks"] == 0


NODE = r"""
const [js, groups, removedOut] = [process.argv[1], JSON.parse(process.argv[2]), []];
const tabs = groups.flatMap(([gid, ids]) => ids.map(id => ({id, groupId: gid, windowId: 1})));
tabs.push({id: 999, groupId: -1, windowId: 1});
globalThis.chrome = {tabs: {
  get: async id => tabs.find(t => t.id === id),
  query: async q => tabs.filter(t => (q.groupId === undefined || t.groupId === q.groupId)
                                  && (q.windowId === undefined || t.windowId === q.windowId)),
  create: async () => ({}),
  remove: async ids => { for (const id of ids) { removedOut.push(id); tabs.splice(tabs.findIndex(t => t.id === id), 1); } },
}};
eval(js).then(r => console.log(JSON.stringify({res: JSON.parse(r), removed: removedOut})));
"""


def close_group_js(tab, others, groups):
    js = g.CLOSE_GROUP % (tab, json.dumps(others))
    out = subprocess.run(["node", "-e", NODE, js, json.dumps(groups)], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def test_a3f5_merged_group_closes_only_own_tab():
    # Codex repro: host 11 and host 22 in one group after a merge.
    got = close_group_js(11, [22], [[5, [11, 12, 22, 23]]])
    assert got["removed"] == [11] and got["res"]["shared"] is True


def test_a3f5_own_group_closes_all_its_tabs():
    got = close_group_js(11, [22], [[5, [11, 12, 13]], [6, [22, 23]]])
    assert got["removed"] == [11, 12, 13] and got["res"]["grouped"] is True


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
