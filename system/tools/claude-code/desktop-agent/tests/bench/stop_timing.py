# B8: how fast a running batch stops. Starts a test Notepad (minimized, not activated), runs 10 x wait_ms 500,
# calls stop from a second client after 1 s and prints the ms from stop to the act returning "stopped".
# Restarts the daemon at the end so the stop does not stay on. Waits for 30 s without user input first.
import subprocess, json, sys, time, threading, os
E = sys.argv[1]; POL = sys.argv[2]
def run(*a): return subprocess.run([E, *a], capture_output=True, text=True).stdout.strip()
while int(run("idle")) < 30000: time.sleep(5)
had = open(POL).read() if os.path.exists(POL) else None
d = json.loads(had) if had else {}; d["notepad"] = "always"; os.makedirs(os.path.dirname(POL), exist_ok=True); json.dump(d, open(POL, "w"))
pid = int(run("spawn", "notepad.exe").split()[0]); time.sleep(1)
W = json.loads(run("call", '{"id":1,"method":"list_windows","params":{"app_name":"notepad"}}'))["result"]["windows"][0]["window_id"]
def client(): return subprocess.Popen([E, 'client'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding='utf-8')
a = client()
def call(p, m, params): p.stdin.write(json.dumps({"id": 1, "agent": "Kestrel", "method": m, "params": params}) + "\n"); p.stdin.flush(); return json.loads(p.stdout.readline())
s = call(a, "get_window_state", {"window_id": W, "max_elements": 5})["result"]
res = {}
def batch(): res["r"] = call(a, "act", {"window_id": W, "snapshot_id": s["snapshot_id"], "actions": [{"op": "wait_ms", "value": "500"}] * 10}); res["t"] = time.time()
t = threading.Thread(target=batch); t.start(); time.sleep(1.0)
b = client(); t0 = time.time(); call(b, "stop", {}); t.join(20)
print("stop -> act returned in %d ms, status %s, steps run %d" % ((res["t"] - t0) * 1000, res["r"]["result"]["status"], len(res["r"]["result"]["steps"])))
a.stdin.close(); b.stdin.close(); subprocess.run(["taskkill.exe", "/IM", "DesktopAgent.exe", "/F"], capture_output=True); subprocess.run(["taskkill.exe", "/PID", str(pid), "/F"], capture_output=True)
if had is None: os.remove(POL)
else: open(POL, "w").write(had)
