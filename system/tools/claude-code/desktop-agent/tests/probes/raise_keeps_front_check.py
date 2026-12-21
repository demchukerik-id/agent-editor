# Since build 13:07 a window an agent acts in is raised above the others so the user can watch. This checks that the
# raise never makes it the front (active) window. Classic apps only (SupTarget and Notepad, started by this script and
# shown behind every other window first); Store apps and Chrome are not started here (starting them takes the front).
# Waits for 30 s without user input. Does not end the daemon (another agent may be using it).
# Usage: python3 -I raise_keeps_front_check.py <DesktopAgent.exe> <SupProbe.exe>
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

if os.path.exists(LOG): os.remove(LOG)
pids = [int(run(E, "spawn", win(T), '"' + win(LOG) + '"').split()[0]), int(run(E, "spawn", "notepad.exe").split()[0])]; time.sleep(1.5); a = C()
try:
    for app, pick in (("suptarget", lambda l: 'Button "Plain button"' in l), ("notepad", lambda l: "] Document" in l)):
        W = json.loads(run(E, "call", json.dumps({"id": 1, "method": "list_windows", "params": {"app_name": app}})))["result"]["windows"][0]["window_id"]
        run(E, "place", W, "1000", "380", "790", "620"); time.sleep(0.5); z0 = run(P, "zorder", W).split()
        s = a.call("get_window_state", {"window_id": W, "max_elements": 400})
        if "elements" not in s: check(app + " read", False, json.dumps(s)[:160]); continue
        num = next(int(l.strip()[1:l.strip().index("]")]) for l in s["elements"].split("\n") if pick(l))
        step = {"op": "invoke", "element": num} if app == "suptarget" else {"op": "type_text", "element": num, "value": "raise check"}
        r = a.call("act", {"window_id": W, "snapshot_id": s["snapshot_id"], "verify": "none", "actions": [step]}); time.sleep(0.5); z1 = run(P, "zorder", W).split()
        tl = open(LOG, encoding='utf-8', errors='replace').read() if app == "suptarget" and os.path.exists(LOG) else ""
        check(app + ": raised, front window unchanged", r.get("status") == "done" and z1[2] == z0[2] and z1[2] != W.replace("0x", "") and "ACTIVATED" not in tl and int(z1[0]) < int(z0[0]),
              "act %s; place among windows %s of %s -> %s of %s; front before %s after %s; daemon focus_changed %s%s" % (r.get("status"), z0[0], z0[1], z1[0], z1[1], z0[2], z1[2], r.get("focus_changed"), "; target saw ACTIVATED" if "ACTIVATED" in tl else ""))
    a.call("click", {"coordinate": [1395, 690], "button": "left"})   # a point action inside the last window, for the same check
finally:
    a.close()
    for p in pids: subprocess.run(["taskkill.exe", "/PID", str(p), "/T", "/F"], capture_output=True)
    if os.path.exists(LOG): os.remove(LOG)
print("ALL PASS" if ok else "SOME FAILED")
