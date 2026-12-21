#!/usr/bin/env bash
# Isolated installer contract tests. No real package or Windows executable is loaded.
set -euo pipefail
export MAIN_INSTALL_TEST_WRAPPER="$(cd "$(dirname "$0")/../tools" && pwd)/main-install.sh"
exec python3 - <<'PY'
import contextlib
import fcntl
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import multiprocessing
import unittest
from unittest.mock import patch

WRAPPER = Path(os.environ['MAIN_INSTALL_TEST_WRAPPER'])
if not WRAPPER.is_file():
    raise SystemExit('wrapper not present; wait for browser/tools/main-install.sh')
source = WRAPPER.read_text().split("<<'PY'", 1)[1].split('\nPY', 1)[0]
module = {'__name__': 'test_module', '__file__': str(WRAPPER)}
exec(compile(source, str(WRAPPER), 'exec'), module)

FAKE = r'''#!/usr/bin/env python3
import hashlib, json, os, pathlib, shutil, sys, time
p = pathlib.Path
root = p(os.environ['FIXTURE'])
name = p(sys.argv[0]).name
args = sys.argv[1:]
with (root/'events').open('a') as f: f.write(json.dumps([name, args])+'\n')
if name == 'cmd.exe':
    s = ' '.join(args)
    for key, folder in [('LOCALAPPDATA','local'), ('APPDATA','roaming'), ('USERPROFILE','home')]:
        if '%'+key+'%' in s: print(root/folder)
elif name == 'wslpath': print(args[-1])
elif name == 'robocopy.exe':
    src, dst = map(p, args[:2])
    if '/L' in args:
        def inventory(folder):
            return {str(f.relative_to(folder)):(f.stat().st_size, f.stat().st_mtime_ns) for f in folder.rglob('*') if f.is_file() and f.name != '.main-install-backup.json'}
        sys.exit(0 if inventory(src) == inventory(dst) and not (root/'bad-compare').exists() else 1)
    if dst.exists(): shutil.rmtree(dst)
    assert '/MIR' in args, 'mirror flag required'
    ignore = shutil.ignore_patterns('.main-install-backup.json') if '/XF' in args and '.main-install-backup.json' in args else None
    shutil.copytree(src, dst, ignore=ignore)
    sys.exit(1)
elif name == 'powershell.exe':
    s = ' '.join(args)
    if 'MAIN_INSTALL_INVENTORY' in s:
        import re
        folder = p(re.search(r"\$root='([^']+)'", s).group(1))
        rows = [str(f.relative_to(folder))+'\0'+str(f.stat().st_size)+'\0'+str(f.stat().st_mtime_ns) for f in folder.rglob('*') if f.is_file() and f.name != '.main-install-backup.json']
        print(hashlib.sha256('\n'.join(sorted(rows)).encode()).hexdigest())
    elif 'MAIN_INSTALL_WAIT_CLOSED' in s: print('0')
    elif 'MAIN_INSTALL_RUNNING' in s: print('1')
    elif 'MAIN_INSTALL_REOPEN' in s:
        if (root/'stall-reopen').exists(): time.sleep(3)
        if (root/'stale-logs').exists(): sys.exit(0)
        count = root/'reopen-count'
        n = int(count.read_text())+1 if count.exists() else 1
        count.write_text(str(n))
        logs = root/('roaming/AgentEditor/logs/zz-fresh-%04d/window1/exthost' % n)
        logs.mkdir(parents=True, exist_ok=True)
        (logs/'exthost.log').write_text('ExtensionService#_doActivateExtension local.agent-browser, startup: false\n' if not (root/'bad-post').exists() or n > 1 else '[error] local.agent-browser activation failed\n')
    elif 'MAIN_INSTALL_CLOSE' in s:
        if (root/'fail-close').exists(): sys.exit('injected close failure after window closed')
    else: sys.exit('unexpected powershell script: '+s)
elif name == 'agent-browser':
    print(json.dumps({'ok': True, 'tabs': [{'id': 1, 'title': 'fixture'}]}))
else: sys.exit('unexpected command '+name)
'''
PACKAGE = r'''
from pathlib import Path
import os, shutil
ROOT = Path(os.environ['FIXTURE'])
STAGE = Path(os.environ['MAIN_INSTALL_BUILD_ROOT'])/'stage-source'
WORK = Path(os.environ['MAIN_INSTALL_BUILD_ROOT'])/'work'
CONFIG = {'exe':'AgentEditor.exe','product':{'nameShort':'AgentEditor','dataFolderName':'.agent-editor'}}
def event(s):
    with (ROOT/'events').open('a') as f: f.write(s+'\n')
def win_paths():
    return {'home': ROOT/'home', 'install': ROOT/'local/Programs/AgentEditor', 'user':ROOT/'roaming/AgentEditor/User', 'extensions':ROOT/'home/.agent-editor/extensions'}
def close_erik():
    event('package-close')
    if (ROOT/'change-at-close').exists():
        (win_paths()['install']/'changed-at-close.txt').write_text('latest installed file')
def reopen_erik(paths):
    event('package-reopen')
    import subprocess
    subprocess.run(['powershell.exe', '-Command', '# MAIN_INSTALL_REOPEN'], check=True)
def install(paths):
    event('package-install')
    backup = ROOT/'local/AgentEditorBackup/last-good'
    assert (backup/'AgentEditor.exe').read_bytes() == b'old-exe'
    assert (backup/'.main-install-backup.json').exists()
    shutil.rmtree(paths['install'])
    shutil.copytree(STAGE, paths['install'])
def main():
    event('package-main')
    paths = win_paths()
    close_erik()
    try: install(paths)
    finally: reopen_erik(paths)
'''

