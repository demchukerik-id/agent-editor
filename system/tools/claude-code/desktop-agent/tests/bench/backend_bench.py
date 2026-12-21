# Backend measurements on windows this test starts itself (Notepad and WordPad, minimized, never activated).
# Nothing is drawn except the status pill during act. Waits for 30 s without user input. Cleans up after itself.
# Usage: python3 -I backend_bench.py <DesktopAgent.exe> <SupProbe.exe>
#  W1 read time and size of a ribbon app's tree (WordPad): walk_ms, elements, characters sent to the model
#  W2 the same tree read per property (today) and with one cached request (SupProbe uia)
#  A1 act round trip in WordPad (a real app tree) for a no-op step: where the time goes
#  D1 tree_diff after a small read: get_window_state max_elements 5, then a no-op act; the diff should be empty
#  T1 long text: type_text 20000 characters into Notepad, read back the length
#  T2 emoji and accents typed with type_text read back exactly
import subprocess, json, sys, time, os, statistics
E, P = sys.argv[1], sys.argv[2]
LAD = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(E))))
POL = LAD + "/AgentEditor/desktop-agent/policy.json"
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
def win_of(app):
    for _ in range(20):
        w = json.loads(run(E, "call", json.dumps({"id": 1, "method": "list_windows", "params": {"app_name": app}})))["result"]["windows"]
        if w: return w[0]["window_id"]
        time.sleep(0.5)
num = lambda l: int(l.strip()[1:l.strip().index("]")])
def wait_clear():   # 30 s without user input, no takeover lease, and 60 s since any other agent acted (never draw into a live run)
    while True:
        try: st = json.loads(subprocess.run([E, "client"], input=json.dumps({"id": 1, "agent": "Yew test", "method": "takeover_status", "params": {}}) + "\n", capture_output=True, text=True, timeout=15).stdout).get("result", {})
        except Exception: st = {}
        quiet = st.get("seconds_since_other_agent_acted")
        if not st.get("active") and (quiet is None or quiet < 0 or quiet >= 60) and int(run(E, "idle")) >= 30000: return
        time.sleep(5)
if "--now" not in sys.argv: wait_clear()

