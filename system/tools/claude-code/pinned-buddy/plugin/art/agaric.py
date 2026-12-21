"""The fly agaric in five ages as pixel art: egg, ball, dome, umbrella, old.

    python3 plugin/art/agaric.py            writes plugin/art/agaric-1.json.gz .. agaric-5.json.gz
    python3 plugin/art/agaric.py out.png    only a 10x preview: each age, then some of its poses

No picture is bent here. agaric-pixels.json holds every age letter by letter, one letter a
pixel, and which part each pixel belongs to (c cap, s stalk, g ground); pixelate.py made
it from Erik's reference sheet once (2026-11-11), from then on those letters are the
mushroom and can be edited by hand. A pose moves whole pixels: the cap's rows slide
sideways, the stalk gains or loses a row. The terminal draws every pixel as one square
("tall" terminal rows high in all), so it is as sharp at any zoom as text is.
"""

import gzip
import json
import os
import sys

from kit import HERE, preview, rle

with open(os.path.join(HERE, 'agaric-pixels.json')) as f:
    ART = json.load(f)
W, H, PALETTE = ART['w'], ART['h'], ART['palette']
K = H / 36          # a move's numbers are written for a mushroom 36 pixels high
TICK = 1 / 30       # seconds a frame lasts: 30 a second


