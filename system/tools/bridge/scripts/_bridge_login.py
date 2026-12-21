"""1Password inline-menu login. Reads geometry and account labels, never field values."""
from __future__ import annotations

import contextlib
import fcntl
import hashlib
import importlib.machinery
import importlib.util
import io
import json
import os
import re
import secrets
import threading
import time
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from _panel_cdp import CDPClient, EXT_ID, PORT, cdp_host, targets

CONF = Path.home() / '.config/claude-web-bridge'


class LoginError(Exception):
    """A public reason code, never a CDP response or page contents."""


class Browser:
    """One browser websocket, non-flattened child sessions over that socket."""
    def __init__(self, host=None):
        self.host = host or cdp_host()
        if not self.host:
            raise LoginError('chrome-unreachable')
        with urllib.request.urlopen(f'http://{self.host}:{PORT}/json/version', timeout=3) as response:
            ws = json.load(response)['webSocketDebuggerUrl']
        ws = re.sub(r'//(?:127\.0\.0\.1|localhost):\d+', f'//{self.host}:{PORT}', ws)
        self.client = CDPClient(ws)
        self.condition = threading.Condition()
        self.responses = {}
        self.sessions = {}
        self.sequence = 0
        self.client.event_handler = self._event
        self.client.connect()

    def _event(self, message):
        if message.get('method') != 'Target.receivedMessageFromTarget':
            return
        params = message['params']
        data = json.loads(params['message'])
        if 'id' in data:
            with self.condition:
                self.responses[(params['sessionId'], data['id'])] = data
                self.condition.notify_all()

    def call(self, target, method, params=None, timeout=3):
        if target not in self.sessions:
            result = self.client.send_command('Target.attachToTarget',
                                              {'targetId': target, 'flatten': False}, timeout=timeout)
            if 'error' in result:
                raise LoginError('target-unavailable')
            self.sessions[target] = result['result']['sessionId']
        session = self.sessions[target]
        self.sequence += 1
        key = (session, self.sequence)
        message = {'id': self.sequence, 'method': method, 'params': params or {}}
        sent = self.client.send_command('Target.sendMessageToTarget',
                                        {'sessionId': session, 'message': json.dumps(message)}, timeout=timeout)
        if 'error' in sent:
            self.sessions.pop(target, None)
            raise LoginError('target-unavailable')
        deadline = time.monotonic() + timeout
        with self.condition:
            while key not in self.responses:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise LoginError('cdp-timeout')
                self.condition.wait(remaining)
            result = self.responses.pop(key)
        if 'error' in result:
            raise LoginError('cdp-command-failed')
        return result.get('result', {})

    def evaluate(self, target, expression, timeout=3):
        result = self.call(target, 'Runtime.evaluate',
                           {'expression': expression, 'awaitPromise': True, 'returnByValue': True}, timeout=timeout)
        if 'exceptionDetails' in result:
            raise LoginError('page-script-failed')
        return result.get('result', {}).get('value')

    def list_targets(self):
        return targets(self.host)

    def activate_page(self, page):
        expression = r"""(async () => {
          const target=(await chrome.debugger.getTargets()).find(t=>t.id===PAGE);
          if(!target||target.tabId==null)return null;
          let tab;try{tab=await chrome.tabs.get(target.tabId)}catch(_){return null}
          const previous=(await chrome.tabs.query({windowId:tab.windowId,active:true}))[0];
          if(previous?.id===tab.id)return {changed:false};
          await chrome.tabs.update(tab.id,{active:true});
          return {changed:true,tab:tab.id,previous:previous?.id};
        })()""".replace('PAGE', json.dumps(page))
        for worker in self.list_targets():
            if worker['type'] == 'service_worker' and worker.get('url', '').startswith(f'chrome-extension://{EXT_ID}/'):
                result = self.evaluate(worker['id'], expression)
                if result:
                    return (worker['id'], result) if result['changed'] else None
        raise LoginError('login-tab-not-found')

    def restore_activation(self, activation):
        worker, state = activation
        if state.get('previous') is None:
            return
        expression = r"""(async () => {
          let tab,previous;try{tab=await chrome.tabs.get(TAB);previous=await chrome.tabs.get(PREVIOUS)}catch(_){return false}
          const active=(await chrome.tabs.query({windowId:tab.windowId,active:true}))[0];
          if(active?.id!==tab.id)return false;
          await chrome.tabs.update(previous.id,{active:true});return true;
        })()""".replace('TAB', str(state['tab'])).replace('PREVIOUS', str(state['previous']))
        self.evaluate(worker, expression)

    def close(self):
        self.client.close()


def bridge_get(path):
    token = (CONF / 'token').read_text().strip()
    base = os.environ.get('CLAUDE_BRIDGE_URL', 'http://127.0.0.1:7777')
    request = urllib.request.Request(base + path, headers={'Authorization': f'Bearer {token}'})
    with urllib.request.urlopen(request, timeout=3) as response:
        return json.load(response)


