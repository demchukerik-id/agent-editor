"""Open each Claude for Chrome panel menu read-only, list its items, screenshot it, close it with Escape."""
import base64, json, sys, time
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import cdp_util as u

CFC = "fcoeoabgfenejglbffodgkkbkcdhcgfn"
frame = next(t for t in u.targets() if "claude.ai/cic" in t["url"])
panel = next(t for t in u.targets() if CFC in t["url"] and "sidepanel.html" in t["url"])
c, pc = u.client(frame), u.client(panel)

def shot(name):
    d = pc.send_command("Page.captureScreenshot", {"format": "png"}).get("result", {}).get("data")
    if d:
        open(f"/tmp/claude-1000/cfc-{name}.png", "wb").write(base64.b64decode(d))

def press(label):
    return u.ev(c, f"""(()=>{{const b=[...document.querySelectorAll('button')].find(e=>(e.getAttribute('aria-label')||'').startsWith({json.dumps(label)}));
      if(!b) return 'missing';
      for (const t of ['pointerdown','mousedown','pointerup','mouseup','click']) b.dispatchEvent(new PointerEvent(t,{{bubbles:true,cancelable:true,pointerType:'mouse',button:0}}));
      return 'ok'}})()""")

def items():
    return u.ev(c, """JSON.stringify([...document.querySelectorAll('[role=menu] *,[role=dialog] *,[role=listbox] *,[data-radix-popper-content-wrapper] *')].filter(e=>e.children.length===0&&e.innerText&&e.innerText.trim()).map(e=>e.innerText.trim()).filter((v,i,a)=>a.indexOf(v)===i).slice(0,60))""")

shot("main")
for label, name in [("Menu", "menu"), ("Recent tasks", "recent"), ("Add files", "attach"), ("Automatically approve", "approve"),
                    ("Model:", "model"), ("Settings", "settings")]:
    print(label, press(label))
    time.sleep(1.2)
    print("  items:", items())
    shot(name)
    c.send_command("Input.dispatchKeyEvent", {"type": "keyDown", "key": "Escape", "code": "Escape", "windowsVirtualKeyCode": 27})
    c.send_command("Input.dispatchKeyEvent", {"type": "keyUp", "key": "Escape", "code": "Escape", "windowsVirtualKeyCode": 27})
    time.sleep(0.6)
c.close(); pc.close()
