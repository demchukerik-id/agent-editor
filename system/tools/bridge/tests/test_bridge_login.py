"""No Chrome, credentials or real popup: fake CDP plus DOM/callback fixtures."""
import contextlib
import importlib.machinery
import importlib.util
import io
import json
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import _bridge_login as L


def account(title='Katana (OPS)', username='ops@example.test', x=40, y=15):
    return {'index': 0, 'text': title + '\n' + username, 'title': title, 'x': x, 'y': y}


class Clock:
    def __init__(self): self.now = 0
    def __call__(self): return self.now
    def sleep(self, seconds): self.now += seconds


class Page:
    def __init__(self, kinds=('username', 'password', 'otp'), show_menu=True):
        self.kinds = kinds
        self.phase = 0
        self.commands = []
        self.show_menu = show_menu
        self.items = [account()]
        self.client = SimpleNamespace(send_command=lambda *a, **kw: {'result': {'targetInfo': {'browserContextId': 'PROFILE'}}})
    def activate_page(self, page): return None
    def restore_activation(self, activation): pass
    def list_targets(self):
        if not self.show_menu: return []
        return [{'id': 'MENU', 'type': 'iframe', 'parentId': 'PAGE',
                 'url': 'chrome-extension://onepassword/inline/menu/menu.html'}]
    def evaluate(self, target, script, **kw):
        if target == 'MENU': return self.items
        if '/* login-submit */' in script: return None
        if script in (L.CAPTCHA_JS, L.CAPTCHA_DONE_JS, L.ACCOUNT_EMAIL_JS, L.EMAIL_CODE_JS): return None
        if 'document.querySelectorAll' not in script: return None
        kind = self.kinds[self.phase] if self.phase < len(self.kinds) else None
        return {'host': 'example.test', 'url': 'https://example.test/login' if kind else 'https://example.test/app',
                'ready': 'complete', 'field': {'kind': kind, 'key': kind, 'x': 10, 'y': 10} if kind else None}
    def call(self, target, method, params=None, **kw):
        self.commands.append((target, method, params))
        if method == 'DOM.getFrameOwner': return {'backendNodeId': 12}
        if method == 'DOM.getBoxModel': return {'model': {'content': [100, 200, 300, 200, 300, 400, 100, 400]}}
        if method == 'Input.dispatchMouseEvent' and params['type'] == 'mouseReleased' and params['x'] == 140:
            self.phase += 1
        return {}


class LoginTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.choices = L.Choices(Path(self.temp.name) / 'logins.json')
        self.clock = Clock()
        self.no_popup = patch.object(L, 'send_popup', side_effect=AssertionError('real popup attempted by unit test'))
        self.no_popup.start()
    def tearDown(self): self.no_popup.stop(); self.temp.cleanup()
    def login(self, page, choose=None):
        kw = {'choose': choose} if choose else {}
        return L.Login(page, self.choices, clock=self.clock, sleep=self.clock.sleep, **kw)

    def test_multistep_and_iframe_geometry(self):
        page = Page()
        result = self.login(page).run('PAGE')
        self.assertEqual(result['status'], 'signed-in')
        self.assertEqual(result['account_title'], 'Katana (OPS)')
        released = [p for _, m, p in page.commands if m == 'Input.dispatchMouseEvent' and p['type'] == 'mouseReleased']
        self.assertEqual([(p['x'], p['y']) for p in released], [(10, 10), (140, 215)] * 3)
        self.assertTrue(all(m in ('Input.dispatchMouseEvent', 'DOM.enable', 'DOM.getDocument', 'DOM.getFrameOwner', 'DOM.getBoxModel') for _, m, _ in page.commands))

    def test_already_signed_in_does_not_click(self):
        page = Page(())
        self.assertEqual(self.login(page).run('PAGE')['status'], 'already-signed-in')
        self.assertEqual(page.commands, [])

    def test_no_menu_stops_after_three_seconds(self):
        page = Page(show_menu=False)
        with self.assertRaisesRegex(L.LoginError, 'onepassword-menu-unavailable'):
            self.login(page).run('PAGE')
        self.assertLess(self.clock.now, 3.1)

    def test_wrong_parent_and_web_iframe_are_ignored(self):
        page = Page()
        page.list_targets = lambda: [
            {'id': 'WRONG', 'parentId': 'OTHER', 'url': 'chrome-extension://op/inline/menu/menu.html'},
            {'id': 'WEB', 'parentId': 'PAGE', 'url': 'https://example.test/inline/menu/menu.html'}]
        with self.assertRaisesRegex(L.LoginError, 'onepassword-menu-unavailable'):
            self.login(page).run('PAGE')

    def test_ambiguous_choice_saved_then_used(self):
        page = Page(('username',))
        page.items = [account(), account('Katana (IT)', 'it@example.test')]
        asked = []
        def choose(host, items, target):
            asked.append(host)
            return items[0]
        self.login(page, choose).run('PAGE')
        self.assertEqual(asked, ['example.test'])
        self.assertEqual(self.choices.get('example.test'), page.items[0]['text'])
        page.phase = 0
        self.login(page, lambda *a: self.fail('saved choice ignored')).run('PAGE')

    def test_changed_menu_not_clicked_after_human_choice(self):
        page = Page(('username',))
        page.items = [account(), account('Other')]
        def choose(*args):
            selected = page.items[0]
            page.items = [account('Replacement', 'different@example.test')]
            return selected
        with self.assertRaisesRegex(L.LoginError, 'account-list-changed'):
            self.login(page, choose).run('PAGE')
        self.assertEqual(page.phase, 0)

    def test_popup_choice_rematches_account_in_new_menu(self):
        page = Page(('username',))
        page.items = [account(), account('Katana (IT)', 'it@example.test')]
        def choose(*args):
            selected = page.items[0]
            page.items = [account('Different', 'other@example.test'), account('Katana OPS renamed')]
            page.items[1]['index'] = 1
            return selected
        result = self.login(page, choose).run('PAGE')
        self.assertEqual(result['status'], 'signed-in')
        self.assertEqual(self.choices.get('example.test'), page.items[1]['text'])

    def test_rematch_rejects_duplicate_username(self):
        with self.assertRaisesRegex(L.LoginError, 'account-list-changed'):
            L.rematch_account([account('New A'), account('New B')], account())

    def test_stuck_login_is_not_success(self):
        page = Page(('username',))
        real = page.call
        def stuck(target, method, params=None, **kw):
            result = real(target, method, params, **kw)
            page.phase = 0
            return result
        page.call = stuck
        with self.assertRaisesRegex(L.LoginError, 'login-did-not-finish'):
            self.login(page).run('PAGE')
        self.assertLess(self.clock.now, 15.2)

    def test_empty_login_form_is_not_already_signed_in(self):
        page = Page(())
        page.evaluate = lambda target, script: ({'host': 'example.test', 'url': 'https://example.test/login',
                                    'ready': 'complete', 'field': None} if 'const visible=e' in script else None)
        with self.assertRaisesRegex(L.LoginError, 'login-did-not-finish'):
            self.login(page).run('PAGE')

    def test_credential_url_is_rejected_without_navigation(self):
        page = Page()
        with self.assertRaisesRegex(L.LoginError, 'invalid-login-url'):
            self.login(page).run('PAGE', 'https://user:password@example.test/login')
        self.assertEqual(page.commands, [])

    def test_failed_navigation_is_not_old_page_success(self):
        page = Page(())
        page.call = lambda *a, **kw: {'errorText': 'not logged'}
        with self.assertRaisesRegex(L.LoginError, 'navigation-failed'):
            self.login(page).run('PAGE', 'https://example.test/login')

    def test_waits_for_new_navigation_loader(self):
        page = Page(())
        calls = []
        def call(target, method, params=None, **kw):
            calls.append(method)
            if method == 'Page.navigate': return {'loaderId': 'NEW'}
            if method == 'Page.getFrameTree':
                loader = 'OLD' if calls.count(method) == 1 else 'NEW'
                return {'frameTree': {'frame': {'loaderId': loader}}}
            return {}
        page.call = call
        self.assertEqual(self.login(page).run('PAGE', 'https://example.test/app')['status'], 'already-signed-in')
        self.assertEqual(calls[:3], ['Page.navigate', 'Page.getFrameTree', 'Page.getFrameTree'])

    def test_preferred_saved_single_precedence(self):
        one, two = account('One'), account('Two')
        self.assertIs(L.automatic_choice([one, two], 'Two', 'One'), two)
        self.assertIs(L.automatic_choice([one, two], saved='One'), one)
        self.assertIs(L.automatic_choice([one]), one)
        self.assertIsNone(L.automatic_choice([one], preferred='missing'))
        self.assertIsNone(L.automatic_choice([one, two], preferred='example.test'))

    def test_otp_can_use_only_offered_separate_vault_item(self):
        page = Page(('otp',))
        page.items = [account('Authenticator only', 'other-vault-item')]
        result = self.login(page, lambda *a: self.fail('single TOTP item should be used')).run('PAGE', preferred='password-item')
        self.assertEqual(result['status'], 'signed-in')

    def test_parent_host_choice_is_used_only_for_real_subdomains(self):
        self.choices.save('example.test', 'One')
        self.assertEqual(self.choices.get('factory.example.test'), 'One')
        self.assertIsNone(self.choices.get('notexample.test'))

    def test_labelled_submit_fallback(self):
        page = Page(('password',))
        real_call, real_eval = page.call, page.evaluate
        def call(target, method, params=None, **kw):
            old = page.phase
            result = real_call(target, method, params, **kw)
            page.phase = old
            if method == 'Input.dispatchMouseEvent' and params['type'] == 'mouseReleased' and params['x'] == 300:
                page.phase = 1
            return result
        def evaluate(target, script):
            if '/* login-submit */' in script: return {'x': 300, 'y': 300}
            return real_eval(target, script)
        page.call, page.evaluate = call, evaluate
        self.assertEqual(self.login(page).run('PAGE')['status'], 'signed-in')
        submissions = [p for _, m, p in page.commands if m == 'Input.dispatchMouseEvent' and p['type'] == 'mouseReleased' and p['x'] == 300]
        self.assertEqual(len(submissions), 1)

    def test_store_writes_are_private_and_merge(self):
        a = threading.Thread(target=self.choices.save, args=('one.test', 'One'))
        b = threading.Thread(target=self.choices.save, args=('two.test', 'Two'))
        a.start(); b.start(); a.join(); b.join()
        self.assertEqual(self.choices.load(), {'one.test': 'One', 'two.test': 'Two'})
        self.assertEqual(self.choices.path.stat().st_mode & 0o777, 0o600)


