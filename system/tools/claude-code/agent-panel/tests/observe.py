"""Observe a Claude for Chrome run: every N s screenshot its side panel and the page it drives."""
import base64, sys, time
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import cdp_util as u

tab, secs, every = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
end, i = time.time() + secs, 0
while time.time() < end:
    i += 1
    for t in u.targets():
        kind = "panel" if f"sidepanel.html?tabId={tab}" in t["url"] else "page" if t["type"] == "page" and "mail.google" in t["url"] else None
        if not kind:
            continue
        try:
            c = u.client(t)
            d = c.send_command("Page.captureScreenshot", {"format": "jpeg", "quality": 60}, timeout=8).get("result", {}).get("data")
            if d:
                open(f"/tmp/claude-1000/obs/{i:02d}-{kind}.jpg", "wb").write(base64.b64decode(d))
            c.close()
        except Exception as e:
            print(i, kind, "skip", e)
    time.sleep(every)
print("frames", i)
