"""Screenshot the real side panel of an agent from the bridge Chrome (CDP on the panel's own target)."""
import base64, sys
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import cdp_util as u

agent, out = sys.argv[1], sys.argv[2]
t = next(x for x in u.targets() if u.EXT in x["url"] and f"agent={agent}" in x["url"])
c = u.client(t)
open(out, "wb").write(base64.b64decode(c.send_command("Page.captureScreenshot", {"format": "png"})["result"]["data"]))
c.close()
print(out)
