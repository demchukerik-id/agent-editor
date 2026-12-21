"""Embed media/* into index.html as data URIs, so the page is one self-contained file (run after build.py)."""
import base64, re, pathlib
p = pathlib.Path('index.html'); t = p.read_text()
mime = {'.png': 'image/png', '.mp4': 'video/mp4'}
t = re.sub(r'src="(media/[^"]+)"', lambda m: 'src="data:%s;base64,%s"' % (mime[pathlib.Path(m.group(1)).suffix], base64.b64encode(pathlib.Path(m.group(1)).read_bytes()).decode()), t)
p.write_text(t); print('index.html', len(t), 'bytes')
