"""Watch an agent tab for an overlay (the cursor by default, or the id given) and screenshot the page while it shows (T4 on real Chrome)."""
import base64, sys, time
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import cdp_util as u

url_part, out, secs = sys.argv[1], sys.argv[2], float(sys.argv[3] if len(sys.argv) > 3 else 40)
watch = sys.argv[4] if len(sys.argv) > 4 else "__agent_panel_cursor"
end = time.time() + secs
while time.time() < end:
    t = next((x for x in u.targets() if x["type"] == "page" and url_part in x["url"]), None)
    if t:
        c = u.client(t)
        try:
            pos = u.ev(c, "(()=>{const c=document.getElementById('" + watch + "');return c&&c.style.opacity!=='0'?(c.style.transform||'shown'):null})()")
            if pos:
                time.sleep(0.5)
                data = c.send_command("Page.captureScreenshot", {"format": "png"})["result"]["data"]
                open(out, "wb").write(base64.b64decode(data))
                print("cursor at", pos, "->", out)
                sys.exit(0)
        except Exception:
            pass
        finally:
            c.close()
    time.sleep(0.4)
print("no cursor seen"); sys.exit(1)
