# Repro: does the menu op on SupTarget's classic menu end the daemon? Prints raw replies and whether the daemon lives.
# Waits for 30 s without user input. Usage: python3 -I menu_op_crash_repro.py <DesktopAgent.exe> <SupProbe.exe>
import subprocess, json, sys, time, os
E, P = sys.argv[1], sys.argv[2]; T = os.path.dirname(P) + "/SupTarget.exe"; LOG = os.path.dirname(P) + "/suptarget.log"
LAD = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(E)))); POL = LAD + "/AgentEditor/desktop-agent/policy.json"; FLAG = LAD + "/AgentEditor/desktop-agent/stopped.flag"
win = lambda p: subprocess.run(["wslpath", "-w", p], capture_output=True, text=True).stdout.strip()
def run(exe, *a): return subprocess.run([exe, *a], capture_output=True, text=True, encoding='utf-8').stdout.strip()
def one(method, params):   # a fresh client per call, so a dead daemon shows as an empty reply and a return code
    o = subprocess.run([E, "client"], input=json.dumps({"id": 1, "agent": "Yew test", "method": method, "params": params}) + "\n", capture_output=True, text=True, encoding='utf-8', timeout=90)
    return o.stdout.strip() or "EMPTY rc=%s stderr=%s" % (o.returncode, o.stderr.strip()[:200])
alive = lambda pid: str(pid) in subprocess.run(["tasklist.exe", "/FI", "PID eq %s" % pid], capture_output=True, text=True).stdout
def wait_clear():   # 30 s without user input, no takeover lease, and 60 s since any other agent acted (never draw into a live run)
    while True:
        try: st = json.loads(subprocess.run([E, "client"], input=json.dumps({"id": 1, "agent": "Yew test", "method": "takeover_status", "params": {}}) + "\n", capture_output=True, text=True, timeout=15).stdout).get("result", {})
        except Exception: st = {}
        quiet = st.get("seconds_since_other_agent_acted")
        if not st.get("active") and (quiet is None or quiet < 0 or quiet >= 60) and int(run(E, "idle")) >= 30000: return
        time.sleep(5)
wait_clear()

os.makedirs(os.path.dirname(POL), exist_ok=True); had = open(POL).read() if os.path.exists(POL) else None
d = json.loads(had) if had else {}; d["suptarget"] = "always"; json.dump(d, open(POL, "w"))
p0 = json.loads(one("ping", {}))["result"]["pid"]; subprocess.run(["taskkill.exe", "/PID", str(p0), "/F"], capture_output=True); time.sleep(0.5)
if os.path.exists(LOG): os.remove(LOG)
pid = int(run(E, "spawn", win(T), '"' + win(LOG) + '"').split()[0]); time.sleep(1.5)
try:
    W = json.loads(run(E, "call", json.dumps({"id": 1, "method": "list_windows", "params": {"app_name": "suptarget"}})))["result"]["windows"][0]["window_id"]
    dp = json.loads(one("ping", {}))["result"]["pid"]; one("set_speed", {"speed": "off"})
    s = json.loads(one("get_window_state", {"window_id": W, "max_elements": 3000}))["result"]
    print("menu lines in the tree:", [l.strip()[:60] for l in s["elements"].split("\n") if "Menu" in l][:8])
    for v in ("", "Alpha", "Alpha > Alpha one", "Beta > Beta check", "Edit > Paste"):
        r = one("act", {"window_id": W, "snapshot_id": s["snapshot_id"], "verify": "none", "actions": [{"op": "menu", "value": v}]})
        time.sleep(0.5); print("menu %-20r -> %s | daemon alive: %s | stop flag: %s" % (v, r[:230], alive(dp), os.path.exists(FLAG)))
        if not alive(dp): dp = json.loads(one("ping", {}))["result"]["pid"]; s = json.loads(one("get_window_state", {"window_id": W, "max_elements": 3000})).get("result", {}); print("  after restart, read:", json.dumps(s)[:120])
    print("target log:", open(LOG).read().replace("\r\n", " | ")[:400] if os.path.exists(LOG) else "none")
finally:
    try: subprocess.run(["taskkill.exe", "/PID", str(json.loads(one("ping", {}))["result"]["pid"]), "/F"], capture_output=True)
    except Exception: pass
    subprocess.run(["taskkill.exe", "/PID", str(pid), "/T", "/F"], capture_output=True)
    if os.path.exists(FLAG): os.remove(FLAG); print("removed a stop flag the test left")
    if os.path.exists(LOG): os.remove(LOG)
    if had is None: os.remove(POL)
    else: open(POL, "w").write(had)
