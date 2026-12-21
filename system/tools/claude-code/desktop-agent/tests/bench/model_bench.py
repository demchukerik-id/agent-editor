# Model speed and quality bench (brief: docs/supervisor/brief-model-bench-2026-12-19.md).
# Setups: opus, sonnet, haiku (each alone), hybrid (Haiku drives; when the outside check fails Opus gets one rescue run
# with Haiku's answer and failed calls; both times are added), sonnet-old (the earlier sweep prompt, as a baseline).
# Tasks, each checked from OUTSIDE the agent:
#   google    search a fixed phrase in a throwaway-profile Chrome      -> window title is the Google results page
#   play      YouTube: search a fixed song, play the top result        -> the player's button says Pause + a watch title
#   pause     pause that song                                          -> the player's button says Play
#   (the player's own button is read, not the PC's media state: the user may be playing something of their own)
#   windhawk  (administrator window) go to another page and scroll, look-only -> the window's tree shows the other page
# Photopea drawing and the X task are separate (see the brief); they are not in this script yet.
# Every run waits for a quiet desktop (30 s without user input, no other agent acting). A run during which the user's
# own input ended a takeover is marked "interrupted", never "fail". Everything started here is closed again.
# The hybrid row needs no run of its own: it is Haiku's run plus one Opus rescue where Haiku failed.
# Usage: python3 -I model_bench.py <DesktopAgent.exe> <SupProbe.exe> [--setups haiku,sonnet,opus] [--no-hybrid] [--tasks google,play,pause,windhawk] [--now]
import subprocess, json, sys, time, os, re, threading, shutil
E, P = sys.argv[1], sys.argv[2]
def opt(name, default): return sys.argv[sys.argv.index(name) + 1].split(",") if name in sys.argv else default
SETUPS = [x for x in opt("--setups", ["haiku", "sonnet", "opus"]) if x != "hybrid"]; HYBRID = "--no-hybrid" not in sys.argv; TASKS = opt("--tasks", ["google", "play", "pause", "photopea"]); SKIP = set(opt("--skip", ["opus:photopea"]))   # Opus draws only as the hybrid rescue
MODEL_ID = {"opus": "claude-opus-5-5", "sonnet": "claude-sonnet-5-5", "haiku": "claude-haiku-5-5"}
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); TMPW = os.path.dirname(P)
LAD = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(E)))); ALOG = LAD + "/AgentEditor/desktop-agent/actions.log"
win = lambda p: subprocess.run(["wslpath", "-w", p], capture_output=True, text=True).stdout.strip()
def run(exe, *a): return subprocess.run([exe, *a], capture_output=True, text=True, encoding='utf-8').stdout.strip()
def call(method, params):
    try: return json.loads(run(E, "call", json.dumps({"id": 1, "method": method, "params": params}))).get("result", {})
    except Exception: return {}
def client(method, params):   # through the daemon (needed for administrator windows)
    try: return json.loads(subprocess.run([E, "client"], input=json.dumps({"id": 1, "agent": "Yew test", "method": method, "params": params}) + "\n", capture_output=True, text=True, timeout=30).stdout).get("result", {})
    except Exception: return {}
def windows(name=None): return call("list_windows", {"app_name": name} if name else {}).get("windows", [])
def media():
    o = subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", win(ROOT + "/native/media-controls.ps1"), "status"], capture_output=True, text=True, cwd="/mnt/c").stdout.strip()
    try: return json.loads(o.splitlines()[-1])
    except Exception: return {"state": "unknown", "sessions": -1}
def alog(): return open(ALOG, encoding="utf-8", errors="replace").read().splitlines() if os.path.exists(ALOG) else []
def wait_clear():
    if "--now" in sys.argv: return
    while True:
        st = client("takeover_status", {}); q = st.get("seconds_since_other_agent_acted")
        if not st.get("active") and (q is None or q >= 60) and int(run(E, "idle")) >= 30000: return
        time.sleep(5)
def note(text):
    client("create_annotation", {"items": [{"kind": "note", "rect": [700, 250, 4, 4], "text": text, "step": "!"}]}); time.sleep(3); client("clear_annotations", {})

NEW = ("Use the desktop MCP tools (mcp__desktop__*) for this task on the user's Windows PC. Be fast: do the whole task in as few calls as you can. "
       "Find the window with get_window_state and app_name. Put steps that belong together into ONE computer batch that ends with a single settled picture, "
       "and use wait inside a batch instead of pausing between calls. When a reply says a step is not possible in the background, start a takeover for it and end it right after. "
       "End with one line starting with RESULT: ")
