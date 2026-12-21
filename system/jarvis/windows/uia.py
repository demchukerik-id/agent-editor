"""The live map: what a window holds, by name, and press by name. Read from the programs themselves (UI Automation), so it
stays right when things move.
Also: close the picture windows inside Agent Editor (its file cards) in one step. Their × has no name programs can read, so it
is found by place: 15 px in from the card's right edge, level with its title. A card whose × lies past the screen's
edge is first moved to the left half."""
import ctypes, difflib, os, re, time
from ctypes import wintypes
import comtypes, comtypes.client
import shot

PICTURES = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp")
u = ctypes.windll.user32
u.WindowFromPoint.argtypes, u.WindowFromPoint.restype = [wintypes.POINT], ctypes.c_void_p
u.GetAncestor.argtypes, u.GetAncestor.restype = [ctypes.c_void_p, wintypes.UINT], ctypes.c_void_p


def cards():
    """[(file name, x, y of its ×)]"""
    comtypes.CoInitialize()
    comtypes.client.GetModule("UIAutomationCore.dll")
    from comtypes.gen import UIAutomationClient as U
    a = comtypes.client.CreateObject("{ff48dba4-60ef-4201-aa87-54103eef594e}", interface=U.IUIAutomation)
    top = shot.window("Agent Editor")
    if not top:
        raise ValueError("Agent Editor is not open")
    keep = a.CreateCacheRequest()
    keep.AddProperty(30005), keep.AddProperty(30003), keep.AddProperty(30001)
    f = a.ElementFromHandle(top[0]).FindAllBuildCache(U.TreeScope_Descendants, a.CreateOrCondition(
        a.CreatePropertyCondition(30003, 50020), a.CreatePropertyCondition(30003, 50030)), keep)
    title, page = {}, {}
    for i in range(f.Length):
        try:
            e = f.GetElement(i)
            n = e.CachedName or ""
            if n.lower().endswith(PICTURES):
                (title if e.CachedControlType == 50020 else page)[n] = e.CachedBoundingRectangle
        except comtypes.COMError:                           # gone while it was being read
            continue
    return [(n, page[n].right - 15, title[n].top + 7) for n in title if n in page]


def click(x, y, title="Agent Editor"):
    """One real click; the pointer goes back where it was."""
    want = shot.window(title)[0]

    def there():                                            # the window itself, or one it owns (the editor's browser)
        h = u.GetAncestor(u.WindowFromPoint(wintypes.POINT(x, y)), 2)
        return h == want or u.GetAncestor(h, 3) == want
    if not there():
        shot.front(title)
        time.sleep(0.25)
        if not there():
            raise ValueError("another window covers that place")
    old = wintypes.POINT()
    u.GetCursorPos(ctypes.byref(old))
    u.SetCursorPos(x, y)
    time.sleep(0.05)
    u.mouse_event(2, 0, 0, 0, None)
    time.sleep(0.03)
    u.mouse_event(4, 0, 0, 0, None)
    time.sleep(0.05)
    u.SetCursorPos(old.x, old.y)


def close_pictures(name=None):
    """Close every picture window, or the ones with `name` in the file name. Returns the names closed."""
    done, wide = [], u.GetSystemMetrics(0)
    for _ in range(12):
        some = [c for c in cards() if not name or name.lower() in c[0].lower()]
        if not some:
            return done
        n, x, y = some[-1]                                  # one at a time: the front one may cover the others
        if x >= wide - 2:
            path = os.path.join(shot.folder(), n)
            if os.path.exists(path):
                shot.show(path)
                time.sleep(0.5)
                n, x, y = next(c for c in cards() if c[0] == n)
        click(min(x, wide - 1), y)
        for _ in range(12):
            time.sleep(0.05)
            if n not in [c[0] for c in cards()]:
                done.append(n)
                break
        else:
            raise ValueError("%s did not close%s" % (n, ", closed before: " + ", ".join(done) if done else ""))
    return done


KIND = {50000: "button", 50019: "tab", 50004: "text box", 50011: "menu item", 50024: "row", 50002: "checkbox", 50005: "link", 50003: "drop-down",
        50007: "list item", 50013: "option", 50015: "slider"}
