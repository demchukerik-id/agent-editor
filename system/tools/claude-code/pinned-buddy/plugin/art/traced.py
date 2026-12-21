"""A mascot whose pixels are traced off a reference sheet (trace.py), bent on a skeleton.

<name>-parts.json holds, per age, a ground that stays still and a body that moves, as
letters. Traced(name) draws the body in a pose. Two skeletons:

    stalk     a stalked mushroom: the stalk bends from its foot like a rod held at one
              end, the cap rides on its top and tips, seven lobes of the rim each lift.
              move('body') gives (lean in pixels, tilt, stretch, swell), move(n) lobe n's lift.
    shelves   shelf mushrooms on a trunk: each shelf bends from where it meets the trunk.
              move(k) gives shelf k (0 the biggest) its (tip's lift in pixels, flutter,
              thickening, reach).

The body moves by less than a pixel at a time: a moved pixel is the mix of the four it
falls between. Taking the nearest pixel instead cuts a detailed picture into bands that
jump one by one. The eyes are part of the body and move with it the same way; drawn on
whole pixels over a body that glides, they twitched. Between two ages the one swells into
the other's size while its pixels change over, from the foot upward.

The moves are not drawn, they are what happens to the mushroom: a gust, a flick, a drop
landing on it. stalk_move and shelf_move work out how a springy thing answers (see there).
"""

import functools
import json
import math
import os

from kit import HERE, bump, noise, ring, step, unrle

RIM = 7     # rim lobes a move can lift, left to right


