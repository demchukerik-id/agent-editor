"""Hey Jarvis: say "Hey Jarvis" and talk; our DeskDive does it on the desktop. The conversation stays open until nobody
has spoken for QUIET_END s, then it needs "Hey Jarvis" again. "stop" ends a task, "goodbye" the conversation.
He never speaks: answers are on the bar (bar.py).

Audio stays on this PC: a small local model listens for the wake words, then the dictation server on 127.0.0.1 turns
speech into text (its /segments call saves nothing). Only the text goes on, to Claude through jarvis-agent.sh, and
only while a conversation is open. Not heard: dictation to agents, agents' own voices, and sound much quieter than
the "Hey Jarvis" that opened the conversation. Claude also skips what is not meant for him (IGNORE).
           jarvis.py            listen
           jarvis.py --wav FILE   test: read a 16 kHz mono file instead of the microphone, print, run nothing
"""
import collections, contextlib, datetime, json, os, queue, re, subprocess, sys, threading, time, urllib.request, wave
import numpy as np
from openwakeword.model import Model
import bar, pcsound, where

HERE = os.path.dirname(os.path.abspath(__file__))
DICTATION = os.path.join(os.environ["LOCALAPPDATA"], "agent-dictation")
FRAME, RATE = 1280, 16000          # 80 ms, what the wake model wants
REMOTE = os.environ.get("JARVIS_REMOTE_MIC", "parsec")   # part of the name of the microphone that comes over the network
WAKE, SURE = 0.4, 0.9              # score of the wake model: check the words for "Jarvis" too; clear enough without
SILENCE, NO_SPEECH, LONGEST = 1.3, 2.0, 25.0   # s: end of a sentence, wait after the wake words, cap
QUIET_END = 30.0                   # s without speech (or since the last task ended) that close a conversation
QUIETER = 0.35                     # speech below this part of the wake words' loudness is somebody or something else
STUCK, STUCK_CUT = 12.0, 3.0         # s without any sign of life while he works / after cutting him off: start him again
SLOW = {"new_agent": 75.0, "open_agent": 75.0, "computer_sound": 45.0, "screenshot_open": 30.0, "editor_browser": 30.0, "agent_chat": 30.0, "command": 75.0, "chrome_open": 30.0, "chrome_page": 30.0, "press": 30.0}   # these may take longer than STUCK
AGENT = where.SCRIPTS + "/jarvis-agent.sh"
SCROLL_ON, SCROLL_STOP = os.path.join(HERE, "scrolling"), os.path.join(HERE, "scroll-stop")   # see pc.py
RESUME = os.path.join(HERE, "resume")   # one file = DeskDive may go on once after the user's pause or stop
NO_WINDOW = 0x08000000
test = "--wav" in sys.argv


def private(text):
    """The log keeps no codes and no spoken passwords."""
    text = re.sub(r"(?i)\b(pass ?word|pass ?code|pin|code)\b(\W+(?:is|are|as)\b)\W+\S.*", r"\1\2 ***", text)
    return re.sub(r"(?<![\d.:/#-])\d(?:[ -]?\d){3,7}(?![\d.:/-])", "***", text)


def log(msg):
    if "task: " in msg or "typing" in msg or "heard: " in msg:
        msg = private(msg)
    line = datetime.datetime.now().strftime("%m-%d %H:%M:%S ") + msg
    if sys.stdout:
        print(line, flush=True)
    if not test:
        path = os.path.join(HERE, "jarvis.log")
        if os.path.exists(path) and os.path.getsize(path) > 500_000:
            os.replace(path, path + ".1")
        with open(path, "a", encoding="utf-8") as f:
            f.write(line + "\n")


def beep(*tones):
    if not test:
        import winsound
        threading.Thread(target=lambda: [winsound.Beep(t, 90) for t in tones], daemon=True).start()


def dictating(since=None):
    """The user is dictating to an agent now, or did since `since` (dictd's log)."""
    try:
        path = os.path.join(DICTATION, "dictd.log")
        with open(path, "rb") as f:
            f.seek(max(0, os.path.getsize(path) - 6000))
            marks = re.findall(r"^(\S+ \S+) (start \((?:shortcut|mascot)|start|stop)", f.read().decode("utf-8", "replace"), re.M)
        now, when = datetime.datetime.now(), lambda m: datetime.datetime.strptime(m[0], "%Y-%m-%d %H:%M:%S.%f")
        if marks and marks[-1][1].startswith("start (") and now - when(marks[-1]) < datetime.timedelta(minutes=5):
            return True                   # "start mic=" is dictd itself starting
        return bool(since) and any(when(m) >= since for m in marks if m[1] != "start")
    except (OSError, ValueError):
        return False


