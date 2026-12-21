#!/usr/bin/env python3
"""Regression tests for the agent-files parser: one case per bug that was fixed.

  python3 agent_files_tests.py

Add a case here with every parser fix, then run the whole file.
"""

import importlib.util
import sys
import os
import tempfile
import time

sys.dont_write_bytecode = True  # no __pycache__ next to the indexer
HERE = os.path.dirname(os.path.realpath(__file__))
spec = importlib.util.spec_from_file_location('agent_files', os.path.join(HERE, 'agent_files.py'))
af = importlib.util.module_from_spec(spec)
spec.loader.exec_module(af)

tmp = tempfile.mkdtemp()
os.makedirs(os.path.join(tmp, 'dir'))
open(os.path.join(tmp, 'file.txt'), 'w').close()
open(os.path.join(tmp, 'script'), 'w').close()
open(os.path.join(tmp, 'tool.exe'), 'w').close()
T = tmp
os.makedirs(f'{T}/gm', exist_ok=True)
open(f'{T}/gm/a.html', 'w').close()

with open(os.path.join(tmp, 'src.md'), 'w') as f:
    f.write('First.\n\nLast paragraph of the source file.\n')
os.mkfifo(os.path.join(tmp, 'fifo'))
with open(os.path.join(tmp, 'note.md'), 'w') as f:
    f.write('# Note\nhello world text\n')


with open(os.path.join(tmp, 'prog.py'), 'w') as f:
    f.write(f"import os\nBASE = {tmp!r}\nSTATE = os.path.join(BASE, 'state')\nLOG = os.path.join(STATE, 'log')\n")


with open(os.path.join(tmp, 'harness.js'), 'w') as f:
    f.write("const fs = require('fs');\nfs.readFileSync(process.argv[2]);\nfs.writeFileSync(process.argv[3], 'x');\n")
with open(os.path.join(tmp, 'world.cjs'), 'w') as f:
    f.write("const fs = require('fs');\nconst [, , name = 'garden', out = 'w.js'] = process.argv;\nfs.writeFileSync(out, name);\n")
with open(os.path.join(tmp, 'crowns.ts'), 'w') as f:
    f.write("const n = 1\nawait Bun.write(process.argv[2], 'x')\n")
with open(os.path.join(tmp, 'rep.py'), 'w') as f:
    f.write("import sys\nf, pf = sys.argv[1], sys.argv[2]\ns = open(f, encoding='utf-8').read()\nopen(f, 'w', encoding='utf-8').write(s)\n")
with open(os.path.join(tmp, 'argv.py'), 'w') as f:
    f.write("import sys\nopen(sys.argv[1]).read()\nopen(sys.argv[2], 'w').write('x')\n")
with open(os.path.join(tmp, 'build.py'), 'w') as f:
    f.write("import sys\nsrc, out, title = sys.argv[1], sys.argv[2], sys.argv[3]\nopen(src).read()\nopen(out, 'w').write(title)\n")

with open(os.path.join(tmp, 'cutout.py'), 'w') as f:
    f.write("import sys\nfrom PIL import Image\nsrc, dst = sys.argv[1], sys.argv[2]\nim = Image.open(src)\nim.save(dst)\n")
with open(os.path.join(tmp, 'slice.py'), 'w') as f:
    f.write("import sys\next, data, cfg, out, theme = sys.argv[1:6]\nopen(data).read()\nopen(out, 'w').write(ext)\n")
with open(os.path.join(tmp, 'edit2.py'), 'w') as f:
    f.write("def edit(p, reps):\n    b = open(p, 'rb').read()\n    open(p, 'wb').write(b)\nedit('box/install.py', [('a', 'b')])\nedit('box/root.sh', [])\n")


def highlight(t, text, age=0, mtime=None):
    # One shell command that wrote note.md with `text` (None: no text recorded): the files
    # the check would flag. With `mtime`, the command ran 1000..1001 and note.md was last
    # changed at `mtime`.
    path = f'{t}/note.md'
    command = {'id': 'x', 'when': 1000 - age, 'texts': [(path, text)] if text else [],
               'scripted': set() if text else {path}}
    if mtime is not None:
        os.utime(path, (mtime, mtime))
    return [p for p, texts in af.highlight_candidates(command, {path: 'x'}, now=1000,
                                                      done=None if mtime is None else 1001)
            if not af.has_highlight(p, texts)]


def skipped(t):
    # highlight() for a file under SKIP_PREFIXES, as a /tmp/ scratch file is.
    old, af.SKIP_PREFIXES = af.SKIP_PREFIXES, (t + '/',)
    try:
        return highlight(t, None)
    finally:
        af.SKIP_PREFIXES = old


