"""Draws a pinned-buddy pin in a tmux pane above its chat.

The mod writes the pin as JSON: name, version, subline, link, color and the
mascot already drawn as terminal lines (idle and each animation frame). It
sends SIGUSR1 after each write. A mascot with a detailed picture (plugin/art) is drawn
as a terminal graphic where the terminal can show one. When the chat's pane closes, this pane is
resized to fill the window, and the script exits on that resize. Between events the script blocks in select() with no timeout: it wakes
for a click, a resize or a new pin, and ticks only while an animation plays.
"""

import base64
import functools
import gzip
import json
import math
import re
import os
import random
import select
import signal
import subprocess
import sys
import termios
import textwrap
import time
import tty
import zlib

PIN_FILE, CHAT_PANE = sys.argv[1], sys.argv[2]
SELF_PANE = os.environ.get('TMUX_PANE', '')
ROWS, PAD_TOP, TICK = 3, 0, 0.08
EXPAND_MAX = 12  # text lines a double-clicked message box grows to
HEIGHT = [ROWS + PAD_TOP]  # the pane's rows now: more while a message is expanded
EXPANDED = [False]  # a message is open in full: the box takes the whole strip


def short_link(url, limit=28):
    # What the link row shows: no scheme or www., cut with an ellipsis. A click opens the full URL.
    text = url.split('://', 1)[-1]
    text = text[4:] if text.startswith('www.') else text
    return text if len(text) <= limit else text[:limit - 1] + '…'


def parse_mouse(data):
    # SGR mouse presses, ESC [ < button ; x ; y M (1-based): 0 is a left click, 64 and 65
    # the wheel up and down. Releases end in m and are skipped.
    out = []
    for button, x, y in re.findall(r'\x1b\[<(\d+);(\d+);(\d+)M', data):
        out.append((int(button), int(x), int(y)))
    return out


def load():
    # A Codex chat's strip starts on a placeholder pin (pending-<pane>.json, opened at spawn, before Codex
    # names its thread); when the thread's pin arrives the placeholder links to it, and from then on this
    # strip reads and writes the thread's own file.
    global PIN_FILE
    if os.path.islink(PIN_FILE):
        PIN_FILE = os.path.realpath(PIN_FILE)
    try:
        with open(PIN_FILE) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def len_name(pin):
    return ('♛ ' if MAIN[0] else '') + pin['name'] + (' ' + pin['version'] if pin['version'] else '')


# A project's main session gets a gold ♛ before its name. agent-projects.json names each
# project's main pane: $AGENT_PROJECTS_FILE as for agent-project, else beside the agent-files
# output folder (%USERPROFILE%\.claude). One stat every AGENT_CHECK seconds, reread only when
# it changed.
MAIN, PROJECTS = [False], [None, 0.0]


def read_main():
    """Sets MAIN: whether this chat's pane is a project's main."""
    if PROJECTS[0] is None and os.environ.get('AGENT_PROJECTS_FILE'):
        PROJECTS[0] = os.environ['AGENT_PROJECTS_FILE']
    if PROJECTS[0] is None:
        try:
            with open(os.path.expanduser('~/.config/agent-files/out')) as f:
                PROJECTS[0] = os.path.join(os.path.dirname(f.read().strip()), 'agent-projects.json')
        except OSError:
            PROJECTS[0] = ''
    try:
        stamp = os.stat(PROJECTS[0]).st_mtime
    except OSError:
        stamp = 0.0
    if stamp == PROJECTS[1]:
        return
    PROJECTS[1] = stamp
    try:
        with open(PROJECTS[0]) as f:
            MAIN[0] = any(p.get('main') == CHAT_PANE for p in (json.load(f).get('projects') or {}).values())
    except (OSError, ValueError, AttributeError):
        MAIN[0] = False


def save(pin):
    tmp = f'{PIN_FILE}.{os.getpid()}.tmp'
    with open(tmp, 'w') as f:
        json.dump(pin, f)
    os.replace(tmp, PIN_FILE)
    return pin


def close_box(pin):
    # ✕: every open message moves to the closed ones (the last 20 are kept for ✉), in the
    # pin file, which the plugin keeps when it rewrites it.
    fresh = load() or pin
    fresh['closed'] = ((fresh.get('closed') or []) + (fresh.get('notes') or []))[-20:]
    fresh['notes'] = []
    return save(fresh)


def reopen(pin):
    # ✉: the closed messages go back into the box, oldest first so the newest shows.
    fresh = load() or pin
    fresh['notes'] = sorted((fresh.get('notes') or []) + (fresh.get('closed') or []), key=lambda n: n.get('at', 0))[-20:]
    fresh['closed'] = []
    return save(fresh)


# --- the detailed picture -----------------------------------------------------------------
# plugin/art/<mascot>.json holds a mascot's detailed picture as coded pixels: one palette
# letter per pixel, '.' see-through. A palette entry is a fixed '#rrggbb' or a number, the
# pin's color mixed toward white (above 0) or black (below 0). An animation frame is the
# still picture or one of the file's "poses" (whole pictures by name, run-length coded:
# "12.3Ab" is twelve '.', three 'A', one 'b'), with the frame's "extra" pixels ([x, y,
# letter]) on top; the pin's "anim" names the animation a new playId plays. The
# animation named "enter" plays by itself when the picture takes another's place (a mushroom
# growing into its next age), and one of those listed under "idle" every IDLE seconds while
# nothing else plays; a click plays one of the rest. It is sent to the terminal as
# a sixel graphic. A sixel band is six pixel rows; the still picture's bands are encoded
# once, and an animation frame encodes only the bands its extra pixels touch.

IDLE = (12, 30)   # seconds between idle moves, picked at random in this range
ART_FOLDER = os.path.join(os.path.dirname(os.path.realpath(__file__)), '..', 'art')


RUN = re.compile(r'(.)\1{3,}')


def band(rows, width):
    """Six pixel rows as sixel data: for each color in them, one character per column whose
    bits are the rows that color fills, repeats run-length coded."""
    columns = {}
    for y, row in enumerate(rows):
        for x, color in enumerate(row):
            if color is not None:
                (columns.get(color) or columns.setdefault(color, [63] * width))[x] += 1 << y
    return '$'.join(f'#{color}' + RUN.sub(lambda m: f'!{len(m[0])}{m[1]}', bytes(columns[color]).decode('latin-1')) for color in sorted(columns))


