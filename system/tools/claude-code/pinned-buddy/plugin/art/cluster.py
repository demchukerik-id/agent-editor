"""Grows the blue cluster mushroom in five ages, sprout to old, as coded pixels.

    python3 plugin/art/cluster.py            writes plugin/art/cluster-1.json.gz .. cluster-5.json.gz
    python3 plugin/art/cluster.py out.png    only a 4x preview of the five side by side

What it shares with the other detailed mascots (building the files, the checks) is kit.py.

The cluster is drawn from a skeleton: every mushroom is a stem (a chain from the clump to
its cap, with its own curve and taper) and a cap fixed to the stem's tip (its own tilt,
lopsidedness, flatness and bumps). Age is a number from 0 to 5, so anything between two
ages can be drawn; a move bends each chain, turns each cap, stretches each stem and
swells each cap by its own amount. The still picture is one pose; every frame of a move
(MOVES), of "breathe", "look" and "enter" (growing in from the age before) is another
pose of the same skeleton, each mushroom on its own rhythm. Each age moves its own way
(AGES): a sprout quick and bouncy, an old cluster slow, weak and a little shaky.

One letter per pixel, '.' is see-through. Cap letters A-E are shades of the pin's color
(F-H the faded ones of old age); stems, eyes and age marks have fixed colors. Poses are
run-length coded ("12.3Ab" is twelve '.', three 'A', one 'b'), so no letter is a digit.
"""

import math

from kit import at, bump, main, noise, ring, step

# Room around the full-grown cluster for its widest and tallest poses, checked by kit.audit().
W, H, BASE = 138, 126, 120
PALETTE = {
    'A': 0.62, 'B': 0.36, 'C': 0.12, 'D': -0.14, 'E': -0.36,          # cap, light to dark
    'F': 0.78, 'G': 0.6, 'H': 0.4,                                    # old cap: paler
    'a': '#fff8e6', 'b': '#f1e3c2', 'c': '#d9c69c', 'd': '#b9a67c',    # stem, light to shadow
    'x': '#f6e9c3', 'y': '#e4cf9b', 'z': '#c9b077', 'w': '#a89060',    # old stem: yellowed
    'g': '#7d858d', 'n': '#9b8552', 'e': '#000000',                    # age spots, eyes
}
# One row per mushroom. Where its cap sits from the middle, its stem's height and its cap's
# radius at ages 1, 2, 3 and 4 (0: not grown yet), then what makes it its own: cap tilt,
# lopsidedness, flatness, how much its stem curls, and whether its cap has a bump on top.
MUSHROOMS = [
    ((0, 0, 0, 1), (8, 38, 72, 86), (9, 16, 19, 26), -0.09, 0.06, 0.70, 2.5, True),
    ((-12, -20, -25, -34), (0, 13, 45, 61), (0, 10, 15, 21), 0.13, -0.10, 0.62, -4.0, False),
    ((12, 21, 26, 35), (0, 16, 49, 65), (0, 10, 14, 20), 0.27, 0.12, 0.66, 3.5, True),
    ((-28, -28, -31, -26), (0, 0, 16, 33), (0, 0, 11, 15), -0.24, 0.08, 0.72, -2.0, True),
    ((30, 30, 33, 27), (0, 0, 19, 37), (0, 0, 10, 14), -0.15, -0.06, 0.60, 2.5, False),
    ((3, 3, 2, 3), (0, 0, 21, 17), (0, 0, 12, 13), 0.11, 0.04, 0.75, 1.0, False),
    ((-44, -44, -44, -45), (0, 0, 0, 14), (0, 0, 0, 11), 0.21, -0.08, 0.64, -1.5, False),
    ((44, 44, 44, 46), (0, 0, 0, 17), (0, 0, 0, 12), -0.26, 0.1, 0.70, 1.5, True),
]