class Age:
    def __init__(self, a):
        self.pixels, self.eyes = a['rows'], a['eyes']
        body = [y for y, row in enumerate(a['layer']) if 'c' in row or 's' in row]
        if not any('s' in row for row in a['layer']):       # an egg: its lower third does what a stalk does
            cut = body[0] + (len(body) * 2) // 3
            a = dict(a, layer=[row.replace('c', 's') if y >= cut else row for y, row in enumerate(a['layer'])])
        self.layer = a['layer']
        self.cap = max(y for y, row in enumerate(self.layer) if 'c' in row)      # the cap's last row
        self.foot = max(y for y, row in enumerate(self.layer) if 's' in row)     # the stalk's last row
        self.top = min(body)

    def pose(self, lean=0, squash=0, eyes='open', look=0):
        """The mushroom with its cap slid `lean` pixels at the top (half that at its rim)
        and its stalk `squash` rows shorter (negative: longer). Whole pixels only."""
        grid = [['.'] * W for _ in range(H)]
        for y, row in enumerate(self.pixels):               # the ground stays
            for x, ch in enumerate(row):
                if self.layer[y][x] == 'g':
                    grid[y][x] = ch
        stalk = list(range(self.cap + 1, self.foot + 1))
        small = K * min(1.0, (self.foot - self.top + 1) / (22 * K))    # a small one moves less far
        lean, squash = round(lean * small), round(squash * small)
        squash = max(min(squash, len(stalk) - 2), -min(round(3 * K), self.top))
        half = len(stalk) // 2                              # it stretches by its middle row repeating
        kept = stalk[squash:] if squash > 0 else stalk[:half] + [stalk[half]] * -squash + stalk[half:]
        top = self.foot + 1 - len(kept)                     # where the stalk now begins
        for i, y in enumerate(kept):
            shift = round(lean * (len(kept) - i) / len(kept))    # the stalk leans from its foot, row by row
            for x, ch in enumerate(self.pixels[y]):
                if self.layer[y][x] == 's' and 0 <= x + shift < W:
                    grid[top + i][x + shift] = ch
        rise, tall = self.cap + 1 - top, max(1, self.cap - self.top)      # the cap rides on the stalk's top
        slide = lambda y: lean      # the cap moves as one piece: rows sliding by different amounts looked broken up
        for y in range(self.cap + 1):
            for x, ch in enumerate(self.pixels[y]):
                if self.layer[y][x] == 'c' and 0 <= x + slide(y) < W and 0 <= y - rise < H:
                    grid[y - rise][x + slide(y)] = ch
        boxes = []
        for cx, cy, wide, high in self.eyes:
            # An eye is as big as it is on the sheet, 2 pixels across at least: a disc with a
            # highlight at its upper left (small ones a square, the 4-pixel one with its
            # corners off). Half shut on the sheet (the old one) it is a line here too.
            n = max(2, min(round(4 * K), round(wide)))
            x0, y0 = round(cx - n / 2) + slide(round(cy)) + round(look * K), round(cy - n / 2) - rise
            shut = eyes == 'shut' or high < 0.6 * wide
            for dy in range(n):
                for dx in range(n):
                    inside = (dx + 0.5 - n / 2) ** 2 + (dy + 0.5 - n / 2) ** 2 <= (n / 2) ** 2 if n > 4 else not (n == 4 and dx in (0, 3) and dy in (0, 3))
                    if not inside or not (0 <= x0 + dx < W and 0 <= y0 + dy < H) or (shut and not n // 2 <= dy < n // 2 + max(1, n // 5)):
                        continue
                    spot = n // 4 + (look > 0) * (n // 3)
                    light = n > 2 and spot <= dx < spot + max(1, n // 4) and n // 4 <= dy < n // 4 + max(1, n // 4)
                    grid[y0 + dy][x0 + dx] = 'w' if light and not shut else 'e'
            boxes.append((x0, y0, n, n))
        return [''.join(row).rstrip('.') for row in grid]


AGES = [Age(a) for a in ART['ages']]

# A move is a list of (what the pose is, how many 80 ms it is held); timeline() plays it at
# TICK, gliding from one pose to the next pixel by pixel.
MOVES = {
    # a breeze: over to the right, back through the middle, a little to the left, rest
    'sway': [(dict(lean=1), 3), (dict(lean=2, look=1), 5), (dict(lean=3, look=1), 6), (dict(lean=2), 3), (dict(lean=1), 2), (dict(), 2),
             (dict(lean=-1), 3), (dict(lean=-2, look=-1), 5), (dict(lean=-1), 3), (dict(), 2), (dict(lean=1), 3), (dict(), 1)],
    # a hop: crouch, stretch up, land, settle
    'hop': [(dict(squash=1), 2), (dict(squash=2), 3), (dict(squash=-2), 2), (dict(squash=-3), 3), (dict(squash=-1), 2),
            (dict(), 1), (dict(squash=2), 2), (dict(squash=1), 2), (dict(squash=-1), 2), (dict(), 1)],
    # a drop lands on the cap
    'bounce': [(dict(squash=2), 2), (dict(squash=1), 1), (dict(squash=-1), 2), (dict(), 2), (dict(squash=1), 2), (dict(), 1)],
    # a quick shake of the hat
    'shimmy': [(dict(lean=d), 1) for d in (1, 2, 1, 0, -1, -2, -1, 0, 1, 2, 0, -1, -2, 0, 1, -1)] + [(dict(), 1)],
    # a slow bow to the right, held, and back
    'bow': [(dict(lean=1), 3), (dict(lean=2), 3), (dict(lean=3, look=1), 3), (dict(lean=4, squash=1, look=1), 12), (dict(lean=3), 3), (dict(lean=2), 2),
            (dict(lean=1), 2), (dict(), 2), (dict(lean=-1), 2), (dict(), 1)],
    # it looks left, then right
    'peek': [(dict(lean=-1, look=-1), 3), (dict(lean=-2, look=-1), 10), (dict(lean=-1), 2), (dict(), 3), (dict(lean=1, look=1), 3), (dict(lean=2, look=1), 10),
             (dict(lean=1), 2), (dict(), 1)],
    # it nods off, sinks, and starts awake
    'doze': [(dict(eyes='shut'), 6), (dict(eyes='shut', squash=1), 10), (dict(eyes='shut', squash=1, lean=1), 14), (dict(eyes='shut', squash=2, lean=2), 16),
             (dict(squash=-2), 2), (dict(squash=-1), 2), (dict(), 3), (dict(look=-1), 4), (dict(look=1), 4), (dict(), 1)],
}
IDLE = {    # these play by themselves now and then
    'blink': [(dict(eyes='shut'), 2), (dict(), 3), (dict(eyes='shut'), 2), (dict(), 1)],
    'look': [(dict(look=-1), 7), (dict(), 2), (dict(look=1), 7), (dict(), 1)],
    'breathe': [(dict(squash=-1), 9), (dict(), 9), (dict(squash=-1), 9), (dict(), 1)],
}


def build(n):
    """Age n's picture file: the still picture, the poses by name, and the animations."""
    age, poses, anims = AGES[n - 1], {}, {}

    def frames(steps):
        out = []
        for rows, hold in steps:
            key = next((k for k, v in poses.items() if v == rows), None) or f'p{len(poses):03d}'
            poses[key] = rows
            if out and out[-1]['pose'] == key:
                out[-1]['hold'] += hold
            else:
                out.append({'pose': key, 'hold': hold})
        return out

    def timeline(who, steps):
        """The steps played at TICK: each pose is glided into over its first 400 ms at most."""
        out, was = [], {}
        for kw, hold in steps:
            n = max(1, round(hold * 0.08 / TICK))
            glide = min(n, round(0.4 / TICK))
            for i in range(n):
                t = min(1.0, (i + 1) / glide)
                t = t * t * (3 - 2 * t)
                now = {k: was.get(k, 0) + (kw.get(k, 0) - was.get(k, 0)) * t for k in ('lean', 'squash')}
                out.append((who.pose(**now, eyes=kw.get('eyes', 'open'), look=kw.get('look', 0)), 1))
            was = kw
        return out

    for name, steps in {**MOVES, **(IDLE if age.eyes else {'breathe': IDLE['breathe']})}.items():
        anims[name] = frames(timeline(age, steps))
    if n > 1:   # growing in: the one before ducks, this one springs up out of the duck
        was = AGES[n - 2]
        anims['enter'] = frames(timeline(was, [(dict(squash=1), 2), (dict(squash=2), 3)]) + timeline(age, [(dict(squash=3), 1), (dict(squash=1), 2), (dict(squash=-2), 3),
                                                                                                       (dict(squash=-1), 2), (dict(), 2), (dict(squash=1), 2), (dict(), 2)]))
    return {'w': W, 'h': H, 'tall': 6, 'pixel': True, 'color': '#D8603F', 'tick': TICK, 'palette': PALETTE, 'rows': age.pose(),
            'idle': [k for k in IDLE if k in anims], 'anims': anims, 'poses': {k: [rle(r) for r in v] for k, v in poses.items()}}


if __name__ == '__main__':
    if sys.argv[1:]:
        shown = [g + [''] * (H - len(g)) for age in AGES for g in (age.pose(), age.pose(lean=3, look=1), age.pose(squash=-3), age.pose(squash=2, eyes='shut'))]
        preview({'w': W, 'h': H, 'palette': PALETTE, 'color': '#D8603F'}, shown, sys.argv[1], scale=10)
    else:
        for n in range(1, len(AGES) + 1):
            art = build(n)
            with gzip.open(os.path.join(HERE, f'agaric-{n}.json.gz'), 'wt', compresslevel=9) as f:
                json.dump(art, f, separators=(',', ':'))
            print(f'age {n}:', len(art['poses']), 'poses,', len(art['anims']), 'animations')
