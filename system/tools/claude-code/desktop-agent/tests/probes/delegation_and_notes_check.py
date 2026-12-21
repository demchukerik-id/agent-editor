# Two live checks (2026-12-20, user away):
# A delegation: a Haiku worker (claude -p, name "Worker test") types into a test Notepad while this script supervises
#   through the desktop MCP server's own watch tool: start, pause_worker mid-task, resume_worker, read (contact sheet).
#   Checks: while paused the Notepad text does not grow and the worker gets "paused" replies; it grows again after resume.
# B teaching notes: create_annotation kinds circle, ink, bubble on the test Notepad; a screen capture is saved for reading.
# Usage: python3 -I delegation_and_notes_check.py <DesktopAgent.exe> <SupProbe.exe> <out dir (WSL path)>
import subprocess, json, sys, time, os, re, base64, threading
E, P, OUT = sys.argv[1], sys.argv[2], sys.argv[3]; os.makedirs(OUT, exist_ok=True)
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
def run(exe, *a): return subprocess.run([exe, *a], capture_output=True, text=True, encoding='utf-8').stdout.strip()
win = lambda p: subprocess.run(["wslpath", "-w", p], capture_output=True, text=True).stdout.strip()
srv = subprocess.Popen(["node", ROOT + "/server/index.mjs"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding='utf-8',
                       env=dict(os.environ, AGENT_NAME="Yew supervisor", DESKTOP_AGENT_EXE=E, DESKTOP_AGENT_PICTURES="/mnt/c/Users/demch/AppData/Local/AgentEditor/desktop-agent/pictures"))
nid = [0]
def rpc(method, params):
    nid[0] += 1; srv.stdin.write(json.dumps({"jsonrpc": "2.0", "id": nid[0], "method": method, "params": params}) + "\n"); srv.stdin.flush()
    while True:
        j = json.loads(srv.stdout.readline())
        if j.get("id") == nid[0]: return j.get("result", j)
def tool(name, args):
    r = rpc("tools/call", {"name": name, "arguments": args}); txt = " ".join(c.get("text", "") for c in r.get("content", []) if c.get("type") == "text")
    imgs = [c for c in r.get("content", []) if c.get("type") == "image"]; return txt, imgs
rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "yew-check", "version": "1"}})
pid = int(run(E, "spawn", "notepad.exe").split()[0]); time.sleep(1.5)
W = json.loads(run(E, "call", json.dumps({"id": 1, "method": "list_windows", "params": {"app_name": "notepad"}})))["result"]["windows"][0]["window_id"]
run(E, "place", W, "900", "250", "800", "600"); time.sleep(0.5); ln = lambda: int((run(P, "textlen", W).split() or ["0"])[0])
ok = True
def check(name, cond, detail):
    global ok; ok &= bool(cond); print(("PASS " if cond else "FAIL ") + name + ": " + detail, flush=True)
try:
    print("watch start:", tool("watch", {"action": "start", "every_s": 2.5})[0][:120])
    task = ("Use the desktop MCP tools (mcp__desktop__*). In the Notepad window with id %s type the numbers 1 to 40, each on its own line. "
            "Send ONE number per tool call (40 calls, no batching, no single long text), so the work can be watched. End with RESULT: done." % W)
    wout = []; wp = subprocess.Popen(["claude", "-p", task, "--model", "claude-haiku-5-5", "--allowedTools", "mcp__desktop", "--output-format", "stream-json", "--verbose"],
                                     stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, cwd="/tmp", stdin=subprocess.DEVNULL, env=dict(os.environ, AGENT_NAME="Worker test"))
    threading.Thread(target=lambda: [wout.append(l) for l in wp.stdout], daemon=True).start()
    t0 = time.time()
    while ln() < 12 and time.time() - t0 < 90: time.sleep(1)
    a = ln(); print("worker typed %d characters after %d s; pausing it" % (a, time.time() - t0))
    print("pause_worker:", tool("watch", {"action": "pause_worker", "agent": "Worker test"})[0][:160])
    time.sleep(3); b0 = ln(); time.sleep(15); b1 = ln()
    paused_replies = sum(1 for l in wout if "paused" in l and "tool_result" in l)
    check("A1 no typing while paused (15 s)", b1 == b0, "characters %d -> %d" % (b0, b1))
    check("A2 the worker's calls answer 'paused'", paused_replies > 0, "%d tool replies with 'paused'" % paused_replies)
    print("resume_worker:", tool("watch", {"action": "resume_worker", "agent": "Worker test"})[0][:160])
    t1 = time.time()
    while ln() <= b1 and time.time() - t1 < 60: time.sleep(1)
    check("A3 it continues after resume", ln() > b1, "characters %d -> %d, %d s after resume" % (b1, ln(), time.time() - t1))
    try: wp.wait(150)
    except Exception: wp.kill()
    txt, imgs = tool("watch", {"action": "read"}); print("watch read:", txt[:200].replace("\n", " "))
    for i, c in enumerate(imgs[:1]): open(OUT + "/watch-sheet.%s" % ("png" if "png" in c.get("mimeType", "") else "jpg"), "wb").write(base64.b64decode(c["data"]))
    check("A4 the watcher returns a contact sheet", bool(imgs), "%d picture(s), saved to %s" % (len(imgs), OUT))
    print("final text length %d; worker's last line: %s" % (ln(), (re.findall(r'RESULT:[^"\\\\]*', "".join(wout)) or ["?"])[-1][:80])); print("watch stop:", tool("watch", {"action": "stop"})[0][:80])
    # B teaching notes on the Notepad
    r = json.loads(run(E, "call", json.dumps({"id": 1, "method": "list_windows", "params": {"app_name": "notepad"}})))["result"]["windows"][0]["rect"]; x, y, w, h = r
    txt, _ = tool("create_annotation", {"items": [
        {"kind": "circle", "rect": [x + 20, y + 60, 160, 90], "text": "circle"},
        {"kind": "ink", "points": [[x + 250, y + 300], [x + 300, y + 250], [x + 350, y + 320], [x + 400, y + 260], [x + 450, y + 330]]},
        {"kind": "bubble", "rect": [x + 420, y + 120, 10, 10], "text": "This is an answer bubble from the test."}]})
    print("create_annotation:", txt[:200].replace("\n", " ")); time.sleep(1.5)
    run("/mnt/c/Users/demch/AppData/Local/AgentEditor/tools/screen/ScreenCapture.exe", "capture", "--target", "screen", "--out", win(OUT) + "\\notes.png")
    check("B1 notes picture taken", os.path.exists(OUT + "/notes.png"), "window at %s" % r)
    print("clear:", tool("clear_annotations", {})[0][:80])
finally:
    try: tool("watch", {"action": "resume_worker", "agent": "Worker test"})
    except Exception: pass
    try: srv.stdin.close()
    except Exception: pass
    subprocess.run(["taskkill.exe", "/PID", str(pid), "/T", "/F"], capture_output=True)
print("ALL PASS" if ok else "SOME FAILED")
