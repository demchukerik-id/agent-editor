"""Turn a recorded run (run.json from watch_run.py) into rows of plain actions; used by compare."""
import json


def classify(e):
    a, api = e.get("args") or "", e["api"]
    if api == "tabs.update" and '"url"' in a:
        return "navigate", "Open " + json.loads(a)[1]["url"].replace("https://mail.google.com/mail/u/0/", "gmail/")
    if api == "tabs.update" and "muted" in a:
        return "setup", "Mute tab " + ("on" if "true" in a else "off")
    if api == "tabGroups.update":
        return "status", "Group title " + json.loads(a)[1]["title"]
    if api.startswith("debugger."):
        return "setup", api.replace("debugger.", "Debugger ")
    if api == "scripting.executeScript":
        fn = (json.loads(a).get("func") or "") if a.startswith("{") else ""
        if fn in ("cursor", "indicator"):
            return "visual", f"Page overlay: {fn}"
        if fn in ("outline", "text", "find", "center", "setValue", "href"):
            return "read", {"outline": "read_page", "text": "get_page_text", "find": "find", "center": "locate element",
                            "setValue": "set form value", "href": "read link"}[fn]
        if '"args":[true]' in a: return "visual", "Hide overlays for screenshot"
        if '/9j/' in a: return "visual", "Draw screenshot thumbnail"
        if '[false,null]' in a: return "read", "read_page"
        if '50000' in a and 'ref_' in a: return "read", "read_page subtree"
        if 'ref_' in a: return "read", "locate element"
        if '[50000,false]' in a: return "read", "get_page_text"
        return "read", "page script"
    if api == "debugger":
        j = json.loads(a); m, p = j["method"], j["params"]
        if m == "Page.captureScreenshot": return "screenshot", f"Screenshot q{p.get('quality')}"
        if m == "Runtime.evaluate": return "javascript", "JavaScript: " + p["expression"][:140]
        if m == "Input.dispatchMouseEvent" and p["type"] == "mousePressed": return "click", f"Mouse click ({round(p['x'])}, {round(p['y'])})"
        if m == "Input.insertText": return "type", "Type text"
        if m == "Input.dispatchKeyEvent" and p["type"] in ("keyDown", "rawKeyDown"): return "key", "Key " + p.get("key", "")
        if m == "Emulation.setFocusEmulationEnabled": return "setup", f"Focus emulation {'on' if p['enabled'] else 'off'}"
        if m == "Input.dispatchMouseEvent" and p["type"] == "mouseWheel": return "scroll", "Scroll"
        return None
    return None


def rows(run):
    out = []
    for i, e in enumerate(run["log"]):
        c = classify(e)
        if c:
            out.append({"i": i, "t": e["t"] / 1000, "kind": c[0], "text": c[1]})
    return out
