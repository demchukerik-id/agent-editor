#!/usr/bin/env bash
# No editor and no live state: every bridge operation traverses a real temporary socket.
set -euo pipefail
BROWSER_TEST_DIR=$(cd "$(dirname "$0")" && pwd)
export BROWSER_TEST_DIR
exec python3 - <<'PY'
import atexit
import signal
import concurrent.futures
from contextlib import redirect_stdout, redirect_stderr
import io
from unittest.mock import patch
import json
import os
from pathlib import Path
import runpy
import socket
import stat
import subprocess
import sys
import tempfile
import threading
import time

tests = Path(os.environ['BROWSER_TEST_DIR'])
cli = tests.parent / 'bin/agent-browser'
passed = 0


def check(name, fn):
    global passed
    fn()
    passed += 1
    print('PASS ' + name, flush=True)


def equal(actual, expected):
    assert actual == expected, (actual, expected)


helpers = []

def group_members(group):
    members = []
    for entry in Path('/proc').iterdir():
        if not entry.name.isdigit():
            continue
        try:
            fields = (entry/'stat').read_text().rsplit(')', 1)[1].split()
            if int(fields[2]) == group:
                members.append(int(entry.name))
        except (FileNotFoundError, ProcessLookupError):
            pass
    return members


def stop_helper(process):
    if process.poll() is None:
        process.terminate()
    try:
        output = process.communicate(timeout=6)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        output = process.communicate(timeout=3)
    # A failed helper may have exited before reaping its relay.
    if group_members(process.pid):
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    return output


def cleanup():
    for process in helpers:
        stop_helper(process)


atexit.register(cleanup)
for signum in (signal.SIGINT, signal.SIGTERM):
    signal.signal(signum, lambda number, _frame: sys.exit(128 + number))


