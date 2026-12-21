"""A3 in the server, without Chrome: open --name, group rename on the
extension push, and the 5 h sweep. Runs a real server.Handler on a free port
with HOME in a temp dir; Chrome's /json/list and bridge-close-panel are fakes."""
import json
import os
import sys
import tempfile
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

TMP = tempfile.mkdtemp(prefix="panel-sweep-test-")
os.environ["HOME"] = TMP
os.environ["BRIDGE_PANEL_TTL_S"] = "100"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "server"))
import server as S  # noqa: E402

EXT = S.CFC_EXT_ID
S.announce_new_panel = lambda *a, **k: None   # never touch a real tmux pane
S.deliver_reply = lambda *a, **k: (True, "test")
NOTES: list = []
S.notify_user = lambda text, tab_id=None, sticky=False, key=None, kind="": NOTES.append((text, tab_id, sticky))

# Fake bridge-close-panel: logs its args, exits with the code in rc.txt.
FAKE = Path(TMP) / "fake-close"
RC = Path(TMP) / "rc.txt"
CALLS = Path(TMP) / "calls.txt"
FAKE.write_text(f'#!/bin/sh\necho "$@" >> {CALLS}\nexit $(cat {RC})\n')
FAKE.chmod(0o755)
S.CLOSE_PANEL_SCRIPT = FAKE

CHROME: dict = {"targets": [], "browser": "B1"}
S._cdp_list = lambda: CHROME["targets"]
S._tab_target = lambda tab: None   # never the real Chrome
S._cdp_browser_id = lambda: CHROME["browser"]  # never the real, running Chrome

