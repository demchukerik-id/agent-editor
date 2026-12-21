"""A2 in the server, without Chrome: the group push, a finished /reply and
the signed-out check each turn into one popup (fake notify) with the panel's
name, and a waiting prompt also into one line in the owning pane."""
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

TMP = tempfile.mkdtemp(prefix="detector-events-test-")
os.environ["HOME"] = TMP
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "server"))
import detectors  # noqa: E402
import server as S  # noqa: E402

EXT = S.CFC_EXT_ID
NOTES: list = []
LINES: list = []
S.announce_new_panel = lambda *a, **k: None
S.notify_user = lambda text, tab_id=None, sticky=False, key=None, kind="": NOTES.append((text, tab_id, sticky))
S.deliver_reply = lambda pane, text, **k: LINES.append((pane, text)) or (True, "test")
S._cdp_list = lambda: []
S._tab_target = lambda tab: None   # never the real Chrome
S._cdp_browser_id = lambda: "B1"  # never the real, running Chrome
EVALS: dict = {}
S._cdp_eval = lambda target, js, host: EVALS[target["id"]]
detectors.PROMPT_HOLD_S = 0.3
S.LOGIN_SCRIPT = Path(TMP) / "no-bridge-login"   # absent: login lines fall back to a popup
PAGES: dict = {}
S._active_page_target = lambda tab: PAGES.get(tab)   # never the real Chrome

# Fake bridge-login (A8): logs its args, sleeps SLEEP s, prints OUT, exits RC.
FAKE_LOGIN = Path(TMP) / "fake-bridge-login"
LOGIN_CALLS = Path(TMP) / "login-calls.txt"
FAKE_LOGIN.write_text(f"""#!/bin/sh
echo "$@" >> {LOGIN_CALLS}
sleep $(cat {TMP}/login-sleep)
cat {TMP}/login-out
exit $(cat {TMP}/login-rc)
""")
FAKE_LOGIN.chmod(0o755)


def fake_login(rc, host="app.katanamrp.com", sleep=0):
    S.LOGIN_SCRIPT = FAKE_LOGIN
    LOGIN_CALLS.write_text("")
    Path(TMP, "login-rc").write_text(str(rc))
    Path(TMP, "login-sleep").write_text(str(sleep))
    Path(TMP, "login-out").write_text(json.dumps({"host": host, "account_title": "x", "status": "s"}) + "\n")


def wait_logins_done(timeout=5.0):
    end = time.time() + timeout
    time.sleep(0.1)
    while S.login_running and time.time() < end:
        time.sleep(0.02)
    time.sleep(0.1)


def resumes():
    with S.lock:
        items = [i for i in S.outbox if i.get("text") == S.RESUME_TEXT]
        for i in items:
            S.outbox.remove(i)
    return items

