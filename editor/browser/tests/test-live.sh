#!/usr/bin/env bash
# Manual live checks only: never launches or stops an editor.
set -euo pipefail
exec python3 - "$@" <<'PY'
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile
import time
import uuid

parser = argparse.ArgumentParser(description='Check an already running Agent Editor Test bridge; only owned tabs are touched.')
parser.add_argument('--working', action='store_true', help='explicitly target the user working editor instead of Agent Editor Test')
parser.add_argument('--show', action='store_true', help='explicitly reveal an owned tab in the browser page; changes the visible editor')
parser.add_argument('--sleep', action='store_true', help='include 390 seconds of hidden, unused tab time')
args = parser.parse_args()
cli = os.environ.get('AGENT_BROWSER_BIN', 'agent-browser')
working_socket = Path.home()/'.local/state/agent-browser/sock'
test_socket = Path.home()/'.local/state/agent-browser-test/sock'
selected_socket = working_socket if args.working else test_socket
ambient = os.environ.get('AGENT_BROWSER_SOCK')
if not args.working:
    if ambient and Path(ambient).expanduser().resolve() != test_socket.resolve():
        parser.exit(1, 'test-live: refusing a non-test AGENT_BROWSER_SOCK; unset it for Agent Editor Test, or use --working explicitly\n')
    same_socket = selected_socket.resolve() == working_socket.resolve()
    try:
        same_socket = same_socket or selected_socket.samefile(working_socket)
    except OSError:
        pass
    if same_socket:
        parser.exit(1, 'test-live: test socket aliases the working socket; refusing without --working\n')
editor_name = 'Agent Editor (WORKING; explicit --working)' if args.working else 'Agent Editor Test'
bridge_env = {**os.environ, 'AGENT_BROWSER_SOCK': str(selected_socket)}
owned, timings = [], []
baseline_ids, pending_urls = set(), set()
interrupted = None
cleaning = False


def cancel(number, _frame):
    global interrupted
    interrupted = number  # Let an in-flight open return its id so cleanup can close it.


for number in (signal.SIGINT, signal.SIGTERM):
    signal.signal(number, cancel)


def run(*parts, expected=0):
    if interrupted and not cleaning:
        raise InterruptedError('interrupted')
    result = subprocess.run([cli, *parts], capture_output=True, text=True, timeout=40, start_new_session=True, env=bridge_env)
    if parts[0] == 'open' and result.returncode == 0:
        tab = result.stdout.strip()
        if not re.fullmatch(r't\d+', tab):
            raise AssertionError('open returned an invalid tab id')
        if tab in baseline_ids or tab in owned:
            raise AssertionError('open returned an existing tab id; refusing to touch it')
        owned.append(tab)
        pending_urls.discard(parts[1])
    if result.returncode != expected:
        raise AssertionError(f"{' '.join(parts[:2])}: {result.stderr.strip() or 'unexpected exit ' + str(result.returncode)}")
    if interrupted and not cleaning:
        raise InterruptedError('interrupted')
    return result.stdout.strip() if expected == 0 else result.stderr.strip()


def open_tab(url, *options):
    # Establish ownership on a page that cannot redirect before visiting a site.
    tagged = 'about:blank#agent-browser-live-' + uuid.uuid4().hex
    pending_urls.add(tagged)
    tab = run('open', tagged, *options)
    run('goto', tab, url)
    return tab


def tabs():
    rows = []
    for line in run('tabs').splitlines():
        fields = line.split('\t')
        if len(fields) != 5:
            raise AssertionError('tabs output must include id, active, title, URL and mode')
        rows.append(dict(zip(('tab', 'active', 'title', 'url', 'mode'), fields)))
    return rows


def evaluate(tab, expression):
    return json.loads(run('eval', tab, expression))


def require(condition, message):
    if not condition:
        raise AssertionError(message)


@contextmanager
def check(name):
    started = time.monotonic()
    try:
        yield
    except BaseException as error:
        timings.append((name, 'FAIL', time.monotonic() - started))
        print(f'FAIL {name} ({timings[-1][2]:.3f} s): {error}', flush=True)
        raise
    else:
        timings.append((name, 'PASS', time.monotonic() - started))
        print(f'PASS {name} ({timings[-1][2]:.3f} s)', flush=True)


def control(snapshot, role, name):
    for line in snapshot.splitlines():
        match = re.fullmatch(r'\[(\d+)\] (.+?) (".*")', line)
        if match and re.fullmatch(role, match[2], re.I) and re.fullmatch(name, json.loads(match[3]), re.I):
            return match[1]
    raise AssertionError(f'no numbered control with role {role!r} and name {name!r}')


def ready(tab):
    deadline = time.monotonic() + 30
    while evaluate(tab, 'document.readyState') != 'complete':
        require(time.monotonic() < deadline, 'document did not finish loading')
        time.sleep(.25)


def destination(tab, article):
    deadline = time.monotonic() + 25
    while not re.search('/wiki/' + re.escape(article) + r'(?:[?#]|$)', evaluate(tab, 'location.href')):
        require(time.monotonic() < deadline, 'navigation did not reach ' + article + ' article')
        time.sleep(.25)
    ready(tab)


