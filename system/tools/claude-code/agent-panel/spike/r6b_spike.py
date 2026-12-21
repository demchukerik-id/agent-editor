"""Spike R6b: side panel open from an extension PAGE (tab) with CDP userGesture, then with a trusted CDP click."""
import subprocess, sys, time
sys.path.insert(0, "/home/demch/agent-editor/tools/bridge/daemon")
import cdp
EXT = "fcoeoabgfenejglbffodgkkbkcdhcgfn"
G = subprocess.run(["sh", "-c", "ip route show default | awk '{print $3}'"], capture_output=True, text=True).stdout.strip()
fix = lambda u: u.replace("127.0.0.1:9333", f"{G}:9334")
b = cdp.CDPClient(fix(cdp.get_version(G, 9334)["webSocketDebuggerUrl"])); b.connect()
site = b.send_command("Target.createTarget", {"url": "https://example.com/?vega-spike", "background": True})["result"]["targetId"]
page = b.send_command("Target.createTarget", {"url": f"chrome-extension://{EXT}/offscreen.html?vega", "background": True})["result"]["targetId"]
time.sleep(2)
t = next(x for x in cdp.list_targets(G, 9334) if x["id"] == page)
c = cdp.CDPClient(fix(t["webSocketDebuggerUrl"])); c.connect()
q = "(async()=>{const [t]=await chrome.tabs.query({url:'https://example.com/?vega-spike'});try{await chrome.sidePanel.setOptions({tabId:t.id,path:'sidepanel.html',enabled:true});await chrome.sidePanel.open({tabId:t.id});await new Promise(r=>setTimeout(r,1500));const o=await chrome.sidePanel.getOptions({tabId:t.id});return 'opened '+JSON.stringify(o)}catch(e){return 'error: '+e.message}})()"
r = c.send_command("Runtime.evaluate", {"expression": q, "awaitPromise": True, "userGesture": True, "returnByValue": True})
print("page evaluate userGesture ->", r.get("result", {}).get("result", {}).get("value", r))
# trusted click: a button that calls open on click
c.send_command("Runtime.evaluate", {"expression": "window.__r='none';const bt=document.createElement('button');bt.style='position:fixed;left:0;top:0;width:200px;height:100px';bt.onclick=()=>chrome.tabs.query({url:'https://example.com/?vega-spike'}).then(([t])=>chrome.sidePanel.open({tabId:t.id})).then(()=>window.__r='opened',e=>window.__r='error: '+e.message);document.body.appendChild(bt);1"})
for typ in ("mousePressed", "mouseReleased"):
    c.send_command("Input.dispatchMouseEvent", {"type": typ, "x": 50, "y": 50, "button": "left", "clickCount": 1})
time.sleep(1.5)
print("trusted click ->", c.send_command("Runtime.evaluate", {"expression": "window.__r", "returnByValue": True})["result"]["result"]["value"])
c.close()
for x in (page, site): b.send_command("Target.closeTarget", {"targetId": x})
b.close(); print("closed throwaway tabs")
