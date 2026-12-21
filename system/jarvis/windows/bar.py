"""The bar at the top of the screen that shows what Jarvis is doing, in the desktop agent's look.
It never takes the keyboard, clicks go through it (only Stop takes them) and it is left out of the agent's screenshots.
bar.show(state, text) from any thread; bar.run() on the main thread. States: listening, thinking, working, done, stopped, ignored, hide."""
import ctypes, os, queue, time
import tkinter as tk
from tkinter import font as tkfont

BG, LINE, TEXT, VIOLET, INK, DIM = "#141a17", "#4b5b52", "#dcece4", "#8f7ee6", "#151320", "#879a8f"
DOT = {"listening": "#e0b14a", "hearing": "#e0b14a", "thinking": "#b9a9ff", "working": "#b9a9ff", "done": "#66dd88", "stopped": "#f3a08c", "ignored": "#879a8f"}
WORD = {"listening": "Listening", "hearing": "I hear you", "thinking": "Got it", "working": "Working", "done": "Done", "stopped": "Stopped", "ignored": "Didn't catch that"}
STAY = {"done": 7.0, "stopped": 2.5, "ignored": 3.0}      # s on screen; the others stay until the next state
W, H, TOP = 740, 42, 12
STOP_W, PC_W = 64, 118                                   # the two buttons at the right end
_q = queue.Queue()
on_stop = lambda: None  # noqa: E731
scrolling = lambda: False  # noqa: E731
pc_heard, on_pc = lambda: False, lambda: None   # the "PC sound" button: is it heard, and a click on it
left = lambda: None     # noqa: E731   seconds until the conversation closes
talking = lambda: False  # noqa: E731


def show(state, text=""):
    _q.put((state, text))


def frame(box):
    """Glide a frame onto this rectangle, a short flash inside, then fade: what a screenshot took."""
    _f.put(box)


_f = queue.Queue()
GLIDE, HOLD, FADE = 0.42, 0.30, 0.35


def _frames(root):
    """Four thin edges and a flash, each its own click-through window: cheap to move 100 times a second."""
    u = ctypes.windll.user32
    wins, hs = [], []
    for i in range(5):
        t = tk.Toplevel(root, bg=VIOLET if i < 4 else "#ffffff")
        t.withdraw(), t.overrideredirect(True), t.attributes("-topmost", True), t.attributes("-alpha", 0.0)
        t.geometry("10x10+-4000+0"), t.update_idletasks()
        wins.append(t), hs.append(_style(t, True))
        t.deiconify(), t.update_idletasks(), u.ShowWindow(hs[i], 0)
    st = {"box": None, "t": 0.0}
    W, H, E = root.winfo_screenwidth(), root.winfo_screenheight(), 4

    def put(i, x, y, w, h):
        u.SetWindowPos(hs[i], ctypes.c_void_p(-1), int(x), int(y), max(1, int(w)), max(1, int(h)), 0x10)

    def step():
        try:
            st["box"], st["t"] = _f.get_nowait(), time.perf_counter()
            for i in range(5):
                wins[i].attributes("-alpha", 0.0)
                u.ShowWindow(hs[i], 4)
        except queue.Empty:
            pass
        if not st["box"]:
            return root.after(25, step)
        t, (l, a, r, b) = time.perf_counter() - st["t"], st["box"]
        k = min(1.0, t / GLIDE)
        k = 1 - (1 - k) ** 4                                # fast, then settles softly
        m = 90 * (1 - k)                                    # from a little outside to the exact edge
        l, a, r, b = l - m, a - m, r + m, b + m
        l, a, r, b = max(0, l), max(0, a), min(W, r), min(H, b)
        put(0, l, a, r - l, E), put(1, l, b - E, r - l, E), put(2, l, a, E, b - a), put(3, r - E, a, E, b - a)
        put(4, l + E, a + E, r - l - 2 * E, b - a - 2 * E)
        out = max(0.0, 1 - max(0.0, t - GLIDE - HOLD) / FADE)
        edge = min(1.0, t / 0.12) * out
        flash = 0.22 * max(0.0, 1 - abs(t - GLIDE) / 0.16)
        for i in range(4):
            wins[i].attributes("-alpha", edge)
        wins[4].attributes("-alpha", flash)
        if t > GLIDE + HOLD + FADE:
            st["box"] = None
            for h in hs:
                u.ShowWindow(h, 0)
        root.after(8 if st["box"] else 25, step)
    step()