VOICE_FILE = os.path.join(where.STATE, "agent-files", "agent-voice-speaking.json")


def agent_voice():
    """An agent's voice is really arriving at the microphone. The voice system's file alone is not enough: it is also there while
    a line waits (the user types or dictates), and with headphones nothing arrives. That made Jarvis deaf for 3 minutes
    on 2026-12-21."""
    return os.path.exists(VOICE_FILE) and pcsound.echo(pcsound.level()) > 250.0


def scrolling():
    return os.path.exists(SCROLL_ON)


def scroll_stop():
    if scrolling():
        open(SCROLL_STOP, "w").close()
        return True
    return False


def step(tool, args):
    """One tool call as a few words for the bar."""
    if "__scroll_" in tool:
        return "scrolling smoothly"
    if "computer_sound" in tool:
        return "listening to the computer"
    if "__screenshot" in tool:
        return "deleting the screenshot" if tool.endswith("delete") else "opening the screenshot" if tool.endswith("open") else "closing the picture" if tool.endswith("close") else "taking a screenshot"
    if tool.endswith("editor_map"):
        return "reading the map"
    if tool.endswith("__press"):
        return "pressing %s" % str(args.get("name", ""))[:40]
    if tool.endswith("chrome_open"):
        return "opening %s" % (args.get("url") or args.get("profile") or "Chrome")
    if tool.endswith("open_agent"):
        return "opening %s" % args.get("agent", "")
    if tool.endswith("chrome_close"):
        return "closing Chrome"
    if tool.endswith("editor_page"):
        return "opening the page in the editor"
    if tool.endswith("tell_me_when_done"):
        return "watching %s" % args.get("agent", "")
    if tool.endswith("chrome_page"):
        return "reading the page"
    if tool.endswith("__command"):
        return "running %s" % args.get("name", "")
    if tool.endswith("editor_outlines"):
        return "outlines %s" % ("on" if args.get("on") else "off")
    if tool.endswith("editor_browser"):
        return "browser: %s" % args.get("do", "")
    if tool.endswith("new_agent"):
        return "opening a new session"
    if "agent_chat" in tool:
        return {"send": "sending to %s", "write": "writing to %s", "clear": "emptying %s's box"}.get(args.get("do"), "reading %s's box") % args.get("agent", "the agent")
    if tool.endswith("observe"):
        return "looking at the screen"
    line = json.dumps(args)
    for key, words in (('"focus_window"', "switching window"), ('"launch_app"', "opening an app"), ('"open_url"', "opening a page"),
                       ('"text"', "typing"), ('"key"', "pressing keys"), ('"click"', "clicking"), ('"scroll"', "scrolling"),
                       ('"drag"', "dragging"), ('"wait"', "waiting")):
        if key in line:
            return words
    return "working"


def to_text(pcm):
    req = urllib.request.Request("http://127.0.0.1:47613/segments", data=pcm.tobytes(), method="POST")
    out = json.load(urllib.request.urlopen(req, timeout=40))
    if "error" in out:
        raise RuntimeError(out["error"])
    return " ".join((s.get("text", "") if isinstance(s, dict) else str(s[-1])).strip() for s in out["segments"]).strip()


# "Jarvis" the way speech to text writes it for real voices: Jarvis, Jervis, Charvis, Jarvi's, Jarvas, Джарвис...
NAME = r"\b(?:[jy]|ch|dj|sh)[aeu]r+[vw][aeiou]\w{0,2}(?:'s)?\b[\s,.!?:;-]*|\bд?жарвис\w*[\s,.!?:;-]*"


def command(text, sure=False):
    """What follows the last "Jarvis"; None when it was not said. `sure`: the sound alone was clear, so a name written
    wrong is skipped ("Hey Travis, open..."), and "" (listen for the task) stands for words that make no sense."""
    m = list(re.finditer(NAME, text, re.I))
    if m:
        return text[m[-1].end():].strip()
    m = re.match(r"\W*(?:hey|hay|hi|okay|ok)\b[\s,]+[\w']+[\s,.!?:;-]*", text, re.I) if sure else None
    return text[m.end():].strip() if m else "" if sure else None