class Art:
    def __init__(self, data, color):
        base = [int(color[i:i + 2], 16) for i in (1, 3, 5)]
        self.w, self.h, self.anims = data['w'], data['h'], data['anims']
        self.tick = data.get('tick', TICK)      # seconds a frame of it lasts
        # Pixel art ("pixel"): no size of its own, it is drawn "tall" terminal rows high, every
        # pixel of it one hard square as many screen pixels wide as fit; k is that many.
        self.pixel, self.tall, self.k = data.get('pixel'), data.get('tall'), 1
        self.index = {ch: i for i, ch in enumerate(sorted(data['palette']))}
        self.colors = ''
        for ch, i in self.index.items():
            v = data['palette'][ch]
            rgb = ([int(v[j:j + 2], 16) for j in (1, 3, 5)] if isinstance(v, str)
                   else [c * (1 + v) if v < 0 else c + (255 - c) * v for c in base])
            self.colors += '#%d;2;%d;%d;%d' % (i, *(round(c / 2.55) for c in rgb))
        self.poses, self.drawn = data.get('poses', {}), {}
        # For the picture as a PNG (see png): the palette with a see-through entry at its
        # end, each letter as that palette's byte, and the poses already turned to bytes.
        colors = sorted(self.index, key=self.index.get)
        self.see = len(colors)
        rgb = [([int(data['palette'][ch][j:j + 2], 16) for j in (1, 3, 5)] if isinstance(data['palette'][ch], str)
                else [round(c * (1 + data['palette'][ch]) if data['palette'][ch] < 0 else c + (255 - c) * data['palette'][ch]) for c in base])
               for ch in colors]
        self.plte = bytes(v for c in rgb for v in c) + b'\0\0\0'
        self.bytes = str.maketrans({**{ch: chr(i) for ch, i in self.index.items()}, '.': chr(self.see)})
        self.raw, self.fine, self.finest = {}, None, None
        self.at = {id(f): (name, i) for name, frames in self.anims.items() for i, f in enumerate(frames)}
        self.idle = [n for n in data.get('idle', []) if n in self.anims]
        self.coded = data['rows']
        self.rows, self.bands = self.draw(data['rows'])

    @property
    def head(self):
        # Pixels may be lit only where the picture sets them (P2=1), sized in pixels.
        return f'\x1bP0;1;0q"1;1;{self.w * self.k};{self.h * self.k}' + self.colors

    def scaled(self, k):
        """Pixel art as a sixel: every pixel k screen pixels wide and high."""
        if k != self.k:
            self.k, self.drawn = k, {}
            self.rows, self.bands = self.draw(self.coded)

    def draw(self, coded):
        """Coded rows (short ones end see-through) as palette numbers and their sixel bands."""
        rows = [[self.index.get(ch) for ch in row.ljust(self.w, '.') for _ in range(self.k)] for row in coded for _ in range(self.k)]
        return rows, [band(rows[y:y + 6], self.w * self.k) for y in range(0, self.h * self.k, 6)]

    def sixel(self, frame=None):
        """One frame as a sixel graphic; a pose is encoded the first time it is shown."""
        frame = frame or {}
        pose = frame.get('pose')
        if pose in self.poses and pose not in self.drawn:
            self.drawn[pose] = self.draw([re.sub(r'(\d+)(.)', lambda m: m[2] * int(m[1]), row) for row in self.poses[pose]])
        base, bands = self.drawn.get(pose, (self.rows, self.bands))
        touched = {}
        for x, y, ch in frame.get('extra', ()):
            if 0 <= x < self.w and 0 <= y < self.h:
                rows = touched.setdefault(y // 6, [row[:] for row in base[y // 6 * 6:y // 6 * 6 + 6]])
                rows[y % 6][x] = self.index[ch]
        if touched:
            bands = [band(touched[i], self.w) if i in touched else b for i, b in enumerate(bands)]
        return self.head + '-'.join(bands) + '\x1b\\'

    def lines(self, rows, coded):
        """Rows (a pose's are run-length coded, the still picture's are not) as one byte per
        pixel, the palette's."""
        plain = lambda row: re.sub(r'(\d+)(.)', lambda m: m[2] * int(m[1]), row) if coded else row
        return [bytearray(plain(row).ljust(self.w, '.').translate(self.bytes), 'latin-1') for row in list(rows) + [''] * (self.h - len(rows))]

    def png(self, frame=None, times=1):
        """One frame as a PNG file's bytes, every pixel `times` wide and high."""
        frame = frame or {}
        pose = frame.get('pose') if frame.get('pose') in self.poses else None
        if pose not in self.raw:
            if len(self.raw) > 400:
                self.raw.clear()
            self.raw[pose] = self.lines(self.poses[pose], True) if pose else self.lines(self.coded, False)
        rows = self.raw[pose]
        if frame.get('extra'):
            rows = [bytearray(row) for row in rows]
            for x, y, ch in frame['extra']:
                if 0 <= x < self.w and 0 <= y < self.h:
                    rows[y][x] = self.index[ch]
        if times > 1:
            rows = [wide for row in rows for wide in [bytes(v for v in row for _ in range(times))] * times]
        chunk = lambda kind, data: len(data).to_bytes(4, 'big') + kind + data + zlib.crc32(kind + data).to_bytes(4, 'big')
        return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', (self.w * times).to_bytes(4, 'big') + (self.h * times).to_bytes(4, 'big') + b'\x08\x03\0\0\0')
                + chunk(b'PLTE', self.plte) + chunk(b'tRNS', b'\xff' * self.see + b'\0')
                + chunk(b'IDAT', zlib.compress(b''.join(b'\0' + bytes(row) for row in rows), 3)) + chunk(b'IEND', b''))

    def sharp(self, frame, zoom, mascot, color):
        """The frame as a PNG in base64, for a terminal that lays pictures over its text at
        the screen's own resolution (see show_picture). `zoom` is how many screen pixels a
        pixel of the picture gets, and picks what it is made from: zoomed in, the mascot's
        finer picture (<mascot>@2-<age>, twice the pixels each way) when there is one, so
        zooming shows more of it and not bigger pixels; else every pixel is doubled first,
        which keeps it crisp. Zoomed in further still, a mascot that stands still is shown
        from its finest picture (<mascot>@3-<age>, which has no moves)."""
        art, times = self, 1
        if zoom > 1.15 and not self.pixel:
            if self.fine is None:
                name, dash, age = (mascot or '').rpartition('-')
                self.fine = dash and load_fine(f'{name}@2-{age}', color) or False
                self.finest = dash and load_fine(f'{name}@3-{age}', color) or False
            where = self.at.get(id(frame)) if frame else None
            if frame is None and zoom > 2.15 and self.finest:
                art = self.finest
            elif self.fine and (frame is None or where and where[0] in self.fine.anims and where[1] < len(self.fine.anims[where[0]])):
                art, frame = self.fine, self.fine.anims[where[0]][where[1]] if frame else None
            else:
                times = min(3, math.ceil(zoom))
        return base64.b64encode(art.png(frame, times)).decode()


@functools.lru_cache(maxsize=4)
def load_art(mascot, color):
    """The mascot's detailed picture in the pin's color, or None when it has none."""
    path = os.path.join(ART_FOLDER, os.path.basename(mascot or '') + '.json')
    try:   # a picture with many poses is kept gzipped
        with (open(path) if os.path.exists(path) else gzip.open(path + '.gz', 'rt')) as f:
            return Art(json.load(f), color)
    except (OSError, ValueError, KeyError, IndexError, EOFError):
        return None


@functools.lru_cache(maxsize=8)
def load_fine(mascot, color):
    """A mascot's finer picture; kept apart from load_art's few, which a pin's own picture
    must not be pushed out of."""
    return load_art.__wrapped__(mascot, color)


# CELL is the terminal's cell size in pixels once it answered that it draws graphics (else
# None, and the mascot is drawn as characters); ASKED is the window size it was last asked
# at; DRAWN is the graphic on screen, None when its cells were written over, 'again' when it
# is only due once more; AGAIN is when a graphic is drawn once more, twice after a clear,
# because tmux may repaint the pane (a resize, a refresh) just after it and blank those cells.
CELL, ASKED, DRAWN, AGAIN = [None], [None], [None], [0.0, 0.0]
# ZOOM is how many screen pixels one of the terminal's own takes, when the terminal says so
# and lays pictures over its text (a patched Agent Editor answers the cell size with
# ESC [ 6 ; height ; width ; zoom x 1000 ; 3 t); else None, and the picture goes as a sixel.
# Such a picture is no part of the terminal's cells: tmux repainting, a click or a zoom do
# not touch it, it keeps its place and size by itself, and the terminal drops it when it
# hears nothing of it for 5 s (KEEP is when it is next told the picture is still there).
ZOOM, KEEP = [None], [0.0]
SMALLER = 0.9       # a picture laid over the terminal is this much of its rows high (Erik, 2026-11-13: 10% smaller), standing on the last of them
PLACE = [0.0, []]   # when tmux was last asked where this pane is, and its answer
# STALE: the terminal's cells or zoom changed, so what an earlier picture left on screen is
# of another size and may reach past the new one; it is wiped before the next is drawn.
STALE = [False]
ATTACHED = [None]   # when a terminal last attached to this session, as far as the cell size was asked for
BEAT = [0.0]    # when the last frame's wait ended: the next one is due a TICK after it, whatever drawing took


