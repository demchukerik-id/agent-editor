"""Grows the detailed pixel tree the strip draws and writes it as coded pixels.

    python3 plugin/art/tree.py            writes plugin/art/sakura.json
    python3 plugin/art/tree.py out.png    also a 4x preview

One letter per pixel, '.' is see-through. The trunk and grass have fixed colors; the
blossom letters are shades of the pin's color, so every pin color gives its own tree.
The same seed always grows the same tree.
"""

import json
import math
import os
import random
import struct
import sys
import zlib

W, H = 120, 126
GROUND = H - 8
# Fixed colors, then blossom shades (the pin's color mixed toward white, or black below 0).
PALETTE = {
    'k': '#2b1a1c', 't': '#4a2c2a', 'u': '#6b4038', 'g': '#6f7a3f',
    '1': 0.86, '2': 0.70, '3': 0.48, '4': 0.24, '5': -0.04,
}
BLOSSOM = '12345'


def noise(x, y, seed):
    # Blocky value noise: the canopy shades in chunks, as hand-placed pixels do.
    n = (x * 374761393 + y * 668265263 + seed * 362437) & 0xffffffff
    n = ((n ^ (n >> 13)) * 1274126177) & 0xffffffff
    return ((n ^ (n >> 16)) & 0xffff) / 0xffff


def grow(rng):
    """Branches as (x0, y0, x1, y1, width, depth), trunk first."""
    out, tips = [], []

    def branch(x, y, angle, length, width, depth):
        steps = max(2, int(length / 5))
        for _ in range(steps):
            angle = min(math.pi - 0.2, max(0.2, angle + rng.uniform(-0.16, 0.16)))
            nx, ny = x + math.cos(angle) * length / steps, y - math.sin(angle) * length / steps
            out.append((x, y, nx, ny, width, depth))
            x, y = nx, ny
        if depth >= 5 or length < 7:
            tips.append((x, y, depth))
            return
        if depth >= 2:
            tips.append((x, y, depth))
        kids = 2 if depth < 1 or rng.random() < 0.6 else 3
        spread = rng.uniform(0.45, 0.75)
        for i in range(kids):
            turn = (i / (kids - 1) - 0.5) * 2 * spread + rng.uniform(-0.15, 0.15)
            # Never below level: a branch that would droop is turned back up.
            up = min(math.pi - 0.3, max(0.3, angle + turn))
            branch(x, y, up, length * rng.uniform(0.7, 0.84), max(1, width * 0.62), depth + 1)

    branch(W / 2 + 1, GROUND, math.pi / 2 + 0.06, 27, 5.5, 0)
    return out, tips


