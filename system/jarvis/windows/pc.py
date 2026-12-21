"""Jarvis's own quick tools: a small MCP server (stdio) next to DeskDive. Screenshots are in shot.py. Smooth scrolling is
here, because DeskDive's own scroll only jumps in steps.
The page glides in the background until stopped, so "slower", "faster" and "stop" work while it moves.
It ends by itself when the pointer moves (the user or another action), at `seconds`, after 3 min, or when jarvis.py
writes the file scroll-stop. While it glides the file scrolling exists, and the conversation stays open."""
import ctypes, json, os, socket, subprocess, sys, threading, time
import shot, where
from ctypes import wintypes

HERE = os.path.dirname(os.path.abspath(__file__))
STOP, ON = os.path.join(HERE, "scroll-stop"), os.path.join(HERE, "scrolling")
SPEEDS = {"slow": 60, "medium": 150, "fast": 450}          # px per second in a browser at 100 %
LONGEST = 180.0
u = ctypes.windll.user32
u.mouse_event.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p]


def pointer():
    p = wintypes.POINT()
    u.GetCursorPos(ctypes.byref(p))
    return p.x, p.y


def remove(path):
    try:
        os.remove(path)
        return True
    except OSError:
        return False


class Glide:
    def __init__(self):
        self.speed, self.sign, self.until, self.at, self.thread, self.why = 0.0, 1, 0.0, (0, 0), None, "not started"

    def on(self):
        return bool(self.thread and self.thread.is_alive())

    def start(self, a):
        word = a.get("speed", "medium")
        if word in ("slower", "faster"):
            speed = (self.speed or SPEEDS["medium"]) * (0.5 if word == "slower" else 2)
        else:
            speed = SPEEDS.get(word) or float(word)
        self.speed = min(3000.0, max(10.0, speed))
        if "direction" in a:
            self.sign = 1 if a["direction"] == "up" else -1
        elif not self.on():
            self.sign = -1
        self.until = time.monotonic() + min(LONGEST, float(a.get("seconds") or LONGEST))
        if "x" in a and "y" in a:
            u.SetCursorPos(int(float(a["x"]) * u.GetSystemMetrics(0)), int(float(a["y"]) * u.GetSystemMetrics(1)))
        self.at = pointer()
        if not self.on():
            remove(STOP)
            self.thread = threading.Thread(target=self.run, daemon=True)
            self.thread.start()
        return "gliding %s at %d px per second%s" % ("up" if self.sign > 0 else "down", self.speed,
                                                     "" if a.get("seconds") else " until the user says stop")

    def run(self):
        ctypes.windll.winmm.timeBeginPeriod(1)
        open(ON, "w").close()
        owed, last = 0.0, time.monotonic()
        try:
            while True:
                time.sleep(0.016)
                now = time.monotonic()
                x, y = pointer()
                if now > self.until:
                    self.why = "time was up"
                elif remove(STOP):
                    self.why = "stopped"
                elif abs(x - self.at[0]) + abs(y - self.at[1]) > 6:
                    self.why = "the pointer moved"
                else:
                    owed += self.speed * 1.2 * min(0.1, now - last)      # 120 wheel units scroll 100 px
                    last = now
                    if owed >= 1:
                        u.mouse_event(0x0800, 0, 0, (int(owed) * self.sign) & 0xFFFFFFFF, None)
                        owed -= int(owed)
                    continue
                return
        finally:
            remove(ON)
            self.speed = 0.0
            ctypes.windll.winmm.timeEndPeriod(1)

    def stop(self):
        if not self.on():
            return "nothing was gliding (%s)" % self.why
        open(STOP, "w").close()
        self.thread.join(1)
        return "stopped"


glide = Glide()
# The user's own small tools he may run: name -> the first words allowed (None: any). A fixed list, no shell: he hears
# wrong now and then, reads pages other people wrote, and nothing asks the user first.
COMMANDS = {"agent-board": None, "agents-busy": None, "agent-files": ("who", "flash"), "agent-project": ("list", "lines", "color"),
            "agent-rename": None, "agent-resume": ("claude", "codex"), "agent-close": None, "editor-open": None, "mem-guard": ("status",),
            "agent-voice": ("mute", "unmute", "stop", "skip", "repeat", "volume", "speed", "pause", "off", "on")}


