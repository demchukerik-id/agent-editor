# Regression checks for the review findings, on windows the test starts itself. Waits for 30 s without user input.
# F1 stop answers a card as "stopped" (never as a button); F6 stop survives a daemon restart; F3/F7 a console window is
# denied for reading and acting; F2 a line break into Notepad's multi-line edit needs no card; F9 the per-session pipe works.
import subprocess, json, sys, time, os, threading
E, LAD = sys.argv[1], sys.argv[2]
POL = LAD + "/AgentEditor/desktop-agent/policy.json"; FLAG = LAD + "/AgentEditor/desktop-agent/stopped.flag"
def run(*a): return subprocess.run([E, *a], capture_output=True, text=True).stdout.strip()
def kill():   # ends only the daemon (its pid from ping), never another DesktopAgent.exe (supervisor F12)
    out = subprocess.run([E, "client"], input='{"id":1,"method":"ping","params":{}}\n', capture_output=True, text=True).stdout
    try: pid = json.loads(out)["result"]["pid"]
    except Exception: return
    subprocess.run(["taskkill.exe", "/PID", str(pid), "/F"], capture_output=True)
class C:
    def __init__(s): s.p = subprocess.Popen([E, 'client'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding='utf-8')
    def call(s, m, params):
        s.p.stdin.write(json.dumps({"id": 1, "agent": "Test", "method": m, "params": params}) + "\n"); s.p.stdin.flush()
        return json.loads(s.p.stdout.readline())
    def close(s): s.p.stdin.close(); s.p.wait(10)
ok = True
def check(name, cond, detail): 
    global ok; ok &= bool(cond); print(("PASS " if cond else "FAIL ") + name + ": " + detail)
while int(run("idle")) < 30000: time.sleep(5)
had = open(POL).read() if os.path.exists(POL) else None
d = json.loads(had) if had else {}; d["notepad"] = "always"; json.dump(d, open(POL, "w"))
kill(); 
if os.path.exists(FLAG): os.remove(FLAG)
pids = []
try:
    # F2 + F9: newline into Notepad's multi-line edit runs without a card, over the per-session pipe
    pids.append(int(run("spawn", "notepad.exe").split()[0])); time.sleep(1)
    W = json.loads(run("call", '{"id":1,"method":"list_windows","params":{"app_name":"notepad"}}'))["result"]["windows"][0]["window_id"]
    a = C(); s = a.call("get_window_state", {"window_id": W, "max_elements": 40})["result"]
    doc = next(int(l.strip()[1:l.strip().index("]")]) for l in s["elements"].split("\n") if "Document" in l)
    t = time.time(); r = a.call("act", {"window_id": W, "snapshot_id": s["snapshot_id"], "actions": [{"op": "type_text", "element": doc, "value": "line1\nline2"}]})["result"]
    f2_s = time.time() - t   # only the newline act: the old check also counted R6, S1 (20000 chars) and R7 (Kestrel, 2026-12-20)
    s1 = a.call("get_window_state", {"window_id": W, "max_elements": 40})["result"]
    r1 = a.call("act", {"window_id": W, "snapshot_id": s1["snapshot_id"], "actions": [{"op": "set_value", "element": doc, "value": "Grüße 42 ✓"}]})["result"]
    back = next(l for l in a.call("get_window_state", {"window_id": W, "max_elements": 5})["result"]["elements"].split("\n") if "Document" in l)
    check("R6 text reads back exactly", 'value="Grüße 42 ✓"' in back, back.strip()[:80])
    s1 = a.call("get_window_state", {"window_id": W, "max_elements": 40})["result"]
    a.call("act", {"window_id": W, "snapshot_id": s1["snapshot_id"], "actions": [{"op": "set_value", "element": doc, "value": ""}, {"op": "type_text", "element": doc, "value": "Grüße 😀 ✓ 日本" + "x" * 20000}]})
    back = next(l for l in a.call("get_window_state", {"window_id": W, "max_elements": 5})["result"]["elements"].split("\n") if "Document" in l)
    check("S1 typed emoji and 20000 chars arrive", "Grüße 😀 ✓ 日本xxx" in back, back.strip()[:70])
    # R7: classic menus never open (they take the front window): UIA expand is refused, the menu op works in the background
    s7 = a.call("get_window_state", {"window_id": W, "max_elements": 120})["result"]
    fm = next(int(l.strip()[1:l.strip().index("]")]) for l in s7["elements"].split("\n") if 'MenuItem "Format"' in l)
    r7 = a.call("act", {"window_id": W, "snapshot_id": s7["snapshot_id"], "verify": "none", "actions": [{"op": "expand", "element": fm}]})["result"]
    r8 = a.call("act", {"window_id": W, "snapshot_id": s7["snapshot_id"], "verify": "none", "actions": [{"op": "menu", "value": "Format > Word Wrap"}, {"op": "menu", "value": "Format > Word Wrap"}]})["result"]
    check("R7 menus without the front window", "use_menu_op" in r7["steps"][0].get("error", "") and r8["status"] == "done" and not r8["focus_changed"] and not r7["focus_changed"], "%s / %s" % (r7["steps"][0].get("error", "")[:30], r8["status"]))
    # Word Wrap rebuilds Notepad's edit box and status bar: wait until it is back, then read the numbers again
    for _ in range(20):
        s = a.call("get_window_state", {"window_id": W, "max_elements": 40})["result"]
        if "Document" in s["elements"]: break
        time.sleep(0.1)
    doc = next(int(l.strip()[1:l.strip().index("]")]) for l in s["elements"].split("\n") if "Document" in l)
    check("F2 newline in Notepad", r["status"] == "done" and f2_s < 3 and not r["focus_changed"], "%s in %.1f s" % (r["status"], f2_s))
    # R2-1: Enter in Notepad's own multi-line edit (not a dialog) needs no card
    r = a.call("act", {"window_id": W, "snapshot_id": s["snapshot_id"], "actions": [{"op": "press_key", "element": doc, "value": "enter"}]})["result"]
    check("R2-1 Enter in Notepad", r["status"] == "done", r["status"])
    # R2-2: keys never go to a non-edit element (they would reach whatever has focus inside the app)
    s = a.call("get_window_state", {"window_id": W, "max_elements": 40})["result"]
    sb = next(int(l.strip()[1:l.strip().index("]")]) for l in s["elements"].split("\n") if "StatusBar \"" in l)
    s2 = a.call("get_window_state", {"window_id": W, "max_elements": 40})["result"]
    r = a.call("act", {"window_id": W, "snapshot_id": s2["snapshot_id"], "actions": [{"op": "press_key", "element": sb, "value": "space"}]})["result"]
    check("R2-2 no keys to non-edit", r["status"] == "failed" and "no_background_method" in r["steps"][0].get("error", ""), r["steps"][0].get("error", "")[:80])
    # R3-1: a raw carriage return as a key name is refused, not slipped past the Enter gate
    s3 = a.call("get_window_state", {"window_id": W, "max_elements": 40})["result"]
    r = a.call("act", {"window_id": W, "snapshot_id": s3["snapshot_id"], "actions": [{"op": "press_key", "element": doc, "value": "\r"}]})["result"]
    check("R3-1 raw CR key refused", r["status"] == "failed" and "unknown key" in r["steps"][0].get("error", ""), r["steps"][0].get("error", "")[:60])
    # R4-1: control characters (Ctrl+V paste) are refused, so the clipboard cannot be read through an edit box
    s4 = a.call("get_window_state", {"window_id": W, "max_elements": 40})["result"]
    r = a.call("act", {"window_id": W, "snapshot_id": s4["snapshot_id"], "actions": [{"op": "type_text", "element": doc, "value": "\u0016"}]})["result"]
    check("R4-1 paste character refused", r["status"] == "failed" and "control characters" in r["steps"][0].get("error", ""), r["steps"][0].get("error", "")[:60])
    # F3/F7: console window denied for reading
    out = run("spawn", r"C:\Windows\System32\cmd.exe"); pids.append(int(out.split()[0])); time.sleep(1)
    cw = [w for w in json.loads(run("call", '{"id":1,"method":"list_windows","params":{"app_name":"cmd"}}'))["result"]["windows"]]
    rs = a.call("get_window_state", {"window_id": cw[0]["window_id"]})["result"] if cw else {}
    check("R2-7 denied title hidden", cw and cw[0]["window_title"] == "", repr(cw[0]["window_title"] if cw else None))
    check("F7 read of a console denied", rs.get("status") == "denied", json.dumps(rs)[:120])
    # F1: stop while a card is up answers "stopped", never a button
    res = {}
    th = threading.Thread(target=lambda: res.update(a.call("ask_user", {"question": "Regression test", "detail": "closes by itself", "options": ["Cancel", "Send"], "wait_seconds": 10})))
    th.start(); time.sleep(1.5); b = C(); b.call("stop", {}); th.join(15)
    check("F1 stop on an open card", res.get("result", {}).get("status") == "stopped" and "answer" not in res.get("result", {}), json.dumps(res)[:160])
    # F6: stop survives a daemon restart
    a.close(); b.close(); kill(); time.sleep(0.5)
    a = C(); s = a.call("get_window_state", {"window_id": W, "max_elements": 5})["result"]
    check("F6 stop kept after restart", s.get("status") == "stopped", json.dumps(s)[:120])
    a.close()
finally:
    kill()
    if os.path.exists(FLAG): os.remove(FLAG)
    for p in pids: subprocess.run(["taskkill.exe", "/PID", str(p), "/T", "/F"], capture_output=True)
    if had is None: os.remove(POL)
    else: open(POL, "w").write(had)
print("ALL PASS" if ok else "SOME FAILED")
