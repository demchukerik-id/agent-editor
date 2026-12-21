"""agent-panel hub: runs the browser agents and connects them to the Chrome extension.

One process, one lock. It listens on 127.0.0.1:7778 for
  - the extension's service worker (WebSocket, role "ext"): browser tool calls go out, results come back;
  - side panels (WebSocket, role "panel"): an agent's live transcript, Erik's typing, stop;
  - the CLI and the bridge server (HTTP, bearer token): open, send, reply, stop, close, list.
and on a unix socket for the per-agent MCP servers, whose tool calls it forwards to the extension.

Each browser agent is a headless `claude -p` stream-json process with only the agent-panel MCP
tools, started on its first message and stopped after IDLE_STOP_S without work (it resumes its
session on the next message). Agents are closed after AGENT_TTL_S idle (the bridge's 5 h rule).
"""
import fcntl
import json
import os
import queue
import re
import secrets
import socket
import shutil
import socketserver
import subprocess
import sys
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ws  # noqa: E402

HERE = Path(__file__).resolve().parent
PORT = int(os.environ.get("AP_PORT", "7778"))
STATE = Path(os.environ.get("AP_STATE", Path.home() / ".local/state/agent-panel"))
TOKEN_FILE = Path(os.environ.get("AP_TOKEN_FILE", Path.home() / ".config/claude-web-bridge/token"))
EXT_ID = (HERE.parent / "extension" / "EXTENSION_ID").read_text().strip()
MODEL = os.environ.get("AP_MODEL", "sonnet")
EFFORT = os.environ.get("AP_EFFORT", "medium")
MAX_AGENTS = 3
IDLE_STOP_S = 20 * 60
AGENT_TTL_S = 5 * 3600
TOOL_TIMEOUT_S = 60
ASK_TIMEOUT_S = 10 * 60
TEST_ASK_TIMEOUT_S = 60         # test agents (open-panel --test) never wait long on Erik
HISTORY_MAX = 400
# Erik's own working rules, loaded into every browser agent at start as Claude in Chrome loads them (his skills by name)
SKILLS = [s for s in os.environ.get("AP_SKILLS", "erik-oversight,tab-hygiene").split(",") if s]
GIF_MAX_FRAMES = 300
KEEP_DAYS = 30               # data of browser agents nobody opened for this long is deleted (transcripts, pictures, frames)
HISTORY_IMAGES = 12          # pictures kept in a chat's history (older ones keep their [Image #N] tag, not the pixels)
ALLOWED_HOSTS = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}
ALLOWED_ORIGIN = f"chrome-extension://{EXT_ID}"

lock = threading.RLock()
agents: dict = {}            # id -> Agent
ext_conns: list = []         # Conn with role ext
pending_tools: dict = {}     # request id -> {"event", "result"}
replies: dict = {}           # message id -> {"event", "text"}
pending_asks: dict = {}      # ask id -> {"event", "answer", "note"}


def proc_age() -> float:
    """Seconds since this process started (kernel start time vs the boot clock, so imports and setup count)."""
    try:
        ticks = int(open("/proc/self/stat").read().rsplit(")", 1)[1].split()[19])
        return time.clock_gettime(time.CLOCK_BOOTTIME) - ticks / os.sysconf("SC_CLK_TCK")
    except (OSError, ValueError, IndexError):
        return 0.0


DEV_EVENTS = Path(os.environ.get("AP_DEV_EVENTS") or Path.home() / ".local/state/agent-panel/dev-events.jsonl")
dev_lock = threading.Lock()


def ext_sha() -> str:
    """8 hex of the extension folder's contents (same recipe as ap-dev: sorted file names, then bytes)."""
    import hashlib
    h = hashlib.sha256()
    try:
        for f in sorted((HERE.parent / "extension").iterdir()):
            if f.is_file():
                h.update(f.read_bytes())
    except OSError:
        return ""
    return h.hexdigest()[:8]


def dev_event(cmd: str, dur_s: float, result: str, test: bool, d: dict) -> None:
    """One schema v1 line in the dev-events file (read by dev/ap-metrics). Never raises; a failed write is logged."""
    line = json.dumps({"v": 1, "ts": round(time.time(), 3), "src": "hub", "cmd": cmd, "dur_s": round(dur_s, 3),
                       "result": result, "test": bool(test), "session": "", "pane": "", "ext_sha": ext_sha(), "d": d})
    try:
        with dev_lock:
            DEV_EVENTS.parent.mkdir(parents=True, exist_ok=True)
            if DEV_EVENTS.exists() and DEV_EVENTS.stat().st_size > 5 * 1024 * 1024:
                DEV_EVENTS.replace(DEV_EVENTS.with_name(DEV_EVENTS.stem + ".1.jsonl"))
            with open(DEV_EVENTS, "a") as f:
                f.write(line + "\n")
    except Exception as e:
        log(f"metrics: could not write event ({e})")


def log(msg: str) -> None:
    print(time.strftime("%H:%M:%S"), msg, flush=True)


def token() -> str:
    return TOKEN_FILE.read_text().strip()


# ---------------------------------------------------------------- connections

class Conn:
    def __init__(self, wfile, role, info):
        self.wfile, self.role, self.info = wfile, role, info
        self.wlock = threading.Lock()

    def send(self, obj) -> bool:
        try:
            with self.wlock:
                self.wfile.write(ws.encode(json.dumps(obj)))
                self.wfile.flush()
            return True
        except OSError:
            return False


def ext_for(agent) -> "Conn | None":
    """The extension connection that owns the agent's profile, else the first one."""
    with lock:
        for c in ext_conns:
            if agent is None or c.info.get("profile") == agent.profile:
                return c
        return ext_conns[0] if ext_conns else None


def ext_call(agent, kind: str, args: dict, timeout: float = TOOL_TIMEOUT_S) -> dict:
    c = ext_for(agent)
    if not c:
        return {"error": "Chrome is not connected to agent-panel (extension not loaded or Chrome closed)."}
    rid = uuid.uuid4().hex
    slot = {"event": threading.Event(), "result": None}
    with lock:
        pending_tools[rid] = slot
    c.send({"type": "tool", "id": rid, "agent": agent.id if agent else None,
            "group": agent.group if agent else None, "tool": kind, "args": args})
    ok = slot["event"].wait(timeout)
    with lock:
        pending_tools.pop(rid, None)
    if not ok:
        return {"error": f"The browser did not answer within {int(timeout)} s."}
    return slot["result"] or {"error": "empty result"}


