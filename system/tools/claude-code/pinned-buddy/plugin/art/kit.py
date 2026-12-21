"""What every detailed mascot's generator shares: the noise, the easing curves, building an
age's picture file out of a skeleton's poses, checking the poses, writing and previewing.

A generator (cluster.py, mane.py) describes one mascot as a `spec`:

    name      the files are plugin/art/<name>-<age>.json.gz
    w, h      the picture's size in pixels
    palette   letter -> '#rrggbb', or a number: a shade of the pin's color
    color     the pin color the mascot is designed in (previews and the review use it)
    paint     paint(age, move=None, look=0) -> (rows, eyes): the skeleton drawn in one pose.
              Age runs from 0 to its last age, and anything between two ages can be drawn.
              move(part) gives a part (bend, turn, stretch, swell), 1 being rest for the
              last two. Eyes are (x, y, width, height).
    moves     [(name, frames, fn(f, part, frames) -> the part's move, look(f) or None)]:
              what a click plays
    ages      {age: (slow, reach, spring, lag, tremor)}: how that age moves. Slow: a move
              lasts that many times longer than written, with that many more frames between.
              Reach: how far it goes from rest. Spring: how much more it stretches and
              swells. Lag: frames the turn runs behind the bend. Tremor: an old one's shake.
    breathe   fn(f, part): a slow small move for when nobody clicks (24 frames)
    settle    fn(i, part): the swing it grows in with (frame i of GROW + 8)
    lid       lid(age): the letter that closes an eye
    spores    (letters they rise from, the letter they are drawn in)
    shrink    optional: the mascot is drawn this much smaller than it is painted (0.8), each
              pixel the mix of what it covers

No letter is a digit: poses are run-length coded ("12.3Ab" is twelve '.', three 'A', one 'b').
"""

import gzip
import json
import math
import multiprocessing
import os
import struct
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
GROW = 18   # written frames from the age before to this one
# A written frame lasts 80 ms. A picture plays RATE poses in that time, one every TICK
# seconds: 20 a second, which moves smoothly where 12 stuttered.
RATE, TICK = 1.6, 0.05


def noise(x, y, seed):
    n = (x * 374761393 + y * 668265263 + seed * 362437) & 0xffffffff
    n = ((n ^ (n >> 13)) * 1274126177) & 0xffffffff
    return ((n ^ (n >> 16)) & 0xffff) / 0xffff


def at(values, age):
    """A part's number at an age, between the four it is given for (ages 1 to 4)."""
    a = min(4.0, max(1.0, age)) - 1
    i = min(2, int(a))
    grown = values[i] + (values[i + 1] - values[i]) * (a - i)
    return grown * min(1.0, age) if age < 1 else grown


def step(a, b, t):
    """0 before a, 1 after b, eased between."""
    u = min(1.0, max(0.0, (t - a) / (b - a)))
    return u * u * (3 - 2 * u)


def bump(t, at_, width):
    return math.exp(-((t - at_) / width) ** 2)


def ring(t, period, life):
    """A swing that starts at t = 0 and dies away."""
    return math.exp(-t / life) * math.sin(2 * math.pi * t / period) if t > 0 else 0.0


def rle(row):
    """A row run-length coded: a count before a letter that repeats."""
    out, i = [], 0
    while i < len(row):
        j = i
        while j < len(row) and row[j] == row[i]:
            j += 1
        out.append((str(j - i) if j - i > 1 else '') + row[i])
        i = j
    return ''.join(out)


def unrle(row):
    out, count = [], ''
    for ch in row:
        if ch.isdigit():
            count += ch
        else:
            out.append(ch * int(count or 1))
            count = ''
    return ''.join(out)


JOBS = []   # the poses still to paint: forked workers read them from here


def _paint(i):
    paint, age, kwargs = JOBS[i]
    return [rle(row) for row in paint(age, **kwargs)[0]]


