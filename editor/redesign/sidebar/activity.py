# Each agent's real activity today, in 5-minute bins from 8:00: output tokens written per bin, read from its own
# transcript (Claude Code: assistant usage.output_tokens; Codex: token_count events). Agents taken from the day
# before (the demo's extra live agents) use that day's clock times. Prints JSON {name: [tokens per bin]}.
#   python3 -I activity.py <sessions-day.json>... > activity.json
import json, subprocess, sys
from datetime import datetime
from pathlib import Path
BIN, START = 5, 8 * 60
home = Path.home()
def find(sid):
    r = subprocess.run(['find', str(home / '.claude/projects'), '-maxdepth', '2', '-name', sid + '.jsonl'], capture_output=True, text=True).stdout.split()
    if r: return Path(r[0]), 'claude'
    r = subprocess.run(['find', str(home / '.codex/sessions'), '-name', f'*{sid}*.jsonl'], capture_output=True, text=True).stdout.split()
    return (Path(r[0]), 'codex') if r else (None, None)
def local(ts): return datetime.fromisoformat(ts.replace('Z', '+00:00')).astimezone()
out = {}
for day_file in sys.argv[1:]:
    day = json.loads(Path(day_file).read_text(encoding='utf-8'))
    for s in day['sessions']:
        if s['name'] in out: continue
        f, kind = find(s['id'])
        if not f: continue
        bins = {}
        for line in f.open(encoding='utf-8', errors='replace'):
            try: e = json.loads(line)
            except Exception: continue
            n = 0
            if kind == 'claude' and e.get('type') == 'assistant':
                n = ((e.get('message') or {}).get('usage') or {}).get('output_tokens') or 0
            elif kind == 'codex' and (e.get('payload') or {}).get('type') == 'token_count':
                n = ((((e.get('payload') or {}).get('info') or {}).get('last_token_usage')) or {}).get('output_tokens') or 0
            if not n or not e.get('timestamp'): continue
            t = local(e['timestamp'])
            if t.strftime('%Y-%m-%d') != day['date']: continue
            b = (t.hour * 60 + t.minute - START) // BIN
            if b >= 0: bins[b] = bins.get(b, 0) + n
        if bins: out[s['name']] = [bins.get(i, 0) for i in range(max(bins) + 1)]
print(json.dumps(out, separators=(',', ':')))
