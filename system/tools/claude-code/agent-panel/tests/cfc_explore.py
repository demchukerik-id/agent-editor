"""Read-only look at Claude for Chrome's side panel: open it on a throwaway tab, list its controls, screenshot."""
import base64, json, sys, time
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import cdp_util as u

CFC = "fcoeoabgfenejglbffodgkkbkcdhcgfn"
out = sys.argv[1]
sw = u.client(next(t for t in u.targets() if t["type"] == "service_worker" and CFC in t["url"]))
tab = u.ev(sw, "chrome.tabs.create({url:'https://example.com/?cfc-explore',active:true}).then(t=>t.id)")
page = u.ev(sw, f"chrome.tabs.create({{url:chrome.runtime.getURL('offscreen.html?vega'),active:false}}).then(t=>t.id)")
sw.close()
time.sleep(1.5)
p = u.client(next(t for t in u.targets() if CFC in t["url"] and "offscreen.html?vega" in t["url"]))
print(u.ev(p, f"chrome.sidePanel.setOptions({{tabId:{tab},path:'sidepanel.html',enabled:true}}).then(()=>chrome.sidePanel.open({{tabId:{tab}}})).then(()=>'opened',e=>e.message)", gesture=True))
try:
    u.ev(p, f"chrome.tabs.remove({page})")
except ConnectionError:
    pass
time.sleep(5)
frame = next(t for t in u.targets() if "claude.ai/cic" in t["url"])
c = u.client(frame)
ctrls = u.ev(c, """JSON.stringify([...document.querySelectorAll('button,[role=button],a,input,textarea,[role=menuitem],[role=switch],[contenteditable=true]')].filter(e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0}).map(e=>({tag:e.tagName.toLowerCase(),label:(e.getAttribute('aria-label')||e.title||e.innerText||e.placeholder||e.getAttribute('data-testid')||'').trim().slice(0,60),testid:e.getAttribute('data-testid'),x:Math.round(e.getBoundingClientRect().x),y:Math.round(e.getBoundingClientRect().y)})))""")
print(json.dumps(json.loads(ctrls), indent=0)[:4000])
open(out, "wb").write(base64.b64decode(c.send_command("Page.captureScreenshot", {"format": "png"})["result"]["data"]))
json.dump({"tab": tab, "frame": frame["id"]}, open("/tmp/claude-1000/cfc-explore.json", "w"))
c.close()
