# 20-second check with the user at the PC: a takeover lease is on (no agent input at all), a note says PRESS ESC NOW,
# and the lease must end. Prints who ended it and what the daemon logged about the ending key.
# Usage: python3 -I takeover_esc_check.py <DesktopAgent.exe> <SupProbe.exe> [key name shown in the note, default ESC]
import subprocess, json, sys, time, os
E, P = sys.argv[1], sys.argv[2]; KEY = sys.argv[3] if len(sys.argv) > 3 else "ESC"
LAD = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(E)))); ALOG = LAD + "/AgentEditor/desktop-agent/actions.log"
def run(exe, *a): return subprocess.run([exe, *a], capture_output=True, text=True, encoding='utf-8').stdout.strip()
class C:
    def __init__(s): s.p = subprocess.Popen([E, 'client'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding='utf-8')
    def call(s, m, params=None):
        s.p.stdin.write(json.dumps({"id": 1, "agent": "Yew test", "method": m, "params": params or {}}) + "\n"); s.p.stdin.flush()
        j = json.loads(s.p.stdout.readline()); return j.get("result", j)
    def close(s): s.p.stdin.close(); s.p.wait(10)
a = C(); n0 = len(open(ALOG, encoding='utf-8', errors='replace').read().splitlines()) if os.path.exists(ALOG) else 0
def say(t): a.call("clear_annotations"); a.call("create_annotation", {"items": [{"kind": "note", "rect": [700, 250, 4, 4], "text": t, "step": "!"}]})
try:
    say("Key check in 3 seconds: hands off the MOUSE, then press " + KEY + " when the next note says so."); time.sleep(3)
    r = a.call("takeover_start", {"reason": "Supervisor check: your " + KEY + " key ends the takeover"})
    if r.get("status") != "takeover": raise SystemExit("no lease: " + json.dumps(r))
    time.sleep(1.0); st = a.call("takeover_status")
    if not st.get("active"): print("lease ended before the note: " + json.dumps(st))
    else:
        say("PRESS " + KEY + " ONCE NOW"); t0 = time.time()
        while time.time() - t0 < 15:
            st = a.call("takeover_status")
            if not st.get("active"): break
            time.sleep(0.1)
        print(("PASS" if not st.get("active") and "key" in str(st.get("ended_by")).lower() + "key" * ("Esc" in str(st.get("ended_by"))) else "FAIL") + " %s ends the lease: after %.1f s, status %s" % (KEY, time.time() - t0, json.dumps(st)[:120]))
finally:
    try: a.call("takeover_end"); a.call("clear_annotations"); a.close()
    except Exception: pass
    if not run(P, "pointer").startswith("visible"): print("SAFETY NET: pointer still hidden ->", run(P, "restorepointer"))
new = open(ALOG, encoding='utf-8', errors='replace').read().splitlines()[n0:] if os.path.exists(ALOG) else ["(no actions.log at " + ALOG + ")"]
print("daemon log lines about the lease:"); [print("  " + l[:260]) for l in new if "takeover" in l.lower()][-6:]
