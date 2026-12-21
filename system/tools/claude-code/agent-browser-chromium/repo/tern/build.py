"""Build Tern on a Windows machine, resumable across GitHub Actions jobs.

Every step skips itself when its output already exists, so a job that unpacks
the previous job's work tree simply carries on.

Usage: python -I build.py --root D:\\t --version 158.0.8127.37 [--stop-at <unix time>]
Exit codes: 0 built and packaged, 124 stopped at --stop-at (resume in the next job).
"""
import argparse
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEPOT_TOOLS = 'https://chromium.googlesource.com/chromium/tools/depot_tools.git'
STOPPED = 124


def run(cmd, cwd, env, stop_at=None):
    print('+', ' '.join(map(str, cmd)), flush=True)
    if stop_at is None:
        subprocess.run(cmd, cwd=cwd, env=env, check=True, shell=os.name == 'nt')
        return
    proc = subprocess.Popen(cmd, cwd=cwd, env=env, shell=os.name == 'nt')
    try:
        proc.wait(timeout=max(1, stop_at - time.time()))
    except subprocess.TimeoutExpired:
        print('build: time is up for this job, stopping the build to resume in the next one', flush=True)
        if os.name == 'nt':
            subprocess.run(['taskkill', '/T', '/F', '/PID', str(proc.pid)], check=False)
        else:
            proc.kill()
        proc.wait()
        sys.exit(STOPPED)
    if proc.returncode:
        sys.exit(f'build: {cmd[0]} failed with exit code {proc.returncode}')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', required=True, type=Path)
    ap.add_argument('--version', required=True)
    ap.add_argument('--stop-at', type=float, default=None)
    a = ap.parse_args()
    root, src = a.root, a.root / 'src'
    root.mkdir(parents=True, exist_ok=True)
    dt = root / 'depot_tools'
    env = dict(os.environ, DEPOT_TOOLS_WIN_TOOLCHAIN='0', PATH=f'{dt}{os.pathsep}{os.environ["PATH"]}')

    # 1. depot_tools (Google's checkout and build tools)
    if not (dt / 'gclient.py').exists():
        run(['git', 'clone', '--depth=1', DEPOT_TOOLS, str(dt)], root, env)
        run(['gclient', '--version'], root, env)  # bootstraps its Python and tools

    # 2. Chromium source at the release tag, without git history, plus Google's
    #    toolchain (clang, rust, gn, PGO profiles) through the hooks.
    synced = root / '.synced'
    if not synced.exists() or synced.read_text().strip() != a.version:
        if src.exists():
            sys.exit(f'build: {src} exists from another version; start from an empty --root')
        (root / '.gclient').write_text(
            'solutions = [{"name": "src", "managed": False, "custom_deps": {},\n'
            f'  "url": "https://chromium.googlesource.com/chromium/src.git@refs/tags/{a.version}",\n'
            '  "custom_vars": {"checkout_pgo_profiles": True}}]\n'
            'target_os = ["win"]\n')
        run(['gclient', 'sync', '--no-history', '--shallow', '--nohooks', '-j8'], root, env)
        run(['gclient', 'runhooks'], root, env)
        synced.write_text(a.version)

    # 3. Tern branding (marks itself done inside src)
    run([sys.executable, '-I', str(HERE / 'apply.py'), str(src)], root, env)

    # 4. Build configuration
    # (args.gn is refreshed when it changed, so a resumed work tree rebuilds only what the change touches)
    out = src / 'out' / 'Tern'
    args = (HERE / 'args.gn').read_text()
    if not (out / 'build.ninja').exists() or (out / 'args.gn').read_text() != args:
        out.mkdir(parents=True, exist_ok=True)
        (out / 'args.gn').write_text(args)
        run(['gn', 'gen', r'out\Tern'], src, env)

    # 5. Compile (stops at --stop-at, the next job resumes)
    run(['autoninja', '-C', r'out\Tern', 'chrome'], src, env, a.stop_at)

    # 6. Package
    # chrome://credits page the build already generated; licenses.py only as fallback
    # (it takes the output file as an argument since Chromium 159).
    credits = out / 'credits.html'
    if not credits.exists():
        made = out / 'gen' / 'components' / 'resources' / 'about_credits.html'
        if made.exists():
            shutil.copyfile(made, credits)
        else:
            run([sys.executable, r'tools\licenses\licenses.py', 'credits', str(credits)], src, env)
    shutil.copyfile(src / 'LICENSE', out / 'LICENSE')
    smoke(out)
    run([sys.executable, '-I', str(HERE / 'package.py'), str(src), str(out),
         str(root / f'tern-{a.version}-win-x64.zip')], root, env)


def smoke(out):
    """Open a page with the sandbox ON, as users run it, before anything is packed.

    Sandboxed processes refuse unsigned DLLs other than Chromium's own (Windows code integrity),
    and a test harness's usual --no-sandbox hides that. The folder gets the read access the
    sandbox needs (all app packages), as an install folder must.
    """
    subprocess.run(['icacls', str(out), '/grant', '*S-1-15-2-1:(OI)(CI)(RX)', '*S-1-15-2-2:(OI)(CI)(RX)', '/Q'],
                   check=True, stdout=subprocess.DEVNULL)
    profile = out.parent / 'smoke-profile'
    shutil.rmtree(profile, ignore_errors=True)
    try:
        r = subprocess.run([str(out / 'chrome.exe'), '--headless=new', f'--user-data-dir={profile}', '--no-first-run',
                            '--dump-dom', 'data:text/html,<p>tern-smoke-ok</p>'],
                           capture_output=True, text=True, timeout=120)
        page = r.stdout
    except subprocess.TimeoutExpired:
        page = ''
    if 'tern-smoke-ok' not in page:
        sys.exit('build: smoke test failed: a sandboxed page did not load (check ffmpeg.dll / code integrity)')
    print('smoke test: a sandboxed page loaded')


if __name__ == '__main__':
    main()
