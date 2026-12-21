"""Grows the lion's mane mushroom in five ages, nub to old, as coded pixels.

    python3 plugin/art/mane.py            writes plugin/art/mane-1.json.gz .. mane-5.json.gz
    python3 plugin/art/mane.py out.png    only a 4x preview of the five ages side by side

A white shaggy ball on a mossy log, with spines hanging from its lower half. It is drawn
from a skeleton: the body is one soft shape (it can lean, turn, stretch and swell) and
every spine is a chain hanging from its own root, with its own length, lean and taper.
Age is a number from 0 to 5; above 4 it does not grow, it yellows, sags and loses spines.

One letter per pixel, '.' is see-through. The spines' letters A-E are shades of the pin's
color; the body's creams, the lavender shadow, the blush, the log and its moss are fixed
colors chosen to sit together: warm cream and gold against moss green, lavender in the
shadows, one terracotta accent.

It moves like something soft with long hair: the body leans, turns, squashes and puffs up,
and the spines swing after it, each on its own rhythm and a little late. What it shares
with the other detailed mascots (building the files, the checks) is kit.py.
"""

import math

from kit import at, bump, main, noise, ring, step

W, H, BASE = 138, 126, 111
PALETTE = {
    # Pale: the spines are fur tipped with the pin's color, not brown strands (Erik, 2026-11-10).
    'A': 0.86, 'B': 0.74, 'C': 0.6, 'D': 0.46, 'E': 0.3,              # spines, light to dark
    'a': '#fffdf6', 'b': '#f7ecd6', 'c': '#e6d3b4', 'd': '#cdb592',    # body, light to shade
    'v': '#bfb0cc', 'u': '#d8cbdb',                                    # lavender shadow, and its lighter edge
    'p': '#eda99b',                                                    # blush
    'x': '#f1e2b4', 'y': '#e2c98c', 'z': '#c9a96a', 'n': '#a5854f',    # old age: yellowed, browned, spots
    'j': '#3d2a24', 'k': '#5a3f33', 'l': '#7b5744', 'm': '#9c755a', 'q': '#d2ad86',    # log: bark dark to the cut's pale wood
    'g': '#6f8f52', 'h': '#9bb86a', 'i': '#c5d68a',                    # moss, dark to lit
    'o': '#d9824f', 'r': '#f0a878',                                    # terracotta cup fungi on the log
    'e': '#000000',
}
# The body's half width, the longest spine and the number of spines at ages 1, 2, 3 and 4.
RADIUS, SPINE, SPINES = (9, 18, 27, 37), (3, 7, 12, 17), (6, 13, 21, 30)


