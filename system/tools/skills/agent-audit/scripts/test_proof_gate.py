#!/usr/bin/env python3
"""Tests for proof_gate.py, run with a temp HOME so they touch nothing real.

  python3 -I scripts/test_proof_gate.py      # PASS: "N passed"
"""
import json, os, shutil, subprocess, sys, tempfile, time

GATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "proof_gate.py")
passed = failed = 0


def check(name, ok, info=""):
    global passed, failed
    passed += bool(ok)
    failed += not ok
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  -> {info}"))


def tool(name, **inp):
    return {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": name, "input": inp}]}}


def gate(home, uses, msg, sid="s1", prompt_at="2026-11-06T10:00:00Z", raw=None):
    tr = f"{home}/t-{sid}.jsonl"
    with open(tr, "w") as f:
        f.write(json.dumps({"type": "user", "origin": {"kind": "human"}, "timestamp": prompt_at, "message": {"content": "fix it"}}) + "\n")
        for u in uses:
            f.write(json.dumps(u) + "\n")
    inp = raw if raw is not None else json.dumps({"session_id": sid, "transcript_path": tr, "last_assistant_message": msg})
    r = subprocess.run([sys.executable, "-I", GATE], input=inp, capture_output=True, text=True, env=dict(os.environ, HOME=home), timeout=30)
    return json.loads(r.stdout) if r.stdout.strip() else None


def main():
    home = tempfile.mkdtemp(prefix="proof-gate-test-")
    try:
        edit = tool("Edit", file_path="/repo/app.py")
        ui = tool("Edit", file_path="/repo/panel.js")
        run = tool("Bash", command="python3 -m pytest -q")
        shot = tool("Read", file_path="/tmp/screen.png")
        check("no done claim is never blocked", gate(home, [edit], "Here is my plan, which option?") is None)
        check("done claim with a command after the change passes", gate(home, [edit, run], "Fixed, tests pass.") is None)
        r = gate(home, [run, edit], "Fixed.", sid="s2")
        check("done claim with no command after the change is blocked", r and r["decision"] == "block"
              and "no command ran" in r["reason"], r)
        r = gate(home, [ui, run], "Done, the panel works.", sid="s3")
        check("UI change without a screenshot is blocked", r and "screenshot" in r["reason"], r)
        check("UI change with a screenshot read after it passes", gate(home, [ui, run, shot], "Done, the panel works.", sid="s4") is None)
        check("screenshot read before the change does not count", gate(home, [shot, ui, run], "Done.", sid="s5") is not None)
        live = tool("mcp__screen__take_screenshot")
        check("a screen-capture tool after the change counts as a screenshot", gate(home, [ui, run, live], "Done, the panel works.", sid="s5b") is None)
        check("the user's older screenshot does not count", gate(home, [ui, run, tool("mcp__screen__get_latest_screenshot")], "Done.", sid="s5c") is not None)
        check("a screen capture before the change does not count", gate(home, [live, ui, run], "Done.", sid="s5d") is not None)
        check("visual claim on a non-UI file needs a screenshot", gate(home, [edit, run], "Fixed, the icon now shows.", sid="s6") is not None)
        check("doc-only edits need no proof", gate(home, [tool("Edit", file_path="/repo/PROJECT.md"),
              tool("Bash", command="sed -i 's/a/b/' PROJECT.md")], "Done.", sid="s14") is None)
        check("prose about the screen is not a visual claim", gate(home, [edit, run], "Done, nothing on screen changed.", sid="s15") is None)
        check("quoted words are mentions, not claims", gate(home, [ui, run], 'The gate looks for "now shows" and `fixed`.', sid="s16") is None)
        check("a claim outside the quotes still counts", gate(home, [run, edit], 'Fixed the "now shows" check.', sid="s17") is not None)
        brief = tool("Bash", command="init.sh x && cat >> /repo/PROJECT.md <<'EOF'\nread ui/background.js and content.js\nEOF\necho ok")
        check("a note that mentions .js files is not a UI change", gate(home, [brief], "Started, it is working on the brief.", sid="s18") is None)
        check("writing a .js file by redirect is a UI change",
              gate(home, [tool("Bash", command="echo x > /repo/panel.js; node --check /repo/panel.js")], "Done.", sid="s19") is not None)
        msg = tool("Bash", command="tmux-bridge read %9 >/dev/null 2>&1; tmux-bridge message %9 'hi'")
        check("output thrown to /dev/null is not a file change", gate(home, [msg], "Done, they look right to me.", sid="s20") is None)
        relay = tool("Bash", command="tmux-bridge read %9 >/dev/null 2>&1; tmux-bridge message %9 'see player.ps1 and panel.js'")
        check("file names inside a quoted message are not writes", gate(home, [relay], "Sent, it should be a small change.", sid="s21") is None)
        check("a quoted sed edit still counts as a write",
              gate(home, [tool("Bash", command="sed -i 's/a/b/' /repo/panel.js")], "Done.", sid="s22") is not None)
        note = tool("Bash", command="cat >> \"/repo/PROJECT.md\" <<'EOF'\nmoved the page to docs/grading.html\nEOF\necho logged")
        check("a quoted note path with a heredoc mentioning .html is not a UI change", gate(home, [note], "Install completed.", sid="s24") is None)
        hd = tool("Bash", command="cat > /repo/app.js <<'EOF'\nconsole.log(1)\nEOF")
        check("a code file written by a cat heredoc is a change (reviewer F1)", gate(home, [hd], "Done.", sid="s30") is not None)
        check("an edit plus echo is not its own proof (reviewer F2)",
              gate(home, [tool("Bash", command="sed -i s/a/b/ /repo/app.py; echo ok")], "Fixed.", sid="s31") is not None)
        check("an edit followed by a real run is proof",
              gate(home, [tool("Bash", command="sed -i s/a/b/ /repo/app.py && python3 -m pytest -q")], "Fixed.", sid="s32") is None)
        notes = tool("Bash", command="python3 - <<'EOF'\np='PROJECT.md'; s=open(p).read()\n"
                     "s=s.replace('x', 'later chromium-install.ps1 and docs/mockups/top-bar.html')\nopen(p,'w').write(s)\nEOF\ngrep -c x PROJECT.md")
        check("python editing a doc whose text names .ps1/.html files is not a UI change (Forge)",
              gate(home, [notes], "Done, notes updated.", sid="s40") is None)
        pyui = tool("Bash", command="python3 - <<'EOF'\nopen('panel.js','w').write('x')\nEOF\nnode --check panel.js")
        check("python writing a .js file named as a whole string is still a UI change",
              gate(home, [pyui], "Done.", sid="s41") is not None)
        check("an inline python write is a change (reviewer F3)",
              gate(home, [tool("Bash", command="python3 - <<'PY'\nopen('/repo/app.py','w').write('x')\nPY")], "Done.", sid="s33") is not None)
        check("a negated claim is not a claim (reviewer F11)", gate(home, [run, edit], "This is not done yet.", sid="s34") is None)
        check("a reply that names what is unproven passes (Oliver's loop)",
              gate(home, [ui, run], "Installed. The card change is not verified on screen: it shows after Erik reloads.", sid="s35") is None)
        check("edits only in scratch need no proof", gate(home, [tool("Edit", file_path="/tmp/x.py")], "Done.", sid="s7") is None)
        check("a write combined with a run counts as the run",
              gate(home, [tool("Bash", command="cp a.py /repo/a.py && python3 -m pytest")], "Installed and tests pass.", sid="s8") is None)
        n = [gate(home, [run, edit], "Fixed.", sid="s9") for _ in range(3)]
        check("blocks at most twice per turn", n[0] and n[1] and n[2] is None, n)
        later = gate(home, [run, edit], "Fixed.", sid="s9", prompt_at="2026-11-06T11:00:00Z")
        check("a new turn starts a new count", later is not None)
        os.makedirs(f"{home}/.config/agent-audit")
        open(f"{home}/.config/agent-audit/proof-gate-off", "w").close()
        check("off switch lets everything through", gate(home, [run, edit], "Fixed.", sid="s10") is None)
        os.remove(f"{home}/.config/agent-audit/proof-gate-off")
        open(f"{home}/.config/agent-audit/proof-gate-mode", "w").write("log\n")
        r = gate(home, [run, edit], "Fixed.", sid="s13")
        last = json.loads(open(f"{home}/.cache/agent-audit/gate.log").read().splitlines()[-1])
        check("log mode never blocks but logs the would-block", r is None and last["block"] and last["mode"] == "log", last)
        os.remove(f"{home}/.config/agent-audit/proof-gate-mode")
        check("bad input fails open with no output", gate(home, [], "", raw="not json") is None)
        log = open(f"{home}/.cache/agent-audit/gate.log").read().splitlines()
        check("every decision is logged with its time", len(log) >= 12 and all("ms" in json.loads(l) for l in log), len(log))
        old = f"{home}/.cache/agent-audit/gate/old.json"
        open(old, "w").write("{}")
        os.utime(old, (time.time() - 90000, time.time() - 90000))
        gate(home, [run, edit], "Fixed.", sid="s11")
        check("state of a session idle for a day is removed", not os.path.exists(old))
        with open(f"{home}/.cache/agent-audit/gate.log", "a") as f:
            f.write(("x" * 300 + "\n") * 2500)
        gate(home, [edit, run], "Fixed.", sid="s12")
        check("log is trimmed past 512 KB", os.path.getsize(f"{home}/.cache/agent-audit/gate.log") < 700 << 10)
        os.makedirs(f"{home}/.claude", exist_ok=True)
        json.dump({"model": "x", "hooks": {"Stop": [{"hooks": [{"type": "command", "command": "voice"}]}]}}, open(f"{home}/.claude/settings.json", "w"))
        env = dict(os.environ, HOME=home)
        for _ in range(2):
            subprocess.run([sys.executable, "-I", GATE, "--install"], env=env, capture_output=True, timeout=30)
        s = json.load(open(f"{home}/.claude/settings.json"))
        cmds = [h["command"] for e in s["hooks"]["Stop"] for h in e["hooks"]]
        check("install adds one hook, keeps the others, sets log mode", len(cmds) == 2 and cmds[0] == "voice" and s["model"] == "x"
              and open(f"{home}/.config/agent-audit/proof-gate-mode").read().strip() == "log", cmds)
        subprocess.run([sys.executable, "-I", GATE, "--uninstall"], env=env, capture_output=True, timeout=30)
        cmds = [h["command"] for e in json.load(open(f"{home}/.claude/settings.json"))["hooks"]["Stop"] for h in e["hooks"]]
        check("uninstall removes only the gate", cmds == ["voice"], cmds)
    finally:
        shutil.rmtree(home, ignore_errors=True)
    print(f"{passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
