"""While Claude for Chrome works: poll its recorder, screenshot the page right after every click,
key press, scroll or navigation, and save the log plus the panel at the end. Stops when the
recorder has been quiet for QUIET seconds after at least one action."""
import base64, json, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import cdp_util as u

CFC = sys.argv[5] if len(sys.argv) > 5 else "fcoeoabgfenejglbffodgkkbkcdhcgfn"
tab, out, limit, quiet = int(sys.argv[1]), sys.argv[2], float(sys.argv[3]), float(sys.argv[4])
os.makedirs(out, exist_ok=True)
sw = u.client(next(t for t in u.targets() if t["type"] == "service_worker" and CFC in t["url"]))
seen, shots, last_new, t_start = 0, [], time.time(), time.time()
ACT = ("Input.dispatchMouseEvent", "Input.dispatchKeyEvent", "Input.insertText", "Page.navigate")

def page_shot(tag, tab_id):
    """Screenshot the tab the action went to (agents open several tabs)."""
    url = u.ev(sw, f"chrome.tabs.get({tab_id}).then(t=>t.url).catch(()=>null)")
    t = next((x for x in u.targets() if x["type"] == "page" and x["url"] == url), None) if url else None
    if not t:
        return None
    c = u.client(t)
    try:
        d = c.send_command("Page.captureScreenshot", {"format": "jpeg", "quality": 55}, timeout=8)["result"]["data"]
        name = f"{len(shots)+1:03d}-{tag}.jpg"
        open(os.path.join(out, name), "wb").write(base64.b64decode(d))
        return name
    except Exception:
        return None
    finally:
        c.close()

while time.time() - t_start < limit:
    log = json.loads(u.ev(sw, "JSON.stringify(self.__vegaRec||[])") or "[]")
    new = log[seen:]
    for i, e in enumerate(new, seen):
        a = e.get("args") or ""
        if any(k in a for k in ACT) and ('"mousePressed"' in a or '"keyDown"' in a or "insertText" in a or "Page.navigate" in a or "mouseWheel" in a):
            time.sleep(0.35)
            try:
                tid = json.loads(a).get("tab") or tab
            except ValueError:
                tid = tab
            name = page_shot(str(i), tid)
            if name:
                shots.append({"i": i, "file": name, "t": e["t"]})
    if new:
        last_new = time.time()
    seen = len(log)
    if seen and time.time() - last_new > quiet:
        break
    time.sleep(0.4)

log = json.loads(u.ev(sw, "JSON.stringify(self.__vegaRec||[])") or "[]")
json.dump({"log": log, "shots": shots, "wall_s": round(time.time() - t_start, 1)}, open(os.path.join(out, "run.json"), "w"), indent=1)
print(f"{len(log)} recorded calls, {len(shots)} page shots, {time.time()-t_start:.0f}s")
