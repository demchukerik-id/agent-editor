# Z1: during takeover a click given with window_id and coordinates inside that window's picture must land at that place
# in that window. Real mouse, only on SupTarget (topmost, never activated), about 10 s, hands off. The target's own log
# gives the place the click arrived at.
# Usage: python3 -I takeover_window_click_check.py <DesktopAgent.exe> <SupProbe.exe>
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
ok = True
def check(name, cond, detail):
    global ok; ok &= bool(cond); print(("PASS " if cond else "FAIL ") + name + ": " + detail, flush=True)
a = C()
if os.path.exists(LOG): os.remove(LOG)
pid = int(run(E, "spawn", win(T), '"' + win(LOG) + '" topmost').split()[0]); time.sleep(2.5)
try:
    w = json.loads(run(E, "call", json.dumps({"id": 1, "method": "list_windows", "params": {"app_name": "suptarget"}})))["result"]["windows"][0]; W = w["window_id"]; wx, wy = w["rect"][0], w["rect"][1]
    s = a.call("get_window_state", {"window_id": W, "max_elements": 3000}); m = re.search(r'#canvas[^@\n]*@(-?\d+),(-?\d+),(\d+),(\d+)', s.get("elements", ""))
    cx, cy, cw, ch = (int(m.group(i)) for i in (1, 2, 3, 4))
    a.call("create_annotation", {"items": [{"kind": "note", "rect": [500, 200, 4, 4], "text": "Click-place check starts in 4 seconds: hands OFF for 10 seconds.", "step": "!"}]}); time.sleep(4); a.call("clear_annotations")
    r = a.call("takeover_start", {"reason": "Supervisor check: window-relative clicks"})
    if r.get("status") != "takeover": raise SystemExit("no lease: " + json.dumps(r))
    for (name, ox, oy) in (("near the left end", 40, 20), ("centre", cw // 2, ch // 2), ("near the right end", cw - 40, ch - 20)):
        n0 = len(log()); rel = [cx - wx + ox, cy - wy + oy]
        r = a.call("real_click", {"coordinate": rel, "window_id": W, "button": "left"}); time.sleep(0.4)
        dn = [x for x in log()[n0:] if x.startswith("canvas_down")]; got = re.search(r"canvas_down (-?\d+),(-?\d+)", dn[0]) if dn else None
        okp = got and abs(int(got.group(1)) - ox) <= 3 and abs(int(got.group(2)) - oy) <= 3 and "pointer_inside=1" in dn[0]
        check("Z1 window-relative takeover click, " + name, okp, "asked window point %s = canvas %d,%d | arrived %s | reply %s" % (rel, ox, oy, dn[0][:60] if dn else "nothing", json.dumps(r)[:90]))
    n0 = len(log()); r = a.call("real_click", {"coordinate": [cx + cw // 2, cy + ch // 2], "button": "left"}); time.sleep(0.4); dn = [x for x in log()[n0:] if x.startswith("canvas_down")]
    check("control: the same centre as a screen point, no window_id", bool(dn) and "pointer_inside=1" in dn[0], dn[0][:60] if dn else "nothing; reply " + json.dumps(r)[:90])
finally:
    try: a.call("takeover_end"); a.call("clear_annotations"); a.close()
    except Exception: pass
    subprocess.run(["taskkill.exe", "/PID", str(pid), "/T", "/F"], capture_output=True)
    if not run(P, "pointer").startswith("visible"): print("SAFETY NET: pointer still hidden ->", run(P, "restorepointer"))
    if os.path.exists(LOG): os.remove(LOG)
print("ALL PASS" if ok else "SOME FAILED")
