"""Screenshots for Jarvis in one step: saved where Windows keeps them, and on the clipboard. Used by pc.py (the agent's
tool) and by jarvis.py directly, so a plain "take a screenshot" needs no thinking. Jarvis's own bar is never in them."""
import ctypes, datetime, glob, io, os, struct, subprocess
from ctypes import wintypes
from PIL import ImageGrab
import where

u, k = ctypes.windll.user32, ctypes.windll.kernel32
u.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
k.GlobalAlloc.restype = k.GlobalLock.restype = ctypes.c_void_p
k.GlobalAlloc.argtypes, k.GlobalLock.argtypes, k.GlobalUnlock.argtypes = [wintypes.UINT, ctypes.c_size_t], [ctypes.c_void_p], [ctypes.c_void_p]
u.SetClipboardData.argtypes, u.OpenClipboard.argtypes = [wintypes.UINT, ctypes.c_void_p], [ctypes.c_void_p]
EACH = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)


def folder():
    """The Screenshots folder Windows uses (moved to OneDrive on some PCs)."""
    guid, out = (ctypes.c_byte * 16)(), ctypes.c_wchar_p()
    ctypes.windll.ole32.CLSIDFromString("{B7BEDE81-DF94-4682-A7D8-57A52620B86F}", ctypes.byref(guid))
    if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(guid), 0, None, ctypes.byref(out)) == 0:
        return out.value
    return os.path.join(os.path.expanduser("~"), "Pictures", "Screenshots")


def window(part):
    """The topmost visible window with `part` in its title, or the one with this handle: (handle, rect)."""
    found = []
    if isinstance(part, int):
        r = wintypes.RECT()
        if not u.IsWindow(ctypes.c_void_p(part)) or u.IsIconic(ctypes.c_void_p(part)):
            return None
        if ctypes.windll.dwmapi.DwmGetWindowAttribute(ctypes.c_void_p(part), 9, ctypes.byref(r), 16):
            u.GetWindowRect(ctypes.c_void_p(part), ctypes.byref(r))
        return part, (r.left, r.top, r.right, r.bottom)

    def each(h, _):
        b = ctypes.create_unicode_buffer(300)
        u.GetWindowTextW(ctypes.c_void_p(h), b, 300)
        if part.lower() in b.value.lower() and u.IsWindowVisible(ctypes.c_void_p(h)) and not u.IsIconic(ctypes.c_void_p(h)):
            r = wintypes.RECT()
            if ctypes.windll.dwmapi.DwmGetWindowAttribute(ctypes.c_void_p(h), 9, ctypes.byref(r), 16):   # without its shadow
                u.GetWindowRect(ctypes.c_void_p(h), ctypes.byref(r))
            if r.right - r.left > 50:
                found.append((h, (r.left, r.top, r.right, r.bottom)))
                return False
        return True
    u.EnumWindows(EACH(each), None)
    return found[0] if found else None


def windows(part):
    """{handle: title} of all visible windows with `part` in the title."""
    out = {}

    def each(h, _):
        b = ctypes.create_unicode_buffer(300)
        u.GetWindowTextW(ctypes.c_void_p(h), b, 300)
        if part.lower() in b.value.lower() and u.IsWindowVisible(ctypes.c_void_p(h)):
            out[h] = b.value
        return True
    u.EnumWindows(EACH(each), None)
    return out


def clipboard(image):
    out = io.BytesIO()
    image.convert("RGB").save(out, "BMP")
    png = io.BytesIO()
    image.save(png, "PNG")
    for _ in range(10):                                     # another program may hold it for a moment
        if u.OpenClipboard(None):
            break
        k.Sleep(20)
    else:
        return False
    u.EmptyClipboard()
    for kind, data in ((8, out.getvalue()[14:]), (u.RegisterClipboardFormatW("PNG"), png.getvalue())):
        h = k.GlobalAlloc(2, len(data))
        ctypes.memmove(k.GlobalLock(h), data, len(data))
        k.GlobalUnlock(h)
        u.SetClipboardData(kind, h)
    u.CloseClipboard()
    return True


def take(area=None, title=None, box=None):
    """area: x0, y0, x1, y1 as 0-1 of the screen. title: part of a window's title. Neither: the whole screen."""
    w, h = u.GetSystemMetrics(0), u.GetSystemMetrics(1)
    if box:
        pass
    elif title:
        found = window(title)
        if not found:
            raise ValueError("no visible window with '%s' in its title" % title)
        box = found[1]
    elif area:
        x0, y0, x1, y1 = (float(v) for v in area)
        if not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1):
            raise ValueError("area must be x0, y0, x1, y1 between 0 and 1, left top to right bottom")
        box = (int(x0 * w), int(y0 * h), int(x1 * w + .5), int(y1 * h + .5))
    if box:
        box = (max(0, box[0]), max(0, box[1]), min(w, box[2]), min(h, box[3]))
    image = ImageGrab.grab(box)
    frame(box or (0, 0, w, h))
    where = folder()
    os.makedirs(where, exist_ok=True)
    base = os.path.join(where, datetime.datetime.now().strftime("Screenshot_%Y-%m-%d_%H-%M-%S"))
    path, n = base + ".png", 1
    while os.path.exists(path):
        n += 1
        path = "%s_%d.png" % (base, n)
    image.save(path)
    return path, image.size, clipboard(image)


def frame(box):
    """Ask Jarvis's bar to glide a frame onto what was captured. The picture is already taken, so it is never in it."""
    import socket
    try:
        with socket.create_connection(("127.0.0.1", 47619), 0.3) as c:
            c.sendall(("frame %d %d %d %d" % tuple(box)).encode())
    except OSError:
        pass                                                # the bar is not running: the picture is what counts


def delete():
    """The newest screenshot goes to the Recycle Bin, so a wrong one can come back."""
    path = last()
    if not path:
        raise ValueError("there is no screenshot")

    class Op(ctypes.Structure):
        _fields_ = [("h", ctypes.c_void_p), ("f", wintypes.UINT), ("a", ctypes.c_wchar_p), ("b", ctypes.c_wchar_p), ("g", ctypes.c_uint16),
                    ("x", wintypes.BOOL), ("m", ctypes.c_void_p), ("t", ctypes.c_wchar_p)]
    op = Op(None, 3, os.path.abspath(path) + "\0", None, 0x40 | 0x10 | 0x4 | 0x400)      # delete: to the bin, no questions
    code = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
    if code or os.path.exists(path):
        raise ValueError("Windows did not delete it (%d)" % code)
    return os.path.basename(path)


def last():
    files = glob.glob(os.path.join(folder(), "*.png"))
    return max(files, key=os.path.getmtime) if files else None


def front(part):
    found = window(part)
    if found:
        u.keybd_event(0xE8, 0, 2, 0)                        # a key nobody has: lets this program change the front window
        u.SetForegroundWindow(ctypes.c_void_p(found[0]))


def show(path=None):
    """Open a picture in Agent Editor (the user's rule: files open there, not in another app). On the left half: elsewhere its
    × can lie past the right edge of the screen, because the editor window is a little wider than the screen."""
    path = path or last()
    if not path:
        raise ValueError("there is no screenshot yet")
    r = subprocess.run(where.bash('editor-open --left "$(wslpath "$0")"', path), capture_output=True, creationflags=0x08000000, timeout=20)
    if r.returncode:
        os.startfile(path)
        return path, "the picture viewer"
    front("Agent Editor")
    return path, "Agent Editor"
