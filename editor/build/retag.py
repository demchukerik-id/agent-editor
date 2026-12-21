#!/usr/bin/env python3
"""retag.py APP SCRIPT...: put changed renderer scripts into an installed or staged app without a
full build. APP is the folder that holds resources/app; each SCRIPT is the file name of a
config.json renderer script (agent-pop.js). Copies those scripts beside workbench.html, gives every
script tag the ?v= hash of the file now in the app (so Reload Window loads a changed script, not a
cached one), and updates product.json's checksums (so the editor does not call the install
corrupt). The same steps as package.py's bake_renderer_scripts() and checksums()."""
import base64, hashlib, json, os, re, sys
from pathlib import Path

CONFIG = json.loads((Path(__file__).parent / 'config.json').read_text())
app = Path(sys.argv[1]) / 'resources' / 'app'
wb = app / 'out' / 'vs' / 'code' / 'electron-browser' / 'workbench'
html = (wb / 'workbench.html').read_text()
for script in CONFIG['renderer_scripts']:
    name = script.get('name', Path(script['src']).name)
    if name in sys.argv[2:]:
        (wb / name).write_bytes(Path(os.path.expanduser(script['src'])).read_bytes())
    if not (wb / name).exists():
        continue
    tag = f'<script src="./{name}?v={hashlib.sha256((wb / name).read_bytes()).hexdigest()[:12]}"></script>'
    old = re.search(rf'<script src="\./{re.escape(name)}(\?v=\w+)?"></script>', html)
    html = html.replace(old.group(0), tag) if old else html.replace('<script src="./workbench.js"', f'{tag}\n\t<script src="./workbench.js"')
(wb / 'workbench.html').write_text(html)
text = (app / 'product.json').read_text()
for name in json.loads(text)['checksums']:
    digest = base64.b64encode(hashlib.sha256((app / 'out' / name).read_bytes()).digest()).decode().rstrip('=')
    text = re.sub(rf'("{re.escape(name)}":\s*")[^"]*(")', lambda m: m.group(1) + digest + m.group(2), text)
(app / 'product.json').write_text(text)
print('retagged', app)
