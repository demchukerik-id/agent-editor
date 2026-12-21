"""Small CDP helpers for tests: reach the bridge Chrome on the WSL gateway, eval in our extension."""
import json, subprocess, sys
sys.path.insert(0, "/home/demch/agent-editor/tools/bridge/daemon")
import cdp  # noqa: E402

G = subprocess.run(["sh", "-c", "ip route show default | awk '{print $3}'"], capture_output=True, text=True).stdout.strip()
EXT = open(__file__.rsplit("/", 1)[0] + "/../extension/EXTENSION_ID").read().strip()


def fix(u):
    return u.replace("127.0.0.1:9333", f"{G}:9334")


def targets():
    return cdp.list_targets(G, 9334)


def client(target):
    c = cdp.CDPClient(fix(target["webSocketDebuggerUrl"]))
    c.connect()
    return c


def ev(c, expr, gesture=False, timeout=30):
    r = c.send_command("Runtime.evaluate", {"expression": expr, "awaitPromise": True, "userGesture": gesture,
                                            "returnByValue": True}, timeout=timeout)
    res = r.get("result", {})
    if res.get("exceptionDetails"):
        return {"exception": res["exceptionDetails"].get("exception", {}).get("description")}
    return res.get("result", {}).get("value")


def ext_sw():
    return next(t for t in targets() if t["type"] == "service_worker" and EXT in t["url"])
