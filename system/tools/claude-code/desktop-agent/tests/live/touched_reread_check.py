# verify:"touched" re-reads only the touched part: the diff still shows the new text, and the snapshot keeps the rest.
# Test Notepad (minimized, not activated), test-only approval, cleaned up. Waits for 30 s without user input.
import subprocess, json, sys, time, os
E, POL = sys.argv[1], sys.argv[2]
def run(*a): return subprocess.run([E, *a], capture_output=True, text=True).stdout.strip()
while int(run("idle")) < 30000: time.sleep(5)
had = open(POL).read() if os.path.exists(POL) else None
d = json.loads(had) if had else {}; d["notepad"] = "always"; json.dump(d, open(POL, "w"))
pid = int(run("spawn", "notepad.exe").split()[0]); time.sleep(1)
try:
    W = json.loads(run("call", '{"id":1,"method":"list_windows","params":{"app_name":"notepad"}}'))["result"]["windows"][0]["window_id"]
    p = subprocess.Popen([E, "client"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8")
    def call(m, a): p.stdin.write(json.dumps({"id": 1, "agent": "Test", "method": m, "params": a}) + "\n"); p.stdin.flush(); return json.loads(p.stdout.readline())["result"]
    s = call("get_window_state", {"window_id": W})
    doc = next(int(l.strip()[1:l.strip().index("]")]) for l in s["elements"].split("\n") if "Document" in l)
    r = call("act", {"window_id": W, "snapshot_id": s["snapshot_id"], "verify": "touched", "actions": [{"op": "set_value", "element": doc, "value": "touched-ok"}]})
    s2 = call("get_window_state", {"window_id": W})
    ok = r["status"] == "done" and 'touched-ok' in r["tree_diff"] and r["tree_diff"].count("\n") <= 3 and s2["element_count"] == s["element_count"]
    print(("PASS" if ok else "FAIL") + " touched: status %s, diff %r, elements %d/%d, timing %s" % (r["status"], r["tree_diff"][:120], s2["element_count"], s["element_count"], r.get("timing")))
    p.stdin.close()
finally:
    subprocess.run(["taskkill.exe", "/PID", str(pid), "/F"], capture_output=True)
    if had is None: os.remove(POL)
    else: open(POL, "w").write(had)
