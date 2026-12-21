# Where does WordPad's slow tree read come from? Reads the tree minimized, then shown behind every other window
# (never activated), with SupProbe (reads only; no policy needed, WordPad is started by this test). Waits for idle.
import subprocess, sys, time, json
E, P = sys.argv[1], sys.argv[2]
def run(exe, *a): return subprocess.run([exe, *a], capture_output=True, text=True).stdout.strip()
def wait_clear():   # 30 s without user input, no takeover lease, and 60 s since any other agent acted (never draw into a live run)
    while True:
        try: st = json.loads(subprocess.run([E, "client"], input=json.dumps({"id": 1, "agent": "Yew test", "method": "takeover_status", "params": {}}) + "\n", capture_output=True, text=True, timeout=15).stdout).get("result", {})
        except Exception: st = {}
        quiet = st.get("seconds_since_other_agent_acted")
        if not st.get("active") and (quiet is None or quiet < 0 or quiet >= 60) and int(run(E, "idle")) >= 30000: return
        time.sleep(5)
wait_clear()

pid = int(run(E, "spawn", r"C:\Program Files\Windows NT\Accessories\wordpad.exe").split()[0]); time.sleep(2)
try:
    W = json.loads(run(E, "call", json.dumps({"id": 1, "method": "list_windows", "params": {"app_name": "wordpad"}})))["result"]["windows"][0]["window_id"]
    print("minimized:\n" + run(P, "uia", W))
    print("place:", run(E, "place", W, "1100", "500", "800", "560")); time.sleep(1)
    print("shown behind other windows:\n" + run(P, "uia", W))
finally: subprocess.run(["taskkill.exe", "/PID", str(pid), "/T", "/F"], capture_output=True)