class TransportTests(unittest.TestCase):
    def test_one_socket_multiplexes_page_and_menu(self):
        class Client:
            def __init__(self, ws): self.connected = 0; self.attached = []; self.event_handler = None
            def connect(self): self.connected += 1
            def close(self): pass
            def send_command(self, method, params, **kwargs):
                if method == 'Target.attachToTarget':
                    self.attached.append(params['targetId'])
                    return {'result': {'sessionId': 'session-' + params['targetId']}}
                data = json.loads(params['message'])
                self.event_handler({'method': 'Target.receivedMessageFromTarget', 'params': {
                    'sessionId': params['sessionId'], 'message': json.dumps({'id': data['id'], 'result': {'result': {'value': 42}}})}})
                return {'result': {}}
        version = io.BytesIO(b'{"webSocketDebuggerUrl":"ws://127.0.0.1:9333/devtools/browser/B"}')
        with patch.object(L, 'CDPClient', Client), patch.object(L.urllib.request, 'urlopen', return_value=version):
            browser = L.Browser('windows')
            self.assertEqual(browser.evaluate('PAGE', '1'), 42)
            self.assertEqual(browser.evaluate('MENU', '2'), 42)
            self.assertEqual(browser.evaluate('PAGE', '3'), 42)
            self.assertEqual(browser.client.connected, 1)
            self.assertEqual(browser.client.attached, ['PAGE', 'MENU'])

    def test_literal_target_does_not_use_other_tabs(self):
        page = Page()
        page.list_targets = lambda: [{'id': 'PAGE', 'type': 'page'}]
        self.assertEqual(L.resolve_page(page, 'PAGE'), ('PAGE', None))
        self.assertEqual(page.commands, [])

    def test_plain_target_profile_resolution_skips_unavailable_other_worker(self):
        target = 'BE6813F14F7212149A66113DF9069D5A'
        for error in (TimeoutError('worker timed out'), ConnectionError('worker restarted'),
                      L.LoginError('cdp-command-failed')):
            with self.subTest(error=type(error).__name__):
                page = Page()
                page.list_targets = lambda: [
                    {'id': target, 'type': 'page', 'url': 'https://signin.ebay.com/signin/'},
                    {'id': 'OTHER', 'type': 'service_worker', 'url': f'chrome-extension://{L.EXT_ID}/worker.js'},
                    {'id': 'OWNER', 'type': 'service_worker', 'url': f'chrome-extension://{L.EXT_ID}/worker.js'}]
                calls = []
                def evaluate(worker, expression):
                    calls.append(worker)
                    self.assertIn(target, expression)
                    if worker == 'OTHER':
                        raise error
                    return [{'target': target, 'url': 'https://signin.ebay.com/signin/'}]
                page.evaluate = evaluate
                with patch.object(L, 'bridge_get', side_effect=AssertionError('plain tab is not a panel')):
                    resolved, _ = L.resolve_page(page, target)
                    worker, pages = L.profile_pages(page, resolved)
                self.assertEqual(worker, 'OWNER')
                self.assertEqual(pages[0]['target'], target)
                self.assertEqual(calls, ['OTHER', 'OWNER'])
                self.assertEqual(page.commands, [])

    def test_panel_resolves_active_web_tab_via_own_profile(self):
        page = Page()
        page.list_targets = lambda: [{'id': 'WORKER', 'type': 'service_worker',
                                     'url': f'chrome-extension://{L.EXT_ID}/worker.js'}]
        page.evaluate = lambda target, script: {'target': 'ACTIVE-PAGE', 'tab': 22}
        with patch.object(L, 'bridge_get', return_value={'panels': [{'name': 'katana', 'tab_id': 11}]}):
            self.assertEqual(L.resolve_page(page, 'katana'), ('ACTIVE-PAGE', 22))