with tempfile.TemporaryDirectory(prefix='agent-browser-cli-') as tmp:
    root = Path(tmp)
    sock = root / 'sock'
    os.environ['AGENT_BROWSER_SOCK'] = str(sock)  # Also pin in-process runpy helpers.
    env = {**os.environ, 'AGENT_BROWSER_SOCK': str(sock), 'PYTHONDONTWRITEBYTECODE': '1'}

    def run(*args, code=0, timeout=8):
        p = subprocess.run([sys.executable, str(cli), *args], env=env, text=True,
                           capture_output=True, timeout=timeout)
        equal(p.returncode, code)
        if code:
            assert p.stderr.startswith('agent-browser: '), p.stderr
            equal(len(p.stderr.splitlines()), 1)
            equal(p.stdout, '')
        else:
            equal(p.stderr, '')
        return p.stdout.strip() if not code else p.stderr.strip()

    outbox = root / 'outbox.jsonl'
    lines = [{'type':'page','url':'https://a.test/1','title':'First\tpage','receivedAt':'2026-01-01T10:00:00.000Z'},
             {'type':'page','url':'https://a.test/2','title':'Second','receivedAt':'2026-01-01T12:00:00.000Z'}]
    outbox.write_text('\n'.join(json.dumps(l) for l in lines) + '\nnot json\n')
    sent_env = {**env, 'AGENT_EDITOR_LINK_OUTBOX': str(outbox)}
    def sent(*args):
        p = subprocess.run([sys.executable, str(cli), 'sent', *args], env=sent_env, text=True, capture_output=True, timeout=8)
        equal(p.returncode, 0); equal(p.stderr, '')
        return p.stdout.splitlines()
    before = outbox.read_bytes()
    check('sent prints time, title, url per page and skips bad lines', lambda: equal(sent(), ['2026-01-01T10:00:00.000Z\tFirst page\thttps://a.test/1', '2026-01-01T12:00:00.000Z\tSecond\thttps://a.test/2']))
    check('sent --since filters older pages', lambda: equal(sent('--since', '2026-01-01T11:00:00Z'), ['2026-01-01T12:00:00.000Z\tSecond\thttps://a.test/2']))
    check('sent --since rejects a bad time', lambda: equal(subprocess.run([sys.executable, str(cli), 'sent', '--since', 'x'], env=sent_env, capture_output=True).returncode, 2))
    def follow():
        q = subprocess.Popen([sys.executable, str(cli), 'sent', '--follow', '--since', '2026-01-01T13:00:00Z'], env=sent_env, stdout=subprocess.PIPE, text=True)
        try:
            time.sleep(1)
            with open(outbox, 'a') as f:
                f.write(json.dumps({'type':'page','url':'https://a.test/3','title':'Third','receivedAt':'2026-01-01T13:30:00.000Z'}) + '\n')
            equal(q.stdout.readline().rstrip('\n'), '2026-01-01T13:30:00.000Z\tThird\thttps://a.test/3')
        finally:
            q.kill(); q.wait()
    check('sent --follow prints lines appended later', follow)
    check('sent never modifies the outbox', lambda: equal(outbox.read_bytes()[:len(before)], before))

    for selected in (None, '', str(Path.home()/'.local/state/agent-browser/sock'), str(Path.home()/'.local/state/agent-browser-test/sock')):
        rejected_env = dict(env)
        if selected is None:
            rejected_env.pop('AGENT_BROWSER_SOCK', None)
        else:
            rejected_env['AGENT_BROWSER_SOCK'] = selected
        rejected = subprocess.run([sys.executable, str(tests/'fake-bridge.py'), str(cli)],
                                  env=rejected_env, capture_output=True, text=True, timeout=3)
        check('fake bridge refuses missing or live socket: ' + str(selected), lambda rejected=rejected: (
            equal(rejected.returncode != 0, True), equal(rejected.stdout, ''),
            equal(rejected.stderr.startswith('fake-bridge:'), True)))
    check('missing bridge is a clear single-line error', lambda: run('tabs', code=1))
    for args in [[], ['unknown'], ['click', 't1', '0'], ['click', 't1', 'oops'],
                 ['type', 't1', '2'], ['key', 't1', 'NotAKey'], ['key', 't1', 'Bogus+A'],
                 ['wait', 't1', 'hi', '--timeout', 'nan'], ['wait', 't1', 'hi', '--timeout', '0'],
                 ['open', 'url', '--profile']]:
        check('wrong use exits 2: ' + ' '.join(args), lambda args=args: run(*args, code=2))

    # Stale socket recovery, real socket permissions, and refusal to replace a live owner.
    stale = socket.socket(socket.AF_UNIX); stale.bind(str(sock)); stale.close()
    fake = subprocess.Popen([sys.executable, str(tests/'fake-bridge.py'), str(cli)], env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
    helpers.append(fake)
    try:
        deadline = time.monotonic() + 5
        while True:
            probe = socket.socket(socket.AF_UNIX)
            try:
                probe.connect(str(sock)); break
            except (FileNotFoundError, ConnectionRefusedError):
                assert time.monotonic() < deadline, 'relay never became ready'
                time.sleep(.02)
            finally:
                probe.close()
        check('relay replaced stale socket and set mode 0600 in a 0700 folder',
              lambda: (equal(stat.S_IMODE(sock.stat().st_mode), 0o600),
                       equal(stat.S_IMODE(root.stat().st_mode), 0o700)))
        competing = subprocess.run([sys.executable, str(cli), 'relay'], env=env, input='',
                                   capture_output=True, text=True, timeout=3)
        check('second relay cannot replace a live relay socket', lambda: equal(competing.returncode, 1))
        check('tabs starts empty', lambda: equal(run('tabs'), ''))
        check('open defaults to a background tab', lambda: equal(run('open','https://fixture.invalid'), 't1'))
        check('background tab is not active', lambda: equal(run('tabs').split('\t')[1], '-'))
        check('open --show requests foreground', lambda: equal(run('open','https://long.invalid','--show','--full'), 't2'))
        check('agent tabs default lite and --full opts out', lambda: equal([line.split('\t')[-1] for line in run('tabs').splitlines()], ['lite','full']))
        check('foreground tab is active', lambda: equal(run('tabs').splitlines()[1].split('\t')[1], '*'))
        check('read prints title, URL and numbered controls', lambda: (
            equal('Title: Fixture' in run('read','t1'), True),
            equal('[2] input text "Email"' in run('read','t1'), True)))
        check('read is capped and --full lifts the cap', lambda: (
            equal(len(run('read','t2')) < 6100, True),
            equal(len(run('read','t2','--full')) > 7000, True)))
        text = 'test "quote" \\ newline\n@example.invalid'
        check('type and Enter preserve literal text', lambda: equal(run('type','t1','2',text,'--enter'), 'type: trusted input'))
        stats = json.loads(run('eval','t1','__stats__'))
        check('type uses focus + insertText + real Enter events', lambda: (
            equal(stats['input'], text), equal([k['type'] for k in stats['keys']], ['keyDown','keyUp']),
            equal(stats['keys'][0]['key'], 'Enter'), equal(stats['keys'][0]['text'], '\r')))
        check('click accepts an element from read', lambda: equal(run('click','t1','3'), 'click: trusted input'))
        stats = json.loads(run('eval','t1','__stats__'))
        check('click scrolls and dispatches mouse moved, pressed, released', lambda: (
            equal([m['type'] for m in stats['mouse']], ['mouseMoved','mousePressed','mouseReleased']),
            equal(stats['mouse'][1]['x'], 60), equal(stats['mouse'][1]['button'], 'left'),
            equal('scrollIntoView' in stats['expressions'][-2], True),
            equal(any('el.click(' in e for e in stats['expressions']), False)))
        check('wait succeeds when text is present', lambda: run('wait','t1','Signed in','--timeout','.2'))
        check('wait times out with one clear error', lambda: run('wait','t1','never present','--timeout','.15',code=1))
        check('key supports control shortcuts', lambda: equal(run('key','t1','Ctrl+A'), 'key: trusted input'))
        stats = json.loads(run('eval','t1','__stats__'))
        check('control shortcut carries native CDP modifiers', lambda: (
            equal(stats['keys'][-2]['modifiers'], 2), equal(stats['keys'][-2]['code'], 'KeyA')))
        check('key supports ordinary printable text', lambda: run('key','t1','x'))
        check('key supports literal plus and the Ctrl++ shortcut', lambda: (run('key','t1','+'),run('key','t1','Ctrl++')))
        stats = json.loads(run('eval','t1','__stats__'))
        check('plus uses the physical Equal key with Ctrl and Shift',lambda:(equal(stats['keys'][-2]['key'],'+'),equal(stats['keys'][-2]['code'],'Equal'),equal(stats['keys'][-2]['windowsVirtualKeyCode'],187),equal(stats['keys'][-2]['modifiers'],10)))
        check('eval prints JSON values', lambda: equal(run('eval','t1','1 + 2'), '3'))
        check('eval preserves structured JSON', lambda: equal(json.loads(run('eval','t1','{"answer":42}')), {'answer':42}))
        check('eval represents undefined as null', lambda: equal(run('eval','t1','undefined'), 'null'))
        check('JavaScript exceptions are single-line CLI errors', lambda: run('eval','t1','throw new Error("no")',code=1))
        shot = root/'page.png'
        check('shot writes a PNG file', lambda: (run('shot','t1',str(shot)), equal(shot.read_bytes()[:8], b'\x89PNG\r\n\x1a\n')))
        check('shot reports a missing output directory', lambda: run('shot','t1',str(root/'missing/page.png'),code=1))
        check('background read, type, wait, click and screenshot preserve the shown tab', lambda: equal([line.split('\t')[1] for line in run('tabs').splitlines()], ['-','*']))
        check('show brings the same tab forward', lambda: (run('show','t1'), equal(run('tabs').splitlines()[0].split('\t')[1], '*')))
        check('shown lite tab is full and reloaded exactly once', lambda: (
            equal(run('tabs').splitlines()[0].split('\t')[-1], 'full'),
            equal(json.loads(run('eval','t1','__stats__'))['reloads'], 1)))
        check('show invalidates old numbered actions', lambda: equal('read the page again' in run('click','t1','1',code=1), True))
        check('showing a full tab again does not reload', lambda: (run('show','t1'), equal(json.loads(run('eval','t1','__stats__'))['reloads'], 1)))
        check('showing an open --full tab does not reload', lambda: (run('show','t2'), equal(json.loads(run('eval','t2','__stats__'))['reloads'], 0)))
        check('goto navigates and waits for document complete', lambda: run('goto','t1','https://fixture.invalid/next'))
        check('goto updates the tab URL', lambda: equal('https://fixture.invalid/next' in run('tabs'), True))
        check('navigation invalidates the numbered snapshot', lambda: run('click','t1','1',code=1))
        check('goto exposes navigation errors', lambda: run('goto','t1','https://navigation-error.invalid',code=1))
        check('read again restores numbered controls', lambda: (run('read','t1'), run('click','t1','1')))
        check('stale/unknown element is an error', lambda: (run('read','t1'), run('click','t1','999',code=1)))
        check('unknown tab is an error', lambda: run('read','t999',code=1))
        check('open failure is an error', lambda: run('open','https://bad.invalid',code=1))
        check('close removes the tab', lambda: (run('close','t2'), equal(len(run('tabs').splitlines()), 1)))
        check('closed tab cannot be reused', lambda: run('show','t2',code=1))
        check('ids are not reused after close', lambda: equal(run('open','about:blank'), 't3'))

        def raw(message):
            with socket.socket(socket.AF_UNIX) as c:
                c.settimeout(3); c.connect(str(sock)); c.sendall((json.dumps(message)+'\n').encode())
                return json.loads(c.makefile('rb').readline())
        # Hidden tabs acknowledge trusted events but drop them, like background Chrome pages.
        hidden = run('open','https://hidden.invalid')
        check('fixture can mark a page hidden', lambda: equal(raw({'id':1,'op':'fixture.hidden','tab':hidden})['ok'], True))
        run('read',hidden)
        check('hidden click uses in-page navigation', lambda: (
            equal(run('click',hidden,'1'), 'click: in-page'),
            equal('URL: https://fixture.invalid/docs' in run('read',hidden), True)))
        hidden_text = 'hidden "quote" \\ newline\n@example.invalid'
        check('hidden native type and Enter submit the literal value', lambda: (
            equal(run('type',hidden,'2',hidden_text,'--enter'), 'type: in-page'),
            equal(json.loads(run('eval',hidden,'__stats__'))['input'], hidden_text),
            equal('Signed in as ' + hidden_text in run('read',hidden), True)))
        check('hidden Ctrl+A and printable key replace the selection', lambda: (
            equal(run('key',hidden,'Ctrl+A'), 'key: in-page'),
            equal(run('key',hidden,'x'), 'key: in-page'),
            equal(json.loads(run('eval',hidden,'__stats__'))['input'], 'x')))
        check('hidden type replaces the selected native value', lambda: (
            run('key',hidden,'Ctrl+A'), run('type',hidden,'2','replacement'),
            equal(json.loads(run('eval',hidden,'__stats__'))['input'], 'replacement')))
        check('hidden Backspace edits then Enter submits', lambda: (
            run('key',hidden,'Backspace'), run('key',hidden,'Enter'),
            equal(json.loads(run('eval',hidden,'__stats__'))['input'], 'replacemen')))
        check('hidden wait finds body text', lambda: run('wait',hidden,'Signed in as replacemen','--timeout','.2'))
        check('hidden click submits the current value', lambda: equal(run('click',hidden,'3'), 'click: in-page'))
        before = json.loads(run('eval',hidden,'__stats__'))
        check('hidden stale click and type and unsupported shortcut fail clearly', lambda: (
            run('click',hidden,'999',code=1), run('type',hidden,'999','bad',code=1),
            run('key',hidden,'Ctrl+z',code=1)))
        after = json.loads(run('eval',hidden,'__stats__'))
        mutations = [e for e in after['expressions'][len(before['expressions']):]
                     if any('/* agent-browser:' + action + ' */' in e for action in ('click','type','key'))]
        check('failed hidden mutations are never retried', lambda: (
            equal(len(mutations), 3), equal(after['input'], before['input'])))
        check('hidden actions send zero trusted Input calls', lambda: (
            equal([c for c in after['calls'] if c['method'].startswith('Input.')], []),
            equal(after['mouse'], []), equal(after['keys'], [])))
        evaluations = [c['params'] for c in after['calls'] if c['method'] == 'Runtime.evaluate']
        check('helpers are synchronous while user eval awaits promises', lambda: (
            equal(all(e['awaitPromise'] is False for e in evaluations if e['expression'] != '__stats__'), True),
            equal(all(e['awaitPromise'] is True for e in evaluations if e['expression'] == '__stats__'), True)))
        check('wait uses hidden-safe body text fallback', lambda: equal(any(
            '/* agent-browser:text */ ((document.body?.innerText || "").trim() ? document.body.innerText : document.body?.textContent || "").includes('
            in e['expression'] for e in evaluations), True))
        # Prove the fake itself drops every trusted Input event while hidden.
        for method, params in [('Input.insertText', {'text':'BAD'}),
                               ('Input.dispatchKeyEvent', {'type':'keyDown','key':'x'}),
                               ('Input.dispatchMouseEvent', {'type':'mouseReleased'})]:
            equal(raw({'id':1,'op':'cdp','tab':hidden,'method':method,'params':params})['ok'], True)
        dropped = json.loads(run('eval',hidden,'__stats__'))
        check('hidden fixture silently drops trusted input', lambda: (
            equal(dropped['input'], after['input']), equal(dropped['mouse'], []), equal(dropped['keys'], [])))
        run('close',hidden)
        check('lite command switches both ways', lambda: (run('lite','t1','off'), equal(run('tabs').splitlines()[0].split('\t')[-1], 'full'), run('lite','t1','on')))
        run('read','t1')
        raw({'id':1,'op':'fixture.sleep','tab':'t1'})
        check('sleep invalidates click and type numbers until read again', lambda: (equal('read the page again' in run('click','t1','1',code=1), True), run('type','t1','2','x',code=1), run('read','t1'), run('type','t1','2','x')))
        raw({'id':1,'op':'fixture.sleep','tab':'t1','fail':True})
        check('failed wake reports asleep or closed', lambda: equal('asleep or closed' in run('read','t1',code=1), True))
        check('profiles lists profile names and stable ids', lambda: equal(run('profiles'), 'Work\twork-id\nPersonal\tpersonal-id'))
        profiled=run('open','https://work.invalid','--profile','Work')
        check('open --profile passes the selected profile through', lambda: equal(json.loads(run('eval',profiled,'__stats__'))['profile'], 'work-id'))
        before_profiles=run('tabs')
        check('unknown profile fails without opening a default tab', lambda: (equal('Unknown browser profile' in run('open','https://unknown.invalid','--profile','Unknown',code=1), True), equal(run('tabs'),before_profiles)))
        raw({'id':1,'op':'fixture.accounts','enabled':False})
        check('profiles fails clearly on an editor without accounts', lambda: equal('not supported' in run('profiles',code=1), True))
        check('named open fails without accounts and creates no tab', lambda: (equal('not supported' in run('open','https://work.invalid','--profile','Work',code=1), True), equal(run('tabs'),before_profiles)))
        raw({'id':1,'op':'fixture.accounts','enabled':True})
        run('close',profiled)
        check('unknown bridge operation returns a protocol error', lambda: equal(raw({'id':1,'op':'unknown','tab':'t1'})['ok'], False))
        check('invalid request returns a protocol error', lambda: equal(raw({'id':1,'bad':'x'})['ok'], False))
        def parallel():
            with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
                results=list(pool.map(lambda n:raw({'id':1,'op':'fixture.echo','value':n}),range(36)))
            equal([r['echo'] for r in results],list(range(36)))
            assert all(r['id']==1 and r['ok'] for r in results)
        check('36 concurrent clients cannot collide on request id 1', parallel)
        def reversed_replies():
            clients=[]
            try:
                for n in range(3):
                    c=socket.socket(socket.AF_UNIX);c.settimeout(3);c.connect(str(sock))
                    c.sendall((json.dumps({'id':7,'op':'fixture.hold','value':n})+'\n').encode());clients.append(c)
                # Readiness here only means all requests reached the extension, not a timed guess.
                time.sleep(.05)
                raw({'id':8,'op':'fixture.release'})
                for n,c in enumerate(clients):equal(json.loads(c.makefile('rb').readline()),{'id':7,'ok':True,'echo':n})
            finally:
                for c in clients:c.close()
        check('out-of-order extension replies return to the right client', reversed_replies)
        check('goto load polling has a 30-second bound', lambda: run('goto','t3','https://never-load.invalid',code=1,timeout=34))
    finally:
        out, err = stop_helper(fake)
        assert not out, out
        assert not err, err
    check('relay exits on stdin EOF and removes its socket', lambda: equal(sock.exists(), False))
    check('relay stopped means bridge unavailable', lambda: run('tabs',code=1))

    def drip_reply():
        with socket.socket(socket.AF_UNIX) as server:
            server.bind(str(sock));server.listen(1)
            def serve():
                c,_=server.accept()
                with c:
                    c.makefile('rb').readline()
                    reply=(json.dumps({'id':1,'ok':True,'result':{'result':{'value':True}},'padding':'x'*65536})+'\n').encode()
                    try:
                        for offset in range(0,len(reply),64):c.sendall(reply[offset:offset+64]);time.sleep(.0001)
                    except (BrokenPipeError,ConnectionResetError):pass
            thread=threading.Thread(target=serve,daemon=True);thread.start()
            try:run('wait','t1','hi','--timeout','.02',code=1)
            finally:thread.join(timeout=2);sock.unlink()
    check('deadline holds even while a partial reply keeps streaming',drip_reply)

    # A stale non-socket path must survive unchanged.
    sock.write_text('keep me')
    p=subprocess.run([sys.executable,str(cli),'relay'],env=env,input='',capture_output=True,text=True,timeout=3)
    check('relay preserves an unrelated file at its socket path', lambda: (equal(p.returncode,1),equal(sock.read_text(),'keep me')))
    sock.unlink()
    root.chmod(0o755)
    p=subprocess.run([sys.executable,str(cli),'relay'],env=env,input='',capture_output=True,text=True,timeout=3)
    check('relay rejects a world-accessible socket folder',lambda:equal(p.returncode,1))
    root.chmod(0o700)
    # Exercise actual live-suite routing with subprocess.run replaced: no editor is contacted.
    live_source = (tests/'test-live.sh').read_text().split("<<'PY'\n", 1)[1].rsplit('\nPY', 1)[0]
    fake_home = root/'routing-home'
    test_socket = fake_home/'.local/state/agent-browser-test/sock'
    working_socket = fake_home/'.local/state/agent-browser/sock'

    def routing(arguments, ambient, selected):
        calls = []
        def blocked(command, **kwargs):
            calls.append(kwargs['env']['AGENT_BROWSER_SOCK'])
            return subprocess.CompletedProcess(command, 1, '', 'agent-browser: injected unavailable')
        environment = dict(os.environ)
        environment.pop('AGENT_BROWSER_SOCK', None)
        if ambient is not None:
            environment['AGENT_BROWSER_SOCK'] = ambient
        output, error = io.StringIO(), io.StringIO()
        with patch.dict(os.environ, environment, clear=True), patch.object(Path, 'home', return_value=fake_home), patch.object(sys, 'argv', ['test-live.sh', *arguments]), patch.object(subprocess, 'run', side_effect=blocked), redirect_stdout(output), redirect_stderr(error):
            try:
                exec(compile(live_source, 'test-live.sh', 'exec'), {'__name__': '__main__'})
            except SystemExit as result:
                equal(result.code, 1)
        equal(calls, [] if selected is None else [str(selected)])
        if selected is None:
            assert 'refusing' in error.getvalue(), error.getvalue()
        else:
            assert str(selected) in output.getvalue(), output.getvalue()
            assert ('WORKING' if arguments else 'Agent Editor Test') in output.getvalue()

    for label, arguments, ambient, selected in [
        ('defaults to test', [], None, test_socket),
        ('test environment stays test', [], str(test_socket), test_socket),
        ('working environment refused', [], str(working_socket), None),
        ('unknown environment refused', [], str(root/'unknown.sock'), None),
        ('explicit working accepted', ['--working'], str(working_socket), working_socket),
        ('explicit working pins working', ['--working'], str(test_socket), working_socket),
    ]:
        check('live routing: ' + label, lambda arguments=arguments, ambient=ambient, selected=selected: routing(arguments, ambient, selected))
    working_socket.parent.mkdir(parents=True)
    working_socket.write_text('isolated fake inode, never a socket')
    test_socket.parent.mkdir(parents=True)
    test_socket.symlink_to(working_socket)
    check('live routing refuses symlink to working socket', lambda: routing([], str(test_socket), None))
    test_socket.unlink()
    os.link(working_socket, test_socket)
    check('live routing refuses hardlink to working socket', lambda: routing([], str(test_socket), None))
    loaded_cli = runpy.run_path(str(cli))
    check('in-process CLI helper is pinned to the temporary socket', lambda: equal(loaded_cli['SOCK'], str(sock)))
    keys=loaded_cli['key_params']
    def punctuation():
        for char,code in [(':','Semicolon'),('"','Quote'),('<','Comma'),('>','Period'),('?','Slash')]:
            equal(keys(char)['code'],code);equal(keys(char)['modifiers'],8)
        equal(keys('Shift+a')['text'],'A');equal(keys('Shift+1')['text'],'!')
        equal(keys('Ctrl+A')['key'],'a');equal(keys('λ')['text'],'λ')
    check('key maps shifted punctuation, letters and Unicode correctly',punctuation)
cleanup()
check('all helpers and their relay processes have exited', lambda: equal([pid for process in helpers for pid in group_members(process.pid)], []))
print(f'{passed}/{passed} passed')
PY