def parsec_on():
    """Somebody looks at this PC over Parsec now: its log gets a picture-rate line every second or two then."""
    try:
        f = os.path.join(os.environ["APPDATA"], "Parsec", "log.txt")
        if time.time() - os.path.getmtime(f) > 8:
            return False
        with open(f, "rb") as h:
            h.seek(max(0, os.path.getsize(f) - 1500))
            return b"] FPS:" in h.read()
    except OSError:
        return False


def _style(win, through):
    u = ctypes.windll.user32
    u.GetParent.restype = ctypes.c_void_p
    h = ctypes.c_void_p(u.GetParent(ctypes.c_void_p(win.winfo_id())) or win.winfo_id())
    ex = u.GetWindowLongW(h, -20) | 0x08000000 | 0x80 | 0x8 | 0x80000 | (0x20 if through else 0)  # no focus, no taskbar, on top
    u.SetWindowLongW(h, -20, ex)
    if not os.environ.get("JARVIS_BAR_IN_PICTURES"):       # set only to take a test picture of the bar
        u.SetWindowDisplayAffinity(h, 0x11)
    return h


def run():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except OSError:
        pass
    root = tk.Tk()
    root.withdraw()
    s = root.winfo_fpixels("1i") / 96
    px = lambda n: int(n * s)  # noqa: E731
    mono = tkfont.Font(family="Consolas", size=-px(15), weight="bold")
    small = tkfont.Font(family="Consolas", size=-px(13), weight="bold")
    x0 = (root.winfo_screenwidth() - px(W)) // 2
    wins = []
    places = (0, W - STOP_W - 6, W - STOP_W - PC_W - 12)
    for w, x in zip((W, STOP_W, PC_W), places):
        t = tk.Toplevel(root, bg=BG)
        t.withdraw(), t.overrideredirect(True), t.attributes("-topmost", True)
        t.geometry("%dx%d+%d+%d" % (px(w), px(H if x == 0 else H - 12), x0 + px(x), px(TOP if x == 0 else TOP + 6)))
        wins.append(t)
    bar, stop, pc = wins
    bar.attributes("-alpha", 0.96)
    pc.attributes("-alpha", 0.99)
    stop.attributes("-alpha", 0.99)                        # a layered window without an alpha is not drawn at all
    c = tk.Canvas(bar, bg=BG, highlightthickness=1, highlightbackground=LINE)
    c.pack(fill="both", expand=True)
    b = tk.Label(stop, text="■ Stop", font=small, bg="#7a4a3f", fg="#ffd9cf")
    b.pack(fill="both", expand=True)
    b.bind("<Button-1>", lambda e: on_stop())
    p = tk.Label(pc, font=small)
    p.pack(fill="both", expand=True)

    def paint_pc():
        on = pc_heard()
        p.config(text="PC sound: " + ("on" if on else "off"), bg="#2f5a41" if on else "#2a332e", fg="#c9f5d8" if on else "#b6c4bc")
    p.bind("<Button-1>", lambda e: (on_pc(), paint_pc()))
    paint_pc()
    root.update_idletasks()
    handles = [_style(bar, True), _style(stop, False), _style(pc, False)]
    st = {"state": "hide", "text": "", "until": None, "shown": [False, False, False], "at": 0.0, "far": False, "look": 0.0}
    put = lambda i, on: (ctypes.windll.user32.ShowWindow(handles[i], 4 if on else 0), st["shown"].__setitem__(i, on))  # noqa: E731
    for w in wins:                                         # known to Tk as shown, kept hidden by Windows until needed
        w.geometry("+-4000+0"), w.deiconify(), w.update_idletasks()
    for i, w in enumerate(wins):
        put(i, False)
        w.geometry("+%d+%d" % (x0 + px(places[i]), px(TOP + (6 if i else 0))))

    def draw():
        c.delete("all")
        state, mid = st["state"], px(H) // 2
        r = px(5) + (px(2) if state in ("listening", "working", "thinking", "hearing") and int(time.time() * 2.5) % 2 else 0)
        c.create_oval(px(18) - r, mid - r, px(18) + r, mid + r, fill=DOT[state], outline="")
        nw = small.measure("JARVIS") + px(12)
        c.create_rectangle(px(34), mid - px(10), px(34) + nw, mid + px(10), fill=VIOLET, outline="")
        c.create_text(px(34) + nw // 2, mid, text="JARVIS", font=small, fill=INK)
        x = px(34) + nw + px(12)
        c.create_text(x, mid, text=WORD[state], font=mono, fill=DOT[state], anchor="w")
        x += mono.measure(WORD[state]) + px(12)
        room = px(W - (STOP_W + PC_W + 22 if state in ("working", "thinking", "listening", "hearing") else 12)) - x
        t = " ".join(st["text"].split())
        if state == "listening" and scrolling():
            t = "scrolling · say slower, faster or stop"
        secs = left() if state == "listening" else None
        if secs is not None and secs < 20:
            t += " · %d s" % max(0, secs)
        if state == "done" and mono.measure(t) > room:       # the answer is only here, so show all of it
            wide = px(W - 24) - x + px(12)
            item = c.create_text(x, px(H) // 2 - px(9), text=t, font=mono, fill=TEXT, anchor="nw", width=wide)
            tall = c.bbox(item)[3] + px(10)
            bar.geometry("%dx%d" % (px(W), min(tall, px(200))))
            return
        bar.geometry("%dx%d" % (px(W), px(H)))
        if mono.measure(t) > room:
            while t and mono.measure(t + "…") > room:
                t = t[:-1]
            t += "…"
        c.create_text(x, mid, text=t, font=mono, fill=TEXT if state != "ignored" else DIM, anchor="w")

    def tick():
        try:
            while True:
                st["state"], st["text"] = _q.get_nowait()
                st["until"] = time.time() + STAY[st["state"]] if st["state"] in STAY else None
                st["at"] = 0
        except queue.Empty:
            pass
        if st["until"] and time.time() > st["until"]:
            st["state"], st["text"], st["until"] = ("listening", "just talk", None) if talking() else ("hide", "", None)
            st["at"] = 0
        if time.time() - st["look"] > 2:                    # Parsec shows a capture of the screen: left out of pictures, the bar would be left out there too
            st["look"], far = time.time(), parsec_on()
            if far != st["far"]:
                st["far"] = far
                for h in handles:
                    ctypes.windll.user32.SetWindowDisplayAffinity(h, 0 if far else 0x11)
        on = st["state"] != "hide"
        buttons = on and st["state"] in ("working", "thinking", "listening", "hearing")
        want = [on, buttons, buttons]
        if on and time.time() - st["at"] > 0.2:
            draw(), paint_pc()
            st["at"] = time.time()
            for h in handles:                              # stay above windows that came to the front later
                ctypes.windll.user32.SetWindowPos(h, ctypes.c_void_p(-1), 0, 0, 0, 0, 0x13)
        for i in range(3):
            if want[i] != st["shown"][i]:
                put(i, want[i])
        root.after(30, tick)

    tick()
    _frames(root)
    ctypes.windll.winmm.timeBeginPeriod(1)
    root.mainloop()
