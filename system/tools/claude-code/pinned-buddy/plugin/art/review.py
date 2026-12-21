#!/usr/bin/env python3
"""Review a detailed mascot's moves in the editor and mark each keep or drop.

    python3 plugin/art/review.py cluster [#rrggbb]

Opens the tmux session `mascot-review` in an editor tab: a real pin strip on top showing
the mascot, this list under it. The move that is selected plays again and again. A
mascot with ages (cluster-1.json.gz, cluster-2 ...) is reviewed age by age. The marks are
kept in ~/.cache/pinned-buddy/review/<mascot>.json: {"move": "keep" | "drop"}.

    Enter or n  next     b  back     r  replay     1-9  age
    k  keep     x  drop  u  unmark   q  quit (closes the tab)
"""

import gzip
import json
import os
import select
import subprocess
import sys
import termios
import time
import tty

HERE = os.path.dirname(os.path.realpath(__file__))
STATE = os.path.expanduser('~/.cache/pinned-buddy/review')
PIN, SESSION, TICK = os.path.join(STATE, 'pin.json'), 'mascot-review', 0.08


def art(name):
    path = os.path.join(HERE, name + '.json')
    try:
        with (open(path) if os.path.exists(path) else gzip.open(path + '.gz', 'rt')) as f:
            return json.load(f)
    except OSError:
        return None


def write_pin(**fields):
    # Everything a strip needs from a pin, written whole each time: a strip that loses its
    # chat strips the drawn mascot out of the file. The character mascot is left empty.
    pin = {'version': '', 'link': '', 'cols': 0, 'idle': ['', '', ''],
           'anims': {'still': [{'lines': ['', '', ''], 'hold': 1}]}, 'notes': [], 'closed': []}
    pin.update(fields, playId=time.time())
    with open(PIN + '.tmp', 'w') as f:
        json.dump(pin, f)
    os.replace(PIN + '.tmp', PIN)
    subprocess.run(['pkill', '-USR1', '-f', 'strip.py ' + PIN])


def pin_strip(chat):
    """The pin's strip over the list's pane."""
    strip = os.path.join(HERE, '..', 'strip', 'strip.py')
    subprocess.run(['tmux', 'split-window', '-b', '-l', '3', '-t', chat, f"python3 '{strip}' '{PIN}' {chat}"])
    subprocess.run(['tmux', 'select-pane', '-t', chat])


def open_tab(mascot, color):
    """The session with the strip and this list, and its tab in the editor."""
    os.makedirs(STATE, exist_ok=True)
    subprocess.run(['tmux', 'kill-session', '-t', SESSION], stderr=subprocess.DEVNULL)
    time.sleep(1)   # the old session's strip, hung up, still rewrites the pin file once
    write_pin(mascot=mascot, color=color, name=mascot, subline='')
    me = f"MASCOT_REVIEW=1 python3 '{os.path.realpath(__file__)}' {mascot} '{color}'"
    chat = subprocess.run(['tmux', 'new-session', '-d', '-P', '-F', '#{pane_id}', '-s', SESSION, '-x', '100', '-y', '40', me],
                          capture_output=True, text=True).stdout.strip()
    pin_strip(chat)
    tab = subprocess.run(['agent-spawn', 'retab', SESSION], capture_output=True, text=True)
    print((tab.stdout + tab.stderr).strip() or f'attach with: tmux attach -t {SESSION}')


def review(mascot, color):
    ages = [n for n in (f'{mascot}-{i}' for i in range(1, 10)) if art(n)] or [mascot]
    marks_file = os.path.join(STATE, mascot + '.json')
    marks = json.load(open(marks_file)) if os.path.exists(marks_file) else {}
    at, age, cache = 0, min(3, len(ages) - 1), {}

    def moves():
        if ages[age] not in cache:
            data = art(ages[age])
            cache[ages[age]] = [(n, sum(f.get('hold', 1) for f in frames) * data.get('tick', TICK) / TICK, n in data.get('idle', []))
                                for n, frames in data['anims'].items() if n != 'enter']
        return cache[ages[age]]

    def play():
        # A restart of the editor ends the strip, and nothing but this brings it back.
        me = os.environ.get('TMUX_PANE')
        if me and len(subprocess.run(['tmux', 'list-panes', '-t', me], capture_output=True, text=True).stdout.splitlines()) < 2:
            pin_strip(me)
            time.sleep(1.0)
        name, ticks, _ = moves()[at]
        mark = {'keep': '  (keep)', 'drop': '  (drop)'}.get(marks.get(name), '')
        write_pin(mascot=ages[age], color=color, name=name, subline=f'{ages[age]}{mark}', anim=name)
        return time.time() + ticks * TICK + 2.0

    def show():
        out = ['\x1b[2J\x1b[H', f'{mascot}: {ages[age]} ({age + 1} of {len(ages)}). The selected move repeats.', '',
               '  Enter or n  next     b  back     r  replay     1-9  age', '  k  keep     x  drop  u  unmark   q  quit', '']
        for i, (name, ticks, idle) in enumerate(moves()):
            mark = {'keep': '\x1b[32mkeep\x1b[0m', 'drop': '\x1b[31mdrop\x1b[0m'}.get(marks.get(name), '    ')
            out.append('%s %2d  %-10s %4.1f s  %s %s' % ('\x1b[1m>\x1b[0m' if i == at else ' ', i + 1, name, ticks * TICK, mark,
                                                       '\x1b[2mplays by itself\x1b[0m' if idle else ''))
        sys.stdout.write('\r\n'.join(out) + '\r\n')
        sys.stdout.flush()

    fd = sys.stdin.fileno()
    saved = termios.tcgetattr(fd)
    tty.setcbreak(fd)
    sys.stdout.write('\x1b[?25l')   # no cursor: it would blink off while the strip draws a frame
    try:
        time.sleep(1.5)     # the strip above starts first
        again = play()
        show()
        while True:
            if not select.select([fd], [], [], max(0.05, again - time.time()))[0]:
                again = play()
                continue
            key, name = os.read(fd, 8).decode(errors='ignore')[:1], moves()[at][0]
            if key in ('\n', '\r', 'n', ' '):
                at += 1
            elif key == 'b':
                at -= 1
            elif key == 'k':
                marks[name] = 'keep'
            elif key == 'x':
                marks[name] = 'drop'
            elif key == 'u':
                marks.pop(name, None)
            elif key.isdigit() and 0 < int(key) <= len(ages):
                age = int(key) - 1
            elif key == 'q':
                return
            elif key != 'r':
                continue
            at %= len(moves())
            with open(marks_file, 'w') as f:
                json.dump(marks, f)
            again = play()
            show()
    finally:
        sys.stdout.write('\x1b[?25h')
        termios.tcsetattr(fd, termios.TCSADRAIN, saved)


if __name__ == '__main__':
    if len(sys.argv) < 2 or not (art(sys.argv[1]) or art(sys.argv[1] + '-1')):
        sys.exit(__doc__)
    mascot = sys.argv[1]
    color = sys.argv[2] if len(sys.argv) > 2 else (art(mascot) or art(mascot + '-1')).get('color', '#6E86A0')
    if os.environ.get('MASCOT_REVIEW'):
        review(mascot, color)
    else:
        open_tab(mascot, color)
