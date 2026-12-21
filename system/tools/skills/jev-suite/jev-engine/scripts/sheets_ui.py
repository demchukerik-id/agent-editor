"""Drive a Google Sheet through the browser, for the work Google account that
has no API credentials here.

The grid is a canvas: values cannot be read from the DOM and cells cannot be
typed into one by one at any useful speed. Everything below therefore works
through the parts of Sheets that are real DOM (the tab strip, the name box)
plus the real clipboard, which carries colours, bold and links with the values.
"""
import importlib.util, json, os, subprocess, sys, time, urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "scripts"))
_spec = importlib.util.spec_from_file_location("jev_agent", os.path.join(HERE, "jev_agent.py"))
ja = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(ja)
from win_clipboard import set_clipboard      # noqa: E402

CDP_PORT = 9334


def gateway():
    return subprocess.run(["ip", "route", "show", "default"],
                          capture_output=True, text=True).stdout.split()[2]


def connect(sheet_id, account="erik@mymagichealer.com"):
    gw = gateway()
    targets = json.loads(urllib.request.urlopen(f"http://{gw}:{CDP_PORT}/json", timeout=10).read())
    tab = next((t for t in targets if t.get("type") == "page" and sheet_id in t.get("url", "")), None)
    if not tab:
        jspec = importlib.util.spec_from_file_location("jev_run", os.path.join(HERE, "jev_run.py"))
        jr = importlib.util.module_from_spec(jspec); jspec.loader.exec_module(jr)
        tab = jr.open_tab_in_account(gw, CDP_PORT, account,
                                     f"https://docs.google.com/spreadsheets/d/{sheet_id}/edit")
    c = ja.CDPClient(tab["webSocketDebuggerUrl"]); c.connect()
    c.send_command("Runtime.enable")
    c.send_command("Page.bringToFront")
    for _ in range(60):
        if ja.ev(c, "!!document.querySelector('.docs-sheet-tab')"):
            break
        time.sleep(0.5)
    else:
        raise RuntimeError("the sheet never finished loading")
    return c, tab


def tabs(c):
    return json.loads(ja.ev(c, """JSON.stringify([...document.querySelectorAll('.docs-sheet-tab')]
        .map(t => ({name: (t.innerText||'').trim(), id: t.id, active: t.classList.contains('docs-sheet-active-tab')})))"""))


def key(c, **kw):
    for t in ("rawKeyDown", "keyUp"):
        p = dict(kw); p["type"] = t if t == "keyUp" else ("keyDown" if kw.get("text") else "rawKeyDown")
        c.send_command("Input.dispatchKeyEvent", p)
        time.sleep(0.05)


def click_el(c, js, settle=0.4):
    """Trusted click on the element the JS returns."""
    box = ja.ev(c, f"""(() => {{ const e = ({js}); if (!e) return null; e.scrollIntoView({{block: 'nearest'}});
        const r = e.getBoundingClientRect(); return JSON.stringify({{x: r.x + r.width/2, y: r.y + r.height/2}}); }})()""")
    if not box:
        return False
    p = json.loads(box)
    for t in ("mousePressed", "mouseReleased"):
        c.send_command("Input.dispatchMouseEvent", {"type": t, "x": p["x"], "y": p["y"],
                                                    "button": "left", "clickCount": 1})
        time.sleep(0.05)
    time.sleep(settle)
    return True


def select_tab(c, name):
    ok = click_el(c, f"""[...document.querySelectorAll('.docs-sheet-tab')].find(t => (t.innerText||'').trim() === {json.dumps(name)})""", settle=1.5)
    if not ok:
        return False
    for _ in range(20):
        if any(t["active"] and t["name"] == name for t in tabs(c)):
            return True
        time.sleep(0.3)
    return False


def add_tab(c, name):
    """New sheet at the end of the strip, renamed. Sheets names it Sheet<N>."""
    before = {t["name"] for t in tabs(c)}
    if not click_el(c, "document.querySelector('#docs-sheet-add-button, [aria-label=\"Add Sheet\"]')", settle=2.0):
        raise RuntimeError("no Add Sheet button")
    fresh = None
    for _ in range(30):
        now = tabs(c)
        new = [t for t in now if t["name"] not in before]
        if new:
            fresh = new[0]; break
        time.sleep(0.4)
    if not fresh:
        raise RuntimeError("the new sheet never appeared")
    rename_tab(c, fresh["name"], name)
    return fresh


def rename_tab(c, old, new):
    box = ja.ev(c, f"""(() => {{ const t = [...document.querySelectorAll('.docs-sheet-tab')].find(t => (t.innerText||'').trim() === {json.dumps(old)});
        if (!t) return null; const r = t.getBoundingClientRect(); return JSON.stringify({{x: r.x + r.width/2, y: r.y + r.height/2}}); }})()""")
    if not box:
        raise RuntimeError(f"no tab named {old}")
    p = json.loads(box)
    for t in ("mousePressed", "mouseReleased", "mousePressed", "mouseReleased"):
        c.send_command("Input.dispatchMouseEvent", {"type": t, "x": p["x"], "y": p["y"],
                                                    "button": "left", "clickCount": 2})
        time.sleep(0.06)
    time.sleep(1.0)
    c.send_command("Input.insertText", {"text": new})
    time.sleep(0.3)
    key(c, windowsVirtualKeyCode=13, key="Enter", code="Enter")
    time.sleep(1.2)
    return any(t["name"] == new for t in tabs(c))


def goto_cell(c, ref):
    """Jump the selection with the name box, which is real DOM."""
    if not click_el(c, "document.querySelector('#t-name-box')", settle=0.3):
        raise RuntimeError("no name box")
    ja.ev(c, "(() => { const b = document.querySelector('#t-name-box'); b.value = ''; })()")
    key(c, windowsVirtualKeyCode=65, key="a", code="KeyA", modifiers=2)
    c.send_command("Input.insertText", {"text": ref})
    time.sleep(0.2)
    key(c, windowsVirtualKeyCode=13, key="Enter", code="Enter")
    time.sleep(0.8)
    return ja.ev(c, "(document.querySelector('#t-name-box')||{}).value")


def last_cell(c):
    """Ctrl+End, then read the reference the name box shows."""
    key(c, windowsVirtualKeyCode=35, key="End", code="End", modifiers=2)
    time.sleep(1.0)
    return ja.ev(c, "(document.querySelector('#t-name-box')||{}).value")


def paste(c, text, html=None):
    set_clipboard(text, html)
    time.sleep(0.3)
    c.send_command("Input.dispatchKeyEvent", {"type": "rawKeyDown", "windowsVirtualKeyCode": 86,
                                              "key": "v", "code": "KeyV", "modifiers": 2,
                                              "commands": ["paste"]})
    time.sleep(0.1)
    c.send_command("Input.dispatchKeyEvent", {"type": "keyUp", "windowsVirtualKeyCode": 86,
                                              "key": "v", "code": "KeyV", "modifiers": 2})
    time.sleep(2.5)


def screenshot(c, path):
    r = c.send_command("Page.captureScreenshot", {"format": "png"})
    import base64
    open(path, "wb").write(base64.b64decode(r["result"]["data"]))
    return path