CASES = [
    # (name, function, command, expected)
    ('git mv DIR/* DST/ claims the files now in DST', af.shell_targets,
     f'git mv {T}/gone/* {T}/gm/', [f'{T}/gm/a.html']),
    ('rsync --dry-run copies nothing', af.copy_pairs,
     f'rsync -a --dry-run {T}/a/ {T}/dir/', []),
    ('speed page writes the speed page it does not name', af.shell_targets,
     'cd /x; speed show | head -3; speed page; echo done', [af.HOME + '/.local/state/speed/speed.html']),
    ('heavy-run ffmpeg -i IN OUT writes OUT, the wrapper is skipped', af.shell_targets,
     f'heavy-run ffmpeg -v error -y -i {T}/in.mp4 -c:v libvpx-vp9 -vf scale=720:-2 {T}/out.webm 2>&1 | tail -2', [f'{T}/out.webm']),
    ('ffmpeg -i IN -ar 44100 -ac 1 OUT writes OUT, the last argument', af.shell_targets,
     f'ffmpeg -v error -y -i {T}/in.wav -af "loudnorm=I=-28" -ar 44100 -ac 1 -c:a pcm_s16le {T}/out.wav && ffprobe -v error {T}/out.wav', [f'{T}/out.wav']),
    ('rsync -n copies nothing', af.shell_targets,
     f'rsync -avn {T}/a/ {T}/dir/', []),
    ('rsync --exclude value is not a dry run', af.copy_pairs,
     f'rsync -a --exclude n {T}/a/ {T}/dir/', [(f'{T}/a', f'{T}/dir')]),
    ('cp FILE DIR/ claims DIR/FILE, not DIR', af.shell_targets,
     f'cp {T}/file.txt {T}/dir/', [f'{T}/dir/file.txt']),
    ('a second for loop reusing the name keeps the first loop words for its own cp', af.shell_targets,
     f'I={T}/inst; for f in in out; do cp $f.wav $I/$f.wav; done; for f in in.wav $I/in.wav; do echo $f; done',
     [f'{T}/inst/in.wav', f'{T}/inst/out.wav']),
    ('cp FILE DIR/ copies text to DIR/FILE', af.copy_pairs,
     f'cp {T}/file.txt {T}/dir/', [(f'{T}/file.txt', f'{T}/dir/file.txt')]),
    ('curl -o "$out" inside NAME=$(...) claims the saved file', af.shell_targets,
     f'out={T}/dl.mp3\ncode=$(curl -s -o "$out" -w \'%{{http_code}}\' https://x.test/a)\necho $code', [f'{T}/dl.mp3']),
    ('a python/node script run with --out FILE or --out=FILE claims FILE', af.shell_targets,
     f'python3 -I tests/replay.py a.jsonl --out {T}/r.json --judge; node x.js --out={T}/s.json', [f'{T}/r.json', f'{T}/s.json']),
    ('timeout 220 python3 -u script.py --out FILE claims FILE, the timeout wrapper and -u are skipped', af.shell_targets,
     f'timeout 220 python3 -u tests/bench.py $E --lane desktop --out {T}/after.json | cut -c1-330', [f'{T}/after.json']),
    ('( /usr/bin/time -v node cli.js render g.js --out FILE ) in a subshell claims FILE', af.shell_targets,
     f"( /usr/bin/time -v node cli.js render g.js --out {T}/garden.png 2>&1 | head -12 )", [f'{T}/garden.png'] * 2),
    ('/usr/bin/time -f FMT python3 script --out FILE claims FILE (the wrapper is skipped)', af.shell_targets,
     f"/usr/bin/time -f '%e s %M KB' python3 -I tests/replay.py a.jsonl --out {T}/t.json --judge", [f'{T}/t.json']),
    ('tar -czf ARCHIVE claims ARCHIVE, tar -tzf and tar -xzf claim nothing', af.shell_targets,
     f'tar -C ~ -czf {T}/a.tgz --exclude=x dir && tar -tzf {T}/a.tgz >/dev/null; tar -xzf {T}/b.tgz -C /x', [f'{T}/a.tgz']),
    ('curl --output=FILE and curl without -o', af.shell_targets,
     f'curl --output={T}/a.bin https://x.test/a; curl -s https://x.test/b', [f'{T}/a.bin']),
    ('python3 - FILE that only reads claims nothing', af.shell_targets,
     f"python3 - {T}/file.txt <<'EOF'\nprint(open(__import__('sys').argv[1]).read())\nEOF", []),
    ('python3 - FILE with a write call claims FILE', af.shell_targets,
     f"python3 - {T}/file.txt <<'EOF'\nimport sys\nopen(sys.argv[1], 'w').write('x')\nEOF", [f'{T}/file.txt']),
    ('for E in A B; do python3 - "$E" <<EOF claims A and B', af.shell_targets,
     f"for E in {T}/file.txt {T}/script; do python3 - \"$E\" <<'EOF'\nimport sys\np=sys.argv[1]; s=open(p).read()\n"
     f"open(p,'w').write(s)\nEOF\nnode --check \"$E\"; done", [f'{T}/file.txt', f'{T}/script']),
    ('for E in A B; do python3 - "$E" <<EOF gives both files the new text', af.python_writes,
     f"for E in {T}/file.txt {T}/script; do python3 - \"$E\" <<'EOF'\nimport sys\np=sys.argv[1]; s=open(p).read()\n"
     f"def rep(a,b):\n    global s\n    s=s.replace(a,b)\nrep('old', 'loop new text')\nopen(p,'w').write(s)\nEOF\ndone",
     [(f'{T}/file.txt', 'loop new text'), (f'{T}/script', 'loop new text')]),
    ('open(p, "w") with p a name, file without extension', af.python_opened,
     f"cd {T} && python3 - <<'EOF'\np='script'\ns=open(p).read()\nopen(p,'w').write(s)\nEOF", [f'{T}/script']),
    ('(root / "evidence" / f"{label}.png").write_bytes over a loop list credits each png', af.python_bytes_written,
     f"python3 - <<'PY'\nfrom pathlib import Path\nroot=Path('{T}/ev');env=1\n"
     f"for label in ['off-2s','on-2s']:\n (root/'evidence'/f'{{label}}.png').write_bytes(b'x')\nPY",
     [f'{T}/ev/evidence/off-2s.png', f'{T}/ev/evidence/on-2s.png']),
    ('write_bytes over a tuple loop (label, target) credits each label png', af.python_bytes_written,
     f"python3 - <<'PY'\nfrom pathlib import Path\nroot=Path('{T}/ev')\n"
     f"for label,target in [('step3-timed',1.3),('step5-timed',8.8)]:\n (root/f'{{label}}.png').write_bytes(b'x')\nPY",
     [f'{T}/ev/step3-timed.png', f'{T}/ev/step5-timed.png']),
    ('a shell function that mv\'s its two arguments claims the destination', af.shell_targets,
     'mvl() { src="$1"; dst="$2"; [ -e "$src" ] || return; mv "$src" "$dst"; echo moved; }\n'
     f'mvl {T}/gone.txt {T}/gm/a.html', [f'{T}/gm/a.html']),
    ('2>/dev/null is not the mv destination', af.shell_targets,
     f'mv {T}/file.txt {T}/new.txt 2>/dev/null', [f'{T}/new.txt']),
    ('2>/dev/null is not the cp destination', af.copy_pairs,
     f'cp {T}/file.txt {T}/new.txt 2>/dev/null', [(f'{T}/file.txt', f'{T}/new.txt')]),
    ('mv FOLDER NEW, NEW a folder afterwards, claims NEW, not NEW/FOLDER', af.copy_pairs,
     f'mv {T}/gone {T}/dir', [(f'{T}/gone', f'{T}/dir')]),
    ('cp -r FOLDER NEW claims NEW', af.shell_targets,
     f'cp -r {T}/gone {T}/dir', [f'{T}/dir']),
    ('cp a/{{x,y}} DIR/ copies both files', af.copy_pairs,
     f'cp {T}/{{file.txt,script}} {T}/dir/', [(f'{T}/file.txt', f'{T}/dir/file.txt'), (f'{T}/script', f'{T}/dir/script')]),
    ('sed -i with several files claims every file', af.shell_targets,
     f"sed -i 's/a/b/' {T}/file.txt {T}/script", [f'{T}/file.txt', f'{T}/script']),
    ('sed -i -e with several files claims every file', af.shell_targets,
     f"sed -i -e 's/a/b/' {T}/file.txt {T}/script", [f'{T}/file.txt', f'{T}/script']),
    ('rm and mv sources are rechecked, not trusted', af.removed_paths,
     f'rm -f {T}/a.md {T}/b.md && mv {T}/c {T}/d && git rm -q e.txt', [f'{T}/a.md', f'{T}/b.md', f'{T}/c', f'{T}/e.txt']),
    ('grep FILE after git rebase does not flag FILE', af.mentioned_files,
     f'git rebase -q origin/main && grep -c "a\\|b" {T}/file.txt && vi {T}/script', [f'{T}/script']),
    ('python3 test.py PROG.exe runs PROG.exe under test, the exe is not named as written', af.mentioned_files,
     f'E={T}/tool.exe && python3 -I {T}/script $E 0x1; vi {T}/file.txt', [f'{T}/file.txt', f'{T}/script']),
    ('timeout 9 python3 SCRIPT PROG.exe runs PROG.exe under test, the exe is not named as written', af.mentioned_files,
     f'timeout 1800 python3 -I {T}/script {T}/tool.exe; vi {T}/file.txt', [f'{T}/file.txt', f'{T}/script']),
    ('[ -e FILE ] only tests that FILE exists, it is not a write', af.mentioned_files,
     f'[ -e {T}/file.txt ] && echo ok; vi {T}/script', [f'{T}/script']),
    ('q(){ cp SRC DST; } reads SRC, the function name is not the command', af.mentioned_files,
     f'P={T}/file.txt; q(){{ cp "$P" {T}/copy.db && echo ok; }}; q; vi {T}/script', [f'{T}/script']),
    ('screenshot_html.sh PAGE only reads PAGE, it is not a write', af.mentioned_files,
     f'screenshot_html.sh {T}/file.txt /tmp/x.png 1300x440; vi {T}/script', [f'{T}/script']),
    ('open_review.sh PAGE only opens PAGE, it is not a write', af.mentioned_files,
     f'~/agent-editor/tools/skills/review-page/scripts/open_review.sh {T}/file.txt 2>&1 | tail -1; vi {T}/script', [f'{T}/script']),
    ('shot.sh PAGE only reads PAGE, it is not a write', af.mentioned_files,
     f'$S/shot.sh {T}/file.txt /tmp/x.png; vi {T}/script', [f'{T}/script']),
    ('heavy-run ./fast-loop.sh TEST.mjs only reads the test script', af.mentioned_files,
     f'cd {T} && FAST_NO_PROMOTE=1 heavy-run ./fast-loop.sh {T}/file.txt 2>&1 | tail -14; vi {T}/script', [f'{T}/script']),
    ('sim.py attempt --files FILE only records the name, it is not a write', af.mentioned_files,
     f'SIM="python3 -I /x/sim.py"; $SIM attempt P-1 --what x --files "{T}/file.txt" --predict y; vi {T}/script', [f'{T}/script']),
    ('shot.sh PAGE.html OUT.png run directly saves OUT.png', af.shell_targets,
     f'cd {T} && S=/tmp/x; $S/shot.sh page.html shots/out.png 1420x400 >/dev/null; echo ok', [f'{T}/shots/out.png']),
    ('tool.sh shot FILE.png saves the image through a variable-named script', af.shell_targets,
     f'cd {T} && T=tools/test-editor.sh; D=design; $T shot $D/card.png >/dev/null; echo ok', [f'{T}/design/card.png']),
    ('ffmpeg -i FILE only reads FILE, the output is the write', af.mentioned_files,
     f'ffmpeg -y -i {T}/file.txt -vf crop=1:1:0:0 {T}/script', [f'{T}/script']),
    ('awk FILE | cut only reads FILE, a growing log is not its write', af.mentioned_files,
     f"awk '$1>=\"x\"' {T}/file.txt | cut -c1-110; vi {T}/script", [f'{T}/script']),
    ('L=FILE; tail $L only reads the log, the assignment is not a write', af.mentioned_files,
     f'L={T}/file.txt; tail -n 3 $L; vi {T}/script', [f'{T}/script']),
    ('n=$(wc -l < FILE) and do tail FILE only read FILE', af.mentioned_files,
     f'L={T}/file.txt; n=$(wc -l < $L); for i in 1 2; do tail -n +$n $L | grep x; done; vi {T}/script', [f'{T}/script']),
    ('until tail -1 FILE | grep x only reads the log, until is not the command', af.mentioned_files,
     f'until tail -1 {T}/file.txt | grep -q x; do sleep 1; done; vi {T}/script', [f'{T}/script']),
    ('L=FILE; echo x >> $L still flags FILE', af.mentioned_files,
     f'L={T}/file.txt; echo x >> $L', [f'{T}/file.txt']),
    ('agent-spawn --context-file FILE only reads FILE', af.mentioned_files,
     f'tail -1 {T}/file.txt; agent-spawn claude {T} --context-file {T}/file.txt 2>&1 | tail -2; vi {T}/script', [f'{T}/script']),
    ('agent-resume --context-file FILE only reads FILE', af.mentioned_files,
     f'agent-resume claude abc --context-file {T}/file.txt 2>&1 | tail -2; vi {T}/script', [f'{T}/script']),
    ('tmux source-file FILE only reads FILE', af.mentioned_files,
     f'tail -1 {T}/file.txt; tmux source-file {T}/file.txt 2>&1 | head -3; vi {T}/script', [f'{T}/script']),
    ('cd in the middle of a command moves the parts after it', af.copy_pairs,
     f'D="{T}"; cd "$D" && mv gone dir', [(f'{T}/gone', f'{T}/dir')]),
    ('p = os.path.expanduser("~/x/file.txt"); open(p, "w") credits that file with its text', af.python_writes,
     "python3 -I - <<'EOF'\nimport os\np=os.path.expanduser('~/x/file.txt')\ns=open(p).read()\n"
     "old='a'\nnew='''expanded home text'''\nopen(p,'w').write(s.replace(old,new))\nEOF",
     [(os.path.expanduser('~/x/file.txt'), 'expanded home text')]),
    ('a literal with .replace(placeholder, value) as the new text of replace() is recorded', af.python_writes,
     "python3 - <<'E'\ns=open('dbg.mjs').read(); s=s.replace('ws.close();','const cards = YPOS;\\nws.close();'.replace('YPOS','5')); open('dbg.mjs','w').write(s)\nE",
     [(f'{T}/dbg.mjs', 'const cards = 5;\nws.close();')]),
    ('a script editing two files gives each its own text', af.python_writes,
     f"python3 - <<'EOF'\np='file.txt'; s=open(p).read(); s=s.replace('a','first file text'); open(p,'w').write(s)\n"
     f"p='script.py'; s=open(p).read(); s=s.replace('b','second file text'); open(p,'w').write(s)\nEOF",
     [(f'{T}/file.txt', 'first file text'), (f'{T}/script.py', 'second file text')]),
    ('open(sys.argv[1]) read and open(sys.argv[2], "w") written: only the second is written', af.python_writes,
     "python3 -I - src.html out.html <<'EOF'\nimport sys\ns=open(sys.argv[1],encoding='utf-8').read()\nopen(sys.argv[2],'w',encoding='utf-8').write(s.replace('</body>','<script>added script text</script></body>'))\nEOF",
     [(f'{T}/out.html', '<script>added script text</script></body>')]),
    ('with Path.open("a") as f: f.write(text) gives the text to the file', af.python_writes,
     "python3 - <<'EOF'\nfrom pathlib import Path\nresult=Path('/x')/'file.txt'\nother=Path('script.py')\nwith result.open('a') as f:\n f.write('\\nCleanup completed note text\\n')\nEOF",
     [('/x/file.txt', '\nCleanup completed note text\n')]),
    ('a helper edit(path, old, new) gives the text to that path', af.python_writes,
     f"python3 - <<'EOF'\ndef edit(p, a, b):\n    s = open(p).read(); open(p, 'w').write(s.replace(a, b))\n"
     f"edit('file.txt', 'x', 'helper text')\nEOF", [(f'{T}/file.txt', 'helper text')]),
    ('a three-parameter helper named rep(f, a, b) gives the new text, not the old, to its file', af.python_writes,
     f"python3 - <<'EOF'\nfrom pathlib import Path\ndef rep(f, a, b):\n    p=Path(f); t=p.read_text(); p.write_text(t.replace(a,b))\n"
     f"rep('file.txt', 'old text here', 'rep helper new text')\nEOF", [(f'{T}/file.txt', 'rep helper new text')]),
    ('head + "\\n" + body.lstrip() written back gives the body as new text', af.python_writes,
     f"python3 - <<'EOF'\np='file.txt'; s=open(p).read(); head=s.split('x',1)[0]\nbody=r\'\'\'\nnew section body text\n\'\'\'\n"
     f"open(p,'w').write(head+'\\n'+body.lstrip('\\n'))\nEOF", [(f'{T}/file.txt', 'new section body text\n')]),
    ('a caught invalid strip call does not stop attribution of the fallback write', af.python_writes,
     "python3 - <<'EOF'\np='file.txt'\nbody='replacement body text'\ntry:\n    open(p,'w').write(body.lstrip('x','y'))\nexcept TypeError:\n    open(p,'w').write('fallback replacement text')\nEOF",
     [(f'{T}/file.txt', 'fallback replacement text')]),
    ('s += text appends new text to the file', af.python_writes,
     f"python3 - <<'EOF'\np='file.txt'; s=open(p).read()\ns += '''appended entry text'''\nopen(p,'w').write(s)\nEOF",
     [(f'{T}/file.txt', 'appended entry text')]),
    ('json.dump marks only the JSON file rewritten', af.python_writes,
     f"python3 - <<'EOF'\nimport json\np='file.txt'; s=open(p).read(); s=s.replace('a','text for file'); open(p,'w').write(s)\n"
     f"p='data.json'; d=json.load(open(p)); json.dump(d, open(p,'w'))\nEOF",
     [(f'{T}/file.txt', 'text for file'), (f'{T}/data.json', af.REWRITTEN)]),
    ('a file rewritten with text subprocess printed is marked whole', af.python_writes,
     "python3 - <<'EOF'\nimport subprocess\nP='/x/a.patch'\ntext=open(P).read()\nout=subprocess.run(['git','diff'],capture_output=True,text=True).stdout\nout2=text.split('\\n')+[out]\nopen(P,'w').write('\\n'.join(out2))\nEOF",
     [('/x/a.patch', af.WHOLE)]),
    ('json.dump of new data into a JSON file the script never reads marks the whole file', af.python_writes,
     f"python3 - <<'EOF'\nimport json\nlog=[1,2]\njson.dump(log,open('{T}/marks.json','w'),indent=1)\nEOF",
     [(f'{T}/marks.json', af.WHOLE)]),
    ('a file joined from other files and opened with w, never read, is marked whole', af.python_writes,
     f"python3 - <<'EOF'\nimport glob\nout=[]\nfor f in glob.glob('_s/*.md'):\n    out.append(open(f).read())\nopen('characters.md','w').write('\\n---\\n'.join(out))\nEOF",
     [(f'{T}/characters.md', af.WHOLE)]),
    ('for a, b in pairs: replace(a, b) gives each new text', af.python_writes,
     f"python3 - <<'EOF'\np='file.txt'; s=open(p).read()\nfor a, b in [('x', 'first new text'), ('y', 'second new text')]:\n    s = s.replace(a, b)\nopen(p,'w').write(s)\nEOF",
     [(f'{T}/file.txt', 'first new text'), (f'{T}/file.txt', 'second new text')]),
    ('replace(old, " ".join([...])) records the joined text', af.python_writes,
     f"python3 - <<'EOF'\np='file.txt'; s=open(p).read(); s=s.replace('a', ' '.join(['joined', 'new', 'text'])); open(p,'w').write(s)\nEOF",
     [(f'{T}/file.txt', 'joined new text')]),
    ('s = s[:i] + s[j:] then write(s) is a cut, not a missing highlight', af.python_writes,
     "python3 - <<'EOF'\np='file.txt'; s=open(p).read()\ni=s.index('a'); j=s.index('b')\ns=s[:i]+s[j:]\nopen(p,'w').write(s)\nEOF",
     [(f'{T}/file.txt', af.REMOVED)]),
    ('a script after cd .. edits files in that folder', af.python_writes,
     f"cd dir && python3 - <<'EOF'\np='a.txt'; s=open(p).read(); open(p,'w').write(s.replace('x','first dir text'))\nEOF\n"
     f"cd .. && python3 - <<'EOF'\ndef edit(p, a, b):\n    s = open(p).read(); open(p, 'w').write(s.replace(a, b))\n"
     f"edit('file.txt', 'x', 'parent folder text')\nEOF",
     [(f'{T}/dir/a.txt', 'first dir text'), (f'{T}/file.txt', 'parent folder text')]),
    ('a helper r(a, b) that calls s.replace(a, b) with b = "" is a cut', af.python_writes,
     "python3 - <<'EOF'\np='file.txt'; s=open(p).read()\ndef r(a,b):\n    global s; s=s.replace(a,b)\nr('old line to drop','')\nopen(p,'w').write(s)\nEOF",
     [(f'{T}/file.txt', af.REMOVED)]),
    ('rx.subn(lambda m: ... M[m.group(2)], s) with a compiled rx: the values of M are the new text', af.python_writes,
     "python3 - <<'EOF'\nimport re\nM={'old-dir':'agent-editor/build'}\nrx=re.compile(r'(~)/(old-dir)')\n"
     "for f in ['file.txt']:\n    s=open(f).read(); t,n=rx.subn(lambda m:m.group(1)+'/'+M[m.group(2)],s); open(f,'w').write(t)\nEOF",
     [(f'{T}/file.txt', '\u0001agent-editor/build')]),
    ('highlight check: recorded text found in the file is fine', lambda c, t: highlight(t, 'hello world text'), '', []),
    ('highlight check: a file whose texts are all elsewhere has no highlight', lambda c, t: highlight(t, 'text from another file'), '',
     [f'{T}/note.md']),
    ('highlight check: a scripted write with no text has no highlight', lambda c, t: highlight(t, None), '',
     [f'{T}/note.md']),
    ('highlight check: a file under SKIP_PREFIXES is not checked', lambda c, t: skipped(t), '', []),
    ('highlight check: an old command is not checked', lambda c, t: highlight(t, 'text from another file', age=4000), '', []),
    # `kill $(pgrep -f ...)` killed the command's own shell before its `sed -i` ran: the
    # file kept its old text and was flagged as written with no highlight.
    ('highlight check: a file not changed while the command ran is not checked',
     lambda c, t: highlight(t, 'text from another file', mtime=500), '', []),
    ('highlight check: a sed -i whose pattern matched nothing is not flagged',
     lambda c, t: [p for p, _ in af.highlight_candidates({'id': 'x', 'when': 1000, 'texts': [(f'{t}/note.md', 'text from another file')],
                                                           'scripted': set(), 'sed_only': {f'{t}/note.md'}}, {f'{t}/note.md': 'x'}, now=1000)], '', []),
    ('highlight check: a script-computed file (no recorded text) is read back, so it has a highlight',
     lambda c, t: (os.utime(f'{t}/note.md', (1000, 1000)), [p for p in [f'{t}/note.md'] if not af.has_highlight(p, [af.read_back(p, 999, 1001) or af.WHOLE])])[1], '', []),
    ('highlight check: a file changed while the command ran is still checked',
     lambda c, t: highlight(t, 'text from another file', mtime=1000), '', [f'{T}/note.md']),
    ('d[key] = value marks the lines with the new value', af.python_writes,
     f"python3 - <<'EOF'\nimport json\np='data.json'; d=json.load(open(p)); d['version']='0.2.3'\nopen(p,'w').write(json.dumps(d))\nEOF",
     [(f'{T}/data.json', '\u00010.2.3'), (f'{T}/data.json', af.REWRITTEN)]),
    ('sed escapes are not part of the text written', af.sed_writes,
     f"sed -i 's/old\\\\.site/new\\\\.site/' {T}/file.txt", [(f'{T}/file.txt', 'new\\.site')]),
    ('sed -i with several substitutions and files records each replacement in each file', af.sed_writes,
     f"sed -i 's/\"old\"/\"new\"/; s/old\\\\.view/new.view/g' {T}/a.json {T}/b.js",
     [(f'{T}/a.json', '"new"'), (f'{T}/a.json', 'new.view'), (f'{T}/b.js', '"new"'), (f'{T}/b.js', 'new.view')]),
    ('unquoted heredoc drops the backslash in \\` and \\$; a quoted one keeps it', af.heredoc_writes,
     f"cat >> {T}/a.md <<EOF\n- Missed: \\`x\\` \\$S\nEOF\ncat >> {T}/b.md <<'EOF'\n- Kept: \\`y\\`\nEOF",
     [(f'{T}/a.md', '- Missed: `x` $S'), (f'{T}/b.md', '- Kept: \\`y\\`')]),
    ('list.append({...}) before json.dump marks the values added', af.python_writes,
     f"python3 - <<'EOF'\nimport json\np='data.json'; d=json.load(open(p))\nd['cmds'].append({{'command': 'agentFiles.insertPath'}})\nopen(p,'w').write(json.dumps(d))\nEOF",
     [(f'{T}/data.json', '\u0001agentFiles.insertPath'), (f'{T}/data.json', af.REWRITTEN)]),
    ('list.append({"k": name}) before json.dump marks the text the name holds', af.python_writes,
     f"python3 -I - <<'EOF'\nimport json\np='data.json'; d=json.load(open(p))\ns='/x/agent-files-bold.js'\nif not any(e['src']==s for e in d['r']): d['r'].append({{'src':s}})\njson.dump(d,open(p,'w'),indent=2)\nEOF",
     [(f'{T}/data.json', '\u0001/x/agent-files-bold.js'), (f'{T}/data.json', af.REWRITTEN)]),
    ('keys.remove(x) before json.dumps marks the file as having text removed', af.python_writes,
     f"python3 - <<'EOF'\nimport json\nm=json.load(open('manifest.json'))\nm['settings']['keys'].remove('permissions')\nopen('manifest.json','w').write(json.dumps(m))\nEOF",
     [(f'{T}/manifest.json', af.REMOVED), (f'{T}/manifest.json', af.REWRITTEN)]),
    ('h[key] = 3 before json.dumps marks the number as the new value', af.python_writes,
     f"python3 - <<'EOF'\nimport json\np='hooks.json'; d=json.load(open(p))\nfor h in d['hooks']:\n    h['timeout']=3\nopen(p,'w').write(json.dumps(d,indent=4))\nEOF",
     [(f'{T}/hooks.json', '\u0001' + '3'), (f'{T}/hooks.json', af.REWRITTEN)]),
    ('git config --get --file F only reads the setting', af.mentioned_files,
     f'git config --get include.path --file {T}/file.txt', []),
    ('> FILE is a redirect target; >> and 2> are not', af.redirect_targets,
     f'printf x > {T}/new.txt && echo y >> {T}/file.txt; ls 2> {T}/err.txt; cat a > /dev/null', [f'{T}/new.txt']),
    ('a > write unchanged since the command is read back as the text written', lambda c, t: af.snapshot(
        {'id': 'x', 'when': os.stat(f'{t}/note.md').st_mtime, 'redirected': [f'{t}/note.md']}, {f'{t}/note.md': 'x'},
        os.stat(f'{t}/note.md').st_mtime), '',
     [(f'{T}/note.md', '# Note\nhello world text\n')]),
    ('a > write changed later is not read back', lambda c, t: af.snapshot(
        {'id': 'x', 'when': 0, 'redirected': [f'{t}/note.md']}, {f'{t}/note.md': 'x'}, 1), '', []),
    ('python -m py_compile X only reads X', af.mentioned_files,
     f'python3 -m py_compile {T}/script && echo ok', []),
    ('chmod +x X; ln -sf X LINK does not flag X', af.mentioned_files,
     f'chmod +x {T}/script; ln -sf {T}/script {T}/file.txt', [f'{T}/file.txt']),
    ('cd DIR; rep = [(a, b)]; for a, b in rep: replace into an extensionless file', af.python_writes,
     f"cd {T} && python3 - <<'EOF'\np='script'; s=open(p).read()\nrep=[\n('x', 'named list new text'),\n]\n"
     f"for a,b in rep:\n    s=s.replace(a,b)\nopen(p,'w').write(s)\nEOF",
     [(f'{T}/script', 'named list new text')]),
    ('p = a; replace; p = extensionless path; replace: the second text goes to the second file', af.python_writes,
     f"cd {T} && python3 - <<'EOF'\np='bin/one'; s=open(p).read()\ns=s.replace('x','first file new text')\n"
     f"open(p,'w').write(s)\np='bin/script'; s=open(p).read()\ns=s.replace('y','second file new text')\n"
     f"open(p,'w').write(s)\nEOF",
     [(f'{T}/bin/one', 'first file new text'), (f'{T}/bin/script', 'second file new text')]),
    ('re.sub(pattern, fn, s) records the literal text fn returns', af.python_writes,
     f"cd {T} && python3 - <<'EOF'\nimport re\np='note.md'; s=open(p).read()\ndef shorten(m):\n"
     f"    return f\"{{m.group(1)}} under x\\n\\nUnchanged lines removed.\\n\"\n"
     f"s = re.sub(r'(# N)ote', shorten, s)\nopen(p,'w').write(s)\nEOF",
     [(f'{T}/note.md', ' under x\n\nUnchanged lines removed.\n')]),
    ('re.sub(pat, "talking", s) renaming a word under 8 characters records a word mark', af.python_writes,
     f"cd {T} && python3 - <<'EOF'\nimport re\np='note.md'; s=open(p).read()\ns=re.sub(r'\\bshown\\b','talking',s)\nopen(p,'w').write(s)\nEOF",
     [(f'{T}/note.md', 'talking'), (f'{T}/note.md', '\u0001talking')]),
    ('re.sub(pat, r"\\1 fixed part", s) with a group put back records the fixed part as a mark', af.python_writes,
     f"cd {T} && python3 - <<'EOF'\nimport re\np='note.md'; s=open(p).read()\ns=re.sub(r'(\\w+: 1,)',r'\\1 \"scope\": \"machine\",',s)\nopen(p,'w').write(s)\nEOF",
     [(f'{T}/note.md', '\\1 "scope": "machine",'), (f'{T}/note.md', '\u0001"scope": "machine",')]),
    ('s.replace(statement, ";") putting one character where a statement was records a cut', af.python_writes,
     f"cd {T} && python3 - <<'EOF'\np='note.md'; s=open(p).read()\ns=s.replace(\".then(() => dbg('moved')); // DEBUG-DROP\",\";\")\nopen(p,'w').write(s)\nEOF",
     [(f'{T}/note.md', ';'), (f'{T}/note.md', af.REMOVED)]),
    ('the program a command runs is found behind time and assignments', af.programs_run,
     f'X=1 time python3 {T}/script --flag && nohup bash {T}/file.txt', [f'{T}/script', f'{T}/file.txt']),
    ('a script run after do in a for loop is a program run', af.programs_run,
     f'for s in a b; do python3 {T}/script plan $s; done', [f'{T}/script']),
    ('git diff --stat FILE only prints, it is not a write', af.mentioned_files,
     f'git diff --stat {T}/file.txt', []),
    ('b=$(stat FILE) only reads FILE: the stat inside the substitution is metadata, not a write', af.mentioned_files,
     f'for i in 1 2; do b=$(stat -c %Y {T}/file.txt 2>/dev/null); echo x; done', []),
    ('git checkout -- FILE puts back the committed text, it is not a write', af.mentioned_files,
     f'git checkout -q -- {T}/file.txt', []),
    ('git reset -q TREE -- FILE only updates the index, it is not a write', af.mentioned_files,
     f'git reset -q origin/main -- {T}/file.txt', []),
    ('git reset --hard FILE still flags FILE', af.mentioned_files,
     f'git reset --hard {T}/file.txt', [f'{T}/file.txt']),
    ('jev_run.py PLAYBOOK --param out=FILE writes FILE (the playbook saves the image there)', af.argv_writes,
     f'D={T}/shots; timeout 500 python3 jev_run.py chatgpt-image-ref --param "prompt=$(cat $D/p.txt)" --param "out=$D/g.png" > $D/run.log 2>&1',
     [f'{T}/shots/g.png']),
    ('bun FILE out writes the argument its script passes to Bun.write', af.argv_writes,
     f'cd {T} && ~/.bun/bin/bun crowns.ts /mnt/x/crown.svg', ['/mnt/x/crown.svg']),
    ('node script destructuring process.argv writes its out argument', af.argv_writes,
     f'cd {T} && /usr/bin/time -f "%es" node world.cjs garden /mnt/x/garden.splat.js 2>&1 | cut -c1-400', ['/mnt/x/garden.splat.js']),
    ('sh -n FILE only checks the syntax, it is not a write', af.mentioned_files,
     f'sh -n {T}/file.txt && echo ok', []),
    ('node --check FILE only parses FILE, it is not a write', af.mentioned_files,
     f'node --check {T}/file.txt && echo ok', []),
    ('sha256sum FILE only reads FILE, it is not a write', af.mentioned_files,
     f'sha256sum {T}/file.txt | cut -d" " -f1', []),
    ('/usr/bin/time -f FMT sh FILE runs FILE, it does not write it', af.programs_run,
     f'/usr/bin/time -f "%e s" sh {T}/file.txt', [f'{T}/file.txt']),
    ('python3 -I FILE runs FILE, it does not write it', af.programs_run,
     f'python3 -I {T}/file.txt', [f'{T}/file.txt']),
    ('readlink only reads the path it names', af.mentioned_files, f'readlink {T}/file.txt', []),
    ('a script names its own paths in its source', lambda c, t: [p for p in af.program_paths(f'{t}/prog.py') if p.startswith(t)], '',
     [T, f'{T}/state', f'{T}/state/log']),
    ('the script a command runs is not a missed write', lambda c, t: af.missed_writes(
        {'command': f'time python3 {t}/script', 'cwd': t, 'claimed': set(), 'when': 0}, 10**10), '', []),
    ('a file a sibling command of the same call wrote is not a missed write of the reader', lambda c, t: af.missed_writes(
        {'command': f'python3 measure.py {t}/file.txt', 'cwd': t, 'claimed': set(), 'when': 0}, 10**10,
        af.siblings([{'id': 'x', 'claimed': {f'{t}/file.txt'}}, {'id': 'x', 'claimed': set()}, {'id': 'y', 'claimed': set()}],
                    {'id': 'x', 'claimed': set()})), '', []),
    ('each written text keeps its time, through a copy too', lambda c, t: text_times(t), '', [('a', [5, 3]), ('b', [5, 3])]),
    ('an agent with two chats takes the color of the chat that ran last', lambda c, t: agent_color(t), '', 'cherry'),
    ('a copy and its copy back, made 40 times, carry each text once', lambda c, t: copied_back(t), '',
     [(f'{T}/a', ['x']), (f'{T}/a.bak', ['x'])]),
    ('an item handled with agent-files resolved is not queued again by a rebuild', lambda c, t: resolved_stays(t), '', [1, 0]),
    ('the offset after reading is the bytes read, not a time', lambda c, t: offset_after_run(t), '', [True]),
    ('a path-shaped value inserted into JSON does not move its text to another file', af.python_writes,
     f"cd {T} && python3 - <<'EOF'\nimport json\np='pkg.json'; d=json.load(open(p))\n"
     f"d['colors'].insert(0, {{'id': 'agentFiles.flash'}})\nopen(p,'w').write(json.dumps(d)+'\\n')\nEOF",
     [(f'{T}/pkg.json', '\u0001agentFiles.flash'), (f'{T}/pkg.json', af.REWRITTEN)]),
    ('lines[i] = text then join and write records the replaced line', af.python_writes,
     f"cd {T} && python3 - <<'EOF'\nlines=open('note.md').read().split('\\n')\nfor i,l in enumerate(lines):\n"
     f"    if l.startswith('hello'):\n        lines[i]=\"- **worked**: the chat's turns\"\nopen('note.md','w').write('\\n'.join(lines))\nEOF",
     [(f'{T}/note.md', "- **worked**: the chat's turns")]),
    ('lines.insert(i, text) then writelines records the inserted line', af.python_writes,
     f"cd {T} && python3 - <<'EOF'\np='file.txt'; s=open(p).read(); open(p,'w').write(s.replace('a','first file text'))\n"
     f"p='note.md'; s=open(p).read().splitlines(True)\ni=[n for n,l in enumerate(s) if l.startswith('| x')][0]\n"
     f"s.insert(i+1,'| inserted table row |\\n')\nopen(p,'w').writelines(s)\nEOF",
     [(f'{T}/file.txt', 'first file text'), (f'{T}/note.md', '| inserted table row |\n')]),
    ("open(p, 'a').write('''text''') records the text appended", af.python_writes,
     f"cd {T} && python3 - <<'EOF'\np='file.txt'; s=open(p).read(); open(p,'w').write(s.replace('a','first file text'))\n"
     f"open('note.md','a').write(\"\"\"  .tests b {{ color: red; }}\\n\"\"\")\nEOF",
     [(f'{T}/file.txt', 'first file text'), (f'{T}/note.md', '  .tests b { color: red; }\n')]),
    ('rm -f FILE only deletes FILE, it does not flag it as a missed write', af.mentioned_files, f'rm -f {T}/file.txt', []),
    ('sed -n only prints the file it names', af.mentioned_files, f'sed -n 2,5p {T}/file.txt', []),
    ('agent-files resolved ID PATH does not write PATH', af.mentioned_files,
     f'agent-files resolved toolu_x "{T}/note.md" 2>&1; agent-files check | head -3', []),
    ('sed -i names the file it writes', af.mentioned_files, f'sed -i s/a/b/ {T}/file.txt', [f'{T}/file.txt']),
    ("another chat's pin and state files are not this agent's", lambda c, t: others(t), '', ['pins/8804', 'state/8804']),
    ('node FILE in out writes the argument its script writes (process.argv / sys.argv)', af.argv_writes,
     f'S={T} && cd {T} && node $S/harness.js in.json /mnt/x/out.html && python3 argv.py a.txt b.txt',
     ['/mnt/x/out.html', f'{T}/b.txt']),
    ('remote-bridge get PEER:FILE saves FILE under ~/.remote-bridge/received/PEER', af.shell_targets,
     'remote-bridge get mmh:setup.tgz 2>&1; remote-bridge get mmh:b.txt /x/dir',
     [af.os.path.expanduser('~/.remote-bridge/received/mmh/setup.tgz'), '/x/dir/b.txt']),
    ('cp SRC DST names only DST, not the file it copies from', af.mentioned_files,
     f'cp {T}/note.md {T}/file.txt 2>/dev/null; mv {T}/script {T}/file.txt', [f'{T}/file.txt']),
    ("text built from a file the script reads goes to the file it writes (s = open(SRC).read(); open(DST, 'w'))", af.python_writes,
     f"cd {T} && python3 - <<'EOF'\ns=open('note.md').read()\ns=s[:3]+'''Cross-project memory lives here.\\n'''+s[5:]\nopen('out/file.txt','w').write(s)\nEOF",
     [(f'{T}/out/file.txt', 'Cross-project memory lives here.\n')]),
    ("new = open('/abs/SRC').read().rstrip().split('\\n\\n')[-1] spliced into a file records that paragraph", af.python_writes,
     f"cd {T} && python3 - <<'EOF'\np='README.md'; s=open(p).read()\nnew=open('{T}/src.md').read().rstrip().split('\\n\\n')[-1]\ni=s.index('Old'); j=s.index('\\n', i)\ns=s[:i]+new+s[j:]; open(p,'w').write(s)\nEOF",
     [(f'{T}/README.md', 'Last paragraph of the source file.')]),
    ("new = open('/abs/FIFO').read() is not read (it would block the run): no text, no hang", af.python_writes,
     f"cd {T} && python3 - <<'EOF'\np='README.md'; s=open(p).read()\nnew=open('{T}/fifo').read()\ns=s.replace('Old', new); open(p,'w').write(s)\nEOF",
     []),
    ('a script catches an invalid source-text split without crashing the index', af.python_writes,
     f"cd {T} && python3 - <<'EOF'\np='README.md'; s=open(p).read()\ntry:\n    new=open('{T}/src.md').read().split('')\nexcept ValueError:\n    new='fallback replacement text'\ns=s.replace('Old', new); open(p,'w').write(s)\nEOF",
     [(f'{T}/README.md', 'fallback replacement text')]),
    ('invalid source-text method types are skipped', af.python_writes,
     f"cd {T} && python3 - <<'EOF'\np='README.md'; s=open(p).read()\nnew=open('{T}/src.md').read().rstrip(7)\ns=s.replace('Old', new); open(p,'w').write(s)\nEOF",
     []),
    ('source-text keyword arguments are skipped rather than silently ignored', af.python_writes,
     f"cd {T} && python3 - <<'EOF'\np='README.md'; s=open(p).read()\nnew=open('{T}/src.md').read().splitlines(keepends=True)[-1]\ns=s.replace('Old', new); open(p,'w').write(s)\nEOF",
     []),
    ("open(p, 'w').write(s[:i]) only cuts text: REMOVED mark", af.python_writes,
     f"cd {T} && python3 - <<'EOF'\np=open('.profile').read()\ni=p.index('# Created')\nopen('.profile','w').write(p[:i].rstrip('\\n')+'\\n')\nEOF",
     [(f'{T}/.profile', af.REMOVED)]),
    ("re.subn(pat, lambda m: next(it), s) with it = iter([b1, b2]) records both texts", af.python_writes,
     f"cd {T} && python3 - <<'EOF'\np='a.py';s=open(p).read()\nimport re\nb1=\'\'\'first merged block text\\n\'\'\'\nb2=\'\'\'second merged block text\\n\'\'\'\nit=iter([b1,b2])\ns,n=re.subn(r'<<<<<<< .*?\\n(.*?)=======\\n(.*?)>>>>>>> .*?\\n',lambda m:next(it),s,flags=re.S)\nopen(p,'w').write(s)\nEOF",
     [(f'{T}/a.py', 'first merged block text\n\nsecond merged block text\n')]),
    ("s.replace('<<<<<<< HEAD\\n', '') only removes marker lines: REMOVED mark", af.python_writes,
     f"cd {T} && python3 - <<'EOF'\np='.gitignore';s=open(p).read()\ns=s.replace('<<<<<<< HEAD\\n','').replace('=======\\n','\\n')\nopen(p,'w').write(s)\nEOF",
     [(f'{T}/.gitignore', af.REMOVED), (f'{T}/.gitignore', af.REMOVED)]),
    ("chained s.replace(multi-line, '') on a toml removes a table header: REMOVED mark, no new text", af.python_writes,
     f"cd {T} && python3 - <<'EOF'\np='c.toml'; s=open(p).read()\ns=s.replace('[mcp]\\nflag = true\\n\\n','').replace('[mcp]\\nflag = true\\n','')\nopen(p,'w').write(s)\nEOF",
     [(f'{T}/c.toml', af.REMOVED), (f'{T}/c.toml', af.REMOVED)]),
    ('python3 FILE writes an argument it first binds to a name (out = sys.argv[2])', af.argv_writes,
     f'D=/mnt/x/guide; cd {T} && python3 build.py "$D" "$D/index.html" "Title"', ['/mnt/x/guide/index.html']),
    ('python3 -I FILE writes its argument: the isolation flag does not hide the script', af.argv_writes,
     f'S={T}; python3 -I $S/rep.py /mnt/x/SKILL.md $S/p.py', ['/mnt/x/SKILL.md']),
    ('python3 FILE writes an argument bound by a slice unpack (ext, data, cfg, out, theme = sys.argv[1:6])', af.argv_writes,
     f'S={T}; python3 -I $S/slice.py e d c /mnt/x/mock.html t', ['/mnt/x/mock.html']),
    ('uv run -q --with pillow python3 FILE in out.png writes out.png (PIL .save(dst), dst = sys.argv[2])', af.argv_writes,
     f'cd {T} && ~/.local/bin/uv run -q --with pillow --with numpy python3 cutout.py in.jpg out/cut.png --shadow 4,7', [f'{T}/out/cut.png']),
    ('python3 FILE calls a helper that opens its first argument for writing: each literal path it gets is written', af.argv_writes,
     f'cd {T} && python3 -I {T}/edit2.py', [f'{T}/box/install.py', f'{T}/box/root.sh']),
]


