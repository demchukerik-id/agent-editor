#!/usr/bin/env python3
"""Score agent-dispatch's decision on the labelled cases in eval-cases.json (real data, read-only).

  python3 tests/eval.py            one line per case, then the score
  python3 tests/eval.py --score    only the accuracy in percent (for bench measure)
  python3 tests/eval.py holdout-cases.json   another case file (the held-out set, never tuned on)

A case passes when the decision matches: expect_kind "reuse" -> the pick is one of `expect`;
"new" -> the decision is a new session. The asking chat is this one when run from a chat,
so set AGENT_DISPATCH_ASKER_SID to a chat id to exclude it (default: none excluded).
"""
import importlib.machinery, importlib.util, json, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = next(p for p in (os.path.join(HERE, 'agent-dispatch'), os.path.join(HERE, '..', 'bin', 'agent-dispatch')) if os.path.exists(p))
loader = importlib.machinery.SourceFileLoader('agent_dispatch', TOOL)
spec = importlib.util.spec_from_loader('agent_dispatch', loader)
ad = importlib.util.module_from_spec(spec)
loader.exec_module(ad)


def main(score_only):
    name = next((a for a in sys.argv[1:] if a.endswith('.json')), 'eval-cases.json')
    cases = json.load(open(name if os.path.exists(name) else os.path.join(HERE, name)))
    index = (ad.load_json(os.path.join(ad.win_home(), '.claude/agent-files/index.json'), {}) or {}).get('agents', {})
    cands = ad.load_sessions(index)
    # Busy changes by the minute; the unit tests cover it. Here every open session counts as idle.
    live = {k: dict(v, state='waiting') for k, v in ad.live_panes().items()}
    asker = os.environ.get('AGENT_DISPATCH_ASKER_SID', '')
    ok = found = 0
    t0 = time.time()
    for c in cases:
        rows, _ = ad.rank(c['issue'], c.get('files') or [], c.get('dir') or '', index, cands, asker)
        pick, decision, why, skipped, close = ad.judge(rows, live)
        got = pick['name'] if pick else 'new'
        want = c['expect'] if c['expect_kind'] == 'reuse' else ['new']
        hit = got in want
        ok += hit
        top = rows[0]['name'] if rows else ''
        found += (top in c['expect']) if c['expect'] else (not pick)
        if not score_only:
            print(f"{'PASS' if hit else 'FAIL'} {c['id']:<4} got {got:<22} want {'/'.join(want):<30} top-fit {top} {rows[0]['rel'] if rows else 0:.2f}"
                  f"  {c['issue'][:60]}")
    pct = round(100 * ok / len(cases))
    if score_only:
        print(pct)
    else:
        print(f'{ok}/{len(cases)} decisions right ({pct}%), top-fit right {found}/{len(cases)}, {1000 * (time.time() - t0) / len(cases):.0f} ms per case')


if __name__ == '__main__':
    main('--score' in sys.argv)