def paint(seed=3):
    rng = random.Random(seed)
    grid = [['.'] * W for _ in range(H)]
    depth_of = [[0.0] * W for _ in range(H)]

    def put(x, y, ch):
        if 0 <= x < W and 0 <= y < H:
            grid[y][x] = ch

    branches, tips = grow(rng)

    def blossom(front):
        # Each tip carries a few clumps; a pixel's shade comes from how high it sits in its
        # clump (light falls from the top left) plus chunky noise.
        for tx, ty, depth in tips:
            for _ in range(3 if depth >= 4 else 2):
                r = rng.uniform(6.5, 10.5) if depth >= 3 else rng.uniform(4, 7)
                cx, cy = tx + rng.uniform(-5, 5), ty + rng.uniform(-8, 1)
                # Clumps stay inside the picture, so the crown is never cut off.
                cx, cy = min(W - 3 - r * 1.25, max(2 + r * 1.25, cx)), max(2 + r, cy)
                if front and rng.random() < 0.5:
                    continue
                for y in range(int(cy - r), int(cy + r * 0.8) + 1):
                    for x in range(int(cx - r * 1.25), int(cx + r * 1.25) + 1):
                        d = math.hypot((x - cx) / 1.25, (y - cy) * (1.0 if y < cy else 1.25)) / r
                        edge = 1 - 0.35 * noise(x // 2, y // 2, 3)
                        if d > edge or y > GROUND - 14:
                            continue
                        light = 0.5 - (y - cy) / (2 * r) - (x - cx) / (5 * r)
                        light += (noise(x // 3, y // 2, 11) - 0.5) * 0.55 + (noise(x, y, 5) - 0.5) * 0.18
                        if not front:
                            light -= 0.3
                        elif light < 0.42 and noise(x // 2, y // 2, 17) < 0.5:
                            continue  # gaps in the front layer let the branches show
                        shade = min(4, max(0, int((1 - light) * 5)))
                        if 0 <= x < W and 0 <= y < H:
                            if front or grid[y][x] == '.' or depth_of[y][x] < light:
                                grid[y][x] = BLOSSOM[shade]
                                depth_of[y][x] = light

    def wood(showing):
        for x0, y0, x1, y1, width, depth in branches:
            n = int(max(abs(x1 - x0), abs(y1 - y0)) * 2) + 1
            for i in range(n + 1):
                x, y = x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n
                # Over the front blossoms a branch shows only in stretches.
                if showing and noise(int(x) // 4, int(y) // 4, 41 + depth) > showing:
                    continue
                half = width / 2
                for dx in range(int(-half - 0.5), int(half + 0.5) + 1):
                    if abs(dx) <= half or width <= 1.2 and dx == 0:
                        # The trunk is lit from the left; twigs are a single dark pixel.
                        ch = 't' if width < 1.3 else 'k' if width < 2 or dx > half * 0.2 else 'u' if dx < -half * 0.5 and depth < 2 else 't'
                        put(int(round(x + dx)), int(round(y)), ch)

    blossom(False)
    wood(0)
    blossom(True)
    wood(0.5)

    # Roots, a little grass, and fallen petals in a flat pool under the crown.
    for dx, up in ((-4, 2), (-3, 3), (3, 3), (4, 2), (5, 1)):
        for y in range(GROUND - up, GROUND + 1):
            put(int(W / 2 + 1 + dx), y, 'k' if dx > 0 else 't')
    for x in range(W):
        reach = abs(x - W / 2) / (W * 0.36)
        if reach < 1:
            for y in range(GROUND - 1, GROUND + 4):
                thick = (1 - reach ** 2) * (1 if y > GROUND else 0.75) * (0.9 if y < GROUND + 3 else 0.5)
                if noise(x // 2, y, 23) < thick and grid[y][x] == '.':
                    grid[y][x] = BLOSSOM[1 + int(noise(x // 3, y, 29) * 3.99)]
        if abs(x - W / 2) < 14 and noise(x, 1, 31) < 0.45:
            put(x, GROUND + (1 if noise(x, 2, 31) < 0.5 else 0), 'g')
    for _ in range(9):
        x, y = rng.randrange(6, W - 6), rng.randrange(GROUND - 46, GROUND + 3)
        if all(grid[y + j][x + i] == '.' for i in (-2, -1, 0, 1, 2) for j in (-2, -1, 0, 1, 2)):
            put(x, y, '3'), put(x + 1, y, '4')
    return [''.join(row) for row in grid]


def petals(rows):
    """One animation: petals leave the crown and drift down to the ground. Each frame
    lists its extra pixels as [x, y, letter]."""
    rng = random.Random(3)
    crown = [(x, y) for y in range(30, GROUND - 30) for x in range(W) if rows[y][x] in '34']
    paths = []
    for _ in range(14):
        x, y = rng.choice(crown)
        paths.append((x, y, rng.uniform(-0.5, 0.9), rng.uniform(1.6, 2.6), rng.randrange(0, 10), rng.choice('234')))
    frames = []
    for f in range(40):
        extra = []
        for x, y, drift, fall, start, ch in paths:
            t = f - start
            py = y + t * fall
            if t < 0 or py > GROUND + 2:
                continue
            px = int(x + t * drift + math.sin(t * 0.7 + x) * 2)
            if 0 <= px < W - 1:
                extra += [[px, int(py), ch], [px + 1, int(py), ch]]
        frames.append({'extra': extra, 'hold': 1})
    return frames


def preview(rows, path, scale=4, color='#B04A5A', back=(244, 244, 246)):
    def rgb(v):
        if isinstance(v, str):
            return tuple(int(v[i:i + 2], 16) for i in (1, 3, 5))
        base = tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))
        return tuple(round(c * (1 + v) if v < 0 else c + (255 - c) * v) for c in base)
    raw = b''
    for row in rows:
        line = b''.join(bytes(rgb(PALETTE[ch]) if ch != '.' else back) * scale for ch in row)
        raw += (b'\0' + line) * scale
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    with open(path, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', W * scale, H * scale, 8, 2, 0, 0, 0))
                + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b''))


if __name__ == '__main__':
    rows = paint()
    art = {'w': W, 'h': H, 'palette': PALETTE, 'rows': rows, 'anims': {'petals': petals(rows)}}
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sakura.json'), 'w') as f:
        f.write('{\n' + ',\n'.join(
            f' {json.dumps(k)}: ' + (json.dumps(v, indent=2).replace('\n', '\n ') if k == 'rows' else json.dumps(v, separators=(',', ':')))
            for k, v in art.items()) + '\n}\n')
    if len(sys.argv) > 1:
        preview(rows, sys.argv[1])