# What the editor's own controls do: (name as it starts, what it is for)
EDITOR = [("Browser 1", "browser slot 1: click shows that browser again, drop a browser here to park it"), ("Browser 2", "browser slot 2, same"),
          ("Agent Sessions", "left bar: the panel with groups, browsers and agents"), ("Agent Files", "left bar: files the agents made"),
          ("Browser", "left bar: browser panel"), ("Manage", "settings, bottom left"), ("REC", "record the screen"),
          ("Toggle Agent Canvas", "all agents side by side on one canvas"), ("Open Browser Window Over the Agents", "opens the editor's browser"),
          ("Views and More Actions", "more menu of this panel"), ("Switch to group", "show another group of agent tabs"), ("Pick a Day", "work of another day"),
          ("Agents: Open / Close", "list of agents to open or close"), ("Voice Library", "the agents' voices"), ("Dictations", "past dictations"),
          ("Close tab", "for an agent this closes its chat"), ("New Window", "the + beside the tabs: a new tab here"),
          ("Groups Section", "fold / unfold"), ("Browsers Section", "fold / unfold"), ("Sessions Section", "fold / unfold")]


def read(title):
    """read_once, again when the editor changes while it is being read (seen when a slot was parked right after a restart)."""
    for i in range(4):
        try:
            return read_once(title)
        except comtypes.COMError:
            if i == 3:
                raise ValueError("the window is busy, try once more")
            time.sleep(0.35)


def read_once(title):
    """[(kind, name, rect, own, element)] of every visible named control in the window with `title`."""
    comtypes.CoInitialize()
    comtypes.client.GetModule("UIAutomationCore.dll")
    from comtypes.gen import UIAutomationClient as U
    a = comtypes.client.CreateObject("{ff48dba4-60ef-4201-aa87-54103eef594e}", interface=U.IUIAutomation)
    top = shot.window(title)
    if not top:
        raise ValueError("no visible window with '%s' in its title" % title)
    keep = a.CreateCacheRequest()
    for p in (30005, 30003, 30001, 30013, 30002, 30022, 30031):
        keep.AddProperty(p)
    keep.AddPattern(10000)
    f = a.ElementFromHandle(top[0]).FindAllBuildCache(U.TreeScope_Descendants, a.CreateTrueCondition(), keep)
    pid = wintypes.DWORD()
    u.GetWindowThreadProcessId(ctypes.c_void_p(top[0]), ctypes.byref(pid))
    w, h, out = u.GetSystemMetrics(0), u.GetSystemMetrics(1), []
    for i in range(f.Length):
        try:
            e = f.GetElement(i)
            b, n = e.CachedBoundingRectangle, " ".join((e.CachedName or "").split())
            if not n or ord(n[0]) >= 0xE000:                    # an icon font's letter: its tooltip says more
                n = " ".join((e.GetCachedPropertyValue(30013) or "").split())
            x, y = (b.left + b.right) // 2, (b.top + b.bottom) // 2
            if n and b.right > b.left and 0 <= x < w and 0 <= y < h and not e.GetCachedPropertyValue(30022):
                out.append((e.CachedControlType, n, (b.left, b.top, b.right, b.bottom), e.GetCachedPropertyValue(30002) == pid.value, e))
        except comtypes.COMError:                           # gone while it was being read
            continue
    tab = None
    for i, (k, n, b, own, e) in enumerate(out):             # every Close says what it closes
        if k == 50019:
            tab = (n, b)
        elif k == 50000 and n.startswith("Close (") and tab and abs(tab[1][1] - b[1]) < 20:
            out[i] = (k, "Close tab '%s'" % tab[0].split(",")[0], b, own, e)
    return U, out