class Agent:
    """The open conversation with Claude. busy: a request is being worked on. ended: when the last one ended.
    Claude can freeze in an endless loop and then hears nothing, "stop" included (2026-12-21, 2:54:49). watch() sees
    that no line came for STUCK s, ends it by number and gives a new one the story so far and the open request."""
    def __init__(self):
        self.proc, self.busy, self.text, self.ended, self.used, self.turns = None, False, "", 0.0, 0.0, 0
        self.skip, self.alive, self.cut, self.tries, self.request = 0, 0.0, 0.0, 0, ""
        self.patience = STUCK                               # longer while a slow tool runs
        self.missed = []                                    # done without the agent, for its next request
        self.story = collections.deque(maxlen=8)            # (what the user said, the answer)
        self.lock = threading.RLock()
        threading.Thread(target=self.watch, daemon=True).start()

    def _send(self, obj):
        self.proc.stdin.write(json.dumps(obj).encode("utf-8") + b"\n")
        self.proc.stdin.flush()

    def warm(self):
        """Start Claude ahead of the first request. A new conversation after 10 min, or 40 requests (pictures add up)."""
        with self.lock:
            up = self.proc and self.proc.poll() is None
            if up and not self.busy and (time.time() - self.used > 600 or self.turns >= 40):
                if time.time() - self.used > 600:
                    self.story.clear()
                self.close()
                up = False
            if not up:
                self.close(self.busy)                       # also what a dead one left behind
                self.turns, self.skip, self.cut, self.alive, self.patience = 0, 0, 0.0, time.time(), STUCK
                self.proc = subprocess.Popen([*where.WSL, AGENT, HERE], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                             stderr=subprocess.STDOUT, creationflags=NO_WINDOW)
                threading.Thread(target=self._read, args=(self.proc,), daemon=True).start()
            self.used = time.time()

    def _so_far(self):
        return "The conversation until now:\n" + "\n".join("User: %s\nYou: %s" % x for x in self.story) + "\n\n" if self.story else ""

    def ask(self, text):
        with self.lock:
            was = self.busy
            if was and re.fullmatch(CHEER, text, re.I):
                log("  (cheering on, not an interruption)")
                return
            if was and self.request and not re.search(CHANGE, text, re.I):
                self.add(text)
                return
            if was and self.request:
                text += "\n(Said while you were working on: %s)" % self.text
            self.warm()
            self.tries = 0
            self._ask(text, was)

    def add(self, text):
        """More about the task he is on: it reaches him after the step he is doing, nothing is cut off."""
        open(RESUME, "w").close()
        self.text = text
        bar.show("working", text)
        try:
            self._send({"type": "user", "message": {"role": "user", "content": text + "\n(Said while you work. Finish the step, then take this into account and go on.)"}})
        except OSError:
            self.alive = 0.0

    def _ask(self, text, cut=False):
        open(RESUME, "w").close()
        self.busy, self.request, self.text = True, text, text.split("\n")[0]
        bar.show("working", self.text)
        try:
            if cut:
                self._interrupt()
            first, self.turns, self.alive = self.turns == 0, self.turns + 1, time.time()
            before = self._so_far() if first else "(Since your last answer. %s)\n" % "\n".join(self.missed) if self.missed else ""
            self.missed = []
            self._send({"type": "user", "message": {"role": "user", "content": before + text}})
        except OSError as e:
            log("agent gone: %r" % e)
            self.alive = 0.0                                # watch() starts a new one

    def watch(self):
        while True:
            time.sleep(0.5)
            with self.lock:
                quiet = time.time() - self.alive
                dead = self.proc and self.proc.poll() is not None
                if not (self.busy and (quiet > self.patience or dead) or self.cut and time.time() - self.cut > STUCK_CUT):
                    continue
                log("agent stuck (%s, %.0f s without a sign of life): starting a new one" % ("dead" if dead else "frozen", quiet))
                busy, request, self.tries = self.busy, self.request, self.tries + 1
                self.close(busy and self.tries <= 2)        # still busy: the conversation must not close meanwhile
                if not busy:
                    continue
                if self.tries > 2:
                    self.ended = time.time()
                    bar.show("stopped", "I got stuck twice, please say it again")
                    continue
                bar.show("working", "I got stuck, starting again · " + self.text)
                self.warm()
                note = "" if "(You got stuck" in request else "\n(You got stuck during this and were started again. Look at the screen first: " \
                    "part of it may be done already. Never repeat a step that is done, above all not sending something twice.)"
                self._ask(request + note)

    def _interrupt(self):
        self.skip += 1                                      # the cut-off request still sends its own result
        self.cut = self.cut or time.time()
        self._send({"type": "control_request", "request_id": "i%d" % time.time_ns(), "request": {"subtype": "interrupt"}})

    def stop(self):
        with self.lock:
            if os.path.exists(RESUME):
                os.remove(RESUME)
            glided = scroll_stop()
            if not self.busy:
                return glided
            self.busy, self.ended = False, time.time()
            self.story.append((self.text, "(stopped by the user)"))
            try:
                self._interrupt()
            except OSError:
                self.close()
            return True

    def close(self, busy=False):
        """End Claude and DeskDive for sure: by number, and with -9, because a frozen one does not listen."""
        p, self.proc, self.busy, self.skip, self.cut = self.proc, None, busy, 0, 0.0
        subprocess.run(where.bash('p=$(cat "$S/agent.pid" 2>/dev/null) && grep -aq claude /proc/$p/cmdline 2>/dev/null && kill -9 $p; rm -f "$S/agent.pid"'), capture_output=True, creationflags=NO_WINDOW)
        subprocess.run(["taskkill", "/F", "/IM", "deskdive.exe"], capture_output=True, creationflags=NO_WINDOW)
        scroll_stop()
        if p and p.poll() is None:
            p.kill()

    def _read(self, p):
        for raw in p.stdout:
            try:
                o = json.loads(raw)
            except ValueError:
                log("  agent: " + raw.decode("utf-8", "replace").strip()[:200])
                continue
            with self.lock:
                if self.proc is not p:
                    return
                self.alive = time.time()
                self._line(o)

    def _line(self, o):
        kind = o.get("type")
        if kind == "control_response":
            self.cut = 0.0
        elif kind == "assistant" and not self.skip:
            for b in o["message"]["content"]:
                if b.get("type") == "tool_use":
                    self.busy = True                        # also when words that came late started a new turn
                    self.patience = max(self.patience, SLOW.get(b["name"].split("__")[-1], STUCK))
                    log("  %s %s" % (step(b["name"], b["input"]), json.dumps(b["input"])[:160]))
                    if self.busy:
                        bar.show("working", "%s · %s" % (step(b["name"], b["input"]), self.text))
        elif kind == "user" and isinstance(o["message"]["content"], list):
            self.patience = STUCK
            for b in o["message"]["content"]:
                if b.get("type") == "tool_result" and b.get("is_error"):
                    log("  refused or failed: " + str(b.get("content"))[:200])
        elif kind == "result":
            if self.skip:
                self.skip -= 1
                return
            said = str(o.get("result") or "").strip()
            self.busy, self.ended, self.tries = False, time.time(), 0
            log("  answer: " + said[:200])
            if said.strip(" .").upper() == "IGNORE":
                self.ended = 0.0                            # not for him: does not keep the conversation open
                bar.show("listening", "just talk")
            else:
                self.story.append((self.text, said[:300]))
                bar.show("done" if said else "stopped", said or "something went wrong")