class PopupTests(unittest.TestCase):
    def test_authenticated_callback_selects_item(self):
        threads = []
        received = []
        def popup(message):
            def answer():
                info = message['answer']
                data = json.dumps({'button': message['buttons'][1]}).encode()
                bad = urllib.request.Request(info['url'], data=data, headers={'Authorization': 'Bearer wrong'})
                try:
                    urllib.request.urlopen(bad, timeout=2)
                except urllib.error.HTTPError as e:
                    received.append(e.code)
                request = urllib.request.Request(info['url'], data=data,
                                                 headers={'Authorization': 'Bearer ' + info['token']})
                with urllib.request.urlopen(request, timeout=2) as response:
                    received.append(response.status)
            thread = threading.Thread(target=answer)
            threads.append(thread); thread.start()
        with patch.object(L, 'send_popup', side_effect=popup), patch.object(L, 'notifier'):
            item = L.request_choice('example.test', [account('One'), account('Two')], 'PAGE', timeout=3)
        for thread in threads: thread.join()
        self.assertEqual(item['title'], 'Two')
        self.assertEqual(received, [403, 200])

    def test_more_than_three_accounts_requires_explicit_choice(self):
        with self.assertRaisesRegex(L.LoginError, 'too-many-accounts'):
            L.request_choice('example.test', [account(str(i)) for i in range(4)], 'PAGE')

    def test_action_auto_done_callback_needs_no_button(self):
        thread = []
        messages = []
        def popup(message):
            messages.append(message)
            def done():
                request = urllib.request.Request(message['answer']['url'], data=b'{"auto":true}',
                    headers={'Authorization': 'Bearer ' + message['answer']['token']})
                with urllib.request.urlopen(request, timeout=2) as response:
                    self.assertEqual(response.status, 200)
            t = threading.Thread(target=done); thread.append(t); t.start()
        with patch.object(L, 'send_popup', side_effect=popup), patch.object(L, 'notifier') as notification:
            answer = L.request_choice('example.test', [{'text': 'Done'}], 'EXACT-PAGE', timeout=3,
                                      question='Finish the robot check.', done_when=L.CAPTCHA_DONE_JS)
        for t in thread: t.join()
        self.assertEqual(answer, {'text': 'Done'})
        self.assertEqual(messages[0]['target_id'], 'EXACT-PAGE')
        self.assertEqual(messages[0]['done_when'], L.CAPTCHA_DONE_JS)
        notification.assert_not_called()  # let the host show its 3 s done state

    def test_timed_out_request_dismisses_only_its_own_question(self):
        with patch.object(L, 'send_popup'), patch.object(L, 'notifier') as notification:
            with self.assertRaisesRegex(L.LoginError, 'account-choice-timed-out'):
                L.request_choice('example.test', [account()], 'PAGE', timeout=0)
        message = notification.return_value.send.call_args.args[0]
        self.assertEqual(message['cmd'], 'dismiss')
        self.assertTrue(message['key'].startswith('login-choice-'))