def close_owned():
    global cleaning
    cleaning = True
    errors = []
    # Lost open replies are reconciled only by our unique opening URL, never by
    # closing every tab that appeared since the test started.
    if pending_urls:
        try:
            current = tabs()
            for row in current:
                if row['url'] in pending_urls and row['tab'] not in baseline_ids and row['tab'] not in owned:
                    owned.append(row['tab'])
                    pending_urls.discard(row['url'])
        except Exception as error:
            errors.append('opening reconciliation failed: ' + str(error))
    for tab in owned[:]:
        try:
            run('close', tab)
        except Exception as error:
            errors.append(f'{tab}: {error}')
    try:
        remaining = {row['tab'] for row in tabs()}
    except Exception as error:
        raise AssertionError('close attempted; tab cleanup could not be verified: ' + str(error)) from error
    owned[:] = [tab for tab in owned if tab in remaining]
    require(not owned, 'owned tabs remain after cleanup: ' + ', '.join(owned) + '; ' + '; '.join(errors))
    require(baseline_ids <= remaining, 'an existing tab disappeared during cleanup')
    require(not pending_urls, 'cleanup unverified: an opening could not be reconciled; ' + '; '.join(errors))



print(f'Editor: {editor_name}\nSocket: {selected_socket}', flush=True)
failed = False
baseline_active = set()
try:
    with check('bridge available'):
        before = tabs()  # Refuse immediately, before opening anything, if unavailable.
        baseline_ids = {row['tab'] for row in before}
        baseline_active = {row['tab'] for row in before if row['active'] == '*'}
    with tempfile.TemporaryDirectory(prefix='agent-browser-live-') as tmp:
        with check('hidden link click navigates without showing the tab'):
            hidden = open_tab('https://example.com')
            ready(hidden)
            require(evaluate(hidden, 'document.visibilityState') == 'hidden', 'link-test tab is not hidden')
            controls = run('read', hidden)
            link = control(controls, 'link', 'Learn more')
            previous_url = evaluate(hidden, 'location.href')
            require('in-page' in run('click', hidden, link), 'hidden click used the wrong path')
            deadline = time.monotonic() + 25
            while evaluate(hidden, 'location.href') == previous_url:
                require(time.monotonic() < deadline, 'hidden example.com link click did not navigate')
                time.sleep(.25)
            require({row['tab'] for row in tabs() if row['active'] == '*'} == baseline_active,
                    'hidden link check changed the active tab')
        with check('background open preserves the active tab'):
            tab = open_tab('https://en.wikipedia.org')
            after = tabs()
            require({row['tab'] for row in after if row['active'] == '*'} == baseline_active,
                    'background open changed the active tab')
            require(any(row['tab'] == tab for row in after), 'opened tab missing')
        with check('read returns title, URL and numbered controls'):
            ready(tab)
            snapshot = run('read', tab)
            require('Title: ' in snapshot and 'URL: ' in snapshot, 'read omitted title or URL')
            require(re.search(r'^\[\d+\] ', snapshot, re.M), 'read omitted numbered controls')
        with check('Wikipedia search lands on the article'):
            search_role = r'(input|searchbox|combobox)( (search|text))?'
            search_name = r'(Search Wikipedia|Search|Search Wikipedia.*)'
            try:
                search = control(snapshot, search_role, search_name)
            except AssertionError:
                # Wikipedia collapses the field into a Search link at narrow widths.
                run('click', tab, control(snapshot, 'link', 'Search'))
                deadline = time.monotonic() + 15
                while True:
                    snapshot = run('read', tab)
                    try:
                        search = control(snapshot, search_role, search_name)
                        break
                    except AssertionError:
                        require(time.monotonic() < deadline, 'Search link did not reveal a search field')
                        time.sleep(.25)
            require(evaluate(tab, 'document.visibilityState') == 'hidden', 'search-test tab is not hidden')
            require('in-page' in run('type', tab, search, 'temporary text'), 'hidden typing used the wrong path')
            field_value = 'document.querySelector(\'[data-agent-browser-id="' + search + '"]\').value'
            require(evaluate(tab, field_value) == 'temporary text', 'hidden typing did not update the search field')
            require('in-page' in run('key', tab, 'Ctrl+A'), 'hidden shortcut used the wrong path')
            run('key', tab, 'c')
            require(evaluate(tab, field_value) == 'c', 'hidden select-all/printable key failed')
            run('key', tab, 'Ctrl+A')
            require('in-page' in run('type', tab, search, 'Computer', '--enter'), 'hidden type/Enter used the wrong path')
            run('wait', tab, 'machine', '--timeout', '25')
            destination(tab, 'Computer')
        with check('named link opens the linked article'):
            snapshot = run('read', tab, '--full')
            link = control(snapshot, 'link', r'(computer )?software')
            run('click', tab, link)
            run('wait', tab, 'Software', '--timeout', '25')
            destination(tab, 'Software')
        with check('screenshot is a PNG larger than 10 KB'):
            shot = Path(tmp)/'page.png'
            run('shot', tab, str(shot))
            require(shot.read_bytes().startswith(b'\x89PNG\r\n\x1a\n'), 'invalid PNG signature')
            require(shot.stat().st_size > 10 * 1024, 'PNG is not larger than 10 KB')
        with check('lite blocks images and full mode loads images'):
            lite = open_tab('https://en.wikipedia.org/wiki/Computer')
            full = open_tab('https://en.wikipedia.org/wiki/Computer', '--full')
            ready(lite)
            ready(full)
            count = 'Array.from(document.images).filter(image => image.naturalWidth > 0).length'
            require(evaluate(lite, 'document.images.length') > 0, 'image test page contains no images')
            require(evaluate(lite, count) == 0, 'lite tab loaded images')
            deadline = time.monotonic() + 25
            while evaluate(full, count) == 0:
                require(time.monotonic() < deadline, 'full tab loaded no images')
                time.sleep(.5)
        with check('tabs reports lite and full modes without taking focus'):
            current = tabs()
            modes = {row['tab']: row['mode'] for row in current}
            require(modes[lite] == 'lite' and modes[full] == 'full', 'tabs mode flags are wrong')
            require({row['tab'] for row in current if row['active'] == '*'} == baseline_active,
                    'background operations changed the active tab')
        if args.sleep:
            with check('sleep rejects old numbers and the next read works'):
                snapshot = run('read', lite)
                stale = control(snapshot, 'link', r'(computer )?software')
                marker = uuid.uuid4().hex
                evaluate(lite, 'window.__agentBrowserLiveSleepToken = ' + json.dumps(marker))
                require(all(row['tab'] != lite or row['active'] != '*' for row in tabs()), 'sleep tab is visible')
                print('Waiting 390 s without touching owned tabs; do not show the sleep tab.', flush=True)
                deadline = time.monotonic() + 390
                while time.monotonic() < deadline:
                    if interrupted:
                        raise InterruptedError('interrupted')
                    time.sleep(min(1, max(0, deadline - time.monotonic())))
                print('Sleep state cannot be queried through this bridge without waking the tab; requiring the sleep-reload error and a cleared page marker below.', flush=True)
                # A fresh read could reuse the old number, so try the stale click first.
                error = run('click', lite, stale, expected=1)
                require('Tab reloaded after sleep; read the page again' in error, 'failure did not identify a sleep reload')
                require(evaluate(lite, 'window.__agentBrowserLiveSleepToken || null') is None, 'page marker survived: no reload occurred')
                snapshot = run('read', lite)
                require('Title: ' in snapshot and 'URL: ' in snapshot, 'read after wake failed')
                control(snapshot, 'link', r'(computer )?software')
        else:
            print('SKIP sleep (0.000 s): run with --sleep for the 390-second hidden-tab check', flush=True)
        if args.show:
            with check('explicit show turns lite off, loads images and invalidates old numbers'):
                shown = lite
                previous_url = evaluate(shown, 'location.href')
                controls = run('read', shown, '--full')
                old_number = control(controls, 'link', r'(computer )?software')
                run('show', shown)
                deadline = time.monotonic() + 25
                while evaluate(shown, 'document.visibilityState') != 'visible':
                    require(time.monotonic() < deadline, 'shown tab did not become visible')
                    time.sleep(.25)
                require(any(row['tab'] == shown and row['active'] == '*' and row['mode'] == 'full' for row in tabs()), 'shown tab is not active/full')
                while evaluate(shown, count) == 0:
                    require(time.monotonic() < deadline, 'shown tab loaded no images after lite was disabled')
                    time.sleep(.25)
                require('read the page again' in run('click', shown, old_number, expected=1), 'show reload left old numbers usable')
                require('Title: ' in run('read', shown), 'read after show reload failed')
                require(evaluate(shown, 'location.href') == previous_url, 'show changed the tab URL')
        else:
            print('SKIP show (0.000 s): run with --show to reveal an owned tab, reload it and load images', flush=True)
        with check('close removes only owned tabs'):
            closing = set(owned)
            close_owned()
            remaining = {row['tab'] for row in tabs()}
            require(not (closing & remaining), 'owned tab remained after close')
            require({row['tab'] for row in before} <= remaining, 'an existing tab disappeared')
except Exception as error:
    failed = True
    print(f'test-live: {error}', file=sys.stderr)
finally:
    if owned or pending_urls:
        try:
            with check('cleanup owned tabs after failure'):
                close_owned()
        except Exception as error:
            failed = True
            print(f'test-live cleanup: {error}', file=sys.stderr)
    print('\n| Check | Status | Seconds |\n|---|---|---:|')
    for name, status, duration in timings:
        print(f'| {name} | {status} | {duration:.3f} |')
    passed = sum(status == 'PASS' for _, status, _ in timings)
    print(f'{passed}/{len(timings)} passed')
sys.exit(128 + interrupted if interrupted else 1 if failed else 0)
PY