def resolve_page(browser, label, anchor=False):
    """A literal page target, or the active web tab in a panel's group."""
    live = browser.list_targets()
    direct = next((t for t in live if t['id'] == label and t['type'] == 'page'), None)
    if direct:
        return direct['id'], None
    if label.isdigit():
        tab = int(label)
    else:
        panels = bridge_get('/panels/all').get('panels', [])
        panel = next((p for p in panels if label in (p.get('name'), p.get('short'), p.get('short_legacy'))), None)
        if not panel:
            raise LoginError('panel-not-found')
        tab = int(panel['tab_id'])
    expression = """(async () => {
      let t; try { t=await chrome.tabs.get(TAB); } catch (_) { return null; }
      let pages=t.groupId>=0 ? await chrome.tabs.query({groupId:t.groupId}) : [t];
      pages=pages.filter(p=>/^https?:/.test(p.url||''));
      let p=ANCHOR ? t : pages.find(p=>p.active) || (pages.length===1 ? pages[0] : null);
      if(!p) return null;
      let targets=await chrome.debugger.getTargets();
      let match=targets.find(x=>x.tabId===p.id);
      return match ? {target:match.id,tab:p.id} : null;
    })()""".replace('TAB', str(tab)).replace('ANCHOR', 'true' if anchor else 'false')
    for worker in live:
        if worker['type'] != 'service_worker' or not worker.get('url', '').startswith(f'chrome-extension://{EXT_ID}/'):
            continue
        try:
            found = browser.evaluate(worker['id'], expression)
        except LoginError:
            continue
        if found:
            return found['target'], found['tab']
    raise LoginError('active-web-tab-not-found')


# No input values, form serialization, DOM snapshots, or screenshots. The
# returned field metadata identifies a step without inspecting its contents.
FIELD_JS = r"""(() => {
  const visible=e=>{const r=e.getBoundingClientRect();const s=getComputedStyle(e);
    if(!(r.width>0&&r.height>0&&s.visibility!=='hidden'&&s.display!=='none'&&!e.disabled&&!e.readOnly))return false;
    const top=document.elementFromPoint(r.x+Math.min(40,r.width/3),r.y+r.height/2);
    return top===e||e.contains(top)||(top&&top.contains&&top.contains(e));};
  const fields=[...document.querySelectorAll('input')].filter(visible);
  const otp=fields.find(e=>e.autocomplete==='one-time-code'||(e.type==='tel'&&e.maxLength===1)||/one.?time|otp|verification.?code|security.?code|\bpin\b/i.test(e.name+' '+e.id));
  const user=fields.find(e=>e.type!=='password'&&e!==otp&&
    (e.type==='email'||e.autocomplete==='username'||/user|email|login/i.test(e.name+' '+e.id)));
  const password=fields.find(e=>e.type==='password');
  const e=user||password||otp;
  if(!e)return {host:location.hostname,url:location.origin+location.pathname,ready:document.readyState,
    workspaceStage:/^#\/?workspaces(?:\/|$)/.test(location.hash),field:null};
  const kind=e===otp?'otp':e===user?'username':'password';
  e.scrollIntoView({block:'center',inline:'nearest'});
  const r=e.getBoundingClientRect();
  return {host:location.hostname,url:location.origin+location.pathname,ready:document.readyState,
    password:!!password,field:{kind,key:[kind,e.type,e.id,e.name,e.autocomplete].join('|'),
    x:r.x+Math.min(40,r.width/3),y:r.y+r.height/2}};
})()"""

MENU_JS = r"""(() => [...document.querySelectorAll('li[role=menuitem]')]
  .map((e,index)=>{const r=e.getBoundingClientRect();const text=(e.innerText||'').trim();
    return {index,text,title:(text.split('\n')[0]||'').trim(),x:r.x+r.width/2,y:r.y+r.height/2,
      visible:r.width>0&&r.height>0&&getComputedStyle(e).visibility!=='hidden'};})
  .filter(e=>e.visible&&e.text&&!/^(unlock|create a login|save in|new login)\b/i.test(e.text)))()"""

SUBMIT_JS = r"""/* login-submit */ (key => {
  const e=[...document.querySelectorAll('input')].find(e=>
    [e.type,e.id,e.name,e.autocomplete].join('|')===key.split('|').slice(1).join('|'));
  const form=e&&(e.form||e.closest('form')); if(!form)return null;
  const b=[...form.querySelectorAll('button')].find(b=>{
    const r=b.getBoundingClientRect(),s=getComputedStyle(b);
    const label=(b.innerText||b.getAttribute('aria-label')||'').trim();
    if(!(r.width>0&&r.height>0&&!b.disabled&&s.visibility!=='hidden'&&s.display!=='none'&&
      /^(log\s?in|sign\s?in|continue|next|verify|log\s?on)$/i.test(label)))return false;
    const top=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);
    return top===b||b.contains(top);
  }); if(!b)return null;const r=b.getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2};
})(KEY)"""

ACCOUNT_EMAIL_JS = r"""(() => {
  const els=[...document.querySelectorAll('[data-email],[data-identifier],#profileIdentifier')];
  const emails=new Set();for(const e of els){const s=e.getAttribute('data-email')||e.getAttribute('data-identifier')||e.innerText||'';
    const m=s.match(/[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}/ig);if(m)for(const email of m)emails.add(email.toLowerCase());}
  return emails.size===1?[...emails][0]:null;
})()"""

