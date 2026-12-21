#!/usr/bin/env bash
# Guarded working-editor install. MAIN_INSTALL_DRY=1 executes no external command.
set -euo pipefail
exec python3 -I - "$0" "$@" <<'PY'
import argparse
from contextlib import redirect_stdout, redirect_stderr
from datetime import datetime, timezone
import fcntl
import hashlib
import io
import json
import multiprocessing
import os
from pathlib import Path
import re
import runpy
import shlex
import subprocess
import sys
import time

RECORD = '.main-install-backup.json'


def utc(stamp=None):
    return datetime.fromtimestamp(time.time() if stamp is None else stamp, timezone.utc).isoformat(timespec='seconds')


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def tree_digest(root):
    for component in (root, *root.parents):
        require(not component.is_symlink(), f'aliased directory cannot be verified independently: {component}')
    require(root.is_dir(), f'missing directory: {root}')
    digest = hashlib.sha256()
    for path in sorted(root.rglob('*')):
        require(not path.is_symlink(), f'symlink prevents independent backup verification: {path}')
        if path.is_dir():
            continue
        require(path.is_file(), f'not a regular file: {path}')
        relative = path.relative_to(root).as_posix()
        if relative == RECORD:
            continue
        file_hash = hashlib.sha256()
        with path.open('rb') as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b''):
                file_hash.update(block)
        digest.update(relative.encode() + b'\0' + file_hash.digest())
    return digest.hexdigest()


