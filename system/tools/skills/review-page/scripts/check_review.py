#!/usr/bin/env python3
"""check_review.py <page.html> [--prototype]

Checks a review page before it is shown to the user:
  - a question (an element with data-question)
  - at least two options (data-option), exactly one chosen (data-chosen)
  - a reason in every option (data-reason), and a visual in every option (img, svg, canvas, iframe, video or .demo)
With --prototype (one interactive page with switchable variants): a visible switcher (data-switch or several
buttons), a default pick (data-chosen, data-default or an element with class "on") and a line naming the pick (data-reason).
The last line is PASS or FAIL.
"""
import sys
from html.parser import HTMLParser

VISUAL = {'img', 'svg', 'canvas', 'iframe', 'video'}


class Scan(HTMLParser):
    def __init__(self):
        super().__init__()
        self.stack, self.options, self.question, self.buttons, self.switch, self.on, self.reasons = [], [], False, 0, False, False, 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        cls = (a.get('class') or '').split()
        if 'data-question' in a:
            self.question = True
        if 'data-switch' in a:
            self.switch = True
        if 'on' in cls or 'data-default' in a:   # data-default: the pick, for switchers built by script
            self.on = True
        if tag == 'button':
            self.buttons += 1
        if 'data-reason' in a:
            self.reasons += 1
        if 'data-option' in a:
            self.options.append({'chosen': 'data-chosen' in a, 'reason': False, 'visual': False, 'depth': len(self.stack)})
        if self.options and self.options[-1].get('open', True) and len(self.stack) >= self.options[-1]['depth']:
            o = self.options[-1]
            if 'data-reason' in a:
                o['reason'] = True
            if tag in VISUAL or 'demo' in cls:
                o['visual'] = True
        if tag not in ('img', 'br', 'hr', 'meta', 'input', 'link', 'source'):
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag in self.stack:
            while self.stack and self.stack.pop() != tag:
                pass
            if self.options and len(self.stack) <= self.options[-1]['depth']:
                self.options[-1]['open'] = False


def main():
    args = [x for x in sys.argv[1:] if not x.startswith('--')]
    proto = '--prototype' in sys.argv
    if len(args) != 1:
        print(__doc__)
        sys.exit(2)
    s = Scan()
    s.feed(open(args[0], encoding='utf-8').read())
    fails = []
    if proto:
        if not (s.switch or s.buttons >= 2):
            fails.append('no visible option switcher (data-switch or 2+ buttons)')
        if not (s.on or any(o['chosen'] for o in s.options)):
            fails.append('no default pick (data-chosen, data-default or class "on")')
        if not s.reasons:
            fails.append('no line naming the pick and why (data-reason)')
    else:
        if not s.question:
            fails.append('no question (data-question)')
        if len(s.options) < 2:
            fails.append(f'{len(s.options)} option(s); need at least 2 (data-option)')
        chosen = sum(o['chosen'] for o in s.options)
        if chosen != 1:
            fails.append(f'{chosen} chosen options; need exactly 1 (data-chosen)')
        for i, o in enumerate(s.options, 1):
            if not o['reason']:
                fails.append(f'option {i} has no reason (data-reason)')
            if not o['visual']:
                fails.append(f'option {i} has no visual (img, svg, canvas, iframe, video or .demo)')
    for f in fails:
        print('FAIL', f)
    print('FAIL' if fails else 'PASS')
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
