#!/usr/bin/env python3
"""Tests for sim.py and hook.sh. Uses only temp folders it creates."""
import json
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.realpath(__file__))
SIM = os.path.join(HERE, "sim.py")
HOOK = os.path.join(HERE, "hook.sh")
H = os.path.expanduser("~")
fails = []


def env(tmp, **extra):
    e = dict(os.environ, HARNESS_MEMORY_DIR=os.path.join(tmp, "records"),
             XDG_STATE_HOME=os.path.join(tmp, "state"), SIM_AGENT="Tester", SIM_MODEL="test-model")
    e.pop("HARNESS_MEMORY_ROOTS", None)
    e.update(extra)
    return e


def sim(tmp, *args, ok=True):
    r = subprocess.run([sys.executable, "-I", SIM, *args], capture_output=True, text=True, env=env(tmp))
    if ok and r.returncode:
        raise AssertionError(f"sim {args} failed: {r.stderr}")
    return r


def hook(tmp, payload, raw=None, **extra):
    data = raw if raw is not None else json.dumps(payload)
    return subprocess.run(["/bin/sh", HOOK], input=data, capture_output=True, text=True, env=env(tmp, **extra))


def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name + (f"  ({detail})" if detail and not cond else ""))
    if not cond:
        fails.append(name)


def attempts(tmp, pid):
    d = os.path.join(tmp, "records")
    return [json.load(open(os.path.join(d, n))) for n in sorted(os.listdir(d)) if n.startswith(pid + "~")]


def edit(path, sid="s1"):
    return {"session_id": sid, "tool_name": "Edit", "tool_input": {"file_path": path, "old_string": "a", "new_string": "b"}}


def bash(cmd, sid="s1", cwd="/tmp"):
    return {"session_id": sid, "cwd": cwd, "tool_name": "Bash", "tool_input": {"command": cmd}}


def t_records():
    with tempfile.TemporaryDirectory() as tmp:
        pid = sim(tmp, "open", "agents report done without running code", "--domain", "coding").stdout.strip()
        check("open prints an id", pid.startswith("P-"), pid)
        again = sim(tmp, "open", "Agents report done without running code.").stdout.strip()
        check("same root cause merges", again == pid, again)
        r = sim(tmp, "attempt", pid, "--what", "gate", "--why", "x", ok=False)
        check("attempt without prediction refused", r.returncode != 0)
        sim(tmp, "attempt", pid, "--what", "add proof gate", "--why", "false done claims",
            "--files", os.path.join(H, "agent-editor/tools/skills/x/gate.py"), "--predict", "no done without a test run")
        a = attempts(tmp, pid)[0]
        check("attempt has all fields", all(k in a for k in ("what", "why", "files", "predicted", "observed", "model", "domain", "by")))
        check("paths stored with ~", a["files"] == ["~/agent-editor/tools/skills/x/gate.py"], a["files"])
        check("model and author from env", a["model"] == "test-model" and a["by"] == "Tester")
        check("due lists the waiting attempt", pid in sim(tmp, "due").stdout)
        sim(tmp, "observe", pid, "--fixed", "no false done in 20 turns", "--missed", "progress updates blocked")
        check("observe fills the result", attempts(tmp, pid)[0]["observed"]["missed"] == ["progress updates blocked"])
        check("due empty after observe", "no attempt" in sim(tmp, "due").stdout)
        out = sim(tmp, "show", pid).stdout
        check("show prints predicted and observed", "predicted:" in out and "observed" in out)
        sim(tmp, "close", pid, "--note", "done")
        check("close sets status", "[closed]" in sim(tmp, "list").stdout)


def t_list_budget():
    with tempfile.TemporaryDirectory() as tmp:
        for i in range(120):
            pid = sim(tmp, "open", f"problem number {i} " + "x" * 40).stdout.strip()
            sim(tmp, "attempt", pid, "--what", "w" * 200, "--why", "y" * 100, "--files", f"/tmp/f{i}",
                "--predict", "p" * 100)
        out = sim(tmp, "list").stdout
        check("list stays under 4,000 tokens", len(out) / 4 <= 4300, f"{len(out) / 4:.0f}")
        check("list says what was left out", "sim show" in out or "more problems" in out)
        m = sim(tmp, "list", "--match", "/tmp/f7").stdout.splitlines()[1]
        check("--match puts the matching record first", "problem number 7 " in m and "*matches*" in m, m)


