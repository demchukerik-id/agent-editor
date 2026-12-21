# Browser speed bench: how fast a model works in a web page, timed by the page itself (its own clock) and split into
# waiting for the model and running tools. Lanes: desktop (the desktop MCP tools in a Chrome window with its own profile)
# and editor (agent-browser, a background tab of Agent Editor's browser). Tasks, all on a local page, checked by the server:
#   react  a button appears at a random moment after the agent started; ms from its appearance to the click
#   form   29 fields, values listed on the same page; every value must be right
#   shop   find a product through a category page, set quantity 2, add to the cart
# The desktop lane waits until the user has not touched the PC for --idle seconds, and marks a run "interrupted" when the
# user's input ended a takeover. Usage: python3 browser_speed.py <DesktopAgent.exe> --lane desktop|editor --out F.json
#        [--tasks react,form,shop] [--runs 3] [--model claude-sonnet-5-5] [--port N] [--idle 30] [--lean]
import argparse, json, os, queue, random, re, subprocess, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
ap = argparse.ArgumentParser(); ap.add_argument("exe"); ap.add_argument("--lane", required=True); ap.add_argument("--out", required=True); ap.add_argument("--tasks", default="react,form,shop")
ap.add_argument("--runs", type=int, default=3); ap.add_argument("--model", default="claude-sonnet-5-5"); ap.add_argument("--port", type=int, default=0); ap.add_argument("--idle", type=int, default=30); ap.add_argument("--lean", action="store_true", help="desktop lane through scripts/desktop-fast.sh")
A = ap.parse_args(); E = A.exe; PORT = A.port or (8811 if A.lane == "desktop" else 8812)
FIRST = "Ada Noel Iris Omar Lena Hugo Mira Theo Nina Egon Ruth Ivan Vera Otto Cleo Finn Dora Emil Rosa Karl Edda Jona Lars Tess Milo Anke Bela Gwen Yuri".split()
F = {"data": [], "go": threading.Event(), "events": [], "lock": threading.Lock(), "run": 0}
CSS = "<style>body{font:16px sans-serif;margin:24px;max-width:1150px}label{display:inline-block;width:270px;margin:3px 8px}input{width:120px}td{padding:1px 14px 1px 0}button{font-size:17px;padding:8px 18px}.c{columns:3}</style>"
JS = "<script>const T0=performance.now(),RUN=%d;function ev(k,d){return fetch('/ev',{method:'POST',keepalive:true,body:JSON.stringify({run:RUN,k,at:performance.timeOrigin+performance.now(),d})})}ev('load',location.pathname)</script>"
def page(path):
    j = JS % F["run"]
    if path == "/react": return "<title>Bench react</title>" + CSS + j + "<h1>Reaction test</h1><p id=s>Wait for the button.</p><div id=b style='margin-top:60px'></div><script>fetch('/go').then(()=>{const b=document.createElement('button');b.textContent='GO';const t=performance.now();b.onclick=()=>{ev('done',{ms:performance.now()-t});b.remove();s.textContent='Clicked. Finished.'};document.getElementById('b').append(b);ev('shown')})</script>"
    if path == "/form":
        rows = "".join(f"<div>{i+1}. {n}: {v}</div>" for i, (n, v) in enumerate(F["data"])); f = "".join(f"<label>{n} <input name='{n}' aria-label='{n}' oninput=\"if(!window.st){{st=1;ev('first')}}\"></label>" for n, _ in F["data"])
        return "<title>Bench form</title>" + CSS + j + f"<h1>Order numbers</h1><div class=c>{rows}</div><h2>Enter each number</h2><form id=f onsubmit=\"event.preventDefault();ev('done',Object.fromEntries(new FormData(f)));document.body.innerHTML='<h1>Saved. Finished.</h1>'\">{f}<p><button>Save</button></p></form>"
    if path == "/shop": return "<title>Bench shop</title>" + CSS + j + "<h1>Shop</h1><ul>" + "".join(f"<li><a href='/shop/{c}'>{c}</a></li>" for c in ("Lamps", "Mugs", "Chairs", "Clocks")) + "</ul>"
    if path == "/shop/Mugs": return "<title>Bench mugs</title>" + CSS + j + "<h1>Mugs</h1><ul>" + "".join(f"<li><a href='/item/{n}'>{n}</a> ${p}</li>" for n, p in (("Red mug", 7), ("Blue tall mug", 14), ("Blue small mug", 9), ("Green mug", 6), ("Blue travel mug", 19))) + "</ul>"
    if path.startswith("/shop/"): return "<title>Bench shop</title>" + CSS + j + "<h1>Nothing here today</h1><a href='/shop'>Back</a>"
    if path.startswith("/item/"):
        n = path[6:].replace("%20", " "); return "<title>Bench item</title>" + CSS + j + f"<h1>{n}</h1><label>Quantity <input id=q aria-label=Quantity type=number value=1></label><button onclick=\"ev('done',{{item:'{n}',q:q.value}});document.body.innerHTML='<h1>In the cart. Finished.</h1>'\">Add to cart</button>"
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def out(self, b, t="text/html; charset=utf-8", code=200):
        b = b.encode(); self.send_response(code); self.send_header("content-type", t); self.send_header("content-length", str(len(b))); self.send_header("cache-control", "no-store"); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path == "/go": F["go"].wait(200); return self.out("go", "text/plain")
        p = page(self.path); self.out(p or "?", code=200 if p else 404)
    def do_POST(self):
        e = json.loads(self.rfile.read(int(self.headers["content-length"]))); e["srv"] = time.monotonic()
        with F["lock"]: F["events"].append(e)
        self.out("ok", "text/plain")