def offset_after_run(t):
    # The chat writes a script and runs it: the offset returned must be the transcript's
    # size. A finish time stored there once sent every run back to byte 0.
    import json as j
    path, script = f'{t}/session.jsonl', f'{t}/prog.py'
    lines = [
        {'type': 'assistant', 'timestamp': '2026-10-30T10:00:00Z', 'cwd': t,
         'message': {'content': [{'type': 'tool_use', 'id': 'w', 'name': 'Write', 'input': {'file_path': script, 'content': 'x'}}]}},
        {'type': 'assistant', 'timestamp': '2026-10-30T10:00:01Z', 'cwd': t,
         'message': {'content': [{'type': 'tool_use', 'id': 'r', 'name': 'Bash', 'input': {'command': f'python3 {script}'}}]}},
        {'type': 'user', 'timestamp': '2026-10-30T10:00:02Z',
         'message': {'content': [{'type': 'tool_result', 'tool_use_id': 'r', 'content': 'ok'}]}},
    ]
    with open(path, 'w') as f:
        f.write(''.join(j.dumps(l) + '\n' for l in lines))
    return [af.touched(path, 0, {script})[1] == os.path.getsize(path)]


def copied_back(t):
    # `cp a a.bak; cp a.bak a` repeated once doubled every text list per pass (11 GB, WSL crashed).
    af.STATE = os.path.join(t, 'state')
    os.makedirs(af.STATE, exist_ok=True)
    pairs = [[f'{t}/a', f'{t}/a.bak'], [f'{t}/a.bak', f'{t}/a']] * 40
    with open(os.path.join(af.STATE, 'copyback.json'), 'w') as f:
        af.json.dump({'offsets': {}, 'paths': {}, 'texts': {f'{t}/a': ['x']}, 'copies': pairs}, f)
    return list(af.session_paths('copyback')[2].items())


