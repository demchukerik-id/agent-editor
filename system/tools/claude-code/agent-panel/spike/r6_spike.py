"""Spike R6: can an extension open its side panel when the call comes over CDP with userGesture?

Opens a throwaway tab, asks Claude for Chrome's service worker to open its panel on it,
reports the result, closes the tab. Uses the bridge's own CDP client.
"""
import json, subprocess, sys, time
sys.path.insert(0, "/home/demch/agent-editor/tools/bridge/daemon")
import cdp

G = subprocess.run(["sh", "-c", "ip route show default | awk '{print $3}'"], capture_output=True, text=True).stdout.strip()
targets = cdp.list_targets(G, 9334)
sw = next(t for t in targets if t["type"] == "service_worker" and "fcoeoabgfenejglbffodgkkbkcdhcgfn" in t["url"])
browser = cdp.get_version(G, 9334)["webSocketDebuggerUrl"].replace("127.0.0.1:9333", f"{G}:9334")
b = cdp.CDPClient(browser); b.connect()
tid = b.send_command("Target.createTarget", {"url": "https://example.com/?vega-spike", "background": True})["result"]["targetId"]
time.sleep(1)
c = cdp.CDPClient(sw["webSocketDebuggerUrl"].replace("127.0.0.1:9333", f"{G}:9334")); c.connect()
def ev(expr, gesture):
    r = c.send_command("Runtime.evaluate", {"expression": expr, "awaitPromise": True, "userGesture": gesture, "returnByValue": True})
    return r.get("result", {}).get("result", {}).get("value", r)
q = "(async()=>{const [t]=await chrome.tabs.query({url:'https://example.com/?vega-spike'});"
for g in (False, True):
    print("userGesture", g, "->", ev(q + "try{await chrome.sidePanel.open({tabId:t.id});return 'opened'}catch(e){return 'error: '+e.message}})()", g))
    time.sleep(1)
b.send_command("Target.closeTarget", {"targetId": tid})
c.close(); b.close()
print("closed throwaway tab")