OLD = ("Use the desktop MCP tools (mcp__desktop__*) for this task on the user's Windows PC. Work in the background where it works; "
       "when a tool reply says a step is not possible in the background, you may start a takeover for that step and end it right after. "
       "End with one line starting with RESULT: ")
PRICE = {}   # cost comes from the CLI's own total_cost_usd

def drive(model, prompt, name):
    t0 = time.time(); a0 = len(alog()); r = {"calls": 0, "failed": 0, "tokens": 0, "cost": 0.0, "answer": "", "errors": []}; names = {}
    pr = subprocess.Popen(["claude", "-p", prompt, "--model", MODEL_ID[model], "--allowedTools", "mcp__desktop", "--output-format", "stream-json", "--verbose"],
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, cwd="/tmp", stdin=subprocess.DEVNULL, env=dict(os.environ, AGENT_NAME=name))
    killer = threading.Timer(330, pr.kill); killer.start(); pr_out = ""
    for line in pr.stdout:
        pr_out += line if "user_active" in line else ""
        try: j = json.loads(line)
        except Exception: continue
        for c in (j.get("message", {}).get("content") or []) if isinstance(j.get("message"), dict) else []:
            if not isinstance(c, dict): continue
            if c.get("type") == "tool_use": r["calls"] += 1; names[c.get("id")] = (c.get("name") or "").replace("mcp__desktop__", "") + " " + json.dumps(c.get("input") or {}, ensure_ascii=False)[:140]
            if c.get("type") == "tool_result":
                body = json.dumps(c.get("content"), ensure_ascii=False)
                if (c.get("is_error") or '"error' in body or '\\"status\\": \\"failed' in body) and "background_unavailable" not in body:
                    r["failed"] += 1; r["errors"].append("%s -> %s" % (names.get(c.get("tool_use_id"), "?"), body[:200]))
        if j.get("type") == "result":
            u = j.get("usage") or {}; r["tokens"] = sum(int(u.get(k) or 0) for k in ("input_tokens", "output_tokens", "cache_creation_input_tokens")); r["cost"] = float(j.get("total_cost_usd") or 0)
            r["answer"] = (re.findall(r"RESULT:.*", j.get("result") or "") or [(j.get("result") or "")[-200:]])[-1]
    killer.cancel(); r["seconds"] = round(time.time() - t0, 1)
    r["interrupted"] = any("takeover_end" in l and "user" in l.split("takeover_end")[-1] for l in alog()[a0:]) or "user_active" in pr_out
    return r

TAG = opt("--tag", ["run4"])[0]
CELLS = set(opt("--cells", []))   # e.g. haiku:photopea,sonnet:google : when given, only these setup:task pairs run
def want(setup, task): return (not CELLS and task in TASKS and (setup + ":" + task) not in SKIP) or (setup + ":" + task) in CELLS
rows = []; started = []
def close_all():
    for kind, v in started:
        if kind == "pid": subprocess.run(["taskkill.exe", "/PID", str(v), "/T", "/F"], capture_output=True)
    started.clear(); time.sleep(1)   # the bench profile is kept between runs: a fresh profile gets Google's reCAPTCHA page

def row(setup, task, okv, why, r, used):
    out = "interrupted" if r["interrupted"] and not okv else ("done" if okv else "fail")
    rows.append({"setup": setup, "task": task, "outcome": out, "check": why, "seconds": r["seconds"], "calls": r["calls"], "failed": r["failed"], "tokens": r["tokens"], "cost": round(r["cost"], 4), "models": used, "score": r.get("score"), "answer": r["answer"][:200], "errors": r["errors"][:6]})
    print(" | ".join(str(rows[-1][k]) for k in ("setup", "task", "outcome", "seconds", "calls", "failed", "tokens", "cost", "check")), flush=True)
    json.dump({"rows": rows}, open(ROOT + "/docs/benchmarks/model-bench-2026-12-19-" + TAG + ".json", "w"), indent=1, ensure_ascii=False)   # kept after every run

def one(setup, task, words, check):
    pre = OLD if setup == "sonnet-old" else NEW; model = {"sonnet-old": "sonnet"}.get(setup, setup)
    r = drive(model, pre + words, "Bench " + setup); okv, why = check(r); row(setup, task, okv, why, r, model)
    # The hybrid setup costs no extra Haiku run: it is Haiku's own run, plus one Opus rescue only where Haiku failed.
    if setup == "haiku" and HYBRID:
        h = dict(r); used = "haiku"
        if not okv and not r["interrupted"]:
            r2 = drive("opus", NEW + words + "\n\nAn earlier attempt at this task did not finish it. Its last answer: " + r["answer"][:300] + "\nIts failed calls: " + " | ".join(r["errors"])[:600] + "\nFinish the task from the current state.", "Bench hybrid rescue")
            okv, why = check(r2); used = "haiku+opus"
            for k in ("calls", "failed", "tokens", "cost", "seconds"): h[k] = round(r[k] + r2[k], 4)
            h["answer"] = r2["answer"]; h["errors"] = r["errors"] + r2["errors"]; h["interrupted"] = r2["interrupted"]
        row("hybrid", task, okv, why, h, used)
    return okv

