# Builds index.html from src.html with the codicon font inlined (codicons 0.0.36, the editor's icon font).
#   python3 -I build.py [path/to/codicon.ttf]
import base64, sys, urllib.request
from pathlib import Path
here = Path(__file__).parent
ttf = here / 'codicon.ttf'
if len(sys.argv) > 1: ttf.write_bytes(Path(sys.argv[1]).read_bytes())
if not ttf.exists():
    ttf.write_bytes(urllib.request.urlopen('https://cdn.jsdelivr.net/npm/@vscode/codicons@0.0.36/dist/codicon.ttf').read())
# panel.html comes from live/harness.js, which pins the list's zoom to 1 and the page to 292 px; the editor zooms the
# list to the sidebar width (257 / 310 = 0.83) and the page fills the sidebar, so both pins are taken out here.
panel = here / 'panel.html'
panel.write_text(panel.read_text(encoding='utf-8').replace('.picker,.totals,#list{zoom:1 !important}', '')
    .replace('body{width:292px;border-right:1px solid #2a3140}', ''), encoding='utf-8')
src = (here / 'src.html').read_text(encoding='utf-8')
(here / 'index.html').write_text(src.replace('__CODICON__', base64.b64encode(ttf.read_bytes()).decode()), encoding='utf-8')
print('index.html')
