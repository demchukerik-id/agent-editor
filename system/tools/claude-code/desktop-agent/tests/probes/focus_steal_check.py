# Which background steps bring the app to the front? Runs every op the tree offers on every control of SupTarget.exe
# (a test window this script starts minimized), minimized and then shown behind the other windows.
# Truth comes from the target's own log: "ACTIVATED" = it became the front window; any other new line = the step arrived.
# A step that steals the front is undone by the target itself (it minimizes after 300 ms).
# Waits for 30 s without user input (--now skips that). Usage: python3 -I focus_steal_check.py <DesktopAgent.exe> <SupProbe.exe> [--now]
import subprocess, json, sys, time, os, re
E, P = sys.argv[1], sys.argv[2]; T = os.path.dirname(P) + "/SupTarget.exe"; LOG = os.path.dirname(P) + "/suptarget.log"
LAD = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(E)))); POL = LAD + "/AgentEditor/desktop-agent/policy.json"
win = lambda p: subprocess.run(["wslpath", "-w", p], capture_output=True, text=True).stdout.strip()
def run(exe, *a): return subprocess.run([exe, *a], capture_output=True, text=True, encoding='utf-8').stdout.strip()
def kill():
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
def log(): return open(LOG, encoding='utf-8', errors='replace').read().splitlines() if os.path.exists(LOG) else []
LINE = re.compile(r'\[(\d+)\] (\w+)(?: "([^"]*)")?(?: #(\S+))?(?: \{([^}]*)\})?')
OPS = {"invoke": ["invoke"], "toggle": ["toggle"], "expand": ["expand", "collapse"], "select": ["select"], "scroll": ["scroll"]}
SKIP = ("Minimize", "Maximize", "Close", "Restore", "System")
def wait_clear():   # 30 s without user input, no takeover lease, and 60 s since any other agent acted (never draw into a live run)
    while True:
        try: st = json.loads(subprocess.run([E, "client"], input=json.dumps({"id": 1, "agent": "Yew test", "method": "takeover_status", "params": {}}) + "\n", capture_output=True, text=True, timeout=15).stdout).get("result", {})
        except Exception: st = {}
        quiet = st.get("seconds_since_other_agent_acted")
        if not st.get("active") and (quiet is None or quiet < 0 or quiet >= 60) and int(run(E, "idle")) >= 30000: return
        time.sleep(5)
if "--now" not in sys.argv: wait_clear()