os.makedirs(os.path.dirname(POL), exist_ok=True); had = open(POL).read() if os.path.exists(POL) else None
d = json.loads(had) if had else {}; d["notepad"] = "always"; d["wordpad"] = "always"; json.dump(d, open(POL, "w"))
kill(); pids = []
try:
    o = run(E, "spawn", r"C:\Program Files\Windows NT\Accessories\wordpad.exe"); print("spawn wordpad:", o); pids.append(int(o.split()[0]))
    o = run(E, "spawn", "notepad.exe"); print("spawn notepad:", o); pids.append(int(o.split()[0])); time.sleep(2)
    WP, NP = win_of("wordpad"), win_of("notepad"); a = C(); a.call("set_speed", {"speed": "off"})
    # W1
    ms = []; s = None
    for i in range(5): s = a.call("get_window_state", {"window_id": WP, "max_elements": 3000}); ms.append(s["walk_ms"])
    print("W1 WordPad read: %d elements, walk_ms %s (median %d), %d characters (about %d tokens), %.2f ms per element" % (s["element_count"], ms, statistics.median(ms), len(s["elements"]), len(s["elements"]) // 4, statistics.median(ms) / max(1, s["element_count"])))
    # W2
    print("W2 " + run(P, "uia", WP).replace("\n", "\nW2 "))
    # A1
    s = a.call("get_window_state", {"window_id": WP, "max_elements": 3000}); el = num(s["elements"].split("\n")[0]); rt = []
    for i in range(10):
        t = time.perf_counter(); r = a.call("act", {"window_id": WP, "snapshot_id": s["snapshot_id"], "actions": [{"op": "wait_ms", "value": "0"}]}); rt.append((time.perf_counter() - t) * 1000); s["snapshot_id"] = r["snapshot_id"]
    print("A1 last reply: " + json.dumps({k: v for k, v in r.items() if k != "tree_diff"})[:300])
    print("A1 WordPad no-op act round trip: median %.0f ms, max %.0f ms (status %s, focus_changed %s)" % (statistics.median(rt), max(rt), r["status"], r["focus_changed"]))
    rv = []
    for i in range(5):
        t = time.perf_counter(); r = a.call("act", {"window_id": WP, "snapshot_id": s["snapshot_id"], "verify": "none", "actions": [{"op": "wait_ms", "value": "0"}]}); rv.append((time.perf_counter() - t) * 1000)
    print("A1 with verify none: median %.0f ms; reply %s" % (statistics.median(rv), json.dumps(r)[:200]))
    # A1b: a real step in WordPad (one character into the document): round trip, verify mode used, and the diff must show it
    s = a.call("get_window_state", {"window_id": WP, "max_elements": 3000}); wdoc = next((num(l) for l in s["elements"].split("\n") if "] Document" in l), None); rt = []
    if wdoc is None: print("A1b skipped: no Document element in WordPad's tree")
    else:
        for i in range(10):
            t = time.perf_counter(); r = a.call("act", {"window_id": WP, "snapshot_id": s["snapshot_id"], "actions": [{"op": "type_text", "element": wdoc, "value": "x"}]}); rt.append((time.perf_counter() - t) * 1000); s["snapshot_id"] = r.get("snapshot_id", s["snapshot_id"]); print("A1b run %d: %.0f ms round trip, timing %s, step %s" % (i, rt[-1], json.dumps(r.get("timing")), json.dumps(r.get("steps"))[:120]))
        print("A1b WordPad type one character: median %.0f ms, max %.0f ms; status %s; reply keys %s; diff: %s" % (statistics.median(rt), max(rt), r["status"], sorted(k for k in r if k not in ("steps", "tree_diff")), r.get("tree_diff", "")[:160].replace("\n", " | ")))
        s2 = a.call("get_window_state", {"window_id": WP, "max_elements": 3000}); line = next(l for l in s2["elements"].split("\n") if "] Document" in l)
        print("A1b document after 10 steps: " + line.strip()[:110])
    # D1
    s = a.call("get_window_state", {"window_id": WP, "max_elements": 5})
    r = a.call("act", {"window_id": WP, "snapshot_id": s["snapshot_id"], "actions": [{"op": "wait_ms", "value": "0"}]})
    print("D1 diff after a 5-element read and a no-op act: %d characters, %d lines (expected 0)" % (len(r["tree_diff"]), r["tree_diff"].count("\n")))
    # T1
    s = a.call("get_window_state", {"window_id": NP, "max_elements": 40}); doc = next(num(l) for l in s["elements"].split("\n") if "Document" in l)
    t = time.perf_counter(); r = a.call("act", {"window_id": NP, "snapshot_id": s["snapshot_id"], "actions": [{"op": "type_text", "element": doc, "value": "abcdefghij" * 2000}]}); dt = time.perf_counter() - t
    time.sleep(1.5)
    r2 = a.call("act", {"window_id": NP, "snapshot_id": r.get("snapshot_id", s["snapshot_id"]), "actions": [{"op": "type_text", "element": doc, "value": "END"}]})
    print("T1 type 20000 chars: status %s in %.1f s, step %s" % (r["status"], dt, json.dumps(r["steps"])[:120]))
    print("T1 length check: " + run(P, "textlen", NP))
    # T2
    a.call("act", {"window_id": NP, "snapshot_id": r2["snapshot_id"], "actions": [{"op": "set_value", "element": doc, "value": ""}]})
    s = a.call("get_window_state", {"window_id": NP, "max_elements": 40})
    r = a.call("act", {"window_id": NP, "snapshot_id": s["snapshot_id"], "actions": [{"op": "type_text", "element": doc, "value": "Grüße 😀 ✓ 日本"}]})
    line = next(l for l in a.call("get_window_state", {"window_id": NP, "max_elements": 5})["elements"].split("\n") if "Document" in l)
    print("T2 typed 'Grüße 😀 ✓ 日本' reads back: %s -> %s" % (line.strip()[:90], "PASS" if 'value="Grüße 😀 ✓ 日本"' in line else "FAIL"))
    a.close()
finally:
    kill()
    for p in pids: subprocess.run(["taskkill.exe", "/PID", str(p), "/T", "/F"], capture_output=True)
    if had is None: os.remove(POL)
    else: open(POL, "w").write(had)
print("done")