def build(spec, age):
    """One age's picture file: the still picture, every animation, and their poses."""
    paint = shrunk(spec) if spec.get('shrink') else spec['paint']
    rows, eyes = paint(age)
    held = lambda ticks: max(1, round(ticks * RATE))
    names, jobs, anims = {}, [], {}
    slow, reach, spring, lag, tremor = spec['ages'][age]

    def pose(name, at_age=age, **kwargs):
        if name not in names:
            names[name] = len(jobs)
            jobs.append((paint, at_age, kwargs))
        return {'pose': name}

    for name, F, fn, look in spec['moves']:
        def aged(part, f, fn=fn, F=F):
            bend, _, stretch, swell = (tuple(fn(f, part, F)) + (1.0, 1.0))[:4]
            turn = fn(f - lag / slow, part, F)[1]
            shake = tremor * math.sin(math.pi * f / F) * math.sin(f * slow * 2.3 + (part if isinstance(part, int) else -1) * 1.9)
            # Within what a body can do: it ducks to 60% at most and never doubles up.
            return (bend * reach + shake, turn * reach + shake, min(1.3, max(0.6, 1 + (stretch - 1) * reach * spring)),
                    min(1.25, max(0.9, 1 + (swell - 1) * reach * spring)))
        pace = slow * RATE
        anims[name] = [pose(f'{name}{i:03d}', move=lambda part, f=i / pace, aged=aged: aged(part, f), look=look(i / pace) if look else 0)
                       for i in range(1, round(F * pace))] + [{}]
    # Breathe: for when nobody clicks.
    anims['breathe'] = [pose('breathe%02d' % i, move=lambda part, f=i / RATE: spec['breathe'](f, part)) for i in range(1, round(24 * RATE))]
    lid = spec['lid'](age)
    if eyes:
        # Blink: the lids close down to the eyes' bottom row, the smaller eye a beat late.
        shut = [[[x + i, y + j, lid] for i in range(w) for j in range(h - 1)] for x, y, w, h in eyes]
        anims['blink'] = [{'extra': shut[0], 'hold': held(1)}, {'extra': shut[0] + shut[1], 'hold': held(2)}, {'extra': shut[1], 'hold': held(1)},
                          {'hold': held(3)}, {'extra': shut[0] + shut[1], 'hold': held(2)}, {}]
        anims['wink'] = [{'extra': shut[1], 'hold': held(5)}, {}]
        anims['look'] = [{**pose('look-1', look=-1), 'hold': held(6)}, {'hold': held(2)}, {**pose('look+1', look=1), 'hold': held(6)}, {}]
    # Enter: it grows in from the age before, swelling past its size and settling back (the
    # last age only withers, with no overshoot), swinging as it rises, then spores drift up.
    last = max(spec['ages'])
    enter = []
    for i in range(1, round(GROW * RATE)):
        t = i / (GROW * RATE)
        ease = 1 - (1 - t) ** 3 if age == last else 1 + 2.4 * (t - 1) ** 3 + 1.4 * (t - 1) ** 2
        enter.append(pose('grow%02d' % i, at_age=age - 1 + ease, move=lambda part, i=i / RATE: spec['settle'](i, part)))
    enter += [pose('settle%02d' % i, move=lambda part, i=i / RATE: spec['settle'](GROW + i, part)) for i in range(round(8 * RATE))]
    rise, mote = spec['spores']
    tops = [(x, y) for y, row in enumerate(rows) for x, ch in enumerate(row) if ch in rise and noise(x, y, 77) < 0.012][:9]
    for f in range(10):
        enter.append({'extra': [[x + round(math.sin(f * 0.9 + x) * 1.5), y - 3 - f * 2, mote] for x, y in tops if y - 3 - f * 2 > 0 and (f + x) % 4],
                      'hold': held(1)})
    anims['enter'] = enter

    # The poses are painted on every core; a forked worker finds its job in JOBS.
    JOBS[:] = jobs
    with multiprocessing.get_context('fork').Pool() as pool:
        painted = pool.map(_paint, range(len(jobs)), chunksize=8)
    poses = {name: painted[i] for name, i in names.items()}
    used = {ch for grid in [rows, *poses.values()] for row in grid for ch in row if not ch.isdigit()} | {lid, mote}
    # The ones listed under "idle" play by themselves now and then; a click plays the others.
    k = spec.get('shrink', 1)
    return {'w': round(spec['w'] * k), 'h': round(spec['h'] * k), 'color': spec['color'], 'tick': TICK,
            'palette': {k: v for k, v in spec['palette'].items() if k in used}, 'rows': rows, 'idle': [n for n in ('blink', 'breathe', 'look', 'wink') if n in anims], 'anims': anims, 'poses': poses}


def shade(spec, value):
    """A palette entry as (r, g, b): its own color, or a shade of the mascot's."""
    if isinstance(value, str):
        return tuple(int(value[i:i + 2], 16) for i in (1, 3, 5))
    base = tuple(int(spec['color'][i:i + 2], 16) for i in (1, 3, 5))
    return tuple(round(c * (1 + value) if value < 0 else c + (255 - c) * value) for c in base)