def player(W):
    # Built from a real YouTube watch page read on 2026-12-19 (through the daemon, which wakes the page's elements):
    #   advert on:  Button "Skip" #skip-button, Group #ad-badge   ("Skip navigation", the "Sponsored" cards and a
    #               "My Ad Center" button are on the page all the time and mean nothing: second capture, 81 s)
    #   the video:  Slider "Seek slider" value="... 0 Minutes 12 Seconds of 3 Minutes 33 Seconds"
    # Playing = the slider's position moves between two reads 2.5 s apart; paused = it does not.
    def read():
        el = client("get_window_state", {"window_id": W, "max_elements": 2500}).get("elements", "")
        ad = bool(re.search(r'#skip-button|#ad-badge', el))
        m = re.search(r'Seek slider"[^\n]*?(\d+) Minutes (\d+) Seconds of (\d+) Minutes (\d+) Seconds', el)
        return ad, (int(m.group(1)) * 60 + int(m.group(2)), int(m.group(3)) * 60 + int(m.group(4))) if m else None
    ad1, p1 = read(); time.sleep(2.5); ad2, p2 = read()
    if ad1 or ad2:   # say which sign was seen, so a wrong "ad showing" can be traced without another run
        el = client("get_window_state", {"window_id": W, "max_elements": 2500}).get("elements", "")
        return "ad showing (" + "; ".join(l.strip()[:60] for l in el.split("\n") if re.search(r'#skip-button|#ad-badge', l))[:150] + ")"
    if not p1 or not p2: return "unknown"
    if p2[1] < 60: return "ad showing"   # a clip under a minute in the player is the advert, the song is 3:33
    return "playing" if p2[0] > p1[0] else "paused"