class Frame(np.ndarray):
    """80 ms of the microphone, with how loud the computer played then (pc) and how loud it is (loud)."""
    pc, loud = 0.0, 0.0


def tag(a, pc=None):
    f = a.view(Frame)
    f.pc = pcsound.level() if pc is None else pc
    f.loud = float(np.sqrt(np.mean(a.astype(np.float32) ** 2)))
    pcsound.learn(f.loud, f.pc)
    return f


def user(f, speech):
    """Is this the user: louder than the room and than what the computer plays? A video never gives commands."""
    return f.loud > max(speech, pcsound.echo(f.pc))


def parsec():
    """The microphone of a PC connected over Parsec is there: Windows shows it only while its driver has one."""
    import winreg
    top = r"SOFTWARE\Microsoft\Windows\CurrentVersion\MMDevices\Audio\Capture"
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, top) as k:
            for i in range(winreg.QueryInfoKey(k)[0]):
                with winreg.OpenKey(k, winreg.EnumKey(k, i)) as d, winreg.OpenKey(d, "Properties") as p:
                    names = [str(v[1]) for v in (winreg.EnumValue(p, j) for j in range(winreg.QueryInfoKey(p)[1]))]
                    if winreg.QueryValueEx(d, "DeviceState")[0] == 1 and any(REMOTE in n.lower() for n in names if len(n) < 80):
                        return True
    except OSError:
        pass
    return False