class DOMTests(unittest.TestCase):
    def test_dom_never_reads_values_and_prioritizes_steps(self):
        fixture = r"""
const scripts=JSON.parse(process.argv[1]);
global.location={hostname:'example.test',origin:'https://example.test',pathname:'/login'};
global.getComputedStyle=e=>({visibility:'visible',display:'block'});
function input(type,name,autocomplete='') {return {type,name,id:name,autocomplete,contains(){return false},
 get value(){throw Error('credential value read')},scrollIntoView(){},
 getBoundingClientRect(){return {x:type==='password'?200:autocomplete==='one-time-code'?400:10,y:20,width:100,height:20}}};}
let inputs=[input('email','email'),input('password','userPassword')];
global.document={readyState:'complete',querySelectorAll:()=>inputs,
 elementFromPoint:x=>inputs.find(e=>{const r=e.getBoundingClientRect();return x>=r.x&&x<=r.x+r.width})};
let a=eval(scripts.field);if(a.field.kind!=='username')throw Error('username first');
let b=eval(scripts.after);if(b.field.kind!=='password')throw Error('password next');
const hidden=input('password','hiddenPassword');hidden.getBoundingClientRect=()=>({x:10,y:20,width:100,height:20});
inputs=[inputs[0],hidden];
let guarded=eval(scripts.after);if(guarded.field.kind!=='username')throw Error('covered password field selected');
inputs=[input('text','tfa_code','one-time-code')];
let c=eval(scripts.field);if(c.field.kind!=='otp')throw Error('OTP first');
document.querySelectorAll=()=>[{innerText:'Katana (OPS)\nops@example.test',getBoundingClientRect(){return {x:0,y:0,width:100,height:40}}}];
let items=eval(scripts.menu);if(items[0].title!=='Katana (OPS)')throw Error('title included username');
console.log('DOM fixture passed');
"""
        scripts = {'field': L.FIELD_JS, 'after': L.FIELD_JS.replace('const e=user||password||otp;', 'const e=otp||password||user;'), 'menu': L.MENU_JS}
        result = subprocess.run(['node', '-e', fixture, json.dumps(scripts)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_submit_only_clicks_labelled_login_button_in_own_form(self):
        fixture = r"""
global.getComputedStyle=()=>({visibility:'visible',display:'block'});
const rect={x:600,y:80,width:100,height:40};
const other={innerText:'Delete',getBoundingClientRect:()=>rect,getAttribute:()=>'',contains:()=>false};
const login={...other,innerText:'Log in'};
const field={type:'password',id:'password',name:'password',autocomplete:'',
 get value(){throw Error('credential value read')},form:{querySelectorAll:()=>[other,login]}};
global.document={querySelectorAll:()=>[field],elementFromPoint:()=>login};
let got=eval(process.argv[1]);if(got.x!==650||got.y!==100)throw Error('wrong submit button');
document.elementFromPoint=()=>({});
if(eval(process.argv[1])!==null)throw Error('covered submit button selected');
"""
        script = L.SUBMIT_JS.replace('KEY', json.dumps('password|password|password|password|'))
        result = subprocess.run(['node', '-e', fixture, script], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_mail_reads_only_first_search_result_subject_after_sender_check(self):
        fixture = r"""
let reads=0,sender='other@example.test';
const subject={get innerText(){reads++;return 'Slack confirmation code: ABC-123'}};
const row={getBoundingClientRect:()=>({width:200}),querySelector:s=>s==='[email]'?{getAttribute:()=>sender}:subject};
global.document={querySelectorAll:()=>[row]};
global.location={hash:'#inbox'};
if(eval(process.argv[1])!==null||reads)throw Error('inbox subject read');
location.hash='#search/'+encodeURIComponent('in:anywhere from:slack newer_than:15m');
if(eval(process.argv[1])!==null||reads)throw Error('wrong sender subject read');
sender='no-reply@slack.com';
if(eval(process.argv[1])!=='Slack confirmation code: ABC-123'||reads!==1)throw Error('wrong subject scope');
"""
        expression = L.MAIL_SUBJECT_JS.replace('QUERY', json.dumps('in:anywhere from:slack newer_than:15m')).replace('SITE', json.dumps('slack'))
        result = subprocess.run(['node', '-e', fixture, expression], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)


class CLITests(unittest.TestCase):
    def module(self):
        path = Path(__file__).resolve().parents[1] / 'scripts/bridge-login'
        loader = importlib.machinery.SourceFileLoader('login_cli_test', str(path))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        module.profile_lock = lambda *a, **kw: contextlib.nullcontext()
        module.profile_identity = lambda *a: 'context:PROFILE'
        return module

    def test_setup_exception_does_not_print_sensitive_error(self):
        module = self.module()
        output = io.StringIO()
        with patch.object(sys, 'argv', ['bridge-login', 'PAGE']), \
                patch.object(module, 'Browser', side_effect=RuntimeError('secret page content')), \
                contextlib.redirect_stdout(output):
            self.assertEqual(module.main(), 2)
        self.assertNotIn('secret page content', output.getvalue())
        self.assertEqual(json.loads(output.getvalue())['reason'], 'connection-or-setup-failed')

    def test_login_failure_gets_one_popup_and_closes_socket(self):
        module = self.module()
        output = io.StringIO()
        with patch.object(sys, 'argv', ['bridge-login', 'PAGE']), \
                patch.object(module, 'Browser') as browser, \
                patch.object(module, 'resolve_page', return_value=('PAGE', 11)), \
                patch.object(module, 'profile_pages', return_value=('WORKER', [])), \
                patch.object(module, 'profile_lock', return_value=contextlib.nullcontext()), \
                patch.object(module, 'Login') as login, \
                patch.object(module, 'failure_popup') as popup, contextlib.redirect_stdout(output):
            browser.return_value.evaluate.return_value = 'example.test'
            login.return_value.run.side_effect = L.LoginError('onepassword-menu-unavailable')
            self.assertEqual(module.main(), 1)
            popup.assert_called_once_with('example.test', 'PAGE')
            browser.return_value.close.assert_called_once()

    def test_ensure_requires_explicit_profile_anchor(self):
        module = self.module()
        output = io.StringIO()
        with patch.object(sys, 'argv', ['bridge-login', '--ensure', 'katana']), \
                patch.object(module, 'Browser') as browser, contextlib.redirect_stdout(output):
            self.assertEqual(module.main(), 2)
            browser.assert_not_called()
        self.assertEqual(output.getvalue(), 'pass the panel name of an you@work.example panel\n')


class AddedFlowTests(unittest.TestCase):
    def setUp(self):
        self.guard = patch.object(L, 'send_popup', side_effect=AssertionError('real popup attempted by test'))
        self.guard.start()
    def tearDown(self): self.guard.stop()

    def test_email_subject_codes_and_unrelated_subjects(self):
        self.assertEqual(L.email_code("Here's your security code - 012345"), '012345')
        self.assertEqual(L.email_code('Slack confirmation code: ABC-123'), 'ABC123')
        self.assertEqual(L.email_code('Your sign-in code: 012345'), '012345')
        self.assertEqual(L.email_code('Your sign-in code: ABCDEF'), 'ABCDEF')
        self.assertIsNone(L.email_code('Invoice 123456'))
        self.assertIsNone(L.email_code('Your sign-in code is on a linked page'))

    def test_ebay_email_step_clicks_button_element(self):
        fixture = r"""
let clicked=0;const b={innerText:'Email',disabled:false,getBoundingClientRect:()=>({width:100,height:40}),click:()=>clicked++};
global.location={hostname:'signin.ebay.com'};
global.getComputedStyle=()=>({visibility:'visible'});
global.document={querySelectorAll:s=>{if(s!=='button')throw Error('must target button');return [b]}};
if(eval(process.argv[1])!==true||clicked!==1)throw Error('button not clicked');
location.hostname='other.test';if(eval(process.argv[1])!==false||clicked!==1)throw Error('wrong host clicked');
"""
        result = subprocess.run(['node', '-e', fixture, L.EBAY_EMAIL_JS], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_ebay_group_code_uses_verified_user_mailbox_and_six_boxes(self):
        page = Page(())
        state = {'email': 'buyer@example.com', 'boxes': [{'x': i*20, 'y': 10} for i in range(6)]}
        expressions = []
        def evaluate(target, expression):
            expressions.append(expression)
            if expression == L.MAIL_OWNER_JS: return 'you@work.example'
            if expression == L.EMAIL_CODE_JS: return state
            if '/* newest-mail-subject */' in expression: return "Here's your security code - 012345"
            return True
        page.evaluate = evaluate
        clock = Clock()
        login = L.Login(page, clock=clock, sleep=clock.sleep)
        sites = {'ebay': {'account': 'buyer@example.com', 'email_mailbox': 'you@work.example'}}
        with patch.object(login, 'new_mail_tab', return_value=('WORKER', 'MAIL', 44)), \
                patch.object(L, 'load_sites', return_value=sites), \
                patch.object(login, 'run') as run:
            login.emailed_code('PAGE', state, 'signin.ebay.com')
        self.assertEqual(run.call_args.kwargs['preferred'], 'you@work.example')
        self.assertTrue(any('in:anywhere from:ebay newer_than:15m' in expr for expr in expressions))
        self.assertEqual([cmd[2]['text'] for cmd in page.commands if cmd[1]=='Input.insertText'], list('012345'))

    def test_email_code_scopes_query_types_per_char_and_closes_owned_tab(self):
        page = Page(())
        state = {'email': 'work@example.test', 'boxes': [{'x': 10+i*20, 'y': 10} for i in range(6)]}
        calls = []
        def evaluate(target, script):
            calls.append((target, script))
            if script == L.MAIL_OWNER_JS: return state['email']
            if '/* newest-mail-subject */' in script: return 'Slack confirmation code: ABC-123'
            if script == L.EMAIL_CODE_JS: return state
            return True
        page.evaluate = evaluate
        clock = Clock()
        login = L.Login(page, clock=clock, sleep=clock.sleep)
        with patch.object(login, 'new_mail_tab', return_value=('WORKER', 'NEW-MAIL', 44)), patch.object(login, 'run'):
            login.emailed_code('PAGE', state, 'slack.com')
        navigate = [p for target, method, p in page.commands if method == 'Page.navigate']
        self.assertIn('in%3Aanywhere%20from%3Aslack%20newer_than%3A15m', navigate[0]['url'])
        typed = [p['text'] for _, method, p in page.commands if method == 'Input.insertText']
        self.assertEqual(typed, list('ABC123'))
        self.assertEqual(calls[-1], ('WORKER', 'chrome.tabs.remove(44).then(()=>true)'))

    def test_email_failure_still_closes_only_new_mail_tab(self):
        page = Page(())
        closed = []
        page.evaluate = lambda target, script: closed.append((target, script))
        login = L.Login(page)
        with patch.object(login, 'new_mail_tab', return_value=('WORKER', 'MAIL', 44)), \
                patch.object(login, 'run', side_effect=L.LoginError('google-signin-needed')):
            with self.assertRaisesRegex(L.LoginError, 'google-signin-needed'):
                login.emailed_code('PAGE', {'email': 'work@example.test'}, 'slack.com')
        self.assertEqual(closed, [('WORKER', 'chrome.tabs.remove(44).then(()=>true)')])

    def test_cleanup_error_cannot_replace_original_mail_error(self):
        page = Page(())
        page.evaluate = unittest.mock.Mock(side_effect=L.LoginError('cleanup-failed'))
        login = L.Login(page)
        with patch.object(login, 'new_mail_tab', return_value=('WORKER', 'MAIL', 44)), \
                patch.object(login, 'run', side_effect=L.LoginError('original-google-error')):
            with self.assertRaisesRegex(L.LoginError, 'original-google-error'):
                login.emailed_code('PAGE', {'email': 'work@example.test'}, 'slack.com')

    def test_unknown_email_recipient_does_not_open_mail(self):
        login = L.Login(Page())
        with patch.object(login, 'new_mail_tab') as create:
            with self.assertRaisesRegex(L.LoginError, 'email-recipient-not-confirmed'):
                login.emailed_code('PAGE', {'email': None}, 'slack.com')
            create.assert_not_called()

    def test_google_shown_email_matches_one_of_nineteen_items(self):
        page = Page(('password',))
        page.items = [account(f'Google {i}', f'user{i}@example.test') for i in range(19)]
        real = page.evaluate
        page.evaluate = lambda target, script: 'user17@example.test' if script == L.ACCOUNT_EMAIL_JS else real(target, script)
        clock = Clock()
        login = L.Login(page, clock=clock, sleep=clock.sleep)
        result = login.run('PAGE')
        self.assertEqual(result['account_title'], 'Google 17')

    def test_google_shown_email_never_falls_back_to_wrong_single_account(self):
        page = Page(('password',))
        real = page.evaluate
        page.evaluate = lambda target, script: 'unmatched@example.test' if script == L.ACCOUNT_EMAIL_JS else real(target, script)
        with self.assertRaisesRegex(L.LoginError, 'shown-account-not-in-onepassword'):
            L.Login(page).run('PAGE')
        self.assertEqual(page.phase, 0)

    def test_google_reverify_next_then_password(self):
        page = Page(('password',)); phase = [0]
        def evaluate(target, script):
            if script == L.ACCOUNT_EMAIL_JS: return 'work@example.test'
            if script == L.GOOGLE_NEXT_JS: return {'x': 50, 'y': 50}
            if 'const visible=e' in script:
                return {'host': 'mail.google.com' if phase[0] == 2 else 'accounts.google.com',
                        'url': 'https://mail.google.com/mail/u/0/' if phase[0] == 2 else 'https://accounts.google.com/signin/reverify',
                        'ready': 'complete', 'field': {'key': 'password', 'kind': 'password', 'x': 10, 'y': 10} if phase[0] == 1 else None}
            return None
        def call(target, method, params=None, **kw):
            if method == 'Input.dispatchMouseEvent' and params['type'] == 'mouseReleased': phase[0] = 1
            return {}
        page.evaluate, page.call = evaluate, call
        clock = Clock(); login = L.Login(page, clock=clock, sleep=clock.sleep)
        def select(*args): phase[0] = 2; return 'Google (The user)'
        with patch.object(login, 'select', side_effect=select):
            self.assertEqual(login.run('PAGE', preferred='work@example.test', allow_email=False)['status'], 'signed-in')
        self.assertEqual(phase[0], 2)

    def test_robot_check_is_handed_to_human_and_never_clicked_by_bridge(self):
        page = Page(('password',)); done = [False]
        real = page.evaluate
        def evaluate(target, script):
            if script == L.CAPTCHA_JS: return not done[0]
            if script == L.CAPTCHA_DONE_JS: return done[0]
            return real(target, script)
        page.evaluate = evaluate
        clock = Clock(); login = L.Login(page, clock=clock, sleep=clock.sleep)
        def human(*a, **kw):
            self.assertEqual(page.commands, [])
            self.assertEqual(kw['done_when'], L.CAPTCHA_DONE_JS)
            done[0] = True
        with patch.object(L, 'request_choice', side_effect=human) as request:
            self.assertEqual(login.run('PAGE')['status'], 'signed-in')
            self.assertEqual(request.call_args.args[2], 'PAGE')

    def test_robot_done_button_without_completion_does_not_continue(self):
        page = Page(('password',))
        real = page.evaluate
        page.evaluate = lambda target, script: True if script == L.CAPTCHA_JS else False if script == L.CAPTCHA_DONE_JS else real(target, script)
        with patch.object(L, 'request_choice', return_value={'text': 'Done'}):
            with self.assertRaisesRegex(L.LoginError, 'robot-check-not-finished'):
                L.Login(page).run('PAGE')
        self.assertEqual(page.commands, [])

    def test_profile_lock_excludes_same_profile_and_releases(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(L, 'CONF', Path(directory)):
            with L.profile_lock('one'):
                with self.assertRaisesRegex(L.LoginError, 'profile-login-busy'):
                    with L.profile_lock('one', timeout=0): pass
                with L.profile_lock('two', timeout=0): pass
            with L.profile_lock('one', timeout=0): pass

    def test_worker_restart_does_not_change_profile_lock_key(self):
        page = Page(())
        page.evaluate = lambda *a, **kw: True
        pages = [{'target': 'EXISTING', 'url': 'https://one.test/app'}]
        config = {'one': {'login_url': 'https://one.test/login', 'session_url': '^https://one.test/app'}}
        with patch.object(L, 'profile_pages', side_effect=[('OLD-WORKER', pages), ('OLD-WORKER', pages),
                                                          ('NEW-WORKER', pages), ('NEW-WORKER', pages)]), \
                patch.object(L, 'profile_lock', side_effect=lambda *a, **kw: contextlib.nullcontext()) as lock:
            list(L.ensure_sites(page, 'ANCHOR', ['one'], config, factory=lambda _: unittest.mock.Mock()))
            list(L.ensure_sites(page, 'ANCHOR', ['one'], config, factory=lambda _: unittest.mock.Mock()))
        self.assertEqual([c.args[0] for c in lock.call_args_list], ['context:PROFILE', 'context:PROFILE'])

    def test_missing_profile_identity_refuses_to_guess(self):
        page = Page(())
        page.client = SimpleNamespace(send_command=lambda *a, **kw: {'result': {'targetInfo': {}}})
        with self.assertRaisesRegex(L.LoginError, 'profile-identity-unavailable'):
            L.profile_identity(page, 'ANCHOR')

    def test_failure_popup_has_real_completion_condition_and_exact_target(self):
        with patch.object(L, 'send_popup') as show:
            L.failure_popup('factory.katanamrp.com', 'EXACT-PAGE')
        message = show.call_args.args[0]
        self.assertEqual(message['target_id'], 'EXACT-PAGE')
        self.assertEqual(message['mode'], 'do')
        self.assertTrue(message['done_when'])
        expression = L.completion_expression('factory.katanamrp.com', {'katana': {
            'login_url': 'https://factory.katanamrp.com/login',
            'session_url': '^https://factory\\.katanamrp\\.com/sales'}})
        fixture = r"""
global.document={readyState:'complete',querySelectorAll:()=>[],querySelector:()=>null};
global.location={href:'https://factory.katanamrp.com/login',pathname:'/login',hostname:'factory.katanamrp.com'};
if(eval(process.argv[1]))throw Error('login page marked done');
location.href='https://factory.katanamrp.com/sales';location.pathname='/sales';
if(!eval(process.argv[1]))throw Error('signed-in route not done');
document.querySelectorAll=()=>[{getBoundingClientRect:()=>({width:100}),get value(){throw Error('value read')}}];
if(eval(process.argv[1]))throw Error('password step still active');
"""
        result = subprocess.run(['node', '-e', fixture, expression], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_ensure_uses_one_temp_tab_at_a_time_and_preserves_anchor(self):
        page = Page(())
        closed = []
        page.evaluate = lambda target, script: closed.append((target, script))
        runner = unittest.mock.Mock()
        runner.new_profile_tab.return_value = ('WORKER', 'TEMP', 44)
        runner.run.side_effect = [{'host': 'one.test', 'status': 'signed-in'}, {'host': 'two.test', 'status': 'already-signed-in'}]
        config = {n: {'login_url': f'https://{n}.test/login', 'session_url': f'^https://{n}.test/app'} for n in ('one', 'two')}
        with patch.object(L, 'profile_pages', return_value=('WORKER', [])), \
                patch.object(L, 'profile_lock', return_value=contextlib.nullcontext()):
            rows = list(L.ensure_sites(page, 'ANCHOR', ['one', 'two'], config, factory=lambda _: runner))
        self.assertEqual([r['status'] for r in rows], ['signed-in', 'ok'])
        self.assertEqual(runner.new_profile_tab.call_count, 2)
        self.assertTrue(all(c.args == ('ANCHOR',) for c in runner.new_profile_tab.call_args_list))
        self.assertTrue(all(c.args[0] == 'TEMP' for c in runner.run.call_args_list))
        self.assertEqual(closed, [('WORKER', 'chrome.tabs.remove(44).then(()=>true)')] * 2)

    def test_ensure_failure_retains_exact_page_for_open_and_stops_navigation(self):
        page = Page(())
        runner = unittest.mock.Mock()
        runner.new_profile_tab.return_value = ('WORKER', 'TEMP', 44)
        runner.run.side_effect = L.LoginError('login-needed')
        config = {n: {'login_url': f'https://{n}.test/login', 'session_url': '^https://unused'} for n in ('one', 'two')}
        with patch.object(L, 'profile_pages', return_value=('WORKER', [])), \
                patch.object(L, 'profile_lock', return_value=contextlib.nullcontext()), patch.object(L, 'failure_popup') as popup:
            rows = list(L.ensure_sites(page, 'ANCHOR', ['one', 'two'], config, factory=lambda _: runner))
        self.assertEqual([r['status'] for r in rows], ['needs-user', 'needs-user'])
        self.assertEqual(runner.run.call_count, 1)
        popup.assert_called_once_with('one.test', 'TEMP')

    def test_ensure_cached_session_creates_no_tab(self):
        page = Page(())
        page.evaluate = lambda *a, **kw: True
        runner = unittest.mock.Mock()
        config = {'one': {'login_url': 'https://one.test/login', 'session_url': '^https://one.test/app'}}
        with patch.object(L, 'profile_pages', return_value=('WORKER', [{'target': 'EXISTING', 'url': 'https://one.test/app'}])), \
                patch.object(L, 'profile_lock', return_value=contextlib.nullcontext()):
            rows = list(L.ensure_sites(page, 'ANCHOR', ['one'], config, factory=lambda _: runner))
        self.assertEqual(rows[0]['status'], 'ok')
        runner.new_profile_tab.assert_not_called()


if __name__ == '__main__':
    unittest.main()
