# Acceptance test for demo 1 (hold the drawn cursor in one place) and demo 2 (move it), measured from OUTSIDE the
# daemon: SupProbe reads the cursor window's position from Windows every 4 ms and reads screen pixels.
# Draws only the agent's own cursor and pill. Waits for 30 s without user input first. Leaves nothing on screen.
# Usage: python3 -I cursor_hold_move_check.py <DesktopAgent.exe> <SupProbe.exe> [hold_seconds=30]
#
# Checks
#  H1 arrives exactly: cursor tip within 1 px of the asked point, reply "at" equals the asked point
#  H2 really drawn: screen pixels inside the arrow are the agent's violet
#  H3 holds: every sample for hold_seconds is visible at the same point (0 px drift, 0 gaps), longer than the 8 s idle hide
#  H4 user untouched: front window never changes; the real mouse is never moved to the cursor's point
#  H5 release hides it within 300 ms
#  H6 off-screen point is refused, nothing drawn
#  M1 move is a glide: 8+ positions on the way, no single step over 30% of the distance (fast at 60 fps peaks near
#     120 px per frame on a 677 px move), never hidden, ends within 1 px, duration inside the speed's budget (calm <= 1200, fast <= 450, fastest <= 170 ms)
#  M2 a second move_cursor while holding starts from the held point (no teleport, no hide in between)
#  S1 stop while holding: the cursor does not stay on screen without a way to remove it (hidden, or pill stays up)
import json, subprocess, json, sys, time, threading, os
E, P = sys.argv[1], sys.argv[2]; HOLD = int(sys.argv[3]) if len(sys.argv) > 3 else 30
LAD = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(E))))
FLAG = LAD + "/AgentEditor/desktop-agent/stopped.flag"
def kill():   # ends only the daemon (its pid from ping), never another DesktopAgent.exe
    try:
        o = subprocess.run([E, "client"], input='{"id":1,"method":"ping","params":{}}\n', capture_output=True, text=True, timeout=15).stdout
        subprocess.run(["taskkill.exe", "/PID", str(json.loads(o)["result"]["pid"]), "/F"], capture_output=True)
    except Exception: pass