def text_times(t):
    # Each text keeps when it was written, and a copied file's texts keep that time. A chat
    # read before times were kept falls back to its first write to the file.
    af.STATE = os.path.join(t, 'state_times')
    os.makedirs(af.STATE, exist_ok=True)
    with open(os.path.join(af.STATE, 'times.json'), 'w') as f:
        af.json.dump({'offsets': {}, 'paths': {f'{t}/a': 9}, 'first': {f'{t}/a': 3}, 'texts': {f'{t}/a': ['x', 'y']},
                      'whens': {f'{t}/a': [5]}, 'copies': [[f'{t}/a', f'{t}/b']]}, f)
    return sorted((os.path.basename(p), w) for p, w in af.session_paths('times')[4].items())


def agent_color(t):
    # Two chats pinned under one name: the agent's color is the pin of the chat that ran last.
    old, new = f'{t}/c-old.json', f'{t}/c-new.json'
    for f, when in ((old, 1000), (new, 2000)):
        open(f, 'w').close()
        os.utime(f, (when, when))
    keep = af.transcripts_of
    af.transcripts_of = lambda s: []
    try:
        return af.current_chat([('0-old', old, {'color': 'steel'}), ('1-new', new, {'color': 'cherry'})])[2]['color']
    finally:
        af.transcripts_of = keep


def resolved_stays(t):
    # An item handled with `agent-files resolved` came back on the next rebuild (same command, same id).
    af.STATE = os.path.join(t, 'state_resolved')
    af.ANOMALIES = os.path.join(af.STATE, 'anomalies.json')
    os.makedirs(af.STATE, exist_ok=True)
    item = {'id': 'toolu_r', 'path': f'{t}/r.md', 'when': 0, 'cwd': t, 'command': 'python3 -I $S/rep.py'}
    af.report_missed('s', [item])
    first = len(af.json.load(open(af.ANOMALIES)))
    argv, sys.argv = sys.argv, ['agent-files', 'resolved', 'toolu_r', f'{T}/r.md']
    try:
        af.main()
    finally:
        sys.argv = argv
    af.report_missed('s', [item])
    return [first, len(af.json.load(open(af.ANOMALIES)))]


def others(t):
    # Pin and state files of another chat, this chat's own, a state file that is no chat's, and a
    # chat-id name in some other folder: only the first two are left out of this agent's list.
    other, mine = '8804393b-f228-4147-ab7c-0d8130f0f40f', 'aaaaaaaa-0000-0000-0000-000000000000'
    paths = {'pins/8804': f'{af.PINS}/{other}.json', 'state/8804': f'{af.STATE}/{other}.json',
             'pins/mine': f'{af.PINS}/{mine}.json', 'state/anomalies': f'{af.STATE}/anomalies.json', 'tmp/8804': f'{t}/{other}.json'}
    return [k for k, p in paths.items() if af.other_chats_file(p, {mine})]