# ---------------------------------------------------------------- agents

ACTION_VERBS = {
    "navigate": "Opened", "screenshot": "Captured screenshot", "read_page": "Read page",
    "get_page_text": "Read page text", "find": "Found", "click": "Clicked", "type": "Typed",
    "key": "Pressed", "scroll": "Scrolled", "form_input": "Filled", "tab_new": "Opened tab",
    "tab_select": "Switched tab", "tab_close": "Closed tab", "wait": "Waited",
    "download": "Downloaded", "tabs_context": None, "read_console": "Read console",
    "ask": None, "current_site": None, "status": None, "javascript": "Ran page script",
}


class Agent:
    def __init__(self, aid, from_pane, profile):
        self.id, self.from_pane, self.profile = aid, from_pane, profile
        self.group = None            # Chrome tab group id, set by the extension
        self.tab_id = None           # first tab, the bridge's panel tab id
        self.session = None          # claude session id, for --resume
        self.model, self.effort = MODEL, EFFORT
        self.mode = "ask"            # ask: Erik approves risky actions; auto: act without asking
        self.test = False            # test agent (open-panel --test): auto mode, 60 s ask timeout, closed by ap-dev clean
        self.proc = None
        self.inbox: queue.Queue = queue.Queue()
        self.current = None          # message being worked on
        self.history: list = []
        self.panels: list = []       # Conn with role panel
        self.last_active = time.time()
        self.last_reply = None
        self.actions: list = []
        self.gif: "list | None" = None   # frame files while a GIF recording runs
        self.cwd = STATE / "agents" / aid
        self.cwd.mkdir(parents=True, exist_ok=True, mode=0o700)
        threading.Thread(target=self._work, daemon=True, name=f"work-{aid}").start()

    # events shown in the side panel
    def emit(self, ev: dict) -> None:
        ev.setdefault("t", time.time())
        with lock:
            self.history.append(ev)
            del self.history[:-HISTORY_MAX]
            if ev.get("kind") == "image":   # only the newest pictures keep their pixels in memory
                imgs = [e for e in self.history if e.get("kind") == "image" and e.get("data")]
                for old in imgs[:-HISTORY_IMAGES]:
                    old["data"] = ""
            panels = list(self.panels)
        for p in panels:
            if not p.send({"type": "event", "agent": self.id, "event": ev}):
                with lock:
                    if p in self.panels:
                        self.panels.remove(p)

    def busy(self) -> bool:
        return self.current is not None or not self.inbox.empty()

    def _start(self) -> None:
        mcp = self.cwd / "mcp.json"
        mcp.write_text(json.dumps({"mcpServers": {"agent-panel": {
            "command": sys.executable, "args": ["-I", str(HERE / "mcp_server.py")],
            "env": {"AP_AGENT": self.id, "AP_SOCK": str(STATE / "hub.sock"),
                    "MCP_TOOL_TIMEOUT": str(ASK_TIMEOUT_S * 1000)}}}}))
        prompt = self.cwd / "prompt.md"
        prompt.write_text(agent_prompt())
        cmd = ["claude", "-p", "--input-format", "stream-json", "--output-format", "stream-json",
               "--verbose", "--include-partial-messages", "--model", self.model, "--effort", self.effort,
               "--tools", "", "--strict-mcp-config", "--mcp-config", str(mcp),
               "--allowedTools", "mcp__agent-panel", "--setting-sources", "",   # the server name allows all its tools
               "--append-system-prompt-file", str(prompt)]
        if self.session:
            cmd += ["--resume", self.session]
        env = dict(os.environ, MCP_TOOL_TIMEOUT=str(ASK_TIMEOUT_S * 1000))
        self.proc = subprocess.Popen(cmd, cwd=self.cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL, text=True, bufsize=1, env=env)
        self.results: queue.Queue = queue.Queue()
        threading.Thread(target=self._read, args=(self.proc,), daemon=True).start()
        log(f"{self.id}: started claude pid {self.proc.pid}" + (" (resume)" if self.session else ""))

    def stop_process(self) -> None:
        p, self.proc = self.proc, None
        if p and p.poll() is None:
            try:
                p.stdin.close()
                p.wait(timeout=10)
            except Exception:
                p.kill()
            log(f"{self.id}: stopped claude pid {p.pid}")

    def _read(self, proc) -> None:
        for line in proc.stdout:
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            t = ev.get("type")
            if t == "system" and ev.get("subtype") == "init":
                self.session = ev.get("session_id") or self.session
                save_agents()
            elif t == "stream_event":
                d = ev.get("event", {})
                if d.get("type") == "content_block_delta" and d.get("delta", {}).get("type") == "text_delta":
                    self.emit({"kind": "delta", "text": d["delta"]["text"]})
            elif t == "assistant":
                for block in ev.get("message", {}).get("content", []):
                    if block.get("type") == "text" and block.get("text", "").strip():
                        self.emit({"kind": "say", "text": block["text"]})
                    elif block.get("type") == "tool_use":
                        name = block.get("name", "").split("__")[-1]
                        self.emit({"kind": "tool", "name": name, "args": block.get("input", {}), "tool_id": block.get("id")})
            elif t == "user":
                for block in ev.get("message", {}).get("content", []) if isinstance(ev.get("message", {}).get("content"), list) else []:
                    if block.get("type") == "tool_result":
                        self.emit({"kind": "tool_result", "tool_id": block.get("tool_use_id"),
                                   "error": bool(block.get("is_error")), "content": _summarize(block.get("content"))})
            elif t == "result":
                self.results.put(ev)
        self.results.put(None)  # process ended

    def _work(self) -> None:
        while True:
            try:
                msg = self.inbox.get(timeout=30)
            except queue.Empty:
                if self.proc and time.time() - self.last_active > IDLE_STOP_S:
                    self.stop_process()
                continue
            self.current = msg
            save_agents()
            self.actions = []
            self.last_active = time.time()
            self.emit({"kind": "in", "from": msg["from_pane"], "text": msg["text"], "id": msg["id"],
                       "images": len(msg.get("images") or [])})
            self.set_status("working")
            t0 = time.time()
            text = self._run(msg)
            reply = format_reply(text, self.actions)
            self.emit({"kind": "done", "id": msg["id"], "secs": round(time.time() - t0), "reply": reply, "to": msg["from_pane"]})
            bad = text in ("Stopped.", "The browser agent stopped unexpectedly.", "The browser agent could not start.")
            dev_event("task", time.time() - t0, "error" if bad else "pass", self.test,
                      {"agent": self.id, "test": self.test, "secs": round(time.time() - t0, 1), "actions": len(self.actions)})
            self.set_status("idle" if not self.inbox.empty() else "done")
            self.current = None
            self.last_active = time.time()
            save_agents()
            deliver(self, msg, reply)

    def _run(self, msg) -> str:
        for attempt in (1, 2):
            if not self.proc or self.proc.poll() is not None:
                self._start()
            try:
                content = msg["text"]
                if msg.get("images"):  # pasted or attached in the side panel
                    content = [{"type": "image", "source": {"type": "base64", "media_type": im["mime"], "data": im["data"]}}
                               for im in msg["images"]] + [{"type": "text", "text": msg["text"] or "(see the image)"}]
                self.proc.stdin.write(json.dumps({"type": "user", "message": {"role": "user", "content": content}}) + "\n")
                self.proc.stdin.flush()
            except OSError:
                self.proc = None
                continue
            ev = self.results.get()
            if ev is None:  # died mid-turn; resume once
                self.proc = None
                if attempt == 1:
                    continue
                return "The browser agent stopped unexpectedly."
            if ev.get("subtype") == "error_during_execution":
                return "Stopped."
            return ev.get("result") or ""
        return "The browser agent could not start."

    def apply_settings(self, model=None, effort=None, mode=None) -> None:
        """Panel's model, effort and approve mode. A new model or effort takes effect on the next
        message: the process restarts with --resume, so the conversation is kept."""
        changed = False
        if model in ("sonnet", "opus", "haiku") and model != self.model:
            self.model, changed = model, True
        if effort in ("low", "medium", "high") and effort != self.effort:
            self.effort, changed = effort, True
        if mode in ("ask", "auto"):
            self.mode = mode
        if changed and not self.current:
            self.stop_process()
        self.emit({"kind": "settings", "model": self.model, "effort": self.effort, "mode": self.mode})
        save_agents()

    def new_task(self) -> None:
        """New task: same agent and tabs, fresh conversation."""
        self.interrupt()
        self.stop_process()
        self.session = None
        with lock:
            self.history = []
        self.emit({"kind": "note", "text": "new task"})
        save_agents()

    def set_status(self, state: str) -> None:
        """Group title mark and the page's border and Stop button (K1, K2). Never blocks the work."""
        if self.group is not None:
            threading.Thread(target=ext_call, args=(self, "status", {"state": state}, 10), daemon=True).start()

    def interrupt(self) -> None:
        if self.proc and self.proc.poll() is None and self.current:
            try:
                self.proc.stdin.write(json.dumps({"type": "control_request", "request_id": uuid.uuid4().hex,
                                                  "request": {"subtype": "interrupt"}}) + "\n")
                self.proc.stdin.flush()
            except OSError:
                pass
            self.emit({"kind": "note", "text": "Stop requested."})


