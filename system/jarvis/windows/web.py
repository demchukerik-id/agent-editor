"""Google Chrome for Jarvis in few steps: open a page in the right profile, wait exactly as long as it loads, and get what is on it by
name, so the next press needs no look. Names and places only: never what is typed in a field."""
import ctypes, json, os, subprocess, time
import shot, uia

CHROME = next((p for p in (os.path.join(os.environ.get(v, ""), r"Google\Chrome\Application\chrome.exe") for v in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA")) if os.path.exists(p)), "")
DATA = os.path.join(os.environ["LOCALAPPDATA"], r"Google\Chrome\User Data")
EXTRA = []                                                  # a test's own profile folder
WIN = "Google Chrome"


mine = [0, 0.0]                                             # the window he opened or pressed in last, and when


def win():
    """His own window for a while after he used it, else the Chrome window in front. With two open they are easily mixed up."""
    if mine[0] and time.time() - mine[1] < 45 and shot.window(mine[0]):
        return mine[0]
    top = shot.window(WIN)
    if not top:
        raise ValueError("no Google Chrome window is open")
    return top[0]


def profiles():
    """{folder: 'name (email)'}"""
    with open(os.path.join(DATA, "Local State"), encoding="utf-8") as f:
        return {k: "%s (%s)" % (v.get("name", ""), v.get("user_name") or "no account") for k, v in json.load(f)["profile"]["info_cache"].items()}


def pick(want):
    words = want.lower().replace(" at ", "@").replace("(", " ").replace(")", " ").split()
    hits = [k for k, n in profiles().items() if all(w in n.lower() for w in words)] or [k for k, n in profiles().items() if any(len(w) > 3 and w in n.lower() for w in words)]
    if len(hits) != 1:
        raise ValueError("%s profiles fit '%s'; there are: %s" % (len(hits) or "no", want, "; ".join(profiles().values())))
    return hits[0]


def state():
    """(title, address, still loading, controls below the toolbar)"""
    here = win()
    U, all_ = uia.read(here)
    bar = next((c for c in all_ if c[0] == 50004 and c[1].startswith("Address and search")), None)
    low = bar[2][3] + 4 if bar else 0
    b = ctypes.create_unicode_buffer(300)
    uia.u.GetWindowTextW(ctypes.c_void_p(here), b, 300)
    w, h, seen, out = uia.u.GetSystemMetrics(0), uia.u.GetSystemMetrics(1), set(), []
    for k, n, r, _, _ in all_:
        kind = uia.KIND.get(k)
        if kind and r[1] >= low and (n, r[0] // 12, r[1] // 12) not in seen:
            seen.add((n, r[0] // 12, r[1] // 12))
            out.append((kind, n[:70], (r[0] + r[2]) / 2 / w, (r[1] + r[3]) / 2 / h))
    return b.value.replace(" - Google Chrome", ""), False, out


def page(before=None, longest=12.0):
    """Wait until the page has loaded and stopped changing, then say what is there. before: the state it should leave."""
    t0, last, same = time.time(), None, 0
    while time.time() - t0 < longest:
        try:
            now = state()
        except ValueError:                                  # between two windows
            time.sleep(0.2)
            continue
        mark = (now[0], len(now[2]), [c[1] for c in now[2][:25]])
        blank = not now[2] or now[0] in ("", "Untitled", "New Tab") or now[0].startswith(("http://", "https://", "127.", "localhost"))
        same = same + 1 if mark == last and not now[1] and not (blank and time.time() - t0 < 6.0) else 0
        last = mark
        if same >= 2 and (before is None or mark != before or time.time() - t0 > 4.5):   # Chrome does not say that it is loading: watch for the change
            break
        time.sleep(0.15)
    title, loading, some = now
    head = "page '%s'%s, %.1f s" % (title, " (nothing changed yet; chrome_page waits again)" if before is not None and last == before else "", time.time() - t0)
    order = {"button": 0, "text box": 0, "drop-down": 0, "checkbox": 0, "option": 0, "link": 1, "menu item": 0, "list item": 2, "tab": 1}
    some = sorted(some, key=lambda c: order.get(c[0], 2))[:45]
    return head + "\n" + ("\n".join("%s '%s' at %.3f, %.3f" % c for c in some) or "it names no controls: look at the picture")


def mark():
    try:
        n = state()
        return n[0], len(n[2]), [c[1] for c in n[2][:25]]
    except ValueError:
        return None


def open_page(url=None, profile=None):
    """A new tab with `url` in the Chrome window of `profile` (part of its name or email), else the one used last."""
    if url:
        url = url if "://" in url else "https://" + url
        if not url.lower().startswith(("https://", "http://")):
            raise ValueError("web addresses only")
    had, old = shot.windows(WIN), None
    subprocess.Popen([CHROME, *EXTRA, *(["--profile-directory=" + pick(profile)] if profile else []), *([url] if url else [])], creationflags=0x08000000)
    for i in range(50):                                     # the window that is new, or whose tab changed, is the one
        time.sleep(0.1)
        now = shot.windows(WIN)
        diff = [h for h, t in now.items() if had.get(h) != t]
        if diff:
            front = uia.u.GetForegroundWindow()
            new = [h for h in diff if h not in had]
            if front in diff or new or i > 15:              # another window's title can change by itself meanwhile
                mine[:] = [front if front in diff else (new or diff)[0], time.time()]
                break
    shot.front(win())
    return page(old)


def press(name):
    old, here = mark(), win()
    mine[:] = [here, time.time()]

    def below(c, all_):                                     # the page itself; Chrome's own buttons ("Sign in to Chrome") are not meant
        bar = next((x for x in all_ if x[0] == 50004 and x[1].startswith("Address and search")), None)
        return not bar or c[2][1] >= bar[2][3] + 4
    try:
        said = uia.press(name, here, below)
    except ValueError as e:
        if "nothing called" not in str(e):
            raise
        said = uia.press(name, here, lambda c, _: c[1].lower() == name.lower().strip())   # a tab or toolbar button, by its full name
    time.sleep(0.15)
    return said + ". Now: " + page(old, 10.0)


def close_chrome():
    """Close every Google Chrome window the normal way (as its x does). The editor's browser is another program and stays."""
    u, had = uia.u, shot.windows(" - " + WIN)
    if not had:
        return "Google Chrome is not open"
    for h in had:
        u.PostMessageW(ctypes.c_void_p(h), 0x10, 0, 0)
    for _ in range(40):
        time.sleep(0.1)
        left = shot.windows(" - " + WIN)
        if not left:
            return "closed %d Chrome window%s" % (len(had), "" if len(had) == 1 else "s")
    raise ValueError("still open, maybe a page asks before it closes: " + "; ".join(left.values())[:200])


def editor_page(url):
    """Open an address or a local file in a new tab of the browser inside Agent Editor."""
    url = url.strip().strip('"')
    if url[1:3] in (":/", ":\\"):
        if not os.path.exists(url):
            raise ValueError("no such file: " + url)
        url = "file:///" + url.replace("\\", "/").replace(" ", "%20")
    elif url.startswith("/mnt/") and url[6:7] == "/":
        return editor_page(url[5].upper() + ":" + url[6:])
    elif "://" not in url:
        url = "https://" + url
    if not url.lower().startswith(("https://", "http://", "file:///")):
        raise ValueError("web addresses and files only")
    if not shot.window(TERN):
        uia.browser("open")
        for _ in range(40):
            time.sleep(0.15)
            if shot.window(TERN):
                break
        else:
            raise ValueError("the editor's browser did not open")
        time.sleep(0.4)
    h = shot.window(TERN)[0]
    shot.front("Agent Editor")
    U, all_ = uia.read(h)
    plus = next((c for c in all_ if c[0] == 50000 and c[1].lower().startswith("new tab")), None)
    if plus:
        plus[4].GetCachedPattern(10000).QueryInterface(U.IUIAutomationInvokePattern).Invoke()
        time.sleep(0.5)
        h = shot.window(TERN)[0]
        U, all_ = uia.read(h)
    bar = next((c for c in all_ if c[0] == 50004 and c[1].startswith("Address and search")), None)
    if not bar:
        raise ValueError("its address bar was not found")
    bar[4].GetCurrentPattern(10002).QueryInterface(U.IUIAutomationValuePattern).SetValue(url)
    bar[4].SetFocus()
    time.sleep(0.12)
    a = uia.comtypes.client.CreateObject("{ff48dba4-60ef-4201-aa87-54103eef594e}", interface=U.IUIAutomation)
    if not (a.GetFocusedElement().CurrentName or "").startswith("Address and search"):      # Enter must not land in an agent's chat
        raise ValueError("the address bar did not take the keyboard")
    mine[:] = [h, time.time()]
    try:
        old = mark()
        uia.u.keybd_event(13, 0, 0, 0), uia.u.keybd_event(13, 0, 2, 0)
        return "in the editor's browser: " + page(old)
    finally:
        mine[:] = [0, 0.0]


TERN = " - Tern"
