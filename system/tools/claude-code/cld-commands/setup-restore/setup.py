#!/usr/bin/env python3
"""setup-restore: save the agent setup (tmux sessions, the Claude or Codex chat in each, the
editor tab layout) and bring it back after the editor (Agent Editor or VS Code) closes, WSL
stops or the PC crashes.

  cld setup-restore    Claude sessions
  cdx setup-restore    Codex sessions
  all setup-restore    both
  ... setup-restore --dry-run    show what would be restored, change nothing
  setup-restore watch  the saver; tmux starts it (~/.tmux.conf), one per tmux server

The watcher checks every minute whether anything changed (one tmux call and a few file stats)
and only then reads the setup and writes a snapshot, if it holds at least one agent. The
editor's agent-tabs extension writes the window layout. Kept: the 20 newest snapshots and the
newest of each of the last 3 tmux servers.

After a crash the setup to bring back is the last one saved before the current tmux server
started, so chats opened before the restore never replace it. Once a restore ran on this
server, the newest snapshot is used.
"""
import fcntl, glob, json, os, re, subprocess, sys, time

HOME = os.path.expanduser("~")
SESSIONS = os.path.join(HOME, ".claude", "sessions")   # Claude's live registry: <pid>.json
PROJECTS = os.path.join(HOME, ".claude", "projects")   # transcripts: <project>/<id>.jsonl
STORE = os.path.join(HOME, ".config", "setup-restore")
RESTORED = os.path.join(STORE, "restored")             # the tmux server a restore last ran on
KEEP, KEEP_SERVERS, WATCH_S = 20, 3, 60
KINDS = {"cld": {"claude"}, "cdx": {"codex"}, "all": {"claude", "codex"}}


_win = []


def win_home():
    """The Windows user folder as a WSL path, where the agent-tabs extension reads requests."""
    if not _win:
        _win.append(_win_home())
    return _win[0]


def _win_home():
    try:
        win = subprocess.run(["cmd.exe", "/c", "echo %USERPROFILE%"], capture_output=True, text=True,
                             timeout=5, cwd="/mnt/c").stdout.strip()
        return subprocess.run(["wslpath", win], capture_output=True, text=True).stdout.strip()
    except Exception:
        return "/mnt/c/Users/" + os.environ.get("USER", "")


def editor_name():
    """The editor's name from pc-link's per-PC profile (~/.config/pc-link/editor.env), VS Code without it."""
    try:
        with open(os.path.join(HOME, ".config", "pc-link", "editor.env")) as f:
            for line in f:
                key, sep, value = line.partition("=")
                if sep and key.strip() == "EDITOR_NAME":
                    return value.strip().strip('"\'') or "VS Code"
    except OSError:
        pass
    return "VS Code"


# The agent-tabs queue: AGENT_TABS_DIR as in agent-spawn, else %USERPROFILE%\.claude\agent-tabs.
TABS = os.environ.get("AGENT_TABS_DIR") or os.path.join(win_home(), ".claude", "agent-tabs")
STATE = os.path.join(TABS, "state")   # tabs-<pid>.json, layout-<pid>.json per editor window
# agent-tabs work groups: {current, groups: {name: {layout, columns}}, hiddenSessions}. Only read.
WORKGROUPS = os.environ.get("AGENT_WORKGROUPS_FILE") or os.path.join(win_home(), ".claude", "agent-workgroups.json")