def picture(pin):
    """The pin's detailed picture when the terminal can draw it, else None."""
    return load_art(pin.get('mascot'), pin.get('color')) if CELL[0] else None


def size(pin):
    """(columns, rows) the mascot takes; the text's three rows sit at the middle of it."""
    pic = picture(pin)
    if not pic:
        return pin.get('cols', 0), len(pin.get('idle') or ()) or ROWS   # 4 rows on the taller strip canvas
    rows = pic.tall or max(ROWS, math.ceil(pic.h / CELL[0][1]))
    if ZOOM[0] or pic.tall:     # the picture is made exactly that many rows high, its width following
        return math.ceil(rows * (SMALLER if ZOOM[0] else 1) * CELL[0][1] * pic.w / pic.h / CELL[0][0]), rows
    return math.ceil(pic.w / CELL[0][0]), rows


def text_top(pin):
    # Beside a 4-row mascot the name and subline (and the link when there is one) are centred on it.
    rows = size(pin)[1]
    if picture(pin) or rows <= ROWS:
        return PAD_TOP + (rows - ROWS) // 2
    return PAD_TOP + (rows - (3 if pin['link'] else 2) + 1) // 2


def cut(text, room):
    """Text cut to room columns, ending in … when it did not fit (Erik, 2026-11-25)."""
    return text if len(text) <= room else text[:max(0, room - 1)] + '…' if room > 0 else ''


def ask_cell(fd, pin):
    """Sets CELL, for a pin whose mascot has a detailed picture. tmux hands a terminal's
    answer to the window's active pane, so this pane is the active one while it asks, and
    anything typed meanwhile goes on to the chat. Asked past tmux: can you draw graphics
    (answer ESC [ ? 2 ; 0 ; ... S), then the cell size (ESC [ 6 ; height ; width t), which
    ends the wait."""
    if not SELF_PANE or not load_art(pin.get('mascot'), pin.get('color')):
        return
    r = subprocess.run(['tmux', 'display', '-p', '-t', SELF_PANE, '#{session_attached} #{window_width}x#{window_height}'],
                       capture_output=True, text=True).stdout.split()
    if len(r) < 2 or r[0] == '0':
        return  # no terminal shows this chat yet: asked again once one does
    ASKED[0] = r[1]
    subprocess.run(['tmux', 'select-pane', '-t', SELF_PANE])
    sys.stdout.write('\x1bPtmux;\x1b\x1b[?2;1;0S\x1b\x1b[16t\x1b\\')
    sys.stdout.flush()
    got, until = '', time.time() + 1.0
    while not re.search(r'\x1b\[6;\d+;\d+(;\d+)*t', got) and time.time() < until:
        if select.select([fd], [], [], max(0.0, until - time.time()))[0]:
            got += os.read(fd, 256).decode(errors='ignore')
    subprocess.run(['tmux', 'select-pane', '-t', CHAT_PANE])
    cell = re.search(r'\x1b\[6;(\d+);(\d+)(?:;(\d+))?(?:;(\d+))?t', got)
    was = (CELL[0], ZOOM[0] is None)
    ZOOM[0] = int(cell[3]) / 1000 if cell and cell[4] and int(cell[4]) >= 3 and int(cell[3]) else None
    CELL[0] = (int(cell[2]), int(cell[1])) if cell and re.search(r'\x1b\[\?2;0;', got) and int(cell[1]) and int(cell[2]) else None
    if was != (CELL[0], ZOOM[0] is None):
        STALE[0], DRAWN[0] = CELL[0] is not None and ZOOM[0] is None, None
    elif ZOOM[0] and DRAWN[0]:
        DRAWN[0] = 'again'      # zoomed: the same picture once more, as fine as the zoom now shows
    typed = re.sub(r'\x1b\[[<?]?[\d;]*[a-zA-Z]', '', got)
    if typed:
        subprocess.run(['tmux', 'send-keys', '-t', CHAT_PANE, '-l', '--', typed])


def overlay(*fields):
    """Tells the terminal about the picture it lays over this pane: OSC 7717 ; this pane ;
    column ; row ; rows high ; PNG in base64 (none: only still there, or moved; 0 rows:
    take it away) and, for pixel art, ; p: every pixel a hard square, as big as fits."""
    body = '\x1b]7717;' + ';'.join(str(f) for f in (SELF_PANE.lstrip('%'), *fields)) + '\x07'
    sys.stdout.write('\x1bPtmux;' + body.replace('\x1b', '\x1b\x1b') + '\x1b\\')
    sys.stdout.flush()