# Explicit exception approved by the user: only the boolean completion state of
# a CAPTCHA response may be read. The token itself never leaves the page.
CAPTCHA_DONE_JS = "!!document.querySelector('textarea[name=g-recaptcha-response],textarea[name=h-captcha-response],input[name=cf-turnstile-response]')?.value"
CAPTCHA_JS = r"""(() => {
  if(DONE)return false;
  return [...document.querySelectorAll('iframe[src*=recaptcha],iframe[src*=hcaptcha],.g-recaptcha,.h-captcha,.cf-turnstile')]
    .some(e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0&&getComputedStyle(e).visibility!=='hidden'});
})()""".replace('DONE', CAPTCHA_DONE_JS)

EMAIL_CODE_JS = r"""/* email-code-state */ (() => {
  const text=[...document.querySelectorAll('h1,h2,p,label,[role=heading]')].map(e=>e.innerText||'').join(' ');
  const emailed=/confirmemail/i.test(location.hash)||/code.{0,70}(email|inbox)|(?:email|inbox).{0,70}code|we.{0,15}sent.{0,40}code/i.test(text);
  if(!emailed)return null;
  const boxes=[...document.querySelectorAll('input')].filter(e=>{
    const r=e.getBoundingClientRect();if(!(r.width>0&&r.height>0&&!e.disabled&&!e.readOnly&&e.type!=='password'))return false;
    if(!(e.autocomplete==='one-time-code'||e.maxLength===1||/otp|code|pin/i.test(e.id+' '+e.name)))return false;
    const top=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);return top===e||e.contains(top);
  }).map(e=>{const r=e.getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2,maxLength:e.maxLength}});
  const emails=[...new Set((text.match(/[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}/ig)||[]).map(e=>e.toLowerCase()))];
  return boxes.length ? {boxes,email:emails.length===1?emails[0]:null} : null;
})()"""

MAIL_SUBJECT_JS = r"""/* newest-mail-subject */ (() => {
  if(decodeURIComponent(location.hash.replace(/^#search\//,''))!==QUERY)return null;
  const row=[...document.querySelectorAll('tr.zA')].find(e=>e.getBoundingClientRect().width>0);if(!row)return null;
  const sender=row.querySelector('[email]')?.getAttribute('email')||'';
  if(!sender.toLowerCase().includes(SITE))return null;
  const subject=row.querySelector('.bog');
  return subject ? subject.innerText : null;
})()"""

MAIL_OWNER_JS = r"""(() => {
  const e=document.querySelector('a[aria-label^="Google Account:"]');
  return (e?.getAttribute('aria-label')||'').match(/[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}/i)?.[0]?.toLowerCase()||null;
})()"""

GOOGLE_NEXT_JS = r"""(() => {
  const b=[...document.querySelectorAll('button')].find(b=>b.innerText.trim()==='Next'&&!b.disabled&&b.getBoundingClientRect().width>0);
  if(!b)return null;const r=b.getBoundingClientRect();const top=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);
  return top===b||b.contains(top)?{x:r.x+r.width/2,y:r.y+r.height/2}:null;
})()"""

EBAY_EMAIL_JS = r"""/* ebay-email-step */ (() => {
  if(!/(^|\.)ebay\.com$/.test(location.hostname))return false;
  const buttons=[...document.querySelectorAll('button')].filter(b=>{
    const r=b.getBoundingClientRect();return r.width>0&&r.height>0&&!b.disabled&&
      getComputedStyle(b).visibility!=='hidden'&&/^Email(?:\s|$)/i.test(b.innerText.trim());
  });
  if(buttons.length!==1)return false;
  buttons[0].click();return true;
})()"""


def email_code(subject):
    """Only login-code subjects qualify. The returned code is never logged."""
    if not isinstance(subject, str) or not re.search(r'code|confirm|verif|sign.?in|login|authentic', subject, re.I):
        return None
    match = re.search(r'\b[A-Z0-9]{3}-[A-Z0-9]{3}\b|\b\d{4,8}\b|\b(?=[A-Z0-9]{4,8}\b)(?=[A-Z0-9]*\d)[A-Z0-9]{4,8}\b', subject)
    if match:
        return re.sub(r'[^A-Z0-9]', '', match[0])
    match = re.search(r'(?i:code|pin)\s*(?:(?i:is)|:|-)?\s*([A-Z0-9]{4,8})\b', subject)
    return match[1] if match else None


def click(browser, page, x, y):
    for kind, extra in (('mouseMoved', {}), ('mousePressed', {'button': 'left', 'clickCount': 1}),
                        ('mouseReleased', {'button': 'left', 'clickCount': 1})):
        browser.call(page, 'Input.dispatchMouseEvent', {'type': kind, 'x': x, 'y': y, **extra})