def _summarize(content) -> str:
    if isinstance(content, list):
        parts = []
        for c in content:
            if c.get("type") == "text":
                parts.append(c.get("text", ""))
            elif c.get("type") == "image":
                parts.append("[image]")
        content = "\n".join(parts)
    content = str(content or "")
    return content if len(content) <= 300 else content[:300] + "…"


def action_line(name: str, args: dict) -> "str | None":
    verb = ACTION_VERBS.get(name, name)
    if verb is None:
        return None
    if name == "navigate":
        return f"Opened {re.sub(r'^https?://', '', args.get('url', ''))[:70]}"
    if name in ("click", "form_input") and args.get("description"):
        return f"{verb} {args['description'][:70]}"
    if name == "find" and args.get("query"):
        return f"Found {args['query'][:70]}"
    if name == "type":
        return "Typed text"
    if name == "key":
        return f"Pressed {args.get('key', '')}"
    return verb


def format_reply(answer: str, actions: list) -> str:
    """Same shape the bridge's reply_format.py produces: Answer, then Actions (N) folded xN."""
    folded = []
    for a in actions:
        if folded and folded[-1][0] == a:
            folded[-1][1] += 1
        else:
            folded.append([a, 1])
    parts = ["Answer", answer.strip() or "(the agent returned no text)"]
    if folded:
        parts += ["", f"Actions ({len(actions)})"]
        parts += [f"{i}. {a}" + (f" x{n}" if n > 1 else "") for i, (a, n) in enumerate(folded, 1)]
    return "\n".join(parts)


def deliver(agent, msg, reply: str) -> None:
    """Hand the reply to whoever waits: a long-poll on /reply, or the bridge server's paste."""
    with lock:
        slot = replies.setdefault(msg["id"], {"event": threading.Event(), "text": None})
    slot["text"] = reply
    slot["event"].set()
    agent.last_reply = {"text": reply, "ts": time.time()}
    if str(msg.get("from_pane", "")).startswith("%"):
        # The bridge server pastes it into the tmux pane with its usual hold-while-typing rules
        # and the "[browser-bridge /apN → %pane]" stamp (server.py accepts "panel" for /apN).
        try:
            import urllib.request
            req = urllib.request.Request("http://127.0.0.1:7777/reply", method="POST",
                                         data=json.dumps({"id": msg["id"], "from_pane": msg["from_pane"],
                                                          "from_agent": agent.id, "panel": "/" + agent.id,
                                                          "text": reply}).encode(),
                                         headers={"Authorization": f"Bearer {token()}", "Content-Type": "application/json"})
            urllib.request.urlopen(req, timeout=10).read()
        except Exception as e:
            log(f"{agent.id}: bridge reply failed: {e}")


