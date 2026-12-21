#!/usr/bin/env python3
"""Prepare the built-in agent extensions for a public build, in .build/extensions/.

Copies each source extension and applies small text transforms, so the sources (other projects'
repos, live on Erik's PC) stay untouched. Every transform states how many places it must change
and the build fails when a source drifted. Without the setting `agentEditor.wslDistro` the
transformed code behaves exactly like the original (default distro).
"""
import json, re, shutil, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
OUT = HERE / ".build/extensions"
HELPER = ("const __aeDistro = () => { try { const d = require('vscode').workspace.getConfiguration('agentEditor').get('wslDistro');"
          " return d ? ['-d', String(d)] : []; } catch { return []; } };\n")
EXEC = ("execFile('wsl.exe', ['-e',", "execFile('wsl.exe', [...__aeDistro(), '-e',")
INDEXER = "~/.local/share/agent-editor/current/pinned-buddy/agent-files/indexer"

SOURCES = {
    "local.agent-tabs": Path.home() / "agent-editor/tools/bridge/windows/agent-tabs",
    "local.agent-files": Path("/mnt/c/Users/demch/OneDrive/Desktop/claude code/pinned-buddy/agent-files/extension"),
    "local.agent-roster": HERE.parent / "roster/extension",
    "local.agent-setup": HERE / "extension/agent-setup",
}
# file -> list of (old, new, expected count); "regex:" prefix for a pattern
RULES = {
    "local.agent-tabs/core.js": [EXEC + (1,), ("mmh-012 redraw bug", "redraw bug on a second PC", 1),
        ("if (distro) args.push('-d', String(distro));", "const __d = distro || __aeDistro()[1]; if (__d) args.push('-d', String(__d));", 1)],
    "local.agent-tabs/workgroups.js": [EXEC + (2,)],
    "local.agent-files/extension.js": [EXEC + (2,)],
    "local.agent-files/sessions.js": [EXEC + (2,)],
    "local.agent-roster/extension.js": [EXEC + (1,)],
    "local.agent-roster/roster.py": [
        (r"regex:^INDEXER = .*$", f"INDEXER = os.path.expanduser('{INDEXER}')", 1),
        (r"regex:^DAYS = .*$", "DAYS = os.path.join(open(os.path.expanduser('~/.config/agent-files/out')).read().strip(), 'sessions')", 1)],
    "local.agent-roster/roster.html": [
        ("new Set(['demch', 'Desktop', 'OneDrive', 'claude code', 'Users', ''])", "new Set(['Desktop', 'OneDrive', 'Documents', 'Users', 'home', 'mnt', 'c', ''])", 1)],
}
DROP = ["test-*.js", "test_*.py", "*.test.js", "README.md", "media/hover_*.mp3", "__pycache__"]   # the hover sounds are not ours to ship
PERSONAL = ["demch", "OneDrive\\\\Desktop\\\\claude", "desktop-fpco25a", "mmh-012", "mymagichealer"]

def main():
    # --state-name NAME: the shared state folder under the Windows profile (default .claude). A test
    # build uses its own, so it can never read or write the live agent system's queue and index.
    state = sys.argv[sys.argv.index("--state-name") + 1] if "--state-name" in sys.argv else ".claude"
    shutil.rmtree(OUT, ignore_errors=True)
    for name, src in SOURCES.items():
        dest = OUT / name
        shutil.copytree(src, dest)
        for pat in DROP:
            for p in dest.glob(pat): shutil.rmtree(p) if p.is_dir() else p.unlink()
    for rel, rules in RULES.items():
        f = OUT / rel; s = f.read_text(encoding="utf-8"); helper = False
        for old, new, want in rules:
            if old.startswith("regex:"):
                s, n = re.subn(old[6:], lambda m: new, s, flags=re.M)
            else:
                n = s.count(old); s = s.replace(old, new)
            if n != want: sys.exit(f"{rel}: expected {want} of {old[:50]!r}, found {n}. The source changed; update RULES.")
            helper |= "__aeDistro" in new
        if helper and f.suffix == ".js": s = HELPER + s
        f.write_text(s, encoding="utf-8")
    if state != ".claude":
        n = 0
        for p in OUT.rglob("*.js"):
            t = p.read_text(encoding="utf-8"); c = t.count("os.homedir(), '.claude'")
            if c: p.write_text(t.replace("os.homedir(), '.claude'", f"os.homedir(), '{state}'"), encoding="utf-8"); n += c
        if n != 8: sys.exit(f"state folder: expected 8 places, found {n}")
        print(f"state folder: {state} ({n} places)")
    # A new user's first folder is not trusted, and the editor switches off every extension that
    # does not say it works in Restricted Mode (seen 2026-11-09: no agent panels, no button).
    # These extensions run no code from the open folder.
    for name in SOURCES:
        pj = OUT / name / "package.json"; m = json.loads(pj.read_text(encoding="utf-8"))
        m.setdefault("capabilities", {})["untrustedWorkspaces"] = {"supported": True}
        m["capabilities"].setdefault("virtualWorkspaces", True)
        pj.write_text(json.dumps(m, indent=2) + "\n", encoding="utf-8")
    left = [f"{p.relative_to(OUT)}" for p in OUT.rglob("*.js") if "'wsl.exe', ['-e'" in p.read_text(encoding="utf-8", errors="ignore")]
    if left: sys.exit(f"wsl.exe calls without the distro: {left}")
    hits = []
    for p in OUT.rglob("*"):
        if p.is_file() and p.suffix in (".js", ".py", ".html", ".json", ".md"):
            for n, line in enumerate(p.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
                if any(x.lower() in line.lower() for x in PERSONAL): hits.append(f"{p.relative_to(OUT)}:{n}: {line.strip()[:100]}")
    for name in SOURCES:
        n = sum(1 for p in (OUT / name).rglob("*") if p.is_file())
        print(f"{name}: {n} files, v{json.loads((OUT / name / 'package.json').read_text())['version']}")
    print(f"personal hits: {len(hits)}"); [print("  " + h) for h in hits]
    if hits: sys.exit(1)

if __name__ == "__main__":
    main()
