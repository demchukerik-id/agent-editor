"""Real-time step test for a built explainer figure. Runs under Windows python.exe (see test-steps.sh).

Needs the figure to follow the template contract: window.__st with .t and .phase, a story box with
.story .pip (one per step, current one has class "cur") and .story h2, start button with class "act",
.zwrap around #fig, and <html data-errors> set by the engine on any error.
"""
import argparse, base64, json, os, subprocess, sys, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from cdp import CDPClient

CH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
PORT = 9557   # not 9222 (svchost), 9333/9334 (bridge Chrome and forwarder)

a = argparse.ArgumentParser()
a.add_argument("--url", required=True); a.add_argument("--prof", required=True); a.add_argument("--shots", required=True)
a.add_argument("--start", default="Send"); a.add_argument("--hold", type=float, default=10)   # seconds, longer than the longest step
o = a.parse_args()

p = subprocess.Popen([CH, "--headless=new", "--disable-gpu", f"--remote-debugging-port={PORT}", f"--user-data-dir={o.prof}",
                      "--window-size=900,1150", o.url])
fails = []
try:
    t = None
    for _ in range(80):
        try:
            t = [x for x in json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json/list")) if x["type"] == "page"]
            if t: break
        except Exception: pass
        time.sleep(.25)
    c = CDPClient(t[0]["webSocketDebuggerUrl"]); c.connect()
    # send_command returns the whole CDP message: the value is at ["result"]["result"]["value"]
    E = lambda e: c.send_command("Runtime.evaluate", {"expression": e, "returnByValue": True}).get("result", {}).get("result", {}).get("value")
    shot = lambda name: open(os.path.join(o.shots, name), "wb").write(base64.b64decode(c.send_command("Page.captureScreenshot", {"format": "png"})["result"]["data"]))
    S = ("JSON.stringify({t:+(window.__st&&__st.t||0).toFixed(2),phase:window.__st&&__st.phase,"
         "cur:[...document.querySelectorAll('.story .pip')].findIndex(p=>p.classList.contains('cur'))+1,"
         "title:(document.querySelector('.story h2')||{}).textContent,err:document.documentElement.dataset.errors||''})")
    rd = lambda: json.loads(E(S))
    time.sleep(1.5)
    n = E("document.querySelectorAll('.story .pip').length") or 0
    if not n: fails.append("no .story .pip found")
    ok = E(f"(b=>b?(b.click(),true):false)([...document.querySelectorAll('.act')].find(b=>b.textContent.trim().startsWith({json.dumps(o.start)})))")
    if not ok: fails.append(f"no start button starting with {o.start!r}")
    time.sleep(o.hold); s = rd(); print("start", s, flush=True); shot("step-start.png")
    if s["cur"] != 1: fails.append(f"start: current pip {s['cur']}, want 1")
    order = list(range(2, n + 1)) + ([3, 1] if n >= 3 else [])
    for k in order:
        E(f"document.querySelectorAll('.story .pip')[{k-1}].click()")
        time.sleep(o.hold); s1 = rd(); time.sleep(2); s2 = rd()   # --hold must exceed the longest step
        print(f"pip {k}", s2, flush=True); shot(f"step-{k:02d}.png")
        if s2["cur"] != k: fails.append(f"pip {k}: current pip {s2['cur']}")
        if s1["t"] != s2["t"]: fails.append(f"pip {k}: not holding, t {s1['t']} -> {s2['t']}")
        if s2["err"]: fails.append(f"pip {k}: errors {s2['err']}")
    z = E("""(()=>{const z=document.querySelector('.zwrap'),f=document.getElementById('fig');if(!z)return 'no .zwrap';
      const r=z.getBoundingClientRect();for(let i=0;i<4;i++)z.dispatchEvent(new WheelEvent('wheel',{deltaY:-100,clientX:r.left+r.width/2,clientY:r.top+r.height/2,bubbles:true,cancelable:true}));
      return f.style.transform||'none'})()""")
    print("wheel zoom:", z)
    if "scale" not in str(z): fails.append("plain mouse wheel does not zoom")
    c.close()
finally:
    p.kill()
print("FAIL\n  " + "\n  ".join(fails) if fails else "PASS")
sys.exit(1 if fails else 0)