def show_picture(pin, frame):
    """Draws the picture at this pane's place in the window when it is not there yet (the
    mascot's cells are left alone by draw). It goes past tmux, which cannot place a graphic
    itself: it gets no cell size from the Windows console."""
    pic = picture(pin)
    if not pic or EXPANDED[0]:
        if DRAWN[0] and ZOOM[0] and SELF_PANE:
            overlay(0, 0, 0, '')
        DRAWN[0] = None
        return
    key = (pin.get('mascot'), pin.get('color'), id(frame))
    if DRAWN[0] == key and not (ZOOM[0] and time.time() >= KEEP[0]):
        return
    # Where the pane is, asked of tmux: while an animation plays only every 0.4 s, so a fast
    # one (30 frames a second) does not start a process per frame.
    if frame is None or time.time() - PLACE[0] > 0.4:
        PLACE[:] = [time.time(), subprocess.run(
            ['tmux', 'display', '-p', '-t', SELF_PANE, '#{pane_top} #{pane_left} #{window_zoomed_flag} #{window_active} #{status} #{status-position} #{P:#{?pane_active,#{cursor_flag},}}'],
            capture_output=True, text=True).stdout.split()]
    r = PLACE[1]
    if len(r) < 6 or r[2] == '1' or r[3] == '0':
        return  # zoomed away or in a window not on screen: it would land on other content
    above = (int(r[4]) if r[4].isdigit() else r[4] == 'on') if r[5] == 'top' else 0
    if DRAWN[0] is None:
        # Whatever was written in the picture's cells (an expanded message) goes first.
        cols, rows = size(pin)
        sys.stdout.write(''.join(f'\x1b[{y + 1};1H\x1b[{cols}X' for y in range(rows)))
        if not ZOOM[0]:
            AGAIN[:] = [time.time() + 0.4, time.time() + 1.6]
        if STALE[0]:
            # tmux knows nothing of the picture, so it cannot clear one: the terminal is told
            # itself to blank the cells an older, bigger picture may have reached, and tmux
            # then draws its window afresh over them.
            STALE[0] = False
            wipe = '\x1b7' + ''.join(f'\x1b[{int(r[0]) + above + 1 + y};{int(r[1]) + 1}H\x1b[{cols + 8}X' for y in range(rows + 3)) + '\x1b8'
            sys.stdout.write('\x1bPtmux;' + wipe.replace('\x1b', '\x1b\x1b') + '\x1b\\')
            sys.stdout.flush()
            session = subprocess.run(['tmux', 'display', '-p', '-t', SELF_PANE, '#{session_name}'], capture_output=True, text=True).stdout.strip()
            for client in subprocess.run(['tmux', 'list-clients', '-t', session, '-F', '#{client_name}'], capture_output=True, text=True).stdout.split():
                subprocess.run(['tmux', 'refresh-client', '-t', client])
    if ZOOM[0]:
        rows = size(pin)[1]
        fresh = DRAWN[0] != key and pic.sharp(frame, rows * SMALLER * CELL[0][1] * ZOOM[0] / pic.h, pin.get('mascot'), pin.get('color'))
        overlay(int(r[1]), round(int(r[0]) + above + rows * (1 - SMALLER), 2), round(rows * SMALLER, 2), fresh or '', *('p' if pic.pixel else ''))
        KEEP[0], DRAWN[0] = time.time() + 2.0, key
        return
    # Save the cursor, go to the pane's corner, draw, put the cursor back: tmux never sees it
    # move. It is hidden meanwhile: the terminal takes a moment over a graphic, and showed the
    # cursor at the corner for that moment, a box flashing on every frame. It is shown again
    # only when the window's active pane shows one.
    shown = '\x1b[?25h' if r[6:] == ['1'] else ''
    if pic.tall:
        pic.scaled(max(1, int(size(pin)[1] * CELL[0][1] // pic.h)))
    body = f'\x1b[?25l\x1b7\x1b[{int(r[0]) + above + 1};{int(r[1]) + 1}H' + pic.sixel(frame) + '\x1b8' + shown
    sys.stdout.write('\x1bPtmux;' + body.replace('\x1b', '\x1b\x1b') + '\x1b\\')
    sys.stdout.flush()
    DRAWN[0] = key


def fit_height(pin, view, expanded):
    # The pane's rows: the mascot's (three, more for a detailed picture) with no message (Erik,
    # 2026-11-05: no empty row on top), at least four for a message box (border, two lines,
    # border), every line of the message when expanded (up to EXPAND_MAX).
    EXPANDED[0] = expanded
    rows = size(pin)[1] + PAD_TOP
    box = box_geometry(pin, [len_name(pin), pin['subline'], short_link(pin['link'])])
    if not box:
        return rows
    if not expanded:
        return max(rows, ROWS + 1)
    lines = len(textwrap.wrap(pin['notes'][view].get('text', ''), box[1] - 4))
    return max(rows, min(EXPAND_MAX, lines) + 2)


def hold_height(rows=None):
    """Has tmux itself put this pane back to its rows the moment its window is resized (a
    hook; None takes it away). Left to itself tmux hands the pane a share of the new rows,
    down to a single one when the window shrinks, and until this script took them back the
    border line stood in the middle of the mascot: that is what a zoom looked like."""
    hook = ['tmux', 'set-hook', '-w', '-t', SELF_PANE, f'window-resized[{SELF_PANE.lstrip("%")}]']
    subprocess.run(hook + [f'resize-pane -t {SELF_PANE} -y {rows}'] if rows else hook[:2] + ['-uw'] + hook[3:], stderr=subprocess.DEVNULL)


def set_height(rows):
    if rows != HEIGHT[0] and SELF_PANE:
        HEIGHT[0] = rows
        hold_height(rows)
        subprocess.run(['tmux', 'resize-pane', '-t', SELF_PANE, '-y', str(rows)])
        sys.stdout.write('\x1b[2J')
        DRAWN[0] = None


def mail_marker(pin):
    # (column, text) of the ✉ shown at the right of the top row while the box is empty
    # and closed messages wait, or None.
    closed = pin.get('closed') or []
    if pin.get('notes') or not closed:
        return None
    text = f'✉ {len(closed)}'
    return os.get_terminal_size().columns - len(text), text


def chat_alive():
    r = subprocess.run(['tmux', 'display', '-p', '-t', CHAT_PANE, '#{pane_id}'],
                       capture_output=True, text=True)
    return r.returncode == 0 and r.stdout.strip() == CHAT_PANE


AGENT_CHECK = 5  # seconds between checks: the chat's claude or codex still runs, its ♛, this file
CODE = os.path.realpath(__file__)
CODE_STAMP = os.stat(CODE).st_mtime


def new_code():
    """A changed file or newer installed copy, compiled before leaving this strip."""
    target = CODE
    try:
        plugin = os.path.dirname(os.path.dirname(CODE))
        with open(os.path.join(plugin, '.claude-plugin/plugin.json')) as f:
            version = tuple(map(int, json.load(f)['version'].split('.')))
        with open(os.path.expanduser('~/.claude/plugins/installed_plugins.json')) as f:
            installed = json.load(f).get('plugins', {}).get('pinned-buddy@pinned-buddy', [])
        for entry in installed:
            candidate = os.path.join(entry['installPath'], 'strip/strip.py')
            v = tuple(map(int, entry['version'].split('.')))
            if v > version and os.path.isfile(candidate):
                target, version = candidate, v
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass
    try:
        if target == CODE and os.stat(CODE).st_mtime == CODE_STAMP:
            return None
        with open(target) as f:
            compile(f.read(), target, 'exec')
        return target
    except (OSError, SyntaxError, ValueError):
        return None


def chat_agent():
    """(pid, 'claude' or 'codex') of the agent running in the chat's pane, or None: the
    first process under the pane's shell with that name."""
    r = subprocess.run(['tmux', 'display', '-p', '-t', CHAT_PANE, '#{pane_pid}'], capture_output=True, text=True)
    kids = {}
    for pid in filter(str.isdigit, os.listdir('/proc')):
        try:
            with open(f'/proc/{pid}/stat') as f:
                name, rest = f.read().rsplit(')', 1)
            kids.setdefault(rest.split()[1], []).append((pid, name.split('(', 1)[1]))
        except (OSError, IndexError):
            pass
    todo = [r.stdout.strip()]
    while todo:
        for pid, name in kids.get(todo.pop(), []):
            if name.startswith(('claude', 'codex')):
                return pid, name[:6]
            todo.append(pid)
    return None


def agent_ended(kind):
    """The chat's agent exited (a crash, or Codex's TUI quit while its server keeps the thread
    a while, so no hook fires yet): the index runs 3 s later so the Agent Sessions view shows
    it closed; a Codex chat's strip closes as on SessionEnd (pinned-buddy-pin --detach)."""
    if kind == 'codex':
        here = os.path.dirname(os.path.realpath(__file__))
        env = dict(os.environ, CODEX_THREAD_ID=os.path.basename(PIN_FILE)[:-5],
                   PATH=os.path.expanduser('~/.bun/bin') + ':' + os.environ.get('PATH', ''))
        subprocess.Popen([os.path.join(here, '..', 'bin', 'pinned-buddy-pin'), '--detach'], env=env, stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    else:
        index_soon()


def index_soon():
    subprocess.Popen(['sh', '-c', 'sleep 3; command -v agent-files >/dev/null && agent-files index --quiet'],
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def on_hangup(*_):
    # The pane or its tmux session was killed (an agent closed the chat's session): no exit
    # check and maybe no hook runs, so the index that shows the chat closed starts here, and the
    # pin drops the mascot frames (10 KB) only an open strip reads, as the end hooks do. Not while
    # the chat's pane lives: this strip was replaced (respawned, or the pin turned off).
    index_soon()
    try:
        with open(PIN_FILE) as f:
            pin = json.load(f)
        if 'idle' in pin and not chat_alive():
            save({k: v for k, v in pin.items() if k not in ('cols', 'idle', 'anims', 'playId')})
    except (OSError, ValueError):
        pass
    sys.exit(0)


WIDTH = [None]   # the window's columns at the last settled resize


def keep_height():
    # A zoom or a window resize hands this pane a share of the new rows; take it
    # back, then redraw every client showing this window so no stale rows stay.
    if not SELF_PANE:
        return
    now = subprocess.run(['tmux', 'display', '-p', '-t', SELF_PANE, '#{pane_height} #{window_id} #{pane_width} #{window_width}'], capture_output=True, text=True).stdout.split()
    # A width change repaints even when tmux held the height: the editor's terminal re-wraps its own rows
    # when its tab narrows (a tab opened beside it), which tmux does not know of, and a graphic in those
    # cells is blanked. Left alone the strip showed its box border over two rows, the mascot scrolled
    # away and stray pixels, until something else redrew it (2026-11-29).
    widened = len(now) == 4 and now[3] != WIDTH[0]
    WIDTH[0] = now[3] if len(now) == 4 else WIDTH[0]
    if len(now) == 4 and now[2] != now[3]:
        # A layout key (next-layout, select-layout) stood this pane beside the chat: back above it.
        subprocess.run(['tmux', 'join-pane', '-b', '-v', '-d', '-l', str(HEIGHT[0]), '-s', SELF_PANE, '-t', CHAT_PANE])
    elif now[:1] == [str(HEIGHT[0])] and not widened:
        return      # tmux held it (hold_height) and the width is the same: nothing to take back or repaint
    subprocess.run(['tmux', 'resize-pane', '-t', SELF_PANE, '-y', str(HEIGHT[0])])
    window = now[1] if len(now) > 1 else ''
    clients = subprocess.run(['tmux', 'list-clients', '-F', '#{client_name} #{window_id}'],
                             capture_output=True, text=True).stdout.split('\n')
    for line in clients:
        name, _, win = line.partition(' ')
        if name and win == window:
            subprocess.run(['tmux', 'refresh-client', '-t', name])
    sys.stdout.write('\x1b[2J')
    DRAWN[0] = None


BOX_MIN = 18  # columns: a narrower message box is not drawn


def box_geometry(pin, plain):
    """(left column, width) of the message box, 1-based, or None when there is no message
    or no room: it starts three columns after the longest text line, or at the left edge
    while a message is open in full."""
    if not pin.get('notes'):
        return None
    if EXPANDED[0]:
        return 1, os.get_terminal_size().columns
    left = size(pin)[0] + 2 + max(len(t) for t in plain) + 4
    width = os.get_terminal_size().columns - left
    return (left, width) if width >= BOX_MIN else None


def copy_note(text):
    # Right-click: the message to the Windows clipboard (clip.exe takes UTF-16; a BOM would
    # be pasted as a character).
    try:
        subprocess.run(['clip.exe'], input=text.encode('utf-16-le'), timeout=5)
        return True
    except (OSError, subprocess.SubprocessError):
        return False


COPIED = [0.0]  # until when the top border says "copied"


def left(note):
    """Seconds until a reminder is due (pinned-buddy-note --in), or 0."""
    return max(0.0, note.get('due', 0) / 1000 - time.time())


def fire(pin):
    """Reminders whose time came: back into the box, newest last, their due time dropped
    (the stored status shows). The pin file keeps them, so a restarted strip fires the
    ones it missed."""
    if not any(n.get('due', 0) / 1000 <= time.time() for n in (pin.get('notes') or []) + (pin.get('closed') or [])
               if 'due' in n):
        return None
    fresh = load() or pin
    ring = [n for n in (fresh.get('notes') or []) + (fresh.get('closed') or []) if 'due' in n and n['due'] / 1000 <= time.time()]
    for n in ring:
        del n['due']
    fresh['notes'] = [n for n in fresh.get('notes') or [] if n not in ring] + ring
    fresh['closed'] = [n for n in fresh.get('closed') or [] if n not in ring]
    return save(fresh)


def next_wake(pin, view):
    """Seconds to the next reminder change: the shown countdown's next second, or a
    reminder's time in steps of at most 80% of what is left (select counts on WSL's monotonic
    clock, ~7% slow; each wake rereads the wall clock). None when nothing is due."""
    notes = pin.get('notes') or []
    times = [left(n) for n in notes + (pin.get('closed') or []) if 'due' in n]
    if not times:
        return None
    shown = left(notes[view]) if 0 <= view < len(notes) else 0
    if shown:
        return shown - math.ceil(shown) + 1.02
    soonest = min(times)
    return soonest if soonest < 1 else min(soonest * 0.8, 300) if soonest > 20 else 1.0


def bottom_border(note, width):
    """The box's bottom border, its buttons and status at the right ("[Fix log] fixed"),
    and the spans a click acts on: (first, last) columns from the box's left edge. A reminder
    shows its countdown ("in 2:59") as the status; a "waiting on you" status is clickable
    and turns to "done"."""
    wait = math.ceil(left(note))
    status = (f'in {wait // 3600}:{wait // 60 % 60:02}:{wait % 60:02}' if wait >= 3600
              else f'in {wait // 60}:{wait % 60:02}') if wait else note.get('status') or ''
    low = status.lower()
    # Red: not fixed or failed. Dark orange: waiting on the user. Green: fixed or done.
    color = ('\x1b[31m' if 'not' in low or 'fail' in low
             else '\x1b[38;2;204;102;0m' if 'waiting' in low or 'your turn' in low
             else '\x1b[32m' if 'fixed' in low or 'done' in low else '')
    labels = [f'[{b.get("label", "")}]' for b in note.get('buttons') or []]
    # Buttons that do not fit are dropped from the left; the status always stays.
    while labels and 4 + sum(len(l) + 1 for l in labels) + len(status) + 3 > width:
        labels.pop(0)
    shown = (note.get('buttons') or [])[-len(labels):] if labels else []
    tail_len = sum(len(l) + 1 for l in labels) + (len(status) + 1 if status else 0) + 3
    col = width - tail_len + 1  # first column after the dashes and their space
    out, spans = '└' + '─' * (col - 2), []
    for label, b in zip(labels, shown):
        out += f' \x1b[0m[\x1b[4m{label[1:-1]}\x1b[24m]\x1b[2m'
        spans.append((col, col + len(label) - 1, b))
        col += len(label) + 1
    if status and 'waiting' in low and not wait:
        spans.append((col, col + len(status) - 1, {'done': note.get('id')}))
    if status:
        out += f' \x1b[0m{color}{status}\x1b[0m\x1b[2m'
    out += ' ─┘'
    return '\x1b[2m' + out + '\x1b[0m', spans


def press(button, pin):
    # A clicked "waiting on you" status: the message says "done".
    if 'done' in button:
        fresh = load() or pin
        for note in fresh.get('notes') or []:
            if note.get('id') == button['done']:
                note['status'] = 'done'
        return save(fresh)
    # A button: a file opens in VS Code next to this chat's tab (the Agent Files extension
    # reads open.json), a URL or folder in Windows, or a command runs.
    if button.get('run'):
        subprocess.Popen(['sh', '-c', button['run']], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
    elif button.get('open'):
        target = button['open']
        out = os.path.expanduser('~/.config/agent-files/out')
        # A Windows path (C:\\...) is checked through its WSL path; it went to explorer.exe before (2026-11-29).
        windows = len(target) > 2 and target[1] == ':' and target[2] in '\\/'
        local = subprocess.run(['wslpath', '-u', target], capture_output=True, text=True).stdout.strip() if windows else target
        if local and os.path.isfile(local) and os.path.isfile(out):
            win = target if windows else subprocess.run(['wslpath', '-w', target], capture_output=True, text=True).stdout.strip()
            with open(out) as f:
                request = os.path.join(f.read().strip(), 'open.json')
            with open(request, 'w') as f:   # 'at' in milliseconds, like the editor's Date.now()
                json.dump({'path': win, 'tmux': pin.get('tmux', ''), 'at': int(time.time() * 1000)}, f)
            return
        if target.startswith('/'):
            target = subprocess.run(['wslpath', '-w', target], capture_output=True, text=True).stdout.strip() or target
        subprocess.Popen(['explorer.exe', target], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def box_rows(pin, width, view, height):
    # Square dim border from the padding row down, `height` text lines between: message
    # `view`, and its place among the waiting ones (2/4) in the top border.
    notes = pin['notes']
    text = notes[view].get('text', '')
    inner = width - 4
    lines = textwrap.wrap(text, inner) or ['']
    if len(lines) > height:
        lines = lines[:height - 1] + [lines[height - 1][:inner - 1] + '…']
    lines += [''] * (height - len(lines))
    side = '\x1b[2m│\x1b[0m'
    count = f' {view + 1}/{len(notes)} '
    if time.time() < COPIED[0]:
        count += 'copied '
    # The ✕ at the top right closes the box.
    return ['\x1b[2m┌─' + count + '─' * (width - 7 - len(count)) + '\x1b[0m ✕ \x1b[2m─┐\x1b[0m',
            *[side + ' ' + line.ljust(inner) + ' ' + side for line in lines],
            bottom_border(notes[view], width)[0]]



# ---------- speaking: characters spray off the mascot while this chat's agent talks ----------
# agent-voice's worker writes the clip that plays now to SPEAK_FILE ({session, t: when its sound starts, step,
# env: its loudness every `step` seconds}) and signals the strip of that chat when a clip starts, gets its
# loudness, or ends (SIGURG: its default is to ignore, so one that comes while the strip starts or re-executes
# cannot end it). Nothing is checked while nobody speaks. On each syllable (loudness jumping up) two characters
# fly off the mascot from random points of its edge, each its own way, wearing down * + : · . ; a loud syllable
# throws three from one point in a fan, × + · . (Erik picked both, 2026-11-25). A light runs along the name.
SPEAK_FILE = os.path.expanduser('~/.cache/agent-voice/speaking.json')
SPEECH = [None]     # the clip playing for this chat: t0, step, env, end, parts, prev, last tick, ticks
SPRAY, FAN = '*+:·.', '×+·.'


def read_speech():
    try:
        with open(SPEAK_FILE) as f:
            now = json.load(f)
    except (OSError, ValueError):
        now = None
    me = os.path.basename(os.path.realpath(PIN_FILE))[:-len('.json')]
    if not isinstance(now, dict) or now.get('session') != me:
        SPEECH[0] = None
        return
    env, step, t0 = now.get('env') or [], now.get('step') or 0.04, now.get('t') or time.time()
    old = SPEECH[0] or {'parts': [], 'prev': 0.0, 'last': 0.0, 'ticks': 0}
    # Until the loudness is known the clip's end is not: the worker's signal at the clip's end stops it.
    SPEECH[0] = {**old, 't0': t0, 'step': step, 'env': env, 'end': t0 + len(env) * step + 0.3 if env else time.time() + 120}


def cells_of(lines):
    """Which cells of the mascot's lines hold something (True) or are blank."""
    return [[ch != ' ' for ch in re.sub(r'\x1b\[[0-9;]*[A-Za-z]', '', line)] for line in lines]


def speech_tick(occupied, width):
    """One 80 ms step: move the characters, wear them down, start new ones on a syllable."""
    sp, now = SPEECH[0], time.time()
    if now > sp['end']:
        SPEECH[0] = None
        return
    sp['last'], sp['ticks'] = now, sp['ticks'] + 1
    rows = len(occupied)
    i = int((now - sp['t0']) / sp['step'])
    level = sp['env'][i] if 0 <= i < len(sp['env']) else (0.0 if sp['env'] else 0.3 + 0.5 * abs(math.sin(now * 7)))
    parts = []
    for p in sp['parts']:
        p['x'] += p['vx']
        p['y'] += p['vy']
        p['vx'] *= p['drag']
        p['vy'] *= p['drag']
        p['age'] += 1
        if p['age'] < p['life'] and 0 <= p['x'] < width * 2 and 0 <= p['y'] < rows * 4:
            parts.append(p)
    sp['parts'] = parts
    onset = level > 0.35 and level - sp['prev'] > 0.15
    sp['prev'] = level
    if not onset:
        return
    # Edge points: filled cells with a blank neighbour, in a grid of 2 points across and 4 down per cell.
    edge = [(c * 2 + 1, r * 4 + 2) for r in range(rows) for c in range(len(occupied[r])) if occupied[r][c] and any(
        not (0 <= r + dr < rows and 0 <= c + dc < len(occupied[r + dr]) and occupied[r + dr][c + dc])
        for dr, dc in ((0, 1), (0, -1), (1, 0), (-1, 0)))]
    if not edge:
        return
    cx, cy = sum(x for x, _ in edge) / len(edge), sum(y for _, y in edge) / len(edge)
    fan = level > 0.7
    start = random.choice(edge)
    for k in range(3 if fan else 2):
        x, y = start if fan else random.choice(edge)
        away = math.atan2(y - cy, (x - cx) * 1.4)
        ang = away + (k - 1) * 0.55 if fan else away + random.uniform(-1, 1)
        v = (1.1 if fan else 0.7) * random.uniform(0.6, 1.4)
        ux, uy = math.cos(ang), math.sin(ang) * 1.3
        sp['parts'].append({'x': x + ux * 2, 'y': y + uy * 2, 'vx': ux * v, 'vy': uy * v, 'age': 0,
                            'life': (7 if fan else 8) + random.randint(0, 2), 'drag': 0.9 if fan else 1.0,
                            'chars': FAN if fan else SPRAY})


def speech_cells(occupied, width):
    """{(row, col): (char, faded)} for the characters in flight, on blank cells only."""
    out = {}
    for p in (SPEECH[0] or {}).get('parts', []):
        r, c = int(p['y'] // 4), int(p['x'] // 2)
        # A character thrown this tick may start above the first row: row -1 would be drawn on row 1, over the mascot.
        if not (0 <= r < len(occupied) and 0 <= c < width) or (c < len(occupied[r]) and occupied[r][c]):
            continue
        u = p['age'] / p['life']
        out[(r, c)] = (p['chars'][min(len(p['chars']) - 1, int(u * len(p['chars'])))], u > 0.5)
    return out


def draw(pin, mascot_lines, view, sparks=None, sweep=None):
    cols, top = size(pin)[0], text_top(pin)
    room = max(0, os.get_terminal_size().columns - cols - 2)
    color = tuple(int(pin['color'][i:i + 2], 16) for i in (1, 3, 5))
    # Laid out like the Claude Code header: bold name and dim version, subline, dim link.
    crown = '♛ ' if MAIN[0] and room > 2 else ''
    # Until the agent names itself its tab name stands in (pinned-buddy gives every new chat a mascot and v1.0).
    name = cut(pin['name'] or pin.get('tmux') or '', room - len(crown))
    # A darker gold, bold: it reads on light and dark terminals alike (3.4:1 or more).
    tint = '\x1b[1m\x1b[38;2;%d;%d;%dm' % color
    shown_name = tint + name
    if sweep is not None and name:
        # The light along the name while the agent talks: one letter at a time in the terminal's own text
        # color (dark on a light theme, light on a dark one), moving left to right.
        at = round(sweep * 0.5) % (len(name) + 4) - 2
        shown_name = ''.join(('\x1b[39m' if i == at else tint) + ch for i, ch in enumerate(name))
    title = ('\x1b[1m\x1b[38;2;154;106;0m' + crown + '\x1b[0m' if crown else '') + shown_name + '\x1b[0m'
    version = cut(pin['version'], room - len(crown) - len(name) - 1) if not name.endswith('…') else ''
    if version:
        title += ' \x1b[2m' + version
    subline, link = cut(pin['subline'], room), cut(short_link(pin['link']), room)
    texts = [title, subline, '\x1b[2m\x1b[4m' + link]
    plain = [(crown + name + (' ' + version if version else '')), subline, link]
    box = box_geometry(pin, plain)
    height = HEIGHT[0]
    rows = box_rows(pin, box[1], view, height - 2) if box else None
    # The mascot's characters and the text share three rows; the box's top border or the ✉
    # shares row 0, and the box's bottom border (or an expanded box) goes on below. A detailed
    # picture's cells are stepped over, not written, so the graphic in them stays.
    marker = mail_marker(pin)
    out = ['\x1b[H']
    tall = not picture(pin) and len(mascot_lines) > ROWS   # the mascot has rows of its own, text or not
    for r in range(height):
        text = '  ' + texts[r - top] if top <= r < top + ROWS else ''
        # Under a picture laid over the terminal the cells are wiped each time: a resize leaves
        # shreds of older lines there (tmux pulls them back out of the pane's history).
        if tall and not EXPANDED[0]:
            left = (mascot_lines[r] if r < len(mascot_lines) else f'\x1b[{cols + 1}G') + text
        else:
            left = '' if EXPANDED[0] else ('\x1b[2K' if ZOOM[0] else '') + f'\x1b[{cols + 1}G' + text if picture(pin) else mascot_lines[r - top] + text if text else ''
        line = left + '\x1b[0m\x1b[K'
        if rows:
            line += f'\x1b[{box[0]}G' + rows[r]
        elif r == 0 and marker:
            line += f'\x1b[{marker[0]}G\x1b[2m' + marker[1] + '\x1b[0m'
        out.append(line + ('\r\n' if r < height - 1 else ''))
    out.append('\x1b[0m\x1b[J')
    # The speaking characters, over the blank cells of the mascot's rows and the gap before the text.
    first = 0 if tall else top
    for (r, c), (ch, faded) in (sparks or {}).items():
        if first + r < height:
            out.append(f'\x1b[{first + r + 1};{c + 1}H' + ('\x1b[2m' if faded else '') + '\x1b[38;2;%d;%d;%dm' % color + ch + '\x1b[0m')
    sys.stdout.write(''.join(out))
    sys.stdout.flush()


def main():
    pin = load()
    if pin is None:
        return
    # A pin without the mascot frames (the record a chat leaves when it ends, written back by a racing
    # writer at a resume) crashed the strip on 'idle' (2026-12-20). The frames usually follow within a
    # moment: wait up to 2 s for them, then draw without a mascot instead of ending.
    for _ in range(20):
        if 'idle' in pin and 'cols' in pin:
            break
        time.sleep(0.1)
        pin = load() or pin
    pin.setdefault('idle', [''] * ROWS)
    pin.setdefault('cols', 0)
    pin.setdefault('anims', {})
    fd = sys.stdin.fileno()
    saved = termios.tcgetattr(fd)
    tty.setraw(fd)
    # Hide the cursor; ask for SGR mouse clicks.
    sys.stdout.write('\x1b[?25l\x1b[?1000h\x1b[?1006h\x1b[2J')
    wake_r, wake_w = os.pipe()
    # The last resize is handled once resizes stop for 0.25 s, so a run of zoom
    # steps settles once.
    resized, reload = [time.time()], [False]

    def on_resize(*_):
        resized[0] = time.time()
        os.write(wake_w, b'x')

    def on_reload(*_):
        reload[0] = True
        os.write(wake_w, b'x')

    speak = [False]

    def on_speak(*_):
        speak[0] = True
        os.write(wake_w, b'x')

    signal.signal(signal.SIGWINCH, on_resize)
    signal.signal(signal.SIGUSR1, on_reload)
    signal.signal(signal.SIGURG, on_speak)
    signal.signal(signal.SIGHUP, on_hangup)
    signal.signal(signal.SIGTERM, on_hangup)
    # The signals are caught before the slower start-up reads, so one that comes early (a
    # new pin, the chat's window killed) is handled and does not end the strip.
    agent, checked = chat_agent(), time.time()
    read_main()
    ask_cell(fd, pin)
    frames, step, ticks, last_anim, shown, idle_at = [], 0, 0, '', None, 0.0
    moving = queued = False     # a click's move of a detailed picture plays; another click waits for its end
    view = len(pin.get('notes') or []) - 1  # the message shown: the newest
    expanded, last_click = False, 0.0
    # tmux handles a double click after this script does (its default selects the pane
    # under the mouse), so focus goes back to the chat, and the strip takes its height
    # back, once more half a second after the last click.
    settle_at = 0.0
    try:
        while True:
            start = False
            if resized[0] and time.time() - resized[0] > 0.25:
                resized[0] = 0.0
                if not chat_alive():
                    return
                keep_height()
                # A zoom changes the cell size, and with it the window's columns and rows.
                window = subprocess.run(['tmux', 'display', '-p', '-t', SELF_PANE, '#{window_width}x#{window_height}'],
                                        capture_output=True, text=True).stdout.strip()
                if ZOOM[0] and ASKED[0]:
                    # A picture laid over the terminal follows a zoom by itself. Only how fine
                    # a one to send is to be known, and that is told from the columns: the
                    # same tab holds fewer the further it is zoomed in. Asking would take
                    # the window's focus for a moment, which shows in the border line.
                    ZOOM[0] *= int(ASKED[0].split('x')[0]) / max(1, int(window.split('x')[0] or 1))
                    ASKED[0], DRAWN[0] = window, DRAWN[0] and 'again'
                elif window != ASKED[0]:
                    ask_cell(fd, pin)

            if not start:
                wait = max(0.0, BEAT[0] + (shown.tick if shown and frames else TICK) - time.time()) if frames or resized[0] else None
                wait = min(wait if wait is not None else AGENT_CHECK, max(0.0, checked + AGENT_CHECK - time.time()))
                due = next_wake(pin, view)
                if due is not None:
                    wait = due if wait is None else min(wait, due)
                if settle_at:
                    wait = max(0.0, min(wait if wait is not None else 1.0, settle_at - time.time()))
                if AGAIN[0]:
                    wait = max(0.0, min(wait, AGAIN[0] - time.time()))
                if SPEECH[0] and not picture(pin) and not EXPANDED[0]:   # the speaking characters' next step
                    tick = max(0.0, SPEECH[0]['last'] + TICK - time.time())
                    wait = tick if wait is None else min(wait, tick)
                if ZOOM[0] and DRAWN[0]:
                    wait = max(0.0, min(wait, KEEP[0] - time.time()))
                if shown and shown.idle and not frames:
                    idle_at = idle_at or time.time() + random.uniform(*IDLE)
                    wait = max(0.0, min(wait, idle_at - time.time()))
                else:
                    idle_at = 0.0
                ready, _, _ = select.select([fd, wake_r], [], [], wait)
                BEAT[0] = time.time()
                if AGAIN[0] and time.time() >= AGAIN[0]:
                    AGAIN[:], DRAWN[0] = [AGAIN[1], 0.0], DRAWN[0] and 'again'
                if settle_at and time.time() >= settle_at:
                    settle_at = 0.0
                    # Only when tmux did take the focus or the height: a resize repaints the
                    # whole window, which blanks a graphic for a moment.
                    now = subprocess.run(['tmux', 'display', '-p', '-t', SELF_PANE, '#{pane_active} #{pane_height}'],
                                         capture_output=True, text=True).stdout.split() if SELF_PANE else []
                    if now[:1] == ['1']:
                        subprocess.run(['tmux', 'select-pane', '-t', CHAT_PANE])
                    if now[1:] not in ([], [str(HEIGHT[0])]):
                        subprocess.run(['tmux', 'resize-pane', '-t', SELF_PANE, '-y', str(HEIGHT[0])])
                        AGAIN[0] = AGAIN[0] or time.time() + 0.15
                if wake_r in ready:
                    os.read(wake_r, 64)
                if fd in ready:
                    for button, x, y in parse_mouse(os.read(fd, 256).decode(errors='ignore')):
                        box = box_geometry(pin, [len_name(pin), pin['subline'], short_link(pin['link'])])
                        on_box = box and x >= box[0] and 1 <= y <= HEIGHT[0]
                        # The wheel on the box steps through the messages, oldest up.
                        if button in (64, 65):
                            if on_box:
                                view = max(0, min(len(pin['notes']) - 1, view + (-1 if button == 64 else 1)))
                            continue
                        # A right-click on the box copies the message shown.
                        if button == 2 and on_box and pin.get('notes'):
                            if copy_note(pin['notes'][view].get('text', '')):
                                COPIED[0] = time.time() + 1.5
                                settle_at = time.time() + 1.6  # redraw once "copied" is due to go
                            continue
                        if button != 0:
                            continue
                        # The ✕ in the box's top border closes the box; the
                        # rest of the box does nothing; the link row opens the link in the
                        # browser; anywhere else animates.
                        marker = mail_marker(pin)
                        if marker and y == 1 and x >= marker[0]:
                            pin = reopen(pin)
                            view = len(pin['notes']) - 1
                        elif on_box:
                            right = box[0] + box[1] - 1
                            spans = bottom_border(pin['notes'][view], box[1])[1]
                            hit = [b for first, last, b in spans if box[0] + first <= x <= box[0] + last]
                            if y == 1 and right - 4 <= x <= right - 2:
                                pin = close_box(pin)
                            elif y == HEIGHT[0] and hit:
                                pin = press(hit[0], pin) or pin
                            elif time.time() - last_click < 0.45:
                                # A double click opens the message in full, or folds it back.
                                expanded = not expanded
                                last_click = 0.0
                            else:
                                last_click = time.time()
                        elif y == text_top(pin) + 3 and x > size(pin)[0] + 2 and pin['link']:
                            subprocess.Popen(['explorer.exe', pin['link']],
                                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                        elif moving and frames:
                            queued = True   # a move plays out; the click's own follows it
                        else:
                            start = True
                        subprocess.run(['tmux', 'select-pane', '-t', CHAT_PANE])
                        settle_at = time.time() + 0.5
                if not ready and frames:
                    ticks += 1
                    if ticks >= frames[step].get('hold', 1):
                        step, ticks = step + 1, 0
                        if step >= len(frames):
                            frames, start, queued, moving = [], queued, False, False

            # A new pin is read after the wait, so it is drawn on this pass.
            if reload[0]:
                reload[0] = False
                fresh = load()
                if fresh:
                    start = start or fresh['playId'] != pin['playId']
                    # A new message is shown at once; otherwise the one in view stays.
                    if len(fresh.get('notes') or []) > len(pin.get('notes') or []):
                        view = len(fresh['notes']) - 1
                    pin = fresh
                    frames, moving = [], False
                    if ASKED[0] is None:
                        ask_cell(fd, pin)

            # Every AGENT_CHECK seconds, just before this pass draws: the chat's agent (a /proc
            # lookup) and the ♛ (a stat), so a change shows in this very pass.
            if time.time() - checked >= AGENT_CHECK:
                checked = time.time()
                if agent and not os.path.exists(f'/proc/{agent[0]}'):
                    agent_ended(agent[1])
                    agent = None
                read_main()
                # A terminal that attached since (an editor window reloaded) may draw pictures
                # another way than the one that answered before: asked again.
                attached = SELF_PANE and picture(pin) and subprocess.run(
                    ['tmux', 'display', '-p', '-t', SELF_PANE, '#{session_last_attached}'], capture_output=True, text=True).stdout.strip()
                if ASKED[0] is None or attached and attached != ATTACHED[0]:
                    ATTACHED[0] = attached or ATTACHED[0]
                    ask_cell(fd, pin)
                if DRAWN[0]:
                    DRAWN[0] = 'again'  # tmux repaints a reattached terminal without the graphic
                if target := new_code():
                    termios.tcsetattr(fd, termios.TCSADRAIN, saved)
                    os.execv(sys.executable, [sys.executable, target, *sys.argv[1:]])

            rung = fire(pin)
            if rung:
                pin, view = rung, len(rung['notes']) - 1

            # Frames are the picture's (extra pixels) or the characters' (lines), never mixed.
            pic = picture(pin)
            if pic is not shown:
                grown = pic and shown and 'enter' in pic.anims
                # One picture over another of its size needs no clearing, so nothing blinks.
                same = pic and shown and (pic.w, pic.h) == (shown.w, shown.h)
                shown, frames, step, ticks, moving = pic, pic.anims['enter'] if grown else [], 0, 0, False
                if not same:
                    sys.stdout.write('\x1b[2J')
                    DRAWN[0] = None
            if idle_at and time.time() >= idle_at and pic and pic.idle and not frames and not start:
                frames, step, ticks, idle_at = pic.anims[random.choice(pic.idle)], 0, 0, 0.0
            if start:
                anims = pin['anims']
                if pic:
                    anims = {n: f for n, f in pic.anims.items() if n != 'enter' and n not in pic.idle} or pic.anims
                names = [n for n in anims if n != last_anim] or list(anims)
                # The pin may name the animation ("anim"); else one at random, not the last one.
                last_anim = pin['anim'] if pin.get('anim') in anims else random.choice(names)
                frames, step, ticks, moving = anims[last_anim], 0, 0, bool(pic)
            lines = frames[step].get('lines') if frames else (pin.get('idle') or [''] * ROWS)
            sparks = sweep = None
            try:    # a bad speaking file must never take the header down
                if speak[0]:
                    speak[0] = False
                    read_speech()
                if SPEECH[0] and not pic and not EXPANDED[0]:
                    occupied = cells_of(lines)
                    width = size(pin)[0] + 2     # the mascot's columns and the two before the name
                    if time.time() - SPEECH[0]['last'] >= TICK * 0.9:
                        speech_tick(occupied, width)
                    if SPEECH[0]:
                        sparks, sweep = speech_cells(occupied, width), SPEECH[0]['ticks']
            except Exception:
                SPEECH[0], sparks, sweep = None, None, None
            view = max(0, min(view, len(pin.get('notes') or []) - 1))
            expanded = expanded and bool(pin.get('notes'))
            set_height(fit_height(pin, view, expanded))
            if resized[0]:
                sys.stdout.write('\x1b[3J')    # no history: tmux would pull its lines back into a pane that grows again
            draw(pin, lines, view, sparks, sweep)
            show_picture(pin, frames[step] if frames else None)
    finally:
        if SELF_PANE:
            hold_height()
        if ZOOM[0] and DRAWN[0] and SELF_PANE:
            overlay(0, 0, 0, '')
        sys.stdout.write('\x1b[?1000l\x1b[?1006l\x1b[?25h\x1b[0m')
        sys.stdout.flush()
        termios.tcsetattr(fd, termios.TCSADRAIN, saved)


main()