def notify_pane(agent, text: str) -> None:
    """A connect or close line for the agent's caller pane (C8), through the bridge's paste."""
    if not str(agent.from_pane).startswith("%"):
        return
    deliver(agent, {"id": uuid.uuid4().hex, "from_pane": agent.from_pane}, text)


def save_agents() -> None:
    """Write the agents (no images) so a hub restart re-adopts them (B5). Atomic, 0600."""
    with lock:
        data = [{"id": a.id, "from_pane": a.from_pane, "profile": a.profile, "group": a.group, "tab_id": a.tab_id,
                 "session": a.session, "last_active": a.last_active, "current": {k: v for k, v in a.current.items() if k != "images"} if a.current else None,
                 "model": a.model, "effort": a.effort, "mode": a.mode, "test": a.test,
                 "history": [e for e in a.history if e.get("kind") not in ("image", "delta")][-150:]}
                for a in agents.values()]
    tmp = STATE / "agents.json.tmp"
    tmp.write_text(json.dumps(data))
    os.chmod(tmp, 0o600)
    tmp.replace(STATE / "agents.json")


def load_agents() -> None:
    try:
        data = json.loads((STATE / "agents.json").read_text())
    except (OSError, ValueError):
        return
    for d in data:
        a = Agent(d["id"], d["from_pane"], d.get("profile", "Default"))
        a.group, a.tab_id, a.session = d.get("group"), d.get("tab_id"), d.get("session")
        a.last_active, a.history = d.get("last_active", time.time()), d.get("history", [])
        a.model, a.effort, a.mode = d.get("model", MODEL), d.get("effort", EFFORT), d.get("mode", "ask")
        a.test = bool(d.get("test"))
        agents[a.id] = a
        a.emit({"kind": "note", "text": "hub restarted · conversation kept"})
        cur = d.get("current")
        if cur and not cur.get("replayed"):  # in flight when the hub stopped: run it once more, never twice
            cur["replayed"] = True
            cur["text"] = "(The hub restarted while you were on this task; check what is already done before repeating anything.) " + cur["text"]
            a.inbox.put(cur)
        log(f"{a.id}: re-adopted (session {a.session})")


def new_agent_id() -> str:
    n = 1
    while f"ap{n}" in agents:
        n += 1
    return f"ap{n}"


def open_agent(from_pane: str, url: str, profile: str, bounds: "dict | None" = None, test: bool = False) -> dict:
    with lock:
        # real agents and test agents have separate limits: opening a test agent never closes one of Erik's agents
        same = [a for a in agents.values() if a.test == test]
        if len(same) >= MAX_AGENTS:
            idle = sorted((a for a in same if not a.busy()), key=lambda a: a.last_active)
            if not idle:
                return {"error": f"all {MAX_AGENTS} browser agents are busy; try again when one finishes"}
            close_agent(idle[0].id, close_tabs=True)
        if test and profile in ("", "Default") and any(c.info.get("profile") == "Test" for c in ext_conns):
            profile = "Test"   # the hidden test browser (ap-dev test-browser) runs: test agents work there, not on Erik's screen
        a = Agent(new_agent_id(), from_pane, profile)
        if test:   # for test sites only: never waits on Erik; its tab group says "test"
            a.test, a.mode = True, "auto"
        agents[a.id] = a
    r = ext_call(a, "open_group", {"url": url or "about:blank", "title": f"test {a.id}" if a.test else a.id, "bounds": bounds})
    if r.get("error"):
        with lock:
            agents.pop(a.id, None)
        return r
    a.group, a.tab_id = r.get("group"), r.get("tab_id")
    try:
        import panel_open
        shown = panel_open.open_panel(EXT_ID, a.tab_id)
    except Exception as e:  # the agent works without the panel (D2)
        shown = f"error: {e}"
    log(f"{a.id}: side panel {shown}")
    a.emit({"kind": "note", "text": f"connected · for {from_pane}"})
    save_agents()
    return {"agent": a.id, "tab_id": a.tab_id, "group": a.group, "panel": shown}


def start_agent_on_tab(tab_id: int, profile: str) -> dict:
    """A browser agent for a tab Erik has open (the side panel opened there): the tab becomes its group."""
    with lock:
        if len(agents) >= MAX_AGENTS:
            idle = sorted((a for a in agents.values() if not a.busy()), key=lambda a: a.last_active)
            if not idle:
                return {"error": f"all {MAX_AGENTS} browser agents are busy; try again when one finishes"}
            close_agent(idle[0].id, close_tabs=False)
        a = Agent(new_agent_id(), "Erik (side panel)", profile)
        agents[a.id] = a
    r = ext_call(a, "adopt_tab", {"tab_id": tab_id, "title": a.id})
    if r.get("error"):
        with lock:
            agents.pop(a.id, None)
        return r
    a.group, a.tab_id = r.get("group"), tab_id
    a.emit({"kind": "note", "text": "started in this tab"})
    save_agents()
    log(f"{a.id}: started from the side panel on tab {tab_id}")
    return {"agent": a.id}


def transcript_dir(a) -> Path:
    """Claude Code keeps the agent's transcript under ~/.claude/projects/<cwd with / and . as ->."""
    return Path.home() / ".claude" / "projects" / re.sub(r"[/.]", "-", str(a.cwd))


def close_agent(aid: str, close_tabs: bool, delete: bool = False) -> dict:
    with lock:
        a = agents.pop(aid, None)
    if not a:
        return {"error": f"unknown agent {aid}"}
    save_agents()
    a.interrupt()
    a.stop_process()
    if close_tabs and a.group is not None:
        ext_call(a, "close_group", {}, timeout=10)
    if delete:  # delete-chat: the conversation goes too (A9)
        import shutil
        shutil.rmtree(transcript_dir(a), ignore_errors=True)
        shutil.rmtree(a.cwd, ignore_errors=True)
    return {"closed": aid, "deleted": delete}