class Remote:
    """Sound from the Parsec microphone. While it brings any, it replaces the microphone on this PC; a muted or
    disconnected one is pure zeros, and after 5 s of those this PC's own microphone counts again."""
    def __init__(self):
        self.heard, self.on = 0.0, False

    def feed(self, a, frames):
        if a.any():
            self.heard = time.time()
            if not self.on:
                log("listening to the Parsec microphone")
            self.on = True
        elif self.on and time.time() - self.heard > 5:
            self.on = False
            log("the Parsec microphone is silent: back to this PC's own")
        if self.on:
            frames.put(tag(a))           # what this PC plays comes back through the other PC's speakers, so it is still filtered


def hotkey(press):
    """Right Shift+. anywhere in Windows, also when typed over Parsec: see keys.py."""
    while True:
        k = subprocess.Popen([sys.executable, os.path.join(HERE, "keys.py")], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, creationflags=0x08000000)
        for line in k.stdout:
            press() if line.strip() == "press" else log("Right Shift+. is " + line.strip())
        log("Right Shift+. stopped, starting it again")
        time.sleep(5)


def microphone(frames):
    # MME, as dictd does; it cuts names at 31 characters. Start this from WSL (the jarvis command): started through
    # wscript it sees fewer devices and not the user's microphone (2026-12-21).
    import sounddevice as sd
    while True:
        try:
            mic = os.path.join(DICTATION, "mic.txt")
            want = open(mic, encoding="utf-8").read().strip() if os.path.exists(mic) else ""
            apis = [a["name"] for a in sd.query_hostapis()]
            dev = next((i for i, d in enumerate(sd.query_devices()) if d["max_input_channels"] and want and want.startswith(d["name"].rstrip())
                        and apis[d["hostapi"]] == "MME"), None)
            if want and dev is None:
                raise RuntimeError("%s is not connected" % want)
            far, there = Remote(), parsec()
            num = next((i for i, d in enumerate(sd.query_devices()) if there and d["max_input_channels"] and REMOTE in d["name"].lower()
                        and apis[d["hostapi"]] == "MME"), None)
            other = sd.InputStream(RATE, FRAME, num, 1, "int16", callback=lambda d, *_: far.feed(d[:, 0].copy(), frames)) if num is not None else None
            with sd.InputStream(RATE, FRAME, dev, 1, "int16", callback=lambda d, *_: far.on or frames.put(tag(d[:, 0].copy()))) as s, other or contextlib.nullcontext():
                log("listening on %s" % (want or "the default microphone"))
                while s.active and parsec() == there:
                    time.sleep(1)
                if s.active:
                    log("the Parsec microphone %s" % ("went away" if there else "is there"))
                    sd._terminate(), sd._initialize()       # else the list of microphones stays the old one
                    continue
        except Exception as e:  # noqa: BLE001 - unplugged microphone: try again
            log("microphone: %r, again in 10 s" % e)
        time.sleep(10)
        sd._terminate(), sd._initialize()


def wav(frames, path):
    with wave.open(path) as w:
        assert (w.getframerate(), w.getnchannels()) == (RATE, 1), "16 kHz mono please"
        pcm = np.frombuffer(w.readframes(w.getnframes()), np.int16)
    pcm = np.concatenate([np.zeros(RATE, np.int16), pcm, np.zeros(RATE * 5, np.int16)])
    for i in range(0, len(pcm) - FRAME, FRAME):
        frames.put(tag(pcm[i:i + FRAME], 0.0))
    frames.put(None)


abort = threading.Event()          # Stop on the bar while Jarvis is listening