def shrunk(spec):
    """The mascot's paint, drawn spec['shrink'] times as big: each pixel is the mix of the
    painted pixels it covers, in the palette color nearest to that."""
    k, color = spec['shrink'], {ch: shade(spec, v) for ch, v in spec['palette'].items()}
    w, h, near = round(spec['w'] * k), round(spec['h'] * k), {}

    def covers(n, size):
        """For each row (or column) of the small picture: the painted ones it covers, and how much."""
        spans = []
        for i in range(n):
            a, b = i / k, (i + 1) / k
            spans.append([(j, min(b, j + 1) - max(a, j)) for j in range(int(a), min(size, math.ceil(b)))])
        return spans
    across, down = covers(w, spec['w']), covers(h, spec['h'])

    def paint(age, **pose):
        rows, eyes = spec['paint'](age, **pose)
        rows = [row.ljust(spec['w'], '.') for row in rows] + ['.' * spec['w']] * (spec['h'] - len(rows))
        small = []
        for ys in down:
            line = []
            for xs in across:
                r = g = b = solid = 0.0
                for y, wy in ys:
                    for x, wx in xs:
                        ch = rows[y][x]
                        if ch != '.':
                            c, share = color[ch], wx * wy
                            r, g, b, solid = r + c[0] * share, g + c[1] * share, b + c[2] * share, solid + share
                if solid < 0.5 / (k * k):
                    line.append('.')
                    continue
                key = (int(r / solid) >> 2, int(g / solid) >> 2, int(b / solid) >> 2)
                if key not in near:
                    near[key] = min(color, key=lambda ch: sum((color[ch][i] - key[i] * 4 - 2) ** 2 for i in range(3)))
                line.append(near[key])
            small.append(''.join(line).rstrip('.'))
        return small, [(round(x * k), round(y * k), max(2, round(bw * k)), max(2, round(bh * k))) for x, y, bw, bh in eyes]
    return paint


def audit(spec, age, art):
    """What looks wrong in an age's poses: one cut off at the picture's edge, or one that
    lost much of itself against the still picture."""
    count = lambda grid: sum(ch != '.' for row in grid for ch in row)
    whole, out = count(art['rows']), []
    for name, coded in art['poses'].items():
        if name.startswith('grow'):
            continue    # growing in is meant to be smaller
        grid = [unrle(row) for row in coded]
        if grid[0] or any(row[:1] not in ('', '.') or len(row) >= art['w'] for row in grid):
            out.append(f'age {age} {name}: cut off at the edge')
        if count(grid) < whole * 0.72:
            out.append(f'age {age} {name}: {count(grid)} of {whole} pixels')
    return out


def preview(spec, grids, path, scale=4, color=None, back=(240, 222, 203)):
    rgb = lambda v: shade({'color': color or spec['color']}, v)
    w, h, raw = max(len(row) for g in grids for row in g), max(len(g) for g in grids), b''
    for y in range(h):
        line = b''.join(bytes(rgb(spec['palette'][ch]) if ch != '.' else back) * scale for g in grids for ch in (g[y] if y < len(g) else '').ljust(w, '.'))
        raw += (b'\0' + line) * scale
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    with open(path, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w * scale * len(grids), h * scale, 8, 2, 0, 0, 0))
                + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b''))


def dump(value, key):
    # Pixel rows one per line, so the picture can be read in the file; the rest compact.
    if key == 'rows':
        return json.dumps(value, indent=2).replace('\n', '\n ')
    if key == 'poses':
        return '{\n' + ',\n'.join(f'  {json.dumps(k)}: {json.dumps(v, separators=(",", ":"))}' for k, v in value.items()) + '\n }'
    return json.dumps(value, separators=(',', ':'))


def main(spec):
    """python3 <generator>.py            writes every age's file and prints the audit
    python3 <generator>.py out.png    only a 4x preview of the ages side by side
    python3 <generator>.py out.png 3  only a preview of some of age 3's poses"""
    args = sys.argv[1:]
    if len(args) == 1:
        paint = shrunk(spec) if spec.get('shrink') else spec['paint']
        return preview(spec, [paint(age)[0] for age in sorted(spec['ages'])], args[0])
    if os.environ.get('MASCOT_STILLS'):
        # Only the still pictures, no moves: what the finest picture (<name>@3) is, which a
        # terminal zoomed in far shows while the mascot stands still.
        for age in sorted(spec['ages']):
            with gzip.open(os.path.join(HERE, f'{spec["name"]}-{age}.json.gz'), 'wt', compresslevel=9) as f:
                json.dump({'w': spec['w'], 'h': spec['h'], 'color': spec['color'], 'palette': spec['palette'], 'rows': spec['paint'](age)[0],
                           'idle': [], 'anims': {}, 'poses': {}}, f, separators=(',', ':'))
        return
    arts = {age: build(spec, age) for age in ([int(args[1])] if args else sorted(spec['ages']))}
    if args:
        art = arts[int(args[1])]
        some = [n for n in art['poses'] if n.endswith(('05', '11', '20'))][:8]
        return preview(spec, [[unrle(r) for r in art['poses'][n]] for n in some], args[0], scale=3)
    problems = [line for age, art in arts.items() for line in audit(spec, age, art)]
    print('\n'.join(problems) or 'audit: every pose whole and inside the picture')
    for age, art in arts.items():
        # Gzipped: the poses repeat each other so much that a file shrinks to a sixth.
        with gzip.open(os.path.join(HERE, f'{spec["name"]}-{age}.json.gz'), 'wt', compresslevel=9) as f:
            f.write('{\n' + ',\n'.join(f' {json.dumps(k)}: {dump(v, k)}' for k, v in art.items()) + '\n}\n')