def paint(age, move=None, look=0):
    """The mushroom at an age (0-5) in one pose, as rows of letters, and its eyes as
    (x, y, width, height). `move('body')` gives the body's lean (pixels), turn, stretch and
    swell; `move(n)` gives spine n how far it bends and, third, how much it stretches."""
    old = min(1.0, max(0.0, age - 4))
    grid = [['.'] * W for _ in range(H)]
    mid = W // 2

    def put(x, y, ch):
        if 0 <= x < W and 0 <= y < H:
            grid[y][x] = ch

    def aged(fresh, withered, x, y, seed):
        return withered if noise(x // 2, y // 2, seed) < old * 1.05 else fresh

    # The log it grows on, lying on its side: a round trunk lit along its top and dark
    # underneath, bark in long furrowed plates, a knot, a sawn branch stub, the cut end
    # facing right with its growth rings, and moss in mounds that spill over the edge.
    half = round(24 + at((8, 18, 26, 32), age))
    left, right, thick = mid - half, mid + half, 13
    for x in range(left, right - 3):
        e = (x - left) / (right - left)
        round_off = max(0, 3 - (x - left)) if x - left < 3 else 0       # the far end rounds away
        top = BASE + round_off + (1 if noise(x // 6, 0, 81) < 0.28 else 0)
        bottom = BASE + thick - round_off - (1 if noise(x // 7, 1, 81) < 0.3 else 0)
        for y in range(top, bottom + 1):
            v = (y - BASE) / thick
            tone = 0 if v < 0.16 else 1 if v < 0.5 else 2 if v < 0.82 else 3
            wob = y - BASE + round(1.3 * math.sin(x * 0.31 + 1.7) + 0.8 * math.sin(x * 0.11))
            plate = noise(x // 7 + (wob // 3) * 5, wob // 3, 82)         # bark plates of uneven length
            if noise(x // 2, wob // 3, 98) < 0.12:
                tone = min(3, tone + 1)                                 # a crack across the bark
            elif wob % 3 == 2 and noise(x // 5, wob // 3, 99) < 0.62:
                tone = min(3, tone + 1)                                 # a furrow wandering along the trunk
            elif plate < 0.2 and tone:
                tone -= 1                                               # a paler, weathered plate
            put(x, y, 'mlkj'[tone])
    # The cut end: an oval of pale wood with rings, a dark heart and a rim of bark.
    ex, ey, erx, ery = right - 4, BASE + thick / 2, 5.0, thick / 2 + 0.5
    for y in range(BASE - 1, BASE + thick + 2):
        for x in range(right - 10, right + 2):
            d = math.hypot((x - ex) / erx, (y - ey) / ery)
            if d <= 1:
                ring = d * 4.2 + 0.25 * math.sin(math.atan2(y - ey, x - ex) * 3)
                put(x, y, 'k' if d > 0.86 else 'l' if d < 0.14 else 'm' if int(ring) % 2 else 'q')
    # A knot on the trunk and a sawn-off branch stub standing up at the left.
    kx, ky = left + round(half * 1.25), BASE + 7
    for y in range(ky - 2, ky + 3):
        for x in range(kx - 3, kx + 4):
            d = math.hypot((x - kx) / 3.2, (y - ky) / 2.2)
            if d <= 1:
                put(x, y, 'j' if d < 0.4 else 'k' if d < 0.8 else 'm')
    sx = left + round(half * 0.42)
    for i in range(6):
        for w in range(4):
            put(sx - i // 2 + w, BASE - i, 'q' if i == 5 and 0 < w < 3 else 'm' if w == 0 else 'k' if w == 3 else 'l')
    # Moss: mounds along the top, taller in the middle of each, lit on their upper left, with
    # runs spilling down the front and a few thin sprouts.
    for n in range(round(half / 4.5)):
        mx = left + 5 + round((n + 0.2 + 0.6 * noise(n, 0, 83)) * (2 * half - 22) / round(half / 4.5))
        if abs(mx - sx) < 4:
            continue
        mw, mh = 3 + round(4 * noise(n, 1, 83)), 2 + round(2.6 * noise(n, 2, 83))
        for dx in range(-mw, mw + 1):
            tall = round(mh * (1 - (dx / (mw + 0.5)) ** 2) + noise(mx + dx, 3, 83) * 1.2)
            spill = 1 + (2 + round(3 * noise(mx + dx, 4, 83)) if noise((mx + dx) // 2, 5, 83) < 0.4 else 0)
            for j in range(-spill, tall + 1):
                lit = j >= tall - 1 and dx < mw * 0.3
                put(mx + dx, BASE - j, 'i' if lit and noise(mx + dx, j, 84) < 0.55 else 'h' if j > 0 and dx < mw * 0.5 or lit else 'g')
        if noise(n, 6, 83) < 0.5:
            for j in range(2 + round(2 * noise(n, 7, 83))):
                put(mx + round(mw * (noise(n, 8, 83) - 0.5)), BASE - mh - 1 - j, 'h' if j else 'g')
    # Small cup fungi near the far end, in terracotta.
    for cx, size in ((left + 7, 3), (left + 13, 2), (left + 3, 1)):
        for dx in range(-size, size + 1):
            put(cx + dx, BASE - 2 - (abs(dx) < size), 'r' if dx < 0 else 'o')
            put(cx + dx, BASE - 1, 'o')
        put(cx, BASE, 'l')

    lean, turn, stretch, swell = (tuple(move('body')) + (1.0, 1.0))[:4] if move else (0.0, 0.0, 1.0, 1.0)
    rx = at(RADIUS, age) * swell
    ry = rx * (0.84 - 0.12 * old) * stretch / swell
    length = at(SPINE, age) * (1 + 0.18 * old)
    # It sits on the log with weight: its underside is pressed flat where it rests (REST), it
    # sinks a little into the moss, it darkens the bark under it, and the moss it pushed
    # aside stands up around its foot. However it stretches, the underside stays put.
    REST = BASE + 2
    cx, cy = mid - 3 + lean, REST - ry * 0.86 + 2 * old
    foot = rx * 0.82
    for x in range(round(cx - foot - 3), round(cx + foot + 6)):
        deep = 4 if cx - foot < x < cx + foot + 2 else 2      # the shadow falls a little to the right
        for y in range(BASE - 1, BASE + deep):
            if 0 <= x < W and grid[y][x] != '.':
                put(x, y, {'m': 'l', 'l': 'k', 'k': 'j', 'j': 'j', 'q': 'm', 'i': 'g', 'h': 'g', 'g': 'g'}.get(grid[y][x], grid[y][x]))

    def edge(theta):
        """The body's radius toward an angle: a ball with a softly uneven outline."""
        return 1 + 0.035 * math.sin(theta * 7 + 1.3) + 0.025 * math.sin(theta * 13 + 0.4) + 0.02 * math.sin(theta * 23 + 2.1)

    # Spines behind the body first, then the body, then the front spines over it.
    count = round(at(SPINES, age))
    spines = []
    for n in range(count):
        if old and noise(n, 1, 85) < 0.3 * old:
            continue                                            # an old mane loses spines
        tier = n % 3                                            # 0 hangs from the rim, 2 from well inside
        t = (n // 3 + 0.5 + (noise(n, 2, 85) - 0.5) * 1.3) / math.ceil(count / 3)
        theta = math.pi * (1.08 + 0.84 * t)                     # around the lower half, left to right
        inset = (0.98, 0.72, 0.42)[tier]
        x0 = cx + math.cos(theta) * rx * inset
        y0 = min(REST - 1, cy - math.sin(theta) * ry * inset * (0.9 if tier else 1.0) + (0, 1, 2)[tier])
        own = length * (0.38 + 0.62 * noise(n, 3, 85) ** 0.8) * (1.0, 0.92, 0.8)[tier]
        bend, _, grow = (tuple(move(n)) + (0.0, 1.0))[:3] if move else (0.0, 0.0, 1.0)
        spines.append((tier, n, x0, y0, own * grow, math.cos(theta) * (2.0 - 1.0 * old), bend))

    def hang(tier, n, x0, y0, own, splay, bend):
        # No spine hangs straight: each leaves the body at its own angle (outward where it
        # grows from, plus its own tilt), then curls its own way as it goes, some back toward
        # the ground, some further out. It drapes over the log's front and stops short of its foot.
        steps = int(own * 2) + 2
        wide = 3.6 if own > 16 else 2.6 if own > 8 else 1.7
        slant = splay * 0.16 + (noise(n, 5, 85) - 0.5) * 1.1
        curl = (noise(n, 6, 85) - 0.5) * 1.6 - slant * 0.55
        kink = (noise(n, 7, 85) - 0.5) * 0.9
        x, y = x0, y0
        for i in range(steps + 1):
            s = i / steps
            angle = slant + curl * s + kink * math.sin(s * 5 + n) * s + bend * 0.55 * s
            x, y = x + math.sin(angle) * own / steps, y + math.cos(angle) * own / steps
            if y > BASE + 8 - 3 * noise(n, 9, 85):
                break
            width = max(1, round(wide * (1 - s * 0.62) * (1 if s < 0.88 else 0.5)))
            for k in range(width):
                # Cream where it leaves the body, then the pin's color deepening to the tip.
                shade = 'b' if s < 0.1 else 'ABCDE'[min(4, int(s * 4.4 + (0.9 if k == width - 1 and width > 1 else 0)))]
                if tier == 0 and s > 0.15 and shade in 'AB' and k == 0 and noise(n, i // 3, 86) < 0.3:
                    shade = 'A'
                px, py = round(x - width / 2 + k), round(y)
                put(px, py, aged(shade, 'yzz'[min(2, int(s * 3))] if s > 0.1 else 'x', px, py, 87 + n))

    for sp in sorted(spines):
        if sp[0] == 0:
            hang(*sp)

    # The body is a ball of tufts, like cotton: every pixel belongs to the nearest tuft and
    # is shaded as part of that tuft's dome. No straight edges anywhere.
    ca, sa = math.cos(turn), math.sin(turn)
    reach = int(rx * 1.1) + 3
    cell = max(4.0, rx * 0.26)

    def tuft(lx, ly):
        """The nearest tuft's middle, and how far from it."""
        gx, gy, best = math.floor(lx / cell), math.floor(ly / cell), []
        for i in range(gx - 1, gx + 2):
            for j in range(gy - 1, gy + 2):
                tx, ty = (i + 0.15 + 0.7 * noise(i, j, 94)) * cell, (j + 0.15 + 0.7 * noise(i, j, 95)) * cell
                best.append((math.hypot(lx - tx, ly - ty), tx, ty))
        best.sort()
        return best[0][1], best[0][2], best[0][0]

    for y in range(round(cy) - reach, round(cy) + reach + 1):
        for x in range(round(cx) - reach, round(cx) + reach + 1):
            lx, ly = (x - cx) * ca + (cy - y) * sa, (cy - y) * ca - (x - cx) * sa
            u, v = lx / rx, ly / ry
            d = math.hypot(u, v) / edge(math.atan2(v, u))
            if d > 1 or y > REST:
                continue
            tx, ty, far = tuft(lx, ly)
            ball = 0.5 + 0.3 * v - 0.28 * u - 0.1 * d * d
            # Each tuft is a small dome: bright at its upper left, falling away to its lower
            # right, so the tufts read as soft lobes with no line between them.
            light = ball + ((tx - lx) * 0.6 + (ly - ty) * 0.8) / cell * 0.34 + 0.1 * (1 - far / cell)
            ch = 'abcd'[min(3, max(0, int((1 - light) * 4.0)))]
            if ch == 'd' and ball < 0.34:
                ch = 'v' if ball < 0.18 and light < 0.1 else 'u'   # the shadow side cools to lavender
            iu, iv = int(lx + 64), int(ly + 64)
            put(x, y, aged(ch, {'a': 'x', 'b': 'x', 'c': 'y', 'd': 'y', 'u': 'y', 'v': 'z'}[ch], iu, iv, 92))
    # Loose hairs standing off the upper edge: each its own length and direction, some
    # missing, none in a row.
    for k in range(int(rx * 2.2)):
        if noise(k, 0, 96) < 0.22:
            continue
        theta = math.pi * (-0.12 + 1.24 * (k + noise(k, 1, 96)) / (rx * 2.2)) - turn
        out = theta + (noise(k, 2, 96) - 0.5) * 0.9
        long = (1.0 + 6.0 * noise(k, 3, 96) ** 2.5) * min(1.0, rx / 26)
        r0 = edge(theta) - 0.04
        for i in range(int(long * 2) + 1):
            hx = cx + math.cos(theta) * rx * r0 + math.cos(out) * i / 2
            hy = cy - math.sin(theta) * ry * r0 - math.sin(out) * i / 2
            if grid[min(H - 1, max(0, round(hy)))][min(W - 1, max(0, round(hx)))] == '.':
                lit = math.cos(theta) < 0.25
                put(round(hx), round(hy), aged('a' if lit and i < long * 1.4 else 'b' if lit else 'c', 'x' if lit else 'y', round(hx), round(hy), 92))
    # The shag: short locks of the mane lying over the ball like shingles, the upper ones
    # over the roots of the lower ones, each drooping at its own angle. They are pale on
    # the lit side and deepen to the shade; the lowest rows end in the spines' color.
    rows = max(2, round(ry / 4.2))
    for row in range(rows):                                     # bottom row first
        v = -0.72 + 1.5 * row / rows + 0.04
        wide = math.sqrt(max(0.05, 1 - min(0.95, v * v)))
        for k in range(max(2, round(rx * wide / 2.6))):
            j = row * 31 + k
            if noise(j, 0, 97) < 0.14:
                continue
            u = (-1 + 2 * (k + 0.2 + 0.6 * noise(j, 1, 97)) / max(2, round(rx * wide / 2.6))) * wide * 0.93
            lx, ly = u * rx, (v + (noise(j, 2, 97) - 0.5) * 0.16) * ry
            x, y = cx + lx * ca - ly * sa, cy - ly * ca - lx * sa
            long = rx * (0.2 + 0.2 * noise(j, 3, 97)) * (1.25 - 0.4 * (v + 0.72) / 1.5)
            slant = u * 0.75 + (noise(j, 4, 97) - 0.5) * 0.9 + lean * 0.02
            curl = (noise(j, 5, 97) - 0.5) * 1.2 - slant * 0.4
            lit = 0.5 + 0.3 * v - 0.3 * u
            for i in range(int(long * 2) + 1):
                t = i / (long * 2)
                angle = slant + curl * t
                x, y = x + math.sin(angle) / 2, y + math.cos(angle) / 2
                width = max(1, round((3.4 if rx > 20 else 2.4) * (1 - t * 0.7)))
                for w in range(width):
                    tone = lit - 0.34 * t - (0.2 if w == width - 1 and width > 1 else 0) + (0.12 if w == 0 else 0)
                    ch = 'abcd'[min(3, max(0, int((1 - tone) * 4.0 - 0.4)))]
                    if v < -0.25 and t > 0.62:
                        ch = 'A' if t < 0.82 else 'B'           # the lower locks begin to turn gold
                    elif ch == 'd' and lit < 0.3:
                        ch = 'u'
                    px, py = round(x - width / 2 + w), round(y)
                    put(px, py, aged(ch, {'a': 'x', 'b': 'x', 'c': 'y', 'd': 'y', 'u': 'y', 'A': 'y', 'B': 'z'}[ch], px, py, 92))
    if old > 0.5:
        for k in range(5):
            lx, ly = (noise(k, 1, 93) - 0.5) * rx * 1.3, (noise(k, 2, 93) - 0.3) * ry
            sx, sy = round(cx + lx), round(cy - ly)
            for i in range(2):
                for j in range(2):
                    if 0 <= sy + j < H and 0 <= sx + i < W and grid[sy + j][sx + i] in 'abcdxyuv':
                        put(sx + i, sy + j, 'n')

    eyes = []
    if age >= 1.6:
        # The eyes are not a pair: the left one a pixel wider, the right one a pixel lower.
        big = rx >= 18
        gap = 4.5 if big else 3.5
        for lx, drop, (wide, tall) in ((-gap, 0, (4, 4) if big else (3, 3)), (gap, 1, (3, 4) if big else (2, 3))):
            ly = ry * 0.08
            ex = round(cx + lx * ca - ly * sa - wide / 2) + look
            ey = round(cy - ly * ca - lx * sa - tall / 2) + drop
            eyes.append((ex, ey, wide, tall))
            for i in range(wide):
                for j in range(tall):
                    put(ex + i, ey + j, 'e')
            if big:
                put(ex + (0 if look <= 0 else wide - 1), ey, 'a')
            # A blush under each eye.
            for i in range(-1, wide + 1):
                for j in range(2):
                    bx, by = ex + i + (-2 if lx < 0 else 2), ey + tall + 1 + j
                    if 0 <= by < H and grid[by][bx] in 'abc' and not (j and i in (-1, wide)):
                        put(bx, by, 'p')

    for sp in sorted(spines):
        if sp[0]:
            hang(*sp)
    # Moss pushed up beside its foot, left and right. It never covers the fur: a tuft is
    # drawn only on the log, on other moss or on empty air.
    still = at(RADIUS, age) * 0.82
    for k in range(4):
        way = -1 if k % 2 else 1
        mx = round(mid - 3 + way * (still + 2 + 5 * (k // 2) + 2 * noise(k, 0, 99)))
        tall = 3 - k // 2 + round(1.5 * noise(k, 1, 99))
        for dx in range(-2, 3):
            for j in range(-1, max(1, tall - abs(dx)) + 1):
                x, y = mx + dx, REST - 2 - j
                if 0 <= x < W and grid[y][x] in '.jklmqghi':
                    put(x, y, 'i' if j == tall - abs(dx) and dx <= 0 else 'h' if j > 0 else 'g')
    return [''.join(row).rstrip('.') for row in grid], eyes


# --- the moves -----------------------------------------------------------------------------
# A move gives the body ('body') its lean in pixels, its turn, stretch and swell, and gives
# spine n its bend and (third) its stretch. rnd(n, k, move) is that spine's own number for
# the move's k-th choice, so no two spines share a rhythm.

def rnd(n, k, seed):
    return noise(n, k, 400 + seed)


def across(n):
    """Roughly where a spine hangs, 0 at the left to 1 at the right."""
    return ((n // 3) % 10 + 0.5) / 10


def trail(n, k):
    """How many frames spine n runs behind the body: the long outer ones the most."""
    return 1.5 + 3.5 * rnd(n, 1, k)


def sway(f, part, F):
    # A slow lean from side to side; the spines swing after it like a curtain.
    w = lambda t: math.sin(math.pi * min(1.0, max(0.0, t / F))) * math.sin(2 * math.pi * t / 26)
    if part == 'body':
        return 4.5 * w(f), 0.1 * w(f - 2), 1, 1
    return -1.3 * w(f - trail(part, 1)) * (0.7 + 0.6 * rnd(part, 2, 1)), 0, 1


def shake(f, part, F):
    # Like a wet dog: the body twists fast and the spines fling out, then hang still again.
    e = step(0, 6, f) * (1 - step(F * 0.55, F * 0.8, f))
    if part == 'body':
        return 1.5 * e * math.sin(2 * math.pi * f / 7), 0.22 * e * math.sin(2 * math.pi * f / 7), 1, 1 + 0.04 * e
    late = trail(part, 2) * 0.6
    fling = e * math.sin(2 * math.pi * (f - late) / 7) * (0.8 + 0.7 * rnd(part, 2, 2))
    return 1.5 * fling + 0.6 * ring(f - F * 0.7 - late, 8 + 4 * rnd(part, 3, 2), 6), 0, 1 + 0.06 * e


def puff(f, part, F):
    # It fluffs itself up: the ball swells, the spines lift outward, then all sinks back.
    up = step(2, 12, f) * (1 - step(F * 0.5, F * 0.9, f))
    if part == 'body':
        return 0, 0.03 * math.sin(f / 3) * up, 1 + 0.07 * up, 1 + 0.16 * up
    return (across(part) - 0.5) * 3.2 * up * (0.7 + 0.6 * rnd(part, 1, 3)) + 0.3 * ring(f - F * 0.8, 9 + 4 * rnd(part, 2, 3), 6), 0, 1 - 0.1 * up


def bounce(f, part, F):
    # Squash down, spring up, land soft; the spines jiggle on each landing.
    s = 1 - 0.24 * bump(f, 5, 2.5) + 0.2 * bump(f, 10, 2.2) - 0.1 * bump(f, 16, 2.2) + 0.05 * bump(f, 21, 2.2)
    if part == 'body':
        return 0, 0, s, 1 + (1 - s) * 0.6
    j = sum(ring(f - t - 0.5 * trail(part, 4), 6 + 3 * rnd(part, 2, 4), 5) for t in (6, 17))
    return 0.5 * j * (1 if rnd(part, 3, 4) > 0.5 else -1), 0, 1 + (s - 1) * -0.5


def shiver(f, part, F):
    # A quick little tremble, the fluff standing up.
    e = max(0.0, math.sin(math.pi * f / F)) ** 0.6
    if part == 'body':
        return 0.5 * e * math.sin(f * 2.4), 0.03 * e * math.sin(f * 2.9), 1, 1 + 0.06 * e
    return 0.45 * e * math.sin(2 * math.pi * f / (2.6 + 1.8 * rnd(part, 1, 5)) + 6 * rnd(part, 2, 5)), 0, 1


def ripple(f, part, F):
    # A wave runs through the spines from left to right, as if a hand brushed along them.
    if part == 'body':
        return 1.2 * math.sin(math.pi * f / F) * math.sin(2 * math.pi * f / F), 0, 1, 1
    u = (f - 5 - across(part) * (F - 16) - 2 * rnd(part, 1, 6)) / 3.5
    return 2.2 * u * math.exp(-u * u) + 0.35 * ring(f - 8 - across(part) * (F - 16), 8, 6), 0, 1 + 0.1 * math.exp(-u * u)


def doze(f, part, F):
    # It nods off: sinks and tips slowly to one side, the spines drooping, then starts awake.
    down = step(2, F * 0.55, f) * (1 - step(F * 0.7, F * 0.76, f))
    wake = ring(f - F * 0.76, 7, 5)
    if part == 'body':
        return 3.0 * down + 1.5 * wake, 0.16 * down - 0.1 * wake, 1 - 0.14 * down + 0.08 * bump(f, F * 0.78, 1.5), 1 + 0.05 * down
    return 0.6 * down * (0.5 + rnd(part, 1, 7)) - 0.9 * ring(f - F * 0.76 - 0.5 * trail(part, 7), 8 + 4 * rnd(part, 2, 7), 6), 0, 1 + 0.08 * down


def tickle(f, part, F):
    # The spines wriggle, each at its own tempo, and the body squirms a little.
    e = math.sin(math.pi * f / F)
    if part == 'body':
        return 1.0 * e * math.sin(2 * math.pi * f / 11), 0.07 * e * math.sin(2 * math.pi * f / 8 + 1), 1 + 0.03 * e * math.sin(2 * math.pi * f / 6), 1
    return 1.1 * e * math.sin(2 * math.pi * f / (5 + 6 * rnd(part, 1, 8)) + 6 * rnd(part, 2, 8)), 0, 1 + 0.07 * e * math.sin(2 * math.pi * f / (6 + 5 * rnd(part, 3, 8)))


# The moves a click plays: name, frames as written, the move, where the eyes look.
MOVES = [
    ('sway', 52, sway, lambda f: round(math.sin(2 * math.pi * f / 26))), ('shake', 40, shake, None), ('puff', 46, puff, None),
    ('bounce', 34, bounce, None), ('shiver', 26, shiver, None), ('ripple', 48, ripple, lambda f: -1 if f < 16 else 1 if f > 30 else 0),
    ('doze', 60, doze, None), ('tickle', 44, tickle, None),
]
#        slow  reach spring lag  tremor   (see kit.py)
AGES = {
    1: (1.0, 1.2, 1.5, 0.0, 0.0),      # nub: quick and bouncy
    2: (1.2, 1.1, 1.25, 0.0, 0.0),     # young: lively, short spines flicking
    3: (1.45, 1.0, 1.0, 1.0, 0.0),     # adult: easy
    4: (1.7, 0.9, 0.9, 2.0, 0.0),      # full grown: slow and heavy, the long mane trailing
    5: (2.2, 0.55, 0.6, 3.0, 0.04),    # old: slower, weaker, a little shaky
}


def breathe(f, part):
    e = math.sin(math.pi * f / 24)
    if part == 'body':
        return 0, 0, 1 + 0.03 * e, 1 + 0.035 * e
    return 0.3 * e * math.sin(2 * math.pi * f / 24 + part * 1.3), 0, 1


def settle(i, part):
    if part == 'body':
        return 2.5 * ring(i - 1, 13, 9), 0.06 * ring(i - 3, 13, 9), 1, 1
    return -0.9 * ring(i - 1 - trail(part, 9), 11 + 5 * rnd(part, 1, 9), 9), 0, 1


SPEC = {'name': 'mane', 'w': W, 'h': H, 'palette': PALETTE, 'color': '#C98E3A', 'paint': paint, 'shrink': 0.8, 'moves': MOVES, 'ages': AGES,
        'breathe': breathe, 'settle': settle, 'lid': lambda age: 'x' if age == 5 else 'b', 'spores': ('ab', 'a')}

if __name__ == '__main__':
    main(SPEC)