def t_hook():
    with tempfile.TemporaryDirectory() as tmp:
        sim(tmp, "open", "seed problem")
        quiet = [edit("/tmp/foo.py"), bash("ls ~/agent-editor/tools/skills"), bash("cat ~/.claude/settings.json"),
                 bash("grep -r x ~/agent-editor/tools/skills"), edit(os.path.join(H, "projects/app/main.py")),
                 bash("python3 ~/agent-editor/tools/skills/task-benchmark/scripts/bench.py score ."),
                 {"session_id": "s1", "tool_name": "Read", "tool_input": {"file_path": H + "/agent-editor/tools/skills/a/SKILL.md"}}]
        quiet += [bash(f"echo {i} && ls /tmp") for i in range(13)]
        loud_calls = [r for r in (hook(tmp, q) for q in quiet) if r.stdout.strip() or r.returncode]
        check("silent on 20 non-harness calls", not loud_calls, loud_calls[:1])
        r = hook(tmp, edit(H + "/agent-editor/tools/skills/project-run/SKILL.md"))
        out = json.loads(r.stdout)["hookSpecificOutput"] if r.stdout.strip() else {}
        check("reminder on a skill edit", "[harness-memory]" in out.get("additionalContext", ""))
        check("reminder carries the memory", "seed problem" in out.get("additionalContext", ""))
        check("no block decision", "decision" not in r.stdout and "permissionDecision" not in r.stdout)
        check("once per session", not hook(tmp, edit(H + "/agent-editor/tools/skills/x/SKILL.md")).stdout.strip())
        cases = {
            "bash sed -i": bash("sed -i 's/a/b/' ~/agent-editor/tools/skills/x/SKILL.md", "s2"),
            "bash redirect $HOME": bash('echo hi > "$HOME/.claude/hooks/new.sh"', "s3"),
            "codex apply_patch": {"session_id": "s4", "tool_name": "apply_patch", "tool_input": {
                "command": f"*** Begin Patch\n*** Update File: {H}/.codex/hooks.json\n@@\n-a\n+b\n*** End Patch"}},
            "write global rules": {"session_id": "s5", "tool_name": "Write",
                                   "tool_input": {"file_path": H + "/.claude/global-rules.md", "content": "x"}},
        }
        for name, payload in cases.items():
            check(f"reminder on {name}", "[harness-memory]" in hook(tmp, payload).stdout)
        check("sim's own writes are quiet", not hook(tmp, bash("python3 ~/agent-editor/tools/skills/harness-memory/scripts/sim.py open 'x' > /dev/null", "s6")).stdout.strip())
        for name, raw in (("broken json", "{not json"), ("empty input", "")):
            r = hook(tmp, None, raw=raw + " agent-editor/tools/skills")
            check(f"fails open on {name}", r.returncode == 0 and not r.stdout.strip())
        r = hook(tmp, edit(H + "/agent-editor/tools/skills/y/SKILL.md", "s7"), PATH="/nonexistent")
        check("fails open without python", r.returncode == 0)
        r = hook(tmp, edit("/srv/rules/a.md", "s8"), HARNESS_MEMORY_ROOTS="/srv/rules")
        check("custom roots work", "[harness-memory]" in r.stdout)