def tmux(*args):
    r = subprocess.run(["tmux", *args], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else ""


def read(path, default=None):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def queue(req):
    """A request for the agent-tabs extension."""
    with open(os.path.join(TABS, f"req-{time.time_ns()}.json"), "w") as f:
        json.dump(req, f)


def server():
    """The running tmux server as "pid start-time", or "" when none runs."""
    return tmux("display", "-p", "#{pid} #{start_time}").strip()


def running(d):
    """A registry entry whose process still runs: same pid and start time (pids are reused)."""
    try:
        with open(f"/proc/{d['pid']}/stat") as f:
            return not d.get("procStart") or f.read().rsplit(")", 1)[1].split()[19] == str(d["procStart"])
    except (KeyError, OSError):
        return False


def children():
    """Every process's children, from /proc."""
    kids = {}
    for st in glob.glob("/proc/[0-9]*/stat"):
        try:
            with open(st) as f:
                kids.setdefault(int(f.read().rsplit(")", 1)[1].split()[1]), []).append(int(st.split("/")[2]))
        except (OSError, ValueError):
            pass
    return kids


def rollouts_open(pids):
    """The Codex rollout files these processes hold open."""
    files = set()
    for pid in pids:
        try:
            files |= {t for t in (os.readlink(f"/proc/{pid}/fd/{fd}") for fd in os.listdir(f"/proc/{pid}/fd"))
                      if "/.codex/sessions/" in t and t.endswith(".jsonl")}
        except OSError:
            pass
    return files


def meta_of(path):
    """(thread id, cwd) from a rollout's first line (session_meta)."""
    try:
        with open(path) as f:
            meta = json.loads(f.readline()).get("payload") or {}
        return meta.get("id") or meta.get("session_id"), meta.get("cwd")
    except (OSError, ValueError):
        return None, None


def codex_tui(pane_pid, kids):
    """(pid, args, cwd, rollout files held) of the codex TUI under a pane, or None."""
    todo, tree = [int(pane_pid)], []
    while todo:
        pid = todo.pop()
        tree.append(pid)
        todo += kids.get(pid, [])
    for pid in tree:
        try:
            if open(f"/proc/{pid}/comm").read().strip() == "codex":
                return pid, open(f"/proc/{pid}/cmdline").read().replace("\0", " "), os.readlink(f"/proc/{pid}/cwd"), rollouts_open(tree)
        except OSError:
            pass
    return None


UUID = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"


def pick_codex(tui, chat, served, tui_cwds, claimed):
    """The thread of a codex TUI: a rollout it holds open; else its window's @chat (set by
    pinned-buddy-pin); else a thread id in its arguments (codex resume <id>); else, since newer
    Codex keeps rollouts open in its shared app-server, the one served thread started in this
    TUI's folder, when no other TUI sits there and no other pane claims it."""
    _, args, cwd, held = tui
    if held:
        return meta_of(max(held, key=os.path.getmtime))[0]
    if chat:
        return chat
    named = re.search(UUID, args)
    if named:
        return named.group(0)
    here = [t for t, c in served.items() if c == cwd and t not in claimed]
    return here[0] if len(here) == 1 and tui_cwds.count(cwd) == 1 else None


def codex_sessions(panes, kids):
    """{pane: (thread id, cwd)} for the panes running a codex TUI. panes: [(pane, pid, @chat)]."""
    tuis = {pane: (codex_tui(pid, kids), chat) for pane, pid, chat in panes}
    tuis = {p: t for p, t in tuis.items() if t[0]}
    servers = [int(p) for p in os.listdir("/proc") if p.isdigit() and p not in {str(t[0][0]) for t in tuis.values()}
               and "app-server" in (open(f"/proc/{p}/cmdline", errors="ignore").read() if os.path.exists(f"/proc/{p}/cmdline") else "")]
    served = {t: c for t, c in map(meta_of, rollouts_open(servers)) if t}
    claimed = {chat for _, chat in tuis.values() if chat}
    out = {}
    for pane, (tui, chat) in tuis.items():
        thread = pick_codex(tui, chat, served, [t[2] for t, _ in tuis.values()], claimed - {chat})
        if thread:
            path = next(iter(glob.glob(os.path.join(HOME, ".codex", "sessions", "*", "*", "*", f"rollout-*-{thread}.jsonl"))), None)
            out[pane] = (thread, (meta_of(path)[1] if path else None) or tui[2])
    return out


def has_tabs(groups, names):
    return any(t in names for g in groups or [] for t in g.get("tabs", []))


def current():
    """The setup as it is right now: one agent per tmux session, and the newest layout of an
    editor window that shows one of them (a just-reopened window with no agent tab never counts)."""
    reg = [d for d in map(read, glob.glob(os.path.join(SESSIONS, "*.json"))) if d and running(d)]
    live = {d["tmux"].split(".")[-1]: d for d in reg if d.get("tmux")}
    jobs = {d.get("jobId"): d for d in reg if d.get("kind") == "bg" and d.get("jobId")}
    sessions, seen = [], set()
    rows = [line.split("\t") for line in tmux("list-panes", "-a", "-F",
            "#{session_name}\t#{pane_id}\t#{pane_pid}\t#{pane_current_path}\t#{@pinned-buddy-for}\t#{@chat}").splitlines()]
    rows = [r for r in rows if len(r) == 6 and not r[4]]  # not pinned-buddy's strip panes
    others = [(pane, pid, chat) for _, pane, pid, _, _, chat in rows if pane not in live]
    codex = codex_sessions(others, children()) if others else {}
    for name, pane, pid, cwd, _, _ in rows:
        if name in seen:
            continue
        d = live.get(pane)
        if d:
            d = jobs.get(d.get("parkedJobId"), d)      # a chat parked in the background
            entry = {"kind": "claude", "id": d.get("sessionId"), "cwd": d.get("cwd") or cwd}
        else:
            entry = pane in codex and {"kind": "codex", "id": codex[pane][0], "cwd": codex[pane][1] or cwd}
        if entry and entry["id"]:                      # plain shells and services are not restored
            seen.add(name)
            sessions.append({"name": name, **entry})
    names = set(tmux("list-sessions", "-F", "#{session_name}").split())
    layouts = [d for d in map(read, glob.glob(os.path.join(STATE, "layout-*.json"))) if d and has_tabs(d.get("groups"), names)]
    layout = max(layouts, key=lambda d: d.get("ts", 0), default={})
    # The work group the window shows: the layout above is that group's.
    return {"layout": layout.get("layout"), "groups": layout.get("groups", []), "sessions": sessions,
            "workgroup": read(WORKGROUPS, {}).get("current")}


def snapshots():
    return sorted(glob.glob(os.path.join(STORE, "snapshot-*.json")))


def load(with_tabs=False, before=None):
    """The newest snapshot; with_tabs: whose layout holds a tab of its own sessions;
    before: saved by another tmux server than this one."""
    for f in reversed(snapshots()):
        snap = read(f)
        if snap and snap.get("server") != before and (
                not with_tabs or has_tabs(snap.get("groups"), {s["name"] for s in snap["sessions"]})):
            return snap
    return None


def restore_point():
    """Before the first restore on this tmux server: the last setup of an earlier server
    (the one before the crash). After it: the newest."""
    now = server()
    done = os.path.exists(RESTORED) and open(RESTORED).read() == now
    return (not done and now and load(True, before=now)) or load(True)


def live_sessions():
    r = subprocess.run(["tmux", "list-sessions", "-F", "#S"], capture_output=True, text=True)
    return set(r.stdout.split("\n")) - {""} if r.returncode == 0 else set()


def prune(live=None):
    """Layout files of editor windows closed over a day ago (no tabs-<pid>.json; the newest
    stays, a restore needs it after the editor closes), and old snapshots. A window closed within a
    day keeps its file: agent-tabs opens its tabs again from it when that window comes back. So does
    an older one while any of its sessions still runs (2026-11-19: a window whose heartbeat stopped
    lost its record, and agent-reaper closed its six agents)."""
    live = live_sessions() if live is None else live
    for f in glob.glob(os.path.join(STATE, "tabs-*.json")):    # a window that died; its record ages from it
        if time.time() - os.path.getmtime(f) > 86400:
            os.remove(f)
    for f in sorted(glob.glob(os.path.join(STATE, "layout-*.json")), key=os.path.getmtime)[:-1]:
        if not os.path.exists(os.path.join(STATE, "tabs-" + os.path.basename(f)[7:])) \
                and time.time() - os.path.getmtime(f) > 86400 \
                and not has_tabs((read(f) or {}).get("groups"), live):
            os.remove(f)
    files = snapshots()
    keep, servers = set(files[-KEEP:]), []
    for f in reversed(files):
        sid = (read(f) or {}).get("server")
        if len(servers) < KEEP_SERVERS and sid not in servers:
            servers.append(sid)
            keep.add(f)
    for f in set(files) - keep:
        os.remove(f)


def save():
    """Write a snapshot when the setup changed and holds an agent."""
    snap = current()
    if not snap["sessions"]:
        return
    last = load()
    snap = keep_layout(snap, last)
    if last and {k: last.get(k) for k in snap} == snap:
        return
    path = os.path.join(STORE, f"snapshot-{time.strftime('%Y%m%d-%H%M%S')}.json")
    with open(path + ".tmp", "w") as f:
        json.dump({"saved_at": time.time(), "server": server(), **snap}, f, indent=1)
    os.replace(path + ".tmp", path)
    prune()


def keep_layout(snap, last):
    """No window shows an agent (the editor closed, or an empty work group showing): the last
    layout stays, with the work group it belongs to."""
    if not snap["groups"] and last:
        return {**snap, "layout": last.get("layout"), "groups": last.get("groups", []), "workgroup": last.get("workgroup")}
    return snap


def fingerprint():
    """What changes when the setup does: the panes and what runs in them, the Claude registry
    files and the editor layout files. None when the tmux server is gone."""
    r = subprocess.run(["tmux", "list-panes", "-a", "-F", "#{session_name} #{pane_id} #{pane_current_command}"],
                       capture_output=True, text=True)
    if r.returncode:
        return None
    stamps = []
    for folder, prefix in ((SESSIONS, ""), (STATE, "layout-"), (os.path.dirname(WORKGROUPS), os.path.basename(WORKGROUPS))):
        try:
            stamps += sorted((e.name, e.stat().st_mtime_ns) for e in os.scandir(folder) if e.name.startswith(prefix))
        except OSError:
            pass
    return r.stdout, stamps


def watch():
    """Save on change, checked every WATCH_S seconds, until the tmux server stops. A lock keeps
    it to one watcher; a second one exits at once."""
    os.makedirs(STORE, exist_ok=True)
    lock = open(os.path.join(STORE, "watch.lock"), "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return 0
    last = None
    while (now := fingerprint()) is not None:
        if now != last:
            last = now
            try:
                save()
            except Exception as e:                     # a bad file must not stop the saving
                print("setup-restore watch:", e, file=sys.stderr)
        time.sleep(WATCH_S)
    return 0


def command(s):
    if s["kind"] == "codex":
        return f"bash -lc 'codex resume {s['id']}; exec bash'"
    if not glob.glob(os.path.join(PROJECTS, "*", f"{s['id']}.jsonl")):
        return "bash -lc 'claude; exec bash'"          # never got a message: nothing to resume
    return f"bash -lc 'claude --resume {s['id']}; exec bash'"


def tab_plan(snap, wg, names, attached, own, touched):
    """The restore-layout request and the tabs to expect. Tabs open only for the work group the
    window shows now: the snapshot's layout when it was saved in that group, else that group's
    saved columns. A session of a hidden group never gets a tab (switching groups brings it
    back), and with no tab to open, the tab this command runs in stays open."""
    hidden, now = set(wg.get("hiddenSessions") or []), wg.get("current")
    keep = lambda t: t in names and t not in hidden
    if not now or snap.get("workgroup") in (None, now):
        layout = snap.get("layout")
        groups = [{**g, "tabs": [t for t in g.get("tabs", []) if keep(t)]} for g in snap.get("groups", [])]
    else:
        saved = (wg.get("groups") or {}).get(now) or {}
        layout = saved.get("layout")
        groups = [{"viewColumn": c.get("viewColumn"), "active": c.get("active"),
                   "tabs": [t["name"] for t in c.get("tabs", []) if t.get("kind") == "tmux" and keep(t.get("name"))]}
                  for c in saved.get("columns", [])]
    expect = [t for g in groups for t in g["tabs"]]
    # Tabs the editor revived after a restart keep their names but their tmux attach failed:
    # each one without an attached client is replaced.
    req = {"action": "restore-layout", "layout": layout, "groups": groups,
           "replace": [t for t in expect if t not in attached], "closeCaller": bool(expect) and (not own or own not in touched)}
    return req, expect


def restore(scope, dry=False):
    snap = restore_point()
    if not snap:
        print("setup-restore: no saved setup yet in", STORE)
        return 1
    print(f"setup-restore {scope}: snapshot from {time.strftime('%a %b %-d %-I:%M %p', time.localtime(snap['saved_at']))}")
    running_now = set(tmux("list-sessions", "-F", "#{session_name}").split())
    own = os.environ.get("TMUX") and tmux("display", "-p", "#{session_name}").strip()
    # The chat each running session holds now (Claude or Codex): a session counts as restored
    # only when it holds that very chat, not just the name.
    live = {x["id"]: x["name"] for x in current()["sessions"]}
    wanted = [s for s in snap["sessions"] if s["kind"] in KINDS[scope]]
    touched = {s["name"] for s in wanted}              # sessions this restore starts, renames or finds
    for s in wanted:
        n, other = s["name"], live.get(s["id"])
        if other == n:
            print(f"  {s['kind']:6} {n} (already running)")
            continue
        if n in running_now and not dry:               # the name holds something else (the shell this
            aside = f"{n}-shell"                       # command runs in): move it aside
            tmux("rename-session", "-t", f"={n}", aside)
            queue({"action": "rename", "from": n, "to": aside})
            own = aside if own == n else own
            running_now.add(aside)
        if other:
            touched.add(other)
            print(f"  {s['kind']:6} {n} (already open in session {other}, {'would rename' if dry else 'renamed'})")
            if not dry:
                tmux("rename-session", "-t", f"={other}", n)
                queue({"action": "rename", "from": other, "to": n})
        else:
            fresh = "--resume" not in command(s) and s["kind"] == "claude"
            print(f"  {s['kind']:6} {n}" + (" (would start)" if dry else "") + (" (new chat: it never got a message)" if fresh else ""))
            if not dry:
                tmux("new-session", "-d", "-s", n, "-c", s["cwd"] if os.path.isdir(s.get("cwd") or "") else HOME, command(s))
        if not dry:
            tmux("set", "-p", "-t", f"={n}:", "@name", n)
            tmux("select-pane", "-t", f"={n}:", "-T", n)
    attached = lambda: set(tmux("list-clients", "-F", "#{session_name}").split())
    # Every session above runs again, hidden work groups' too; tabs open for the shown group.
    wg = read(WORKGROUPS, {})
    req, expect = tab_plan(snap, wg, {s["name"] for s in wanted}, attached(), own, touched)
    if dry:
        print(f"  tabs for work group {wg.get('current') or '(none)'}: {', '.join(expect) or 'none'}"
              + (f"; hidden, no tab: {', '.join(wg['hiddenSessions'])}" if wg.get("hiddenSessions") else ""))
        return 0
    with open(RESTORED, "w") as f:
        f.write(server())
    queue(req)
    labels = set()
    for _ in range(40 if expect else 0):
        time.sleep(1)
        labels = {t["label"] for f in glob.glob(os.path.join(STATE, "tabs-*.json")) for t in (read(f) or {}).get("tabs", [])}
        if all(t in labels and t in attached() for t in expect):
            break
    ok = True
    for t in expect:
        here = t in labels and t in attached()
        ok &= here
        why = f"no tab; is {editor_name()} open with the agent-tabs extension?" if t not in labels else "tab not attached to the session"
        print(f"  tab {t}: {'PASS' if here else 'FAIL (' + why + ')'}")
    if ok and expect and own and own not in touched:              # the extension closed the command's tab: end its session too
        subprocess.Popen(["bash", "-c", f"sleep 3; tmux kill-session -t '={own}'"], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0 if ok else 1


def main():
    args, scope = sys.argv[1:], os.path.basename(sys.argv[0])
    if args == ["watch"]:
        return watch()
    if scope not in KINDS or not args or args[0] != "setup-restore":
        print(__doc__.strip())
        return 1
    return restore(scope, dry="--dry-run" in args)


if __name__ == "__main__":
    sys.exit(main())
