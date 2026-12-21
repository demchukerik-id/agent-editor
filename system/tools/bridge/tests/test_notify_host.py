"""bridge-notify-host (A1) against the real resident host, off-screen only
(-6000,-6000; the user's rule: no test popups on their screen). Needs the host
built (windows/notify/build.sh) and, for --done-when, any page in the bridge
Chrome; Open is exercised "dry" (no tab switch, nothing moves on screen).

    python3 tests/test_notify_host.py
"""
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from _panel_cdp import cdp_host, connect, targets

CLI = str(Path(__file__).resolve().parent.parent / "scripts" / "bridge-notify")
FAKE = "00000000000000000000000000000ABC"


def run(*args, ok=(0,)):
    r = subprocess.run([CLI, *args], capture_output=True, text=True, timeout=20)
    assert r.returncode in ok, (args, r.returncode, r.stderr)
    return r


def show(*args):
    return run("--offscreen", *args)


def box(key):
    for b in json.loads(run("--state").stdout)["boxes"]:
        if b["key"] == key:
            return b
    return None


def gone_within(key, seconds):
    end = time.time() + seconds
    while time.time() < end:
        b = box(key)
        if b is None or b["closing"]:
            return True
        time.sleep(0.2)
    return False


def a_page_target():
    host = cdp_host()
    for target in targets(host):
        if target['type'] != 'page' or not target.get('url', '').startswith(('http://', 'https://')):
            continue
        client = None
        try:
            client = connect(host, target)
            result = client.send_command('Runtime.evaluate',
                                         {'expression': 'true', 'returnByValue': True}, timeout=1)
            if result.get('result', {}).get('result', {}).get('value') is True:
                return target['id']
        except (OSError, TimeoutError, RuntimeError):
            continue
        finally:
            if client:
                client.close()
    raise RuntimeError('No responsive HTTP page in bridge Chrome')


def test_page_target_skips_frozen_and_non_http_pages():
    from unittest.mock import Mock
    frozen, live = Mock(), Mock()
    frozen.send_command.side_effect = TimeoutError('frozen')
    live.send_command.return_value = {'result': {'result': {'value': True}}}
    pages = [{'id': 'EXT', 'type': 'page', 'url': 'chrome-extension://example/page'},
             {'id': 'FROZEN', 'type': 'page', 'url': 'https://mail.google.com/'},
             {'id': 'LIVE', 'type': 'page', 'url': 'https://example.test/'}]
    with patch(__name__ + '.cdp_host', return_value='host'), patch(__name__ + '.targets', return_value=pages), \
            patch(__name__ + '.connect', side_effect=[frozen, live]) as connection:
        assert a_page_target() == 'LIVE'
        assert connection.call_count == 2
    frozen.close.assert_called_once()
    live.close.assert_called_once()
    assert frozen.send_command.call_args.kwargs['timeout'] == 1


def test_page_target_fails_when_all_pages_unresponsive():
    from unittest.mock import Mock
    client = Mock()
    client.send_command.return_value = {'error': {'message': 'discarded'}}
    with patch(__name__ + '.cdp_host', return_value='host'), \
            patch(__name__ + '.targets', return_value=[{'id': 'BAD', 'type': 'page', 'url': 'https://example.test/'}]), \
            patch(__name__ + '.connect', return_value=client):
        try:
            a_page_target()
        except RuntimeError as error:
            assert 'No responsive' in str(error)
        else:
            raise AssertionError('unresponsive page accepted')
    client.close.assert_called_once()


def setup():
    run("--dismiss")
    time.sleep(0.6)


def test_look_open_keeps_box_3s_then_closes():
    setup()
    show("--kind", "login-needed", "--text", "look test", "--tab", FAKE, "--key", "lk1")
    assert box("lk1")["mode"] == "look"
    run("--click", "lk1", "Open", "--dry")
    time.sleep(2.0)
    b = box("lk1")
    assert b and not b["closing"], b          # still there 2 s after Open
    assert gone_within("lk1", 2.0)              # gone by about 3 s


def test_do_open_keeps_box_until_done():
    setup()
    show("--kind", "login-needed", "--text", "do test", "--tab", FAKE, "--mode", "do", "--key", "do1")
    b = box("do1")
    assert b["mode"] == "do" and b["sticky"] and b["buttons"] == ["Done"]
    run("--click", "do1", "Open", "--dry")
    time.sleep(6.5)                             # past the 5 s default and the 3 s LOOK delay
    assert box("do1") and not box("do1")["closing"]
    run("--click", "do1", "Done")
    assert gone_within("do1", 1.0)


def test_request_defaults_to_do():
    setup()
    show("--kind", "request", "--from", "%99", "q", "--button", "Yes", "--tab", FAKE, "--key", "rq1")
    assert box("rq1")["mode"] == "do"


def test_done_when_closes_3s_after_detection_not_before():
    setup()
    page = a_page_target()
    show("--kind", "login-needed", "--text", "never", "--tab", page, "--done-when", "location.protocol === 'never:'", "--key", "dw0")
    show("--kind", "login-needed", "--text", "detected", "--tab", page, "--done-when", "location.protocol.startsWith('http')", "--key", "dw1")
    time.sleep(2.0)
    b = box("dw1")
    assert b and b["auto_done"] and not b["buttons_shown"] and b["text"].endswith("(done)"), b
    assert gone_within("dw1", 3.0)
    time.sleep(1.0)
    b0 = box("dw0")
    assert b0 and not b0["auto_done"] and not b0["closing"]   # false expression: stays


def test_done_when_refuses_focus_checks():
    for expr in ("document.hasFocus()", "document.visibilityState === 'visible'", "!document.hidden"):
        r = run("--kind", "login-needed", "--text", "x", "--tab", FAKE, "--done-when", expr, ok=(2,))
        assert "not tab focus" in r.stderr


def test_look_refuses_buttons():
    r = run("--kind", "request", "--from", "%99", "q", "--button", "A", "--tab", FAKE, "--mode", "look", ok=(2,))
    assert "has no answer buttons" in r.stderr


if __name__ == "__main__":
    try:
        for name, fn in list(globals().items()):
            if name.startswith("test_"):
                fn()
                print("ok", name)
    finally:
        run("--dismiss")
