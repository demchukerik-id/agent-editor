"""Show an agent's side panel with no key press (R6).

Chrome opens a side panel only on a user gesture. A gesture given over CDP counts in one of
our extension's pages (not in its service worker), so: open sidepanel.html?opener=1 in a
background tab, call chrome.sidePanel.open there with userGesture, close that tab.
Uses the bridge's CDP client and the Windows forwarder on the WSL gateway (port 9334).
"""
import subprocess
import sys
import time

sys.path.insert(0, "/home/demch/agent-editor/tools/bridge/daemon")
import cdp  # noqa: E402


def _gateway() -> str:
    out = subprocess.run(["ip", "route", "show", "default"], capture_output=True, text=True).stdout.split()
    return out[2] if len(out) > 2 else "127.0.0.1"


def open_panel(ext_id: str, tab_id: int, port: int = 9334) -> str:
    """Try twice: right after an extension reload the first opener page can miss the call."""
    r = _open_once(ext_id, tab_id, port)
    if r != "opened":
        time.sleep(1)
        r = _open_once(ext_id, tab_id, port)
    return r


def _open_once(ext_id: str, tab_id: int, port: int) -> str:
    g = _gateway()
    fix = lambda u: u.replace("127.0.0.1:9333", f"{g}:{port}")  # noqa: E731
    targets = cdp.list_targets(g, port)
    sw = next((t for t in targets if t["type"] == "service_worker" and ext_id in t["url"]), None)
    if not sw:
        return "error: agent-panel extension not found in the bridge Chrome"

    def ev(target, expr, gesture=False):
        c = cdp.CDPClient(fix(target["webSocketDebuggerUrl"]))
        c.connect()
        try:
            r = c.send_command("Runtime.evaluate", {"expression": expr, "awaitPromise": True,
                                                    "userGesture": gesture, "returnByValue": True}, timeout=15)
            return r.get("result", {}).get("result", {}).get("value")
        except ConnectionError:
            return None
        finally:
            c.close()

    page_tab = ev(sw, "chrome.tabs.create({url: chrome.runtime.getURL('sidepanel.html?opener=1'), active: false}).then(t => t.id)")
    page = None
    for _ in range(20):
        page = next((t for t in cdp.list_targets(g, port) if ext_id in t["url"] and "opener=1" in t["url"]), None)
        if page:
            break
        time.sleep(0.1)
    if not page:
        return "error: opener page did not load"
    result = ev(page, f"chrome.sidePanel.open({{tabId: {int(tab_id)}}}).then(() => 'opened', e => 'error: ' + e.message)", gesture=True)
    ev(sw, f"chrome.tabs.remove({int(page_tab)})")
    return result or "error: no answer"