class Choices:
    def __init__(self, path=None):
        self.path = path or CONF / 'logins.json'

    def load(self):
        try:
            data = json.loads(self.path.read_text())
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def get(self, host):
        data = self.load()
        # A saved katanamrp.com choice also applies on factory.katanamrp.com.
        parts = host.lower().split('.')
        for n in range(max(1, len(parts) - 1)):
            value = data.get('.'.join(parts[n:]))
            if isinstance(value, str):
                return value
        return None

    def save(self, host, choice):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.with_suffix('.lock').open('a') as lock:
            os.chmod(lock.name, 0o600)
            fcntl.flock(lock, fcntl.LOCK_EX)
            data = self.load()
            data[host] = choice
            temporary = self.path.with_name(self.path.name + f'.{os.getpid()}.tmp')
            try:
                with temporary.open('w') as stream:
                    os.chmod(temporary, 0o600)
                    json.dump(data, stream, indent=2)
                    stream.write('\n')
                os.replace(temporary, self.path)
            finally:
                temporary.unlink(missing_ok=True)


def profile_pages(browser, anchor):
    expression = r"""(async () => {
      const targets=await chrome.debugger.getTargets();const found=targets.find(t=>t.id===ANCHOR);
      if(!found||found.tabId==null)return null;
      try{await chrome.tabs.get(found.tabId)}catch(_){return null}
      const tabs=await chrome.tabs.query({});
      return tabs.map(t=>{const target=targets.find(x=>x.tabId===t.id);return target?{target:target.id,url:t.url||''}:null}).filter(Boolean);
    })()""".replace('ANCHOR', json.dumps(anchor))
    for worker in browser.list_targets():
        if worker['type'] == 'service_worker' and worker.get('url', '').startswith(f'chrome-extension://{EXT_ID}/'):
            # A different profile's stale/restarting worker must not prevent
            # resolving the owner of a plain page target in this profile.
            try:
                pages = browser.evaluate(worker['id'], expression)
            except (LoginError, TimeoutError, ConnectionError):
                continue
            if pages is not None:
                return worker['id'], pages
    raise LoginError('profile-not-found')


def profile_identity(browser, anchor):
    """Browser context survives MV3 service-worker target restarts."""
    result = browser.client.send_command('Target.getTargetInfo', {'targetId': anchor}, timeout=3)
    context = result.get('result', {}).get('targetInfo', {}).get('browserContextId')
    if not isinstance(context, str) or not context:
        raise LoginError('profile-identity-unavailable')
    return 'context:' + context


@contextlib.contextmanager
def profile_lock(profile, timeout=135):
    """Serialize login UI in one profile, across terminal processes."""
    directory = CONF / 'login-locks'
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / (hashlib.sha256(profile.encode()).hexdigest() + '.lock')
    with path.open('a') as lock:
        os.chmod(path, 0o600)
        deadline = time.monotonic() + timeout
        while True:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise LoginError('profile-login-busy')
                time.sleep(0.1)
        try:
            yield
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


def load_sites():
    path = CONF / 'login-sites.json'
    if not path.exists():
        path = Path(__file__).resolve().parents[1] / 'config/login-sites.json'
    data = json.loads(path.read_text())
    if not isinstance(data, dict):
        raise LoginError('invalid-site-config')
    return data


def rematch_account(items, selected):
    """Refresh geometry by account identity, never by an old menu index."""
    normalized = ' '.join(selected['text'].casefold().split())
    exact = [item for item in items if ' '.join(item['text'].casefold().split()) == normalized]
    if len(exact) == 1:
        return exact[0]
    if exact:
        raise LoginError('account-list-changed')
    # 1Password can change the title/formatting after the menu reopens. The
    # username line remains the account identity. Require a unique match.
    lines = selected['text'].strip().splitlines()
    username = lines[-1].strip().casefold() if len(lines) > 1 else ''
    matched = [item for item in items if username and len(item['text'].strip().splitlines()) > 1
               and item['text'].strip().splitlines()[-1].strip().casefold() == username]
    if len(matched) != 1:
        raise LoginError('account-list-changed')
    return matched[0]


def automatic_choice(items, preferred=None, saved=None):
    """None means ask the user. An explicit unmatched account never falls back."""
    for hint in (preferred, saved):
        if not hint:
            continue
        hint = ' '.join(hint.casefold().split())
        matched = [i for i in items if hint in ' '.join(i['text'].casefold().split())]
        if len(matched) == 1:
            return matched[0]
        if preferred:
            return None
    return items[0] if len(items) == 1 and not preferred else None


def notifier():
    path = Path(__file__).with_name('bridge-notify')
    loader = importlib.machinery.SourceFileLoader('bridge_login_notify', str(path))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def send_popup(message):
    module = notifier()
    if message['kind'] not in module.allowed_kinds():
        raise LoginError('notification-not-allowed')
    with contextlib.redirect_stdout(io.StringIO()):
        if module.send(message) != 0:
            raise LoginError('notification-unavailable')