srv = ThreadingHTTPServer(("127.0.0.1", PORT), H); srv.daemon_threads = True; threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{PORT}"
sh = lambda *a, **k: subprocess.run(a, capture_output=True, text=True, encoding="utf-8", **k).stdout.strip()
def client(m, p): 
    try: return json.loads(subprocess.run([E, "client"], input=json.dumps({"id": 1, "agent": "Speed bench", "method": m, "params": p}) + "\n", capture_output=True, text=True, timeout=30).stdout).get("result", {})
    except Exception: return {}
LAD = os.path.dirname(os.path.dirname(os.path.dirname(E))); ALOG = LAD + "/desktop-agent/actions.log"
alog = lambda: open(ALOG, encoding="utf-8", errors="replace").read().splitlines() if os.path.exists(ALOG) else []
win = lambda p: sh("wslpath", "-w", p)

def open_page(path):
    if A.lane == "editor": return sh("agent-browser", "open", URL + path, "--full").split()[-1]
    prof = LAD + "/desktop-agent/bench-profile"; os.makedirs(prof, exist_ok=True)
    pid = sh(E, "spawn", r"C:\Program Files\Google\Chrome\Application\chrome.exe", '--user-data-dir="%s" --no-first-run --no-default-browser-check --new-window "%s"' % (win(prof), URL + path)).split()[0]
    for _ in range(40):
        time.sleep(0.4); w = [x for x in json.loads(sh(E, "call", json.dumps({"id": 1, "method": "list_windows", "params": {"app_name": "chrome"}})))["result"]["windows"] if x["window_title"].startswith("Bench ")]
        if w: break
    sh(E, "place", w[0]["window_id"], "420", "80", "1350", "920"); return (w[0]["window_id"], pid)
def close_page(h):
    if A.lane == "editor": sh("agent-browser", "close", h)
    else: subprocess.run(["taskkill.exe", "/PID", h[1], "/T", "/F"], capture_output=True)
PRE = {"desktop": "Use the desktop MCP tools (mcp__desktop__*) for this task on the user's Windows PC. Be fast: do the whole task in as few calls as you can. Put steps that belong together into ONE computer batch that ends with a single settled picture, and use wait inside a batch instead of pausing between calls. When a reply says a step is not possible in the background, start a takeover for it and end it right after. The page is open in the Chrome window with id %s. ",
       "editor": "Use only the agent-browser command (agent-browser read <tab>, click <tab> <number>, type <tab> <number> \"text\", wait <tab> \"text\", eval <tab> \"js\"; run agent-browser --help if needed) for this task. Be fast: do the whole task in as few calls as you can. The page is open in tab %s. "}[A.lane]
ASK = {"react": "A button named GO will appear on the page at an unknown moment in the next half minute. Click it as soon as it appears.",
       "form": "The page lists 29 names with an order number each. Enter every number in the field with the same name, then press Save.",
       "shop": "In this shop, find the cheapest blue mug, set the quantity to 2 and add it to the cart."}