def controls(title="Agent Editor", find=None, page=False):
    """The map as text. In Agent Editor without `page`, the web page inside its browser is left out."""
    U, all_ = read(title)
    editor = "agent editor" in str(title).lower()
    w, h, seen, out = u.GetSystemMetrics(0), u.GetSystemMetrics(1), set(), []
    for i, (k, n, b, own, _) in enumerate(all_):
        kind, about = KIND.get(k), ""
        if editor and own and k == 50020 and b[0] < w * 0.2 and i + 1 < len(all_) and re.fullmatch(r"v\d+(\.\d+)*", all_[i + 1][1]):
            kind, about = "agent", "in the Sessions list: click opens the chat"
        if not kind or editor and not own and not page and not find:
            continue
        if editor and own:
            about = about or next((d for s, d in EDITOR if n.startswith(s)), "")
        if find and difflib.SequenceMatcher(None, find.lower(), n.lower()).ratio() < 0.6 and not all(t in (n + " " + about).lower() for t in find.lower().split()):
            continue
        key = (n, b[0] // 12, b[1] // 12)
        if key in seen:
            continue
        seen.add(key)
        out.append("%s '%s' at %.3f, %.3f%s" % (kind, n[:80], (b[0] + b[2]) / 2 / w, (b[1] + b[3]) / 2 / h, " (%s)" % about if about else ""))
    if not out:
        return "nothing called that here" if find else "this window names no controls; look at the screen instead"
    return "\n".join(out[:90]) + ("\n... %d more, ask with find" % (len(out) - 90) if len(out) > 90 else "")


def press(name, title="Agent Editor", only=None):
    """Press the control with this name: the program's own way when it is the editor's, else one real click."""
    U, all_ = read(title)
    want = name.lower().strip()
    can = [c for c in all_ if (c[0] in KIND or c[0] == 50020 and c[3]) and (only is None or only(c, all_))]
    hits = [c for c in can if c[1].lower() == want] or [c for c in can if want in c[1].lower()] or \
        [c for c in can if difflib.SequenceMatcher(None, want, c[1].lower()).ratio() > 0.75]
    places = {(c[2][0] // 12, c[2][1] // 12): c for c in reversed(hits)}
    if not places:
        raise ValueError("nothing called '%s' in %s" % (name, "Google Chrome" if isinstance(title, int) else title))
    if want.startswith("close") and not all(t in list(places.values())[0][1].lower() for t in re.findall(r"\w+", want)[1:]) or \
            re.fullmatch(r"close( tab| it| this)?", want) and any(c[1].startswith("Close tab") for c in can):
        raise ValueError("say what to close: " + "; ".join(sorted({c[1] for c in can if c[1].startswith("Close")})[:8]))
    if len(places) > 1 and (len({c[1] for c in places.values()}) > 1 or len(places) > 3 or want.startswith("close")):
        raise ValueError("several fit, say which: " + "; ".join("%s at %.2f, %.2f" % (c[1][:60], c[2][0] / u.GetSystemMetrics(0), c[2][1] / u.GetSystemMetrics(1)) for c in list(places.values())[:8]))
    k, n, b, own, e = sorted(places.values(), key=lambda c: (c[0] == 50020, c[2][1]))[0]
    if own and "agent editor" in str(title).lower() and e.GetCachedPropertyValue(30031):
        e.GetCachedPattern(10000).QueryInterface(U.IUIAutomationInvokePattern).Invoke()
    else:
        click((b[0] + b[2]) // 2, (b[1] + b[3]) // 2, title)
    return "pressed '%s'" % n[:80]


def browser(do, amount=None):
    """Size or move the editor's browser window. amount: 0-1, how much of the editor's width or height (0.15 at first)."""
    import json
    WORDS = {"maximize": "maximize", "restore": "restore", "left half": "left-half", "right half": "right-half", "open": ""}
    step = min(1.0, max(0.02, float(amount or 0.15)))
    if do in ("slot 1", "slot 2"):
        return park(int(do[-1]))
    if do in WORDS:
        place = WORDS[do]
    else:
        def now():
            U, all_ = read("Agent Editor")
            return next((c[2] for c in all_ if c[1] == "Browser" and c[0] == 50032), None)
        b, w = now(), window_rect()
        if not b:
            raise ValueError("the editor's browser is not open as a window (in a slot? press 'Browser 1' first)")
        W, H = min(w[2], u.GetSystemMetrics(0)) - w[0], min(w[3], u.GetSystemMetrics(1)) - w[1]
        x, y, bw, bh = b[0] - w[0], b[1] - w[1], b[2] - b[0], b[3] - b[1]
        x0, y0, w0, h0 = x, y, bw, bh
        if do in ("wider", "bigger"): bw += W * step
        if do in ("narrower", "smaller"): bw -= W * step
        if do in ("taller", "bigger"): bh += H * step
        if do in ("shorter", "smaller"): bh -= H * step
        if do == "bigger": x, y = min(x, W - bw - 4), min(y, H - bh - 4)      # grows from its top left corner while there is room
        if do == "left": x -= W * step
        elif do == "right": x += W * step
        elif do == "up": y -= H * step
        elif do == "down": y += H * step
        elif do == "center": x, y = (W - bw) / 2, (H - bh) / 2
        elif do not in ("wider", "narrower", "taller", "shorter", "bigger", "smaller"):
            raise ValueError("unknown: " + do)
        bw, bh = max(360, min(bw, W - 8)), max(260, min(bh, H - 8))
        goal = max(4, min(x, W - bw - 4)), max(4, min(y, H - bh - 4)), bw, bh
        gx, gy, gw, gh = goal                               # smooth first: drag its own bar and edges, exactly where they are
        try:
            if abs(gx - x0) + abs(gy - y0) > 3 and do in ("left", "right", "up", "down", "center"):
                glide((b[0] + min(b[2] - b[0] - 40, 270), b[1] + 11), gx - x0, gy - y0)
            elif abs(gw - w0) > 3 and abs(gh - h0) > 3:
                glide((b[2] - 3, b[3] - 3), gw - w0, gh - h0, 0.55)
            elif abs(gw - w0) > 3:
                glide((b[2] - 3, (b[1] + b[3]) // 2), gw - w0, 0, 0.5)
            elif abs(gh - h0) > 3:
                glide(((b[0] + b[2]) // 2, b[3] - 3), 0, gh - h0, 0.5)
            a = still(now)
            if a and max(abs(a[0] - w[0] - gx), abs(a[1] - w[1] - gy), abs(a[2] - a[0] - gw), abs(a[3] - a[1] - gh)) < 14:
                return "browser is now %d x %d at %d, %d (was %d x %d at %d, %d)" % (a[2] - a[0], a[3] - a[1], a[0], a[1], b[2] - b[0], b[3] - b[1], b[0], b[1])
        except ValueError as e:
            missed.append(str(e))                           # something is in front of it: place it without the glide
        for _ in range(2):                                  # the editor counts in its own zoomed pixels: measure, correct once
            place = json.dumps(dict(zip("xywh", (round(v / zoom[0]) for v in goal))))
            _place(place)
            a = still(now)
            if abs(a[2] - a[0] - bw) < 4:
                break
            zoom[0] = min(2.0, max(0.6, zoom[0] * (a[2] - a[0]) / bw))
        return "browser is now %d x %d at %d, %d (was %d x %d at %d, %d)" % (a[2] - a[0], a[3] - a[1], a[0], a[1], b[2] - b[0], b[3] - b[1], b[0], b[1])
    _place(place)
    return "done: " + do


def glide(start, dx, dy, seconds=0.38, leave=None):
    """One smooth drag with the real button: slow, fast, slow. The normal pointer is hidden and goes back afterwards."""
    want = shot.window("Agent Editor")[0]
    top = u.GetAncestor(u.WindowFromPoint(wintypes.POINT(*map(int, start))), 2)
    if top != want and u.GetAncestor(top, 3) != want:
        shot.front("Agent Editor")
        time.sleep(0.25)
        top = u.GetAncestor(u.WindowFromPoint(wintypes.POINT(*map(int, start))), 2)
        if top != want and u.GetAncestor(top, 3) != want:
            raise ValueError("another window covers it")
    old, winmm = wintypes.POINT(), ctypes.windll.winmm
    u.GetCursorPos(ctypes.byref(old))
    winmm.timeBeginPeriod(1)
    pointer(False)
    u.SetCursorPos(int(start[0]), int(start[1]))
    time.sleep(0.05)
    u.mouse_event(2, 0, 0, 0, None)
    try:
        time.sleep(0.03)
        t0, W, H = time.perf_counter(), u.GetSystemMetrics(0), u.GetSystemMetrics(1)
        while True:
            t = min(1.0, (time.perf_counter() - t0) / seconds)
            k = t * t * t * (t * (6 * t - 15) + 10)
            x, y = start[0] + dx * k, start[1] + dy * k
            u.mouse_event(0x8001, int(x * 65535 / (W - 1) + .5), int(y * 65535 / (H - 1) + .5), 0, None)
            if t >= 1:
                break
            time.sleep(0.007)
        time.sleep(0.04)
    finally:
        u.mouse_event(4, 0, 0, 0, None)
        time.sleep(0.03)
        if leave and leave[0] - 8 <= old.x <= leave[2] + 8 and leave[1] - 8 <= old.y <= leave[3] + 8:
            old.x, old.y = u.GetSystemMetrics(0) // 2, u.GetSystemMetrics(1) // 2
        u.SetCursorPos(old.x, old.y)
        u.mouse_event(1, 1, 0, 0, None)                     # a real move, so the page notices that the pointer left
        pointer(True)
        winmm.timeEndPeriod(1)


def pointer(show):
    """Hide or show the normal pointer. guard.py brings it back when this program dies in between."""
    mark = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pointer-hidden")
    if show:
        u.SystemParametersInfoW(0x57, 0, None, 0)
        try:
            os.remove(mark)
        except OSError:
            pass
        return
    open(mark, "w").close()
    u.CreateCursor.restype, u.SetSystemCursor.argtypes = ctypes.c_void_p, [ctypes.c_void_p, wintypes.DWORD]
    for i in (32512, 32513, 32642, 32643, 32644, 32645, 32646, 32649):
        u.SetSystemCursor(u.CreateCursor(None, 0, 0, 32, 32, b"\xff" * 128, b"\0" * 128), i)


def park(n):
    """Glide the browser window into a slot of the side panel. The pointer leaves the slot at once: resting there it would show
    the slot's mouse-over look (a small x and a tooltip)."""
    def look():
        U, all_ = read("Agent Editor")
        return next((c[2] for c in all_ if c[1] == "Browser" and c[0] == 50032), None), next(((c[1], c[2], " out" in (c[4].CurrentClassName or "")) for c in all_ if c[0] == 50000 and c[1].startswith("Browser %d" % n)), None)
    b, slot = look()
    if not slot:
        raise ValueError("no slot %d on the screen: is the Agent Sessions panel open and Browsers unfolded?" % n)
    if not b:
        raise ValueError("the editor's browser is not open as a window; slot %d holds: %s" % (n, slot[0].split(": ", 1)[-1]))
    if not slot[0].endswith("empty") and ": " in slot[0] and not slot[2]:      # "out": it is this browser's own place, waiting for it
        raise ValueError("slot %d is taken by '%s'" % (n, slot[0].split(": ", 1)[1][:60]))
    r = slot[1]
    x, y = b[0] + min(b[2] - b[0] - 40, 270), b[1] + 11
    glide((x, y), (r[0] + r[2]) / 2 - x, (r[1] + r[3]) / 2 - y, 0.5, r)
    for _ in range(12):
        time.sleep(0.15)
        b, slot = look()
        if slot and not slot[0].endswith("empty") and not slot[2]:
            return "parked in slot %d" % n
    raise ValueError("it did not go into slot %d" % n)


def still(now):
    """The place once it no longer changes."""
    a = now()
    for _ in range(10):
        time.sleep(0.06)
        b, a = a, now()
        if a == b:
            break
    return a


missed = []
zoom = [1.02]


def _place(place):
    import subprocess, where
    r = subprocess.run(where.bash('jarvis-browser "$0"', place), capture_output=True, creationflags=0x08000000, timeout=40)
    if r.returncode:
        raise ValueError("the editor could not do it: " + (r.stdout + r.stderr).decode("utf-8", "replace")[-200:])


def window_rect():
    """The editor's inside, where its own coordinates start."""
    h = ctypes.c_void_p(shot.window("Agent Editor")[0])
    r, p = wintypes.RECT(), wintypes.POINT(0, 0)
    u.GetClientRect(h, ctypes.byref(r)), u.ClientToScreen(h, ctypes.byref(p))
    return p.x, p.y, p.x + r.right, p.y + r.bottom