def terminal_agents() -> list:
    """Erik's terminal agents now: (name, tmux pane, working|idle), from agents-busy."""
    try:
        out = subprocess.run(["agents-busy"], capture_output=True, text=True, timeout=15).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    rows = []
    for line in out.splitlines():
        m = re.match(r"(WORKING|idle)\s+(.+?)\s+(%\d+)\s", line)
        if m:
            rows.append((m.group(2).strip(), m.group(3), m.group(1).lower()))
    return rows


def message_agent(a, to: str, text: str) -> dict:
    """Send a message (research results, a question) to one of Erik's terminal agents, by name or pane.
    It lands in that agent's chat as "[browser-bridge /apN → %pane] ...", like a reply."""
    if not text.strip():
        return {"error": "nothing to send"}
    want = to.strip().lower()
    hit = [(n, p) for n, p, _ in terminal_agents() if want in (p.lower(), n.lower()) or n.lower().split(" v")[0] == want]
    if not hit:
        names = ", ".join(f"{n} ({p})" for n, p, _ in terminal_agents())
        return {"error": f"no terminal agent '{to}'. Agents now: {names or 'none'}"}
    name, pane = hit[0]
    deliver(a, {"id": uuid.uuid4().hex, "from_pane": pane}, text.strip())
    a.emit({"kind": "note", "text": f"sent to {name} ({pane})"})
    return {"text": f"sent to {name} ({pane})"}


def prune_old(now: float) -> None:
    """Delete what browser agents left that nobody opened for KEEP_DAYS: their work folders (pictures,
    GIF frames) and their Claude transcripts. Live agents are never touched."""
    cut = now - KEEP_DAYS * 86400
    with lock:
        live = set(agents)
    newest = lambda p: max([p.stat().st_mtime] + [f.stat().st_mtime for f in p.rglob("*") if f.exists()])
    gone = 0
    for d in (STATE / "agents").glob("*"):
        if d.is_dir() and d.name not in live and newest(d) < cut:
            shutil.rmtree(d, ignore_errors=True)
            gone += 1
    for d in (Path.home() / ".claude" / "projects").glob("*-local-state-agent-panel-agents-*"):
        aid = d.name.rsplit("-agents-", 1)[-1]
        for f in d.glob("*"):   # one file or folder per conversation; a live agent's current one is recent anyway
            if (aid not in live or f.stat().st_mtime < cut) and newest(f) < cut:
                shutil.rmtree(f, ignore_errors=True) if f.is_dir() else f.unlink(missing_ok=True)
                gone += 1
        if not any(d.iterdir()):
            d.rmdir()
    if gone:
        log(f"retention: deleted {gone} items older than {KEEP_DAYS} days")


def sweeper() -> None:
    last_prune = 0.0
    while True:
        time.sleep(60)
        if time.time() - last_prune > 6 * 3600:
            last_prune = time.time()
            try:
                prune_old(last_prune)
            except OSError as e:
                log(f"retention: {e}")
        with lock:
            stale = [a.id for a in agents.values() if not a.busy() and time.time() - a.last_active > AGENT_TTL_S]
        for aid in stale:
            log(f"{aid}: closed after {AGENT_TTL_S // 3600} h idle")
            close_agent(aid, close_tabs=True, delete=True)


def agent_prompt() -> str:
    """The browser agent's instructions, then Erik's own working rules from his skills (front matter dropped)."""
    text = (HERE / "browser_prompt.md").read_text()
    for name in SKILLS:
        hits = sorted((Path.home() / ".claude").glob(f"skills/**/{name}/SKILL.md")) + sorted((Path.home() / ".claude").glob(f"plugins/**/{name}/SKILL.md"))
        if hits:
            body = hits[0].read_text()
            body = re.sub(r"\A---\n.*?\n---\n", "", body, flags=re.S)
            text += f"\n\nErik's working rules ({name}); they apply to every task:\n{body.strip()}\n"
    return text


def win_downloads() -> Path:
    """The Windows Downloads folder, as a WSL path (where Chrome saves files too)."""
    try:
        prof = subprocess.run(["cmd.exe", "/c", "echo %USERPROFILE%"], capture_output=True, text=True, timeout=10).stdout.strip()
        p = Path(subprocess.run(["wslpath", "-u", prof], capture_output=True, text=True, timeout=10).stdout.strip()) / "Downloads"
        if p.is_dir():
            return p
    except (OSError, subprocess.SubprocessError):
        pass
    return STATE


def gif_frame(a, res: dict) -> None:
    """One frame after each action while recording: the action's own picture, else a fresh screenshot."""
    if len(a.gif) >= GIF_MAX_FRAMES:
        return
    shot = res if res.get("image") else ext_call(a, "screenshot", {})
    if shot.get("image"):
        import base64
        f = a.cwd / "gif" / f"{len(a.gif):04d}.{'png' if shot.get('mime') == 'image/png' else 'jpg'}"
        f.write_bytes(base64.b64decode(shot["image"]))
        a.gif.append(f)


def gif_tool(a, args: dict) -> dict:
    """start / stop / export: a GIF of the session's actions, saved in Downloads (ffmpeg, one frame per action)."""
    action = args.get("action")
    if action == "start":
        d = a.cwd / "gif"
        d.mkdir(exist_ok=True)
        for f in d.glob("*"):
            f.unlink()
        a.gif = []
        gif_frame(a, {})
        return {"text": "recording: a frame is taken after each action"}
    if action == "stop":
        n = len(a.gif or [])
        a.gif, a.gif_done = None, a.gif or []
        return {"text": f"stopped, {n} frames; call gif export to save it"}
    if action == "export":
        frames = getattr(a, "gif_done", None) or a.gif or []
        if not frames:
            return {"error": "no frames; start a recording first"}
        name = re.sub(r"[^\w.-]", "_", args.get("filename") or f"browser-{a.id}-{time.strftime('%Y%m%d-%H%M%S')}") 
        out = win_downloads() / (name if name.endswith(".gif") else name + ".gif")
        lst = a.cwd / "gif" / "frames.txt"
        lst.write_text("".join(f"file '{f}'\nduration 0.8\n" for f in frames) + f"file '{frames[-1]}'\n")
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst),
                            "-vf", "scale='min(1000,iw)':-2:flags=lanczos,split[a][b];[a]palettegen[p];[b][p]paletteuse", str(out)],
                           capture_output=True, text=True, timeout=180)
        if r.returncode:
            return {"error": "ffmpeg failed: " + r.stderr[-300:]}
        return {"text": f"saved {out} ({len(frames)} frames)"}
    return {"error": "action is start, stop or export"}


