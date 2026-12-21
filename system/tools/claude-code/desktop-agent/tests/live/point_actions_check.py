# Click, type and scroll at points in a covered test Notepad (window scope), plus a full-screen screenshot.
# Checks: the text arrives, every reply keeps the front window, the screenshot states its scale. Cleans up.
import subprocess, json, sys, time, os
E, POL = sys.argv[1:3]
def run(*a): return subprocess.run([E, *a], capture_output=True, text=True).stdout.strip()
had = open(POL).read() if os.path.exists(POL) else None
d = json.loads(had) if had else {}; d["notepad"] = "always"; json.dump(d, open(POL, "w"))
pid = int(run("spawn", "notepad.exe").split()[0]); time.sleep(1); ok = True
try:
    W = json.loads(run("call", '{"id":1,"method":"list_windows","params":{"app_name":"notepad"}}'))["result"]["windows"][0]["window_id"]
    run("place", W, "1150", "520", "620", "420")
    p = subprocess.Popen([E, "client"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8")
    def call(m, a): p.stdin.write(json.dumps({"id": 1, "agent": "Kestrel", "method": m, "params": a}) + "\n"); p.stdin.flush(); r = json.loads(p.stdout.readline()); return r.get("result", r)
    r = call("type_at", {"window_id": W, "coordinate": [200, 150], "text": "line 1\nline 2\n" + "x\n" * 60}); print("type_at", r); ok &= r.get("status") == "done" and not r.get("focus_changed")
    r = call("scroll", {"window_id": W, "coordinate": [200, 150], "scroll_direction": "down", "scroll_amount": 5}); print("scroll", r); ok &= r.get("status") == "done" and not r.get("focus_changed")
    r = call("click", {"window_id": W, "coordinate": [200, 150]}); print("click", r); ok &= r.get("status") == "done" and not r.get("focus_changed")
    r = call("screenshot", {"path": r"C:\Users\demch\AppData\Local\Temp\kestrel-shots\pix-screen.png"}); print("screenshot", r); ok &= "screen_per_picture_px" in r
    st = call("get_window_state", {"window_id": W, "max_elements": 5}); ok &= "line 1" in st["elements"]
    print("PASS" if ok else "FAIL"); p.stdin.close()
finally:
    subprocess.run(["taskkill.exe", "/PID", str(pid), "/F"], capture_output=True)
    if had is None: os.remove(POL)
    else: open(POL, "w").write(had)