def t_review():
    """Regression tests for the 2026-11-26 independent review (F2-F10)."""
    with tempfile.TemporaryDirectory() as tmp:
        sim(tmp, "open", "seed")
        rec = os.path.join(tmp, "records")
        open(os.path.join(rec, "P-bad-0001.json"), "w").write('{"id": "P-bad-0001"}')
        open(os.path.join(rec, "P-bad-0002.json"), "w").write("<<<<<<< HEAD\n{")
        check("F2 list survives malformed records", "seed" in sim(tmp, "list").stdout)
        r = hook(tmp, edit(H + "/agent-editor/tools/skills/a/SKILL.md", "r2"))
        check("F2 hook survives malformed records", "[harness-memory]" in r.stdout)
        sk = H + "/agent-editor/tools/skills"
        loud = {
            "F3 relative sed -i in a root": bash("sed -i s/a/b/ agent-audit/SKILL.md", "r3", cwd=sk),
            "F3 relative after cd": bash("cd ~/agent-editor/tools/skills && echo x >> a/SKILL.md", "r3b"),
            "F3 relative apply_patch": {"session_id": "r3c", "cwd": sk, "tool_name": "apply_patch",
                                        "tool_input": {"command": "*** Begin Patch\n*** Update File: agent-audit/SKILL.md\n*** End Patch"}},
            "F4 sim's own code": bash("sed -i s/a/b/ ~/agent-editor/tools/skills/harness-memory/scripts/sim.py", "r4"),
            "F4 command naming sim.py": bash("python3 ~/agent-editor/tools/skills/harness-memory/scripts/sim.py due; echo x >> ~/.claude/hooks/x.sh", "r4b"),
            "F5 mkdir": bash("mkdir -p ~/agent-editor/tools/skills/new", "r5a"),
            "F5 touch": bash("touch ~/.claude/hooks/a.sh", "r5b"),
            "F5 rsync": bash("rsync -a /tmp/x/ ~/agent-editor/tools/skills/x/", "r5c"),
            "F5 git reset": bash("git reset --hard", "r5d", cwd=sk),
            "F5 sed -E -i": bash("sed -E -i 's/a/b/' ~/agent-editor/tools/skills/a/SKILL.md", "r5e"),
            "F5 sed -ri": bash("sed -ri 's/a/b/' ~/agent-editor/tools/skills/a/SKILL.md", "r5f"),
            "F5 quoted $HOME redirect": bash('echo x > "$HOME"/agent-editor/tools/skills/a.md', "r5g"),
            "F7 patch Move to": {"session_id": "r7", "cwd": "/tmp", "tool_name": "apply_patch",
                                 "tool_input": {"command": "*** Begin Patch\n*** Update File: /tmp/x.md\n*** Move to: " + sk + "/x.md\n*** End Patch"}},
            "F11 CLAUDE.md": {"session_id": "r11", "tool_name": "Write", "tool_input": {"file_path": H + "/.claude/CLAUDE.md"}},
            "python -c write": bash("python3 -c \"open('" + sk + "/a.md','w').write('x')\"", "r12"),
            "heredoc into skill": bash("cat > ~/agent-editor/tools/skills/a/SKILL.md <<'EOF'\nx\nEOF", "r13"),
        }
        for name, payload in loud.items():
            check(f"reminds: {name}", "[harness-memory]" in hook(tmp, payload).stdout)
        quiet = {
            "F6 ls with stderr": bash("ls ~/agent-editor/tools/skills 2>/dev/null", "q1"),
            "F6 diff 2>&1": bash("diff ~/.claude/settings.json /tmp/x 2>&1", "q2"),
            "F6 cp out of a root": bash("cp ~/agent-editor/tools/skills/a /tmp/x", "q3"),
            "read in a root cwd": bash("cat SKILL.md | head", "q4", cwd=sk),
            "sim writes its records": bash("python3 ~/agent-editor/tools/skills/harness-memory/scripts/sim.py open 'x'", "q5"),
            "git status in a root": bash("git status --short", "q6", cwd=sk),
        }
        for name, payload in quiet.items():
            check(f"quiet: {name}", not hook(tmp, payload).stdout.strip())
        import concurrent.futures as cf
        twice = 0
        for trial in range(5):
            p = edit(H + "/agent-editor/tools/skills/a/SKILL.md", f"par{trial}")
            with cf.ThreadPoolExecutor(4) as ex:
                outs = list(ex.map(lambda _: hook(tmp, p).stdout, range(4)))
            twice += sum("[harness-memory]" in o for o in outs) > 1
        check("F8 parallel calls remind once", twice == 0, twice)
        for i in range(60):
            pid = sim(tmp, "open", f"budget problem {i} " + "z" * 60).stdout.strip()
            sim(tmp, "attempt", pid, "--what", "w" * 300, "--why", "y", "--predict", "p" * 100)
        out = json.loads(hook(tmp, edit(H + "/agent-editor/tools/skills/a/SKILL.md", "r9")).stdout)["hookSpecificOutput"]["additionalContext"]
        check("F9 hook reminder within 1,500 tokens", len(out) / 4 <= 1550, f"{len(out) / 4:.0f}")
        nos = {"tool_name": "Edit", "tool_input": {"file_path": H + "/agent-editor/tools/skills/a/SKILL.md"}}
        check("F10 no session id still reminds", "[harness-memory]" in hook(tmp, nos).stdout)


