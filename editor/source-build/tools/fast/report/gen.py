# Builds body.html from body.tpl: draws the session timeline from times taken from the session log.
D = __file__.rsplit('/', 1)[0]
def m(t):
    h, mi, s = (list(map(int, t.split(':'))) + [0])[:3]
    return h * 60 + mi + s / 60 - 38
X0, PX = 110, 11.8
x = lambda t: X0 + m(t) * PX
lanes = {'tempo': 85, 'forge': 136}
blocks = [
('tempo','00:38:54','00:39:52','test','','00:39 · read the brief','Read the measured hour, the build scripts and the test scripts Forge used.'),
('tempo','00:39:52','00:43:55','build','baseline','00:40 – 00:44 · measure the old build','One full build, timed per step: 239 s. The code build alone was 183 s, staging 45 s.'),
('tempo','00:43:55','00:47:39','test','','00:44 – 00:48 · find where the time goes','Read the bundler; timed staging: the app-icon tool alone took 35 s.'),
('tempo','00:47:39','00:48:18','code','','00:48 · warm compiler','Wrote a helper that keeps the compiler running between builds.'),
('tempo','00:48:18','00:59:16','build','warm compiler','00:48 – 00:59 · warm compiler: no gain','A rebuild took as long as a cold build (262 s) and held 4.4 GB of memory. Stopped and deleted.'),
('tempo','00:59:27','01:03:03','build','profile','00:59 – 01:03 · profile the build','The compiler itself ~9 s. 77 s went to re-reading translation text 25 times, 33 s to debug maps nobody uses.'),
('tempo','01:03:03','01:04:40','code','','01:03 · build fix','Translation results saved and reused; debug maps skipped.'),
('tempo','01:04:40','01:06:35','build','','01:05 · build fix measured','183 s → 24 s, every output file identical to a full build.'),
('tempo','01:06:35','01:07:42','code','','01:07 · staging fix','The app-icon tool result is reused: staging 45 s → 8 s, exe byte-identical.'),
('tempo','01:07:42','01:11:06','code','editor','01:08 – 01:11 · one reused test editor','One folder, only changed files copied, ready in ~6 s instead of a 560 MB copy and a 25 s wait.'),
('tempo','01:11:06','01:11:37','test','','01:11 · first recording','The motion recorder works against the reused test editor.'),
('tempo','01:11:37','01:14:14','code','loop','01:12 – 01:14 · patch check + the loop','A 2 s patch check, and one command that runs every step.'),
('tempo','01:14:14','01:17:21','test','run 1','01:14 – 01:17 · first full loop','175 s, slow because Forge was deleting 19 GB at the same time.'),
('tempo','01:17:21','01:21:33','code','restart','01:17 – 01:21 · restart test','Built to Forge’s spec: tab names, saved tab files, tabs back after a restart, your tmux untouched.'),
('tempo','01:21:33','01:23:16','test','bug','01:22 · old bug put back','The 11-22 tab bug on purpose: the restart test failed as it should.'),
('tempo','01:23:16','01:25:17','test','','01:23 – 01:25 · clean run','Clean build identical to the known-good one, but the restart test failed once on clean code: flaky.'),
('tempo','01:25:17','01:33:59','code','fix flaky','01:25 – 01:34 · fix the flaky restart test','It read the tabs too early, and used tabs the editor restores by itself. Now tabs open the real agent way.'),
('tempo','01:33:59','01:38:41','test','5/5','01:34 – 01:39 · 5 runs + patch check proofs','5 of 5 restart passes. The patch check fails on a broken, a mismatched and an unsaved change.'),
('tempo','01:39:15','01:41:19','test','bug','01:39 · old bug again','Failed as it should, with the new setup.'),
('tempo','01:42:02','01:44:13','test','','01:42 – 01:44 · final run','Every check passed in 124 s; the handed-over build is identical to the known-good one.'),
('tempo','01:44:52','01:45:48','code','','01:45 · README + logs','How to use it, every number, logged in the project files.'),
('tempo','01:45:52','01:49:56','test','proof','01:46 – 01:50 · last proof','The recording started before the window settled; added a 3 s wait. Two clean runs.'),
('forge','00:39:44','00:40:30','code','','00:40 · Forge holds its edits','So the measurements stayed clean.'),
('forge','01:05:00','01:05:45','code','','01:05 · test editor details','How Forge started its test editors.'),
('forge','01:10:00','01:17:00','build','delete 19 GB','01:10 – 01:17 · Forge deleted old test copies','33 copies of the app, 19 GB → 0.6 GB.'),
('forge','01:17:30','01:18:15','code','','01:17 · restart test spec','What broke on 11-22 and what the test must check.'),
('forge','01:21:00','01:21:45','code','','01:21 · hold + one condition','A broken build must never reach the folder installs come from.'),
('forge','01:38:41','01:39:15','code','','01:39 · hold again','For the second bug-catch proof.'),
]
marks = [('00:58:58','warm compiler: no gain'),('01:19:32','WSL would not start under the fake home'),('01:25:00','restart test flaky on clean code'),('01:41:19','test wrote its file before the folder existed'),('01:47:20','recording started before the window settled')]
s = ['<svg viewBox="0 0 1010 212" xmlns="http://www.w3.org/2000/svg">']
for t in ['00:38','00:50','01:00','01:10','01:20','01:30','01:40','01:50']:
    X = x(t); s.append(f'<line class="gr" x1="{X:.0f}" y1="18" x2="{X:.0f}" y2="190"/><text class="tk" x="{X-14:.0f}" y="204">{t}</text>')
for n, y in [('you', 36), ('tempo (me)', 85), ('forge', 136), ('your editor', 171)]:
    s.append(f'<text class="ln" x="8" y="{y}">{n}</text>')
X = x('00:38:54')
s.append(f'<g data-tip-title="00:39 · your request, as Forge’s brief" data-tip="Cut the hour-long feature cycle to about 5 minutes without losing build quality."><rect class="b code" x="{X:.1f}" y="24" width="4" height="18"/><text class="bt" x="{X+7:.1f}" y="36.5">your request</text></g>')
s.append(f'<text class="bt" x="{X+7:.1f}" y="171" style="fill:var(--txt-faint)">not touched · 0 installs</text>')
for lane, a, b, cls, lab, tt, tip in blocks:
    big = lane == 'tempo'; h = 30 if big else 18; yy = 66 if big else 127
    X = x(a); W = max(x(b) - X, 4)
    g = f'<g data-tip-title="{tt}" data-tip="{tip}"><rect class="b {cls}" x="{X:.1f}" y="{yy}" width="{W:.1f}" height="{h}"/>'
    if lab: g += f'<text class="bl" x="{X+4:.1f}" y="{yy+h/2+3.5:.1f}">{lab}</text>'
    s.append(g + '</g>')
for t, lab in marks:
    X = x(t); s.append(f'<g data-tip-title="{t[:5]} · problem found" data-tip="{lab}"><path class="bad" d="M{X-5:.1f} 55 L{X+5:.1f} 55 L{X:.1f} 62 Z"/></g>')
s.append('</svg>')
open(D + '/body.html', 'w').write(open(D + '/body.tpl').read().replace('%TIMELINE%', ''.join(s)))
