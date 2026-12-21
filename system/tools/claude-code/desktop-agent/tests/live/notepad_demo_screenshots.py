# Visible demo of how a task looks: a test Notepad (shown behind every window, never activated), the cursor glides to
# the text box and types, then presses the Format menu and Word Wrap. Screenshots mid-way. Cleans up after.
import subprocess, json, sys, time, os
E, S, POL, OUT = sys.argv[1:5]
def run(*a): return subprocess.run([E, *a], capture_output=True, text=True).stdout.strip()
had = open(POL).read() if os.path.exists(POL) else None
d = json.loads(had) if had else {}; d["notepad"] = "always"; json.dump(d, open(POL, "w"))
pid = int(run("spawn", "notepad.exe").split()[0]); time.sleep(1)
try:
    W = json.loads(run("call", '{"id":1,"method":"list_windows","params":{"app_name":"notepad"}}'))["result"]["windows"][0]["window_id"]
    print("place", run("place", W, "1150", "520", "620", "420"))
    p = subprocess.Popen([E, "client"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8")
    def call(m, a): p.stdin.write(json.dumps({"id": 1, "agent": "Kestrel", "method": m, "params": a}) + "\n"); p.stdin.flush(); return json.loads(p.stdout.readline())["result"]
    s = call("get_window_state", {"window_id": W, "max_elements": 120})
    lines = s["elements"].split("\n"); num = lambda l: int(l.strip()[1:l.strip().index("]")])
    doc = num(next(l for l in lines if "Document" in l)); fmt = num(next(l for l in lines if 'MenuItem "Format"' in l))
    call("move_cursor", {"x": 700, "y": 400, "hold": False})
    t = time.time(); r = call("act", {"window_id": W, "snapshot_id": s["snapshot_id"], "actions": [{"op": "type_text", "element": doc, "value": "Desktop use, the way you would do it.", "label": "Typing a note"}]})
    print("type", r["status"], round(time.time() - t, 2), "s")
    import threading
    res = []
    th = threading.Thread(target=lambda: res.append(call("act", {"window_id": W, "snapshot_id": r["snapshot_id"], "actions": [{"op": "menu", "value": "Format > Word Wrap", "label": "Turning on Word Wrap"}]})))
    th.start(); time.sleep(0.75)
    subprocess.run([S, "capture", "--target", "screen", "--out", OUT + "\\look-press.png"], capture_output=True); th.join(10)
    time.sleep(0.5); subprocess.run([S, "capture", "--target", "screen", "--out", OUT + "\\look-after.png"], capture_output=True)
    print("menu", {k: v for k, v in res[0].items() if k in ("status", "focus_changed", "steps")} if res else None)
    p.stdin.close()
finally:
    subprocess.run(["taskkill.exe", "/PID", str(pid), "/F"], capture_output=True)
    if had is None: os.remove(POL)
    else: open(POL, "w").write(had)
