# Does type_text finish before act says "done"? Types into a Notepad this test starts minimized; no overlay cursor.
# Waits for 30 s without user input. Usage: python3 -I type_text_done_check.py <DesktopAgent.exe> <SupProbe.exe>
import subprocess, json, sys, time, os
E, P = sys.argv[1], sys.argv[2]
LAD = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(E)))); POL = LAD + "/AgentEditor/desktop-agent/policy.json"
def run(exe, *a): return subprocess.run([exe, *a], capture_output=True, text=True, encoding='utf-8').stdout.strip()
def kill():   # ends only the daemon (its pid from ping), never another DesktopAgent.exe
    try:
        o = subprocess.run([E, "client"], input='{"id":1,"method":"ping","params":{}}\n', capture_output=True, text=True, timeout=15).stdout
        subprocess.run(["taskkill.exe", "/PID", str(json.loads(o)["result"]["pid"]), "/F"], capture_output=True)
    except Exception: pass
class C:
    def __init__(s): s.p = subprocess.Popen([E, 'client'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding='utf-8')
    def call(s, m, params=None):
        s.p.stdin.write(json.dumps({"id": 1, "agent": "Yew test", "method": m, "params": params or {}}) + "\n"); s.p.stdin.flush()
        j = json.loads(s.p.stdout.readline()); return j.get("result", j)
    def close(s): s.p.stdin.close(); s.p.wait(10)
num = lambda l: int(l.strip()[1:l.strip().index("]")])
def wait_clear():   # 30 s without user input, no takeover lease, and 60 s since any other agent acted (never draw into a live run)
    while True:
        try: st = json.loads(subprocess.run([E, "client"], input=json.dumps({"id": 1, "agent": "Yew test", "method": "takeover_status", "params": {}}) + "\n", capture_output=True, text=True, timeout=15).stdout).get("result", {})
        except Exception: st = {}
        quiet = st.get("seconds_since_other_agent_acted")
        if not st.get("active") and (quiet is None or quiet < 0 or quiet >= 60) and int(run(E, "idle")) >= 30000: return
        time.sleep(5)
wait_clear()

os.makedirs(os.path.dirname(POL), exist_ok=True); had = open(POL).read() if os.path.exists(POL) else None
d = json.loads(had) if had else {}; d["notepad"] = "always"; json.dump(d, open(POL, "w")); kill(); pids = []
try:
    pids.append(int(run(E, "spawn", "notepad.exe").split()[0])); time.sleep(1.5)
    W = json.loads(run(E, "call", json.dumps({"id": 1, "method": "list_windows", "params": {"app_name": "notepad"}})))["result"]["windows"][0]["window_id"]
    a = C(); a.call("set_speed", {"speed": "off"})
    s = a.call("get_window_state", {"window_id": W, "max_elements": 40}); doc = next(num(l) for l in s["elements"].split("\n") if "Document" in l)
    r = a.call("act", {"window_id": W, "snapshot_id": s["snapshot_id"], "actions": [{"op": "type_text", "element": doc, "value": "Grüße 😀 ✓ 日本"}]}); time.sleep(0.5)
    line = next(l for l in a.call("get_window_state", {"window_id": W, "max_elements": 5})["elements"].split("\n") if "Document" in l)
    print("T2 accents and emoji: %s -> %s" % (line.strip()[:80], "PASS" if 'value="Grüße 😀 ✓ 日本"' in line else "FAIL"))
    a.call("act", {"window_id": W, "snapshot_id": r["snapshot_id"], "actions": [{"op": "set_value", "element": doc, "value": ""}]})
    for n in (1000, 5000, 20000):
        s = a.call("get_window_state", {"window_id": W, "max_elements": 40})
        a.call("act", {"window_id": W, "snapshot_id": s["snapshot_id"], "actions": [{"op": "set_value", "element": doc, "value": ""}]})
        text = ("abcdefghi\n" * (n // 10))
        t = time.perf_counter(); r = a.call("act", {"window_id": W, "snapshot_id": s["snapshot_id"], "actions": [{"op": "type_text", "element": doc, "value": text}]}); dt = time.perf_counter() - t
        at_done = run(P, "textlen", W); seen = []
        for i in range(12): time.sleep(1); seen.append(run(P, "textlen", W).split()[0])
        # Notepad stores a line break as 2 characters
        print("T1 %5d chars (%d lines): act said %s after %.2f s; in the edit at that moment: %s; each second after: %s; expected %d" % (n, n // 10, r["status"], dt, at_done.split()[0], " ".join(seen), n + n // 10))
    a.close()
finally:
    kill()
    for p in pids: subprocess.run(["taskkill.exe", "/PID", str(p), "/T", "/F"], capture_output=True)
    if had is None: os.remove(POL)
    else: open(POL, "w").write(had)
