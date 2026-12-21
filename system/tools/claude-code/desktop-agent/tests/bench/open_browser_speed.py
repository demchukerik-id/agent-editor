# How fast an agent opens the browser inside Agent Editor with the desktop tools. Outside check: ScreenChange.cs watches four
# points where the browser window appears, every 15 ms. Reset: a click on the browser's slot parks it again. Needs at least one parked browser and none open.
# Usage: python3 open_browser_speed.py <DesktopAgent.exe> --out F.json [--runs 3] [--lean] [--idle 10]
import argparse, json, os, re, subprocess, sys, threading, time
ap = argparse.ArgumentParser(); ap.add_argument("exe"); ap.add_argument("--out", required=True); ap.add_argument("--runs", type=int, default=3); ap.add_argument("--lean", action="store_true"); ap.add_argument("--idle", type=int, default=10); ap.add_argument("--model", default="claude-sonnet-5-5"); ap.add_argument("--state", action="store_true"); ap.add_argument("--park", action="store_true")
A = ap.parse_args(); E = A.exe; ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sh = lambda *a: subprocess.run(a, capture_output=True, text=True, encoding="utf-8").stdout.strip()
class C:
    def __init__(s): s.p = subprocess.Popen([E, "client"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8"); s.n = 0
    def __call__(s, m, **p): s.n += 1; s.p.stdin.write(json.dumps({"id": s.n, "agent": "Speed bench", "method": m, "params": p}) + "\n"); s.p.stdin.flush(); r = json.loads(s.p.stdout.readline()); return r.get("result") or r
c = C(); W = c("list_windows", app_name="agenteditor")["windows"][0]["window_id"]
def tree(): return c("get_window_state", window_id=W, max_elements=3000).get("elements", "")
def parked(t): m = re.search(r'"Browsers - (\d+) parked', t); return int(m.group(1)) if m else 0
SRV = os.environ.get("BENCH_SERVER", ROOT + "/server/index.mjs")
if A.state: t = tree(); print(parked(t)); sys.exit()
def click_slot(k):
    st = c("get_window_state", window_id=W, max_elements=3000); n = int(re.search(r'\[(\d+)\] Button "Browser %d:' % k, st["elements"])[1])
    c("act", window_id=W, snapshot_id=st["snapshot_id"], actions=[{"op": "invoke", "element": n}]); time.sleep(1.5)
def park(want):   # a click on a slot puts its browser back or takes it out; a wrong one is undone at once
    for k in (3, 2, 1):
        n = parked(tree())
        if n >= want: return True
        if 'Button "Browser %d: empty"' % k in tree(): continue
        click_slot(k)
        if parked(tree()) < n: click_slot(k)
    return parked(tree()) >= want
if A.park: park(int(os.environ.get("PARKED", 2))); print('parked:', parked(tree())); sys.exit()
PROBE = os.path.dirname(E) + "/bench-ScreenChange.exe"
if not os.path.exists(PROBE): subprocess.run(["/mnt/c/Windows/Microsoft.NET/Framework64/v4.0.30319/csc.exe", "/nologo", "/out:" + sh("wslpath", "-w", os.path.dirname(E)) + "\\bench-ScreenChange.exe", "/r:System.Drawing.dll", sh("wslpath", "-w", ROOT + "/tests/bench/ScreenChange.cs")], check=True)
rows = []; base = parked(tree())
if base < 1: sys.exit("needs a parked browser and none open")
lean = ["--strict-mcp-config", "--mcp-config", json.dumps({"mcpServers": {"desktop": {"type": "stdio", "command": "/usr/bin/node", "args": [SRV], "env": {"DESKTOP_AGENT_EXE": E, "DESKTOP_AGENT_PICTURES": os.path.dirname(os.path.dirname(os.path.dirname(E))) + "/desktop-agent/pictures"}}}}),
        "--setting-sources", "", "--disable-slash-commands", "--tools", "", "--effort", "low", "--system-prompt", "You operate the user's Windows PC with the desktop tools. Do exactly the task, in as few calls as possible, then answer in a few words."]
for n in range(A.runs):
    while int(sh(E, "idle")) < A.idle * 1000 or c("takeover_status").get("active"): time.sleep(1)
    before = parked(tree()); opened = [None]
    ps = subprocess.Popen([PROBE], stdout=subprocess.PIPE, stdin=subprocess.DEVNULL, text=True); ps.stdout.readline()   # "ready"
    def watch():
        if ps.stdout.readline().startswith("changed"): opened[0] = time.monotonic()
    t0 = time.monotonic(); th = threading.Thread(target=watch); th.start(); ready = first = None; calls = []; fails = 0; cost = 0; ans = ""
    p = subprocess.Popen(["claude", "-p", "Open the browser in Agent Editor, using the desktop tools.", "--model", A.model, "--allowedTools", "mcp__desktop", "--output-format", "stream-json", "--verbose"] + (lean if A.lean else []), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, text=True, cwd="/tmp", env=dict(os.environ, AGENT_NAME="Speed bench"))
    k = threading.Timer(150, p.kill); k.start()
    for l in p.stdout:
        try: j = json.loads(l)
        except Exception: continue
        if j.get("subtype") == "init" and not ready: ready = time.monotonic()
        for x in ((j.get("message") or {}).get("content") or []) if isinstance(j.get("message"), dict) else []:
            if isinstance(x, dict) and x.get("type") == "tool_use": calls.append([round(time.monotonic() - t0, 1), x["name"].replace("mcp__desktop__", ""), json.dumps(x["input"])[:200]])
            if isinstance(x, dict) and x.get("type") == "tool_result": fails += bool(x.get("is_error"))
        if j.get("type") == "result": cost = j.get("total_cost_usd") or 0; ans = (j.get("result") or "")[-160:]
    end = time.monotonic(); k.cancel(); time.sleep(0.5); ps.kill(); th.join()
    r = {"task": "open", "lean": A.lean, "run": n + 1, "ok": opened[0] is not None, "startup_s": round((ready or end) - t0, 1), "open_s": round(opened[0] - t0, 1) if opened[0] else None, "whole_s": round(end - t0, 1), "calls": len(calls), "failed": fails, "cost": round(cost, 3), "steps": calls, "answer": ans}
    rows.append(r); json.dump(rows, open(A.out, "w"), indent=1); print(r, flush=True)
    if opened[0]:   # park it again: the slot whose browser is out
        park(before)
        print("  parked again:", parked(tree()) == before, flush=True)
        if parked(tree()) != before: sys.exit("could not park the browser again; stopped so nothing of the user's is changed further")
