"""Zip a built Tern into tern-win/ with the same file list Chromium's own archives use.

The list comes from chrome/tools/build/win/FILES.cfg: every entry for official
builds that goes into the main archive (no 'archive' key). Optional entries and
entries this build did not produce (tests, installer) are skipped; the browser's
core files must be present.

Usage: python -I package.py <src> <out dir> <zip path>
"""
import ast
import glob
import subprocess
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
UI = HERE / 'ui'  # Tern's look, loaded from tern-ui/ next to chrome.exe

REQUIRED = ['chrome.exe', 'chrome.dll', 'chrome_elf.dll', 'resources.pak',
            'chrome_100_percent.pak', 'icudtl.dat', 'v8_context_snapshot.bin', 'locales/en-US.pak',
            'credits.html', 'LICENSE']
TOP = 'tern-win'


def file_list(src):
    text = (Path(src) / 'chrome/tools/build/win/FILES.cfg').read_text(encoding='utf-8')
    tree = ast.parse(text)
    for node in tree.body:
        if isinstance(node, ast.Assign) and node.targets[0].id == 'FILES':
            return ast.literal_eval(node.value)
    sys.exit('package: no FILES list in FILES.cfg')


def main(src, out, zip_path):
    out = Path(out)
    names = set()
    for e in file_list(src):
        if 'official' in e.get('buildtype', []) and 'archive' not in e:
            for p in glob.glob(str(out / e['filename']), recursive=True):
                names.add(Path(p).relative_to(out).as_posix())
    # FFmpeg is inside chrome.dll since 2026-11-30; an ffmpeg.dll left in a resumed out dir is not shipped
    names.discard('ffmpeg.dll')
    names.update(n for n in ('credits.html', 'LICENSE') if (out / n).exists())
    missing = [r for r in REQUIRED if r not in names]
    if missing:
        sys.exit(f'package: missing from the build: {missing}')
    # The built-in pages get Tern's look: restyle.mjs rewrites style text in resources.pak (no page logic). It stops
    # with an error when a step matches nothing, so a Chromium release that moved that code fails here, loudly.
    restyled = Path(zip_path).with_name('resources.restyled.pak')
    subprocess.run(['node', str(HERE / 'restyle.mjs'), str(out / 'resources.pak'), str(restyled)], check=True)
    # The browser's own interface (tabs, bubbles, menus, tooltips) uses the same mono font: uifont.mjs sets the font
    # entry of every language file, in place (running it twice changes nothing).
    subprocess.run(['node', str(HERE / 'uifont.mjs'), str(out / 'locales')], check=True)
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for n in sorted(names):
            p = out / n
            if p.is_dir():
                for f in sorted(p.rglob('*')):
                    if f.is_file():
                        z.write(f, f'{TOP}/{f.relative_to(out).as_posix()}')
            else:
                z.write(restyled if n == 'resources.pak' else p, f'{TOP}/{n}')
        ui = sorted(f for f in UI.rglob('*') if f.is_file() and f.name != 'Cached Theme.pak')  # Chromium's own cache
        if not any(f.name == 'manifest.json' for f in ui):
            sys.exit('package: tern/ui has no extensions')
        for f in ui:
            z.write(f, f'{TOP}/tern-ui/{f.relative_to(UI).as_posix()}')
    print(f'package: {len(names)} entries -> {zip_path}')


if __name__ == '__main__':
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
