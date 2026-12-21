#!/usr/bin/env python3
"""Make the app's icon files from branding/icon.svg into branding/src/stable (copied over
VSCodium's src/stable by the workflow). Renders PNGs with Windows Chrome headless.
Run from WSL: python3 -I tools/make-icons.py"""
import re, struct, subprocess, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SVG = (ROOT / 'branding' / 'icon.svg').read_text().strip()
OUT = ROOT / 'branding' / 'src' / 'stable'
CHROME = '/mnt/c/Program Files/Google/Chrome/Application/chrome.exe'
WINTEMP = Path(subprocess.run(['wslpath', subprocess.run(['cmd.exe', '/c', 'echo %TEMP%'], cwd='/mnt/c',
               capture_output=True, text=True).stdout.strip()], capture_output=True, text=True).stdout.strip())


def png(size):
    """Render the SVG at size x size px with a transparent background."""
    with tempfile.TemporaryDirectory(dir=WINTEMP) as d:
        page, shot = Path(d) / 'i.html', Path(d) / 'i.png'
        page.write_text(f'<style>body{{margin:0}}svg{{width:{size}px;height:{size}px;display:block}}</style>{SVG}')
        win = lambda p: subprocess.run(['wslpath', '-w', str(p)], capture_output=True, text=True).stdout.strip()
        subprocess.run([CHROME, '--headless=new', '--disable-gpu', '--hide-scrollbars', '--default-background-color=00000000',
                        f'--user-data-dir={win(Path(d) / "chrome")}', f'--screenshot={win(shot)}',
                        f'--window-size={size},{size}', win(page)], cwd='/mnt/c', capture_output=True, timeout=60)
        return shot.read_bytes()


def ico(sizes):
    """ICO with PNG-compressed entries (supported since Windows Vista)."""
    images = [png(s) for s in sizes]
    head = struct.pack('<HHH', 0, 1, len(images))
    offset, entries = 6 + 16 * len(images), b''
    for s, data in zip(sizes, images):
        entries += struct.pack('<BBBBHHII', s % 256, s % 256, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
    return head + entries + b''.join(images)


def letterpress(fill, opacity=None):
    """The icon's shapes in one flat grey, like VS Code's empty-editor watermark."""
    body = re.sub(r'fill="#[0-9a-f]{6}"', 'fill="none"', SVG, count=1)
    attrs = f'fill="{fill}"' + (f' fill-opacity="{opacity}"' if opacity else '')
    body = re.sub(r'fill="#[0-9a-f]{6}"', attrs, body)
    return body.replace('<rect x="8" y="8" width="240" height="240" rx="56" fill="none"/>', '') + '\n'


win32 = OUT / 'resources' / 'win32'
media = OUT / 'src' / 'vs' / 'workbench' / 'browser'
win32.mkdir(parents=True, exist_ok=True)
for d in ('media', 'parts/editor/media'):
    (media / d).mkdir(parents=True, exist_ok=True)
(win32 / 'code.ico').write_bytes(ico([16, 24, 32, 48, 64, 128, 256]))
(win32 / 'code_70x70.png').write_bytes(png(70))
(win32 / 'code_150x150.png').write_bytes(png(150))
(media / 'media' / 'code-icon.svg').write_text(SVG + '\n')
for name, fill, opacity in [('dark', '#B2B2B2', '0.3'), ('light', '#B2B2B2', '0.1'), ('hcDark', '#3C3C3C', None), ('hcLight', '#B2B2B2', None)]:
    (media / 'parts' / 'editor' / 'media' / f'letterpress-{name}.svg').write_text(letterpress(fill, opacity))
print('\n'.join(str(p.relative_to(ROOT)) for p in sorted(OUT.rglob('*')) if p.is_file()))