class Installer:
    def __init__(self, repo, build_root=None, out=None, proc_root=None):
        self.repo = Path(repo).resolve()
        self.proc_root = Path('/proc') if proc_root is None else Path(proc_root)
        self.build_root = Path(build_root) if build_root is not None else Path.home()/'agent-editor'/'build'
        self.stage = self.build_root/'stage-source'
        self.compiled = self.build_root/'work/vscodium/vscode/out-vscode-min'
        self.out = out or sys.stdout
        self.config = json.loads((self.repo/'build/config.json').read_text())
        self.exe = self.config.get('exe', 'AgentEditor.exe')
        self.name = self.config.get('product', {}).get('nameShort', 'Agent Editor')
        self.local = self.windows_folder('LOCALAPPDATA')
        self.roaming = self.windows_folder('APPDATA')
        self.user = self.windows_folder('USERPROFILE')
        self.installed = self.local/'Programs/AgentEditor'
        self.backup = self.local/'AgentEditorBackup/last-good'
        self.logs = self.roaming/self.name/'logs'
        self.working_socket = Path.home()/'.local/state/agent-browser/sock'
        self.expected = {}
        self.old_logs = set()
        self.closed = False
        self.closed_since = None
        self.restart_deadline = None
        self.install_started = False
        self.backup_ready = False
        self.lock = None
        self.post_timeout = float(os.environ.get('MAIN_INSTALL_POST_TIMEOUT', '60'))
        require(0 < self.post_timeout <= 60, 'MAIN_INSTALL_POST_TIMEOUT must be above 0 and at most 60 seconds')

    def line(self, status, label, detail):
        print(f'{status} {label}: {" ".join(str(detail).split())}', file=self.out, flush=True)

    def command(self, args, *, timeout=65, env=None, accepted=(0,)):
        deadline = getattr(self, 'command_deadline', None)
        if deadline is not None:
            remaining = deadline - time.monotonic()
            require(remaining > 0, 'post-check time budget exhausted')
            timeout = min(timeout, remaining)
        result = subprocess.run([str(value) for value in args], capture_output=True, text=True,
                                timeout=timeout, env=env)
        require(result.returncode in accepted,
                f'{shlex.join([str(value) for value in args[:2]])} exited {result.returncode}: {result.stderr.strip() or result.stdout.strip()}')
        return result.stdout.strip()

    def step(self, label, operation):
        try:
            evidence = operation()
        except BaseException as error:
            self.line('FAIL', label, error)
            raise
        self.line('PASS', label, evidence)
        return evidence

    def windows_folder(self, variable):
        native = self.command(['cmd.exe', '/d', '/c', 'echo', '%' + variable + '%'])
        require(native and '%' not in native and '\n' not in native, f'Windows {variable} is unavailable')
        return Path(self.command(['wslpath', '-u', native]))

    def win(self, path):
        return self.command(['wslpath', '-w', str(path)])

    @staticmethod
    def ps_quote(value):
        return "'" + str(value).replace("'", "''") + "'"

    def powershell(self, code, timeout=65):
        return self.command(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', code], timeout=timeout)

    def process_filter(self):
        root = self.ps_quote(self.win(self.installed).rstrip('\\/') + '\\')
        return f"@(Get-Process -ErrorAction SilentlyContinue | Where-Object {{ $_.Path -and $_.Path.StartsWith({root}, [StringComparison]::OrdinalIgnoreCase) }})"

    def acquire(self):
        state = Path(os.environ.get('MEM_GUARD_STATE', str(Path.home()/'.local/state/mem-guard')))
        state.mkdir(parents=True, exist_ok=True)
        self.lock = (state/'heavy.lock').open('a+')
        try:
            fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            self.lock.close(); self.lock = None
            raise RuntimeError(f'heavy build/install running: lock held at {state}/heavy.lock') from None
        for process in self.proc_root.iterdir():
            if not process.name.isdigit() or int(process.name) == os.getpid():
                continue
            try:
                arguments = (process/'cmdline').read_bytes().decode(errors='replace').strip('\0').split('\0')
            except (OSError, PermissionError):
                continue
            executable = Path(arguments[0]).name if arguments and arguments[0] else ''
            # An idle esbuild service (a dev server's helper, started with --service) is not a compile.
            compiler = executable in ('rustc','tsc') or (executable == 'esbuild' and not any(arg.startswith('--service') for arg in arguments[1:]))
            compiler |= executable == 'cargo' and any(arg in ('build','check','test','rustc','clippy') for arg in arguments[1:])
            compiler |= executable in ('node','nodejs') and (any(Path(arg).name in ('tsc','tsc.js','esbuild','esbuild.js') for arg in arguments[1:]) or ('bundle' in arguments and any('build/next/index' in arg for arg in arguments[1:])))
            require(not compiler, f'heavy compile running: PID {process.name} ({executable})')
        return f'heavy-build lock held and no compiler process found: {state}/heavy.lock'

    def freshness(self):
        require(self.compiled.is_dir(), f'compiled output missing: {self.compiled}')
        checked = 0
        for source in self.compiled.rglob('*'):
            if not source.is_file() or source.suffix == '.map':
                continue
            target = self.stage/'resources/app/out'/source.relative_to(self.compiled)
            require(target.is_file(), f'stage missing compiled file: {target}')
            require(target.stat().st_mtime_ns >= source.stat().st_mtime_ns,
                    f'stage older than compiled output: {source} is newer than {target}')
            checked += 1
        require(checked > 0, f'compiled output is empty: {self.compiled}')
        return f'{checked} compiled files are present and not newer than the stage'

    def preflight(self):
        result = self.command(['bash', self.repo/'browser/tools/preflight.sh', self.stage])
        return result.splitlines()[-1] if result else 'preflight returned success'

    @staticmethod
    def build_info(root):
        path = root/'resources/app/product.json'
        product = json.loads(path.read_text())
        return {'build': str(product.get('agentEditorBuild') or product.get('commit') or product.get('version') or 'unknown'),
                'product_time': utc(path.stat().st_mtime)}

    def validate_paths(self, include_stage=False):
        paths = (self.installed, self.backup, self.stage) if include_stage else (self.installed, self.backup)
        for path in paths:
            for component in (path, *path.parents):
                require(not component.is_symlink(), f'aliased install/backup/stage path refused: {component}')
        for index, left in enumerate(paths):
            for right in paths[index+1:]:
                a, b = left.resolve(), right.resolve()
                require(a != b and not a.is_relative_to(b) and not b.is_relative_to(a), f'overlapping install/backup/stage paths: {left} and {right}')
                if left.exists() and right.exists():
                    require(not left.samefile(right), f'aliased app folders: {left} and {right}')
        return 'installed app, stage and rollback folder are independent, non-overlapping paths'

    def mirror(self, source, target, *, restoring=False):
        self.validate_paths()
        self.line('OVERWRITE', 'mirror', f'{target} FROM {source}')
        args = ['robocopy.exe', self.win(source), self.win(target), '/MIR', '/XJ', '/R:1', '/W:1', '/NFL', '/NDL', '/NJH', '/NJS', '/NP']
        if restoring:
            args += ['/XF', RECORD]
        self.command(args, timeout=180, accepted=tuple(range(8)))

    def wait_closed(self):
        processes = self.process_filter()
        self.powershell(f"# MAIN_INSTALL_WAIT_CLOSED\n$t=(Get-Date).AddSeconds(60); do {{ $p={processes}; if ($p.Count) {{ Start-Sleep -Milliseconds 250 }} }} while ($p.Count -and (Get-Date) -lt $t); if ($p.Count) {{ throw 'Installed editor processes still running; backup refused' }}")
        return 'all processes from the installed app folder have exited'

    def native_inventory(self, root):
        # Metadata only, enumerated on NTFS by Windows rather than through /mnt/c.
        native = self.ps_quote(self.win(root))
        output = self.powershell(f"""# MAIN_INSTALL_INVENTORY
$ErrorActionPreference='Stop'; $root={native}; $rows=[Collections.Generic.List[string]]::new()
Get-ChildItem -LiteralPath $root -Recurse -Force | ForEach-Object {{
 if ($_.Attributes -band [IO.FileAttributes]::ReparsePoint) {{ throw 'Reparse point refused' }}
 if (-not $_.PSIsContainer -and $_.FullName -ne (Join-Path $root '{RECORD}')) {{
  $relative=$_.FullName.Substring($root.Length).TrimStart([char]92).Replace([char]92,[char]47)
  $rows.Add($relative+[char]0+$_.Length+[char]0+$_.LastWriteTimeUtc.Ticks)
 }}
}}
$rows.Sort([StringComparer]::Ordinal)
$sha=[Security.Cryptography.SHA256]::Create()
try {{ [BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes(($rows -join "`n")))).Replace('-','').ToLowerInvariant() }} finally {{ $sha.Dispose() }}
""", timeout=180)
        require(re.fullmatch('[0-9a-f]{64}', output), 'invalid native inventory result')
        return output

    def compare_mirror(self, source, target):
        # /L makes this read-only. Zero means no new, changed, missing or extra files.
        args = ['robocopy.exe', self.win(source), self.win(target), '/MIR', '/L', '/XJ',
                '/R:0', '/W:0', '/NFL', '/NDL', '/NJH', '/NJS', '/NP', '/XF', RECORD,
                '/XD', 'node-compile-cache']  # the open editor keeps adding files to this cache
        self.command(args, timeout=180, accepted=(0,))

    def make_backup(self):
        self.validate_paths()
        info = self.build_info(self.installed)
        require((self.installed/self.exe).is_file(), f'installed executable missing: {self.installed/self.exe}')
        require(not (self.installed/RECORD).exists(), f'reserved backup marker found inside install: {self.installed/RECORD}')
        started = time.monotonic()
        self.line('OVERWRITE', 'backup', f'{self.backup} (single previous-build copy; editor stays open)')
        marker = self.backup/RECORD
        if marker.exists():
            marker.unlink()
        self.mirror(self.installed, self.backup)
        self.compare_mirror(self.installed, self.backup)
        record = {**info, 'created': utc(), 'inventory_sha256': self.native_inventory(self.backup)}
        marker.write_text(json.dumps(record, indent=2) + '\n')
        self.backup_ready = True
        return f'open-editor backup verified by native file metadata comparison; build {info["build"]}; {time.monotonic()-started:.2f} s'

    def finish_backup(self):
        # Reconcile changes since the open-editor copy before any install write.
        self.backup_ready = False
        marker = self.backup/RECORD
        marker.unlink(missing_ok=True)
        self.mirror(self.installed, self.backup)
        self.compare_mirror(self.installed, self.backup)
        record = {**self.build_info(self.installed), 'created': utc(),
                  'inventory_sha256': self.native_inventory(self.backup)}
        marker.write_text(json.dumps(record, indent=2) + '\n')
        self.backup_ready = True
        return 'closed-editor delta mirrored and native comparison reports zero differences'

    def report_closed_time(self, visible=True):
        if self.closed_since is not None:
            elapsed = time.monotonic() - self.closed_since
            detail = f'{elapsed:.2f} s (close request to visible editor window; target <30 s)' if visible else f'at least {elapsed:.2f} s; visible editor window not verified'
            self.line('PASS' if visible and elapsed < 30 else 'WARN', 'editor closed seconds', detail)
            self.closed_since = None

    @staticmethod
    def extension_trees(root):
        base = root/'resources/app/extensions'
        found = {path.name: tree_digest(path) for path in sorted(base.glob('local.*')) if path.is_dir()}
        require('local.agent-browser' in found, f'local.agent-browser missing from {base}')
        return found

    def remember_logs(self):
        self.old_logs = {path.name for path in self.logs.iterdir() if path.is_dir()} if self.logs.is_dir() else set()

    def logs_check(self):
        folders = sorted((p for p in self.logs.iterdir() if p.is_dir()), key=lambda p: p.name) if self.logs.is_dir() else []
        if not folders:
            return False, False, 'no editor log folder yet'
        newest = folders[-1]
        if newest.name in self.old_logs:
            return False, False, f'no fresh restart log folder; latest is {newest.name}'
        activated = False
        for path in newest.rglob('*.log'):
            text = path.read_text(errors='replace')
            if path.name == 'exthost.log' and 'exthost' in str(path.parent).lower():
                activated |= any('local.agent-browser' in line and 'activat' in line.lower() and 'deactivat' not in line.lower() for line in text.splitlines())
            records = re.split(r'(?=^.*?\[(?:trace|debug|info|warn|warning|error)\])', text, flags=re.M | re.I)
            for record in records:
                first = record.splitlines()[0] if record.splitlines() else ''
                if re.search(r'\[error\]', first, re.I) and re.search(r'\blocal\.[a-z0-9_-]+', record, re.I):
                    return False, True, f'local extension error in {path}: {first[:240]}'
        return activated, False, f'{newest.name}: ' + ('browser activation entry; no local.* errors' if activated else 'waiting for local.agent-browser activation in exthost.log')

    def bounded_file_checks(self, deadline):
        receiver, sender = multiprocessing.Pipe(duplex=False)
        def inspect_files():
            try:
                try:
                    log_result = self.logs_check()
                except Exception as error:
                    log_result = (False, False, str(error))
                try:
                    matches = self.extension_trees(self.installed) == self.expected
                    integrity = (matches, 'installed local extension inventories/bytes match expected build' if matches else 'installed local extensions differ from expected build')
                except Exception as error:
                    integrity = (False, str(error))
                sender.send((log_result, integrity))
            finally:
                sender.close()
        worker = multiprocessing.get_context('fork').Process(target=inspect_files, daemon=True)
        try:
            worker.start(); sender.close()
            if receiver.poll(max(0, deadline-time.monotonic())):
                try:
                    return receiver.recv()
                except (EOFError, OSError) as error:
                    return (False, False, f'filesystem checker failed: {error}'), (False, 'filesystem checker exited without a result')
            return (False, False, 'filesystem checks exceeded post-check deadline'), (False, 'filesystem integrity check timed out')
        finally:
            receiver.close(); sender.close()
            if worker.pid is not None:
                if worker.is_alive():
                    worker.terminate()
                worker.join(timeout=.2)
                if worker.is_alive():
                    worker.kill(); worker.join(timeout=.2)

    def postcheck(self, label='post-check'):
        self.command_deadline = self.restart_deadline or (time.monotonic() + self.post_timeout)
        try:
            return self._postcheck(label, self.command_deadline)
        finally:
            self.command_deadline = None

    def _postcheck(self, label, deadline):
        final = {}
        while True:
            remaining = max(.05, deadline - time.monotonic())
            try:
                count = self.powershell(f'# MAIN_INSTALL_RUNNING\n({self.process_filter()} | Where-Object {{ $_.MainWindowHandle -ne 0 }}).Count', timeout=min(3, remaining))
                final['process'] = (int(count) > 0, f'installed editor windows: {count}')
                if final['process'][0]:
                    self.report_closed_time()
            except Exception as error:
                final['process'] = (False, str(error))
            (ready, terminal_log_error, evidence), integrity = self.bounded_file_checks(deadline)
            final['extensions log'] = (ready, evidence)
            final['extension integrity'] = integrity
            try:
                remaining = max(.05, deadline - time.monotonic())
                output = self.command(['agent-browser', 'tabs'], timeout=min(3, remaining),
                                      env={**os.environ, 'AGENT_BROWSER_SOCK': str(self.working_socket)})
                final['working bridge'] = (True, f'{self.working_socket}: tabs answered ({len(output.splitlines())} rows)')
            except Exception as error:
                final['working bridge'] = (False, str(error))
            if final['extensions log'][0]:
                if final['working bridge'][0]:
                    final['extensions log'] = (True, final['extensions log'][1] + '; activation completion verified by working bridge')
                else:
                    final['extensions log'] = (False, final['extensions log'][1] + '; completion not established without a responding bridge')
            if all(value[0] for value in final.values()) or terminal_log_error or not final['extension integrity'][0] or time.monotonic() >= deadline:
                break
            time.sleep(min(.2, max(0, deadline - time.monotonic())))
        for name, (passed, evidence) in final.items():
            self.line('PASS' if passed else 'FAIL', label + ' ' + name, evidence)
        return all(value[0] for value in final.values())

    def close_for_restore(self):
        if self.closed_since is None:
            self.closed_since = time.monotonic()
        self.closed = True
        self.line('OVERWRITE', 'close for rollback', f'close processes only from {self.installed}')
        processes = self.process_filter()
        self.powershell(f"# MAIN_INSTALL_CLOSE\n{processes} | Where-Object {{ $_.MainWindowHandle -ne 0 }} | ForEach-Object {{ $_.CloseMainWindow() }} | Out-Null; $t=(Get-Date).AddSeconds(15); do {{ $p={processes}; if ($p.Count) {{ Start-Sleep -Milliseconds 250 }} }} while ($p.Count -and (Get-Date) -lt $t); $p | Stop-Process -Force")
        self.closed = True
        self.wait_closed()
        return 'working app processes closed for restore'

    def reopen(self):
        self.remember_logs()
        self.restart_deadline = time.monotonic() + self.post_timeout
        self.command_deadline = self.restart_deadline
        try:
            folder = self.config.get('open_folder', '{USERPROFILE}').replace('{USERPROFILE}', self.win(self.user))
            exe = self.ps_quote(self.win(self.installed/self.exe))
            processes = self.process_filter()
            self.powershell(f'# MAIN_INSTALL_REOPEN\nif (-not @({processes} | Where-Object {{ $_.MainWindowHandle -ne 0 }}).Count) {{ Start-Process {exe} -ArgumentList {self.ps_quote(chr(34)+folder+chr(34))} }}')
            self.closed = False
            return f'reopened {self.installed/self.exe}'
        finally:
            self.command_deadline = None

    def rollback(self):
        self.validate_paths()
        marker = self.backup/RECORD
        record = json.loads(marker.read_text())
        if 'inventory_sha256' in record:
            valid = self.native_inventory(self.backup) == record['inventory_sha256']
        else:
            # The first installed wrapper wrote content digests. Validate legacy
            # backups before closing, then use the native restore comparison.
            valid = tree_digest(self.backup) == record['tree_sha256']
        require(valid, f'backup is incomplete or changed: {self.backup}')
        self.expected = self.extension_trees(self.backup)
        self.step('rollback close', self.close_for_restore)
        self.mirror(self.backup, self.installed, restoring=True)
        self.compare_mirror(self.backup, self.installed)
        self.step('rollback reopen', self.reopen)
        okay = self.postcheck('rollback check')
        require(okay, 'previous build restored, but rollback post-check failed; backup retained')
        self.line('PASS', 'rollback', f'working editor is back on previous build {record["build"]}; backup {self.backup}')
        return 0

    def package_install(self):
        namespace = runpy.run_path(str(self.repo/'build/package.py'))
        env = namespace['main'].__globals__
        original_close, original_install = env['close_erik'], env['install']

        def close_hook():
            self.step('restaged preflight', self.preflight)
            self.step('restaged freshness', self.freshness)
            self.expected = self.extension_trees(self.stage)
            if self.closed_since is None:
                self.closed_since = time.monotonic()
            self.closed = True
            self.line('OVERWRITE', 'close', f'package close also closes the test editor; working app: {self.installed}')
            original_close()
            self.step('closed-file backup gate', self.wait_closed)
            self.step('backup delta', self.finish_backup)

        def install_hook(paths):
            self.line('OVERWRITE', 'install', f'{self.installed} FROM {self.stage}')
            self.install_started = True
            return original_install(paths)

        def reopen_hook(paths):
            # Use the same bounded reopen for package finally and rollback.
            self.step('restart', self.reopen)

        env.update(close_erik=close_hook, install=install_hook, reopen_erik=reopen_hook)
        old_argv = sys.argv
        output = io.StringIO()
        try:
            sys.argv = [str(self.repo/'build/package.py'), '--restart']
            with redirect_stdout(output), redirect_stderr(output):
                namespace['main']()
        except BaseException as error:
            raise RuntimeError(f'package.py --restart failed: {error}; {output.getvalue()[-1200:]}') from error
        finally:
            sys.argv = old_argv
        return 'python3 -I build/package.py --restart completed with runtime close/install hooks; package.py unchanged'

    def status(self):
        self.line('STATUS', 'installed', f'{self.installed}; {self.build_info(self.installed)}')
        marker = self.backup/RECORD
        self.line('STATUS', 'backup', f'{self.backup}; {json.loads(marker.read_text())}' if marker.exists() else f'{self.backup}: none')
        return 0

    def run(self, action='install'):
        try:
            if action == 'status':
                return self.status()
            if action == 'rollback':
                self.step('heavy-build guard', self.acquire)
                return self.rollback()
            self.step('preflight', self.preflight)
            self.step('heavy-build guard', self.acquire)
            self.step('stage freshness', self.freshness)
            self.step('path safety', lambda: self.validate_paths(include_stage=True))
            self.step('backup', self.make_backup)
            self.step('install', self.package_install)
            if not self.postcheck():
                raise RuntimeError('new build failed post-check')
            self.line('PASS', 'install', 'working editor verified; one rollback copy retained')
            return 0
        except BaseException as error:
            self.line('FAIL', action, error)
            if action == 'install' and self.install_started and self.backup_ready:
                try:
                    self.rollback()
                    self.line('FAIL', 'install recovered', 'working editor is back on the previous build; installation rejected')
                    return 1
                except BaseException as rollback_error:
                    self.line('FAIL', 'automatic rollback', f'{rollback_error}; backup retained at {self.backup}')
                    if self.closed:
                        try:
                            self.step('reopen after rollback failure', self.reopen)
                        except BaseException as reopen_error:
                            self.line('FAIL', 'reopen after rollback failure', reopen_error)
                    return 2
            if self.closed:
                try:
                    self.reopen()
                except BaseException as reopen_error:
                    self.line('FAIL', 'reopen', reopen_error)
            return 1
        finally:
            self.report_closed_time(visible=False)
            if self.lock is not None:
                self.lock.close()
                self.lock = None


def dry_plan(repo, action):
    build = Path.home()/'agent-editor'/'build'
    installed = r'%LOCALAPPDATA%\Programs\AgentEditor'
    backup = r'%LOCALAPPDATA%\AgentEditorBackup\last-good'
    commands = [['cmd.exe', '/d', '/c', 'echo', '%' + key + '%'] for key in ('LOCALAPPDATA','APPDATA','USERPROFILE')]
    if action == 'status':
        commands += [['READ', installed + r'\resources\app\product.json'], ['READ', backup + '\\' + RECORD]]
    else:
        if action == 'install':
            commands += [['bash', str(repo/'browser/tools/preflight.sh'), str(build/'stage-source')],
                         ['CHECK', 'heavy-run lock is free; stage not older than compiled output'],
                         ['robocopy.exe', installed, backup, '/MIR', '/XJ', '(editor stays open)'],
                         ['robocopy.exe', installed, backup, '/MIR', '/L', '/XF', RECORD],
                         ['powershell.exe', 'native metadata inventory'],
                         ['python3', '-I', str(repo/'build/package.py'), '--restart', '(runtime hook: restaged checks while open; close; delta backup; install; reopen; closed seconds)'],
                         ['robocopy.exe', installed, backup, '/MIR', '/XJ', '(closed-editor delta)'],
                         ['robocopy.exe', installed, backup, '/MIR', '/L', '/XF', RECORD],
                         ['WRITE', backup + '\\' + RECORD, 'time/build/native metadata inventory'],
                         ['CHECK', 'restaged preflight/freshness before package mirror'],
                         ['OVERWRITE', installed, 'FROM staged app']]
        else:
            commands += [['CHECK', 'backup native inventory and heavy-run lock'], ['powershell.exe', 'close installed app processes only'],
                         ['robocopy.exe', backup, installed, '/MIR', '/XF', RECORD], ['powershell.exe', 'reopen installed app']]
        commands += [['CHECK', 'within 60s: process, fresh exthost activation/no local errors, extension bytes'],
                     ['env', 'AGENT_BROWSER_SOCK=' + str(Path.home()/'.local/state/agent-browser/sock'), 'agent-browser', 'tabs']]
        if action == 'install':
            commands += [['ON FAILURE', 'close; verified backup -> install with robocopy /MIR /XF ' + RECORD + '; reopen; repeat checks; exit nonzero']]
    for command in commands:
        print('DRY ' + shlex.join(command))
    return 0


def main():
    script = Path(sys.argv[1]).resolve()
    parser = argparse.ArgumentParser(description='Guarded working-editor install with one verified rollback copy.')
    parser.add_argument('action', nargs='?', choices=('install','rollback','status'), default='install')
    args = parser.parse_args(sys.argv[2:])
    repo = script.parents[2]
    if os.environ.get('MAIN_INSTALL_DRY') == '1':
        return dry_plan(repo, args.action)
    try:
        return Installer(repo).run(args.action)
    except Exception as error:
        print('FAIL setup: ' + ' '.join(str(error).split()))
        return 1


if __name__ == '__main__':
    sys.exit(main())
PY