PHRASE = "desktop agent matrix bench 7421"; SONG = "Rick Astley Never Gonna Give You Up official video"
m0 = media(); print("media before the bench:", m0, flush=True)
try:
    for setup in SETUPS:
        W = None
        if any(want(setup, t) for t in ("google", "play", "pause", "photopea")):
            wait_clear(); note("Model bench (%s): hands off mouse and keyboard, about 4 minutes; a song plays for a moment" % setup)
            o = run(E, "spawn", r"C:\Program Files\Google\Chrome\Application\chrome.exe", '--user-data-dir="%s" --no-first-run --no-default-browser-check --new-window "about:blank"' % win(TMPW + "/bench-chrome-profile-kept")); time.sleep(4)
            cw = [w for w in windows("chrome") if "about:blank" in w["window_title"]]
            if not cw: print("chrome test window not found:", o); continue
            W = cw[0]["window_id"]; started.append(("pid", int(o.split()[0]))); run(E, "place", W, "500", "120", "1300", "900")
            title = lambda: next((w["window_title"] for w in windows("chrome") if w["window_id"] == W), "")
            def settled():   # the title is the address while the page loads: give it up to 8 s
                for _ in range(16):
                    t = title()
                    if not t.startswith("http") and "Untitled" not in t: return t
                    time.sleep(0.5)
                return title()
            if want(setup, "google"):
                ph = "%s %d" % (PHRASE, int(time.time()) % 100000)   # a new phrase per run
                def gcheck(r):
                    t = settled()
                    if "unusual traffic" in r["answer"].lower() or "captcha" in r["answer"].lower() or "sorry" in t.lower(): r["interrupted"] = True; return (False, "Google showed its robot check; not the model's fault")
                    return (ph in t and "Google" in t, "title %r" % t[:60])
                one(setup, "google", "In the Chrome window with id %s: go to Google and search for exactly: %s" % (W, ph), gcheck)
            if want(setup, "play"):
                played = one(setup, "play", "In the Chrome window with id %s: go to YouTube, search for: %s, and play the top result. If an advert plays first, skip it as soon as it can be skipped." % (W, SONG), lambda r: ((lambda m, t: (m == "playing" and "YouTube" in t and "Never Gonna" in t, "player %s, title %r" % (m, t[:50])))(player(W), title())))
                if want(setup, "pause"):
                    if not played: rows.append({"setup": setup, "task": "pause", "outcome": "not run", "check": "nothing was playing", "seconds": 0, "calls": 0, "failed": 0, "tokens": 0, "cost": 0, "models": "-", "answer": "", "errors": []})
                    else: one(setup, "pause", "In the Chrome window with id %s a song is playing on YouTube: pause it, and make sure it is paused, not playing." % W, lambda r: ((lambda m: (m == "paused", "player %s" % m))(player(W))))
            if want(setup, "photopea"):
                def pcheck(r):
                    png = TMPW + "/bench-draw-%s.png" % setup   # one picture per setup, kept for the report
                    try: os.remove(png)
                    except OSError: pass
                    client("screenshot", {"window_id": W, "path": win(png)}); sc = run(P, "drawscore", win(TMPW + "/ref.png"), win(png)) if os.path.exists(png) else "0 no window picture"
                    n = int((sc.split() or ["0"])[0]) if (sc.split() or ["x"])[0].isdigit() else 0; r["score"] = n
                    return (n >= 60, "drawing score %s" % sc[:70])
                run(P, "makeref", win(TMPW + "/ref.png"))
                one(setup, "photopea", "In the Chrome window with id %s: open photopea.com, make a new white picture 400 pixels wide and 300 high, and draw three flat, filled shapes on it: "
                    "a red rectangle in the upper left (about 130 wide and 90 high, starting near 40,50), a blue circle in the upper right (about 110 across, centred near 295,95), "
                    "and a green triangle in the lower middle (corners near 200,170, 120,270 and 280,270). Leave the finished picture visible in the window." % W, pcheck)
            close_all()
        if want(setup, "windhawk"):
            # Windhawk's window gives almost no element tree and a blank window picture, so the check is on the screen: six
            # areas inside the window are read before and after; a page change alters most of them. The window is brought
            # to the front first by a real click on its title bar (inside a short takeover), so the areas show Windhawk.
            WH = next((w for w in windows("windhawk")), None)
            if not WH:
                note("Model bench: opening Windhawk's window (administrator)"); subprocess.run(["cmd.exe", "/c", "start", "", r"C:\Program Files\Windhawk\windhawk.exe"], capture_output=True, cwd="/mnt/c")
                for _ in range(40):
                    time.sleep(0.5); WH = next((w for w in windows("windhawk")), None)
                    if WH: break
            if not WH: rows.append({"setup": setup, "task": "windhawk", "outcome": "skipped", "check": "Windhawk's window did not open", "seconds": 0, "calls": 0, "failed": 0, "tokens": 0, "cost": 0, "models": "-", "answer": "", "errors": []})
            else:
                wid = WH["window_id"]; x, y, w, h = WH["rect"]
                def front():
                    client("takeover_start", {"reason": "Model bench: bringing Windhawk's window to the front"}); client("real_click", {"window_id": wid, "coordinate": [w // 2, 12], "button": "left"}); client("takeover_end", {}); time.sleep(0.8)
                def areas(): return [run(P, "pixel", str(x + int(w * fx)), str(y + int(h * fy)), "40", "40") for fx, fy in ((0.15, 0.35), (0.5, 0.35), (0.8, 0.35), (0.15, 0.7), (0.5, 0.7), (0.8, 0.7))]
                front(); before = areas(); top0 = run(P, "zorder", wid).split()[0]
                def wcheck(r):
                    if run(P, "zorder", wid).split()[0] != "0": front()
                    after = areas(); changed = sum(1 for i in range(6) if before[i] != after[i])
                    return (top0 == "0" and changed >= 3, "screen areas changed: %d of 6 (window on top before: %s)" % (changed, top0 == "0"))
                # Each setup is asked for a different page than the one before it left open, so the screen must change; no blind
                # click of mine in an administrator window to reset it.
                page = {"haiku": "About", "sonnet": "Explore", "opus": "About"}.get(setup, "About")
                one(setup, "windhawk", "In the Windhawk window with id %s (it runs as administrator): open its %s page. Look only: do not switch, install, enable, remove or change anything." % (wid, page), wcheck)
finally:
    close_all(); m1 = media(); print("media after the bench:", m1, flush=True)
    json.dump({"build": time.strftime("%Y-%m-%d %H:%M"), "rows": rows}, open(ROOT + "/docs/benchmarks/model-bench-2026-12-19-" + TAG + ".json", "w"), indent=1, ensure_ascii=False)
print("\nsetup      | task     | outcome     | s     | calls | failed | tokens | cost $ | check")
for r in rows: print("%-10s | %-8s | %-11s | %5s | %5s | %6s | %6s | %6s | %s" % (r["setup"], r["task"], r["outcome"], r["seconds"], r["calls"], r["failed"], r["tokens"], r["cost"], r["check"][:70]))
