"""Spike B1/B2/B4: start a headless browser agent exactly as planned and probe it.

Prints one line per finding: login works, tool list, ping, interrupt, RSS, timings.
"""
import json, os, subprocess, sys, threading, time

STATE = os.path.expanduser("~/.local/state/agent-panel")
CWD = os.path.join(STATE, "agents", "spike")
MODEL = sys.argv[1] if len(sys.argv) > 1 else "sonnet"
cmd = ["claude", "-p", "--input-format", "stream-json", "--output-format", "stream-json",
       "--verbose", "--model", MODEL, "--tools", "", "--strict-mcp-config",
       "--mcp-config", os.path.join(STATE, "mcp.json"), "--allowedTools", "mcp__agent-panel__*",
       "--setting-sources", ""]
t0 = time.time()
p = subprocess.Popen(cmd, cwd=CWD, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                     stderr=subprocess.PIPE, text=True, bufsize=1)
events = []
cond = threading.Condition()

def reader():
    for line in p.stdout:
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        with cond:
            events.append((time.time() - t0, ev)); cond.notify_all()
threading.Thread(target=reader, daemon=True).start()

def send(text):
    p.stdin.write(json.dumps({"type": "user", "message": {"role": "user", "content": text}}) + "\n"); p.stdin.flush()

def wait(pred, timeout):
    end = time.time() + timeout
    with cond:
        while time.time() < end:
            for t, ev in events:
                if pred(ev): return t, ev
            cond.wait(1)
    return None, None

def rss():
    try: return int(open(f"/proc/{p.pid}/status").read().split("VmRSS:")[1].split()[0]) // 1024
    except Exception: return -1

def show_init():
    t, init = wait(lambda e: e.get("type") == "system" and e.get("subtype") == "init", 5)
    print("init_at_s", t and round(t, 1), "tools", init and init.get("tools"), "mcp", init and init.get("mcp_servers"),
      "model", init and init.get("model"), "apiKeySource", init and init.get("apiKeySource"), "cwd", init and init.get("cwd"))
ts = time.time() - t0
send("Say which tools you can call, by name, in one line. Then call ping with text hi and tell me its output.")
t, res = wait(lambda e: e.get("type") == "result", 120)
print("reply1_s", t and round(t - ts, 1), "is_error", res and res.get("is_error"), "text", res and str(res.get("result"))[:300])
print("usage1", res and res.get("usage"), "cost", res and res.get("total_cost_usd"))
print("rss_mb", rss())
show_init()
n = len(events)
ts = time.time() - t0
send("Count slowly from 1 to 400, one number per line, no tools.")
time.sleep(4)
p.stdin.write(json.dumps({"type": "control_request", "request_id": "int1", "request": {"subtype": "interrupt"}}) + "\n"); p.stdin.flush()
t, cr = wait(lambda e: e.get("type") == "control_response", 20)
print("interrupt_resp", t and round(t - ts, 1), cr)
t, res2 = wait(lambda e: e.get("type") == "result" and e is not res, 30)
print("result2", t and round(t - ts, 1), res2 and res2.get("subtype"), res2 and str(res2.get("result"))[:120])
ts = time.time() - t0
send("Reply with just the word ready.")
t, res3 = wait(lambda e: e.get("type") == "result" and e not in (res, res2), 60)
print("after_interrupt_s", t and round(t - ts, 1), res3 and str(res3.get("result"))[:80], "session", res3 and res3.get("session_id"))
p.stdin.close(); p.wait(timeout=20)
err = p.stderr.read()
print("exit", p.returncode, "stderr", err[-300:])
