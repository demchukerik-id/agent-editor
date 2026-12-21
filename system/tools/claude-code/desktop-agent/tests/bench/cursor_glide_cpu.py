# M2: daemon CPU while the drawn cursor glides (percent of one core). A test Notepad is shown behind every window
# (never activated); the cursor glides between its text area and its status bar 6 times at calm speed.
# Waits for 30 s without user input first; removes the Notepad and the test approval after.
import subprocess, json, sys, time, os
E, POL = sys.argv[1], sys.argv[2]; SPEED = sys.argv[3] if len(sys.argv) > 3 else "calm"
def run(*a): return subprocess.run([E, *a], capture_output=True, text=True).stdout.strip()
def cpu(pid): return float(subprocess.run(["powershell.exe", "-NoProfile", "-Command", "(Get-Process -Id %d).TotalProcessorTime.TotalMilliseconds" % pid], capture_output=True, text=True).stdout.strip())
while int(run("idle")) < 30000: time.sleep(5)
had = open(POL).read() if os.path.exists(POL) else None
d = json.loads(had) if had else {}; d["notepad"] = "always"; json.dump(d, open(POL, "w"))
npid = int(run("spawn", "notepad.exe").split()[0]); time.sleep(1)
W = json.loads(run("call", '{"id":1,"method":"list_windows","params":{"app_name":"notepad"}}'))["result"]["windows"][0]["window_id"]
run("place", W, "1180", "560", "560", "380")
p = subprocess.Popen([E, 'client'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding='utf-8')
def call(m, params): p.stdin.write(json.dumps({"id": 1, "agent": "Kestrel", "method": m, "params": params}) + "\n"); p.stdin.flush(); return json.loads(p.stdout.readline())
dpid = call("ping", {})["result"]["pid"]; call("set_speed", {"speed": SPEED})
s = call("get_window_state", {"window_id": W})["result"]
lines = s["elements"].split("\n"); num = lambda l: int(l.strip()[1:l.strip().index("]")])
doc = num(next(l for l in lines if "Document" in l)); pane = num(next(l for l in lines if "StatusBar.Pane1" in l))
c0 = cpu(dpid); t0 = time.time()
for k in range(6):
    s = call("get_window_state", {"window_id": W, "max_elements": 40})["result"]
    call("act", {"window_id": W, "snapshot_id": s["snapshot_id"], "actions": [{"op": "scroll", "element": pane if k % 2 == 0 else doc, "value": "down"}]})
dt = (time.time() - t0) * 1000; dc = cpu(dpid) - c0
print("%.1f" % (dc / dt * 100)); print("cpu %d ms over %d ms" % (dc, dt), file=sys.stderr)
call("set_speed", {"speed": "fast"}); p.stdin.close()
subprocess.run(["taskkill.exe", "/PID", str(npid), "/F"], capture_output=True)
if had is None: os.remove(POL)
else: open(POL, "w").write(had)