# no approval cards since build 13:04: nothing to pre-approve, and the daemon is left running (another agent may use it)
if os.path.exists(LOG): os.remove(LOG)
o = run(E, "spawn", win(T), '"' + win(LOG) + '"'); print("spawn:", o); pid = int(o.split()[0]); rows = []
try:
    time.sleep(1.5); W = json.loads(run(E, "call", json.dumps({"id": 1, "method": "list_windows", "params": {"app_name": "suptarget"}})))["result"]["windows"][0]["window_id"]
    print("log at start:", log()); a = C(); a.call("set_speed", {"speed": "off"})
    for mode in ("minimized", "shown behind"):
        if mode != "minimized": print("place:", run(E, "place", W, "900", "420", "780", "600")); time.sleep(0.5)
        s = a.call("get_window_state", {"window_id": W, "max_elements": 3000})
        if "elements" not in s: print("read failed:", json.dumps(s)[:200]); break
        todo = []
        for l in s["elements"].split("\n"):
            m = LINE.search(l)
            if not m or not m.group(5) or (m.group(3) or "") in SKIP or m.group(2) in ("TitleBar", "Thumb"): continue
            for pat in m.group(5).split(","):
                for op in OPS.get(pat, []): todo.append((m.group(2), m.group(3) or "", op))
        if mode == "minimized": todo.append(("Menu", "Alpha > Alpha one", "menu")); todo.append(("Menu", "Beta > Beta check", "menu"))
        for (typ, name, op) in todo:
            try: s = a.call("get_window_state", {"window_id": W, "max_elements": 3000})
            except Exception: rows.append((mode, typ, name, op, "DAEMON GONE before this step", "?", "?", "")); time.sleep(1); a = C(); a.call("set_speed", {"speed": "off"}); continue
            num = None
            for l in s.get("elements", "").split("\n"):
                m = LINE.search(l)
                if m and m.group(2) == typ and (m.group(3) or "") == name: num = int(m.group(1)); break
            if "elements" not in s: rows.append((mode, typ, name, op, "READ FAILED: " + json.dumps(s)[:44], "", "", "")); continue
            if op != "menu" and num is None: rows.append((mode, typ, name, op, "element gone", "", "", "")); continue
            n0 = len(log()); step = {"op": op, "value": name} if op == "menu" else {"op": op, "element": num, "value": "down" if op == "scroll" else ""}
            try: r = a.call("act", {"window_id": W, "snapshot_id": s["snapshot_id"], "verify": "none", "actions": [step]})
            except Exception as ex:   # the daemon went away during this step: note it and connect again
                rows.append((mode, typ, name, op, "DAEMON GONE during this step", "?", "?", "; ".join(log()[n0:])[:60])); time.sleep(1); a = C(); a.call("set_speed", {"speed": "off"}); continue
            time.sleep(0.45); new = log()[n0:]; act = any("ACTIVATED" in x for x in new)
            if act: time.sleep(1.8)   # the target gives the front back after 1.5 s
            if act or any("Modal" in x or "Second" in x or "dialog" in x for x in new): time.sleep(1.4)   # let the target heal / the dialog close
            st = (r.get("steps") or [{}])[0]; ev = [x.split(" ", 1)[1] for x in new if "ACTIVATED" not in x and "deactivated" not in x and "HEAL" not in x]
            # since build 13:43 the reply lists every front-window change (front_changes), and changes that came after the
            # previous reply (late_front_changes): those count for the step before
            if r.get("late_front_changes") and rows and rows[-1][5] == "FRONT" and rows[-1][6] == "False": rows[-1] = rows[-1][:6] + ("late",) + rows[-1][7:]
            kinds = ",".join(sorted(set(str(c.get("kind")) for c in (r.get("front_changes") or []) if isinstance(c, dict))))
            told = bool(r.get("front_changes")) or r.get("focus_changed") or "focus_taken" in str(r.get("status")) or "opened_window" in str(r.get("status"))
            rows.append((mode, typ, name, op, r.get("status", "?") + " " + (st.get("method") or st.get("error", ""))[:42], "FRONT" if act else "-", (kinds or "True") if told else "False", "; ".join(ev)[:60]))
            if "ACTIVATED" in " ".join(log()[n0:]) and mode != "minimized": run(E, "place", W, "900", "420", "780", "600"); time.sleep(0.3)
    a.close()
except Exception as ex: print("test stopped early:", repr(ex)[:200])
finally:
    subprocess.run(["taskkill.exe", "/PID", str(pid), "/T", "/F"], capture_output=True)
print("%-12s | %-12s | %-18s | %-8s | %-52s | %-5s | %-13s | %s" % ("window", "control", "name", "op", "daemon says", "front", "daemon", "what the target logged"))
for r in rows: print("%-12s | %-12s | %-18s | %-8s | %-52s | %-5s | %-13s | %s" % (r[0], r[1][:12], r[2][:18], r[3], r[4], r[5], r[6], r[7]))
steal = [r for r in rows if r[5] == "FRONT"]; print("steps that took the front: %d of %d; of those the daemon reported: %d" % (len(steal), len(rows), sum(1 for r in steal if r[6] != "False" or "focus_taken" in r[4])))
print("front changes the daemon reported although the target stayed behind: %d" % sum(1 for r in rows if r[5] == "-" and r[6] not in ("False", "")))
if os.path.exists(LOG): os.remove(LOG)