def codex(t, batches, spaced=False):
    """Codex rollout lines written in batches, each read by its own touched() run from the
    last offset (as the index does): the paths and texts it credits."""
    import json as j
    path, offset, got = f'{t}/rollout-x.jsonl', 0, []
    open(path, 'w').close()
    for lines in batches:
        with open(path, 'a') as f:
            f.write(''.join(j.dumps(l, separators=(', ', ': ') if spaced else (',', ':')) + '\n' for l in lines))
        out, offset, *_ = af.touched(path, offset)
        got += [p if text is None else f'{p} :: {text}' for p, _, text in out
                if text is None or not text.startswith('\u0002')]
    return got


def cx(kind, when, **payload):
    return {'timestamp': f'2026-11-01T05:00:{when:02}Z', 'type': kind, 'payload': payload}


def code_mode(js, when=1):
    return [cx('response_item', when, type='custom_tool_call', name='exec', call_id=f'c{when}', input=js),
            cx('response_item', when + 1, type='custom_tool_call_output', call_id=f'c{when}',
               output=[{'type': 'input_text', 'text': 'Script completed'}])]


def codex_cases(t):
    meta = [cx('session_meta', 0, id='x', cwd=f'{t}/cx'), cx('turn_context', 0, cwd=f'{t}/cx')]
    os.makedirs(f'{t}/cx', exist_ok=True)
    with open(f'{t}/cx/old.txt', 'w') as f:
        f.write('old\n')
    patch = '*** Begin Patch\\n*** Add File: new.txt\\n+made by codex\\n*** End Patch'
    return [
        ('codex code mode: apply_patch and exec_command with workdir, in Promise.allSettled',
         lambda c, t: codex(t, [meta + code_mode(
             f'await Promise.allSettled([tools.apply_patch("{patch}"), '
             f'tools.exec_command({{cmd:"echo x > b.txt", workdir:"{t}/cx/sub"}})]);')]), '',
         [f'{t}/cx/new.txt', f'{t}/cx/new.txt :: made by codex', f'{t}/cx/sub/b.txt']),
        ('codex code mode: a call inside a string, comment or template is not run, a computed one is skipped',
         lambda c, t: codex(t, [meta + code_mode(
             'text("tools.exec_command({cmd:\\"touch s.txt\\"})"); // tools.exec_command({cmd:"touch c.txt"})\n'
             '/* tools.apply_patch("x") */ const m = `tools.exec_command({cmd:"touch m.txt"}) ${a}`;\n'
             'tools.exec_command({cmd:"touch " + name}); tools.exec_command({cmd:"touch p.txt" + more});')]), '', []),
        ('codex: a relative command in a later run keeps the turn folder, not HOME',
         lambda c, t: codex(t, [meta, code_mode('tools.exec_command({cmd:"echo x > later.txt"})', 5)]), '',
         [f'{t}/cx/later.txt']),
        ('codex: a raw apply_patch that exited non-zero credits nothing, even to an existing file',
         lambda c, t: codex(t, [meta + [
             cx('response_item', 1, type='function_call', name='apply_patch', call_id='f1', arguments=j_dumps(
                 {'input': '*** Begin Patch\n*** Update File: old.txt\n@@\n-old\n+new line\n*** End Patch'})),
             cx('response_item', 2, type='function_call_output', call_id='f1',
                output='{"output":"error: hunk failed","metadata":{"exit_code":1}}')]]), '', []),
        ('codex: a raw shell call (argv list, workdir) and spaced JSON are read', lambda c, t: codex(t, [meta + [
             cx('response_item', 1, type='function_call', name='shell', call_id='f2',
                arguments=j_dumps({'command': ['bash', '-lc', 'echo x > raw.txt'], 'workdir': f'{t}/cx/w'}))]], spaced=True), '',
         [f'{t}/cx/w/raw.txt']),
        ('codex: a turn_context line over 64 KB with a long message after it: the later run still finds the folder',
         lambda c, t: codex(t, [[cx('session_meta', 0, id='x', cwd=f'{t}/other'),
                                 cx('turn_context', 0, cwd=f'{t}/cx', instructions='i' * 200000),
                                 cx('response_item', 0, type='message', content='m' * 150000)],
                                code_mode('tools.exec_command({cmd:"echo x > long.txt"})', 5)]), '',
         [f'{t}/cx/long.txt']),
        ('codex: a patch built at run time is credited from the completed FileChange record',
         lambda c, t: codex(t, [meta + code_mode('const p = make(); tools.apply_patch(p);') + [
             cx('event_msg', 3, type='item_completed', item={'type': 'FileChange', 'id': 'e1', 'status': 'completed', 'changes': {
                 f'{t}/cx/built.txt': {'type': 'add', 'content': 'built at run time\n'},
                 f'{t}/cx/old.txt': {'type': 'update', 'unified_diff': '@@ -1 +1 @@\n-old\n+new\n', 'move_path': f'{t}/cx/moved.txt'}}})]]), '',
         [f'{t}/cx/built.txt', f'{t}/cx/built.txt :: built at run time', f'{t}/cx/moved.txt',
          f'{t}/cx/moved.txt', f'{t}/cx/moved.txt :: new']),
        ('codex: a FileChange that failed or was declined credits nothing',
         lambda c, t: codex(t, [meta + [cx('event_msg', 3, type='item_completed', item={'type': 'FileChange', 'id': 'e2', 'status': 'failed',
             'changes': {f'{t}/cx/old.txt': {'type': 'update', 'unified_diff': '+nope\n'}}})]]), '', []),
        ('codex: delete and move in one patch (the mv names a.txt; it is removed later)', lambda c, t: codex(t, [meta + code_mode(
             'tools.apply_patch("*** Begin Patch\\n*** Delete File: gone.txt\\n*** Update File: a.txt\\n*** Move to: b.txt\\n@@\\n+moved\\n*** End Patch")')]), '',
         [f'{t}/cx/a.txt', f'{t}/cx/b.txt', f'{t}/cx/b.txt', f'{t}/cx/b.txt :: moved']),
    ]


def j_dumps(value):
    import json as j
    return j.dumps(value)


CASES += codex_cases(T)

def mkdir_existing(t):
    """`mkdir -p OLD NEW` where OLD existed before the command: only NEW is the chat's
    (a folder born while the command ran), not OLD, even when the chat later writes in it."""
    import json as j
    os.makedirs(f'{t}/mk/old', exist_ok=True)
    time.sleep(af.SLACK + 1.5)                    # OLD is born well before the command
    start = time.time()
    os.makedirs(f'{t}/mk/new', exist_ok=True)     # what the command made
    open(f'{t}/mk/old/lock', 'w').close()         # and a file it put in OLD (changes OLD's ctime)
    stamp = lambda s: time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(s))
    path = f'{t}/mk/session.jsonl'
    lines = [
        {'type': 'assistant', 'timestamp': stamp(start), 'cwd': t,
         'message': {'content': [{'type': 'tool_use', 'id': 'm', 'name': 'Bash',
                                  'input': {'command': f'mkdir -p {t}/mk/old {t}/mk/new && touch {t}/mk/old/lock'}}]}},
        # As Claude Code writes it: the result's timestamp after its tool_use_id.
        {'type': 'user', 'message': {'content': [{'type': 'tool_result', 'tool_use_id': 'm', 'content': ''}]},
         'timestamp': stamp(start + 1)},
    ]
    with open(path, 'w') as f:
        f.write(''.join(j.dumps(l, separators=(',', ':')) + '\n' for l in lines))
    return sorted({os.path.relpath(p, t) for p, _, _ in af.touched(path, 0)[0] if p.startswith(f'{t}/mk/') and 'session' not in p})


CASES += [('mkdir -p on a folder that already existed credits nothing; a folder it made is credited',
           lambda c, t: mkdir_existing(t), '', ['mk/new'])]

def fork_leaves(t):
    """A chat read with a fork's rollout, then without it (the fork got its own pin): the
    fork's paths leave the chat."""
    import json as j
    state, saved = f'{t}/forkstate', (af.STATE, af.transcripts_of)
    os.makedirs(state, exist_ok=True)
    os.makedirs(f'{t}/fk', exist_ok=True)
    files = {}
    for name in ('parent', 'fork'):
        files[name] = f'{t}/fk/rollout-{name}.jsonl'
        with open(files[name], 'w') as f:
            for line in [cx('session_meta', 0, id=name, cwd=f'{t}/fk')] + code_mode(f'tools.exec_command({{cmd:"echo x > {name}.txt"}})'):
                f.write(j.dumps(line) + '\n')
    af.STATE, got = state, []
    try:
        for listed in ([files['parent'], files['fork']], [files['parent']]):
            af.transcripts_of = lambda session, listed=listed: listed
            got.append(','.join(sorted(os.path.basename(p) for p in af.session_paths('fk')[0])))
    finally:
        af.STATE, af.transcripts_of = saved
    return got


CASES += [("a Codex fork that gets its own pin takes its paths out of the parent chat", lambda c, t: fork_leaves(t), '',
           ['fork.txt,parent.txt', 'parent.txt'])]

def lock_cases(t):
    """Every indexing command shares the lock: with another run holding it, the run after a
    reply skips, filter waits and then answers (not "no agents"), and rebuild drops the saved
    progress only once it has the lock."""
    import subprocess
    state, out = f'{t}/lockstate', f'{t}/lockout'
    os.makedirs(state, exist_ok=True)
    os.makedirs(out, exist_ok=True)
    saved = dict(STATE=af.STATE, OUT=af.OUT, build=af.build, start_verify=af.start_verify, WALL_CAP=af.WALL_CAP)
    af.STATE, af.OUT, af.WALL_CAP = state, out, 5
    af.build, af.start_verify = (lambda force_days=(): {'agents': {'Ada v1': {'paths': []}}}), (lambda: None)
    def hold(seconds):
        p = subprocess.Popen([sys.executable, '-c', 'import fcntl,sys,time;f=open(sys.argv[1],"w");fcntl.flock(f,2);'
                              'print(1,flush=True);time.sleep(float(sys.argv[2]))', f'{state}/index.lock', str(seconds)],
                             stdout=subprocess.PIPE)
        p.stdout.readline()
        return p
    got = []
    try:
        h = hold(1.5)
        got.append(f'index while busy: {af.guarded_build()}')
        start, sys.argv = time.time(), ['agent-files', 'filter', 'Ada']
        af.main()
        got.append(f"filter waited: {time.time() - start >= 1} {open(f'{out}/filter.json').read()}")
        h.wait()
        # The holder looks for the progress file while the rebuild waits on it.
        open(f'{state}/chat.json', 'w').close()
        h = subprocess.Popen([sys.executable, '-c', 'import fcntl,os,sys,time;f=open(sys.argv[1]+"/index.lock","w");'
                              'fcntl.flock(f,2);print(1,flush=True);time.sleep(1);'
                              'print(os.path.exists(sys.argv[1]+"/chat.json"),flush=True)', state], stdout=subprocess.PIPE, text=True)
        h.stdout.readline()
        sys.argv = ['agent-files', 'rebuild']
        af.main()
        got.append(f"rebuild waiting keeps progress: {h.stdout.readline().strip()}")
        h.wait()
        got.append(f"rebuild after the lock drops it: {not os.path.exists(f'{state}/chat.json')}")
    finally:
        for k, v in saved.items():
            setattr(af, k, v)
    return got


CASES += [('every indexing command shares the lock (index skips, filter waits, rebuild drops progress under it)',
           lambda c, t: lock_cases(t), '',
           ['index while busy: None', "filter waited: True {\"agent\": \"Ada v1\"}", 'rebuild waiting keeps progress: True',
            'rebuild after the lock drops it: True'])]


CASES += [
    ('Path(out).write_text(p) with p = p[:i] + new text records the new text for out, not the file read', af.python_writes,
     f"python3 - <<'PY'\nfrom pathlib import Path\np=Path('{T}/note.md').read_text()\n"
     f"p=p[:p.index('x')] + \'\'\'for($i=0;$i -lt 25;$i++) {{ new capture }}\'\'\'\nPath('{T}/latency.ps1').write_text(p)\nPY",
     [(f'{T}/latency.ps1', 'for($i=0;$i -lt 25;$i++) { new capture }')]),
    ('Path(out).write_bytes(Path(src).read_bytes()) records the copied text for out', af.python_writes,
     f"python3 - <<'PY'\nfrom pathlib import Path\nPath('{T}/spec-copy.md').write_bytes(Path('{T}/src.md').read_bytes())\nPY",
     [(f'{T}/spec-copy.md', 'First.\n\nLast paragraph of the source file.\n')]),
]



def inline_python(body):
    return "python3 - <<'PY'\n" + body + "\nPY\n"


CASES += [
    ('helper taking (old, new) pairs records each new text for its file', af.python_writes,
     inline_python("def ed(f, pairs):\n    s=open(f).read()\n    for a,b in pairs:\n        s=s.replace(a,b)\n    open(f,'w').write(s)\ned('/destination/server.py',[('# old comment line','# password manager (optional)')])"),
     [('/destination/server.py', '# password manager (optional)')]),
    ('helper unpacking (old, new, *count) from each pair records the new text', af.python_writes,
     inline_python("def edit(p, pairs):\n    s=open(p).read()\n    for a,b,*n in pairs:\n        s=s.replace(a,b)\n    open(p,'w').write(s)\nedit('/destination/run.sh',[('old line one','new line number one'),('x','export PATH=/opt/bin',2)])"),
     [('/destination/run.sh', 'new line number one'), ('/destination/run.sh', 'export PATH=/opt/bin')]),
]

