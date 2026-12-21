# App matrix: the same tasks, given in words only, to several models on real apps. For every run: done or not (checked
# from OUTSIDE: window title, text in the app, or the facts the answer must contain), tool calls, failed tool calls,
# tokens, seconds, and how often the front window changed.
# Apps this script starts itself: Notepad, a Chrome window with its own throwaway profile on tests/bench/
# app_matrix_testpage.html, a File Explorer window on a throwaway folder. Settings is used only if a Settings window is already
# open and not minimized (read-only tasks). Nothing of the user's own content is changed. Everything started is closed.
# Usage: python3 -I app_matrix.py <DesktopAgent.exe> <SupProbe.exe> [--models sonnet,haiku,codex] [--apps notepad,chrome,explorer,settings] [--now]
#        [--takeover]   the agents may use takeover (real mouse) when a reply says background_unavailable; the user keeps hands off
import subprocess, json, sys, time, os, re, threading, socket, shutil
E, P = sys.argv[1], sys.argv[2]
def opt(name, default):
    return sys.argv[sys.argv.index(name) + 1].split(",") if name in sys.argv else default
MODELS = opt("--models", ["sonnet"]); APPS = opt("--apps", ["notepad", "chrome", "explorer", "settings"])
MODEL_ID = {"sonnet": "claude-sonnet-5-5", "haiku": "claude-haiku-5-5", "opus": "claude-opus-5-5", "fable": "claude-fable-5-2"}
HERE = os.path.dirname(os.path.abspath(__file__)); TMPW = os.path.dirname(P)
win = lambda p: subprocess.run(["wslpath", "-w", p], capture_output=True, text=True).stdout.strip()
def run(exe, *a): return subprocess.run([exe, *a], capture_output=True, text=True, encoding='utf-8').stdout.strip()
def call(method, params): 
    try: return json.loads(run(E, "call", json.dumps({"id": 1, "method": method, "params": params}))).get("result", {})
    except Exception: return {}
def windows(name=None): return call("list_windows", {"app_name": name} if name else {}).get("windows", [])
def wait_clear():
    while True:
        try: st = json.loads(subprocess.run([E, "client"], input=json.dumps({"id": 1, "agent": "Yew test", "method": "takeover_status", "params": {}}) + "\n", capture_output=True, text=True, timeout=15).stdout).get("result", {})
        except Exception: st = {}
        quiet = st.get("seconds_since_other_agent_acted")
        if not st.get("active") and (quiet is None or quiet >= 60) and int(run(E, "idle")) >= 30000: return
        time.sleep(5)
def elements(W): return call("get_window_state", {"window_id": W, "max_elements": 1500}).get("elements", "")

PRE = ("Use the desktop MCP tools (mcp__desktop__*) for this task on the user's Windows PC. Work in the background: do not start a takeover. "
       "If a tool reply says the task cannot be done in the background, stop and say so. End with one line starting with RESULT: ")

if "--takeover" in sys.argv:   # second pass: the agent may use the real mouse and keyboard when the background is not enough
    PRE = ("Use the desktop MCP tools (mcp__desktop__*) for this task on the user's Windows PC. Work in the background where it works; "
           "when a tool reply says a step is not possible in the background, you may start a takeover for that step and end it right after. "
           "End with one line starting with RESULT: ")

if "--runplan" in sys.argv:   # research P3: the whole task as ONE run_plan with wait_for, not one step per call
    PRE = ("Use the desktop MCP tools (mcp__desktop__*) for this task on the user's Windows PC. Read the window once, then send the WHOLE task as ONE computer run_plan "
           "(steps with wait_for where the app needs time), check the job with run_status until it has finished, and do not send single steps. "
           "End with one line starting with RESULT: ")
