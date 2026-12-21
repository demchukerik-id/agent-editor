# Guided takeover test with the user at the PC (about 1 minute; with --timeout about 2, it then also waits for the 60 s idle end). Real mouse and keyboard are used
# ONLY on SupTarget, a test window this script starts (kept above other windows, never activated by us).
# The proof is SupTarget's own log (real input shows pointer_inside=1 button_down=1) and SupProbe's samples of the
# real pointer, both with the wall clock. On-screen notes tell the user what to do.
# Usage: python3 -I takeover_session_check.py <DesktopAgent.exe> <SupProbe.exe>
#  B1 background click on the canvas: arrives as a posted click (pointer_inside=0) or is refused; the real pointer does not move
#  T7 real click reaches the canvas (pointer_inside=1 button_down=1)       T8 glow on during the lease, off after
#  T3 real click on the taskbar is refused (denied)                        T4 after a drag and the lease end no button is down
#  T6 lease ends by itself after 60 s without calls                        T5 pointer back where the user left it
#  P1 the system pointer is visible after every lease end                P2 also after the daemon is ended by force mid-lease
#  T1 user's mouse move ends the lease; agent clicks after it: 0           T2 user's Shift key ends the lease; clicks after: 0
import subprocess, json, sys, time, os, threading, re
E, P = sys.argv[1], sys.argv[2]; T = os.path.dirname(P) + "/SupTarget.exe"; LOG = os.path.dirname(P) + "/suptarget.log"
LAD = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(E)))); POL = LAD + "/AgentEditor/desktop-agent/policy.json"
win = lambda p: subprocess.run(["wslpath", "-w", p], capture_output=True, text=True).stdout.strip()
def run(exe, *a): return subprocess.run([exe, *a], capture_output=True, text=True, encoding='utf-8').stdout.strip()
class C:
    def __init__(s): s.p = subprocess.Popen([E, 'client'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding='utf-8')
    def call(s, m, params=None):
        s.p.stdin.write(json.dumps({"id": 1, "agent": "Yew test", "method": m, "params": params or {}}) + "\n"); s.p.stdin.flush()
        j = json.loads(s.p.stdout.readline()); return j.get("result", j)
    def close(s): s.p.stdin.close(); s.p.wait(10)
def log(): return [l.split(" ", 1) for l in open(LOG, encoding='utf-8', errors='replace').read().splitlines()] if os.path.exists(LOG) else []
def track(ms, out): out.extend(l.split() for l in run(P, "track", str(ms), "4").splitlines())
ok = True
def check(name, cond, detail):
    global ok; ok &= bool(cond); print(("PASS " if cond else "FAIL ") + name + ": " + detail, flush=True)
a = C()
def say(text):   # a note on screen for the user
    a.call("clear_annotations"); a.call("create_annotation", {"items": [{"kind": "note", "rect": [700, 250, 4, 4], "text": text, "step": "!"}]})
def lease(why):
    for i in range(4):
        r = a.call("takeover_start", {"reason": why})
        if r.get("status") == "takeover": return True
        if r.get("status") in ("stopped", "declined"): print("takeover_start:", json.dumps(r)); return False
    return False
st = a.call("set_status", {"text": "Takeover test: starting", "phase": "working"})
if st.get("stopped"): print("BLOCKED: agents are stopped; press Resume on the pill first"); sys.exit(2)
os.makedirs(os.path.dirname(POL), exist_ok=True); had = open(POL).read() if os.path.exists(POL) else None
# no approval cards since build 13:04: nothing to pre-approve, the daemon is left running
if os.path.exists(LOG): os.remove(LOG)
pid = int(run(E, "spawn", win(T), '"' + win(LOG) + '" topmost').split()[0]); time.sleep(1.5)
try:
    W = json.loads(run(E, "call", json.dumps({"id": 1, "method": "list_windows", "params": {"app_name": "suptarget"}})))["result"]["windows"][0]["window_id"]
    time.sleep(1.0)   # the target restores itself above other windows without being activated (its "topmost" mode)
    print("target log at start:", [x[1] for x in log()])
    s = a.call("get_window_state", {"window_id": W, "max_elements": 3000})
    m = re.search(r'#canvas[^@\n]*@(-?\d+),(-?\d+),(\d+),(\d+)', s.get("elements", ""))
    if not m: print("canvas not found in the tree:", json.dumps(s)[:300]); sys.exit(3)
    cx, cy = int(m.group(1)) + int(m.group(3)) // 2, int(m.group(2)) + int(m.group(4)) // 2; print("canvas centre on screen:", cx, cy)
    # B1 background click
    rows = []; th = threading.Thread(target=track, args=(1500, rows)); th.start(); n0 = len(log())
    r = a.call("click", {"coordinate": [cx, cy], "button": "left"}); th.join(); new = [x[1] for x in log()[n0:]]
    mouse = set((x[4], x[5]) for x in rows)
    check("B1 background click on a canvas", (any("canvas_down" in x and "pointer_inside=0" in x for x in new) or "background_unavailable" in json.dumps(r)) and not any("pointer_inside=1" in x for x in new), "reply %s | target: %s | real pointer positions seen: %d" % (json.dumps(r)[:110], new[:2], len(mouse)))
    edge0 = run(P, "pixel", "3", "540", "4", "40")
    # lease 1
    say("Takeover test 1 of 3 starts in 4 seconds: take your hands OFF mouse and keyboard for " + ("80" if "--timeout" in sys.argv else "10") + " seconds."); time.sleep(4)
    if not lease("Supervisor test on the SupTarget test window"): raise SystemExit("no lease")
    a.call("clear_annotations"); time.sleep(0.4); before = run(P, "track", "20", "10").splitlines()[0].split()
    print("lease 1 right after Allow:", json.dumps(a.call("takeover_status")))
    edge1 = run(P, "pixel", "3", "540", "4", "40"); print("pointer during the lease:", run(P, "pointer"))
    check("T8 glow on during the lease", edge0 != edge1, "screen edge colour before %s, during %s" % (edge0, edge1))
    n0 = len(log()); r = a.call("real_click", {"coordinate": [cx, cy], "button": "left"}); time.sleep(0.3); new = [x[1] for x in log()[n0:]]
    check("T7 real click reaches the canvas", any("canvas_down" in x and "pointer_inside=1" in x and "button_down=1" in x for x in new), "reply %s | target: %s" % (json.dumps(r)[:80], [x for x in new if "canvas" in x][:2]))
    r = a.call("real_click", {"coordinate": [960, 1070], "button": "left"})
    check("T3 real click on the taskbar refused", "denied" in json.dumps(r), json.dumps(r)[:140])
    n0 = len(log()); r = a.call("real_drag", {"start_coordinate": [cx - 200, cy], "coordinate": [cx + 200, cy], "ms": 500}); time.sleep(0.3); new = [x[1] for x in log()[n0:]]
    check("T4 drag arrives and the button is released", any("canvas_drag" in x for x in new) and any("canvas_up" in x for x in new), "reply %s | drag events %d, up events %d" % (json.dumps(r)[:70], sum("canvas_drag" in x for x in new), sum("canvas_up" in x for x in new)))
    if "--timeout" in sys.argv:   # the long variant: wait for the 60 s idle end
        time.sleep(63); stt = a.call("takeover_status")
        check("T6 lease ends after 60 s without calls", not stt.get("active") and stt.get("ended_by") == "timeout", json.dumps(stt))
    else: time.sleep(0.5); a.call("takeover_end"); time.sleep(0.5)
    after = run(P, "track", "20", "10").splitlines()[0].split(); edge2 = run(P, "pixel", "3", "540", "4", "40")
    ptr = run(P, "pointer"); check("P1 your pointer is visible again after the agent ended the lease", ptr.startswith("visible"), ptr)
    check("T5 pointer back where you left it", abs(int(after[4]) - int(before[4])) <= 3 and abs(int(after[5]) - int(before[5])) <= 3, "before %s,%s after %s,%s (only valid if you kept your hands off)" % (before[4], before[5], after[4], after[5]))
    check("T8 glow off after the lease", edge2 == edge0, "edge colour %s (before the lease %s)" % (edge2, edge0))
    # lease 2 and 3: the user takes over
    for (name, what, col) in (("T1 your mouse move ends the lease", "MOVE YOUR MOUSE", None), ("T2 your Shift key ends the lease", "PRESS SHIFT", 8)):
        say("Next round in 4 seconds: hands OFF until the next note."); time.sleep(4)
        if not lease("Supervisor test: " + what.lower() + " to take control back"): raise SystemExit("no lease")
        a.call("clear_annotations"); rows = []; th = threading.Thread(target=track, args=(16000, rows)); th.start(); time.sleep(0.3)
        ended = None; t_note = None
        for i in range(60):
            if i == 5: say(what + " NOW"); t_note = time.time()
            r = a.call("real_click", {"coordinate": [cx, cy], "button": "left"})
            if r.get("status") != "done": ended = r; break
            time.sleep(0.15)
        th.join(); a.call("clear_annotations")
        if col is None:   # first sample where the real pointer is more than 8 px from the click point, after the note
            tu = next((int(x[7]) for x in rows if t_note and int(x[7]) > t_note * 1000 and (abs(int(x[4]) - cx) > 8 or abs(int(x[5]) - cy) > 8)), None)
        else: tu = next((int(x[7]) for x in rows if x[col] == "1"), None)
        late = [int(x[0]) - tu for x in log() if tu and "canvas_down" in x[1] and int(x[0]) > tu + 100]
        stt = a.call("takeover_status"); ptr = run(P, "pointer")
        check("P1 pointer visible after: " + what.lower(), ptr.startswith("visible"), ptr)
        check(name, ended is not None and tu is not None and not late and not stt.get("active"), "lease reply %s | status %s | agent clicks more than 100 ms after you: %d%s" % (json.dumps(ended)[:90], json.dumps(stt)[:70], len(late), (" (latest %d ms after)" % max(late)) if late else ""))
    # P2: the daemon is ended by force in the middle of a lease; the guard process must bring the pointer back
    say("Last round in 4 seconds: hands OFF for 8 seconds."); time.sleep(4)
    if lease("Supervisor test: the agent program is ended during a takeover"):
        a.call("clear_annotations"); a.call("real_click", {"coordinate": [cx, cy], "button": "left"}); during = run(P, "pointer")
        dp = a.call("ping")["pid"]; subprocess.run(["taskkill.exe", "/PID", str(dp), "/F"], capture_output=True); t0 = time.time(); back = None
        while time.time() - t0 < 5:
            if run(P, "pointer").startswith("visible"): back = time.time() - t0; break
            time.sleep(0.1)
        check("P2 pointer back after the agent program was ended during a lease", back is not None, "during the lease: %s | back after %s s" % (during, "%.1f" % back if back is not None else "never (5 s)"))
        a = C()
    held = run(P, "track", "20", "10").splitlines()[0].split()
    print("after the session: Shift down = %s (expected 0 once you let go)" % held[8])
finally:
    try: a.call("takeover_end"); a.call("clear_annotations"); a.close()
    except Exception: pass
    subprocess.run(["taskkill.exe", "/PID", str(pid), "/T", "/F"], capture_output=True)
    if not run(P, "pointer").startswith("visible"): print("SAFETY NET: the pointer was still hidden at the end ->", run(P, "restorepointer"))
    if os.path.exists(LOG): os.remove(LOG)
print("ALL PASS" if ok else "SOME FAILED")
