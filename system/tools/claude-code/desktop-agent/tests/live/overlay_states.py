# Live overlay test on the real screen with a test Notepad the test started (never the user's windows).
# Waits for 30 s without user input, shows the Notepad behind every window without activating it, types into it
# through the daemon, captures the screen with the cursor, highlight and pill, then shows the OK card for 3 s.
# Usage: python3 -I overlay_states.py <DesktopAgent.exe> <ScreenCapture.exe> <notepad window_id> <out dir (Windows path)>
import subprocess, json, sys, time
E, S, W, OUT = sys.argv[1:5]
def run(*a): return subprocess.run([E, *a], capture_output=True, text=True).stdout.strip()
for _ in range(60):
    if int(run("idle")) > 30000: break
    time.sleep(5)
else: sys.exit("user stayed active; not testing")
print("place:", run("place", W, "1180", "560", "560", "380"))
p = subprocess.Popen([E, 'client'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding='utf-8')
def call(m, params, i=[0]):
    i[0] += 1; p.stdin.write(json.dumps({"id": i[0], "agent": "Kestrel", "method": m, "params": params}) + "\n"); p.stdin.flush()
    return json.loads(p.stdout.readline())
s = call("get_window_state", {"window_id": W})["result"]
n = next(int(l.strip()[1:l.strip().index("]")]) for l in s["elements"].split("\n") if "Document" in l)
t = time.time()
r = call("act", {"window_id": W, "snapshot_id": s["snapshot_id"], "actions": [{"op": "set_value", "element": n, "value": ""}, {"op": "type_text", "element": n, "value": "Shipment: 3 boxes\nTo: Calgary\nCarrier: FedEx Ground", "label": "Typing the shipping note"}]})
print("act ms", round((time.time() - t) * 1000), json.dumps(r)[:400])
print(subprocess.run([S, "capture", "--target", "screen", "--out", OUT + "\\live-act.png"], capture_output=True, text=True).stdout[:200])
p2 = subprocess.Popen([E, 'client'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding='utf-8')
p2.stdin.write(json.dumps({"id": 1, "agent": "Kestrel", "method": "ask_user", "params": {"question": "Send this email?", "detail": "Test card from Kestrel. No need to click; it closes by itself.", "options": ["Send", "Not now", "Edit first"], "wait_seconds": 4}}) + "\n"); p2.stdin.flush()
time.sleep(1.5)
print(subprocess.run([S, "capture", "--target", "screen", "--out", OUT + "\\live-card.png"], capture_output=True, text=True).stdout[:200])
print("ask:", p2.stdout.readline().strip())
p.stdin.close(); p2.stdin.close(); p.wait(10); p2.wait(10)
