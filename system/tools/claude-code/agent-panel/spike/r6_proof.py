"""Proof for R6: open the side panel on a throwaway foreground tab with no key press, screenshot the panel target, close."""
import base64, subprocess, sys, time
sys.path.insert(0, "/home/demch/agent-editor/tools/bridge/daemon")
import cdp
EXT = "fcoeoabgfenejglbffodgkkbkcdhcgfn"
G = subprocess.run(["sh", "-c", "ip route show default | awk '{print $3}'"], capture_output=True, text=True).stdout.strip()
fix = lambda u: u.replace("127.0.0.1:9333", f"{G}:9334")
b = cdp.CDPClient(fix(cdp.get_version(G, 9334)["webSocketDebuggerUrl"])); b.connect()
before = {t["id"] for t in cdp.list_targets(G, 9334)}
site = b.send_command("Target.createTarget", {"url": "https://example.com/?vega-proof"})["result"]["targetId"]
page = b.send_command("Target.createTarget", {"url": f"chrome-extension://{EXT}/offscreen.html?vega", "background": True})["result"]["targetId"]
time.sleep(2)
t = next(x for x in cdp.list_targets(G, 9334) if x["id"] == page)
c = cdp.CDPClient(fix(t["webSocketDebuggerUrl"])); c.connect()
q = "(async()=>{const [t]=await chrome.tabs.query({url:'https://example.com/?vega-proof'});await chrome.sidePanel.setOptions({tabId:t.id,path:'sidepanel.html',enabled:true});await chrome.sidePanel.open({tabId:t.id});return 'opened'})()"
print(c.send_command("Runtime.evaluate", {"expression": q, "awaitPromise": True, "userGesture": True, "returnByValue": True})["result"]["result"].get("value"))
c.close(); b.send_command("Target.closeTarget", {"targetId": page})
time.sleep(4)
new = [x for x in cdp.list_targets(G, 9334) if x["id"] not in before and "sidepanel" in x["url"]]
print("new side panel targets:", [x["url"][:70] for x in new])
if new:
    p = cdp.CDPClient(fix(new[0]["webSocketDebuggerUrl"])); p.connect()
    img = p.send_command("Page.captureScreenshot", {"format": "png"})["result"]["data"]
    open(sys.argv[1], "wb").write(base64.b64decode(img)); p.close(); print("saved", sys.argv[1])
b.send_command("Target.closeTarget", {"targetId": site}); b.close(); print("closed throwaway tab")
