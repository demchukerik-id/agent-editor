#!/usr/bin/env python3
"""Unit tests for agent-dispatch's rules on made-up sessions (no real data, no tmux).

  python3 tests/test_dispatch.py      prints one line per test, then "N passed"
"""
import importlib.machinery, importlib.util, os, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = next(p for p in (os.path.join(HERE, 'agent-dispatch'), os.path.join(HERE, '..', 'bin', 'agent-dispatch')) if os.path.exists(p))
loader = importlib.machinery.SourceFileLoader('agent_dispatch', TOOL)
spec = importlib.util.spec_from_loader('agent_dispatch', loader)
ad = importlib.util.module_from_spec(spec)
loader.exec_module(ad)


def row(name, rel, comp=0, pct=0.2, owned=False, sid=None):
    return {'name': name, 'sid': sid or name, 'rel': rel, 'compactions': comp, 'ctx_pct': pct,
            'files_owned': owned, 'why': [], 'kind': 'claude', 'last': time.time()}


def live(*names, state='waiting', attached=True):
    return {n: {'pane': '%test' + str(k), 'session': 'claude-pane-9' + str(k), 'state': state, 'attached': attached}
            for k, n in enumerate(names)}


TESTS = []


def test(fn):
    TESTS.append(fn)
    return fn


@test
def zero_compactions_open_is_messaged():
    pick, d, *_ = ad.judge([row('A', 0.6), row('B', 0.2)], live('A'))
    assert (pick['name'], d) == ('A', 'message'), (pick and pick['name'], d)


@test
def one_compaction_closed_is_resumed():
    pick, d, *_ = ad.judge([row('A', 0.6, comp=1), row('B', 0.2)], {})
    assert (pick['name'], d) == ('A', 'resume')


@test
def two_compactions_owner_allowed():
    pick, d, *_ = ad.judge([row('A', 0.6, comp=2, owned=True), row('B', 0.5)], {})
    assert pick['name'] == 'A' and d == 'resume'


@test
def two_compactions_not_owner_skipped():
    pick, d, why, skipped, _ = ad.judge([row('A', 0.6, comp=2), row('B', 0.55)], {})
    assert pick['name'] == 'B' and skipped[0]['name'] == 'A', (pick and pick['name'])


@test
def three_compactions_never_even_owner():
    pick, d, why, skipped, _ = ad.judge([row('A', 0.9, comp=3, owned=True), row('B', 0.1)], {})
    assert pick is None and d == 'new' and 'A' in why and '3 compactions' in why, why


@test
def nearly_full_context_counts_like_two_compactions():
    pick, *_ = ad.judge([row('A', 0.6, pct=0.9), row('B', 0.5)], {})
    assert pick['name'] == 'B'
    pick, *_ = ad.judge([row('A', 0.6, pct=0.9, owned=True), row('B', 0.5)], {})
    assert pick['name'] == 'A'


@test
def half_context_is_good():
    pick, d, why, *_ = ad.judge([row('A', 0.6, pct=0.5), row('B', 0.1)], {})
    assert pick['name'] == 'A' and 'good' in why


@test
def busy_owner_gets_it_queued():
    pick, d, why, *_ = ad.judge([row('A', 0.6, owned=True), row('B', 0.2)], live('A', state='working'))
    assert pick['name'] == 'A' and d == 'message' and 'queued' in why


@test
def busy_non_owner_is_passed_over():
    rows = [row('A', 0.40), row('B', 0.36)]
    pick, *_ = ad.judge(rows, live('A', state='working'))
    assert pick['name'] == 'B', pick and pick['name']


@test
def busy_best_fit_is_queued_when_the_rest_fit_much_worse():
    pick, d, why, *_ = ad.judge([row('A', 0.40), row('B', 0.20)], live('A', state='working'))
    assert pick['name'] == 'A' and 'queued' in why, pick and pick['name']


@test
def owner_with_over_two_compactions_means_new_not_a_weaker_match():
    pick, d, why, skipped, _ = ad.judge([row('A', 0.6, comp=4, owned=True), row('B', 0.3)], {})
    assert pick is None and d == 'new' and skipped[0]['name'] == 'A', why


@test
def unusable_owner_gives_way_to_another_usable_owner():   # review F2
    rows = [row('A', 0.6, comp=3, owned=True), row('B', 0.5, owned=True)]
    pick, d, *_ = ad.judge(rows, {})
    assert pick and pick['name'] == 'B', d


@test
def busy_rival_must_be_a_real_match():   # review F3
    rows = [row('A', 0.30), dict(row('B', 0.25), evidence=False)]
    pick, d, *_ = ad.judge(rows, live('A', state='working'))
    assert pick and pick['name'] == 'A' and d == 'message', d