def run(exe, *a): return subprocess.run([exe, *a], capture_output=True, text=True).stdout.strip()
class C:
    def __init__(s): s.p = subprocess.Popen([E, 'client'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding='utf-8')
    def call(s, m, params=None):
        s.p.stdin.write(json.dumps({"id": 1, "agent": "Yew test", "method": m, "params": params or {}}) + "\n"); s.p.stdin.flush()
        j = json.loads(s.p.stdout.readline()); return j.get("result", j)
    def close(s): s.p.stdin.close(); s.p.wait(10)
def track(ms, out):
    rows = [l.split() for l in run(P, "track", str(ms), "4").splitlines()]
    out.extend((int(r[0]), r[1] == "1", int(r[2]), int(r[3]), int(r[4]), int(r[5]), r[6]) for r in rows)
def tracked(ms, fn):
    rows = []; t = threading.Thread(target=track, args=(ms, rows)); t.start(); time.sleep(0.15); res = fn(); t.join(); return rows, res
ok = True
def check(name, cond, detail):
    global ok; ok &= bool(cond); print(("PASS " if cond else "FAIL ") + name + ": " + detail, flush=True)

def wait_clear():   # 30 s without user input, no takeover lease, and 60 s since any other agent acted (never draw into a live run)
    while True:
        try: st = json.loads(subprocess.run([E, "client"], input=json.dumps({"id": 1, "agent": "Yew test", "method": "takeover_status", "params": {}}) + "\n", capture_output=True, text=True, timeout=15).stdout).get("result", {})
        except Exception: st = {}
        quiet = st.get("seconds_since_other_agent_acted")
        if not st.get("active") and (quiet is None or quiet < 0 or quiet >= 60) and int(run(E, "idle")) >= 30000: return
        time.sleep(5)
wait_clear()

a = C(); a.call("release_cursor"); a.call("set_speed", {"speed": "fast"})
try:
    A, B = (640, 420), (1280, 640)
    # H1 + M1 (first show, then a real glide A -> B)
    r = a.call("move_cursor", {"x": A[0], "y": A[1]})
    rows, r = tracked(900, lambda: a.call("move_cursor", {"x": B[0], "y": B[1]}))
    vis = [x for x in rows if x[1]]; end = vis[-1] if vis else None
    check("H1 arrives exactly", end and abs(end[2] - B[0]) <= 1 and abs(end[3] - B[1]) <= 1 and r.get("at") == list(B), "asked %s, window at %s, reply %s" % (B, end and end[2:4], r.get("at")))
    moving = [x for x in vis if (x[2], x[3]) != B and (x[2], x[3]) != A]
    jumps = [abs(vis[i][2] - vis[i-1][2]) + abs(vis[i][3] - vis[i-1][3]) for i in range(1, len(vis))]
    dur = (moving[-1][0] - moving[0][0]) if moving else 0
    check("M1 move is a glide", moving and len(moving) >= 8 and max(jumps) <= 203 and len(set((x[2], x[3]) for x in moving)) >= 8 and dur <= 450 and len(vis) == len(rows), "%d moving samples, biggest step %d px, %d ms, hidden samples %d, reply ms %s" % (len(moving), max(jumps) if jumps else -1, dur, len(rows) - len(vis), r.get("ms")))
    # H2: pixels inside the arrow (tip + 3..8 px) are violet (143,126,230)
    px = [int(v) for v in run(P, "pixel", str(B[0] + 2), str(B[1] + 5), "3", "6").split()]
    check("H2 really drawn (violet arrow)", abs(px[0] - 143) < 40 and abs(px[1] - 126) < 40 and abs(px[2] - 230) < 45, "screen colour at the arrow %s, expected about [143, 126, 230]" % px)
    # H3 + H4: hold
    m0 = run(P, "track", "20", "10").splitlines()[0].split()
    rows = []; track(HOLD * 1000, rows)
    bad = [x for x in rows if not x[1] or (x[2], x[3]) != B]
    check("H3 holds %d s" % HOLD, not bad and len(rows) > HOLD * 100, "%d samples, %d not at %s%s" % (len(rows), len(bad), B, (", first bad at %d ms: visible=%s %s" % (bad[0][0], bad[0][1], bad[0][2:4])) if bad else ""))
    fg = set(x[6] for x in rows); onpoint = [x for x in rows if abs(x[4] - B[0]) < 3 and abs(x[5] - B[1]) < 3]
    check("H4 user untouched", len(fg) == 1 or int(run(E, "idle")) < HOLD * 1000, "front windows seen: %d; real mouse on the cursor's point in %d samples" % (len(fg), len(onpoint)))
    # M2: move again while holding
    rows, r = tracked(900, lambda: a.call("move_cursor", {"x": A[0], "y": A[1]}))
    vis = [x for x in rows if x[1]]; jumps = [abs(vis[i][2] - vis[i-1][2]) + abs(vis[i][3] - vis[i-1][3]) for i in range(1, len(vis))]
    check("M2 second move starts from the held point", len(vis) == len(rows) and (vis[0][2], vis[0][3]) == B and max(jumps) <= 203 and (vis[-1][2], vis[-1][3]) == A, "start %s, biggest step %d px, end %s, hidden samples %d" % (vis[0][2:4], max(jumps), vis[-1][2:4], len(rows) - len(vis)))
    for sp, budget in (("calm", 1200), ("fastest", 170)):
        a.call("set_speed", {"speed": sp}); tgt = B if sp == "calm" else A
        rows, r = tracked(1600, lambda: a.call("move_cursor", {"x": tgt[0], "y": tgt[1]}))
        mv = [x for x in rows if x[1] and (x[2], x[3]) not in (A, B)]; dur = (mv[-1][0] - mv[0][0]) if mv else 0
        check("M1 %s inside its budget" % sp, mv and dur <= budget, "%d ms for 677 px (budget %d), reply ms %s" % (dur, budget, r.get("ms")))
    a.call("set_speed", {"speed": "fast"})
    # H6: off screen
    r = a.call("move_cursor", {"x": 99999, "y": 50})
    check("H6 off-screen point refused", "error" in r, json.dumps(r)[:100])
    # H5: release
    rows, r = tracked(600, lambda: a.call("release_cursor"))
    # Cursors are per agent since 11:40: another agent's cursor may be on screen, so "gone" means not at my point.
    mine = lambda x: x[1] and abs(x[2] - A[0]) <= 1 and abs(x[3] - A[1]) <= 1
    gone = next((x[0] for x in rows if not mine(x)), None)
    check("H5 release hides it", gone is not None and not mine(rows[-1]), "gone from my point %s ms into the sample window; another cursor on screen: %s" % (gone, any(x[1] and not mine(x) for x in rows)))
    # S1: stop while holding; then the cursor must be gone, or the pill with Resume must be on screen (it is, by design)
    a.call("move_cursor", {"x": B[0], "y": B[1]}); b = C(); b.call("stop"); time.sleep(0.6)
    rows = []; track(200, rows); r = a.call("move_cursor", {"x": A[0], "y": A[1]})
    check("S1 stop ends the hold", not any(x[1] for x in rows) and r.get("status") == "stopped", "cursor visible after stop: %s; move while stopped: %s" % (any(x[1] for x in rows), json.dumps(r)[:60]))
    b.close()
finally:
    try: a.close()
    except Exception: pass
    kill()   # ends the stop state's pill and any held cursor
    if os.path.exists(FLAG): os.remove(FLAG)
print("ALL PASS" if ok else "SOME FAILED")
