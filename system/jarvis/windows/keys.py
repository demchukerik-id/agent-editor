"""Right Shift+. anywhere in Windows calls Jarvis: prints one line per press. A process of its own, because Windows waits for
the answer to every key, and Jarvis is often busy. Left Shift+. still types ">". Ends when Jarvis ends (its pipe closes)."""
import ctypes, ctypes.wintypes as w, os, sys, threading
u, k = ctypes.windll.user32, ctypes.windll.kernel32
PROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, w.WPARAM, w.LPARAM)
u.SetWindowsHookExW.argtypes, u.SetWindowsHookExW.restype = [ctypes.c_int, PROC, w.HINSTANCE, w.DWORD], ctypes.c_void_p
u.CallNextHookEx.argtypes, u.CallNextHookEx.restype = [ctypes.c_void_p, ctypes.c_int, w.WPARAM, w.LPARAM], ctypes.c_ssize_t
u.UnhookWindowsHookEx.argtypes = [ctypes.c_void_p]
k.GetModuleHandleW.restype = w.HMODULE
DOT, RSHIFT = 0xBE, 0xA1
held = False


@PROC
def key(code, msg, data):
    global held
    if code == 0 and ctypes.c_uint32.from_address(data).value == DOT:
        if msg in (0x100, 0x104):                                   # down
            if held:
                return 1                                            # the key repeats while it is held
            if u.GetAsyncKeyState(RSHIFT) & 0x8000:
                held = True
                threading.Thread(target=lambda: print("press", flush=True)).start()
                return 1
        elif held:
            held = False
            return 1
    return u.CallNextHookEx(None, code, msg, data)


threading.Thread(target=lambda: (sys.stdin.read(), os._exit(0)), daemon=True).start()
hook = u.SetWindowsHookExW(13, key, k.GetModuleHandleW(None), 0)
print("on" if hook else "off", flush=True)
u.SetTimer(None, 0, 20000, None)
m = w.MSG()
while u.GetMessageW(ctypes.byref(m), None, 0, 0) > 0:
    if m.message == 0x113:                                          # every 20 s: Windows can drop a hook without a word
        new = u.SetWindowsHookExW(13, key, k.GetModuleHandleW(None), 0)
        if new:
            u.UnhookWindowsHookEx(hook)
            hook = new