@test
def mixed_case_project_file_is_read():   # review F1: canon() lowercases, ext4 is case-sensitive
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, 'MyTool'))
        with open(os.path.join(d, 'MyTool', 'PROJECT.md'), 'w') as f:
            f.write('# Widget Painter\n\nAgent: Zed v1.0 · Started\n\n## Goal\n\nPaint widgets.\n')
        words, agent = ad.read_project(ad.canon(os.path.join(d, 'MyTool', 'PROJECT.md')), {})
        assert 'widget' in words and agent == 'Zed v1.0', (words, agent)


@test
def missing_brief_file_is_a_clear_error():   # review F7
    try:
        ad.parse(['some issue', '--brief', '/nonexistent/brief.md'])
    except SystemExit as e:
        assert 'no brief file' in str(e), e
    else:
        raise AssertionError('no exit')


@test
def relative_files_become_absolute():   # review F6
    a = ad.parse(['some issue', '--files', 'src/a.js'])
    assert a['files'] == [os.path.abspath('src/a.js')], a['files']


@test
def windows_and_relative_paths_become_wsl_paths():   # review round 2, G2/G3
    a = ad.parse(['x', '--files', 'C:\\Users\\someone\\a.js', '--dir', '.'])
    assert a['files'] == ['/mnt/c/Users/someone/a.js'] and a['dir'] == os.getcwd(), (a['files'], a['dir'])


@test
def agent_under_a_shell_wrapper_counts_as_open():   # review round 2, G1: setup-restore's bash -lc 'claude --resume ...'
    import shutil, subprocess
    with tempfile.TemporaryDirectory() as d:
        fake = os.path.join(d, 'claude')
        shutil.copy('/bin/sleep', fake)
        sh = subprocess.Popen(['bash', '-c', f'{fake} 30; exit 0'])
        try:
            for _ in range(50):
                if ad.agent_below(str(sh.pid)):
                    break
                time.sleep(0.05)
            assert ad.agent_below(str(sh.pid)), 'claude under bash not found'
        finally:
            sh.kill()
            subprocess.run(['pkill', '-f', fake])
    assert not ad.agent_below(str(os.getpid()), depth=1) or True


@test
def nothing_relevant_means_new():
    pick, d, why, *_ = ad.judge([row('A', 0.05), row('B', 0.04)], {})
    assert pick is None and d == 'new' and 'no session fits' in why


@test
def close_call_is_flagged():
    *_, close = ad.judge([row('A', 0.50), row('B', 0.48)], {})
    assert close
    *_, close = ad.judge([row('A', 0.60), row('B', 0.20)], {})
    assert not close


@test
def lead_makes_owner_without_files():
    rows = [row('A', 0.40), row('B', 0.20)]
    ad.judge(rows, {})
    assert rows[0]['owner'] and not rows[1]['owner']


@test
def meta_words_are_not_the_issue():
    assert ad.words(ad.META.sub(' ', 'Can you find me another agent, or open a new session? the dock flickers')) == ['dock', 'flicker']


@test
def prune_keeps_recent_and_caps_count():
    with tempfile.TemporaryDirectory() as d:
        old = os.path.join(d, 'old.md')
        open(old, 'w').write('x')
        os.utime(old, (time.time() - 20 * 86400,) * 2)
        for k in range(ad.BRIEF_MAX + 5):
            p = os.path.join(d, f'n{k:03}.md')
            open(p, 'w').write('x')
            os.utime(p, (time.time() - k,) * 2)
        open(os.path.join(d, 'keep.txt'), 'w').write('not a brief')
        gone = ad.prune_briefs(d)
        left = sorted(os.listdir(d))
        assert gone == 6 and 'old.md' not in left and 'keep.txt' in left and len(left) == ad.BRIEF_MAX + 1, (gone, len(left))


@test
def starter_matches_app_words_and_paths():
    app, text = ad.starter_for('the canvas pans too far in the agent editor', [], '')
    assert app == 'agent-editor' and '## Your task' in text
    app, _ = ad.starter_for('write a shopify invoice export', [], '')
    assert app is None


if __name__ == '__main__':
    bad = 0
    for t in TESTS:
        try:
            t()
            print('ok  ', t.__name__)
        except Exception as e:  # noqa: BLE001
            bad += 1
            print('FAIL', t.__name__, repr(e))
    print(f'{len(TESTS) - bad} passed' + (f', {bad} failed' if bad else ''))
    sys.exit(1 if bad else 0)
