"""Fills src.html with the mascots and today's sessions, writes index.html, bumps the live-reload version."""
import json, glob, os, re, subprocess, time
here = os.path.dirname(os.path.abspath(__file__)); S = '/mnt/c/Users/demch/.claude/agent-files/sessions/'
m = json.load(open(S + 'mascots.json')); rows = json.load(open(sorted(glob.glob(S + '2026*.json'))[-1]))['sessions']
ag = [dict(n=r['name'], v=r['version'], c=r['color'], k=f"{r['mascot']} {r['color']}", d=(r.get('doing') or '')[:34], p=round(100 * r['context']['used'] / r['context']['window']) if r.get('context') else 5) for r in rows if r.get('open')]
keep = {a['k'] for a in ag} | {'parasol #6E86A0'}
t = open(here + '/src.html').read().replace('/*MASCOTS*/{}', json.dumps({k: v for k, v in m.items() if k in keep})).replace('/*AGENTS*/[]', json.dumps(ag))
subprocess.run(['node', '--check', '-'], input=re.search(r'<script>(.*)</script>', t, re.S).group(1), text=True, check=True)
open(here + '/browser-slots.html', 'w').write(t); open(here + '/browser-slots.version.js', 'w').write(f'window.PAGE_VERSION={int(time.time())}')
print(len(ag), 'agents', sorted(keep - set(m)))
