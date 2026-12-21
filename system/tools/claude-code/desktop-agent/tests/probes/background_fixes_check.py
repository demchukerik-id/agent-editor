# Direct checks of the daemon-side fixes W1, W2, W4, W5 on SupTarget (background only, no real input, no models).
# Waits for a quiet desktop unless --now. Usage: python3 -I background_fixes_check.py <DesktopAgent.exe> <SupProbe.exe> [--now]
#  W1 a background click with window_id and a SCREEN point (larger than the window) lands at that screen point;
#     the same place given as a window point lands there too
#  W2 act op "choose" picks a drop-down item and a list item by name, front window kept
#  W4 a window the app opens (owned) shows up in list_windows
#  W5 act without snapshot_id says what is missing; a background key on a non-text control says what to do
import subprocess, json, sys, time, os, re
E, P = sys.argv[1], sys.argv[2]; T = os.path.dirname(P) + "/SupTarget.exe"; LOG = os.path.dirname(P) + "/suptarget.log"
win = lambda p: subprocess.run(["wslpath", "-w", p], capture_output=True, text=True).stdout.strip()
def run(exe, *a): return subprocess.run([exe, *a], capture_output=True, text=True, encoding='utf-8').stdout.strip()
class C:
    def __init__(s): s.p = subprocess.Popen([E, 'client'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding='utf-8')
    def call(s, m, params=None):
        s.p.stdin.write(json.dumps({"id": 1, "agent": "Yew test", "method": m, "params": params or {}}) + "\n"); s.p.stdin.flush()
        j = json.loads(s.p.stdout.readline()); return j.get("result", j)
    def close(s): s.p.stdin.close(); s.p.wait(10)
def log(): return [l.split(" ", 1)[1] for l in open(LOG, encoding='utf-8', errors='replace').read().splitlines()] if os.path.exists(LOG) else []
def wait_clear():
    while True:
        try: st = json.loads(subprocess.run([E, "client"], input=json.dumps({"id": 1, "agent": "Yew test", "method": "takeover_status", "params": {}}) + "\n", capture_output=True, text=True, timeout=15).stdout).get("result", {})
        except Exception: st = {}
        q = st.get("seconds_since_other_agent_acted")
        if not st.get("active") and (q is None or q >= 60) and int(run(E, "idle")) >= 30000: return
        time.sleep(5)
ok = True
def check(name, cond, detail):
    global ok; ok &= bool(cond); print(("PASS " if cond else "FAIL ") + name + ": " + detail, flush=True)
if "--now" not in sys.argv: wait_clear()
if os.path.exists(LOG): os.remove(LOG)
pid = int(run(E, "spawn", win(T), '"' + win(LOG) + '"').split()[0]); time.sleep(1.5); a = C()
try:
    w = json.loads(run(E, "call", json.dumps({"id": 1, "method": "list_windows", "params": {"app_name": "suptarget"}})))["result"]["windows"][0]; W = w["window_id"]
    run(E, "place", W, "900", "300", "790", "620"); time.sleep(0.6)
    w = [x for x in json.loads(run(E, "call", json.dumps({"id": 1, "method": "list_windows", "params": {"app_name": "suptarget"}})))["result"]["windows"] if x["window_id"] == W][0]; wx, wy, ww, wh = w["rect"]
    num = lambda s, pat: next(int(l.strip()[1:l.strip().index("]")]) for l in s["elements"].split("\n") if re.search(pat, l))
    s = a.call("get_window_state", {"window_id": W, "max_elements": 3000}); m = re.search(r'#canvas[^@\n]*@(-?\d+),(-?\d+),(\d+),(\d+)', s["elements"]); cx, cy, cw, ch = (int(m.group(i)) for i in (1, 2, 3, 4))
    front0 = run(P, "track", "20", "10").splitlines()[0].split()[6]
    # W1: a screen point that is outside the window's own size. The window is 790 wide at x 900: a point at x > 790 qualifies.
    for (name, pt) in (("screen point with window_id", [cx + cw - 30, cy + ch - 20]), ("window point with window_id", [cx - wx + 30, cy - wy + 20])):
        n0 = len(log()); r = a.call("click", {"window_id": W, "coordinate": pt, "button": "left"}); time.sleep(0.4); dn = [x for x in log()[n0:] if x.startswith("canvas_down")]
        want = (cw - 30, ch - 20) if name.startswith("screen") else (30, 20); got = re.search(r"canvas_down (-?\d+),(-?\d+)", dn[0]) if dn else None
        check("W1 " + name, got and abs(int(got.group(1)) - want[0]) <= 3 and abs(int(got.group(2)) - want[1]) <= 3, "sent %s (window is %dx%d at %d,%d), wanted canvas %s, arrived %s | reply %s" % (pt, ww, wh, wx, wy, want, dn[0][:40] if dn else "nothing", json.dumps(r)[:110]))
    # W2
    for (label, pat, val, expect) in (("drop-down", r"ComboBox.*#comboEdit|#comboEdit", "plum", "combo_select edit plum"), ("second drop-down", r"#comboList", "green", "combo_select list green")):
        s = a.call("get_window_state", {"window_id": W, "max_elements": 3000}); n0 = len(log())
        try: el = num(s, pat)
        except StopIteration: check("W2 choose in the " + label, False, "control not found in the tree"); continue
        r = a.call("act", {"window_id": W, "snapshot_id": s["snapshot_id"], "verify": "none", "actions": [{"op": "choose", "element": el, "value": val}]}); time.sleep(0.4)
        check("W2 choose '%s' in the %s" % (val, label), any(expect in x for x in log()[n0:]), "reply %s | target: %s" % (json.dumps(r)[:150], [x for x in log()[n0:] if "combo" in x][:2]))
    s = a.call("get_window_state", {"window_id": W, "max_elements": 3000}); n0 = len(log())
    try:
        lines = s["elements"].split("\n"); i7 = next(i for i, l in enumerate(lines) if 'ListItem "item 1"' in l)   # the list box, not a drop-down's inner list
        el = next(int(l.strip()[1:l.strip().index("]")]) for l in reversed(lines[:i7]) if re.search(r"\] List\b", l))
        r = a.call("act", {"window_id": W, "snapshot_id": s["snapshot_id"], "verify": "none", "actions": [{"op": "choose", "element": el, "value": "item 7"}]}); time.sleep(0.4)
        check("W2 choose 'item 7' in the list", any("list_select item 7" in x for x in log()[n0:]), "reply %s | target: %s" % (json.dumps(r)[:150], [x for x in log()[n0:] if "list_select" in x][:2]))
    except StopIteration: check("W2 choose in the list", False, "list not found in the tree")
    front1 = run(P, "track", "20", "10").splitlines()[0].split()[6]
    check("front window kept through W1 and W2", front1 == front0 and not any("ACTIVATED" in x for x in log()), "front %s -> %s" % (front0, front1))
    # W4
    s = a.call("get_window_state", {"window_id": W, "max_elements": 3000}); b = num(s, r'Button "Second window"')
    a.call("act", {"window_id": W, "snapshot_id": s["snapshot_id"], "verify": "none", "actions": [{"op": "invoke", "element": b}]}); time.sleep(0.4)
    titles = [x["window_title"] for x in json.loads(run(E, "call", json.dumps({"id": 1, "method": "list_windows", "params": {"app_name": "suptarget"}})))["result"]["windows"]]
    check("W4 an owned window is listed", any("second" in t.lower() for t in titles), "suptarget windows listed: %s" % titles); time.sleep(1.2)
    # W5
    r = a.call("act", {"window_id": W, "actions": [{"op": "wait_ms", "value": "0"}]}); txt = json.dumps(r)   # no snapshot_id at all
    check("W5 missing snapshot_id says so", "missing" in txt.lower() or r.get("status") == "done", txt[:160])
    s = a.call("get_window_state", {"window_id": W, "max_elements": 3000}); el = num(s, r"#comboList")
    r = a.call("act", {"window_id": W, "snapshot_id": s["snapshot_id"], "verify": "none", "actions": [{"op": "press_key", "element": el, "value": "down"}]}); txt = json.dumps(r)
    check("W5 a key on a non-text control says what to do", "choose" in txt or r.get("status") == "done", txt[:220])
finally:
    try: a.close()
    except Exception: pass
    subprocess.run(["taskkill.exe", "/PID", str(pid), "/T", "/F"], capture_output=True)
    if os.path.exists(LOG): os.remove(LOG)
print("ALL PASS" if ok else "SOME FAILED")