CASES += [
    ('joined Path.open keeps its directory', af.python_writes,
     inline_python("from pathlib import Path\nresult=Path('/destination')/'out.md'\nwith result.open('a') as f:\n f.write('new replacement text')"),
     [('/destination/out.md', 'new replacement text')]),
    ('reused with handle keeps each write in its own file', af.python_writes,
     inline_python("with open('/destination/first.md','a') as f:\n f.write('first replacement text')\nwith open('/destination/second.md','a') as f:\n f.write('second replacement text')"),
     [('/destination/first.md', 'first replacement text'), ('/destination/second.md', 'second replacement text')]),
    ('reassigned Path resolves at each with block', af.python_writes,
     inline_python("from pathlib import Path\nresult=Path('/destination')/'first.md'\nwith result.open('a') as f:\n f.write('first replacement text')\nresult=Path('/destination')/'second.md'\nwith result.open('a') as f:\n f.write('second replacement text')"),
     [('/destination/first.md', 'first replacement text'), ('/destination/second.md', 'second replacement text')]),
    ('tuple loop paths preserve each row', af.python_bytes_written,
     inline_python("from pathlib import Path\nfor label,target in [('a','one'),('b','two')]:\n (Path('/destination')/f'{label}-{target}.png').write_bytes(b'x')"),
     ['/destination/a-one.png', '/destination/b-two.png']),
    ('repeated f-string variable has one value per iteration', af.python_bytes_written,
     inline_python("from pathlib import Path\nfor label in ['a','b']:\n (Path('/destination')/f'{label}-{label}.png').write_bytes(b'x')"),
     ['/destination/a-a.png', '/destination/b-b.png']),
    ('separate loops do not share bindings', af.python_bytes_written,
     inline_python("from pathlib import Path\nfor label in ['a']:\n (Path('/destination')/f'one-{label}.png').write_bytes(b'x')\nfor label in ['b']:\n (Path('/destination')/f'two-{label}.png').write_bytes(b'x')"),
     ['/destination/one-a.png', '/destination/two-b.png']),
    ('nested independent loops produce every combination', af.python_bytes_written,
     inline_python("from pathlib import Path\nfor label in ['a','b']:\n for target in ['one','two']:\n  (Path('/destination')/f'{label}-{target}.png').write_bytes(b'x')"),
     ['/destination/a-one.png', '/destination/a-two.png', '/destination/b-one.png', '/destination/b-two.png']),
    ('each Python heredoc uses its shell directory', af.python_bytes_written,
     "cd /first && " + inline_python("from pathlib import Path\nPath('one.png').write_bytes(b'x')") + "cd /second && " + inline_python("from pathlib import Path\nPath('two.png').write_bytes(b'x')"),
     ['/first/one.png', '/second/two.png']),
]


CASES += [
    ('Codex relative cd reaches Path.write_bytes once',
     lambda c, t: codex(t, [[cx('session_meta', 0, id='bytes-cd', cwd=t)] + code_mode(
         "tools.exec_command(" + j_dumps({'cmd': "cd sub && " + inline_python("from pathlib import Path\nPath('one.png').write_bytes(b'x')")}) + ")")]),
     '', [f'{T}/sub/one.png']),
]


CASES += [
    ('helper Path writes use loop values at the call', af.python_bytes_written,
     inline_python("from pathlib import Path\nroot=Path('/destination')\ndef capture(name):\n (root/f'{name}.png').write_bytes(b'x')\nfor label in ['a','b']:\n capture(label)"),
     ['/destination/a.png', '/destination/b.png']),
    ('helper parameter with same name as loop variable resolves at the call', af.python_bytes_written,
     inline_python("from pathlib import Path\ndef capture(label):\n (Path('/destination')/f'{label}.png').write_bytes(b'x')\nfor label in ['a','b']:\n capture(label)"),
     ['/destination/a.png', '/destination/b.png']),
]


CASES += [
    ('helper parameter does not take a different caller loop column', af.python_bytes_written,
     inline_python("from pathlib import Path\ndef capture(label):\n (Path('/destination')/f'{label}.png').write_bytes(b'x')\nfor label,target in [('a','one'),('b','two')]:\n capture(target)"),
     ['/destination/one.png', '/destination/two.png']),
    ('called helper keeps its local loop', af.python_bytes_written,
     inline_python("from pathlib import Path\ndef capture():\n for label in ['a','b']:\n  (Path('/destination')/f'{label}.png').write_bytes(b'x')\ncapture()"),
     ['/destination/a.png', '/destination/b.png']),
    ('caller and helper local loops combine after argument binding', af.python_bytes_written,
     inline_python("from pathlib import Path\ndef capture(label):\n for suffix in ['one','two']:\n  (Path('/destination')/f'{label}-{suffix}.png').write_bytes(b'x')\nfor label,target in [('a','x'),('b','y')]:\n capture(target)"),
     ['/destination/x-one.png', '/destination/x-two.png', '/destination/y-one.png', '/destination/y-two.png']),
]


CASES += [
    ('unused numeric helper argument does not discard Path writes', af.python_bytes_written,
     inline_python("from pathlib import Path\ndef capture(name,delay):\n (Path('/destination')/f'{name}.png').write_bytes(b'x')\ncapture('a',1.3)"),
     ['/destination/a.png']),
]

CASES += [
    ('for f in A B; do cp $S/$f $f claims A and B', af.shell_targets,
     f'S={T}/src; cd {T}/dir; for f in a.md sub/b.md; do cp $S/$f $f; cmp $S/$f $f || echo DIFF $f; done',
     [f'{T}/dir/a.md', f'{T}/dir/sub/b.md']),
]


CASES += [
    ('re.sub(pat, "", s) only removes text: REMOVED mark', af.python_writes,
     f"python3 - <<'PY'\nimport re\np='{T}/ext.js'; s=open(p).read()\ns2=re.sub(r'a.*?b', '', s)\nopen(p,'w').write(s2)\nPY",
     [(f'{T}/ext.js', af.REMOVED)]),
    ('names in a comparison do not move the file; += list of dicts before json.dump marks its values', af.python_writes,
     f"python3 - <<'PY'\nimport json\np='{T}/pkg.json'; d=json.load(open(p)); c=d['contributes']\n"
     f"c['commands']=[x for x in c['commands'] if x['command'] not in ('agentFiles.pick','agentFiles.clear')]\n"
     f"c['commands'] += [{{'command':'agentFiles.toggleExplorer','title':'Show Workspace Files'}}]\njson.dump(d,open(p,'w'))\nPY",
     [(f'{T}/pkg.json', k) for k in ('\x01commands', '\x01command', '\x01agentFiles.pick', '\x01agentFiles.clear',
                                    '\x01agentFiles.toggleExplorer', '\x01Show Workspace Files', af.REWRITTEN)]),
]

CASES += [
    ('python3 -I - "$R" with p = r + tail edits the files under the folder in $R', af.python_writes,
     f"R=\"{T}\"; python3 -I - \"$R\" <<'EOF'\nimport sys\nr=sys.argv[1]\np=r+'/plugin/x.py';t=open(p).read()\nopen(p,'w').write(t.replace('a','b'))\nEOF",
     [(f'{T}/plugin/x.py', 'b')]),
]

CASES += [
    ('json c["settings"].update(new) with new a dict of booleans marks its keys', af.python_writes,
     f"python3 -I - <<'EOF'\nimport json\nnew={{'workbench.layoutControl.enabled':False,'window.title':' '}}\np='{T}/cfg.json';c=json.load(open(p));c['settings'].update(new)\njson.dump(c,open(p,'w'),indent=2)\nEOF",
     [(f'{T}/cfg.json', k) for k in ('\x01workbench.layoutControl.enabled', '\x01window.title', af.REWRITTEN)]),
]

CASES += [
    ('dict key window.title in .update(...) is a setting name, not a file', af.python_writes,
     f"python3 -I - <<'EOF'\nimport json\nnew={{'workbench.layoutControl.enabled':False,'window.title':' '}}\np='{T}/cfg.json';c=json.load(open(p));c['settings'].update(new)\njson.dump(c,open(p,'w'),indent=2)\nEOF",
     [(f'{T}/cfg.json', k) for k in ('\x01workbench.layoutControl.enabled', '\x01window.title', af.REWRITTEN)]),
    ('python3 -I - "$D/PROJECT.md" heredoc with open(sys.argv[1]) edits the file in $D (spaces, folder made earlier)', af.python_writes,
     f"D={T}/roster; python3 -I - \"$D/PROJECT.md\" <<'EOF'\nimport sys\np=sys.argv[1];t=open(p).read()\nbrief='''## Erik request\n\nReference images and the layout to imitate here.\n'''\nt=t.replace('## Questions', brief+'\\n## Questions',1)\nopen(p,'w').write(t)\nEOF\ngrep -c Roster $D/PROJECT.md",
     [(f'{T}/roster/PROJECT.md', '## Erik request\n\nReference images and the layout to imitate here.\n'), (f'{T}/roster/PROJECT.md', '\n## Questions')]),
]

CASES += [
    ('csc /out:FILE after cd claims the compiled exe', af.shell_targets,
     f'mkdir -p {T}/box; cd {T}/box; /mnt/c/Windows/Microsoft.NET/Framework64/v4.0.30319/csc.exe /nologo /target:exe /out:Run.exe Run.cs', [f'{T}/box', f'{T}/box/Run.exe']),
    ('openssl genrsa -out FILE claims the key file (not the -pubout pipe)', af.shell_targets,
     f'mkdir -p {T}/keys && openssl genrsa -out {T}/keys/k.pem 2048 2>/dev/null && openssl rsa -in {T}/keys/k.pem -pubout -outform DER | base64 -w0', [f'{T}/keys', f'{T}/keys/k.pem']),
]


CASES += [
    ('an f-string page held in a name and written with open(NAME, "w").write(page) records its fixed text', af.python_writes,
     f"cd {T} && python3 - <<'EOF'\nx = 'a'\npage = f\"\"\"<h1>Browser agent comparison</h1>\\n<p>{{x}}</p>\"\"\"\nopen(\"cmp.html\", \"w\").write(page)\nEOF",
     [(f'{T}/cmp.html', '<h1>Browser agent comparison</h1>\n<p>\n</p>')]),
]

CASES += [
    ('ffprobe FILE only reads FILE, it is not a write', af.mentioned_files,
     f'ffprobe -v error -show_entries stream=width -of csv=p=0 {T}/file.txt; vi {T}/script', [f'{T}/script']),
]

CASES += [
    ('for p in "$SRC" $INS with assigned paths: python3 - "$p" edits both files', af.python_writes,
     f"SRC=\"{T}/a b/x.js\"; INS={T}/y.js; for p in \"$SRC\" $INS; do python3 - \"$p\" <<'EOF'\nimport sys\np=sys.argv[1]; s=open(p).read()\ns=s.replace('a','b')\nopen(p,'w').write(s)\nEOF\nnode --check \"$p\"; done",
     [(f'{T}/a b/x.js', 'b'), (f'{T}/y.js', 'b')]),
]


CASES += [
    ('s.replace(a, f"...{value}...") marks the line by the fixed part of the f-string', af.python_writes,
     f"cd {T} && python3 - <<'EOF'\nfrom pathlib import Path\np=Path('n.html'); t=p.read_text()\nc=', '.join(['x','y'])\nt=t.replace('old thing here', f\"\"\"    background: {{c}}; position: relative; }}}}\"\"\")\np.write_text(t)\nEOF",
     [(f'{T}/n.html', '\u0001; position: relative; }'), (f'{T}/n.html', '    background: \n; position: relative; }')]),
]


def js_paths(t):
    with open(f'{t}/render.cjs', 'w') as f:
        f.write("const fs=require('fs');\nfs.writeFileSync('/mnt/c/out/page.html', html);\nconst n = 'a/b';\n")
    return af.program_paths(f'{t}/render.cjs')


CASES += [
    ('a node script names its own output path in quoted strings', lambda c, t: js_paths(t), '', ['/mnt/c/out/page.html']),
    ('s=open(SRC).read().replace(a.png, b.png) written to DST: the new text goes to DST, not to a png', af.python_writes,
     f"cd {T} && python3 - <<'PY'\ns=open('{T}/src.ps1').read().replace('old-layout.png','new-screen.png');open('{T}/dst.ps1','w').write(s)\nPY",
     [(f'{T}/dst.ps1', 'new-screen.png')]),
    ('keep = [l for l in lines if cond]; os.replace(p + ".tmp", p) records a cut, not the path as text', af.python_writes,
     f"python3 - <<'EOF'\nimport os\np='{T}/index.jsonl'; lines=open(p).readlines()\nkeep=[l for l in lines if 'abc-123' not in l]\n"
     f"open(p+'.tmp','w').writelines(keep); os.replace(p+'.tmp',p)\nEOF",
     [(f'{T}/index.jsonl', af.REMOVED)]),
    ('m["k"] = {path-shaped values} before json.dumps marks the values on the JSON file, not on README.md', af.python_writes,
     f"cd {T} && python3 - <<'EOF'\nimport json\nm=json.load(open('manifest.json'))\nm['vscode']={{'files':['README.md','core.js']}}\n"
     f"open('manifest.json','w').write(json.dumps(m)+'\\n')\nEOF",
     [(f'{T}/manifest.json', k) for k in ('\x01README.md', '\x01core.js', af.REWRITTEN)]),
]