class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='main-install-test-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.repo = self.root/'repo'
        self.build = self.root/'build-root'
        self.installed = self.root/'local/Programs/AgentEditor'
        self.backup = self.root/'local/AgentEditorBackup/last-good'
        self.bin = self.root/'bin'
        self.bin.mkdir()
        for name in ['cmd.exe','wslpath','powershell.exe','robocopy.exe','agent-browser']:
            f = self.bin/name
            f.write_text('#!/bin/sh\ntest -n "$AGENT_BROWSER_SOCK" || exit 8\nprintf \'{"ok":true,"tabs":[]}\\n\'\n' if name == 'agent-browser' else FAKE)
            f.chmod(0o755)
        self.put(self.repo/'build/package.py', PACKAGE)
        self.put(self.repo/'build/config.json', json.dumps({'exe':'AgentEditor.exe','product':{'nameShort':'AgentEditor'},'open_folder':'{USERPROFILE}'}))
        self.put(self.repo/'browser/tools/preflight.sh', '#!/bin/sh\necho preflight >> "$FIXTURE/events"\ntest ! -e "$FIXTURE/bad-preflight"\n')
        (self.repo/'browser/tools/preflight.sh').chmod(0o755)
        self.put(self.repo/'browser/bin/agent-browser', FAKE)
        (self.repo/'browser/bin/agent-browser').chmod(0o755)
        self.put(self.installed/'AgentEditor.exe', b'old-exe')
        self.put(self.installed/'resources/app/product.json', '{"agentEditorBuild":"old-build"}')
        self.put(self.installed/'resources/app/extensions/local.agent-browser/package.json', '{"publisher":"local","name":"agent-browser","version":"1.0.0"}')
        self.put(self.installed/'resources/app/extensions/local.agent-browser/main.js', 'old-extension')
        self.original = self.tree(self.installed)
        stage = self.build/'stage-source'
        shutil.copytree(self.installed, stage)
        self.put(stage/'AgentEditor.exe', b'new-exe')
        self.put(stage/'resources/app/product.json', '{"agentEditorBuild":"new-build"}')
        self.put(stage/'resources/app/extensions/local.agent-browser/main.js', 'new-extension')
        self.put(self.build/'work/vscodium/vscode/out-vscode-min/vs/workbench/workbench.desktop.main.js', 'compiled')
        self.put(stage/'resources/app/out/vs/workbench/workbench.desktop.main.js', 'compiled')
        self.put(self.root/'roaming/AgentEditor/logs/old/window1/exthost/exthost.log', 'local.agent-browser activated')
        (self.root/'home').mkdir()
        (self.root/'guard').mkdir()
        (self.root/'proc').mkdir()
        self.env = patch.dict(os.environ, {'FIXTURE':str(self.root), 'PATH':str(self.bin)+':/usr/bin:/bin', 'MAIN_INSTALL_BUILD_ROOT':str(self.build), 'MAIN_INSTALL_POST_TIMEOUT':'1.0', 'MEM_GUARD_STATE':str(self.root/'guard'), 'AGENT_BROWSER_SOCKET':str(self.root/'working.sock')})
        self.env.start()
        self.addCleanup(self.env.stop)
        # Block any executable that escapes the explicit fake command allowlist.
        real_popen = subprocess.Popen
        def guarded(args, *a, **kw):
            self.assertFalse(kw.get('shell'), 'shell execution is forbidden in fixture')
            command = str(args[0])
            resolved = shutil.which(command) if '/' not in command else command
            allowed = {str(self.bin/n) for n in ['cmd.exe','wslpath','powershell.exe','robocopy.exe','agent-browser']}
            allowed |= {str(self.repo/'browser/tools/preflight.sh'), str(self.repo/'browser/bin/agent-browser')}
            if command == 'bash':
                self.assertEqual(str(args[1]), str(self.repo/'browser/tools/preflight.sh'))
                allowed.add(resolved)
            self.assertIn(resolved, allowed, 'non-fixture executable: '+command)
            return real_popen(args, *a, **kw)
        p = patch('subprocess.Popen', guarded)
        p.start()
        self.addCleanup(p.stop)

    def put(self, path, data):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data if isinstance(data, bytes) else data.encode())

    def tree(self, path):
        return {str(p.relative_to(path)):p.read_bytes() for p in path.rglob('*') if p.is_file()}

    def run_action(self, action):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            instance = module['Installer'](self.repo, build_root=self.build, out=out, proc_root=self.root/'proc')
            code = instance.run(action)
        return code, out.getvalue()

    def events(self):
        p = self.root/'events'
        return p.read_text() if p.exists() else ''

    def test_preflight_failure_stops_before_close_or_copy(self):
        self.put(self.root/'bad-preflight', '')
        code, output = self.run_action('install')
        self.assertNotEqual(code, 0, output)
        self.assertEqual(self.tree(self.installed), self.original)
        self.assertNotIn('MAIN_INSTALL_CLOSE', self.events())
        self.assertNotIn('robocopy.exe', self.events())
        self.assertNotIn('package-install', self.events())

    def test_backup_before_install_and_metadata(self):
        code, output = self.run_action('install')
        self.assertEqual(code, 0, output)
        saved = self.tree(self.backup)
        metadata = json.loads(saved.pop('.main-install-backup.json'))
        self.assertEqual(saved, self.original)
        self.assertTrue({'created','build','inventory_sha256'} <= metadata.keys())
        events = self.events()
        self.assertLess(events.index('robocopy.exe'), events.index('package-close'))
        self.assertLess(events.index('MAIN_INSTALL_WAIT_CLOSED'), events.rindex('robocopy.exe'))
        self.assertIn('editor closed seconds:', output)
        self.assertIn('also closes the test editor', output)
        self.assertLess(events.index('robocopy.exe'), events.index('package-install'))
        self.assertEqual(events.count('preflight\n'), 2)
        for label in ('OVERWRITE close:', 'OVERWRITE backup:', 'OVERWRITE install:'):
            self.assertIn(label, output)
        self.assertEqual((self.installed/'AgentEditor.exe').read_bytes(), b'new-exe')

    def test_post_failure_automatically_rolls_back(self):
        self.put(self.root/'bad-post', '')
        code, output = self.run_action('install')
        self.assertEqual(code, 1, output)
        self.assertIn('package-install', self.events())
        self.assertEqual(self.tree(self.installed), self.original)

    def test_rollback_restores_bytes_and_excludes_metadata(self):
        code, output = self.run_action('install')
        self.assertEqual(code, 0, output)
        self.put(self.installed/'extraneous.txt', 'must disappear')
        self.put(self.installed/'AgentEditor.exe', b'corrupted')
        code, output = self.run_action('rollback')
        self.assertEqual(code, 0, output)
        self.assertEqual(self.tree(self.installed), self.original)
        self.assertFalse((self.installed/'.main-install-backup.json').exists())

    def test_status_reports_install_and_backup_without_mutation(self):
        before = self.tree(self.installed)
        code, output = self.run_action('status')
        self.assertEqual(code, 0, output)
        self.assertIn(str(self.installed), output)
        self.assertIn('backup', output.lower())
        self.assertEqual(self.tree(self.installed), before)
        self.assertNotIn('robocopy.exe', self.events())
        self.assertNotIn('MAIN_INSTALL_CLOSE', self.events())

    def test_stale_stage_stops_before_install(self):
        target = self.build/'stage-source/resources/app/out/vs/workbench/workbench.desktop.main.js'
        os.utime(target, (1, 1))
        code, output = self.run_action('install')
        self.assertNotEqual(code, 0, output)
        self.assertEqual(self.tree(self.installed), self.original)
        self.assertNotIn('package-main', self.events())

    def test_old_activation_logs_cannot_pass_postcheck(self):
        self.put(self.root/'stale-logs', '')
        code, output = self.run_action('install')
        self.assertNotEqual(code, 0, output)
        self.assertIn('package-install', self.events())
        self.assertIn('fresh', output.lower())
        self.assertEqual(self.tree(self.installed), self.original)

    def test_dry_mode_prints_commands_without_execution(self):
        out = io.StringIO()
        for action in ('install','rollback','status'):
            with patch.dict(os.environ, {'MAIN_INSTALL_DRY':'1'}), patch('sys.argv', ['-', str(WRAPPER), action]), patch('subprocess.Popen', side_effect=AssertionError('dry mode executed subprocess')), contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
                try:
                    exec(compile(source, str(WRAPPER), 'exec'), {'__name__':'__main__', '__file__':str(WRAPPER)})
                except SystemExit as exc:
                    self.assertIn(exc.code, (None, 0), out.getvalue())
        self.assertTrue(out.getvalue().strip(), 'dry mode must print planned commands')
        self.assertEqual(self.events(), '')
        self.assertEqual(self.tree(self.installed), self.original)

    def test_raw_compiler_stops_install(self):
        self.put(self.root/'proc/1234/cmdline', b'/usr/bin/rustc\0project.rs\0')
        code, output = self.run_action('install')
        self.assertEqual(code, 1, output)
        self.assertIn('1234', output)
        self.assertNotIn('package-main', self.events())
        self.assertEqual(self.tree(self.installed), self.original)

    def test_aliased_backup_refused_before_close(self):
        self.backup.parent.mkdir(parents=True)
        self.backup.symlink_to(self.installed, target_is_directory=True)
        code, output = self.run_action('install')
        self.assertEqual(code, 1, output)
        self.assertNotIn('package-main', self.events())
        self.assertEqual(self.tree(self.installed), self.original)

    def test_failed_automatic_rollback_attempts_reopen(self):
        self.put(self.root/'bad-post', '')
        out = io.StringIO()
        instance = module['Installer'](self.repo, build_root=self.build, out=out, proc_root=self.root/'proc')
        original_mirror = instance.mirror
        def fail_restore(source, target, *, restoring=False):
            if restoring:
                raise OSError('injected restore-copy failure')
            return original_mirror(source, target, restoring=restoring)
        instance.mirror = fail_restore
        code = instance.run('install')
        self.assertEqual(code, 2, out.getvalue())
        self.assertIn('reopen after rollback failure', out.getvalue())
        self.assertGreaterEqual(self.events().count('MAIN_INSTALL_REOPEN'), 2)
        self.assertTrue((self.backup/'.main-install-backup.json').exists())

    def test_filesystem_check_deadline_ends_worker(self):
        out = io.StringIO()
        instance = module['Installer'](self.repo, build_root=self.build, out=out, proc_root=self.root/'proc')
        instance.post_timeout = .1
        instance.expected = instance.extension_trees(self.installed)
        instance.powershell = lambda *a, **kw: '1'
        instance.logs_check = lambda: time.sleep(3)
        started = time.monotonic()
        self.assertFalse(instance.postcheck())
        self.assertLess(time.monotonic() - started, 1)
        self.assertEqual(multiprocessing.active_children(), [])
        self.assertIn('deadline', out.getvalue())

    def test_status_reports_both_builds_and_times(self):
        code, output = self.run_action('install')
        self.assertEqual(code, 0, output)
        installed_before, backup_before = self.tree(self.installed), self.tree(self.backup)
        code, output = self.run_action('status')
        self.assertEqual(code, 0, output)
        self.assertIn('new-build', output)
        self.assertIn('old-build', output)
        self.assertIn('created', output)
        self.assertIn('product_time', output)
        self.assertEqual(self.tree(self.installed), installed_before)
        self.assertEqual(self.tree(self.backup), backup_before)

    def test_reopen_commands_share_the_postcheck_deadline(self):
        self.put(self.root/'stall-reopen', '')
        out = io.StringIO()
        instance = module['Installer'](self.repo, build_root=self.build, out=out, proc_root=self.root/'proc')
        instance.post_timeout = .25
        started = time.monotonic()
        with self.assertRaises(subprocess.TimeoutExpired):
            instance.reopen()
        self.assertLess(time.monotonic()-started, 1)
        self.assertIsNone(instance.command_deadline)
        self.assertIn('MAIN_INSTALL_REOPEN', self.events())

    def test_changed_file_at_close_is_saved_before_install(self):
        self.put(self.root/'change-at-close', '')
        code, output = self.run_action('install')
        self.assertEqual(code, 0, output)
        self.assertEqual((self.backup/'changed-at-close.txt').read_text(), 'latest installed file')
        code, output = self.run_action('rollback')
        self.assertEqual(code, 0, output)
        self.assertEqual((self.installed/'changed-at-close.txt').read_text(), 'latest installed file')

    def test_native_compare_failure_never_closes_or_installs(self):
        self.put(self.root/'bad-compare', '')
        code, output = self.run_action('install')
        self.assertEqual(code, 1, output)
        self.assertNotIn('package-close', self.events())
        self.assertNotIn('package-install', self.events())
        self.assertFalse((self.backup/'.main-install-backup.json').exists())

    def test_backup_never_reads_app_content_through_wsl(self):
        instance = module['Installer'](self.repo, build_root=self.build, out=io.StringIO(), proc_root=self.root/'proc')
        with patch.dict(module, {'tree_digest': lambda path: (_ for _ in ()).throw(AssertionError('WSL content scan'))}):
            instance.make_backup()
            instance.finish_backup()
        self.assertTrue(instance.backup_ready)

    def test_idle_esbuild_service_is_not_a_compile(self):
        self.put(self.root/'proc/1234/cmdline', b'/usr/bin/esbuild\0--service=0.25.0\0')
        code, output = self.run_action('install')
        self.assertEqual(code, 0, output)

    def test_backup_corruption_refuses_rollback_before_close(self):
        code, output = self.run_action('install')
        self.assertEqual(code, 0, output)
        self.put(self.backup/'AgentEditor.exe', b'broken-backup')
        before = self.events().count('MAIN_INSTALL_CLOSE')
        code, output = self.run_action('rollback')
        self.assertEqual(code, 1, output)
        self.assertEqual(self.events().count('MAIN_INSTALL_CLOSE'), before)
        self.assertEqual((self.installed/'AgentEditor.exe').read_bytes(), b'new-exe')

    def test_legacy_backup_can_still_restore(self):
        code, output = self.run_action('install')
        self.assertEqual(code, 0, output)
        marker = self.backup/'.main-install-backup.json'
        record = json.loads(marker.read_text())
        record.pop('inventory_sha256')
        record['tree_sha256'] = module['tree_digest'](self.backup)
        marker.write_text(json.dumps(record))
        code, output = self.run_action('rollback')
        self.assertEqual(code, 0, output)
        self.assertEqual(self.tree(self.installed), self.original)

    def test_slow_open_backup_is_excluded_from_closed_seconds(self):
        out = io.StringIO()
        instance = module['Installer'](self.repo, build_root=self.build, out=out, proc_root=self.root/'proc')
        original_backup = instance.make_backup
        clock = time.monotonic
        offset = [0]
        def slow_backup():
            result = original_backup()
            offset[0] += 180
            return result
        instance.make_backup = slow_backup
        with patch('time.monotonic', lambda: clock()+offset[0]):
            code = instance.run('install')
        self.assertEqual(code, 0, out.getvalue())
        self.assertIn('PASS editor closed seconds:', out.getvalue())
        self.assertIn('visible editor window', out.getvalue())

    def test_partial_rollback_close_failure_still_reopens(self):
        code, output = self.run_action('install')
        self.assertEqual(code, 0, output)
        self.put(self.root/'fail-close', '')
        before = self.events().count('MAIN_INSTALL_REOPEN')
        code, output = self.run_action('rollback')
        self.assertEqual(code, 1, output)
        self.assertGreater(self.events().count('MAIN_INSTALL_REOPEN'), before)
        self.assertIn('editor closed seconds:', output)

    def test_exhausted_reopen_reports_unverified_downtime(self):
        code, output = self.run_action('install')
        self.assertEqual(code, 0, output)
        self.put(self.root/'stall-reopen', '')
        code, output = self.run_action('rollback')
        self.assertEqual(code, 1, output)
        self.assertIn('WARN editor closed seconds: at least', output)
        self.assertIn('visible editor window not verified', output)

    def test_heavy_lock_stops_install(self):
        with (self.root/'guard/heavy.lock').open('w') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            code, output = self.run_action('install')
        self.assertNotEqual(code, 0, output)
        self.assertEqual(self.tree(self.installed), self.original)
        self.assertNotIn('package-install', self.events())

suite = unittest.defaultTestLoader.loadTestsFromTestCase(InstallerTests)
result = unittest.TextTestRunner(verbosity=2).run(suite)
print(f'{result.testsRun-len(result.failures)-len(result.errors)}/{result.testsRun} passed', flush=True)
raise SystemExit(not result.wasSuccessful())
PY