def paint(age, move=None, look=0):
    """The cluster at an age (0-5) in one pose, as rows of letters, and its eyes as
    (x, y, width, height). `move` gives each mushroom (by its row in MUSHROOMS) how far
    its stem bends and how far its cap turns, and optionally how much its stem stretches
    and its cap swells; `look` shifts the eyes sideways. Above age 4
    it does not grow: `old` runs from 0 to 1 as it withers."""
    old = min(1.0, max(0.0, age - 4))
    grid = [['.'] * W for _ in range(H)]
    mid = W // 2

    def put(x, y, ch):
        if 0 <= x < W and 0 <= y < H:
            grid[y][x] = ch

    def aged(fresh, withered, x, y, seed):
        # Withering spreads in patches: a pixel turns once `old` passes its own threshold.
        return withered if noise(x // 2, y // 2, seed) < old * 1.05 else fresh

    bones = []
    for n, (dxs, heights, radii, tilt, lop, flat, curl, bump) in enumerate(MUSHROOMS):
        bend, turn, stretch, swell = (tuple(move(n)) + (1.0, 1.0))[:4] if move else (0.0, 0.0, 1.0, 1.0)
        r, height = at(radii, age), at(heights, age)
        if r < 2.5 or height < 2:
            continue    # not grown yet at this age
        # A move never makes a mushroom vanish: it keeps a stub of stem and a cap.
        r, height = max(2.5, r * swell), max(3.0, height * stretch)
        side = (dxs[3] > 0) - (dxs[3] < 0)
        dx = at(dxs, age) + side * 3 * old
        height -= (2 + abs(dx) * 0.12) * old            # an old stem sags
        # The chain: from the clump out and up to under the cap, curling its own way, and
        # bending further the higher it goes.
        def spine(s, dx=dx, height=height, curl=curl, bend=bend):
            lean = bend * (3 + height * 0.13) * s * s
            foot = 0.42 + 0.4 * (1 - min(1.0, height / 45))     # a short stem stands nearly upright
            return (mid + dx * foot + dx * (1 - foot) * s ** 1.5 + curl * math.sin(math.pi * s) * min(1, height / 40) + lean,
                    BASE - height * s)
        (x1, y1), (x0, y0) = spine(1.0), spine(0.92)
        angle = tilt + side * 0.2 * old + max(-0.12, min(0.12, math.atan2(x1 - x0, y0 - y1) * 0.2)) + turn
        bones.append((height, n, spine, r, x1, y1, angle, lop, flat, bump))

    eyes = []
    for height, n, spine, r, cx, cy, angle, lop, flat, bump in sorted(bones, reverse=True):
        # The stem: wide at the foot, narrower under the cap, lit from the left, with
        # darker fibers running along it and the cap's shadow at the top.
        width0 = max(4.0, r * 0.52)
        steps = int(height * 2.5) + 2
        for i in range(steps + 1):
            s = i / steps
            x, y = spine(s)
            width = width0 * (1 - 0.32 * s) + width0 * 0.55 * (1 - s) ** 5
            for k in range(int(width + 0.5)):
                f = (k + 0.5) / width
                tone = 0 if f < 0.24 else 1 if f < 0.68 else 2
                if noise(int(f * 7), int(s * height / 7), 70 + n) < 0.2 and tone < 2:
                    tone += 1
                if s > 1 - 5.0 / max(8, height):
                    tone = min(3, tone + 1)
                px, py = round(x - width / 2 + k), round(y)
                put(px, py, aged('abcd'[tone], 'xyzw'[tone], px, py, 90 + n))

        # The cap, in its own tilted frame: u runs across it, v up from its lower edge.
        ry, ca, sa = r * flat, math.cos(angle), math.sin(angle)
        fresh, withered = 'ABCDE', 'FGGHH'
        reach = int(r * 1.35) + 3
        for y in range(round(cy) - reach, round(cy) + reach + 1):
            for x in range(round(cx) - reach, round(cx) + reach + 1):
                lx, ly = (x - cx) * ca + (cy - y) * sa, (cy - y) * ca - (x - cx) * sa
                u = lx / (r * (1 + lop if lx < 0 else 1 - lop))
                v = ly / ry
                iu, iv = int(lx + 64), int(ly + 64)        # the texture is fixed to the cap
                dome = 1 + (0.16 * math.exp(-(u / 0.34) ** 2) if bump else 0) + 0.05 * math.sin(u * 5 + n * 1.7)
                if v >= 0:
                    inside = u * u + (v / dome) ** 2 <= 1
                else:   # the lip: a wavy edge hanging under the dome
                    inside = abs(u) < 0.96 and ly > -(1.3 + 1.5 * noise(iu // 3, 0, 30 + n))
                if not inside:
                    continue
                edge = u * u + (v / dome) ** 2
                if old and noise(iu // 3, iv // 3, 40 + n) > 1.0 - 0.15 * old and (edge > 0.4 or v < 0.3):
                    continue    # holes eaten into an old cap
                light = 0.42 + 0.45 * v / dome - 0.32 * u + (noise(iu // 4, iv // 3, 11 + n) - 0.5) * 0.26
                if edge > 0.8 and v > 0.45 and u < 0.1:
                    light += 0.14       # the rim catches the light
                if 0 <= v < 1.2 / ry:
                    light -= 0.2        # and turns under, into shadow
                shade = min(4, max(0, int((1 - light) * 5)))
                if v < 0:
                    shade = 4 if ly < -1.4 else 3     # gills in shadow
                put(x, y, aged(fresh[shade], withered[shade], iu, iv, 20 + n))
        for k in range(2 + n % 3):   # each cap's own pale flecks, on the lit side
            lx, ly = (noise(n, k, 50) - 0.75) * r * 1.1, ry * (0.45 + noise(n, k, 51) * 0.4)
            fx, fy = round(cx + lx * ca - ly * sa), round(cy - ly * ca - lx * sa)
            for i in range(2 if r > 11 else 1):
                if grid[fy][fx + i] in fresh + withered:
                    put(fx + i, fy, 'F' if grid[fy][fx + i] in withered else 'A')
        if old > 0.5:
            for k in range(1 + int(r) // 6):
                lx, ly = (noise(n, k, 60) - 0.5) * r * 1.3, ry * (0.2 + noise(n, k, 61) * 0.5)
                sx, sy = round(cx + lx * ca - ly * sa), round(cy - ly * ca - lx * sa)
                for i in range(2):
                    for j in range(2):
                        if 0 <= sy + j < H and 0 <= sx + i < W and grid[sy + j][sx + i] in fresh + withered:
                            put(sx + i, sy + j, 'g' if k % 2 == 0 else 'n')
        if n == 0 and age >= 1.6:
            # The eyes are not a pair: the left one is a pixel wider, the right one sits a
            # pixel lower, and on a big cap each has a glint.
            big = r >= 18
            for lx, drop, (wide, tall) in ((-4.5 if big else -3.5, 0, (4, 4) if big else (3, 3)), (4.5 if big else 3.5, 1, (3, 4) if big else (2, 3))):
                ly = ry * 0.5
                ex = round(cx + lx * ca - ly * sa - wide / 2) + look
                ey = round(cy - ly * ca - lx * sa - tall / 2) + drop
                eyes.append((ex, ey, wide, tall))
                for i in range(wide):
                    for j in range(tall):
                        put(ex + i, ey + j, 'e')
                if big:
                    put(ex + (0 if look <= 0 else wide - 1), ey, 'a')

    # The clump the stems grow from, over their feet: a low mound with a rough top.
    reach = max((abs(at(m[0], age)) for m in MUSHROOMS if at(m[2], age) >= 2.5), default=0) * 0.5 + 5 + min(age, 1) * 3
    for x in range(round(mid - reach), round(mid + reach) + 1):
        e = abs(x - mid) / reach
        top = BASE - round((1 - e * e) * 3 + noise(x // 2, 0, 5) * 1.6) + 1
        for y in range(top, BASE + 4):
            if y >= BASE + 2 and (e > 0.85 or noise(x, y, 7) < 0.3):
                continue
            tone = 2 if y >= BASE + 2 else 0 if y == top and noise(x // 2, 1, 5) < 0.5 else 1
            if noise(x // 3, y // 2, 9) < 0.18:
                tone = min(3, tone + 1)
            put(x, y, aged('abcd'[tone], 'xyzw'[tone], x, y, 95))
    if old > 0.8:   # one small cap fallen beside the clump
        cx, cy, r = mid + 31, BASE + 2, 7
        for y in range(cy - 4, cy + 1):
            for x in range(cx - r, cx + r + 1):
                if ((x - cx) / r) ** 2 + ((cy - y) / 4) ** 2 <= 1:
                    put(x, y, 'G' if y < cy - 1 and x < cx else 'H')
        put(cx - 1, cy - 2, 'g'), put(cx, cy - 2, 'g')
    return [''.join(row).rstrip('.') for row in grid], eyes


def swing(f, push, life, n):
    """Mushroom n's (bend, cap turn) at frame f of a swing: a push that dies away over
    `life` frames, each mushroom on its own period and a little behind the others, its cap
    turning late against the stem (follow-through)."""
    period = 13 * (0.8 + 0.45 * noise(n, 1, 201))
    late = 0.5 + 2.5 * noise(n, 2, 202)
    wave = lambda t: min(1.0, max(0.0, t) / 2.5) * math.exp(-max(0.0, t) / life) * math.sin(2 * math.pi * max(0.0, t) / period)
    return push * wave(f - late), -0.5 * push * wave(f - late - 2.2) * (0.6 + 0.8 * noise(n, 3, 203))


# --- the moves -----------------------------------------------------------------------------
# Each move gives mushroom n, at frame f, how far its stem bends, how far its cap turns, and
# how much its stem stretches and its cap swells (1 is rest). No two stems share a rhythm:
# rnd(n, k, move) is that stem's own number for the move's k-th choice.

def rnd(n, k, seed):
    return noise(n, k, 300 + seed)


def across(n):
    """Where a mushroom stands, 0 at the far left to 1 at the far right."""
    return (MUSHROOMS[n][0][3] + 50) / 100


def side(n):
    return (MUSHROOMS[n][0][3] > 0) - (MUSHROOMS[n][0][3] < 0)


def hop(f, n, F):
    t = f - 5 * rnd(n, 1, 4)
    s = 1 - 0.2 * bump(t, 3, 2) + 0.11 * bump(t, 7, 1.8) - 0.035 * bump(t, 11, 2)
    return side(n) * (1 - s) * 3 + 0.25 * ring(t - 8, 7 + 3 * rnd(n, 2, 4), 5), 0.3 * ring(t - 9, 6 + 3 * rnd(n, 3, 4), 5), s, 1 + (1 - s) * 0.7


def wave(f, n, F):
    u = (f - 7 - across(n) * 22) / 3.5
    return 0.5 * u * math.exp(-u * u), -0.25 * u * math.exp(-u * u), 1 + 0.17 * math.exp(-u * u), 1


def bob(f, n, F):
    d = math.sin(math.pi * f / F) * (0.5 + 0.5 * math.sin(2 * math.pi * f / (7 + 5 * rnd(n, 1, 9)) + 6 * rnd(n, 2, 9)))
    return 0.08 * d * side(n), 0.06 * d * (1 if rnd(n, 3, 9) > 0.5 else -1), 1 - 0.1 * d, 1 + 0.06 * d


def hide(f, n, F):
    back = 8 + 10 * rnd(n, 1, 11)      # a short wait down there (Erik: the first was too long)
    down = step(1, 5, f) * (1 - step(back, back + 4, f))
    return 0.3 * ring(f - back - 4, 6, 5) * side(n), 0.2 * ring(f - back - 4, 5, 5), 1 - 0.4 * down + 0.07 * bump(f, back + 5, 2), 1 + 0.13 * down


def drunk(f, n, F):
    e = math.sin(math.pi * f / F)
    return (1.0 * e * (math.sin(2 * math.pi * f / (23 + 10 * rnd(n, 1, 12)) + 6 * rnd(n, 2, 12)) + 0.5 * math.sin(2 * math.pi * f / (9 + 6 * rnd(n, 3, 12)) + 6 * rnd(n, 4, 12))),
            0.28 * e * math.sin(2 * math.pi * f / (15 + 9 * rnd(n, 5, 12)) + 6 * rnd(n, 6, 12)))


def dance(f, n, F):
    e, way = math.sin(math.pi * f / F), 1 if n % 2 else -1
    return (0.95 * e * way * math.sin(2 * math.pi * f / 12) * (0.7 + 0.5 * rnd(n, 1, 14)), 0.22 * e * way * math.sin(2 * math.pi * (f - 2) / 12),
            1 - 0.07 * e * abs(math.sin(2 * math.pi * f / 12)), 1)


def jelly(f, n, F):
    j = 0.15 * ring(f - 3 * rnd(n, 1, 17), 6 + 3.5 * rnd(n, 2, 17), 13)
    return 0.4 * j * side(n), 0, 1 + j, 1 - 0.75 * j


def raindrops(f, n, F):
    hits = [4 + 40 * rnd(n, 1, 20)] + ([6 + 38 * rnd(n, 2, 20)] if rnd(n, 3, 20) > 0.45 else [])
    dip = sum(bump(f, t, 1.2) for t in hits)
    return (sum(0.25 * ring(f - t, 5, 5) for t in hits) * (1 if rnd(n, 4, 20) > 0.5 else -1), sum(0.22 * ring(f - t - 1, 5 + 2 * rnd(n, 5, 20), 5) for t in hits),
            1 - 0.12 * dip, 1 + 0.07 * dip)


# The moves a click plays: name, frames as written, the move, and where the eyes look at a
# frame (-1 left, 1 right). Erik's picks from twenty, 2026-11-10.
MOVES = [
    ('hop', 30, hop, None), ('wave', 42, wave, None), ('bob', 36, bob, None), ('hide', 36, hide, None),
    ('drunk', 56, drunk, lambda f: round(math.sin(f / 7))), ('dance', 48, dance, None), ('jelly', 42, jelly, None),
    ('raindrops', 52, raindrops, None),
]
#        slow  reach spring lag  tremor
AGES = {
    1: (1.0, 1.25, 1.6, 0.0, 0.0),     # sprout: quick, bouncy, eager
    2: (1.25, 1.05, 1.25, 0.0, 0.0),   # young: lively
    3: (1.5, 0.9, 1.0, 1.0, 0.0),      # adult: easy
    4: (1.7, 0.8, 0.9, 2.5, 0.0),      # full grown: slow and heavy, the caps trailing
    5: (2.3, 0.5, 0.6, 3.5, 0.05),     # old: slower, weaker, a little shaky
}


def breathe(f, n):
    return (0.28 * math.sin(2 * math.pi * f / 24 + n * 1.3) * math.sin(math.pi * f / 24),
            0.05 * math.sin(2 * math.pi * f / 24 + n * 0.7) * math.sin(math.pi * f / 24))


SPEC = {'name': 'cluster', 'w': W, 'h': H, 'palette': PALETTE, 'color': '#6E86A0', 'paint': paint, 'shrink': 0.8, 'moves': MOVES, 'ages': AGES,
        'breathe': breathe, 'settle': lambda i, n: swing(i, 0.5, 9, n), 'lid': lambda age: 'H' if age == 5 else 'C', 'spores': ('AB', 'A')}

if __name__ == '__main__':
    main(SPEC)