def drive(prompt):
    t = {"spawn": time.monotonic(), "ready": None, "steps": [], "cost": 0, "failed": 0, "answer": ""}; opened = {}
    fast = [os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))) + "/scripts/desktop-fast.sh", prompt, "--output-format", "stream-json", "--verbose"]
    pr = subprocess.Popen(fast if A.lean else ["claude", "-p", prompt, "--model", A.model, "--allowedTools", "mcp__desktop" if A.lane == "desktop" else "Bash(agent-browser:*)", "--output-format", "stream-json", "--verbose"],
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, text=True, cwd="/tmp", env=dict(os.environ, AGENT_NAME="Speed bench", MODEL=A.model, DESKTOP_AGENT_EXE=E))
    k = threading.Timer(300, pr.kill); k.start()
    for line in pr.stdout:
        now = time.monotonic()
        try: j = json.loads(line)
        except Exception: continue
        if j.get("type") == "system" and j.get("subtype") == "init": t["ready"] = now; t["model"] = j.get("model")
        for c in (j.get("message") or {}).get("content") or [] if isinstance(j.get("message"), dict) else []:
            if not isinstance(c, dict): continue
            if c.get("type") == "tool_use":
                opened[c["id"]] = now; t["steps"].append({"id": c["id"], "tool": c["name"].replace("mcp__desktop__", ""), "input": json.dumps(c["input"])[:300], "start": now})
                if len(opened) == 1: threading.Timer(random.uniform(8, 16), F["go"].set).start()
            if c.get("type") == "tool_result" and c.get("tool_use_id") in opened:
                s = next(x for x in t["steps"] if x["id"] == c["tool_use_id"]); s["ms"] = round((now - s["start"]) * 1000); body = json.dumps(c.get("content")); t["failed"] += bool(c.get("is_error"))
                s["reply"] = re.sub(r"[A-Za-z0-9+/=]{200,}", "<picture>", body)[:300]
        if j.get("type") == "result": t["end"] = now; t["cost"] = float(j.get("total_cost_usd") or 0); t["answer"] = (j.get("result") or "")[-250:]
    k.cancel(); t.setdefault("end", time.monotonic()); t["ready"] = t["ready"] or t["spawn"]; return t
def right(task, d):
    if task == "form": return sum(d.get(n) == v for n, v in F["data"]), 29
    if task == "shop": return int(d.get("item") == "Blue small mug" and str(d.get("q")) == "2"), 1
    return 1, 1
rows = []
for n in range(A.runs):
    for task in A.tasks.split(","):
        if A.lane == "desktop":
            while int(sh(E, "idle")) < A.idle * 1000 or client("takeover_status", {}).get("active"): time.sleep(2)
        with F["lock"]: F["events"].clear(); F["run"] += 1; F["go"].clear()
        F["data"] = [(x, str(random.randint(10000, 99999))) for x in FIRST]
        h = open_page("/" + task); a0 = len(alog()); t = drive(PRE % (h if A.lane == "editor" else h[0]) + ASK[task] + " End with one line starting with RESULT: "); time.sleep(0.4); close_page(h)
        ev = [e for e in F["events"] if e["run"] == F["run"]]; done = next((e for e in ev if e["k"] == "done"), None); g, of = right(task, done["d"]) if done else (0, 29 if task == "form" else 1)
        tool, at = 0, 0
        for x in sorted(t["steps"], key=lambda x: x["start"]): e = x["start"] + x.get("ms", 0) / 1000; tool += max(0, e - max(at, x["start"])); at = max(at, e)   # calls can overlap
        whole = t["end"] - t["ready"]; inter = A.lane == "desktop" and any("takeover_end" in l and "user" in l.split("takeover_end")[-1] for l in alog()[a0:])
        r = {"lane": A.lane, "task": task, "run": n + 1, "ok": g == of, "right": f"{g}/{of}", "interrupted": inter, "done_s": round(done["srv"] - t["ready"], 1) if done else None, "whole_s": round(whole, 1), "startup_s": round(t["ready"] - t["spawn"], 1),
             "react_ms": round(done["d"]["ms"]) if done and task == "react" else None, "calls": len(t["steps"]), "failed": t["failed"], "tool_s": round(tool, 1), "model_s": round(whole - tool, 1), "cost": round(t["cost"], 3), "model": t.get("model"), "answer": t["answer"], "load": os.getloadavg()[0],
             "steps": [{k: (round(v - t["ready"], 2) if k == "start" else v) for k, v in s.items() if k != "id"} for s in t["steps"]]}
        rows.append(r); json.dump(rows, open(A.out, "w"), indent=1); print({k: r[k] for k in r if k not in ("steps", "answer", "model")}, flush=True)