SRV = ThreadingHTTPServer(("127.0.0.1", 0), S.Handler)
threading.Thread(target=SRV.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{SRV.server_address[1]}"


def call(method, path, body=None):
    req = urllib.request.Request(BASE + path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f"Bearer {S.TOKEN}",
                                          "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=5) as r:
        return json.load(r)


def settle(n=1, timeout=3.0):
    """Events are emitted on their own thread: wait until n notes exist."""
    end = time.time() + timeout
    while len(NOTES) < n and time.time() < end:
        time.sleep(0.02)
    time.sleep(0.1)


def reset():
    NOTES.clear()
    LINES.clear()
    EVALS.clear()
    S.detector_state = detectors.Detectors()
    with S.lock:
        S.panel_meta_store.d.clear()
        S.panels.clear()
        S.in_flight.clear()
        S.discovered_panels.clear()


def push(title, tab):
    call("POST", "/panels/discovered", {"items": [{"group_title": title, "tab_id": tab, "group_id": 1}]})


def test_prompt_popup_and_pane_line_after_hold():
    reset()
    call("POST", "/panels/meta/open", {"tab_id": 7, "name": "katana-export", "owner_pane": "%9"})
    push("🔔katana-export", 7)
    push("🔔katana-export", 7)
    settle(timeout=0.2)
    assert NOTES == []                       # two pushes but under the hold time
    time.sleep(0.35)
    push("🔔katana-export", 7)
    settle()
    assert NOTES == [("katana-export is waiting for your OK.", 7, False)]
    assert LINES == [("%9", "katana-export is waiting for your OK.")]
    push("🔔katana-export", 7)
    settle(2, timeout=0.3)
    assert len(NOTES) == 1


def test_prompt_answered_fast_no_popup():
    reset()
    push("🔔x", 8)
    push("⌛x", 8)
    time.sleep(0.35)
    push("🔔x", 8)
    settle(timeout=0.3)
    assert NOTES == []


def finished_reply(tab, text, pane="virtual:test", mid=None):
    mid = mid or f"m-{tab}-{time.time()}"
    with S.lock:
        S.in_flight[mid] = {"tab_id": tab, "from_pane": pane}
    call("POST", "/reply", {"id": mid, "text": text})


def test_reply_login_and_stopped():
    reset()
    call("POST", "/panels/meta/open", {"tab_id": 11, "name": "shop-refunds"})
    finished_reply(11, "I opened the admin page. I can't sign in to Shopify, I need you.")
    settle()
    assert NOTES == [("shop-refunds needs you to sign in to Shopify.", 11, False)]
    NOTES.clear()
    finished_reply(11, "I stopped because I refunded the wrong order. It cannot be undone.")
    settle()
    assert NOTES == [("shop-refunds stopped: I refunded the wrong order.", 11, True)]
    assert LINES == []   # the reply itself reaches the pane


def test_error_and_plain_replies_fire_nothing():
    reset()
    finished_reply(12, "[bridge error] I can't sign in to anything")
    finished_reply(12, "All done, the export is in Downloads.")
    settle(timeout=0.3)
    assert NOTES == []


def test_signed_out_check():
    reset()
    targets = [{"id": "P1", "url": f"chrome-extension://{EXT}/sidepanel.html?tabId=21"},
               {"id": "P2", "url": f"chrome-extension://{EXT}/sidepanel.html?tabId=22"},
               {"id": "P3", "url": f"chrome-extension://{EXT}/sidepanel.html?tabId=23"},
               {"id": "F3", "parentId": "P3", "url": "https://claude.ai/cic/new"}]
    EVALS.update({"P1": "Log in\nYour session has expired", "P2": "Your session has expired"})
    now = time.time()
    S._cdp_last.update({"ts": now, "targets": targets, "host": ("127.0.0.1", 9334)})
    S.signed_out_check_once(now)
    assert NOTES == []                                   # under 5 s without a frame
    S._cdp_last["ts"] = now + 5
    S.signed_out_check_once(now + 5)
    assert NOTES == [("Claude extension is signed out.", None, False)]
    S._cdp_last["ts"] = now + 100                        # P3 has a frame: never read
    S.signed_out_check_once(now + 100)
    assert len(NOTES) == 1
    S._cdp_last["ts"] = now - 100                        # stale list: no read at all
    EVALS.clear()
    S.signed_out_check_once(now + 200)


def test_password_field_popup_resolves_host_and_dedupes_with_reply():
    reset()
    call("POST", "/panels/meta/open", {"tab_id": 31, "name": "katana"})
    # The extension reports the group's first tab (task tab 32); host is 31.
    got = call("POST", "/panels/password-field", {"tab_id": 32, "tab_ids": [32, 31], "group_id": 5,
                                                   "host": "www.app.katanamrp.com"})
    settle()
    assert got["events"] == 1 and NOTES == [("katana needs you to sign in to app.katanamrp.com.", 31, False)]
    call("POST", "/panels/password-field", {"tab_id": 32, "tab_ids": [32, 31], "host": "app.katanamrp.com"})
    finished_reply(31, "I can't sign in to Katana.")
    settle(2, timeout=0.3)
    assert len(NOTES) == 1  # one sign-in popup per panel per 10 min, whichever came first


def test_popup_answer_types_exact_line_into_pane():
    pasted = []
    real = S._paste_into_pane
    S._paste_into_pane = lambda pane, text, **k: pasted.append((pane, text)) or (True, "ok")
    try:
        got = call("POST", "/popup/answer", {"pane": "%20", "button": "Done",
                                              "text": "Unlock 1Password in the bridge Chrome"})
        end = time.time() + 2
        while not pasted and time.time() < end:
            time.sleep(0.02)
        assert got["ok"] and pasted == [("%20", '[popup] user answered "Done" to: Unlock 1Password in the bridge Chrome')]
        pasted.clear()
        call("POST", "/popup/answer", {"pane": "%20", "auto": True, "text": "Solve the robot check on Slack"})
        end = time.time() + 2
        while not pasted and time.time() < end:
            time.sleep(0.02)
        assert pasted == [("%20", "[popup] auto-done: Solve the robot check on Slack")]
        for bad in ({"pane": "20", "button": "x"}, {"pane": "%20; rm", "button": "x"}, {"pane": "%20", "button": ""}):
            try:
                call("POST", "/popup/answer", bad)
                assert False, bad
            except urllib.error.HTTPError as e:
                assert e.code == 400
    finally:
        S._paste_into_pane = real


def test_a8_login_success_resumes_the_agent_without_popup():
    reset()
    fake_login(0)
    try:
        finished_reply(41, "I can't sign in to Katana, I need you.", pane="%9")
        wait_logins_done()
        assert LOGIN_CALLS.read_text().split("\n")[:-1] == ["41"]
        r = resumes()
        assert len(r) == 1 and r[0]["tab_id"] == 41 and r[0]["from_pane"] == "%9" and r[0]["mode"] == "sidepanel"
        assert NOTES == []
    finally:
        S.LOGIN_SCRIPT = Path(TMP) / "no-bridge-login"


def test_a8_login_needs_user_cli_popup_only():
    reset()
    fake_login(1)
    try:
        finished_reply(42, "I can't sign in to Katana.")
        wait_logins_done()
        assert resumes() == [] and NOTES == []   # exit 1: the CLI already showed the popup
    finally:
        S.LOGIN_SCRIPT = Path(TMP) / "no-bridge-login"


def test_a8_setup_failure_without_page_server_popup():
    reset()
    call("POST", "/panels/meta/open", {"tab_id": 43, "name": "katana"})
    fake_login(2, host="")
    try:
        finished_reply(43, "I can't sign in to Katana.")
        wait_logins_done()
        settle()
        assert resumes() == [] and NOTES == [("katana needs you to sign in to Katana.", 43, False)]
        reset()
        fake_login(2, host="app.katanamrp.com")   # page found: the CLI showed it
        finished_reply(44, "I can't sign in to Katana.")
        wait_logins_done()
        assert NOTES == []
    finally:
        S.LOGIN_SCRIPT = Path(TMP) / "no-bridge-login"


def test_a8_never_two_logins_for_one_tab():
    reset()
    fake_login(0, sleep=1)
    try:
        finished_reply(45, "I can't sign in to Katana.")
        time.sleep(0.2)
        finished_reply(45, "I can't sign in to Katana.")
        finished_reply(46, "I can't sign in to Shopify.")   # another tab runs in parallel
        wait_logins_done(5)
        calls = sorted(LOGIN_CALLS.read_text().split("\n")[:-1])
        assert calls == ["45", "46"], calls
        assert sorted(r["tab_id"] for r in resumes()) == [45, 46]
    finally:
        S.LOGIN_SCRIPT = Path(TMP) / "no-bridge-login"


def test_a8_login_reply_holds_off_password_field_popup():
    reset()
    fake_login(1)
    try:
        finished_reply(47, "I can't sign in to Katana.")
        wait_logins_done()
        got = call("POST", "/panels/password-field", {"tab_id": 47, "host": "app.katanamrp.com"})
        assert got["events"] == 0 and NOTES == []
    finally:
        S.LOGIN_SCRIPT = Path(TMP) / "no-bridge-login"


def test_rule_login_popup_opens_the_page_with_the_field():
    reset()
    call("POST", "/panels/meta/open", {"tab_id": 51, "name": "katana"})
    call("POST", "/panels/password-field", {"tab_id": 51, "host": "app.katanamrp.com",
                                            "target_id": "5945539eb6d452c2a70558d423862116"})
    settle()
    assert NOTES == [("katana needs you to sign in to app.katanamrp.com.", "5945539EB6D452C2A70558D423862116", False)]


def test_rule_reply_login_popup_opens_the_groups_active_page():
    reset()
    PAGES[52] = "AAAABBBBCCCCDDDDEEEEFFFF00001111"
    try:
        finished_reply(52, "I can't sign in to Katana.")   # no CLI here: fallback popup
        settle()
        assert NOTES[0][1] == "AAAABBBBCCCCDDDDEEEEFFFF00001111"
    finally:
        PAGES.clear()
    reset()
    finished_reply(53, "I can't sign in to Katana.")   # page unknown: the panel's tab
    settle()
    assert NOTES[0][1] == 53


def test_prompt_seen_in_frame_while_title_says_done():
    # Live 2026-10-25: "Allow Claude to use <site>" with the group title ✅.
    reset()
    call("POST", "/panels/meta/open", {"tab_id": 61, "name": "g7-prompt", "owner_pane": "%9"})
    targets = [{"id": "P61", "url": f"chrome-extension://{EXT}/sidepanel.html?tabId=61"},
               {"id": "F61", "parentId": "P61", "url": "https://claude.ai/cic/task/cse_x"}]
    EVALS["F61"] = True
    now = time.time()
    S._cdp_last.update({"ts": now, "targets": targets, "host": ("127.0.0.1", 9334)})
    S.prompt_check_once(now)
    assert S.prompt_dom == {61: True} and NOTES == []          # first sighting: debounce
    S._cdp_last["ts"] = now + 6
    S.prompt_check_once(now + 6)
    settle()
    assert NOTES == [("g7-prompt is waiting for your OK.", 61, False)]
    EVALS["F61"] = False
    S._cdp_last["ts"] = now + 9
    S.prompt_check_once(now + 9)
    assert S.prompt_dom == {61: False}


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    SRV.shutdown()
    shutil.rmtree(TMP)