# A sentence that stops on one of these is not finished: wait for the rest.
OPEN_END = r".*\b(and|or|but|so|the|an?|to|of|in|on|with|for|from|my|your|if|because|maybe|into|at|by|is|are|it's|can you|i want|want|then|about|can't)[\s,.…-]*"


def unfinished(text):
    return bool(re.fullmatch(OPEN_END, text.strip(), re.I | re.S))


def record(frames, said, speech, wait, first=None):
    """The microphone from now until SILENCE after the last speech, or `wait` s when nobody speaks."""
    last, n, started = 0.0, 0.0, False
    while n < LONGEST and not abort.is_set():
        f = frames.get()
        if f is None:
            frames.put(None)          # end of a test file: the main loop needs to see it too
            break
        said.append(f)
        n += FRAME / RATE
        if first and n < 0.7:
            first(f)                  # the wake score peaks a little after it starts
        if user(f, speech):
            last, started = n, started or n > 0.5
        if n - last > SILENCE and (started or n > wait):
            break
    return np.concatenate(said) if said else np.zeros(RATE, np.int16)


CHEER = r"((ok(ay)?|yes|yeah|yep|yup|good|nice|great|perfect|right|cool|alright|exactly|here we go|let'?s go|keep going|go on|go ahead|continue|you can do it|that'?s (right|it|good)|sounds good)[\s,.!]*)+"
CHANGE = r"\b(no|nope|not|don'?t|stop|wait|actually|instead|never ?mind|wrong|cancel|rather|undo|go back|leave (it|that))\b"
STOP = r"(please\s+|(ok(ay)?,?\s+)?(can|could) you (please )?)?(stop|cancel|never ?mind|abort|wait)( it| that| now| please| jarvis| scrolling)*[.!?, ]*"
BYE = r"(ok(ay)?[, ]+)?(good ?bye|bye( bye)?|go to sleep|that'?s (all|it)( for now)?|thanks?( you)?,? (that'?s all|bye))( jarvis)?[.! ]*"
ASK = r"(ok(ay)?,?\s+)?(please\s+)?((can|could) you\s+)?(please\s+)?(now\s+)?"
SHOT = ASK + r"(take|make|grab) (a|another|one) screenshot( of (my|the) (whole |entire |full )?screen)?( now| please)*(?P<open>,? and open (it|that))?[.!? ]*"
SHOT_OPEN = ASK + r"(open|show)( me)? (this|that|the|my) (last |new |latest )?screenshot( now| please)*[.!? ]*"
PC = r"(the |my |any )?(computer|pc|speaker|youtube|video|system)('?s)? ?(sounds?|audio|noise|videos?)?"
PC_OFF = ASK + r"(ignore|block|don'?t listen to|stop listening to) " + PC + r"[.!? ]*"
PC_ON = ASK + r"(listen to|hear|allow) " + PC + r"[.!? ]*"
SHOT_CLOSE = ASK + r"close (this|that|the|my|all) (last )?(screenshots?|pictures?|images?)( window)?( now| please)*[.!? ]*"
NOISE = r"\W*(thank you( for watching)?|thanks for watching|you|bye|oh|uh+|um+|hm+|i,? ?i|okay|so)?\W*"   # whisper on noise