def t_legacy_layout():
    """Records written before attempts had their own files must survive observe, close and new attempts."""
    with tempfile.TemporaryDirectory() as tmp:
        rec = os.path.join(tmp, "records")
        os.makedirs(rec)
        old = {"id": "P-old-0001", "name": "old", "opened": "2026-11-01", "status": "open", "attempts": [
            {"n": 1, "at": "2026-11-01", "what": "first", "why": "w", "files": [], "predicted": ["a"], "observed": None},
            {"n": 2, "at": "2026-11-02", "what": "second", "why": "w", "files": [], "predicted": ["b"], "observed": None}]}
        json.dump(old, open(os.path.join(rec, "P-old-0001.json"), "w"))
        sim(tmp, "attempt", "P-old-0001", "--what", "third", "--why", "w", "--predict", "c")
        sim(tmp, "observe", "P-old-0001", "--attempt", "1", "--fixed", "x")
        sim(tmp, "close", "P-old-0001")
        out = sim(tmp, "show", "P-old-0001").stdout
        order = [out.find(w) for w in ("what: first", "what: second", "what: third")]
        check("legacy attempts survive observe and close", -1 not in order, out)
        check("legacy attempts keep their order", order == sorted(order), order)
        check("legacy observe lands on attempt 1", "fixed: x" in out.split("what: second")[0])