SRV = ThreadingHTTPServer(("127.0.0.1", 0), S.Handler)
threading.Thread(target=SRV.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{SRV.server_address[1]}"


def call(method, path, body=None):
    req = urllib.request.Request(BASE + path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f"Bearer {S.TOKEN}",
                                          "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, json.load(e)


def panel(tab, chat=None):
    out = [{"id": f"P{tab}", "url": f"chrome-extension://{EXT}/sidepanel.html?tabId={tab}"}]
    if chat:
        out.append({"id": f"F{tab}", "parentId": f"P{tab}", "url": f"https://claude.ai/cic/task/{chat}"})
    return out


def push(*groups):
    items = [{"group_title": t, "tab_id": tab, "group_id": tab + 1000, "group_color": c}
             for t, tab, c in groups]
    assert call("POST", "/panels/discovered", {"items": items})[0] == 200


def renames():
    with S.lock:
        items = [i for i in S.outbox if i.get("kind") == "tabGroup.rename"]
        for i in items:
            S.outbox.remove(i)
    return items


def reset():
    with S.lock:
        S.panel_meta_store.d.clear()
        S.panel_meta_store.save()
        S.panels.clear()
        S.save_panels(S.panels)
        S.outbox.clear()
        S.in_flight.clear()
        S.discovered_panels.clear()
        S.our_color_picks.clear()
    NOTES.clear()
    CALLS.write_text("")
    RC.write_text("0")
    CHROME["targets"] = []
    CHROME["browser"] = "B1"


def age(tab, seconds):
    with S.lock:
        S.panel_meta_store.update(tab, opened_at=S.time.time() - seconds)


def calls():
    return CALLS.read_text().split("\n")[:-1]


def test_open_names_registers_and_suffixes():
    reset()
    st, a = call("POST", "/panels/meta/open", {"tab_id": 11, "name": "Katana Export", "owner_pane": "%9"})
    assert st == 200 and a["name"] == "katana-export" and a["owner_pane"] == "%9"
    st, b = call("POST", "/panels/meta/open", {"tab_id": 12, "name": "katana export"})
    assert b["name"] == "katana-export-2"
    # Same tab again: idempotent, keeps its name and clock.
    assert call("POST", "/panels/meta/open", {"tab_id": 11, "name": "other"})[1]["opened_at"] == a["opened_at"]
    saved = json.loads(S.PANELS_FILE.read_text())
    assert saved["katana-export"]["tab_id"] == 11 and saved["katana-export-2"]["tab_id"] == 12
    assert {e["name"] for e in call("GET", "/panels/meta")[1]["panels"]} == {"katana-export", "katana-export-2"}
    assert call("POST", "/panels/meta/open", {"tab_id": 13, "name": "!!!"})[0] == 400
    assert call("POST", "/panels/meta/open", {"tab_id": "x", "name": "ok"})[0] == 400


def test_open_replaces_auto_registered_entry():
    reset()
    with S.lock:
        S.panels["Claude"] = {"to": "fedbot", "tab_id": 21}
    call("POST", "/panels/meta/open", {"tab_id": 21, "name": "shop"})
    assert [n for n, p in S.panels.items() if p["tab_id"] == 21] == ["shop"]


def test_push_renames_group_once_with_unused_color_and_keeps_prefix():
    reset()
    call("POST", "/panels/meta/open", {"tab_id": 31, "name": "katana"})
    push(("other", 90, "grey"), ("more", 91, "blue"), ("⌛Claude", 31, "orange"))
    r = renames()
    assert len(r) == 1 and r[0]["tab_id"] == 31 and r[0]["to_title"] == "⌛katana" and r[0]["color"] == "red"
    push(("other", 90, "grey"), ("more", 91, "blue"), ("⌛Claude", 31, "orange"))
    assert renames() == []  # within the minute
    push(("✅katana", 31, "red"))
    assert renames() == []  # already ours, Claude for Chrome only changed the prefix
    # Group re-created as "Claude" a minute later: name and the same color again.
    with S.lock:
        S.panel_meta_store.update(31, renamed_at=0.0)
    push(("Claude", 31, "orange"))
    r = renames()
    assert r[0]["to_title"] == "katana" and r[0]["color"] == "red"
    # A tab the bridge did not name is left alone.
    push(("Claude", 32, "orange"))
    assert renames() == []


def test_sweep_keeps_young_and_deletes_old():
    reset()
    call("POST", "/panels/meta/open", {"tab_id": 41, "name": "young"})
    call("POST", "/panels/meta/open", {"tab_id": 42, "name": "old"})
    age(42, 101)
    CHROME["targets"] = panel(41) + panel(42, "cse_old42")
    S.panel_sweep_once(S.time.time())
    assert calls() == ["42 --delete --no-raise --expect-chat cse_old42"]
    assert S.panel_meta_store.get(42) is None and "old" not in S.panels
    assert S.panel_meta_store.get(41) is not None and "young" in S.panels


def test_sweep_waits_for_reply_and_working_prefix():
    reset()
    call("POST", "/panels/meta/open", {"tab_id": 51, "name": "busy"})
    age(51, 500)
    CHROME["targets"] = panel(51)
    with S.lock:
        S.in_flight["m1"] = {"tab_id": 51}
    S.panel_sweep_once(S.time.time())
    assert calls() == []
    with S.lock:
        S.in_flight.clear()
        S.outbox.append({"id": "q", "tab_id": 51, "text": "next step"})
    S.panel_sweep_once(S.time.time())
    assert calls() == []
    with S.lock:
        S.outbox.clear()
        S.outbox.append({"id": "c", "tab_id": 51, "mode": "control", "kind": "tabGroup.rename"})
    push(("⌛busy", 51, "red"))
    S.panel_sweep_once(S.time.time())
    assert calls() == []  # ⌛, not the queued rename, holds it
    push(("✅busy", 51, "red"))
    S.panel_sweep_once(S.time.time())
    assert calls() == ["51 --delete --no-raise"]


def test_sweep_prompt_past_ttl_one_sticky_popup_then_dismiss():
    reset()
    call("POST", "/panels/meta/open", {"tab_id": 61, "name": "waits"})
    age(61, 500)
    CHROME["targets"] = panel(61)
    push(("🔔waits", 61, "red"))
    S.panel_sweep_once(S.time.time())
    S.panel_sweep_once(S.time.time())
    assert NOTES == [("waits is past 100 s and waiting for your OK.", 61, True)]   # the real TTL
    assert calls() == []
    assert call("POST", "/panels/meta/dismiss", {"tab_id": 61})[0] == 200
    S.panel_sweep_once(S.time.time())
    assert calls() == ["61 --delete --no-raise"]
    assert call("POST", "/panels/meta/dismiss", {"tab_id": 61})[0] == 404


def test_sweep_prompt_answered_then_deleted():
    reset()
    call("POST", "/panels/meta/open", {"tab_id": 62, "name": "answered"})
    age(62, 500)
    CHROME["targets"] = panel(62)
    push(("🔔answered", 62, "red"))
    S.panel_sweep_once(S.time.time())
    push(("⌛answered", 62, "red"))
    S.panel_sweep_once(S.time.time())
    assert calls() == []
    push(("✅answered", 62, "red"))
    S.panel_sweep_once(S.time.time())
    assert calls() == ["62 --delete --no-raise"] and len(NOTES) == 1


def test_sweep_does_nothing_when_chrome_unreadable():
    reset()
    call("POST", "/panels/meta/open", {"tab_id": 71, "name": "x"})
    age(71, 500)
    CHROME["targets"] = None
    S.panel_sweep_once(S.time.time())
    assert calls() == [] and S.panel_meta_store.get(71).get("orphan_since") is None


def test_sweep_orphan_listed_not_opened():
    reset()
    call("POST", "/panels/meta/open", {"tab_id": 81, "name": "gone"})
    CHROME["targets"] = panel(81, "cse_gone81")
    S.panel_sweep_once(S.time.time())
    assert S.panel_meta_store.get(81)["chat_id"] == "cse_gone81"
    age(81, 500)
    CHROME["targets"] = []
    S.panel_sweep_once(S.time.time())
    e = call("GET", "/panels/meta")[1]["panels"][0]
    assert e["orphan_since"] and e["chat_id"] == "cse_gone81" and calls() == []
    CHROME["targets"] = panel(81)  # tab id back, chat not shown: not proof it is ours
    S.panel_sweep_once(S.time.time())
    assert calls() == []
    CHROME["targets"] = panel(81, "cse_gone81")  # its own chat is back: normal rules again
    S.panel_sweep_once(S.time.time())
    assert calls() == ["81 --delete --no-raise --expect-chat cse_gone81"]


def test_sweep_deferrals_give_one_popup():
    reset()
    call("POST", "/panels/meta/open", {"tab_id": 91, "name": "stuck"})
    age(91, 500)
    CHROME["targets"] = panel(91)
    RC.write_text("3")
    for _ in range(5):
        S.panel_sweep_once(S.time.time())
    assert len(calls()) == 5 and S.panel_meta_store.get(91)["deferrals"] == 5
    assert NOTES == [("Could not clean up stuck.", 91, False)]
    RC.write_text("0")
    S.panel_sweep_once(S.time.time())
    assert S.panel_meta_store.get(91) is None


def test_forget_drops_meta():
    reset()
    call("POST", "/panels/meta/open", {"tab_id": 101, "name": "f1"})
    call("POST", "/panels/meta/open", {"tab_id": 102, "name": "f2"})
    assert call("POST", "/panels/forget", {"tab_id": 101})[0] == 200
    assert S.panel_meta_store.get(101) is None
    with S.lock:
        S.panels.pop("f2")
    assert call("POST", "/panels/forget", {"tab_id": 102})[0] == 404  # not registered, meta still dropped
    assert S.panel_meta_store.get(102) is None


def test_a3f3_reused_tab_id_with_other_chat_is_not_deleted():
    # Codex repro: tab 81 lost, then the same tab id shows a different chat.
    reset()
    call("POST", "/panels/meta/open", {"tab_id": 81, "name": "old-agent"})
    age(81, 500)
    with S.lock:
        S.panel_meta_store.update(81, chat_id="cse_old81")
    CHROME["targets"] = []
    S.panel_sweep_once(S.time.time())
    assert S.panel_meta_store.get(81)["orphan_since"]
    CHROME["targets"] = panel(81, "cse_new81")
    S.panel_sweep_once(S.time.time())
    assert calls() == []
    e = S.panel_meta_store.get(81)
    assert e["chat_id"] == "cse_old81" and e["orphan_since"]


def test_a3f3_new_chat_in_live_tab_is_not_deleted():
    reset()
    call("POST", "/panels/meta/open", {"tab_id": 82, "name": "agent"})
    CHROME["targets"] = panel(82, "cse_first")
    S.panel_sweep_once(S.time.time())
    age(82, 500)
    CHROME["targets"] = panel(82, "cse_second")  # the user started a new chat in that panel
    S.panel_sweep_once(S.time.time())
    assert calls() == [] and S.panel_meta_store.get(82)["chat_id"] == "cse_first"


def test_a3f3_other_cdp_target_is_not_deleted():
    reset()
    call("POST", "/panels/meta/open", {"tab_id": 83, "name": "agent"})
    call("POST", "/panels/discovered", {"items": [{"group_title": "Claude", "tab_id": 83, "group_id": 7,
                                                   "tab_ids": [83], "target_ids": {"83": "T-A"}}]})
    assert S.panel_meta_store.get(83)["target_id"] == "T-A"
    call("POST", "/panels/discovered", {"items": [{"group_title": "agent", "tab_id": 83, "group_id": 7,
                                                   "tab_ids": [83], "target_ids": {"83": "T-B"}}]})
    age(83, 500)
    CHROME["targets"] = panel(83)
    S.panel_sweep_once(S.time.time())
    assert calls() == [] and S.panel_meta_store.get(83)["target_id"] == "T-A"


def test_a3f4_task_tab_before_host_still_renames_host_group():
    # Codex repro: group 1031 lists task tab 32 first, host 31 second.
    reset()
    call("POST", "/panels/meta/open", {"tab_id": 31, "name": "katana"})
    call("POST", "/panels/discovered", {"items": [{"group_title": "Claude", "tab_id": 32, "group_id": 1031,
                                                   "group_color": "orange", "tab_ids": [32, 31],
                                                   "target_ids": {"31": "T31", "32": "T32"}}]})
    r = renames()
    assert len(r) == 1 and r[0]["tab_id"] == 31 and r[0]["to_title"] == "katana"
    assert call("GET", "/panels/targets")[1]["targets"] == {"31": "T31"}


def test_a3f4_old_push_shape_resolved_by_known_group():
    # An extension not yet reloaded sends only the first tab: the group id
    # recorded on first sighting still finds the host.
    reset()
    call("POST", "/panels/meta/open", {"tab_id": 31, "name": "katana"})
    push(("Claude", 31, "orange"))  # group_id 1031 recorded
    renames()
    with S.lock:
        S.panel_meta_store.update(31, renamed_at=0.0)
    call("POST", "/panels/discovered", {"items": [{"group_title": "Claude", "tab_id": 32, "group_id": 1031}]})
    r = renames()
    assert len(r) == 1 and r[0]["tab_id"] == 31


def test_a3f6_rename_updates_meta_so_push_does_not_revert():
    reset()
    call("POST", "/panels/meta/open", {"tab_id": 35, "name": "first-name"})
    push(("Claude", 35, "orange"))
    renames()
    assert call("POST", "/panels/first-name/rename", {"new_name": "second-name"})[0] == 200
    assert S.panel_meta_store.get(35)["name"] == "second-name"
    renames()  # the rename endpoint's own queued item
    with S.lock:
        S.panel_meta_store.update(35, renamed_at=0.0)
    push(("second-name", 35, "red"))
    assert renames() == []


def test_a3f2_poll_holds_dispatch_to_a_panel_being_deleted():
    reset()
    with S.lock:
        S.cleaning_tabs.add(44)
        S.outbox.append({"id": "d1", "from_pane": "%1", "mode": "sidepanel", "tab_id": 44, "text": "x"})
        S.outbox.append({"id": "c1", "from_pane": "%1", "mode": "control", "tab_id": 44, "kind": "tabGroup.rename"})
    req = lambda q: urllib.request.urlopen(urllib.request.Request(  # noqa: E731
        BASE + "/poll?mode=" + q, headers={"Authorization": f"Bearer {S.TOKEN}"}), timeout=5)
    assert req("sidepanel").status == 204
    assert json.load(req("control"))["id"] == "c1"
    with S.lock:
        S.cleaning_tabs.discard(44)
    assert json.load(req("sidepanel"))["id"] == "d1"
    with S.lock:
        S.in_flight.clear()


def test_a3f2_sweep_reserves_during_delete_and_releases():
    reset()
    call("POST", "/panels/meta/open", {"tab_id": 45, "name": "x"})
    age(45, 500)
    CHROME["targets"] = panel(45)
    RC.write_text("3")
    seen = []
    real = S._sweep_delete
    S._sweep_delete = lambda e: (seen.append(45 in S.cleaning_tabs), real(e))
    try:
        S.panel_sweep_once(S.time.time())
    finally:
        S._sweep_delete = real
    assert seen == [True] and 45 not in S.cleaning_tabs


def test_a3f3_restart_between_sweeps_with_stale_push_is_not_deleted():
    # Codex repro (/tmp/a3-fixes-review.py): chatless expired entry, Chrome
    # restarted between sweeps, same tab id reused with an unrelated chat,
    # fresh /json/list, discovery push still from before the restart.
    reset()
    call("POST", "/panels/meta/open", {"tab_id": 83, "name": "old-empty-panel"})
    call("POST", "/panels/discovered", {"items": [{"group_title": "Claude", "tab_id": 83, "group_id": 7,
                                                   "tab_ids": [83], "target_ids": {"83": "OLD-TARGET"}}]})
    age(83, 500)
    CHROME["browser"] = "B2"
    CHROME["targets"] = [{"id": "NEW-PANEL", "url": f"chrome-extension://{EXT}/sidepanel.html?tabId=83"},
                         {"id": "NEW-FRAME", "parentId": "NEW-PANEL", "url": "https://claude.ai/cic/task/cse_unrelated"}]
    S.panel_sweep_once(S.time.time())
    e = S.panel_meta_store.get(83)
    assert calls() == [] and e.get("chat_id") is None and e["orphan_since"]


def test_a3f3_reopened_side_panel_is_a_different_panel():
    reset()
    CHROME["targets"] = panel(84)  # side panel target "P84", recorded at open
    call("POST", "/panels/meta/open", {"tab_id": 84, "name": "x"})
    assert S.panel_meta_store.get(84)["panel_target"] == "P84"
    age(84, 500)
    CHROME["targets"] = [{"id": "P84-new", "url": f"chrome-extension://{EXT}/sidepanel.html?tabId=84"},
                         {"id": "F", "parentId": "P84-new", "url": "https://claude.ai/cic/task/cse_other"}]
    S.panel_sweep_once(S.time.time())
    e = S.panel_meta_store.get(84)
    assert calls() == [] and e.get("chat_id") is None and e["orphan_since"]


def test_a3f3_panel_reopened_before_first_sweep_is_a_different_panel():
    reset()
    CHROME["targets"] = panel(87)
    call("POST", "/panels/meta/open", {"tab_id": 87, "name": "x"})
    age(87, 500)
    CHROME["targets"] = [{"id": "P87-new", "url": f"chrome-extension://{EXT}/sidepanel.html?tabId=87"},
                         {"id": "F", "parentId": "P87-new", "url": "https://claude.ai/cic/task/cse_user"}]
    S.panel_sweep_once(S.time.time())
    assert calls() == [] and S.panel_meta_store.get(87).get("chat_id") is None


def test_a3f3_browser_id_unreadable_decides_nothing():
    reset()
    call("POST", "/panels/meta/open", {"tab_id": 85, "name": "x"})
    age(85, 500)
    CHROME["targets"] = panel(85)
    CHROME["browser"] = None
    S.panel_sweep_once(S.time.time())
    assert calls() == [] and S.panel_meta_store.get(85).get("orphan_since") is None


def test_a3f3_opened_without_browser_id_adopts_then_decides():
    reset()
    CHROME["browser"] = None
    call("POST", "/panels/meta/open", {"tab_id": 86, "name": "x"})
    assert S.panel_meta_store.get(86)["browser_id"] is None
    CHROME["browser"] = "B1"
    age(86, 500)
    CHROME["targets"] = panel(86)
    S.panel_sweep_once(S.time.time())
    assert calls() == [] and S.panel_meta_store.get(86)["browser_id"] == "B1"
    S.panel_sweep_once(S.time.time())
    assert calls() == ["86 --delete --no-raise"]


def test_ttl_text():
    assert (S.ttl_text(18000), S.ttl_text(120), S.ttl_text(90), S.ttl_text(5400)) == ("5 h", "2 min", "90 s", "1.5 h")


def test_named_panel_resolves_before_the_group_rename_lands():
    # Finding 2026-10-25: right after open-panel --name the live group title
    # is still "Claude", and the name the caller just chose was unknown.
    reset()
    call("POST", "/panels/meta/open", {"tab_id": 88, "name": "g7-idle"})
    push(("Claude", 88, "orange"))
    with S.lock:
        e = S.resolve_panel_name("g7-idle")
    assert e and e["tab_id"] == 88
    with S.lock:
        e = S.resolve_panel_name("G7-IDLE")   # the tolerant match covers it too
    assert e and e["tab_id"] == 88


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    SRV.shutdown()
    import shutil
    shutil.rmtree(TMP)