def script_output(t):
    """A script the chat wrote, run as `python3 tree.py out.png`: out.png is the chat's."""
    import json as j
    os.makedirs(f'{t}/so', exist_ok=True)
    start = time.time()
    open(f'{t}/so/tree.py', 'w').write("import sys\ndef preview(rows, path):\n    with open(path, 'wb') as f:\n        f.write(b'png')\n\n\nif len(sys.argv) > 1:\n    preview([], sys.argv[1])\n")
    open(f'{t}/so/tree.py', 'a').close()
    time.sleep(af.SLACK + 1.5)
    start = time.time()
    open(f'{t}/so/out.png', 'wb').write(b'png')
    stamp = lambda s: time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(s))
    lines = [
        {'type': 'assistant', 'timestamp': stamp(start - 1), 'cwd': t,
         'message': {'content': [{'type': 'tool_use', 'id': 'w', 'name': 'Write',
                                  'input': {'file_path': f'{t}/so/tree.py', 'content': 'x'}}]}},
        {'type': 'assistant', 'timestamp': stamp(start), 'cwd': t,
         'message': {'content': [{'type': 'tool_use', 'id': 'r', 'name': 'Bash',
                                  'input': {'command': f"cd {t} && python3 - <<'EOF'\np='so/tree.py'; s=open(p).read()\ns=s.replace('png','png2')\nopen(p,'w').write(s)\nEOF\npython3 so/tree.py {t}/so/out.png"}}]}},
        {'type': 'user', 'message': {'content': [{'type': 'tool_result', 'tool_use_id': 'r', 'content': ''}]},
         'timestamp': stamp(start + 1)},
    ]
    path = f'{t}/so/session.jsonl'
    with open(path, 'w') as f:
        f.write(''.join(j.dumps(l, separators=(',', ':')) + '\n' for l in lines))
    found, _, _, missed, _ = af.touched(path, 0)
    return sorted({os.path.relpath(p, t) for p, _, _ in found if p.endswith('out.png')}) + [f'missed {len(missed)}']


def patch_then_read(t):
    """A Codex code-mode call patches page.html with apply_patch and then runs a command that
    names it (a screenshot of the page): the patch wrote it, so the command is not flagged."""
    import json as j
    os.makedirs(f'{t}/pr', exist_ok=True)
    time.sleep(af.SLACK + 1.5)
    start = time.time()
    open(f'{t}/pr/page.html', 'w').write('x')
    stamp = lambda s: time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(s))
    lines = [
        {'type': 'assistant', 'timestamp': stamp(start), 'cwd': t,
         'message': {'content': [{'type': 'tool_use', 'id': 'k', 'name': 'Edit',
                                  'input': {'file_path': f'{t}/pr/page.html', 'new_string': 'x'}},
                                 {'type': 'tool_use', 'id': 'k', 'name': 'Bash',
                                  'input': {'command': f'cat-page {t}/pr/page.html'}}]}},
        {'type': 'user', 'message': {'content': [{'type': 'tool_result', 'tool_use_id': 'k', 'content': ''}]},
         'timestamp': stamp(start + 1)},
    ]
    path = f'{t}/pr/session.jsonl'
    with open(path, 'w') as f:
        f.write(''.join(j.dumps(l, separators=(',', ':')) + '\n' for l in lines))
    return [f'missed {len(af.touched(path, 0)[3])}']


CASES += [
    ('D=DIR; cd X && python3 cluster.py $D/a.png claims the image the script saves', af.shell_targets,
     f'D={T}/shots; cd {T} && python3 cluster.py $D/a.png && python3 mane.py $D/b.png', [f'{T}/shots/a.png', f'{T}/shots/b.png']),
    ('python3 tree.py out.png: a script that passes sys.argv[1] to a function that opens it for writing wrote out.png',
     lambda c, t: script_output(t), '', ['missed 0', 'so/out.png']),
    ('a file the same call patched with apply_patch is not a missed write of the command that names it',
     lambda c, t: patch_then_read(t), '', ['missed 0']),
    ('sys.path.insert(0, folder) is an import folder, not text written to the file the script writes', af.python_writes,
     f"cd {T} && python3 - <<'EOF'\nimport sys\nsys.path.insert(0, 'plugin/strip')\ns = 'x'\nopen('{T}/out.six','w').write(s)\nEOF",
     [(f'{T}/out.six', af.WHOLE)]),
]



def continued(t, named=False):
    """A chat whose transcript goes on in a new file under a new session id: both are its.
    Returns the chat's transcripts, and for each the time its copied lines end."""
    import json as j
    root = f'{t}/cont-named' if named else f'{t}/cont'
    folder = f'{root}/proj'
    os.makedirs(folder, exist_ok=True)
    os.makedirs(f'{root}/pins', exist_ok=True)
    saved = af.TRANSCRIPTS, af.STATE, af.PINS
    af.TRANSCRIPTS, af.STATE, af.PINS = root, f'{root}/state', f'{root}/pins'
    go_on = lambda to, at: {'type': 'continued-in', 'timestamp': at, 'sessionId': 'x', 'continuedInSessionId': to}
    try:
        for name, lines in (('first', [{'uuid': '1', 'type': 'user'}, go_on('second', '2026-11-12T05:13:47.202Z')]),
                            ('second', [{'type': 'mode'}, {'uuid': '2', 'type': 'system', 'logicalParentUuid': '1'},
                                        go_on('third', '2026-11-13T00:00:00.000Z'), {'type': 'ai-title'}]),
                            ('third', [{'uuid': '3', 'type': 'system', 'logicalParentUuid': '2'}]),
                            # Compacted in place: its line follows one of `first`, yet nothing names it.
                            ('other', [{'uuid': '4', 'type': 'system', 'logicalParentUuid': '1'},
                                       # The words inside a message are not the line.
                                       {'type': 'user', 'message': {'content': '{"type":"continued-in","continuedInSessionId":"first"}'}}])):
            with open(f'{folder}/{name}.jsonl', 'w') as f:
                f.write(''.join(j.dumps(l, separators=(',', ':')) + '\n' for l in lines))
        if named:
            with open(f'{root}/pins/second.json', 'w') as f:
                j.dump({'name': 'Wren'}, f)
        listed = af.transcripts_of('first')
        again = af.transcripts_of('first')
        return [[os.path.basename(p), af.copied_until(p)] for p in listed] if listed == again else [listed, again]
    finally:
        af.TRANSCRIPTS, af.STATE, af.PINS = saved


CASES += [
    ('a chat continued in a new transcript (and that one in a third) keeps all three, each from where its copied lines end; an unrelated one is not its',
     lambda c, t: continued(t), '', [['first.jsonl', None], ['second.jsonl', 1794460427.202], ['third.jsonl', 1794528000.0]]),
    ('a continuation pinned under a name of its own is its own chat',
     lambda c, t: continued(t, named=True), '', [['first.jsonl', None]]),
]

APP = "import json, hashlib\nA='{T}/app/'\n".replace('{T}', T)

CASES += [
    ("open(A + 'product.json', 'w') and c = A + 'out/main.css'; open(c, 'wb'): the joined paths are written", af.python_opened,
     f"cd {T} && python3 - <<'EOF'\n{APP}c=A+'out/main.css'\nt=open(c,'rb').read()\nopen(c,'wb').write(t+b'x')\n"
     f"open(A+'product.json','w').write(open(A+'product.json').read())\nEOF",
     [f'{T}/app/out/main.css', f'{T}/app/product.json']),
    ("p = 'a.txt'; open(p, 'w'); p = 'b.txt'; open(p, 'w'): each open takes the name's value at that point", af.python_opened,
     f"cd {T} && python3 - <<'EOF'\np='a.txt'\nopen(p,'w').write('1')\np='b.txt'\nopen(p,'w').write('2')\nEOF",
     [f'{T}/a.txt', f'{T}/b.txt']),
    ("a checksum worked out by the script and put where cs[key] was marks the line by its key, in the joined path's file", af.python_writes,
     f"cd {T} && python3 - <<'EOF'\n{APP}pj=open(A+'product.json').read(); cs=json.loads(pj)['checksums']; key='vs/workbench/main.js'\n"
     f"h=hashlib.sha256(open(A+'out/main.js','rb').read()).hexdigest()\nopen(A+'product.json','w').write(pj.replace(cs[key],h))\nEOF",
     [(f'{T}/app/product.json', af.KEY + 'vs/workbench/main.js')]),
    ("PIL image.save('/abs/sheet.png') in a venv python heredoc writes the png; save(buffer, 'PNG') names no file", af.python_bytes_written,
     f"cd {T} && V=~/.cache/v && $V/venv/bin/python - <<'EOF'\nimport io\nfrom PIL import Image\no=Image.new('RGB',(1,1))\n"
     f"b=io.BytesIO(); o.save(b,'PNG')\no.save('{T}/designs/sheet.png'); print(o.size)\nEOF",
     [f'{T}/designs/sheet.png']),
]

def dropped_once(t):
    """An agent's removed claims are noted once, however many: 2500 of one agent's and 2500 of
    another's were each noted again on every run while the list of noted ones stopped at 2000."""
    saved = af.STATE, af.FIXES_NOTE
    af.STATE, af.FIXES_NOTE = f'{t}/dropstate', f'{t}/dropstate/fixes.md'
    os.makedirs(af.STATE, exist_ok=True)
    try:
        for _ in range(3):
            af.note_dropped('Ada v1', [f'/x/a/{i}' for i in range(2500)])
            af.note_dropped('Bo v1', [f'/x/b/{i}' for i in range(2500)])
        af.note_dropped('Ada v1', [f'/x/a/{i}' for i in range(2501)])
        return [l[20:] for l in open(af.FIXES_NOTE).read().split('\n') if l.startswith('## ')]
    finally:
        af.STATE, af.FIXES_NOTE = saved


CASES += [
    ("claims removed as false are noted once per agent, then only the new ones", lambda c, t: dropped_once(t), '',
     ['auto: Ada v1, 2500 false claim(s) removed under `/x/a`', 'auto: Bo v1, 2500 false claim(s) removed under `/x/b`',
      'auto: Ada v1, 1 false claim(s) removed under `/x/a/2500`']),
]

def mkdir_on_existing(t):
    """`mkdir -p` of a folder that already held files, then a `cp` into it: on /mnt/c there is no
    birth time and the change time moved, yet an older entry shows the folder was not made then."""
    old, new = f'{t}/mk-old', f'{t}/mk-new'
    for d in (old, new):
        os.makedirs(d, exist_ok=True)
        open(f'{d}/f', 'w').write('x')
    os.utime(f'{old}/f', (1, 1))
    start = time.time() - 5
    return [af.holds_older(old, start), af.holds_older(new, start)]


CASES += [('mkdir -p of a folder holding older files does not make it the chat\'s', lambda c, t: mkdir_on_existing(t), '', [True, False])]

CASES += [
    ('shutil.copy2(F, backup.json) before json.dump: the values go to F, not the backup', af.python_writes,
     f"python3 - <<'EOF'\nimport json,shutil\nF='{T}/ap.json'\nshutil.copy2(F,'{T}/ap.before.json')\nd=json.load(open(F))\nd['p']['members']=['claude-pane-1']\njson.dump(d,open(F,'w'))\nEOF",
     [(f'{T}/ap.json', k) for k in ('\x01claude-pane-1', af.REWRITTEN)] + [(f'{T}/ap.before.json', af.WHOLE)]),
]

def budget_keeps_previous(_command, t):
    # Past TIME_BUDGET build() keeps an agent's old entry and old `seen` mark (to be done by the next run).
    import json, glob
    d = os.path.join(t, 'budget'); os.makedirs(d + '/pins', exist_ok=True)
    keep = {k: getattr(af, k) for k in ('PINS', 'INDEX', 'SEEN', 'OUT', 'STATE', 'TIME_BUDGET')}
    af.PINS, af.INDEX, af.SEEN, af.OUT, af.STATE = d + '/pins', d + '/index.json', d + '/seen.json', d + '/out', d + '/state'
    try:
        json.dump({'name': 'Zed', 'version': 'v1', 'mascot': 'x'}, open(d + '/pins/aaaa.json', 'w'))
        json.dump({'agents': {'Zed v1': {'paths': [], 'sessions': ['aaaa']}}}, open(af.INDEX, 'w'))
        json.dump({'Zed v1': {'mark': [['aaaa', 0, [9]]], 'checked': 1, 'known': {}}}, open(af.SEEN, 'w'))
        af.TIME_BUDGET = -1
        idx = af.build()
        return [('agent', 'Zed v1' in idx['agents'] and idx['agents']['Zed v1']['paths'] == [])]
    finally:
        for k, v in keep.items():
            setattr(af, k, v)


CASES += [("a run past its time budget keeps an agent's old entry", budget_keeps_previous, '', [('agent', True)])]

def budget_without_seen(_command, t):
    # No saved progress (after a rebuild): past the budget an agent with an old entry keeps it,
    # one without waits, and the run still saves.
    import json
    d = os.path.join(t, 'budget2'); os.makedirs(d + '/pins', exist_ok=True)
    keep = {k: getattr(af, k) for k in ('PINS', 'INDEX', 'SEEN', 'OUT', 'STATE', 'TIME_BUDGET')}
    af.PINS, af.INDEX, af.SEEN, af.OUT, af.STATE = d + '/pins', d + '/index.json', d + '/seen.json', d + '/out', d + '/state'
    try:
        for n, who in (('aaaa', 'Zed'), ('bbbb', 'Yan')):
            json.dump({'name': who, 'version': 'v1', 'mascot': 'x'}, open(f'{d}/pins/{n}.json', 'w'))
        json.dump({'agents': {'Zed v1': {'paths': [], 'sessions': ['aaaa']}}}, open(af.INDEX, 'w'))
        af.TIME_BUDGET = -1
        idx = af.build()
        return [('agents', sorted(idx['agents']) == ['Zed v1']), ('saved', os.path.isfile(af.SEEN))]
    finally:
        for k, v in keep.items():
            setattr(af, k, v)


