#!/usr/bin/env python3
"""An isolated extension end: real relay/Unix socket, tiny deterministic page model."""
import base64
import json
import os
from pathlib import Path
import tempfile
import re
import signal
import subprocess
import sys

PNG = base64.b64encode(base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aD1sAAAAASUVORK5CYII=')).decode()


def main():
    selected = os.environ.get('AGENT_BROWSER_SOCK')
    if not selected:
        sys.exit('fake-bridge: AGENT_BROWSER_SOCK must name a temporary test socket')
    path = Path(selected).expanduser().resolve()
    live = [Path.home()/'.local/state'/name/'sock' for name in ('agent-browser', 'agent-browser-test')]
    aliases_live = any(path == socket.resolve() for socket in live)
    for socket in live:
        try:
            aliases_live = aliases_live or path.samefile(socket)
        except OSError:
            pass
    if aliases_live or not path.is_relative_to(Path(tempfile.gettempdir()).resolve()):
        sys.exit('fake-bridge: refusing live or non-temporary socket')
    relay = subprocess.Popen([sys.executable, sys.argv[1], 'relay'], stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, text=True, bufsize=1)
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
    pages, next_id, active, held = {}, 0, None, []
    accounts = True
    profiles = [{'id':'work-id','name':'Work'},{'id':'personal-id','name':'Personal'}]

    def reply(value):
        relay.stdin.write(json.dumps(value) + '\n')
        relay.stdin.flush()

    def handle(m):
        nonlocal next_id, active, accounts
        op = m['op']
        if op == 'fixture.accounts':
            accounts = bool(m['enabled'])
            return {}
        if op == 'profiles':
            if not accounts:
                raise ValueError('Profiles are not supported by this editor')
            return {'profiles': profiles}
        if op == 'fixture.echo':
            return {'echo': m.get('value')}
        if op == 'fixture.hold':
            held.append(m)
            return None
        if op == 'fixture.release':
            for h in reversed(held):
                reply({'id': h['id'], 'ok': True, 'echo': h.get('value')})
            held.clear()
            return {}
        if op == 'tabs':
            return {'tabs': [{'tab': t, 'title': p['title'], 'url': p['url'], 'active': t == active, 'lite': p['lite']}
                             for t, p in pages.items()]}
        if op == 'open':
            profile = m.get('profile')
            selected_profile = None
            if 'profile' in m:
                if not accounts:
                    raise ValueError('Profiles are not supported by this editor')
                selected_profile = next((entry['id'] for entry in profiles if entry['name'] == profile), None)
                if selected_profile is None:
                    raise ValueError('Unknown browser profile: ' + str(profile))
            if m['url'] == 'https://bad.invalid':
                raise ValueError('could not open fixture page')
            next_id += 1
            ident = f't{next_id}'
            pages[ident] = {'url': m['url'], 'title': 'Fixture', 'text': 'Welcome to the fixture',
                            'reloads': 0, 'profile': selected_profile, 'lite': not m.get('full', False), 'read': False, 'focus': None, 'input': '', 'mouse': [], 'keys': [],
                            'calls': [], 'expressions': [], 'hidden': False, 'selection': [0, 0]}
            if not m.get('background', True):
                active = ident
            return {'tab': ident}
        tab = m.get('tab')
        if tab not in pages:
            raise ValueError('Unknown browser tab: ' + str(tab))
        page = pages[tab]
        if op == 'fixture.hidden':
            page['hidden'] = True
            return {}
        if op == 'lite':
            page['lite'] = m['enabled']
            return {}
        if op == 'fixture.sleep':
            page['read'] = False
            page['asleep'] = True
            page['wake_fail'] = m.get('fail', False)
            return {}
        if op == 'show':
            if page['lite']:
                page['lite'] = False
                page['reloads'] += 1
                page['read'] = False
            active = tab
            return {}
        if op == 'close':
            del pages[tab]
            if active == tab:
                active = None
            return {}
        if op != 'cdp':
            raise ValueError('Unknown bridge operation: ' + op)
        if page.get('asleep'):
            if page.get('wake_fail'):
                raise ValueError('Browser tab is asleep or closed: wake failed')
            page['asleep'] = False
        method, params = m['method'], m.get('params', {})
        page['calls'].append({'method': method, 'params': params})
        if method == 'Page.navigate':
            if params['url'] == 'https://navigation-error.invalid':
                return {'result': {'errorText': 'net::ERR_NAME_NOT_RESOLVED'}}
            page.update(url=params['url'], read=False)
            return {'result': {'frameId': 'frame'}}
        if method == 'Runtime.evaluate':
            expression = params['expression']
            page['expressions'].append(expression)
            if '/* agent-browser:read */' in expression:
                page['read'] = True
                text = f'Title: {page["title"]}\nURL: {page["url"]}\n\n[1] link "Docs"\n[2] input text "Email"\n[3] button "Sign in"\n\n' + page['text']
                if 'long.invalid' in page['url']:
                    text += '\n' + 'x' * 7000
                value = text if 'const full = true;' in expression or len(text) <= 6000 else text[:6000] + '\n[Truncated; use read --full for the rest]'
            elif expression == 'document.visibilityState === "visible"':
                value = not page['hidden']
            elif any('/* agent-browser:' + action + ' */' in expression for action in ('click', 'type', 'key')):
                def failure(message):
                    return {'result': {'exceptionDetails': {'text': message}}}

                def insert(text):
                    start, end = page['selection']
                    page['input'] = page['input'][:start] + text + page['input'][end:]
                    page['selection'] = [start + len(text)] * 2

                if '/* agent-browser:key */' not in expression:
                    number = int(re.search(r'data-agent-browser-id="(\d+)"', expression)[1])
                    if not page['read'] or number not in [1, 2, 3]:
                        return failure('Element is stale or missing; read the page again')
                    if '/* agent-browser:click */' in expression:
                        page['focus'] = number
                        if number == 1:
                            page.update(url='https://fixture.invalid/docs', read=False)
                        elif number == 3:
                            page['text'] = 'Signed in as ' + page['input']
                    else:
                        if number != 2:
                            return failure('Element is not a text field')
                        page['focus'] = number
                        text, _ = json.JSONDecoder().raw_decode(expression.split('const text = ', 1)[1])
                        insert(text)
                else:
                    payload, _ = json.JSONDecoder().raw_decode(expression.split('const params = ', 1)[1])
                    if page['focus'] is None:
                        return failure('No control is focused')
                    key, modifiers = payload['key'], payload.get('modifiers', 0)
                    if modifiers & 6 and key.lower() == 'a' and not modifiers & 1:
                        page['selection'] = [0, len(page['input'])]
                    elif modifiers & 7:
                        return failure('This shortcut needs trusted input; ask the user to show the tab')
                    elif key == 'Enter':
                        page['text'] = 'Signed in as ' + page['input']
                    elif key in ('Backspace', 'Delete'):
                        start, end = page['selection']
                        if start == end:
                            if key == 'Backspace':
                                start = max(0, start - 1)
                            else:
                                end = min(len(page['input']), end + 1)
                        page['selection'] = [start, end]
                        insert('')
                    elif len(key) == 1:
                        insert(key)
                    elif key != 'Escape':
                        return failure('This key needs trusted input; ask the user to show the tab')
                value = True
            elif '/* agent-browser:locate */' in expression or '/* agent-browser:focus */' in expression:
                number = int(re.search(r'data-agent-browser-id="(\d+)"', expression)[1])
                if not page['read'] or number not in [1, 2, 3]:
                    return {'result': {'exceptionDetails': {'text': 'Element is stale or missing; read the page again'}}}
                if '/* agent-browser:focus */' in expression:
                    page['focus'] = number
                    value = True
                else:
                    page['point'] = number
                    value = {'x': 20 * number, 'y': 30}
            elif '/* agent-browser:text */' in expression:
                needle = json.loads(expression[expression.index('.includes(') + len('.includes('):-1])
                value = needle in page['text']
            elif expression == 'document.readyState':
                value = 'loading' if 'never-load.invalid' in page['url'] else 'complete'
            elif expression == '__stats__':
                value = {k: page[k] for k in ['input', 'mouse', 'keys', 'calls', 'expressions', 'profile', 'reloads']}
            elif expression.startswith('throw '):
                return {'result': {'exceptionDetails': {'exception': {'description': 'Error: fixture JavaScript failed\n at fixture'}}}}
            elif expression == '1 + 2':
                value = 3
            elif expression == 'undefined':
                return {'result': {'result': {'type': 'undefined'}}}
            else:
                value = json.loads(expression)
            return {'result': {'result': {'value': value}}}
        if method.startswith('Input.') and page['hidden']:
            return {'result': {}}
        if method == 'Input.dispatchMouseEvent':
            page['mouse'].append(params)
            if params['type'] == 'mouseReleased':
                if page.get('point') == 3:
                    page['text'] = 'Signed in as ' + page['input']
                elif page.get('point') == 1:
                    page.update(url='https://fixture.invalid/docs', read=False)
            return {'result': {}}
        if method == 'Input.insertText':
            if page['focus'] != 2:
                raise ValueError('No text field focused')
            page['input'] += params['text']
            return {'result': {}}
        if method == 'Input.dispatchKeyEvent':
            page['keys'].append(params)
            return {'result': {}}
        if method == 'Page.captureScreenshot':
            return {'result': {'data': PNG}}
        raise ValueError('Unsupported CDP method: ' + method)

    try:
        for line in relay.stdout:
            m = json.loads(line)
            try:
                result = handle(m)
                if result is not None:
                    reply({'id': m['id'], 'ok': True, **result})
            except (ValueError, KeyError) as error:
                reply({'id': m['id'], 'ok': False, 'error': str(error)})
    except KeyboardInterrupt:
        pass
    finally:
        relay.stdin.close()
        try:
            relay.wait(timeout=3)
        except subprocess.TimeoutExpired:
            relay.terminate()
            try:
                relay.wait(timeout=3)
            except subprocess.TimeoutExpired:
                relay.kill()
                relay.wait()


if __name__ == '__main__':
    main()