def request_choice(host, items, page, timeout=120, *, question=None, done_when=None):
    if not 1 <= len(items) <= 3:
        raise LoginError('too-many-accounts-use-account-option')
    labels = ({'Done': items[0]} if done_when else
              {f"{n+1}. {' '.join(item['text'].split())[:54]}": item for n, item in enumerate(items)})
    token = secrets.token_urlsafe(24)
    answer = threading.Event()
    chosen = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            if self.path != '/answer' or self.headers.get('Authorization') != f'Bearer {token}':
                self.send_error(403)
                return
            try:
                length = int(self.headers.get('Content-Length', '0'))
                if not 0 < length <= 4096:
                    raise ValueError()
                body = json.loads(self.rfile.read(length))
                item = items[0] if done_when and body.get('auto') is True else labels[body['button']]
            except (ValueError, KeyError):
                self.send_error(400)
                return
            if answer.is_set():
                self.send_error(409)
                return
            chosen.append(item)
            answer.set()
            self.send_response(200)
            self.end_headers()

    server = HTTPServer(('127.0.0.1', 0), Handler)
    server.timeout = 0.2
    key = 'login-choice-' + secrets.token_hex(8)
    try:
        message = {'cmd': 'show', 'kind': 'request', 'text': question or f'Which login should I use for {host}?',
                    'sticky': True, 'key': key, 'buttons': list(labels), 'target_id': page,
                    'answer': {'url': f'http://127.0.0.1:{server.server_port}/answer',
                               'token': token, 'pane': 'bridge-login'}}
        if done_when:
            message['done_when'] = done_when
        send_popup(message)
        deadline = time.monotonic() + timeout
        while not answer.is_set() and time.monotonic() < deadline:
            server.handle_request()
        if not chosen:
            raise LoginError('account-choice-timed-out')
        return chosen[0]
    finally:
        server.server_close()
        # Remove a timed-out question so a late click cannot choose an account
        # after this process has ended. The host is shared and remains running.
        if not chosen:
            with contextlib.suppress(Exception), contextlib.redirect_stdout(io.StringIO()):
                notifier().send({'cmd': 'dismiss', 'key': key})


def completion_expression(host, config=None):
    """Only real sign-in completion, never focus/visibility or a bare Done click."""
    specifications = []
    with contextlib.suppress(Exception):
        sites = load_sites() if config is None else config
        family = '.'.join(host.split('.')[-2:])
        for entry in sites.values():
            login_host = urllib.parse.urlsplit(entry['login_url']).hostname or ''
            if login_host == family or login_host.endswith('.' + family):
                specifications.append({'url': entry['session_url'], 'selector': entry.get('session_selector', ''),
                                       'text': entry.get('session_text', '')})
    return r"""(() => {
      if(document.readyState!=='complete')return false;
      if([...document.querySelectorAll('input[type=password],input[autocomplete=one-time-code]')]
          .some(e=>e.getBoundingClientRect().width>0))return false;
      const known=SPECS;
      if(known.length)return known.some(s=>new RegExp(s.url,'i').test(location.href)&&(!s.selector||!!document.querySelector(s.selector))&&(!s.text||document.body.innerText.includes(s.text)));
      return location.hostname===HOST&&!/login|logon|sign.?in|\/auth(?:\/|$)/i.test(location.pathname);
    })()""".replace('SPECS', json.dumps(specifications)).replace('HOST', json.dumps(host))


def failure_popup(host, page):
    send_popup({'cmd': 'show', 'kind': 'login-needed',
                'text': f'I could not sign in to {host or "this site"}. Please sign in.',
                'target_id': page, 'key': 'login-needed-' + (host or page), 'mode': 'do', 'sticky': True,
                'done_when': completion_expression(host or '')})


