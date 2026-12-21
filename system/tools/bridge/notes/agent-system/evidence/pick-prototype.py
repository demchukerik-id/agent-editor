import sys, time, json
sys.path.insert(0, "~/agent-editor/tools/bridge/scripts")
import _panel_cdp as p
tid, want = sys.argv[1], sys.argv[2]
h = p.cdp_host()
def page():
    t=[z for z in p.targets(h) if z["id"]==tid][0]; return p.connect(h,t)
c = page()
def click(x,y):
    for typ in ("mouseMoved","mousePressed","mouseReleased"):
        c.send_command("Input.dispatchMouseEvent", {"type": typ, "x": x, "y": y, "button": "left" if typ!="mouseMoved" else "none", "clickCount": 1})
def menus(): return [z for z in p.targets(h) if "inline/menu/menu.html" in z["url"] and z.get("parentId")==tid]
xy = p.evaluate(c, '''(()=>{const vis=e=>{const b=e.getBoundingClientRect();return b.width>0&&b.height>0&&!e.disabled&&!e.readOnly};
const all=[...document.querySelectorAll("input")].filter(vis).filter(e=>!e.value);
const top=e=>{const b=e.getBoundingClientRect(); const el=document.elementFromPoint(b.x+b.width/2,b.y+b.height/2); return el===e||e.contains(el)||(el&&el.contains&&el.contains(e))}; const cand=all.filter(top); const e=cand.find(e=>/email|text|tel/.test(e.type)&&/user|mail|login|name|account/i.test(e.name+e.id+e.autocomplete+e.placeholder)) || cand.find(e=>e.type==="password") || cand.find(e=>/one-time-code/.test(e.autocomplete)||/otp|code|token/i.test(e.name+e.id));
if(!e) return null; document.activeElement&&document.activeElement.blur(); const b=e.getBoundingClientRect(); return [b.x+Math.min(40,b.width/3), b.y+b.height/2, e.type+":"+(e.name||e.id)]})()''')
print("field", xy)
if not xy: sys.exit(2)
t0=time.time(); n0=len(menus()); click(xy[0],xy[1])
m=None
for i in range(40):
    time.sleep(0.1); ms=menus()
    if ms: m=ms[-1]
    if m and (len(ms)>n0 or i>8): break
if not m: print("no menu"); sys.exit(3)
time.sleep(0.4)
mc=p.connect(h,m)
items=p.evaluate(mc,'[...document.querySelectorAll("li[role=menuitem]")].map(e=>{const b=e.getBoundingClientRect();return {t:e.innerText.trim().replace(/\\s+/g," "),x:b.x+b.width/2,y:b.y+b.height/2,w:b.width}}).filter(i=>i.w>0)')
mc.close()
print("items", [i["t"] for i in items], "menu after %.0f ms"%((time.time()-t0)*1000))
pick=[i for i in items if want.lower() in i["t"].lower()]
if not pick: print("no match"); sys.exit(4)
c.send_command("DOM.enable"); c.send_command("DOM.getDocument",{"depth":0})
own=c.send_command("DOM.getFrameOwner",{"frameId":m["id"]})["result"]
box=c.send_command("DOM.getBoxModel",{"backendNodeId":own["backendNodeId"]})["result"]["model"]["content"]
x=box[0]+pick[0]["x"]; y=box[1]+pick[0]["y"]
click(x,y); print("clicked", pick[0]["t"].split(" ")[0:3], "total %.0f ms"%((time.time()-t0)*1000))
c.close()