class Traced:
    def __init__(self, name):
        # MASCOT_SCALE=2 in the environment builds the finer picture, <name>@2, from
        # <name>@2-parts.json: twice the pixels each way, for a zoomed-in terminal.
        self.fine = int(os.environ.get('MASCOT_SCALE', 1))
        name += '@%d' % self.fine if self.fine > 1 else ''
        with open(os.path.join(HERE, name + '-parts.json')) as f:
            parts = json.load(f)
        self.name, self.w, self.h, self.base, self.palette = name, parts['w'], parts['h'], parts['base'], parts['palette']
        self.skeleton, self.front = parts.get('skeleton', 'stalk'), parts.get('front', 'ground')
        self.mid = self.w // 2 - 1
        self.unit = self.w / 138    # a move's pixels are written for a picture 138 wide
        self.color = {ch: tuple(int(v[i:i + 2], 16) for i in (1, 3, 5)) for ch, v in self.palette.items()}
        self.near = {}      # a mixed color (in steps of 4) -> the palette letter closest to it
        self.brow = self.letter(120, 76, 48)
        self.ages = [self._age(a) for a in parts['ages']]
        self.grown = functools.lru_cache(maxsize=64)(self._grown)

    def letter(self, r, g, b):
        key = (int(r) >> 2, int(g) >> 2, int(b) >> 2)
        if key not in self.near:
            self.near[key] = min(self.color, key=lambda ch: sum((self.color[ch][i] - key[i] * 4 - 2) ** 2 for i in range(3)))
        return self.near[key]

    def _age(self, a):
        layer = lambda rows: [unrle(r).ljust(self.w, '.') for r in rows]
        a = dict(a, ground=layer(a['ground']), body=layer(a['body']))
        solid = [(x, y) for y in range(self.h) for x in range(self.w) if a['ground'][y][x] != '.' or a['body'][y][x] != '.']
        a['high'] = self.base - min(y for _, y in solid) + 1                # the whole picture's height
        a['wide'] = max(abs(x - self.mid) for x, _ in solid) + 1            # and its half width
        # Which shelf a body pixel is part of: 0 for the biggest.
        a['shelf'] = [[ord(ch) - 97 if ch != '.' else None for ch in row] for row in layer(a.get('shelf') or [''] * self.h)]
        return a

    def _grown(self, age):
        """The mascot at an age, at rest: its ground and body as rows, the traced age its
        skeleton is taken from (None between two ages of shelves), the stalk's skeleton
        (foot row, height to the rim, the cap's middle and half width) and its eyes."""
        W, H, BASE, MID = self.w, self.h, self.base, self.mid
        n, f = min(len(self.ages), int(age)), age - int(age)
        bones = lambda a, kx=1.0, ky=1.0: (BASE - (BASE - a['foot']) * ky, max(3.0, (a['foot'] - a['rim']) * ky), MID + (a['axis'] - MID) * kx, a['radius'] * kx)
        if n >= 1 and (f < 0.001 or n == len(self.ages)):
            a = self.ages[n - 1]
            return a['ground'], a['body'], a, bones(a), a['eyes']
        hi = self.ages[n]
        if n == 0:      # it comes out of nothing
            was, mix, high, sizes = None, 2.0, 1.0, ((hi, max(0.02, f), max(0.02, f)),)
        else:           # the one before swells to this one's size while its pixels change
            was, mix = self.ages[n - 1], 1.3 * f - 0.15     # over, from the foot upward
            wide, high = was['wide'] + (hi['wide'] - was['wide']) * f, was['high'] + (hi['high'] - was['high']) * f
            sizes = ((was, wide / was['wide'], high / was['high']), (hi, wide / hi['wide'], high / hi['high']))
        ground, body = [['.'] * W for _ in range(H)], [['.'] * W for _ in range(H)]
        for y in range(H):
            for x in range(W):
                a, kx, ky = sizes[-1] if (BASE - y) / high + 0.14 * (noise(x // (3 * self.fine), y // (3 * self.fine), 31) - 0.5) < mix else sizes[0]
                sx, sy = round(MID + (x - MID) / kx), round(BASE - (BASE - y) / ky)
                if 0 <= sx < W and 0 <= sy < H:
                    ground[y][x], body[y][x] = a['ground'][sy][sx], a['body'][sy][sx]
        both = [bones(*s) for s in sizes]
        scaled = lambda a, kx, ky: [(MID + (cx - MID) * kx, BASE - (BASE - cy) * ky, rx * min(1.0, kx), ry * min(1.0, kx)) for cx, cy, rx, ry in a['eyes']]
        eyes = scaled(*sizes[-1])       # the new eyes open once the change has passed them
        if was and not (eyes and (BASE - eyes[0][1]) / high + 0.1 < mix):
            eyes = scaled(*sizes[0])
        return ([''.join(r) for r in ground], [''.join(r) for r in body], None,
                tuple(v + (both[-1][i] - v) * (f if was else 1) for i, v in enumerate(both[0])), eyes)

    def mixed(self, body, sx, sy, shelf=None, k=None):
        """The body's color at a place between its pixels: the four round it, mixed by how
        near each is (of shelf k only, when given)."""
        x0, y0 = math.floor(sx), math.floor(sy)
        fx, fy = sx - x0, sy - y0
        r = g = b = solid = 0.0
        for x, y, share in ((x0, y0, (1 - fx) * (1 - fy)), (x0 + 1, y0, fx * (1 - fy)), (x0, y0 + 1, (1 - fx) * fy), (x0 + 1, y0 + 1, fx * fy)):
            if share and 0 <= x < self.w and 0 <= y < self.h and body[y][x] != '.' and (shelf is None or shelf[y][x] == k):
                c = self.color[body[y][x]]
                r, g, b, solid = r + c[0] * share, g + c[1] * share, b + c[2] * share, solid + share
        return self.letter(r / solid, g / solid, b / solid) if solid >= 0.5 else '.'

    def faced(self, body, eyes, look):
        """The body with its eyes on it, and each eye as (middle x, middle y, half size).
        Round and black with a highlight at the upper left (the big ones a tiny one at the
        lower right too); an old one's are half shut under a brown lid. Three sizes, by
        how big they were traced and how close they stand, so they never run together."""
        grid, spots, k = [list(row) for row in body], [], self.fine
        apart = abs(eyes[1][0] - eyes[0][0]) / k if len(eyes) == 2 else 99
        for cx, cy, rx, ry in eyes:
            wide = 3 if apart < 5 else 5 if rx / k >= 2.4 and apart >= 6 else 4
            if k > 1:   # the finer picture: the same eye as a real disc, its highlights discs too
                size, shut = wide * k, ry < 0.72 * rx
                cx, cy, r = cx + look * k, cy + (0.1 * size if shut else 0), size / 2
                for y in range(int(cy - r) - k, int(cy + r) + 2):
                    for x in range(int(cx - r) - 1, int(cx + r) + 2):
                        if not (0 <= x < self.w and 0 <= y < self.h) or grid[y][x] == '.':
                            continue
                        dx, dy = x + 0.5 - cx, y + 0.5 - cy
                        if shut and abs(dx) <= r and -0.12 * size - k <= dy < -0.12 * size:
                            grid[y][x] = self.brow
                        elif dx * dx + dy * dy <= r * r and not (shut and dy < -0.12 * size):
                            light = not shut and (math.hypot(dx + 0.2 * size, dy + 0.2 * size) <= 0.17 * size
                                                  or wide == 5 and math.hypot(dx - 0.2 * size, dy - 0.2 * size) <= 0.09 * size)
                            grid[y][x] = 'w' if light else 'e'
                spots.append((cx, cy, math.ceil(r)))
                continue
            shut, lo = ry < 0.72 * rx, -(wide // 2)
            ex, ey = (round(cx) if wide == 4 else round(cx - 0.5)) + look, (round(cy) if wide == 4 else round(cy - 0.5)) - shut
            for dx in range(lo, lo + wide):
                for dy in range(lo, lo + wide):
                    corner = wide > 3 and dx in (lo, lo + wide - 1) and dy in (lo, lo + wide - 1)
                    if corner or not (0 <= ex + dx < self.w and 0 <= ey + dy < self.h) or grid[ey + dy][ex + dx] == '.':
                        continue
                    if not shut:
                        grid[ey + dy][ex + dx] = 'w' if (dx, dy) == (lo + (wide > 3), lo + (wide > 3)) or wide == 5 and (dx, dy) == (1, 1) else 'e'
                    elif dy in (-1, 0, 1):
                        grid[ey + dy][ex + dx] = self.brow if dy < 0 else 'e' if dy == 0 or lo < dx < lo + wide - 1 else grid[ey + dy][ex + dx]
            spots.append((ex + wide % 2 / 2, ey + wide % 2 / 2, 2))
        return grid, spots

    def stalk(self, body, bones, move):
        """The body bent on the stalk skeleton, and where a pixel at rest went."""
        foot, tall, axis, radius = bones
        lean, tilt, stretch, swell = (tuple(move('body')) + (1.0, 1.0))[:4]
        lean *= self.unit
        turn = tilt * min(1.0, 16 * self.unit / radius)     # a wide cap tips less: its rim travels as far as a small one's
        lifts = [(tuple(move(n)) + (0.0,))[0] * self.unit for n in range(RIM)]

        def lift(u):
            """How far the cap is lifted at u (-1 to 1 across it): most at the rim's ends."""
            p = (min(1.0, max(-1.0, u)) + 1) / 2 * (RIM - 1)
            i = min(RIM - 2, int(p))
            return (lifts[i] + (lifts[i + 1] - lifts[i]) * (p - i)) * 1.6 * (0.35 + 0.65 * min(1.0, abs(u) / 0.7))

        def cap(up):
            """At a height over the foot: how much of the lean it has (0 to 1), and how much
            the pixel belongs to the cap: the gill fan goes over from stalk to cap. The
            stalk bends as a rod held at its foot and pushed at its top does, most near
            the foot; the cap rides on its top without bending."""
            t = max(0.0, up / tall)
            s = min(1.0, t)
            return (3 - s) * s * s / 2, step(0.4, 0.9, t)

        def moved(sx, sy):
            t, c = cap(foot - sy)
            lx, ly = sx - axis, foot - sy - tall
            ly += lift(lx / radius) * c
            lx *= 1 + (swell - 1) * c
            ca, sa = math.cos(turn * c), math.sin(turn * c)
            return axis + lx * ca - ly * sa + lean * t, foot - (tall + lx * sa + ly * ca + (stretch - 1) * min(tall, max(0.0, foot - sy)))

        def rest(x, y):
            """The other way round: which place of the body at rest shows at (x, y)."""
            up = foot - y
            for _ in range(3):      # the pixel's own height decides how it moved: close in on it
                t, c = cap(up)
                dx, dy = x - axis - lean * t, foot - y - (stretch - 1) * min(tall, max(0.0, up)) - tall
                ca, sa = math.cos(turn * c), math.sin(turn * c)
                lx, ly = (dx * ca + dy * sa) / (1 + (swell - 1) * c), dy * ca - dx * sa
                ly -= lift(lx / radius) * c
                up = ly + tall
            return axis + lx, foot - up

        def shown(x, y):
            sx, sy = rest(x, y)
            ch = self.mixed(body, sx, sy)
            if ch != '.':       # where closing in did not settle, nothing of the body is
                mx, my = moved(sx, sy)
                if abs(mx - x) + abs(my - y) > 1.0:
                    return '.'
            return ch

        grid = [[shown(x, y) if y < foot else body[y][x] for x in range(self.w)] for y in range(self.h)]
        # A pixel that stands alone is a slip of the bending, not a part of the mushroom.
        for y in range(1, self.h - 1):
            for x in range(1, self.w - 1):
                if grid[y][x] != '.' and all(grid[y + j][x + i] == '.' for i in (-1, 0, 1) for j in (-1, 0, 1) if i or j):
                    grid[y][x] = '.'
        return grid, moved

    def shelves(self, body, a, move):
        """The body with each shelf bent from its hinge, and where a pixel at rest went."""
        grid = [['.'] * self.w for _ in range(self.h)]
        bent = []
        for k, piece in enumerate(a['pieces']):
            (hx, hy), side, reach = piece['hinge'], piece['side'], max(4.0, piece['reach'])
            lift, flutter, thick, longer = (tuple(move(k)) + (1.0, 1.0))[:4]
            small = self.unit * min(1.0, 0.3 + reach / (40 * self.unit))    # a small shelf moves less
            lift, flutter = lift * small, flutter * small
            out = lambda d, reach=reach: min(1.2, max(0.0, d / reach))      # how far out from the hinge, 0 to 1
            # A plate held at one edge: it bends most near the trunk and is straight at its
            # tip; a flutter is its second way of swinging, the middle against the tip.
            rise = lambda u, lift=lift, flutter=flutter: (lift * (3 - min(1.0, u)) * u * u / 2
                                                          + flutter * math.sin(math.pi * min(1.0, u)) * (1 - 1.6 * min(1.0, u)))
            bent.append((hx, hy, side, longer, thick, out, rise))
        # The biggest shelf last: it is in front.
        for k in reversed(range(len(bent))):
            hx, hy, side, longer, thick, out, rise = bent[k]
            x0, y0, x1, y1 = a['pieces'][k]['box']
            for y in range(max(0, y0 - 9 * self.fine), min(self.h, y1 + 10 * self.fine)):
                for x in range(max(0, x0 - 9 * self.fine), min(self.w, x1 + 10 * self.fine)):
                    d = (x - hx) * side
                    d = d / longer if d > 0 else d
                    u = out(d)
                    ch = self.mixed(body, hx + d * side, hy + (y + rise(u) - hy) / (1 + (thick - 1) * min(1.0, 2 * u)), a['shelf'], k)
                    if ch != '.':
                        grid[y][x] = ch

        def moved(sx, sy):
            k = a['shelf'][min(self.h - 1, max(0, round(sy)))][min(self.w - 1, max(0, round(sx)))]
            if k is None or k >= len(bent):
                return sx, sy
            hx, hy, side, longer, thick, out, rise = bent[k]
            d = (sx - hx) * side
            u = out(d)
            return hx + (d * longer if d > 0 else d) * side, hy + (sy - hy) * (1 + (thick - 1) * min(1.0, 2 * u)) - rise(u)

        return grid, moved

    def paint(self, age, move=None, look=0):
        """The mascot at an age (0 to its last) in one pose, as rows of letters, and its
        eyes as (x, y, width, height)."""
        ground, body, a, bones, eyes = self.grown(round(age, 4))
        grid, spots = self.faced(body, eyes, look)
        if move and self.skeleton == 'stalk':
            grid, moved = self.stalk(grid, bones, move)
            spots = [(*moved(x, y), half) for x, y, half in spots]
        elif move and a:
            grid, moved = self.shelves(grid, a, move)
            spots = [(*moved(x, y), half) for x, y, half in spots]
        if self.front == 'body':    # shelves hang before their trunk
            grid = [[ch if ch != '.' else under for ch, under in zip(row, ground[y])] for y, row in enumerate(grid)]
        else:                       # moss stands before a stalk's foot
            grid = [[over if over != '.' else ch for ch, over in zip(row, ground[y])] for y, row in enumerate(grid)]
        return [''.join(row).rstrip('.') for row in grid], [(round(x - 0.5) - half, round(y - 0.5) - half, 2 * half + 1, 2 * half + 1) for x, y, half in spots]

    def lid(self, age):
        """The letter that closes an eye: the body's own color just over it."""
        a = self.ages[age - 1]
        return a['body'][round(a['eyes'][0][1] - a['eyes'][0][3]) - 2][round(a['eyes'][0][0])] if a['eyes'] else self.brow

    def spec(self, color, moves, ages, breathe, settle):
        """What kit.main builds the mascot's files from. Its spores rise from the lightest
        of the colors its grown body's top is made of."""
        a = self.ages[min(3, len(self.ages) - 1)]
        top = [ch for row in a['body'] for ch in row if ch != '.'][:400]
        common = sorted(set(top), key=top.count)[-4:]
        return {'name': self.name, 'w': self.w, 'h': self.h, 'palette': self.palette, 'color': color, 'paint': self.paint, 'moves': moves,
                'ages': ages, 'breathe': breathe, 'settle': settle, 'lid': self.lid,
                'spores': (''.join(common), max(common, key=lambda ch: sum(self.color[ch])))}


# --- how a springy thing answers -----------------------------------------------------------
# A move says what happens to the mushroom, not where it goes: time runs in written frames
# (80 ms), and a force is written as how far it would hold the part from rest if it lasted.
# Each part is a weight on a spring with some friction: it starts late, overshoots, swings
# on at its own pace and dies down. That is what makes a push look like a push.

DT = 0.1    # a step of working it out, in written frames


def rnd(n, k, seed):
    return noise(n, k, 500 + seed)


def across(n):
    return n / (RIM - 1)


def pulse(t, start, end, rise=5.0, fall=5.0):
    """A force that comes on at `start` over `rise` frames and lets go at `end` over `fall`."""
    return step(start, start + rise, t) * (1 - step(end, end + fall, t))


class Spring:
    """A weight on a spring: `period` frames a swing, `damp` its friction (1 would not swing)."""
    def __init__(self, period, damp):
        self.w, self.damp, self.at, self.speed, self.pull = 2 * math.pi / period, damp, 0.0, 0.0, 0.0

    def step(self, target):
        """One step toward where the force holds it; remembers how hard it was pulled."""
        self.pull = self.w * self.w * (target - self.at) - 2 * self.damp * self.w * self.speed
        self.speed += self.pull * DT
        self.at += self.speed * DT
        return self.at


def played(run):
    """run(F) -> {part: its values at every step}, as the fn(f, part, F) a move is: worked
    out once for a length, read between two steps, and eased to rest over the last frames
    so the move ends where the still picture stands."""
    known = {}

    def fn(f, part, F):
        if F not in known:
            known[F] = run(F)
        track = known[F][part]
        p = min(len(track) - 1.001, max(0.0, f / DT))
        i = int(p)
        fade = 1 - step(F - 5, F, f)
        return tuple(rest + (a + (b - a) * (p - i) - rest) * fade for a, b, rest in zip(track[i], track[i + 1], (0, 0, 1, 1)))
    return fn


def stalk_move(drive, period=15.0, damp=0.17):
    """A stalked mushroom's move. drive(t) -> the forces on it at a time, a dict of any of:
        push     sideways on the cap (pixels of lean it would hold)
        press    down on the cap (how much shorter it would hold the stalk, 0.1 a tenth)
        spread   the cap wider (0.1 a tenth), slowly, as damp does
        lobes    fn(n) -> up on rim lobe n (pixels)
    The stalk swings as a whole; the cap is a weight on its top, so it tips after the
    stalk and is thrown the other way when the stalk starts or stops; the rim's lobes are
    light flaps on the cap, flung by its jolts, each at its own pace. Squashed, it widens."""
    def run(F):
        lean, tip, squash, wide = Spring(period, damp), Spring(period / 1.5, 0.3), Spring(period / 1.7, 0.2), Spring(period * 1.6, 0.8)
        lobes = [Spring(period / (2.0 + 0.9 * rnd(n, 1, 21)), 0.22) for n in range(RIM)]
        tracks = {part: [] for part in ['body', *range(RIM)]}
        for i in range(round((F + 2) / DT)):
            force = drive(i * DT)
            x = lean.step(force.get('push', 0.0))
            s = squash.step(-force.get('press', 0.0))
            jolt, kick = lean.pull / (lean.w * lean.w), squash.pull / (squash.w * squash.w)
            tilt = tip.step(0.015 * x - 0.006 * jolt)
            stretch = 1 + s - 0.5 * (x / 45) ** 2       # leaning, its top comes down a little
            tracks['body'].append((x, tilt, stretch, 1 + wide.step(force.get('spread', 0.0)) - 0.5 * s))
            up = force.get('lobes', lambda n: 0.0)
            for n, lobe in enumerate(lobes):
                side = across(n) * 2 - 1
                tracks[n].append((lobe.step(up(n) - 7 * kick * (0.4 + abs(side)) - 0.3 * jolt * side), 0, 1, 1))
        return tracks
    return played(run)


def shelf_move(drive, period=9.0, damp=0.2):
    """A shelf mushroom's move. drive(t, k) -> the forces on shelf k (0 the biggest), a dict
    of any of: lift (pixels its tip would be held up), flutter (its thin edge shaking),
    thick and reach (0.1 a tenth more, slowly, as damp does). A shelf is a stiff plate: it
    swings fast and little, a small one faster, and its edge shivers when it is jolted."""
    def run(F):
        tracks = {}
        for k in range(8):
            tip, edge = Spring(period / (1 + 0.3 * k), damp), Spring(period / (2.6 + 0.4 * k), 0.25)
            thick, reach = Spring(period * 2.5, 0.8), Spring(period * 2.5, 0.8)
            tracks[k] = []
            for i in range(round((F + 2) / DT)):
                force = drive(i * DT, k)
                y = tip.step(force.get('lift', 0.0))
                tracks[k].append((y, edge.step(force.get('flutter', 0.0) - 0.25 * tip.pull / (tip.w * tip.w)),
                                  1 + thick.step(force.get('thick', 0.0)), 1 + reach.step(force.get('reach', 0.0))))
        return tracks
    return played(run)


# --- what happens to a stalked mushroom ----------------------------------------------------

# A breeze: it comes up, holds unsteadily, drops, and a weaker one follows.
sway = stalk_move(lambda t: {'push': 4.2 * pulse(t, 2, 18, 7, 5) * (1 + 0.12 * math.sin(t * 1.3)) + 2.2 * pulse(t, 30, 38, 5, 5)})
# A drop lands on the cap: it is squashed, springs up and settles, the rim flapping.
bounce = stalk_move(lambda t: {'press': 0.2 * bump(t, 4, 1.5)})
# A flick from the side: it rings like a struck rod.
shimmy = stalk_move(lambda t: {'push': 6.5 * bump(t, 3, 1.1)}, period=11.0, damp=0.13)
# Something leans on it and holds it down to the right, then lets go.
bow = stalk_move(lambda t: {'push': 6.5 * pulse(t, 2, 26, 10, 2.5), 'press': 0.05 * pulse(t, 2, 26, 10, 2.5)})
# It nods off: sinks slowly under its own weight, then starts awake.
doze = stalk_move(lambda t: {'push': 4.5 * pulse(t, 2, 42, 30, 1.5), 'press': 0.09 * pulse(t, 2, 42, 30, 1.5),
                             'lobes': lambda n: -1.2 * pulse(t, 2, 42, 30, 1.5) * (0.5 + rnd(n, 1, 8))})


def breathe(f, part):
    e = math.sin(math.pi * f / 24)
    if part == 'body':
        return 0, 0, 1 + 0.02 * e, 1 + 0.015 * e
    return 0.4 * e * math.sin(2 * math.pi * f / 24 + part * 1.1), 0, 1


def settle(i, part):
    if part == 'body':
        return 3.5 * ring(i - 1, 13, 9), 0.07 * ring(i - 3, 13, 9), 1, 1
    return 1.2 * ring(i - 2 - 3 * rnd(part, 1, 9), 10 + 4 * rnd(part, 2, 9), 9), 0, 1


#        slow  reach spring lag  tremor   (see kit.py)
AGES = {
    1: (0.8, 1.1, 1.3, 0.0, 0.0),      # a button: small and stiff, it swings fast
    2: (1.0, 1.05, 1.15, 0.0, 0.0),    # young: lively
    3: (1.25, 1.0, 1.0, 0.5, 0.0),     # adult: easy
    4: (1.5, 0.95, 0.9, 1.0, 0.0),     # full grown: a big cap on a tall stalk swings slowly
    5: (1.9, 0.65, 0.6, 1.5, 0.03),    # old: slower, limp, a little shaky
}


# --- what happens to shelf mushrooms -------------------------------------------------------

SHELF_MOVES = [
    # A breeze from below lifts them, unsteadily, and lets them down.
    ('bob', 46, shelf_move(lambda t, k: {'lift': 2.4 * pulse(t, 2, 16, 6, 4) * (1 + 0.2 * math.sin(t * 1.3 + k)) + 1.2 * pulse(t, 26, 33, 4, 4)}), None),
    # A tap on each in turn: it rings.
    ('flap', 34, shelf_move(lambda t, k: {'lift': -3.4 * bump(t, 4 + 1.5 * k, 1.0)}), None),
    # A draught: their thin edges shiver.
    ('ripple', 44, shelf_move(lambda t, k: {'lift': 0.7 * pulse(t, 2, 26), 'flutter': 0.9 * pulse(t, 2, 26) * math.sin(2.1 * t + 2 * k)}), None),
    # A drop falls from shelf to shelf: each dips as it lands and springs back.
    ('cascade', 46, shelf_move(lambda t, k: {'lift': -3.6 * bump(t, 6 + 9 * k, 1.1)}), lambda f: 1 if 8 < f < 30 else 0),
    # After rain they swell thick and reach out, and dry back.
    ('puff', 50, shelf_move(lambda t, k: {'thick': 0.12 * pulse(t, 2 + 2 * k, 26, 12, 10), 'reach': 0.06 * pulse(t, 2 + 2 * k, 26, 12, 10)}), None),
    # A gust from below holds them up, and drops.
    ('shrug', 40, shelf_move(lambda t, k: {'lift': 3.2 * (1 - 0.2 * k) * pulse(t, 1, 16, 5, 1.5)}), None),
    # Something lands on the big one and sits, then leaves.
    ('nod', 50, shelf_move(lambda t, k: {'lift': (-3.6 if k == 0 else -1.0) * pulse(t, 2, 28, 3, 2)}), lambda f: 1 if 12 < f < 34 else 0),
    # They sag slowly as it nods off, then start awake.
    ('doze', 60, shelf_move(lambda t, k: {'lift': -3.0 * (0.6 + 0.5 * rnd(k, 1, 8)) * pulse(t, 2, 42, 30, 1.5), 'thick': -0.04 * pulse(t, 2, 42, 30, 1.5)}), None),
]


def shelf_breathe(f, k):
    e = math.sin(math.pi * f / 24)
    return 0.7 * e * math.sin(2 * math.pi * f / 24 + k * 1.3), 0, 1 + 0.015 * e, 1


def shelf_settle(i, k):
    return 2.6 * ring(i - 1 - 2 * k, 12, 9), 0, 1, 1
