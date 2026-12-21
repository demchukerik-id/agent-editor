#!/usr/bin/env python3
"""Unit tests for rec's round 4 commands (record or look at a window by name, stop --any, the 2-hour cap). Requests to
the editor are faked; only temp folders the tests create."""
import io, json, shutil, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import rec  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix='rec-targets-'))
rec.CACHE = TMP / 'cache'
rec.TARGETS_CACHE = rec.CACHE / 'targets.json'
rec.PINS = TMP / 'pins'
rec.PINS.mkdir(parents=True)
(rec.PINS / 'a.json').write_text(json.dumps({'name': 'Drift', 'version': 'v1.0', 'tmux': 'claude-pane-397', 'pane': '%397', 'colorName': 'cherry'}))
(rec.PINS / 'b.json').write_text(json.dumps({'name': 'Dune', 'version': 'v1.0', 'tmux': 'claude-pane-386', 'pane': '%386', 'colorName': 'plum'}))
TABS = [{'group': 0, 'label': 'Drift v1.0', 'active': True, 'browser': False, 'rect': {'x': 0, 'y': 0, 'w': 800, 'h': 600}},
        {'group': 1, 'label': 'claude-pane-386', 'active': True, 'browser': False, 'rect': {'x': 800, 'y': 0, 'w': 800, 'h': 600}},
        {'group': 2, 'label': 'YouTube', 'active': True, 'browser': True, 'rect': {'x': 0, 'y': 600, 'w': 800, 'h': 400}, 'page': {'x': 0, 'y': 630, 'w': 800, 'h': 370}},
        {'group': 2, 'label': 'YouTube Studio', 'active': False, 'browser': True, 'rect': {'x': 0, 'y': 600, 'w': 800, 'h': 400}}]


class Fake:
    def __init__(self, answer):
        self.calls, self.answer = [], answer

    def __call__(self, cmd, **kw):
        self.calls.append((cmd, kw))
        return self.answer(cmd, kw) if callable(self.answer) else self.answer


def args(**kw):
    base = dict(target=None, what=None, tab=None, window=None, reason=None, mic=False, max=None, fps=None, any=False, browser=False, screen=False, all_windows=False)
    base.update(kw)
    return type('A', (), base)()


class Targets(unittest.TestCase):
    def setUp(self):
        rec.me = lambda: {'label': 'Dune v1.0', 'tmux': 'claude-pane-386', 'pane': '%386', 'session': 's'}

    def run_cli(self, fn, a):
        out, err = io.StringIO(), io.StringIO()
        code = 0
        with redirect_stdout(out), redirect_stderr(err):
            try:
                fn(a)
            except SystemExit as e:
                code = e.code if isinstance(e.code, int) else 1
        return code, out.getvalue(), err.getvalue()

    def test_names_for_agent(self):
        self.assertEqual(rec.names_for('Drift'), ['Drift', 'Drift v1.0', 'claude-pane-397'])
        self.assertEqual(rec.names_for('YouTube'), ['YouTube'])

    def test_match_by_agent_name_and_tmux(self):
        self.assertEqual(rec.match_tab(TABS, 'Drift')['group'], 0)
        self.assertEqual(rec.match_tab(TABS, 'Dune')['group'], 1)   # its tab is called by its tmux session
        self.assertEqual(rec.match_tab(TABS, 'YouTube')['label'], 'YouTube')   # exact wins over part of a name

    def test_ambiguous_exits_2(self):
        code, _, err = self.run_cli(lambda a: rec.match_tab(TABS, 'tube'), None)
        self.assertEqual(code, 2)
        self.assertIn('YouTube Studio', err)

    def test_start_target_sends_pick_and_caps(self):
        f = Fake({'ok': True, 'id': 'x1'})
        rec.request = f
        code, out, _ = self.run_cli(rec.cmd_start, args(what='Drift', max=999))
        self.assertEqual(code, 0)
        cmd, kw = f.calls[0]
        self.assertEqual(cmd, 'start')
        self.assertEqual(kw['pick'], {'names': ['Drift', 'Drift v1.0', 'claude-pane-397'], 'page': False})
        self.assertEqual(kw['capMin'], 120)
        self.assertEqual(kw['agent']['color'], 'plum')
        self.assertIn('x1', out)

    def test_start_tab_is_page(self):
        f = Fake({'ok': True, 'id': 'x2'})
        rec.request = f
        self.run_cli(rec.cmd_start, args(tab='YouTube'))
        self.assertTrue(f.calls[0][1]['pick']['page'])

    def test_start_ambiguous_from_editor_exits_2(self):
        rec.request = Fake({'ok': False, 'ambiguous': True, 'error': 'matches 2', 'candidates': ['a', 'b']})
        code, _, err = self.run_cli(rec.cmd_start, args(what='x'))
        self.assertEqual(code, 2)
        self.assertIn('a', err)

    def test_outside_tab_not_in_front(self):
        rec.request = Fake(lambda cmd, kw: {'ok': True, 'windows': [{'exe': 'chrome', 'title': 'Inbox - Google Chrome'}]})
        code, _, _ = self.run_cli(rec.cmd_start, args(window='chrome', tab='YouTube'))
        self.assertNotEqual(code, 0)
        self.assertEqual(len(rec.request.calls), 1)   # never a start

    def test_start_browser_whole(self):
        f = Fake({'ok': True, 'id': 'x4'})
        rec.request = f
        code, out, _ = self.run_cli(rec.cmd_start, args(browser=True))
        self.assertEqual(code, 0)
        self.assertEqual(f.calls[0][1]['pick'], {'browser': 'whole'})
        self.assertIn('browser', out)

    def test_stop_any_goes_as_user(self):
        f = Fake({'ok': True, 'id': 'x3'})
        rec.request = f
        self.run_cli(rec.cmd_stop, args(any=True))
        self.assertEqual(f.calls[0], ('stop', {'by': 'user', 'askedBy': 'Dune v1.0'}))


if __name__ == '__main__':
    try:
        unittest.main(verbosity=1)
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
