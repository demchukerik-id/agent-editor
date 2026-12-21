# Guided takeover test, part 2: real typing and keys (about 40 s, user at the PC, hands off until the last note).
# Real input goes only to SupTarget (started here, "noheal": it becomes the front window when the agent clicks into it,
# as any app would in takeover) and is proven by its own log and its text box value.
# Usage: python3 -I takeover_keys_check.py <DesktopAgent.exe> <SupProbe.exe>
#  Y1 typing while a denied window (editor, terminal) is in front is refused and nothing is typed
#  Y2 real click into the text box makes the target the front window; real_type text arrives exactly (accents, emoji)
#  Y3 real_key ctrl+a then typing replaces the text; no modifier left down
#  Y4 real_key enter arrives as one Return key
#  Y5 the user's Esc ends the lease ("user Esc"); pointer visible after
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
def say(text): a.call("clear_annotations"); a.call("create_annotation", {"items": [{"kind": "note", "rect": [700, 250, 4, 4], "text": text, "step": "!"}]})
def value():
    s = a.call("get_window_state", {"window_id": W, "max_elements": 3000}); l = next((x for x in s.get("elements", "").split("\n") if "#single" in x), "")
    m = re.search(r'value="(.*?)"', l); return m.group(1) if m else ""
if a.call("set_status", {"text": "Takeover typing test", "phase": "working"}).get("stopped"): print("BLOCKED: agents are stopped"); sys.exit(2)
if os.path.exists(LOG): os.remove(LOG)
pid = int(run(E, "spawn", win(T), '"' + win(LOG) + '" noheal').split()[0]); time.sleep(1.5)
try:
    W = json.loads(run(E, "call", json.dumps({"id": 1, "method": "list_windows", "params": {"app_name": "suptarget"}})))["result"]["windows"][0]["window_id"]
    run(E, "place", W, "1000", "380", "790", "620"); time.sleep(0.5)
    s = a.call("get_window_state", {"window_id": W, "max_elements": 3000}); btn = next(int(l.strip()[1:l.strip().index("]")]) for l in s["elements"].split("\n") if 'Button "Plain button"' in l)
    a.call("act", {"window_id": W, "snapshot_id": s["snapshot_id"], "verify": "none", "actions": [{"op": "invoke", "element": btn}]}); time.sleep(0.4)   # raises it, not activated
    s = a.call("get_window_state", {"window_id": W, "max_elements": 3000}); m = re.search(r'#single[^@\n]*@(-?\d+),(-?\d+),(\d+),(\d+)', s["elements"])
    tx, ty = int(m.group(1)) + int(m.group(3)) // 2, int(m.group(2)) + int(m.group(4)) // 2
    say("Typing test starts in 4 seconds: hands OFF mouse and keyboard until the next note (about 20 seconds)."); time.sleep(4)
    r = a.call("takeover_start", {"reason": "Supervisor typing test on the SupTarget test window"})
    if r.get("status") != "takeover": raise SystemExit("no lease: " + json.dumps(r))
    a.call("clear_annotations"); front0 = run(P, "track", "20", "10").splitlines()[0].split()[6]
    r = a.call("real_type", {"text": "zq"}); time.sleep(0.2)
    check("Y1 typing with a denied window in front is refused", "denied" in json.dumps(r), "front window %s | reply %s" % (front0, json.dumps(r)[:150]))
    r = a.call("real_click", {"coordinate": [tx, ty], "button": "left"}); time.sleep(0.4); front1 = run(P, "track", "20", "10").splitlines()[0].split()[6]
    text = "Grüße 😀 abc 123"
    r2 = a.call("real_type", {"text": text}); time.sleep(0.4); v = value()
    check("Y2 click into the box, typed text arrives exactly", front1.lower() == W.replace("0x", "").lower() and v == text, "front after the click %s (target %s) | typed reply %s | box holds %r" % (front1, W, json.dumps(r2)[:70], v))
    r = a.call("real_key", {"key": "ctrl+a"}); r2 = a.call("real_type", {"text": "x"}); time.sleep(0.3); v = value()
    held = [k for k, vk in (("shift", 0x10),) if run(P, "track", "20", "10").splitlines()[0].split()[8] == "1"]
    check("Y3 ctrl+a then typing replaces the text, no modifier left down", v == "x" and not held, "box holds %r | ctrl+a reply %s | shift down: %s" % (v, json.dumps(r)[:70], bool(held)))
    n0 = len(log()); r = a.call("real_key", {"key": "enter"}); time.sleep(0.3); keys = [x for x in log()[n0:] if x.startswith("key_down")]
    check("Y4 enter arrives as one Return key", len(keys) == 1 and "Return" in keys[0], "reply %s | target saw %s" % (json.dumps(r)[:70], keys))
    say("PRESS ESC ONCE NOW"); t0 = time.time(); stt = {}
    while time.time() - t0 < 15:
        stt = a.call("takeover_status")
        if not stt.get("active"): break
        time.sleep(0.2)
    a.call("clear_annotations"); ptr = run(P, "pointer")
    check("Y5 your Esc ends the lease, pointer visible", not stt.get("active") and "Esc" in str(stt.get("ended_by")) and ptr.startswith("visible"), "status %s | pointer %s" % (json.dumps(stt)[:90], ptr))
finally:
    try: a.call("takeover_end"); a.call("clear_annotations"); a.close()
    except Exception: pass
    subprocess.run(["taskkill.exe", "/PID", str(pid), "/T", "/F"], capture_output=True)
    if not run(P, "pointer").startswith("visible"): print("SAFETY NET: pointer still hidden ->", run(P, "restorepointer"))
    if os.path.exists(LOG): os.remove(LOG)
print("ALL PASS" if ok else "SOME FAILED")
