"""Brings the normal pointer back when DeskDive hid it and then died. A process of its own, so it outlives both of them.
DeskDive touches the file pointer-hidden every 0.4 s while the pointer is hidden; an old one means nobody will show it."""
import ctypes, os, socket, sys, time
FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pointer-hidden")
lock = socket.socket()
try:
    lock.bind(("127.0.0.1", 47620))
except OSError:
    sys.exit()
show = lambda: ctypes.windll.user32.SystemParametersInfoW(0x57, 0, None, 0)
seen = None
while True:
    time.sleep(0.3)
    try:
        m = os.stat(FILE).st_mtime_ns
    except OSError:
        seen = None
        continue
    if seen is None or m != seen[0]:
        seen = (m, time.monotonic())
    elif time.monotonic() - seen[1] > 1.5:
        show()
        try:
            os.remove(FILE)
        except OSError:
            pass