class Login:
    def __init__(self, browser, choices=None, choose=request_choice, clock=time.monotonic, sleep=time.sleep):
        self.browser = browser
        self.choices = choices or Choices()
        self.choose = choose
        self.clock, self.sleep = clock, sleep
        self.hard_deadline = None
        self.activations = []

    def activate(self, page):
        activation = self.browser.activate_page(page)
        if activation:
            self.activations.append(activation)

    def restore_active(self):
        for activation in reversed(self.activations):
            with contextlib.suppress(Exception):
                self.browser.restore_activation(activation)
        self.activations.clear()

    def remaining(self):
        return max(0, self.hard_deadline - self.clock()) if self.hard_deadline else 120

    def new_profile_tab(self, page, url='about:blank'):
        """Create exactly one owned tab in the anchor's profile/window."""
        expression = r"""(async () => {
          const targets=await chrome.debugger.getTargets();const found=targets.find(t=>t.id===PAGE);
          if(!found||found.tabId==null)return null;
          let parent;try{parent=await chrome.tabs.get(found.tabId)}catch(_){return null}
          const tab=await chrome.tabs.create({windowId:parent.windowId,url:URL,active:false});
          for(let n=0;n<30;n++){
            const target=(await chrome.debugger.getTargets()).find(t=>t.tabId===tab.id);
            if(target)return {target:target.id,tab:tab.id};
            await new Promise(r=>setTimeout(r,50));
          }
          await chrome.tabs.remove(tab.id);return null;
        })()""".replace('PAGE', json.dumps(page)).replace('URL', json.dumps(url))
        for worker in self.browser.list_targets():
            if worker['type'] == 'service_worker' and worker.get('url', '').startswith(f'chrome-extension://{EXT_ID}/'):
                result = self.browser.evaluate(worker['id'], expression)
                if result:
                    return worker['id'], result['target'], result['tab']
        raise LoginError('profile-tab-unavailable')

    def new_mail_tab(self, page):
        # The run() navigation below loads Gmail once, after its target exists.
        return self.new_profile_tab(page)

    def emailed_code(self, page, state, host):
        mailbox = state.get('email')
        if host == 'ebay.com' or host.endswith('.ebay.com'):
            mailbox = load_sites()['ebay']['email_mailbox']
        if not mailbox:
            raise LoginError('email-recipient-not-confirmed')
        worker, mail, tab = self.new_mail_tab(page)
        try:
            # The same Login instance shares its total time budget with Google
            # re-verification, including a matching 1Password account pick.
            self.run(mail, url='https://mail.google.com/mail/u/0/', preferred=mailbox, allow_email=False)
            owner = None
            end = self.clock() + min(10, self.remaining())
            while self.clock() < end:
                owner = self.browser.evaluate(mail, MAIL_OWNER_JS)
                if owner:
                    break
                self.sleep(0.2)
            if owner != mailbox:
                raise LoginError('gmail-account-not-confirmed')
            parts = host.split('.')
            site = parts[-3] if len(parts) > 2 and parts[-2:] == ['co', 'uk'] else parts[-2] if len(parts) > 1 else host
            search = f'in:anywhere from:{site} newer_than:15m'
            query = urllib.parse.quote(search, safe='')
            old_loader = self.browser.call(mail, 'Page.getFrameTree').get('frameTree', {}).get('frame', {}).get('loaderId')
            navigation = self.browser.call(mail, 'Page.navigate', {'url': f'https://mail.google.com/mail/u/0/#search/{query}'}, timeout=15)
            if navigation.get('errorText'):
                raise LoginError('mail-search-navigation-failed')
            if not navigation.get('loaderId'):
                # A same-document hash change can briefly leave inbox rows in
                # place. Reload the search URL before reading any subject.
                self.browser.call(mail, 'Page.reload')
                if old_loader:
                    end = self.clock() + min(15, self.remaining())
                    while self.clock() < end:
                        new_loader = self.browser.call(mail, 'Page.getFrameTree').get('frameTree', {}).get('frame', {}).get('loaderId')
                        if new_loader and new_loader != old_loader:
                            break
                        self.sleep(0.1)
                    else:
                        raise LoginError('mail-search-did-not-load')
            end = self.clock() + min(30, self.remaining())
            code = None
            while self.clock() < end:
                # Read only the first result's subject, never inbox/body text.
                expression = MAIL_SUBJECT_JS.replace('QUERY', json.dumps(search)).replace('SITE', json.dumps(site))
                code = email_code(self.browser.evaluate(mail, expression))
                if code:
                    break
                self.sleep(0.5)
            if not code:
                raise LoginError('email-code-not-found')
            self.activate(page)
            current = self.browser.evaluate(page, EMAIL_CODE_JS)
            if not current or not current.get('boxes') or current.get('email') != state.get('email'):
                raise LoginError('email-code-page-changed')
            boxes = current['boxes']
            if len(boxes) > 1 and len(boxes) != len(code):
                raise LoginError('email-code-length-mismatch')
            first = boxes[0]
            click(self.browser, page, first['x'], first['y'])
            for char in code:
                self.browser.call(page, 'Input.insertText', {'text': char})
            code = None
        finally:
            # Only the tab created by this invocation, never an existing Gmail
            # tab belonging to the user or the lead's simultaneous login test.
            with contextlib.suppress(Exception):
                self.browser.evaluate(worker, f'chrome.tabs.remove({int(tab)}).then(()=>true)')

    def menu(self, page, timeout=3):
        deadline = self.clock() + timeout
        while self.clock() < deadline:
            for target in self.browser.list_targets():
                url = target.get('url', '')
                if (target.get('parentId') == page and url.startswith('chrome-extension://')
                        and urllib.parse.urlsplit(url).path.endswith('/inline/menu/menu.html')):
                    try:
                        items = self.browser.evaluate(target['id'], MENU_JS)
                    except LoginError:
                        continue
                    if items:
                        return target, items
            self.sleep(0.05)
        raise LoginError('onepassword-menu-unavailable')

    def select(self, page, field, host, preferred):
        self.activate(page)
        expression = FIELD_JS if field['kind'] == 'username' else FIELD_JS.replace('const e=user||password||otp;', 'const e=otp||password||user;')
        current = self.browser.evaluate(page, expression)
        if not current or current.get('host') != host or not current.get('field') or current['field']['key'] != field['key']:
            raise LoginError('login-step-changed')
        field = current['field']
        self.browser.evaluate(page, 'document.activeElement?.blur(); undefined')
        click(self.browser, page, field['x'], field['y'])
        menu, items = self.menu(page)
        # An OTP menu can offer the separate vault item holding the stored
        # authenticator code. The sole offered item is the site-scoped choice.
        shown_email = self.browser.evaluate(page, ACCOUNT_EMAIL_JS)
        if shown_email:
            matching = [i for i in items if shown_email.casefold() in
                        [s.casefold() for s in re.findall(r'[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}', i['text'], re.I)]]
            if matching:
                items = matching
            elif field['kind'] != 'otp':
                raise LoginError('shown-account-not-in-onepassword')
        item = items[0] if ((shown_email and len(items) == 1 and shown_email.casefold() in items[0]['text'].casefold()) or
                           (field['kind'] == 'otp' and len(items) == 1)) else automatic_choice(items, preferred, self.choices.get(host))
        if item is None:
            if self.choose is request_choice:
                item = self.choose(host, items, page, timeout=min(120, self.remaining()))
            else:
                item = self.choose(host, items, page)
            self.choices.save(host, item['text'])
            # The user's click may close or move the menu. Re-open and verify the
            # account, never reuse an old item's coordinates or index.
            self.browser.evaluate(page, 'document.activeElement?.blur(); undefined')
            current = self.browser.evaluate(page, FIELD_JS)
            if not current or not current.get('field') or current['host'] != host:
                raise LoginError('login-page-changed')
            click(self.browser, page, current['field']['x'], current['field']['y'])
            menu, items = self.menu(page)
            item = rematch_account(items, item)
            self.choices.save(host, item['text'])
        fresh = self.browser.evaluate(menu['id'], MENU_JS)
        item = rematch_account(fresh or [], item)
        self.browser.call(page, 'DOM.enable')
        self.browser.call(page, 'DOM.getDocument', {'depth': 0})
        owner = self.browser.call(page, 'DOM.getFrameOwner', {'frameId': menu['id']})
        node = {'backendNodeId': owner['backendNodeId']} if owner.get('backendNodeId') else {'nodeId': owner['nodeId']}
        model = self.browser.call(page, 'DOM.getBoxModel', node)['model']
        box = model['content']
        # The iframe content origin is the top-left point of the content quad.
        click(self.browser, page, box[0] + item['x'], box[1] + item['y'])
        # Account title only. Email/user names are allowed in the choice store
        # and popup, but are removed from the diagnostic account title.
        title = re.sub(r'\S+@\S+', '', item.get('title', '')).strip()[:100]
        return title

    def run(self, page, url=None, preferred=None, allow_email=True):
        if self.hard_deadline is None:
            self.hard_deadline = self.clock() + 135
        if self.remaining() <= 0:
            raise LoginError('login-budget-expired')
        if url:
            parsed = urllib.parse.urlsplit(url)
            if parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username or parsed.password:
                raise LoginError('invalid-login-url')
            navigation = self.browser.call(page, 'Page.navigate', {'url': url}, timeout=min(15, self.remaining()))
            if navigation.get('errorText'):
                raise LoginError('navigation-failed')
            loader = navigation.get('loaderId')
            if loader:
                end = self.clock() + 15
                while self.clock() < end:
                    frame = self.browser.call(page, 'Page.getFrameTree').get('frameTree', {}).get('frame', {})
                    if frame.get('loaderId') == loader:
                        break
                    self.sleep(0.1)
                else:
                    raise LoginError('navigation-did-not-finish')
        deadline = self.clock() + 15
        selected = False
        last_step = None
        last_action = None
        submitted = set()
        next_clicked = set()
        email_entered = False
        ebay_email_clicked = False
        captcha_checked_at = -100
        clear_since = None
        title = ''
        host = ''
        while self.clock() < deadline:
            if self.remaining() <= 0:
                raise LoginError('login-budget-expired')
            expression = FIELD_JS if not selected else FIELD_JS.replace('const e=user||password||otp;', 'const e=otp||password||user;')
            try:
                state = self.browser.evaluate(page, expression)
            except LoginError as error:
                if str(error) not in ('cdp-timeout', 'target-unavailable', 'page-script-failed'):
                    raise
                self.sleep(0.1)
                continue
            if not state:
                self.sleep(0.1)
                continue
            host = state['host']
            if not preferred and (host == 'ebay.com' or host.endswith('.ebay.com')):
                preferred = load_sites()['ebay'].get('account')
            field = state.get('field')
            login_path = re.search(r'login|logon|sign.?in|/auth(?:/|$)', urllib.parse.urlsplit(state['url']).path, re.I)
            if state.get('workspaceStage'):
                login_path = False
            if (field or login_path) and self.clock() - captcha_checked_at >= 0.5:
                captcha_checked_at = self.clock()
                if self.browser.evaluate(page, CAPTCHA_JS):
                    request_choice(host, [{'text': 'Done'}], page, timeout=min(120, self.remaining()),
                                   question=f'Please finish the robot check on {host}.', done_when=CAPTCHA_DONE_JS)
                    if not self.browser.evaluate(page, CAPTCHA_DONE_JS):
                        raise LoginError('robot-check-not-finished')
                    deadline = self.clock() + min(15, self.remaining())
                    continue
            if allow_email and not email_entered and (not field or field['kind'] == 'otp') and (field or login_path):
                email_state = self.browser.evaluate(page, EMAIL_CODE_JS)
                if email_state:
                    self.emailed_code(page, email_state, host)
                    email_entered = True
                    selected = True
                    last_action = self.clock()
                    deadline = self.clock() + min(15, self.remaining())
                    continue
            if not field:
                if not ebay_email_clicked and (host == 'ebay.com' or host.endswith('.ebay.com')):
                    if self.browser.evaluate(page, EBAY_EMAIL_JS):
                        ebay_email_clicked = True
                        clear_since = None
                        deadline = self.clock() + min(15, self.remaining())
                        self.sleep(0.1)
                        continue
                if host == 'accounts.google.com' and state['url'] not in next_clicked:
                    shown = self.browser.evaluate(page, ACCOUNT_EMAIL_JS)
                    if shown and (not preferred or preferred.casefold() == shown.casefold()):
                        button = self.browser.evaluate(page, GOOGLE_NEXT_JS)
                        if button:
                            click(self.browser, page, button['x'], button['y'])
                            next_clicked.add(state['url'])
                            self.sleep(0.1)
                            continue
                if state.get('ready') == 'complete' and not login_path:
                    clear_since = self.clock() if clear_since is None else clear_since
                    if self.clock() - clear_since >= 0.5:
                        return {'host': host, 'account_title': title,
                                'status': 'signed-in' if selected else 'already-signed-in'}
                self.sleep(0.1)
                continue
            clear_since = None
            step = (state['url'], field['key'])
            if selected and self.clock() - last_action < 0.4:
                self.sleep(0.1)
                continue
            if selected and step == last_step and step not in submitted:
                button = self.browser.evaluate(page, SUBMIT_JS.replace('KEY', json.dumps(field['key'])))
                if button:
                    click(self.browser, page, button['x'], button['y'])
                    submitted.add(step)
                    last_action = self.clock()
                    self.sleep(0.1)
                    continue
            # Don't repeatedly submit the same field while a site is loading.
            if step != last_step:
                first = not selected
                title = self.select(page, field, host, preferred)
                selected = True
                last_step = step
                last_action = self.clock()
                if first:
                    deadline = self.clock() + 15
            self.sleep(0.1)
        raise LoginError('login-did-not-finish')