# Scheduled tasks: a task that runs by itself at a time, once or every day, in a new browser agent (schedules.json)
def load_schedules() -> list:
    try:
        return json.loads((STATE / "schedules.json").read_text())
    except (OSError, ValueError):
        return []


def save_schedules(items: list) -> None:
    (STATE / "schedules.json").write_text(json.dumps(items, indent=1))


def schedule_due(s: dict, now: float) -> bool:
    lt = time.localtime(now)
    if s["repeat"] == "daily":
        hh, mm = map(int, s["time"].split(":"))
        today = time.strftime("%Y-%m-%d", lt)
        return (lt.tm_hour, lt.tm_min) >= (hh, mm) and s.get("last_day") != today
    return not s.get("done") and now >= s["at"]


def scheduler() -> None:
    while True:
        time.sleep(30)
        items, now, changed = load_schedules(), time.time(), False
        for s in items:
            if not s.get("enabled", True) or not schedule_due(s, now):
                continue
            s["last_day"], s["done"], changed = time.strftime("%Y-%m-%d", time.localtime(now)), True, True
            r = open_agent(s.get("from_pane") or "virtual", s.get("url", ""), s.get("profile", "Default"))
            log(f"schedule {s['id']}: {r.get('agent') or r.get('error')}")
            with lock:
                a = agents.get(r.get("agent"))
            if a:
                a.emit({"kind": "note", "text": f"scheduled task {s['id']} ({s['repeat']})"})
                a.inbox.put({"id": uuid.uuid4().hex, "text": s["text"], "from_pane": s.get("from_pane") or "virtual"})
        if changed:
            save_schedules(items)


def add_schedule(when: str, text: str, url: str = "", profile: str = "Default", from_pane: str = "") -> dict:
    """when: 'daily HH:MM', 'at HH:MM' (next time it comes) or 'in N min'."""
    m = re.fullmatch(r"\s*(daily|at|in)\s+(\d{1,2}:\d{2}|\d+\s*min)\s*", when or "")
    if not m or not text.strip():
        return {"error": "use: daily 09:00 <task>, at 14:30 <task> or in 30 min <task>"}
    kind, val = m.groups()
    s = {"id": uuid.uuid4().hex[:6], "text": text.strip(), "url": url, "profile": profile, "from_pane": from_pane, "enabled": True}
    if kind == "daily":
        s.update(repeat="daily", time=val)
    elif kind == "in":
        s.update(repeat="once", at=time.time() + 60 * int(val.split()[0].replace("min", "")))
    else:
        hh, mm = map(int, val.split(":"))
        lt = time.localtime()
        at = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, hh, mm, 0, 0, 0, -1))
        s.update(repeat="once", at=at if at > time.time() else at + 86400)
    items = load_schedules()
    items.append(s)
    save_schedules(items)
    return {"schedule": s}


def schedule_lines() -> str:
    out = []
    for s in load_schedules():
        when = f"daily {s['time']}" if s["repeat"] == "daily" else time.strftime("%a %H:%M", time.localtime(s["at"])) + (" (done)" if s.get("done") else "")
        out.append(f"{s['id']}  {when}  {s['text'][:80]}")
    return "\n".join(out) or "no scheduled tasks"


def ask_erik(a, question: str) -> dict:
    """Show an approval prompt in the agent's side panel and wait for Erik (B3: 10 min, no retry)."""
    if a.mode == "auto":
        a.emit({"kind": "note", "text": f"auto-approved: {question}"})
        dev_event("ask", 0.0, "pass", a.test, {"agent": a.id, "test": a.test, "auto": True, "waited_s": 0, "answer": "auto"})
        return {"text": "Erik said yes. Go ahead with this one action."}
    aid = uuid.uuid4().hex
    slot = {"event": threading.Event(), "answer": None}
    with lock:
        pending_asks[aid] = slot
    a.emit({"kind": "ask", "ask_id": aid, "question": question})
    a.set_status("ask")
    t_ask = time.time()
    ok = slot["event"].wait(TEST_ASK_TIMEOUT_S if a.test else ASK_TIMEOUT_S)
    dev_event("ask", time.time() - t_ask, "pass" if ok else "fail", a.test,
              {"agent": a.id, "test": a.test, "auto": False, "waited_s": round(time.time() - t_ask, 1),
               "answer": slot["answer"] if ok else "timeout"})
    with lock:
        pending_asks.pop(aid, None)
    a.emit({"kind": "ask_done", "ask_id": aid, "answer": slot["answer"] if ok else "timeout"})
    a.set_status("working")
    if not ok:
        return {"text": "Erik has not answered yet. Report that you are waiting for his OK and stop. Do not retry."}
    ans = slot["answer"]
    if ans == "yes":
        return {"text": "Erik said yes. Go ahead with this one action."}
    if ans == "yes_site":
        return {"text": "Erik said yes, and allowed this kind of action on this site for the rest of this task."}
    return {"text": f"Erik said no. His note: {slot.get('note') or '(none)'}. Do not do it."}


# ---------------------------------------------------------------- MCP socket

class McpHandler(socketserver.StreamRequestHandler):
    def handle(self):
        for line in self.rfile:
            req = json.loads(line)
            with lock:
                a = agents.get(req.get("agent"))
            if not a:
                res = {"error": "this browser agent was closed"}
            else:
                a.last_active = time.time()
                name, args = req["tool"], req.get("args", {})
                if name == "ask":
                    res = ask_erik(a, args.get("question", ""))
                elif name == "gif":
                    res = gif_tool(a, args)
                elif name == "terminal_agents":
                    res = {"text": "\n".join(f"{n}  {p}  {s}" for n, p, s in terminal_agents()) or "no terminal agents found"}
                elif name == "message_agent":
                    res = message_agent(a, args.get("to", ""), args.get("text", ""))
                else:
                    res = ext_call(a, name, args)
                    if a.gif is not None and not res.get("error"):
                        gif_frame(a, res)
                if not res.get("error"):
                    line_ = action_line(name, args)
                    if line_:
                        a.actions.append(line_)
                if res.get("image"):
                    a.emit({"kind": "image", "data": res["image"], "mime": res.get("mime", "image/jpeg")})
            self.wfile.write((json.dumps(res) + "\n").encode())
            self.wfile.flush()