def budget_partial(_command, t):
    # One agent too big for one run: it hands back its progress, the next run takes it up and finishes.
    import json
    d = os.path.join(t, 'budget3'); os.makedirs(d + '/pins', exist_ok=True)
    files = [f'{d}/f{i}.txt' for i in range(6)]
    for f in files:
        open(f, 'w').write('x')
    keep = {k: getattr(af, k) for k in ('PINS', 'INDEX', 'SEEN', 'OUT', 'STATE', 'session_paths', 'transcripts_of')}
    af.PINS, af.INDEX, af.SEEN, af.OUT, af.STATE = d + '/pins', d + '/index.json', d + '/seen.json', d + '/out', d + '/state'
    af.session_paths = lambda s: ({f: 1 for f in files}, {}, {}, set(), {})
    try:
        json.dump({'name': 'Big', 'version': 'v1', 'mascot': 'x'}, open(d + '/pins/aaaa.json', 'w'))
        stats = af.Probe.stat
        calls = []
        def slow(self, path):
            calls.append(path)
            if len(calls) == 3:
                self.deadline = 1  # the budget is over from the third path on
            return stats(self, path)
        af.Probe.stat = slow
        af.build()
        part = json.load(open(af.SEEN))['Big v1'].get('partial')
        af.Probe.stat = stats
        idx = af.build()
        done = json.load(open(af.SEEN))['Big v1']
        return [('partial', bool(part) and 0 < len(part['known']) < 6), ('finished', 'partial' not in done and len(idx['agents']['Big v1']['paths']) == 7)]
    finally:
        af.Probe.stat = stats
        for k, v in keep.items():
            setattr(af, k, v)


CASES += [("an agent too big for one run is finished by the next", budget_partial, '', [('partial', True), ('finished', True)])]

CASES += [("a run past its time budget with no saved progress keeps old entries and still saves", budget_without_seen, '',
           [('agents', True), ('saved', True)])]

CASES += [
    ('python3 build.py "$d" "$d/index.html" in a for loop writes each loop folder', af.argv_writes,
     f'D=/mnt/x/guide; cd {T} && for d in $D $D/variants; do python3 build.py $d $d/index.html "T"; done',
     ['/mnt/x/guide/index.html', '/mnt/x/guide/variants/index.html']),
    ('a file rewritten with text from sys.argv records the argument word as its text', af.python_writes,
     f"cd {T} && X='<script>dark by default</script>'; python3 - \"$X\" <<'EOF'\nimport sys\np='note.md'; s=open(p).read()\ns=s+sys.argv[1]\nopen(p,'w').write(s)\nEOF",
     [(f'{T}/note.md', '<script>dark by default</script>')]),
]

CASES += [
    ('os.path.join(R, name) with R = sys.argv[1] writes the file under the folder argument', af.python_writes,
     f"cd {T} && R=/mnt/x/payload; python3 - \"$R\" <<'EOF'\nimport sys, os\nR = sys.argv[1]\nm = open(os.path.join(R, 'manifest.json')).read()\nopen(os.path.join(R, 'manifest.json'), 'w').write(m.replace('old line one', 'new line two'))\nEOF",
     [('/mnt/x/payload/manifest.json', 'new line two')]),
]

CASES += [
    ('bash -x FILE runs the script: it is read, not written', af.programs_run,
     f'cd {T} && bash -x {T}/file.txt 2>&1 | tail -15', [f'{T}/file.txt', '/usr/bin/tail']),
]

CASES += [
    ('python3 -I FILE with p = Path(sys.argv[1]); p.write_text(t) writes its argument', af.argv_writes,
     f'S={T}; python3 -I $S/pathrep.py /mnt/x/borders.js && node --check /mnt/x/borders.js', ['/mnt/x/borders.js']),
]
open(f'{T}/pathrep.py', 'w').write("import sys\nfrom pathlib import Path\np = Path(sys.argv[1]); t = p.read_text()\np.write_text(t)\n")

CASES += [
    ('const out = process.argv[3] || path.join(a, b); writeFileSync(out) writes its argument', af.argv_writes,
     f'cd {T} && mkdir -p s && node {T}/dflt.js "" s/panel.html 2>&1 | tail -3', [f'{T}/s/panel.html']),
]
open(f'{T}/dflt.js', 'w').write("const src = process.argv[2] || 'x';\nconst out = process.argv[3] || path.join(__dirname, 'p.html');\nfs.writeFileSync(out, page);\n")

CASES += [
    ('python3 -I FILE with here = Path(__file__).parent; (here / "x").write_text(...) writes x beside the script', af.argv_writes,
     f'cd {T} && python3 -I {T}/beside.py >/dev/null', [f'{T}/index.html', f'{T}/panel.html']),
]
open(f'{T}/beside.py', 'w').write("from pathlib import Path\nhere = Path(__file__).parent\npanel = here / 'panel.html'\npanel.write_text(panel.read_text())\n(here / 'index.html').write_text('x', encoding='utf-8')\n")

CASES += [
    ('python3 FILE with here = os.path.dirname(os.path.abspath(__file__)); open(here + "/x.html", "w") writes x.html beside the script', af.argv_writes,
     f'cd {T} && python3 build_os.py', [f'{T}/out-os.html']),
]
open(f'{T}/build_os.py', 'w').write("import os\nhere = os.path.dirname(os.path.abspath(__file__))\nopen(here + '/out-os.html', 'w').write('x')\n")

CASES += [
    ('for f in grid/n*.wav; do python3 FILE $f ${f%.wav}-eq.wav writes each -eq file', af.argv_writes,
     f'cd {T} && for f in grid/n*.wav; do python3 -I {T}/eqm.py $f ${{f%.wav}}-eq.wav; done', [f'{T}/grid/n1-eq.wav', f'{T}/grid/n2-eq.wav']),
]
os.makedirs(f'{T}/grid', exist_ok=True)
for _n in ('n1.wav', 'n2.wav', 'n1-eq.wav', 'n2-eq.wav'):
    open(f'{T}/grid/{_n}', 'w').write('x')
open(f'{T}/eqm.py', 'w').write("import sys, soundfile as sf\nsf.write(sys.argv[2], [0], 24000)\n")

os.makedirs(f'{T}/real-dir', exist_ok=True)
os.symlink(f'{T}/real-dir', f'{T}/link-dir')
CASES += [
    ('cd into a symlinked folder; python3 - edits README.md at the real path', af.python_writes,
     f"cd {T}/link-dir; python3 - <<'EOF'\np='README.md'; s=open(p).read()\ns=s.replace('a','symlink new text')\nopen(p,'w').write(s)\nEOF",
     [(os.path.realpath(f'{T}/real-dir') + '/README.md', 'symlink new text')]),
    ('ffmpeg chain split by backslash-newline writes each output', af.shell_targets,
     f'D={T}/cards; \\\nffmpeg -y -i {T}/in.png -vf crop=1:1:0:0 $D/a.png && \\\nffmpeg -y -i {T}/in.png -vf crop=2:2:0:0 $D/b.png', [f'{T}/cards/a.png', f'{T}/cards/b.png']),
]

open(f'{T}/seen.ts', 'w').write('x')
CASES += [
    ('empty heredoc writes an empty file, the next heredoc keeps its own text', af.heredoc_writes,
     f"cat > {T}/empty.py <<'EOF'\nEOF\ncat > {T}/b.py <<'EOF'\nprint(1234567890)\nEOF",
     [(f'{T}/empty.py', ''), (f'{T}/empty.py', af.CREATED), (f'{T}/b.py', 'print(1234567890)'), (f'{T}/b.py', af.CREATED)]),
    ('for p in [X + f for f in (a, b)] + [c]: open(p, w) opens each file', af.python_opened,
     f"python3 - <<'EOF'\nfor p in [{T!r} + '/' + f for f in ('one', 'two')] + [{T!r} + '/three']:\n    open(p, 'w').write('x')\nEOF",
     [f'{T}/one', f'{T}/two', f'{T}/three']),
    ('rg and nl only read the files they name', af.mentioned_files,
     f'rg -n foo {T}/seen.ts; nl -ba {T}/seen.ts', []),
]

CASES += [
    ('re.sub with a name joined to a short fixed part marks that part as a word', af.python_writes,
     f"cd {T}; python3 - <<'EOF'\nimport re\nfor fn in ['page.css']:\n    s = open(fn).read()\n    for n in ['lanes', 'src']:\n        s = re.sub(r'\\.' + n, '.kz-' + n, s)\n    open(fn, 'w').write(s)\nEOF",
     [(f'{T}/page.css', '\u0001.kz-')]),
]

CASES += [
    ('html-file build.py SRC OUT TITLE writes OUT', af.shell_targets,
     f'python3 ~/agent-skills/html-file/scripts/build.py {T}/src {T}/out.html "Plan"',
     [f'{T}/out.html']),
]

CASES += [
    ('sed -i on the loop variable of a for loop claims each file of the loop', af.shell_targets,
     f"for O in {T}/file.txt {T}/script; do grep -q x $O || sed -i 's/a/b/' $O; grep -n x $O; done",
     [f'{T}/file.txt', f'{T}/script']),
]

CASES += [
    ('node script given an out .js after the script saves it', af.shell_targets,
     f"node mesh-dabs.cjs {T}/m.glb {T}/world/mushnub.js 2200 BLOB",
     [f'{T}/world/mushnub.js']),
    ('python replace with a short new text is marked as a word', af.python_writes,
     "python3 - <<'EOF'\ns=open('g.js').read()\ns=s.replace('n: 24,','n: 0,',1)\nopen('g.js','w').write(s)\nEOF",
     [(f'{T}/g.js', '\u0001n: 0,'), (f'{T}/g.js', 'n: 0,')]),
    ('node pod.mjs get REMOTE LOCAL saves LOCAL, also through $G', af.shell_targets,
     f"G={T}/gen && cd {T} && node scripts/pod.mjs get /workspace/a/b@1.glb $G/out/c.glb && node scripts/pod.mjs get /workspace/logs/x.txt $G/logs/x.txt >/dev/null; node scripts/pod.mjs run 'ls' 170",
     [f'{T}/gen/out/c.glb', f'{T}/gen/logs/x.txt']),
]

CASES += [
    ('node script given a folder saves the folder file a later script names', af.shell_targets,
     f"cd {T} && node glb-dabs.cjs {T}/m.glb {T}/work 70000 | head -3; node hero-build.cjs {T}/work/samples.bin {T}/world/hero.js",
     [f'{T}/work/samples.bin', f'{T}/world/hero.js']),
]

CASES += [
    ('write(f-string with a value) marks the fixed part of the line', af.python_writes,
     "python3 - <<'EOF'\nimport time\nopen('v.js', 'w').write(f'window.PAGE_VERSION = {int(time.time())};\\n')\nEOF",
     [(f'{T}/v.js', '\u0001window.PAGE_VERSION =')]),
]

CASES += [
    ('one-line f-string kept in a name then written marks its fixed part', af.python_writes,
     "python3 - <<'EOF'\ng=[1]\nsvg=f'<svg width=\"{len(g)}\" shape-rendering=\"crispEdges\">{g}</svg>'\nopen('m.svg.txt','w').write(svg)\nEOF",
     [(f'{T}/m.svg.txt', '\u0001" shape-rendering="crispEdges">')]),
]

CASES += [
    ('cmp FILE after powershell -File names FILE the script wrote', af.mentioned_files,
     f"powershell.exe -NoProfile -File x.ps1; cmp {T}/file.txt {T}/script", [f'{T}/file.txt', f'{T}/script']),
    ('cmp FILE without a powershell script is still only a read', af.mentioned_files,
     f"cmp {T}/file.txt {T}/script; vi {T}/script", [f'{T}/script']),
]

CASES += [
    ('re.subn with a lambda picking a long text name by a conditional records that text', af.python_writes,
     "python3 - <<'EOF'\nimport re\nG = 'def wait_clear():\\n    pass\\n'\nfor p in ('a.py',):\n    s = open(p).read()\n    s2, n = re.subn(r'^while x$', lambda m: (G if not m.group(1) else 'zz'), s, flags=re.M)\n    open(p, 'w').write(s2)\nEOF",
     [(f'{T}/a.py', 'def wait_clear():\n    pass\n')]),
]

CASES += [
    ('shell function that runs mv with a flag (mv -n "$1" "$2") moves like mv, with loop and path variables', af.shell_targets,
     f"cd {T} && m(){{ mv -n \"$1\" \"$2\"; echo done; }}\nfor f in A B; do m old/$f.cs new/$f.cs; done\nD=docs; m $D/a.md $D/sub/a.md",
     [f'{T}/new/A.cs', f'{T}/new/B.cs', f'{T}/docs/sub/a.md']),
]
CASES += [
    ('pair helper called with ["" or (old, new)] records the new text', af.python_writes,
     "python3 - <<'E'\nimport pathlib\ndef sub(p,pairs):\n    f=pathlib.Path(p);s=f.read_text()\n    for a,b in pairs:\n        s=s.replace(a,b)\n    f.write_text(s)\nsub('a.js',[\"\" or (\"  { id: 'jarvis', title\",\"  { id: 'admin', title: 'x' },\\n  { id: 'jarvis', title\")])\nE",
     [(f'{T}/a.js', "  { id: 'admin', title: 'x' },\n  { id: 'jarvis', title")]),
]

# mentioned_files skips /tmp/, where the test files live.
af.SKIP_PREFIXES = ('/dev/', '/proc/')

failed = 0
for name, fn, command, expected in CASES:
    got = sorted(fn(command, T))
    if got != sorted(expected):
        failed += 1
        print(f'FAIL {name}\n  got      {got}\n  expected {sorted(expected)}')
print(f'{len(CASES) - failed}/{len(CASES)} passed')
raise SystemExit(1 if failed else 0)