def ensure_sites(browser, anchor, names, config, factory=Login, deadline=None):
    """Yield one result per site, at most one owned scratch tab, preserve anchor."""
    worker, pages = profile_pages(browser, anchor)
    identity = profile_identity(browser, anchor)
    runner = factory(browser)
    runner.hard_deadline = deadline if deadline is not None else time.monotonic() + 135
    temporary = None
    retained = False
    blocked = False
    try:
        with profile_lock(identity, timeout=max(0, runner.hard_deadline - time.monotonic())):
            _, pages = profile_pages(browser, anchor)
            for name in names:
                started = time.monotonic()
                specification = config.get(name)
                if not specification:
                    yield {'site': name, 'host': '', 'status': 'needs-user', 'reason': 'unknown-site', 'elapsed_ms': 0}
                    continue
                if blocked:
                    yield {'site': name, 'host': '', 'status': 'needs-user', 'reason': 'previous-site-needs-user', 'elapsed_ms': 0}
                    continue
                host = urllib.parse.urlsplit(specification['login_url']).hostname
                try:
                    pattern = re.compile(specification['session_url'], re.I)
                    cached = False
                    for existing in pages:
                        if not pattern.search(existing['url']):
                            continue
                        selector = json.dumps(specification.get('session_selector', ''))
                        text = json.dumps(specification.get('session_text', ''))
                        expression = """(() => { const selector=SELECTOR;
                          return document.readyState==='complete' &&
                            new RegExp(PATTERN,'i').test(location.href) &&
                            ![...document.querySelectorAll('input[type=password]')].some(e=>e.getBoundingClientRect().width>0) &&
                            (!selector||!!document.querySelector(selector)) &&
                            (!TEXT||document.body.innerText.includes(TEXT)); })()""".replace('SELECTOR', selector).replace('PATTERN', json.dumps(specification['session_url'])).replace('TEXT', text)
                        try:
                            valid = browser.evaluate(existing['target'], expression, timeout=0.5)
                        except LoginError:
                            continue  # discarded/stale tab: use the owned scratch tab
                        if valid:
                            cached = True
                            host = urllib.parse.urlsplit(existing['url']).hostname
                            break
                    if cached:
                        result = {'host': host, 'account_title': '', 'status': 'ok'}
                    else:
                        if temporary is None:
                            temporary = runner.new_profile_tab(anchor)
                        _, page, _ = temporary
                        result = runner.run(page, specification['login_url'], preferred=specification.get('account')) if specification.get('account') else runner.run(page, specification['login_url'])
                        result['status'] = 'signed-in' if result['status'] == 'signed-in' else 'ok'
                        # A fresh scratch target per site avoids carrying a
                        # detached renderer session across several origins.
                        # Only one scratch tab exists at a time.
                        runner.restore_active()
                        browser.evaluate(temporary[0], f'chrome.tabs.remove({int(temporary[2])}).then(()=>true)')
                        temporary = None
                except Exception as error:
                    reason = str(error) if isinstance(error, LoginError) else 'connection-or-setup-failed'
                    result = {'host': host, 'account_title': '', 'status': 'needs-user', 'reason': reason}
                    if temporary:
                        # Keep the failed login page for the popup's Open button.
                        # Do not replace it with another site after asking the user.
                        retained = True
                        blocked = True
                        result['target_id'] = temporary[1]
                        with contextlib.suppress(Exception):
                            failure_popup(host, temporary[1])
                result.update(site=name, elapsed_ms=round((time.monotonic() - started) * 1000, 1))
                yield result
    finally:
        runner.restore_active()
        if temporary and not retained:
            with contextlib.suppress(Exception):
                browser.evaluate(temporary[0], f'chrome.tabs.remove({int(temporary[2])}).then(()=>true)')