class Talk:
    """One open conversation: what a sentence does."""
    def __init__(self, agent):
        self.agent, self.open, self.last = agent, False, 0.0

    def start(self):
        self.open, self.last = True, time.time()
        if not test:
            self.agent.warm()

    def end(self, why):
        if self.open:
            log("conversation closed: " + why)
        self.open = False
        scroll_stop()
        if not self.agent.busy:
            bar.show("hide")

    def hear(self, text, heard=""):
        if re.fullmatch(STOP, text, re.I) or self.agent.busy and re.fullmatch(r"(\W*[\w'-]+){1,3}\W+stop\W*", text, re.I):   # "Hey driver, stop"
            log("stop: %s" % ("task ended" if not test and self.agent.stop() else "nothing was running"))
            bar.show("stopped")
        elif re.fullmatch(BYE, text, re.I):
            self.agent.stop() if not test else None
            self.end("goodbye")
        elif re.fullmatch(NOISE, text, re.I):
            return
        elif re.fullmatch(PC_OFF, text, re.I) or re.fullmatch(PC_ON, text, re.I):
            on = bool(re.fullmatch(PC_ON, text, re.I))
            log("computer sound: %s" % ("heard" if on else "ignored"))
            if not test:
                pcsound.allow(on)
            bar.show("done", "I %s hear what the computer plays" % ("can now" if on else "no longer"))
        elif not self.agent.busy and (re.fullmatch(SHOT, text, re.I) or re.fullmatch(SHOT_OPEN, text, re.I) or re.fullmatch(SHOT_CLOSE, text, re.I)):
            self.shot(text)
        else:
            log("task: %s %s" % (text, heard))
            if not test:
                self.agent.ask(text)
        self.last = time.time()

    def shot(self, text):
        """The plain screenshot requests need no thinking: done here, and told to the agent with the next request."""
        t0, m = time.time(), re.fullmatch(SHOT, text, re.I)
        if test:
            return log("screenshot: close" if re.fullmatch(SHOT_CLOSE, text, re.I) else "screenshot: %s" % ("take" + (" and open" if m["open"] else "") if m else "open"))
        import shot
        try:
            path, copied = None, True
            if re.fullmatch(SHOT_CLOSE, text, re.I):
                import uia
                done = uia.close_pictures()
                bar.show("done", "Closed the picture" if done else "No picture is open")
                log("closed %s in %.2f s" % (done, time.time() - t0))
                self.agent.missed.append("User: %s\nDone already: closed %s" % (text, done or "nothing, none was open"))
                self.agent.ended = time.time()
                return
            if m:
                path, _, copied = shot.take()
                bar.show("done", "Screenshot saved" + (" and copied" if copied else ""))
            if not m or m["open"]:
                path, where = shot.show(path)
                bar.show("done", "The screenshot is open in " + where)
            log("screenshot %s in %.2f s" % (os.path.basename(path), time.time() - t0))
            self.agent.story.append((text, "Done: " + os.path.basename(path)))
            self.agent.missed.append("User: %s\nDone already by your screenshot tool: %s" % (text, os.path.basename(path)))
        except Exception as e:  # noqa: BLE001
            log("screenshot failed: %r" % e)
            bar.show("stopped", "the screenshot did not work")
        self.agent.ended = time.time()

    def left(self):
        """Seconds until the conversation closes, or None while he works or scrolls. Reading along is not leaving."""
        if scrolling():
            self.last = time.time()
        return None if self.agent.busy or scrolling() else QUIET_END - (time.time() - max(self.last, self.agent.ended))