class McpServer(socketserver.ThreadingUnixStreamServer):
    daemon_threads = True


# ---------------------------------------------------------------- HTTP + WebSocket

class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _deny(self, code=403):
        self.send_response(code)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _json(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _guard(self, ws_upgrade=False) -> bool:
        """S1: exact Host, our extension's Origin or none, token in the header (WebSocket: first frame)."""
        if self.headers.get("Host") not in ALLOWED_HOSTS:
            return False
        origin = self.headers.get("Origin")
        if origin is not None and origin != ALLOWED_ORIGIN:
            return False
        if ws_upgrade:
            return origin == ALLOWED_ORIGIN
        auth = self.headers.get("Authorization", "")
        return secrets.compare_digest(auth, f"Bearer {token()}")

    def do_GET(self):
        if self.headers.get("Upgrade", "").lower() == "websocket":
            if not self._guard(ws_upgrade=True):
                return self._deny()
            return self._websocket()
        if not self._guard():
            return self._deny()
        u = urlparse(self.path)
        q = parse_qs(u.query)
        if u.path == "/agents":
            with lock:
                return self._json(200, {"agents": [agent_info(a) for a in agents.values()],
                                        "chrome": [c.info for c in ext_conns]})
        if u.path == "/reply":
            mid = q.get("id", [""])[0]
            wait = min(float(q.get("wait", ["25"])[0]), 300)
            with lock:
                slot = replies.setdefault(mid, {"event": threading.Event(), "text": None})
            slot["event"].wait(wait)
            if slot["text"] is None:
                return self._json(202, {"id": mid, "pending": True})
            with lock:
                replies.pop(mid, None)
            return self._json(200, {"id": mid, "text": slot["text"]})
        m_ = re.fullmatch(r"/agents/(ap\d+)/last-reply", u.path)
        if m_:
            with lock:
                a = agents.get(m_.group(1))
            if not a or not a.last_reply:
                return self._json(404, {"error": f"no reply captured for {m_.group(1)}"})
            return self._json(200, a.last_reply)
        if u.path == "/health":
            return self._json(200, {"ok": True, "agents": len(agents), "chrome": len(ext_conns)})
        return self._deny(404)

    def _open(self, data) -> dict:
        """POST /open: one agent, or several side by side (tile)."""
        if data.get("tile") in (2, 3):  # several agents side by side, one window each
            area = json.loads(ext_call(None, "screen_area", {}).get("text") or "{}")
            n, out = data["tile"], []
            for i in range(n):
                w = area.get("width", 1920) // n
                out.append(open_agent(data.get("from_pane", "virtual"), data.get("url", ""), data.get("profile", "Default"),
                                      {"left": area.get("left", 0) + i * w, "top": area.get("top", 0),
                                       "width": w, "height": area.get("height", 1040)}, bool(data.get("test"))))
            return {"agents": out}
        bounds = data.get("bounds") if isinstance(data.get("bounds"), dict) else None
        return open_agent(data.get("from_pane", "virtual"), data.get("url", ""),
                           data.get("profile", "Default"), bounds, bool(data.get("test")))

    def do_POST(self):
        if not self._guard():
            return self._deny()
        n = int(self.headers.get("Content-Length") or 0)
        try:
            data = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return self._json(400, {"error": "bad json"})
        p = urlparse(self.path).path
        if p == "/open":
            t_open = time.time()
            r = self._open(data)
            res = r.get("agents") or [r]
            errs = [x.get("error") for x in res if x.get("error")]
            dev_event("open", time.time() - t_open, "error" if errs else "pass", bool(data.get("test")),
                      {"test": bool(data.get("test")), "ok": not errs, "error": errs[0] if errs else ""})
            return self._json(200, r)
        if p == "/send":
            with lock:
                a = agents.get(data.get("agent"))
            if not a:
                return self._json(404, {"error": f"unknown agent {data.get('agent')}"})
            msg = {"id": data.get("id") or uuid.uuid4().hex, "text": data.get("text", ""),
                   "from_pane": data.get("from_pane", "virtual")}
            a.inbox.put(msg)
            return self._json(200, {"id": msg["id"], "queued": True})
        if p == "/stop":
            with lock:
                a = agents.get(data.get("agent"))
            if a:
                a.interrupt()
            return self._json(200 if a else 404, {"stopped": bool(a)})
        if p == "/close":
            return self._json(200, close_agent(data.get("agent", ""), bool(data.get("close_tabs", True)),
                                               bool(data.get("delete", False))))
        return self._deny(404)

    def _websocket(self):
        key = self.headers.get("Sec-WebSocket-Key")
        if not key:
            return self._deny(400)
        self.wfile.write(ws.handshake_response(key))
        self.wfile.flush()
        self.close_connection = True
        try:
            op, data = ws.read_message(self.rfile)
            hello = json.loads(data)
            if hello.get("type") != "hello" or not secrets.compare_digest(str(hello.get("token", "")), token()):
                self.wfile.write(ws.encode(json.dumps({"type": "error", "error": "bad token"})))
                return
        except (ConnectionError, ValueError):
            return
        conn = Conn(self.wfile, hello.get("role"), {"profile": hello.get("profile", "Default"),
                                                    "version": hello.get("version")})
        conn.send({"type": "welcome"})
        if conn.role == "ext":
            with lock:
                ext_conns.append(conn)
                known = [{"id": x.id, "group": x.group} for x in agents.values() if x.group is not None]
            conn.send({"type": "agents", "agents": known})  # lets a reloaded extension re-map its tabs
            log(f"extension connected (profile {conn.info['profile']}, v{conn.info['version']})")
        elif conn.role == "panel":
            with lock:
                a = agents.get(hello.get("agent"))
            if a:
                with lock:
                    a.panels.append(conn)
                    hist = list(a.history)
                conn.send({"type": "history", "agent": agent_info(a), "events": hist})
            elif hello.get("start_tab"):
                # Erik opened the side panel on a tab without an agent: a browser agent starts on that tab at once
                r = start_agent_on_tab(int(hello["start_tab"]), hello.get("profile", "Default"))
                conn.send({"type": "agent_started", **r} if r.get("agent") else {"type": "error", "error": r.get("error", "could not start")})
            else:
                conn.send({"type": "error", "error": "no such agent"})
        try:
            while True:
                op, data = ws.read_message(self.rfile)
                if op == 8:
                    break
                if op == 9:
                    with conn.wlock:
                        self.wfile.write(ws.encode(data, opcode=10))
                    continue
                if op != 1:
                    continue
                self._on_message(conn, json.loads(data))
        except (ConnectionError, ValueError, OSError):
            pass
        finally:
            with lock:
                if conn in ext_conns:
                    ext_conns.remove(conn)
                    log("extension disconnected")
                for a in agents.values():
                    if conn in a.panels:
                        a.panels.remove(conn)

    def _on_message(self, conn, m):
        t = m.get("type")
        if t == "ping":
            conn.send({"type": "pong"})
        elif t == "tool_result" and conn.role == "ext":
            with lock:
                slot = pending_tools.get(m.get("id"))
            if slot:
                slot["result"] = m.get("result") or {}
                slot["event"].set()
        elif t == "group_moved" and conn.role == "ext":
            # the browser restarted: the agent's tab group has a new number (found by its title)
            with lock:
                a = agents.get(m.get("agent"))
            if a and isinstance(m.get("group"), int):
                a.group = m["group"]
                if isinstance(m.get("tab_id"), int):
                    a.tab_id = m["tab_id"]
                save_agents()
                log(f"{a.id}: tab group is now {a.group} (browser restarted)")
        elif t == "panel_closed" and conn.role == "ext":
            # Erik's rule: closing the side panel deletes the agent, its history and transcript.
            with lock:
                a = agents.get(m.get("agent"))
            if a:
                log(f"{a.id}: side panel closed by Erik, agent deleted")
                close_agent(a.id, close_tabs=False, delete=True)
                notify_pane(a, f"closed: Erik closed the side panel, so /{a.id} and its conversation were deleted.")
        elif t == "stop_from_page" and conn.role == "ext":
            with lock:
                a = agents.get(m.get("agent"))
            if a:
                a.interrupt()
        elif t == "user_message" and conn.role == "panel":
            with lock:
                a = agents.get(m.get("agent"))
            images = [im for im in (m.get("images") or [])[:5]
                      if im.get("mime") in ("image/png", "image/jpeg", "image/gif", "image/webp") and len(im.get("data", "")) < 7_000_000]
            if a and (m.get("text", "").strip() or images):
                a.inbox.put({"id": uuid.uuid4().hex, "text": m.get("text", ""), "images": images,
                             "from_pane": "Erik (side panel)"})
        elif t == "settings" and conn.role == "panel":
            with lock:
                a = agents.get(m.get("agent"))
            if a:
                a.apply_settings(m.get("model"), m.get("effort"), m.get("mode"))
        elif t == "new_task" and conn.role == "panel":
            with lock:
                a = agents.get(m.get("agent"))
            if a:
                a.new_task()
        elif t == "answer" and conn.role == "panel":
            with lock:
                slot = pending_asks.get(m.get("ask_id"))
            if slot and m.get("answer") in ("yes", "yes_site", "no"):
                slot["answer"], slot["note"] = m["answer"], m.get("note", "")
                slot["event"].set()
        elif t == "stop" and conn.role == "panel":
            with lock:
                a = agents.get(m.get("agent"))
            if a:
                a.interrupt()
        elif t in ("schedule", "schedules", "unschedule") and conn.role == "panel":
            # /schedule, /schedules and /unschedule typed in the side panel; the answer shows there as a note
            with lock:
                a = agents.get(m.get("agent"))
            if t == "schedule":
                r = add_schedule(m.get("when", ""), m.get("text", ""), m.get("url", ""), a.profile if a else "Default", a.from_pane if a else "")
                text = r.get("error") or f"scheduled {r['schedule']['id']}: {m.get('when')} · {r['schedule']['text'][:80]}"
            elif t == "unschedule":
                items = load_schedules()
                keep = [s for s in items if s["id"] != m.get("id")]
                save_schedules(keep)
                text = f"removed {m.get('id')}" if len(keep) < len(items) else f"no scheduled task {m.get('id')}"
            else:
                text = schedule_lines()
            conn.send({"type": "event", "event": {"kind": "note", "text": text, "t": time.time()}})


def agent_info(a) -> dict:
    return {"id": a.id, "from_pane": a.from_pane, "tab_id": a.tab_id, "group": a.group,
            "profile": a.profile, "busy": a.busy(), "running": bool(a.proc and a.proc.poll() is None),
            "model": a.model, "effort": a.effort, "mode": a.mode, "test": a.test, "last_active": a.last_active}


def main() -> None:
    STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    lockf = open(STATE / "hub.lock", "w")
    try:
        fcntl.flock(lockf, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("agent-panel hub already running", file=sys.stderr)
        sys.exit(1)
    sock = STATE / "hub.sock"
    sock.unlink(missing_ok=True)
    mcp = McpServer(str(sock), McpHandler)
    os.chmod(sock, 0o600)
    threading.Thread(target=mcp.serve_forever, daemon=True).start()
    load_agents()
    threading.Thread(target=sweeper, daemon=True).start()
    threading.Thread(target=scheduler, daemon=True).start()
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    srv.daemon_threads = True
    log(f"agent-panel hub on 127.0.0.1:{PORT}, extension {EXT_ID}, model {MODEL}/{EFFORT}")
    dev_event("start", proc_age(), "pass", False, {"agents": len(agents), "pid": os.getpid()})
    try:
        srv.serve_forever()
    finally:
        for a in list(agents.values()):
            a.stop_process()


if __name__ == "__main__":
    main()
