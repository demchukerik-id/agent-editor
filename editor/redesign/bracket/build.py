"""Inline the Bracket sources and the real-data snapshot into one HTML file.

python3 -I build.py  ->  agent-editor-bracket.html (one file, opens offline except the Google font link)
"""
from pathlib import Path

here = Path(__file__).resolve().parent
src = here / 'src'
snap = here.parent / 'research' / 'data' / 'system-snapshot.js'

def read(p):
    return Path(p).read_text(encoding='utf-8')

def page(title, body, css, js):
    return f"""<!doctype html>
<meta charset="utf-8">
<title>{title}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500&family=IBM+Plex+Sans+Condensed:wght@400;500;600&family=IBM+Plex+Sans:wght@300;400;500;600&display=swap" rel="stylesheet">
<style>
{''.join(read(src / c) for c in css)}
</style>
{body}
{''.join('<script>' + read(j).replace('</script', '<\\/script') + '</script>\n' for j in js)}
"""

import json

# Merge the video agents' catalogs; clip paths become relative to this folder.
catalog = []
for group in ('games', 'fui'):
    f = here.parent / 'research' / 'videos' / group / 'catalog.json'
    if f.exists():
        for e in json.loads(f.read_text(encoding='utf-8')):
            e['group'] = group
            e['base'] = f'../research/videos/{group}/'
            catalog.append(e)
cat_js = here / 'build-catalog.js'
cat_js.write_text('window.CATALOG = ' + json.dumps(catalog, ensure_ascii=False) + ';\n', encoding='utf-8')
lib = here / 'library.html'
lib.write_text(page('Bracket · library', '<main class="lib" id="lib"></main>',
                    ['bracket.css', 'library.css'], [cat_js, src / 'bracket.js', src / 'library.js']), encoding='utf-8')
cat_js.unlink()
print(lib, len(catalog), 'clips')

out = here / 'agent-editor-bracket.html'
out.write_text(page('Agent Editor · Bracket', '<div class="win booting" id="win"></div>',
                    ['bracket.css', 'app.css'], [snap, src / 'model.js', src / 'bracket.js', src / 'app.js']), encoding='utf-8')
print(out, out.stat().st_size, 'bytes')