def main():
    model = Model(wakeword_models=[os.path.join(HERE, "models", "hey_jarvis_v0.1.onnx")], inference_framework="onnx",
                  melspec_model_path=os.path.join(HERE, "models", "melspectrogram.onnx"),
                  embedding_model_path=os.path.join(HERE, "models", "embedding_model.onnx"))
    frames, agent = queue.Queue(), Agent()
    talk = Talk(agent)

    def pressed():                        # Stop on the bar: the task, or the conversation when nothing runs
        abort.set()
        bar.show("stopped") if agent.stop() else talk.end("Stop on the bar")
    bar.on_stop = lambda: threading.Thread(target=pressed, daemon=True).start()
    bar.left = lambda: talk.left() if talk.open else None
    bar.talking = lambda: talk.open
    bar.scrolling = scrolling
    bar.pc_heard, bar.on_pc = pcsound.heard, lambda: (pcsound.allow(not pcsound.heard()), log("button: computer sound %s" % ("heard" if pcsound.heard() else "ignored")))
    if not test:
        pcsound.start()
    ring = collections.deque(maxlen=int(2.5 * RATE / FRAME))        # the wake words themselves
    quiet = collections.deque([200.0] * 25, maxlen=75)              # loudness of the last 6 s, for the noise floor
    threading.Thread(target=wav, args=(frames, sys.argv[-1]), daemon=True).start() if test else \
        threading.Thread(target=microphone, args=(frames,), daemon=True).start()
    key, at = threading.Event(), [0.0]

    def again():                            # a second press within 3 s is the same press; later it stops him
        if not talk.open:
            at[0] = time.time()
            key.set()
        elif time.time() - at[0] > 3:
            log("Right Shift+. pressed: stop")
            pressed()
    if not test:
        threading.Thread(target=hotkey, args=(again,), daemon=True).start()
    voice, run, heard_s = 1000.0, 0, 0.0                            # loudness of the wake words; loud frames in a row
    while True:
        f = frames.get()
        if f is None:
            return log("end of file, conversation %s" % ("open" if talk.open else "closed"))
        heard_s += FRAME / RATE
        ring.append(f)
        quiet.append(f.loud)
        floor = float(np.percentile(quiet, 20))
        speech = max(250.0, floor * 3)
        score = float(max(model.predict(f).values()))
        abort.clear()
        if key.is_set():                    # Right Shift+.: the same as "Hey Jarvis"; pressed again: the same as Stop on the bar
            key.clear()
            log("Right Shift+. pressed")
            beep(1175)
            talk.start()
            bar.show("listening", "just talk")
            voice, run = 300.0, 0
            model.reset(), ring.clear()
            continue
        if talk.open and not test and not agent.busy and (talk.left() or 1) <= 0:
            talk.end("%d s without speech" % QUIET_END)
            continue
        woke = score >= WAKE
        run = run + 1 if user(f, max(speech, voice * QUIETER if talk.open else 0)) else 0
        if not woke and not (talk.open and run >= 3):               # 3 frames: 0.24 s of speech, not a click
            continue
        if woke and any(x.pc > 0.01 for x in ring) and sum(user(x, speech) for x in list(ring)[-16:]) < 4:
            log("a \"Hey Jarvis\" (score %.2f) from the computer's own sound: ignored" % score)
            model.reset(), ring.clear()
            continue
        if not test and (dictating() or agent_voice()):
            if woke:                                        # never silently: the log must say why he did not react
                log("heard \"Hey Jarvis\" but not listening: %s" % ("a dictation is running" if dictating() else "an agent is speaking out loud"))
            model.reset(), ring.clear()
            run = 0
            continue
        began = datetime.datetime.now() - datetime.timedelta(seconds=1)
        try:
            if woke:
                beep(1175) if not talk.open else None
                talk.start()
                bar.show("listening", "just talk")
                peak = [score]
                pcm = record(frames, list(ring), speech, NO_SPEECH, lambda f: peak.append(float(max(model.predict(f).values()))))
                n = [x.loud for x in ring]
                text = to_text(pcm)
                said = command(text, max(peak) >= SURE)
                heard = "(score %.2f, heard: %s)" % (max(peak), text[:60])
                if said is None:
                    log("ignored " + heard)
                    if not agent.busy:
                        talk.open = False
                        bar.show("hide")
                    continue
                voice = max(300.0, float(np.percentile(n, 80)))
            else:
                talk.last = time.time()
                bar.show("hearing") if not agent.busy else None
                text = to_text(record(frames, list(ring)[-10:], speech, 1.0))
                named = command(text)
                said, heard = text if named is None else named, ""
            for _ in range(3):                                      # people stop to think in the middle of a sentence
                if not unfinished(said) or abort.is_set():
                    break
                bar.show("hearing", said + " …") if not agent.busy else None
                more = to_text(record(frames, [], speech, 3.0))
                if not re.search(r"\w", more):
                    break
                said = said.rstrip(" .…,-") + " " + more
            if abort.is_set():
                continue
            if not test and (dictating(began) or agent_voice()):
                log("not for Jarvis: dictation or an agent's voice")
                bar.show("listening", "just talk") if talk.open and not agent.busy else None
                continue
            if re.search(r"\w", said):
                talk.hear(said, heard)
            if talk.open and not agent.busy and not any(re.fullmatch(x, said, re.I) for x in (STOP, SHOT, SHOT_OPEN, SHOT_CLOSE, PC_ON, PC_OFF)):
                bar.show("listening", "just talk")
        except Exception as e:  # noqa: BLE001
            log("speech to text failed: %r" % e)
            bar.show("stopped", "could not turn the speech into text")
        finally:
            model.reset(), ring.clear()
            run = 0


if __name__ == "__main__":
    if not test:
        import socket
        lock = socket.socket()
        try:
            lock.bind(("127.0.0.1", 47619))     # one listener at a time
        except OSError:
            sys.exit("already running")
        import listen
        listen.notify = lambda t: (log("told the user: " + t), beep(880, 1175, 1400), bar.show("done", t))
        listen.start(lock, to_text)
    if test:
        main()
    else:
        threading.Thread(target=main, daemon=True).start()
        bar.run()                               # the bar needs the main thread