def t_two_machines():
    """Two clones each add a problem and an attempt; a git merge must not conflict."""
    with tempfile.TemporaryDirectory() as tmp:
        g = lambda d, *a: subprocess.run(["git", "-C", d, *a], capture_output=True, text=True,
                                         env=dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
                                                  GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t"))
        a, b = os.path.join(tmp, "a"), os.path.join(tmp, "b")
        os.makedirs(os.path.join(a, "records"))
        g(a, "init", "-q"); g(a, "commit", "-q", "--allow-empty", "-m", "init")
        subprocess.run(["git", "clone", "-q", a, b], check=True)
        for d in (a, b):
            e = env(tmp, HARNESS_MEMORY_DIR=os.path.join(d, "records"))
            run = lambda *x: subprocess.run([sys.executable, "-I", SIM, *x], capture_output=True, text=True, env=e)
            pid = run("open", f"problem from {os.path.basename(d)}").stdout.strip()
            run("attempt", pid, "--what", "w", "--why", "y", "--predict", "p")
            g(d, "add", "-A"); g(d, "commit", "-q", "-m", "x")
        r = g(b, "pull", "-q", "--no-rebase", "--no-edit")
        n = len(os.listdir(os.path.join(b, "records")))
        check("two machines merge without conflict", r.returncode == 0 and n == 4, r.stderr or n)
        g(a, "pull", "-q", "--no-rebase", "--no-edit", b)
        shared = sorted(x for x in os.listdir(os.path.join(a, "records")) if "~" not in x)[0][:-5]
        for d in (a, b):
            e = env(tmp, HARNESS_MEMORY_DIR=os.path.join(d, "records"))
            subprocess.run([sys.executable, "-I", SIM, "attempt", shared, "--what", d, "--why", "y", "--predict", "p"],
                           capture_output=True, text=True, env=e)
            g(d, "add", "-A"); g(d, "commit", "-q", "-m", "same problem")
        r = g(b, "pull", "-q", "--no-rebase", "--no-edit")
        e = env(tmp, HARNESS_MEMORY_DIR=os.path.join(b, "records"))
        shown = subprocess.run([sys.executable, "-I", SIM, "show", shared], capture_output=True, text=True, env=e).stdout
        check("F1 same-problem attempts from two machines merge", r.returncode == 0 and "#3" in shown, r.stderr or shown[-200:])


def t_scope():
    """Regression tests for Lark's 2026-11-28 check: inline-script scope and roots from hook settings and plugins."""
    with tempfile.TemporaryDirectory() as tmp:
        sim(tmp, "open", "seed problem")
        loud = lambda payload, **e: "[harness-memory]" in hook(tmp, payload, **e).stdout
        repro = ("python3 -I - /tmp/p.md <<'PY'\nimport sys; p=sys.argv[1]; open(p,'w').write('x')\nPY\n"
                 'B="python3 $HOME/agent-editor/tools/skills/task-benchmark/scripts/bench.py"; $B measure /tmp/x M1 5')
        check("heredoc writing elsewhere, then running a harness script: quiet", not loud(bash(repro, "q1")))
        check("heredoc data naming a harness path: quiet", not loud(bash(
            "cat > /tmp/notes.md <<'EOF'\nopen(f,'w') on ~/agent-editor/tools/skills/x/SKILL.md\nEOF", "q2")))
        check("heredoc python writing a harness file: reminds", loud(bash(
            "python3 - <<'PY'\nopen('" + H + "/agent-editor/tools/skills/x/SKILL.md','w').write('x')\nPY", "q3")))
        check("heredoc python, harness path as its argument: reminds", loud(bash(
            "python3 - ~/.claude/hooks/a.sh <<'PY'\nimport sys; open(sys.argv[1],'w').write('x')\nPY", "q4")))
        check("heredoc to bash with sed -i in a root: reminds", loud(bash(
            "bash <<'EOF'\nsed -i 's/a/b/' ~/agent-editor/tools/skills/x/SKILL.md\nEOF", "q5")))
        check("python -c writing a harness file: reminds", loud(bash(
            "python3 -c \"open('" + H + "/.claude/hooks/x.sh','w').write('1')\"", "q6")))
        check("python -c writing elsewhere, then a harness script runs: quiet", not loud(bash(
            "python3 -c \"open('/tmp/a','w').write('1')\" && python3 ~/agent-editor/tools/skills/a/scripts/b.py", "q7")))

        home = os.path.join(tmp, "home")
        tool, proj, mk = os.path.join(home, ".local/share/tool"), os.path.join(tmp, "proj"), os.path.join(tmp, "market")
        for d in (tool, proj + "/indexer", mk + "/.claude-plugin", mk + "/plugin/hooks", home + "/.claude/plugins",
                  home + "/.codex", home + "/.local/state/app"):
            os.makedirs(d, exist_ok=True)
        for f in (tool + "/status.py", proj + "/indexer/prompt-hook.sh", mk + "/plugin/hooks/register.tsx",
                  home + "/.local/state/app/run.log", proj + "/indexer/late.sh"):
            open(f, "w").close()
        cmd = lambda c: {"hooks": {"PreToolUse": [{"hooks": [{"type": "command", "command": c}]}]}}
        json.dump(cmd('[ -f "$HOME/.local/share/tool/status.py" ] || exit 0; python3 "$HOME/.local/share/tool/status.py" '
                      '>>"$HOME/.local/state/app/run.log"'), open(home + "/.claude/settings.json", "w"))
        json.dump(cmd(f"sh '{proj}/indexer/prompt-hook.sh'"), open(home + "/.codex/hooks.json", "w"))
        json.dump({"plugins": {"buddy@mk": [{"installPath": "/x"}]}}, open(home + "/.claude/plugins/installed_plugins.json", "w"))
        json.dump({"mk": {"source": {"source": "directory", "path": mk}, "installLocation": mk}},
                  open(home + "/.claude/plugins/known_marketplaces.json", "w"))
        json.dump({"plugins": [{"name": "buddy", "source": "./plugin"}]}, open(mk + "/.claude-plugin/marketplace.json", "w"))
        hh = dict(HOME=home)
        check("script run by a Claude hook: reminds", loud(edit(tool + "/status.py", "d1"), **hh))
        check("script run by a Codex hook: reminds", loud(bash(f"sed -i s/a/b/ '{proj}/indexer/prompt-hook.sh'", "d2"), **hh))
        check("plugin installed from a folder: reminds", loud(edit(mk + "/plugin/hooks/register.tsx", "d3"), **hh))
        check("a log a hook writes to is not a root", not loud(edit(home + "/.local/state/app/x.txt", "d4"), **hh))
        check("project file next to nothing: quiet", not loud(edit(proj + "/README.md", "d5"), **hh))
        c = os.path.join(tmp, "state", "harness-memory", "roots.txt")
        check("roots cached for the fast path", os.path.isfile(c) and ".local/share/tool" in open(c).read())
        os.makedirs(tmp + "/late", exist_ok=True); open(tmp + "/late/new.sh", "w").close()
        json.dump(cmd(f"sh '{tmp}/late/new.sh'"), open(home + "/.codex/hooks.json", "w"))
        t = os.path.getmtime(c) + 5; os.utime(home + "/.codex/hooks.json", (t, t))
        check("cache refreshed when hook settings change", loud(edit(tmp + "/late/new.sh", "d6"), **hh))


def t_stop():
    """End-of-turn nudge (sim stop), sim files and sim gaps (2026-11-28)."""
    with tempfile.TemporaryDirectory() as tmp:
        root = os.path.join(tmp, "root"); os.makedirs(root + "/tool/docs")
        a, b = root + "/tool/run.py", root + "/tool/docs/guide.md"
        for f in (a, b):
            open(f, "w").close()
        R = dict(HARNESS_MEMORY_ROOTS=root)
        stop = lambda sid: subprocess.run(["/bin/sh", HOOK, "stop"], input=json.dumps({"session_id": sid, "stop_hook_active": False}),
                                          capture_output=True, text=True, env=env(tmp, **R)).stdout
        pid = sim(tmp, "open", "tool problem").stdout.split()[0]
        hook(tmp, edit(a, "n1"), **R)
        out = stop("n1")
        check("stop names an unrecorded harness edit", '"decision": "block"' in out and "run.py" in out, out[:200])
        check("stop nudges only once", not stop("n1").strip())
        check("stop is quiet for a session with no harness edit", not stop("other").strip())
        subprocess.run([sys.executable, "-I", SIM, "attempt", pid, "--what", "w", "--why", "y", "--files", a, "--predict", "p"],
                       capture_output=True, text=True, env=env(tmp, **R))
        hook(tmp, edit(a, "n2"), **R)
        check("stop is quiet when an attempt lists the file", not stop("n2").strip())
        hook(tmp, edit(b, "n3"), **R)
        out = stop("n3")
        check("a doc beside a recorded file still counts", "guide.md" in out, out[:200])
        r = subprocess.run([sys.executable, "-I", SIM, "files", pid, b], capture_output=True, text=True, env=env(tmp, **R))
        hook(tmp, edit(b, "n4"), **R)
        check("sim files adds a file to the attempt", r.returncode == 0 and not stop("n4").strip(), r.stderr)
        c = os.path.join(root, "tool/new.sh"); open(c, "w").close()
        g = subprocess.run([sys.executable, "-I", SIM, "gaps", "--hours", "1"], capture_output=True, text=True, env=env(tmp, **R))
        check("gaps lists only the unrecorded change", g.stdout.split() == [c], g.stdout + g.stderr)
        sim(tmp, "files", pid, c)
        g = subprocess.run([sys.executable, "-I", SIM, "gaps", "--hours", "1"], capture_output=True, text=True, env=env(tmp, **R))
        check("gaps empty once recorded", not g.stdout.strip(), g.stdout)
        sys.path.insert(0, HERE); import sim as S
        check("a record with a guessed folder still covers the real file",
              S.covered("/mnt/c/x/proj/plugin/a.py", {os.path.join(H, "proj/plugin/a.py")}) and
              not S.covered("/mnt/c/x/other/a.py", {os.path.join(H, "proj/plugin/a.py")}))
        empty = os.path.join(tmp, "empty")
        t = time.perf_counter()
        for _ in range(20):
            subprocess.run(["/bin/sh", HOOK, "stop"], input='{"session_id":"z"}', capture_output=True, text=True, env=env(empty))
        ms = (time.perf_counter() - t) / 20 * 1000
        print(f"     stop hook with nothing to check: {ms:.1f} ms")
        check("stop hook with nothing to check under 10 ms", ms < 10, f"{ms:.1f}")


def t_speed():
    with tempfile.TemporaryDirectory() as tmp:
        payload = json.dumps(bash("npm run build && ls /tmp/out"))
        subprocess.run(["/bin/sh", HOOK], input=payload, capture_output=True, text=True, env=env(tmp))  # builds the roots cache once
        t = time.perf_counter()
        for _ in range(20):
            subprocess.run(["/bin/sh", HOOK], input=payload, capture_output=True, text=True, env=env(tmp))
        ms = (time.perf_counter() - t) / 20 * 1000
        print(f"     hook on a non-harness call: {ms:.1f} ms")
        check("non-harness call under 10 ms", ms < 10, f"{ms:.1f}")


def t_close_and_backfill():
    """A fixed-only result closes its problem; a note alone keeps waiting; backfilled attempts show in due."""
    with tempfile.TemporaryDirectory() as tmp:
        pid = sim(tmp, "open", "solved problems stay open").stdout.strip()
        sim(tmp, "attempt", pid, "--what", "a", "--why", "w", "--predict", "p")
        sim(tmp, "observe", pid, "--note", "looks good so far")
        check("note-only observe keeps the attempt waiting", pid in sim(tmp, "due").stdout)
        check("note is kept", attempts(tmp, pid)[0].get("notes"))
        out = sim(tmp, "observe", pid, "--fixed", "it works").stdout
        check("fixed-only observe closes the problem", "closed" in out and "[closed]" in sim(tmp, "list", "--all").stdout, out)
        p2 = sim(tmp, "open", "half fixed").stdout.strip()
        sim(tmp, "attempt", p2, "--what", "b", "--why", "w", "--predict", "p")
        sim(tmp, "observe", p2, "--fixed", "x", "--missed", "y")
        check("a miss keeps the problem open", f"{p2} [open]" in sim(tmp, "list", "--all").stdout)
        p3 = sim(tmp, "open", "kept open").stdout.strip()
        sim(tmp, "attempt", p3, "--what", "c", "--why", "w", "--predict", "p")
        sim(tmp, "observe", p3, "--fixed", "x", "--keep-open")
        check("--keep-open keeps it open", f"{p3} [open]" in sim(tmp, "list", "--all").stdout)
        p4 = sim(tmp, "open", "old change").stdout.strip()
        sim(tmp, "attempt", p4, "--what", "d", "--why", "w", "--predict", "p")
        d = os.path.join(tmp, "records")
        f = next(os.path.join(d, n) for n in os.listdir(d) if n.startswith(p4 + "~"))
        rec = json.load(open(f)); rec["backfilled"] = True; json.dump(rec, open(f, "w"))
        due = sim(tmp, "due").stdout
        check("due lists backfilled attempts, tagged", p4 in due and "backfilled" in due, due)


for t in (t_close_and_backfill, t_records, t_list_budget, t_hook, t_review, t_legacy_layout, t_two_machines, t_scope, t_stop, t_speed):
    t()
print(f"\n{'PASS' if not fails else 'FAIL'}: {len(fails)} failed" + (f": {', '.join(fails)}" if fails else ""))
sys.exit(1 if fails else 0)
