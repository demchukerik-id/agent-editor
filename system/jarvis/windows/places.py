"""Named places on the screen as exact rectangles, for screenshots: the agents' area, one agent's pane, a part of the side
panel, the editor's browser, a window, or any control by its name."""
import ctypes, difflib, os, re, subprocess, time
import comtypes, comtypes.client
import shot, uia, where

u = ctypes.windll.user32


def _names():
    """{tmux session: agent name}, the way the editor's tabs are called."""
    r = subprocess.run(where.bash("jarvis-chat names -"), capture_output=True, creationflags=0x08000000, timeout=15)
    return dict(l.split("\t", 1) for l in r.stdout.decode("utf-8", "replace").splitlines() if "\t" in l)


def editor():
    """{name: (left, top, right, bottom)} inside Agent Editor"""
    comtypes.CoInitialize()
    comtypes.client.GetModule("UIAutomationCore.dll")
    from comtypes.gen import UIAutomationClient as U
    a = comtypes.client.CreateObject("{ff48dba4-60ef-4201-aa87-54103eef594e}", interface=U.IUIAutomation)
    k = a.CreateCacheRequest()
    for p in (30005, 30003, 30001, 30012):
        k.AddProperty(p)
    f = a.ElementFromHandle(shot.window("Agent Editor")[0]).FindAllBuildCache(U.TreeScope_Descendants, a.CreateTrueCondition(), k)
    out, terms, tabs, heads = {}, [], [], []
    for i in range(f.Length):
        try:
            e = f.GetElement(i)
            r, c, n, t = e.CachedBoundingRectangle, e.GetCachedPropertyValue(30012) or "", e.CachedName or "", e.CachedControlType
        except comtypes.COMError:
            continue
        r = (r.left, r.top, r.right, r.bottom)
        if r[2] - r[0] < 5 or r[3] - r[1] < 5:
            continue
        if c.startswith("part editor modal"):
            out["editor browser"] = r
        elif c.startswith("part editor"):
            out["agents"] = r
        elif c.startswith("terminal xterm"):
            terms.append(r)
        elif t == 50019 and "selected" in c and r[1] >= 0:
            tabs.append((n.split(",")[0], r))
        elif c.startswith("pane-header"):
            heads.append((n.replace(" Section", "").lower(), r))
    names = _names()
    for r in terms:
        tab = min(tabs, key=lambda x: abs(x[1][3] - r[1]) + abs(x[1][0] - r[0]), default=None)
        if tab and abs(tab[1][3] - r[1]) < 12:
            out[names.get(tab[0], tab[0]).lower()] = (r[0], tab[1][1], r[2], r[3])
    heads.sort(key=lambda x: x[1][1])
    low = out.get("agents", (0, 0, 0, u.GetSystemMetrics(1)))[3]
    for i, (n, r) in enumerate(heads):
        out[n] = (r[0], r[1], r[2], heads[i + 1][1][1] if i + 1 < len(heads) else low)
    if heads and "agents" in out:
        out["side panel"] = (heads[0][1][0], 0, out["agents"][0], low)
    return out


SAME = {"agents": "agents area|agent panes|all agents|chats|agent chats|the agents|where the agents are|agents' chats|panes", "side panel": "sidebar|left panel|agent sessions panel|left side",
        "sessions": "sessions list|agents list|agent list", "browsers": "slots|browser slots", "editor browser": "browser in agent editor|editor's browser|browser window"}


def find(name):
    """(what it is, rectangle cut to the screen). Brings its window to the front when another one covers it."""
    want = re.sub(r"^(the|my|only|just)\s+|'s (pane|chat|window|tab)$|\s+(pane|chat)$", "", name.strip().lower()).strip()
    want = next((k for k, v in SAME.items() if want == k or want in v.split("|")), want)
    box, said, home = None, None, "Agent Editor"
    if shot.window("Agent Editor"):
        some = editor()
        near = want if want in some else next(iter(difflib.get_close_matches(want, some, 1, 0.72)), None)
        if near:
            box, said = some[near], near
    if not box:
        w = shot.window(name)
        if w:
            box, said, home = w[1], "window " + name, name
    if not box:
        for title in ("Agent Editor", "Google Chrome"):
            try:
                all_ = uia.read(title)[1]
            except ValueError:
                continue
            hit = [c for c in all_ if c[1].lower() == want] or [c for c in all_ if want in c[1].lower()]
            if hit:
                r = min(hit, key=lambda c: len(c[1]))[2]
                home = title
                box, said = (r[0] - 12, r[1] - 12, r[2] + 12, r[3] + 12), "'%s'" % min(hit, key=lambda c: len(c[1]))[1][:50]
                break
    if not box:
        raise ValueError("no place called '%s'. In Agent Editor there are: %s" % (name, ", ".join(editor()) if shot.window("Agent Editor") else "nothing, it is closed"))
    W, H = u.GetSystemMetrics(0), u.GetSystemMetrics(1)
    x, y = (max(0, box[0]) + min(W, box[2])) // 2, (max(0, box[1]) + min(H, box[3])) // 2
    top, want = u.GetAncestor(u.WindowFromPoint(uia.wintypes.POINT(x, y)), 2), shot.window(home)[0]
    if top != want and u.GetAncestor(top, 3) != want:
        shot.front(home)
        time.sleep(0.35)
    return said, (max(0, box[0]), max(0, box[1]), min(W, box[2]), min(H, box[3]))