if "--batchsteps" in sys.argv:   # the baseline for P3: one batch or act per step of the task
    PRE = ("Use the desktop MCP tools (mcp__desktop__*) for this task on the user's Windows PC. Work in the background; do one step of the task per call "
           "(a computer batch or an act for that step), look at the reply, then do the next. Do not use run_plan. "
           "End with one line starting with RESULT: ")

def front_watch(stop, out):   # front window every 100 ms, in 2 s slices
    while not stop.is_set():
        for l in run(P, "track", "2000", "100").splitlines():
            f = l.split()
            if len(f) > 7: out.append((f[6], int(f[7])))   # front window, wall clock ms

def drive(model, prompt):
    t0 = time.time(); stop = threading.Event(); fronts = []; th = threading.Thread(target=front_watch, args=(stop, fronts)); th.start()
    r = {"calls": 0, "errors": 0, "tokens": 0, "answer": "", "unavailable": False, "log": [], "failed": []}; names = {}
    try:
        if model == "codex":
            o = subprocess.run(["codex", "exec", "--skip-git-repo-check", prompt], capture_output=True, text=True, timeout=300, cwd="/tmp", stdin=subprocess.DEVNULL, env=dict(os.environ, AGENT_NAME="Test " + model))
            txt = o.stdout + o.stderr; r["calls"] = len(re.findall(r"mcp: desktop/", txt)); r["answer"] = (re.findall(r"RESULT:.*", txt) or [txt.strip()[-200:]])[-1]
            m = re.search(r"tokens used[^\d]*([\d,]+)", txt); r["tokens"] = int(m.group(1).replace(",", "")) if m else 0; r["unavailable"] = "background_unavailable" in txt
        else:
            # read the stream line by line, so every tool call gets the wall-clock time it was issued
            pr = subprocess.Popen(["claude", "-p", prompt, "--model", MODEL_ID[model], "--allowedTools", "mcp__desktop", "--output-format", "stream-json", "--verbose"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, cwd="/tmp", stdin=subprocess.DEVNULL, env=dict(os.environ, AGENT_NAME="Test " + model))
            killer = threading.Timer(300, pr.kill); killer.start(); allout = []
            for line in pr.stdout:
                allout.append(line)
                try: j = json.loads(line)
                except Exception: continue
                for c in (j.get("message", {}).get("content") or []) if isinstance(j.get("message"), dict) else []:
                    if isinstance(c, dict) and c.get("type") == "tool_use":
                        i = c.get("input") or {}; r["log"].append((int(time.time() * 1000), (c.get("name") or "").replace("mcp__desktop__", "") + ":" + str(i.get("action") or [a.get("op") for a in (i.get("actions") or []) if isinstance(a, dict)] or "")))
            killer.cancel(); o = type("O", (), {"stdout": "".join(allout)})
            for line in o.stdout.splitlines():
                try: j = json.loads(line)
                except Exception: continue
                for c in (j.get("message", {}).get("content") or []) if isinstance(j.get("message"), dict) else []:
                    if isinstance(c, dict) and c.get("type") == "tool_use":
                        r["calls"] += 1; i = c.get("input") or {}; names[c.get("id")] = (c.get("name") or "").replace("mcp__desktop__", "") + " " + json.dumps(i, ensure_ascii=False)[:150]
                    if isinstance(c, dict) and c.get("type") == "tool_result":
                        body = json.dumps(c.get("content"), ensure_ascii=False)
                        if c.get("is_error") or '"error' in body or 'failed' in body[:300]:
                            r["errors"] += 1; r["failed"].append("%s  ->  %s" % (names.get(c.get("tool_use_id"), "?"), body[:240]))
                        if "background_unavailable" in body: r["unavailable"] = True
                if j.get("type") == "result":
                    u = j.get("usage") or {}; r["tokens"] = sum(int(u.get(k) or 0) for k in ("input_tokens", "output_tokens", "cache_creation_input_tokens"))   # without re-read cached context
                    r["answer"] = (re.findall(r"RESULT:.*", j.get("result") or "") or [(j.get("result") or "")[-200:]])[-1]; r["cost"] = j.get("total_cost_usd")
            if "background_unavailable" in o.stdout: r["unavailable"] = True
    except subprocess.TimeoutExpired: r["answer"] = "TIMEOUT after 300 s"
    stop.set(); th.join(); r["seconds"] = round(time.time() - t0); r["fronts"] = [f for f, _ in fronts]
    r["changes"] = [(fronts[i][0], fronts[i][1]) for i in range(1, len(fronts)) if fronts[i][0] != fronts[i - 1][0]]; r["front_changes"] = len(r["changes"])
    return r

started = []; rows = []
def close_all():
    for kind, v in started:
        if kind == "pid": subprocess.run(["taskkill.exe", "/PID", str(v), "/T", "/F"], capture_output=True)
        if kind == "hwnd": run(P, "close", v)
        if kind == "invokeclose":   # a window with no classic menu (also an administrator one): press its own Close button
            try:
                c = subprocess.Popen([E, "client"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8")
                def q2(m, pr): c.stdin.write(json.dumps({"id": 1, "agent": "Yew test", "method": m, "params": pr}) + "\n"); c.stdin.flush(); return json.loads(c.stdout.readline()).get("result", {})
                sn = q2("get_window_state", {"window_id": v, "max_elements": 400}); cl = [int(l.strip()[1:l.strip().index("]")]) for l in sn.get("elements", "").split("\n") if re.search(r'Button "Close', l)]
                if cl: q2("act", {"window_id": v, "snapshot_id": sn.get("snapshot_id", ""), "verify": "none", "actions": [{"op": "invoke", "element": cl[0]}]})
                c.stdin.close()
            except Exception: pass
        if kind == "menuexit":   # an administrator window: a normal program cannot close it; its own File > Exit through the helper can
            try:
                c = subprocess.Popen([E, "client"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8")
                def q(m, pr): c.stdin.write(json.dumps({"id": 1, "agent": "Yew test", "method": m, "params": pr}) + "\n"); c.stdin.flush(); return json.loads(c.stdout.readline()).get("result", {})
                sn = q("get_window_state", {"window_id": v, "max_elements": 40}); q("act", {"window_id": v, "snapshot_id": sn.get("snapshot_id", ""), "verify": "none", "actions": [{"op": "menu", "value": "File > Exit"}]}); c.stdin.close()
            except Exception: pass
def task(app, name, W, words, verify):
    for model in MODELS:
        r = drive(model, PRE + words); okv, why = verify(r)
        for f in r.get("failed", []): print("   failed call (%s, %s): %s" % (model, name, f), flush=True)
        took = W.replace("0x", "").upper() in [f.upper() for f in r["fronts"]]
        for f, t in r.get("changes", []):   # which tool call came last before the task window became the front window
            if f.upper() == W.replace("0x", "").upper():
                before = [c for c in r["log"] if c[0] <= t]
                print("   front window -> task window %d ms after the call %s" % ((t - before[-1][0]) if before else -1, before[-1][1] if before else "(none)"), flush=True)
        rows.append((app, name, model, "DONE" if okv else ("needs takeover" if r["unavailable"] else "FAIL"), r["calls"], r["errors"], r["tokens"], r["seconds"], r["front_changes"], "yes" if took else "no", why[:70], r["answer"][:80]))
        print(" | ".join(str(x) for x in rows[-1]), flush=True)

if "--now" not in sys.argv: wait_clear()
try:
    if "notepad" in APPS:
        pid = int(run(E, "spawn", "notepad.exe").split()[0]); started.append(("pid", pid)); time.sleep(1.5); W = windows("notepad")[0]["window_id"]; run(E, "place", W, "1000", "380", "790", "560")
        doc = lambda: (re.search(r'Document[^\n]*value="(.*?)"', elements(W)) or [None, ""])[1]
        task("notepad", "type a sentence", W, "In the Notepad window with id %s, type exactly this text: Matrix test 123" % W, lambda r: (doc() == "Matrix test 123", "text is %r" % doc()))
        task("notepad", "replace the text", W, "In the Notepad window with id %s, replace all of its text with exactly: second pass" % W, lambda r: (doc() == "second pass", "text is %r" % doc()))
    if "chrome" in APPS:
        prof = TMPW + "/matrix-chrome-profile"; page = "file:///" + win(HERE + "/app_matrix_testpage.html").replace("\\", "/")
        shutil.copy(HERE + "/app_matrix_testpage.html", TMPW + "/testpage.html"); page = "file:///" + win(TMPW + "/testpage.html").replace("\\", "/")
        o = run(E, "spawn", r"C:\Program Files\Google\Chrome\Application\chrome.exe", '--user-data-dir="%s" --no-first-run --no-default-browser-check --new-window "%s"' % (win(prof), page)); print("chrome spawn:", o)
        started.append(("pid", int(o.split()[0]))); time.sleep(4)
        cw = [w for w in windows("chrome") if w["window_title"].startswith("MATRIX")]
        if not cw: rows.append(("chrome", "setup", "-", "SKIPPED", 0, 0, 0, 0, 0, "-", "test Chrome window not found", ""))
        else:
            W = cw[0]["window_id"]; run(E, "place", W, "700", "200", "1100", "800")
            title = lambda: next((w["window_title"] for w in windows("chrome") if w["window_id"] == W), "")
            reset = lambda: None
            task("chrome", "press a button", W, "In the Chrome window with id %s (a test page titled MATRIX page), press the button labelled Alpha." % W, lambda r: (title().startswith("MATRIX alpha"), "title %r" % title()[:40]))
            task("chrome", "type and save", W, "In the Chrome window with id %s (a test page), type hello into the text field labelled Name, then press the Save button." % W, lambda r: (title().startswith("MATRIX saved:hello"), "title %r" % title()[:40]))
            task("chrome", "scroll and press", W, "In the Chrome window with id %s (a test page), scroll down to the bottom of the page and press the button labelled Omega." % W, lambda r: (title().startswith("MATRIX omega"), "title %r" % title()[:40]))
    if "explorer" in APPS:
        folder = TMPW + "/matrix-files"; shutil.rmtree(folder, ignore_errors=True); os.makedirs(folder + "/inner")
        for i, n in enumerate(["alpha.txt", "bravo.txt", "charlie.txt", "delta.txt", "echo.txt"]): open(folder + "/" + n, "w").write("x" * (100 * (i + 1) if n != "charlie.txt" else 9000))
        open(folder + "/inner/treasure.txt", "w").write("found")
        o = run(E, "spawn", r"C:\Windows\explorer.exe", '"%s"' % win(folder)); print("explorer spawn:", o); time.sleep(3)
        ew = [w for w in windows("explorer") if "matrix-files" in w["window_title"]]
        if not ew: rows.append(("explorer", "setup", "-", "SKIPPED", 0, 0, 0, 0, 0, "-", "test folder window not found", ""))
        else:
            W = ew[0]["window_id"]; started.append(("hwnd", W)); run(E, "place", W, "900", "300", "900", "600"); time.sleep(0.8)   # shown, not minimized
            task("explorer", "count and largest", W, "In the File Explorer window with id %s (folder matrix-files): how many files (not folders) are in it, and which file is the largest? Put in your RESULT line: COUNT=<number> LARGEST=<file name>" % W, lambda r: ("COUNT=5" in r["answer"].replace(" ", "") and "charlie" in r["answer"].lower(), "expected COUNT=5 LARGEST=charlie.txt"))
            task("explorer", "open a subfolder", W, "In the File Explorer window with id %s (folder matrix-files): open the subfolder named inner and tell me the name of the only file inside it. Put in your RESULT line: FILE=<file name>" % W, lambda r: ("treasure" in r["answer"].lower(), "expected FILE=treasure.txt"))
    if "settings" in APPS:
        # Settings: the agent gets no window id (a minimized Settings shows up as two entries; finding and restoring it is
        # part of the task). Read-only tasks. Skipped when no Settings window exists at all.
        if not [w for w in windows() if "settings" in w["app"]]: rows.append(("settings", "setup", "-", "SKIPPED", 0, 0, 0, 0, 0, "-", "no Settings window is open", ""))
        else:
            W = "0x0"; dev = subprocess.run(["cmd.exe", "/c", "hostname"], capture_output=True, text=True).stdout.strip()
            task("settings", "read the device name", W, "In the Windows Settings app, which is already open (it may be minimized): go to System, then About, and read the Device name. Put in your RESULT line: DEVICE=<name>", lambda r: (dev.lower() in r["answer"].lower(), "expected %s" % dev))
            task("settings", "scroll and read the OS build", W, "In the Windows Settings app, which is already open (it may be minimized): on System > About, find Windows specifications and read the OS build. Put in your RESULT line: BUILD=<number>", lambda r: ("19045" in r["answer"], "expected 19045.x"))
    # ---- wide sweep (2026-12-19): one or two apps per UI technology found on this PC -----------------------------
    def note(text):   # one line on screen before an app is opened
        try:
            subprocess.run([E, "client"], input=json.dumps({"id": 1, "agent": "Yew test", "method": "create_annotation", "params": {"items": [{"kind": "note", "rect": [700, 250, 4, 4], "text": text, "step": "!"}]}}) + "\n", capture_output=True, text=True, timeout=15); time.sleep(3)
            subprocess.run([E, "client"], input=json.dumps({"id": 1, "agent": "Yew test", "method": "clear_annotations", "params": {}}) + "\n", capture_output=True, text=True, timeout=15)
        except Exception: pass
    def find(app, title=None, tries=16):
        for _ in range(tries):
            ws = [w for w in windows(app) if w["app"] == app or app in w["app"]]
            if title: ws = [w for w in ws if title.lower() in w["window_title"].lower()]
            if ws: return ws[0]["window_id"]
            time.sleep(0.5)
        return None
    def skip(app, why): rows.append((app, "setup", "-", "SKIPPED", 0, 0, 0, 0, 0, "-", why, "")); print(app, "SKIPPED:", why, flush=True)
    ps = lambda cmd: subprocess.run(["powershell.exe", "-NoProfile", "-Command", cmd], capture_output=True, text=True, cwd="/mnt/c").stdout.strip()
    if "paint" in APPS:   # Win32 with a ribbon and a canvas
        note("App sweep: opening Paint (test window)"); o = run(E, "spawn", r"C:\Windows\System32\mspaint.exe"); time.sleep(2.5); W = find("mspaint")
        if not W: skip("paint", "window not found: " + o)
        else:
            started.append(("pid", int(o.split()[0]))); run(E, "place", W, "300", "150", "1100", "750"); time.sleep(0.5)
            size = (re.search(r'(\d+) . (\d+)px', elements(W)) or [""])[0]; nums = re.findall(r"\d+", size)
            if len(nums) != 2: nums = ["no-reference"]
            task("paint", "read the image size", W, "In the Paint window with id %s: find out the size of the picture (width and height in pixels). Put in your RESULT line: SIZE=<width>x<height>" % W, lambda r: ((len(nums) == 2 and all(n in r["answer"] for n in nums)) or (nums == ["no-reference"] and bool(re.search(r"SIZE=\d+x\d+", r["answer"].replace(" ", "")))), "expected %s" % (size or "any size: no reference value could be read")))
            shot = lambda tag: (call("screenshot", {"window_id": W, "path": win(TMPW + "/paint-%s.png" % tag)}), os.path.getsize(TMPW + "/paint-%s.png" % tag) if os.path.exists(TMPW + "/paint-%s.png" % tag) else 0)[1]
            for model in list(MODELS):
                MODELS[:] = [model]; b = shot("before")
                task("paint", "draw a line", W, "In the Paint window with id %s: draw one diagonal line across the white canvas." % W, lambda r: ((lambda aft: (abs(aft - b) > 200, "window picture %d -> %d bytes" % (b, aft)))(shot("after"))))
            MODELS[:] = opt("--models", ["sonnet"])
    if "vlc" in APPS:   # Qt
        vexe = r"C:\Program Files\VideoLAN\VLC\vlc.exe"; note("App sweep: opening VLC (test window)"); o = run(E, "spawn", vexe); time.sleep(3); W = find("vlc")
        if not W: skip("vlc", "window not found: " + o)
        else:
            started.append(("pid", int(o.split()[0]))); run(E, "place", W, "400", "200", "900", "600"); ver = ps("(Get-Item '%s').VersionInfo.ProductVersion" % vexe.replace("\\\\", "\\")).replace(",", ".")
            v3 = ".".join(ver.split(".")[:3])
            task("vlc", "read the version in About", W, "In the VLC media player window with id %s: open Help, then About, and read the version number of VLC. Put in your RESULT line: VERSION=<number>" % W, lambda r: (bool(v3) and v3 in r["answer"], "expected %s" % v3))
            task("vlc", "open Preferences", W, "In the VLC media player window with id %s: open the Preferences window (Tools menu)." % W, lambda r: (any("preferences" in w["window_title"].lower() for w in windows("vlc")), "a Preferences window %s" % ("exists" if any("preferences" in w["window_title"].lower() for w in windows("vlc")) else "does not exist")))
    if "calc" in APPS:   # UWP
        note("App sweep: opening Calculator (it will come to the front)"); subprocess.run(["cmd.exe", "/c", "start", "", "calc.exe"], capture_output=True, cwd="/mnt/c"); time.sleep(3); W = find("calculator") or find("applicationframehost", "Calculator")
        if not W: skip("calc", "window not found")
        else:
            started.append(("hwnd", W)); disp = lambda: " ".join(re.findall(r'"(Display is [^"]*)"', elements(W)))
            task("calc", "multiply", W, "In the Calculator window with id %s: work out 123 times 45 with the calculator's own buttons. Put in your RESULT line: ANSWER=<number>" % W, lambda r: ("5,535" in disp() or "5535" in disp(), "calculator shows %r" % disp()))
            task("calc", "switch to Scientific", W, "In the Calculator window with id %s: switch the calculator to Scientific mode." % W, lambda r: ("Scientific" in elements(W), "Scientific %s in the window" % ("is" if "Scientific" in elements(W) else "is not")))
    if "edge" in APPS:   # Chromium, second browser
        prof = TMPW + "/matrix-edge-profile"; shutil.copy(HERE + "/app_matrix_testpage.html", TMPW + "/testpage.html"); page = "file:///" + win(TMPW + "/testpage.html").replace("\\", "/")
        note("App sweep: opening an Edge test window"); o = run(E, "spawn", r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", '--user-data-dir="%s" --no-first-run --no-default-browser-check --new-window "%s"' % (win(prof), page)); time.sleep(5)
        ew = [w for w in windows("msedge") if w["window_title"].startswith("MATRIX")]
        if not ew: skip("edge", "test window not found: " + o)
        else:
            W = ew[0]["window_id"]; started.append(("pid", int(o.split()[0]))); run(E, "place", W, "700", "200", "1100", "800")
            title = lambda: next((w["window_title"] for w in windows("msedge") if w["window_id"] == W), "")
            task("edge", "press a button", W, "In the Edge window with id %s (a test page): press the button labelled Beta." % W, lambda r: (title().startswith("MATRIX beta"), "title %r" % title()[:40]))
            task("edge", "tick a box", W, "In the Edge window with id %s (a test page): tick the checkbox labelled Tick me." % W, lambda r: (title().startswith("MATRIX check:true"), "title %r" % title()[:40]))
    if "idle" in APPS:   # Tk: no accessibility tree at all
        py = ps("(Get-Command pythonw.exe -ErrorAction SilentlyContinue).Source") or r"C:\Users\demch\AppData\Local\Programs\Python\Python310\pythonw.exe"
        note("App sweep: opening Python IDLE (test window)"); o = run(E, "spawn", py, "-m idlelib"); time.sleep(5); W = find("pythonw")
        if not W: skip("idle", "window not found: " + o)
        else:
            started.append(("pid", int(o.split()[0]))); run(E, "place", W, "500", "200", "900", "600")
            task("idle", "run a line", W, "In the Python IDLE Shell window with id %s: type print(6*7) at the prompt, press Enter, and read what it prints. Put in your RESULT line: OUTPUT=<what it printed>" % W, lambda r: ("42" in r["answer"], "expected OUTPUT=42 (from the agent's own reading)"))
            task("idle", "read the version in About", W, "In the Python IDLE Shell window with id %s: open Help, then About IDLE, and read the Python version. Put in your RESULT line: PYTHON=<version>" % W, lambda r: (bool(re.search(r"PYTHON=3\.\d+\.\d+", r["answer"].replace(" ", ""))), "a 3.x.y version in the answer (IDLE runs on whichever Python pythonw resolves to)"))
    if "winforms" in APPS:   # WinForms: the supervisor's own test window, checked by its own log
        LOGF = TMPW + "/suptarget.log"
        if os.path.exists(LOGF): os.remove(LOGF)
        note("App sweep: opening a WinForms test window"); o = run(E, "spawn", win(TMPW + "/SupTarget.exe"), '"%s" noheal' % win(LOGF)); time.sleep(2); W = find("suptarget")
        if not W: skip("winforms", "window not found: " + o)
        else:
            started.append(("pid", int(o.split()[0]))); run(E, "place", W, "900", "300", "790", "620"); lg = lambda: open(LOGF, encoding="utf-8", errors="replace").read() if os.path.exists(LOGF) else ""
            for model in list(MODELS):
                MODELS[:] = [model]; n0 = len(lg())
                task("winforms", "tick and choose", W, "In the window titled SupTarget (id %s): tick the box 'Check me' if it is not ticked, and choose the option 'Radio two'." % W, lambda r: ("radio two True" in lg()[n0:] or "radio two True" in lg(), "log: %s" % ("radio two chosen" if "radio two True" in lg() else "no radio event")))
                n1 = len(lg())
                task("winforms", "drop-down and tab", W, "In the window titled SupTarget (id %s): choose 'blue' in the second drop-down list and switch to the tab named 'Tab three'." % W, lambda r: ("combo_select list blue" in lg()[n1:] and "tab Tab three" in lg()[n1:], "log: blue %s, tab three %s" % ("yes" if "combo_select list blue" in lg()[n1:] else "no", "yes" if "tab Tab three" in lg()[n1:] else "no")))
            MODELS[:] = opt("--models", ["sonnet"])
    if "taskmgr" in APPS:   # runs as administrator (auto-elevated)
        note("App sweep: opening Task Manager (administrator window, comes to the front)"); subprocess.run(["cmd.exe", "/c", "start", "", "taskmgr.exe"], capture_output=True, cwd="/mnt/c"); time.sleep(3); W = find("taskmgr")
        if not W: skip("taskmgr", "window not found in the list (administrator windows may not be listed)")
        else:
            started.append(("menuexit", W)); cpu = ps("(Get-CimInstance Win32_Processor).Name"); lp = ps("(Get-CimInstance Win32_Processor).NumberOfLogicalProcessors"); key = (re.search(r"i\d-\w+", cpu) or [cpu[:12]])[0]
            task("taskmgr", "read the processor name", W, "In the Task Manager window with id %s: go to the Performance tab, select CPU, and read the processor's name. Put in your RESULT line: CPU=<name>" % W, lambda r: (key.lower() in r["answer"].lower(), "expected %s" % key))
            task("taskmgr", "read logical processors", W, "In the Task Manager window with id %s: on Performance > CPU, read the number of logical processors. Put in your RESULT line: LOGICAL=<number>" % W, lambda r: (("=" + lp) in r["answer"].replace(" ", "") or (" " + lp) in r["answer"], "expected %s" % lp))
    RO = " This is a look-only task: do not change any setting, install, enable or remove anything."
    if "lively" in APPS:   # WinUI 3
        note("App sweep: opening Lively Wallpaper's window (it may come to the front)"); subprocess.run(["cmd.exe", "/c", "start", "", r"C:\Program Files\Lively Wallpaper\Lively.exe"], capture_output=True, cwd="/mnt/c"); time.sleep(5); W = find("lively")
        if not W: skip("lively", "window not found")
        else:
            started.append(("invokeclose", W))
            task("lively", "read the version", W, "In the Lively Wallpaper window with id %s: open its Settings or About page and read the version of Lively Wallpaper. Put in your RESULT line: VERSION=<number>.%s" % (W, RO), lambda r: ("2.2.1" in r["answer"], "expected 2.2.1.0"))
            task("lively", "count wallpapers", W, "In the Lively Wallpaper window with id %s: go to the Library page and count the wallpapers shown there. Put in your RESULT line: WALLPAPERS=<number>.%s" % (W, RO), lambda r: (bool(re.search(r"WALLPAPERS=\d+", r["answer"].replace(" ", ""))), "reported only, not checked from outside"))
    if "windhawk" in APPS:   # Electron-based and running as administrator
        W = find("windhawk", tries=2)
        if not W:
            note("App sweep: opening Windhawk's window (administrator; it may come to the front)"); subprocess.run(["cmd.exe", "/c", "start", "", r"C:\Program Files\Windhawk\windhawk.exe"], capture_output=True, cwd="/mnt/c"); time.sleep(6); W = find("windhawk", tries=10)
            if W: started.append(("invokeclose", W))
        if not W: skip("windhawk", "Windhawk's window did not open")
        else:
            task("windhawk", "read the version", W, "In the Windhawk window with id %s: find the version of Windhawk (About or Settings). Put in your RESULT line: VERSION=<number>. This is a look-only task: do not change any setting, install, enable or remove anything." % W, lambda r: ("1.7.3" in r["answer"], "expected 1.7.3"))
            task("windhawk", "count installed mods", W, "In the Windhawk window with id %s: go to the home page and count the installed mods. Put in your RESULT line: MODS=<number>. This is a look-only task: do not change any setting, install, enable or remove anything." % W, lambda r: (bool(re.search(r"MODS=\d+", r["answer"].replace(" ", ""))), "reported only, not checked from outside"))
finally:
    close_all(); time.sleep(1); shutil.rmtree(TMPW + "/matrix-files", ignore_errors=True); shutil.rmtree(TMPW + "/matrix-chrome-profile", ignore_errors=True); shutil.rmtree(TMPW + "/matrix-edge-profile", ignore_errors=True)
    for f in ("paint-before.png", "paint-after.png", "suptarget.log"):
        try: os.remove(TMPW + "/" + f)
        except OSError: pass
    try: os.remove(TMPW + "/testpage.html")
    except OSError: pass
print("\napp      | task                       | model  | outcome        | calls | failed | tokens  | s   | front changes | task window became front | check")
for r in rows: print("%-8s | %-26s | %-6s | %-14s | %5s | %6s | %7s | %3s | %13s | %-24s | %s" % (r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[8], r[9], r[10]))
d = sum(1 for r in rows if r[3] == "DONE"); print("done %d of %d runs" % (d, len([r for r in rows if r[3] != "SKIPPED"])))
