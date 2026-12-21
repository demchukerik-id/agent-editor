# What each agent did, from its own transcript, for the activity chart's hour window: the user's requests (his own
# prompts, not hook output or other agents' messages), what the agent told him (the plain VOICE: line each reply ends
# with), and the files it edited. Times are minutes since local midnight. Claude Code transcripts only.
#   python3 -I hours.py <sessions-day.json>... > hours.json
import json, re, subprocess, sys
from datetime import datetime
from pathlib import Path
home = Path.home()
NOISE = re.compile(r'^(Start now: act on the spawner brief|w/exit|Invoke the |Stop hook feedback|<task-notification>|<command-|Caveat:|This session is being continued|\[SYSTEM|Base directory for this skill)')
AGENT = re.compile(r'tmux-bridge from:|^\s*\[[^\]]{0,40}\b[A-Z][a-z]+ v\d|-> ?[A-Z][a-z]+:|<teammate-message|<agent-message')
def clean(t):
    t = re.sub(r'</?pasted_content[^>]*>', '', t)
    t = re.sub(r'<system-reminder>.*?</system-reminder>', '', t, flags=re.S)
    return re.sub(r'\s+', ' ', t).strip()
def local(ts): return datetime.fromisoformat(ts.replace('Z', '+00:00')).astimezone()
out = {}
for day_file in sys.argv[1:]:
    day = json.loads(Path(day_file).read_text(encoding='utf-8'))
    for s in day['sessions']:
        if s['name'] in out: continue
        r = subprocess.run(['find', str(home / '.claude/projects'), '-maxdepth', '2', '-name', s['id'] + '.jsonl'], capture_output=True, text=True).stdout.split()
        if not r: continue
        req, done, files = [], [], []
        for line in open(r[0], encoding='utf-8', errors='replace'):
            try: e = json.loads(line)
            except Exception: continue
            ts = e.get('timestamp')
            if not ts or e.get('isMeta'): continue
            t = local(ts)
            if t.strftime('%Y-%m-%d') != day['date']: continue
            m = t.hour * 60 + t.minute
            msg = e.get('message') or {}
            c = msg.get('content')
            if e.get('type') == 'user':
                if isinstance(c, list):
                    if any(b.get('type') == 'tool_result' for b in c): continue
                    c = ' '.join(b.get('text', '') for b in c if b.get('type') == 'text')
                if not isinstance(c, str): continue
                raw = c.strip()
                if not raw or NOISE.match(raw) or AGENT.search(raw[:400]): continue
                txt = clean(raw)
                if len(txt) > 3: req.append([m, txt[:400]])
            elif e.get('type') == 'assistant' and isinstance(c, list):
                for b in c:
                    if b.get('type') == 'text':
                        v = re.search(r'VOICE:\s*(.+)', b.get('text', ''))
                        if v and v.group(1).strip() not in ('-', ''): done.append([m, v.group(1).strip()[:400]])
                    elif b.get('type') == 'tool_use' and b.get('name') in ('Edit', 'Write', 'NotebookEdit'):
                        fp = (b.get('input') or {}).get('file_path', '')
                        if fp: files.append([m, fp.replace('\\', '/').split('/')[-1]])
        if req or done or files: out[s['name']] = {'req': req, 'done': done, 'files': files}
print(json.dumps(out, separators=(',', ':')))