TOOLS = [
    {"name": "scroll_smoothly", "description": "Glide the page under a point smoothly, in the background: returns at once while it goes on until "
     "scroll_stop, until `seconds` are over, or until the pointer moves. Call it again while it glides to change speed or direction.",
     "inputSchema": {"type": "object", "additionalProperties": False, "properties": {
         "direction": {"type": "string", "enum": ["down", "up"]},
         "speed": {"description": "slow (reading), medium, fast; slower / faster change the running speed; or pixels per second",
                   "anyOf": [{"type": "string", "enum": ["slow", "medium", "fast", "slower", "faster"]}, {"type": "number"}]},
         "seconds": {"type": "number", "description": "leave out to go on until the user says stop"},
         "x": {"type": "number", "description": "0-1 of the screen, over the page; needed to start"}, "y": {"type": "number"}}}},
    {"name": "scroll_stop", "description": "Stop the smooth scrolling.", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "screenshot", "description": "Take a screenshot in one step: the whole screen, a place by name, one window (part of its title) or an area. Saves it in the "
     "user's Screenshots folder and copies it to the clipboard. open: also show it in Agent Editor.",
     "inputSchema": {"type": "object", "additionalProperties": False, "properties": {
         "area": {"type": "array", "items": {"type": "number"}, "minItems": 4, "maxItems": 4, "description": "x0, y0, x1, y1 as 0-1 of the screen"},
         "place": {"type": "string", "description": "exact, no look needed: 'agents' (all agents' panes), an agent's name (its pane), 'side panel', 'groups', 'browsers', 'sessions', 'editor browser', or the name of any button or text on the screen"},
         "window": {"type": "string"}, "open": {"type": "boolean"}}}},
    {"name": "computer_sound", "description": "What the computer played in the last seconds, as text: the words of a video, call or podcast. "
     "Only for questions about it. Works while the user's 'PC sound' button is on.",
     "inputSchema": {"type": "object", "additionalProperties": False, "properties": {"seconds": {"type": "number", "description": "5 to 120, default 30"}}}},
    {"name": "agent_chat", "description": "An agent's chat in Agent Editor, in one step and without the mouse: send the user's words, write them "
     "without sending, clear the box, or read what is in it. Nearly right names are understood.",
     "inputSchema": {"type": "object", "additionalProperties": False, "required": ["do", "agent"], "properties": {
         "do": {"type": "string", "enum": ["send", "write", "clear", "read"]}, "agent": {"type": "string"}, "text": {"type": "string"}}}},
    {"name": "screenshot_close", "description": "Close the picture windows open inside Agent Editor (all, or those with `name` in the file name).",
     "inputSchema": {"type": "object", "additionalProperties": False, "properties": {"name": {"type": "string"}}}},
    {"name": "editor_map", "description": "The live map of Agent Editor: every button, tab, slot and agent by name, what it does and where it is "
     "(0-1 of the screen). Much surer than looking. find: only what fits these words. window: another window by a part of its title, such as "
     "Google Chrome. page: also the web page inside the editor's browser.",
     "inputSchema": {"type": "object", "additionalProperties": False, "properties": {"find": {"type": "string"}, "window": {"type": "string"}, "page": {"type": "boolean"}}}},
    {"name": "editor_browser", "description": "Size, move or open the browser window inside Agent Editor, in one step and without dragging. Its answer is the new place, no look needed.",
     "inputSchema": {"type": "object", "additionalProperties": False, "required": ["do"], "properties": {
         "do": {"type": "string", "enum": ["wider", "narrower", "taller", "shorter", "bigger", "smaller", "left", "right", "up", "down", "center", "left half", "right half", "maximize", "restore", "open", "slot 1", "slot 2"]},
         "amount": {"type": "number", "description": "0-1 of the editor's size; a bit = 0.07, normal = 0.15, a lot = 0.35"}}}},
    {"name": "editor_outlines", "description": "Show or hide the colored lines around the agents' panes (each color is a project; all together, not one alone).",
     "inputSchema": {"type": "object", "additionalProperties": False, "required": ["on"], "properties": {"on": {"type": "boolean"}}}},
    {"name": "command", "description": "Run one of the user's own quick commands. agent-board (what every agent works on), agents-busy, "
     "agent-files who <file or words> (who made it), agent-project list, agent-resume claude|codex <id or title> (reopen a past chat), agent-close <name> (ends "
     "that agent and its chat: only when the user said close or end and named it), agent-rename (no words: lists the names), editor-open <path>, mem-guard status, "
     "agent-voice mute 30m|unmute|stop|repeat|speed 1.1|volume NAME 60.",
     "inputSchema": {"type": "object", "additionalProperties": False, "required": ["name"], "properties": {
         "name": {"type": "string", "enum": list(COMMANDS)}, "args": {"type": "array", "items": {"type": "string"}}}}},
    {"name": "chrome_open", "description": "Open a web address in a new tab of Google Chrome, or a Chrome profile (part of its name or email), in one step. Waits until the "
     "page has loaded and answers with everything on it by name and place, so the next step needs no look.",
     "inputSchema": {"type": "object", "additionalProperties": False, "properties": {"url": {"type": "string"}, "profile": {"type": "string"}}}},
    {"name": "open_agent", "description": "Show an agent's chat window in Agent Editor, in one step: one that sits in another group (he is woken and moves here), one already open (comes to the front), "
     "or one that was closed (his last chat opens again). For 'open Axel', 'Axel as a fourth window', 'Kestrel next to Fig'. For a brand new agent use new_agent.",
     "inputSchema": {"type": "object", "additionalProperties": False, "required": ["agent"], "properties": {
         "agent": {"type": "string"}, "beside": {"type": "string", "description": "the agent to put it next to; leave out for the best free place"},
         "side": {"type": "string", "enum": ["left", "right", "top", "bottom"]}}}},
    {"name": "chrome_close", "description": "Close Google Chrome, all its windows, in one step. The editor's browser stays.", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "editor_page", "description": "Open a web address or a local file (such as an agent's html page) in a new tab of the browser inside Agent Editor, in one step. Answers with what is on it.",
     "inputSchema": {"type": "object", "additionalProperties": False, "required": ["url"], "properties": {"url": {"type": "string"}}}},
    {"name": "tell_me_when_done", "description": "Watch an agent and show it on the bar with a sound when he has finished working (up to 2 hours). For 'let me know when Fig is done'.",
     "inputSchema": {"type": "object", "additionalProperties": False, "required": ["agent"], "properties": {"agent": {"type": "string"}}}},
    {"name": "chrome_page", "description": "Wait until the page in Google Chrome has loaded, then what is on it by name and place. Use this in place of wait and of a look.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "press", "description": "Press a button, tab, link or agent by its name, in Agent Editor or the window given (window 'Google Chrome' for a web page: it then waits for the next page and answers with what is on it). No look needed before or after.",
     "inputSchema": {"type": "object", "additionalProperties": False, "required": ["name"], "properties": {"name": {"type": "string"}, "window": {"type": "string"}}}},
    {"name": "new_agent", "description": "Open a new Claude or Codex session in its own tab in Agent Editor. text: the user's first message to it.",
     "inputSchema": {"type": "object", "additionalProperties": False, "properties": {"kind": {"type": "string", "enum": ["claude", "codex"]}, "text": {"type": "string"}}}},
    {"name": "screenshot_delete", "description": "Delete the newest screenshot (to the Recycle Bin) and close its window. Only when the user says delete.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "screenshot_open", "description": "Show the newest screenshot in Agent Editor.", "inputSchema": {"type": "object", "properties": {}}}]


def picture(a):
    said, box = None, None
    if a.get("place"):
        import places
        said, box = places.find(a["place"])
    path, size, copied = shot.take(a.get("area"), a.get("window"), box)
    where = shot.show(path)[1] if a.get("open") else None
    return "saved %s%s, %d x %d%s%s" % (os.path.basename(path), " of " + said if said else "", *size, ", copied to the clipboard" if copied else ", clipboard was busy",
                                      ", open in " + where if where else "")


def sound(a):
    with socket.create_connection(("127.0.0.1", 47619), 3) as c:
        c.settimeout(60)
        c.sendall(str(float(a.get("seconds") or 30)).encode())
        out = b""
        while part := c.recv(65536):
            out += part
    return out.decode("utf-8")


def chat(a):
    """The user's words into an agent's chat box (jarvis-chat in WSL)."""
    r = subprocess.run(where.bash('jarvis-chat "$0" "$1"', a["do"], a["agent"]),
                       input=(a.get("text") or "").encode("utf-8"), capture_output=True, creationflags=0x08000000, timeout=25)
    if r.returncode:
        raise ValueError(r.stderr.decode("utf-8", "replace").strip()[-400:])
    return r.stdout.decode("utf-8", "replace").strip()


def delete_shot(a):
    import uia
    name = os.path.basename(shot.last() or "")
    if name and shot.window("Agent Editor"):
        uia.close_pictures(name)
    return shot.delete() + " is in the Recycle Bin"


def close_pictures(a):
    import uia
    done = uia.close_pictures(a.get("name"))
    return "closed: " + ", ".join(done) if done else "no picture window is open in Agent Editor"


def new_agent(a):
    """A new Claude or Codex session in its own editor tab, with an optional first message."""
    kind = a.get("kind") or "claude"
    if kind not in ("claude", "codex"):
        raise ValueError("kind is claude or codex")
    first = " ".join((a.get("text") or "").split())
    before = set(panes())
    r = subprocess.run(where.bash('cd "$(jarvis folder)"; env -u TMUX -u TMUX_PANE agent-spawn "$0" --no-kickoff --no-wait', kind),
                       capture_output=True, creationflags=0x08000000, timeout=60)
    new = [p for p in panes() if p not in before]
    if not new:
        raise ValueError((r.stderr or r.stdout).decode("utf-8", "replace").strip()[-300:] or "no new session appeared")
    if not first:
        return "a new %s session is open" % kind
    for _ in range(30):                                     # its box is there after a few seconds
        try:
            chat({"do": "send", "agent": new[0], "text": first})
            return "a new %s session is open and got the message" % kind
        except ValueError as e:
            last = e
            time.sleep(0.5)
    raise ValueError("the session is open, but the message did not go in: %s" % last)


def panes():
    r = subprocess.run([*where.WSL, "tmux", "list-panes", "-a", "-F", "#{pane_id} #{pane_current_command}"], capture_output=True, creationflags=0x08000000)
    return [l.split()[0] for l in r.stdout.decode().splitlines() if l.split()[-1] in ("claude", "codex", "node")]


def look_up(a):
    import uia
    return uia.controls(a.get("window") or "Agent Editor", a.get("find"), bool(a.get("page")))


def press(a):
    import uia
    title = a.get("window") or "Agent Editor"
    if "chrome" in title.lower():
        import web
        return web.press(a["name"])
    return uia.press(a["name"], title)


def chrome_open(a):
    import web
    return web.open_page(a.get("url"), a.get("profile"))


def open_agent(a):
    """Beside the agent the user named, else beside the one with the most room, on its longer side."""
    beside, side = a.get("beside"), a.get("side")
    if not beside:
        try:
            import places
            known = {"agents", "groups", "browsers", "sessions", "side panel", "editor browser"}
            room = {k: v for k, v in places.editor().items() if k not in known}
            beside, r = max(room.items(), key=lambda kv: (kv[1][2] - kv[1][0]) * (kv[1][3] - kv[1][1]))
            side = side or ("right" if r[2] - r[0] > 1.25 * (r[3] - r[1]) else "bottom")
        except (ValueError, OSError, TypeError):
            beside = None                                   # nothing is shown: the editor decides
    r = subprocess.run(where.bash('jarvis-open "$@"', "_", a["agent"], *([beside, side or "right"] if beside else [])),
                       capture_output=True, stdin=subprocess.DEVNULL, creationflags=0x08000000, timeout=70)
    if r.returncode:
        raise ValueError(r.stderr.decode("utf-8", "replace").strip()[-400:])
    return r.stdout.decode("utf-8", "replace").strip()


def chrome_close(a):
    import web
    return web.close_chrome()


def editor_page(a):
    import web
    return web.editor_page(a["url"])


def tell_me(a):
    with socket.create_connection(("127.0.0.1", 47619), 3) as c:
        c.settimeout(20)
        c.sendall(("tell " + a["agent"]).encode("utf-8"))
        out = c.recv(400).decode("utf-8", "replace")
    if out.startswith("failed"):
        raise ValueError(out)
    return out


def chrome_page(a):
    import web
    return web.page()


def browser(a):
    import uia
    return uia.browser(a["do"], a.get("amount"))


def outlines(a):
    r = subprocess.run(where.bash('agent-project lines "$0"', "on" if a.get("on") else "off"), capture_output=True, creationflags=0x08000000, timeout=15)
    if r.returncode:
        raise ValueError((r.stderr or r.stdout).decode("utf-8", "replace")[-200:])
    return "the colored outlines around the agents are %s; the editor shows it within 3 seconds" % ("on" if a.get("on") else "off")


def command(a):
    words = [str(w) for w in a.get("args") or []]
    name = a["name"]
    if name not in COMMANDS:
        raise ValueError("not one of the commands: " + ", ".join(COMMANDS))
    if COMMANDS[name] and (not words or words[0] not in COMMANDS[name]):
        raise ValueError("%s takes: %s" % (name, ", ".join(COMMANDS[name])))
    if name == "agent-close":                               # a name becomes its pane; a wrong guess would end a chat
        r = subprocess.run(where.bash('jarvis-chat pane "$0"', " ".join(words)), capture_output=True, creationflags=0x08000000, timeout=15)
        if r.returncode:
            raise ValueError(r.stderr.decode("utf-8", "replace").strip()[-300:])
        words = r.stdout.decode().split()[:1]
    path = "" if name != "agent-board" else 'PATH="$HOME/.claude/scripts:$PATH"; '
    r = subprocess.run(where.bash('cd "$(jarvis folder)"; %sexec env -u TMUX -u TMUX_PANE "$0" "$@"' % path, name, *words),
                       capture_output=True, stdin=subprocess.DEVNULL, creationflags=0x08000000, timeout=60)
    out = (r.stdout + r.stderr).decode("utf-8", "replace").strip()
    if r.returncode and name != "agents-busy":               # that one ends with a code when somebody works
        raise ValueError(out[-400:] or "ended with code %d" % r.returncode)
    return out[:3000] or "done"


RUN = {"open_agent": open_agent, "chrome_close": chrome_close, "editor_page": editor_page, "tell_me_when_done": tell_me, "chrome_open": chrome_open, "chrome_page": chrome_page, "command": command, "editor_outlines": outlines, "editor_browser": browser, "new_agent": new_agent, "editor_map": look_up, "press": press, "computer_sound": sound, "agent_chat": chat, "screenshot_close": close_pictures, "screenshot_delete": delete_shot, "scroll_smoothly": lambda a: glide.start(a), "scroll_stop": lambda a: glide.stop(), "screenshot": picture,
       "screenshot_open": lambda a: "%s is open in %s" % (os.path.basename((r := shot.show())[0]), r[1])}


def clean(text):
    """Without private-use and unassigned characters (icon fonts, the agents' message badge). Claude froze twice on 2026-12-21 right
    after a result that held them."""
    import unicodedata
    return "".join(c for c in str(text) if unicodedata.category(c) not in ("Co", "Cn", "Cs"))


def answer(m):
    k, a = m.get("method"), m.get("params") or {}
    if k == "initialize":
        return {"protocolVersion": a.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}}, "serverInfo": {"name": "pc", "version": "1"}}
    if k == "tools/list":
        return {"tools": TOOLS}
    if k == "ping":
        return {}
    if k == "tools/call":
        try:
            text = clean(RUN[a["name"]](a.get("arguments") or {}))
            return {"content": [{"type": "text", "text": text}]}
        except Exception as e:  # noqa: BLE001 - the agent should see what went wrong
            return {"content": [{"type": "text", "text": clean("failed: %s" % e)}], "isError": True}


if __name__ == "__main__":
    remove(ON), remove(STOP)
    for line in sys.stdin:
        try:
            m = json.loads(line)
        except ValueError:
            continue
        if "id" in m:
            r = answer(m)
            print(json.dumps({"jsonrpc": "2.0", "id": m["id"], **({"result": r} if r is not None else {"error": {"code": -32601, "message": "unknown method"}})}), flush=True)
    glide.stop()
