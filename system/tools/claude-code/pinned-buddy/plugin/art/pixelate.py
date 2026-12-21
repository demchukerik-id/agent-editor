"""Turns a reference sheet's ages into pixel art: a few dozen pixels high, a small palette.

    python3 plugin/art/pixelate.py sheet.png agaric 16,24,30,36,36            writes plugin/art/agaric-pixels.json
    python3 plugin/art/pixelate.py sheet.png agaric 16,24,30,36,36 out.png    and a 10x preview

The numbers are how many pixels high each age is to be; all ages stand on one canvas as
high as the highest. This is no shrinking of a photo: the sheet is first reduced to the
palette, and every pixel of the art then takes the color most of its patch of the sheet
has, so edges stay hard and no in-between colors appear. Each pixel is also told its
part: c cap, s stalk, g ground (told apart as trace.py does). The result is a file of
letters that <name>.py draws from, and that can be edited by hand from then on.
Needs pillow, numpy and scipy, like trace.py.
"""

import json
import os
import sys

import numpy as np
from PIL import Image
from scipy.cluster.vq import kmeans2

import trace
from kit import HERE, preview

COLORS = 20
LETTERS = 'abcdfghijklmnopqrstuv'       # e and w are the eyes


def main(sheet_path, name, heights, out=None):
    heights = [int(h) for h in heights.split(',')]
    sheet = np.asarray(Image.open(sheet_path).convert('RGB')).astype(int)
    ages = trace.cut(sheet, trace.KINDS[name].get('touching'))
    H = max(heights)
    W = max(round(p.shape[1] * h / p.shape[0]) for (p, _, _), h in zip(ages, heights)) + 2
    W += W % 2
    # One palette for all ages, from the sheet's own pixels.
    centers, _ = kmeans2(np.concatenate([p[m] for p, m, _ in ages]).astype(float)[::7], COLORS, minit='++', seed=5, iter=50)
    centers = centers[np.argsort(centers @ [0.3, 0.59, 0.11])[::-1]]
    out_ages, grids = [], []
    for (pixels, mask, eyes), high in zip(ages, heights):
        h0, w0 = mask.shape
        scale = high / h0
        wide = round(w0 * scale)
        # Which part each pixel of the sheet belongs to, as trace.py tells it at its own size.
        canvas, left, top = trace.shrink(pixels, mask, trace.SCALE)
        solid, pieces, _ = trace.layers(canvas, trace.KINDS[name], None)
        body = pieces[0] if pieces else solid & False
        index = np.argmin(((pixels.reshape(-1, 1, 3) - centers) ** 2).sum(2), 1).reshape(h0, w0)
        rows, layer = [['.'] * W for _ in range(H)], [['.'] * W for _ in range(H)]
        x_off, y_off = (W - wide) // 2, H - high
        for y in range(high):
            for x in range(wide):
                y0, y1, x0, x1 = int(y / scale), max(int(y / scale) + 1, int((y + 1) / scale)), int(x / scale), max(int(x / scale) + 1, int((x + 1) / scale))
                patch = mask[y0:y1, x0:x1]
                if patch.mean() < 0.5:
                    continue
                rows[y_off + y][x_off + x] = LETTERS[np.bincount(index[y0:y1, x0:x1][patch], minlength=COLORS).argmax()]
                cy, cx = int(top + (y0 + y1) / 2 * trace.SCALE), int(left + (x0 + x1) / 2 * trace.SCALE)
                layer[y_off + y][x_off + x] = 'b' if body[min(trace.H - 1, cy), min(trace.W - 1, cx)] else 'g'
        # The cap: from the top down to where the body, past its widest row, has narrowed
        # to the stalk; the rest of the body is stalk. A body with no narrowing is all cap.
        widths = [row.count('b') for row in layer]
        body_rows = [y for y in range(H) if widths[y]]
        if body_rows:
            upper = body_rows[:max(1, int(len(body_rows) * 0.75))]
            rim = max(upper, key=lambda y: (widths[y], y))
            cap = rim
            while cap + 1 <= body_rows[-1] and widths[cap + 1] > 0.62 * widths[rim]:
                cap += 1
            if body_rows[-1] - cap < 2:
                cap = body_rows[-1]
            layer = [[('c' if y <= cap else 's') if ch == 'b' else ch for ch in row] for y, row in enumerate(layer)]
        spots = [[round(x_off + (x + w / 2) * scale, 1), round(y_off + (y + h / 2) * scale, 1), round(w * scale, 1), round(h * scale, 1)] for x, y, w, h in eyes]
        out_ages.append({'eyes': spots, 'rows': [''.join(r) for r in rows], 'layer': [''.join(r) for r in layer]})
        grids.append([''.join(r) for r in rows])
        if out:
            grids.append([''.join({'c': LETTERS[2], 's': LETTERS[0], 'g': LETTERS[COLORS - 3], '.': '.'}[ch] for ch in r) for r in layer])
    palette = {LETTERS[i]: '#%02x%02x%02x' % tuple(int(round(v)) for v in c) for i, c in enumerate(centers)}
    palette.update(e='#17110f', w='#ffffff')
    with open(os.path.join(HERE, name + '-pixels.json'), 'w') as f:
        f.write('{\n "w": %d, "h": %d,\n "palette": %s,\n "ages": [\n' % (W, H, json.dumps(palette)) + ',\n'.join(
            '  {"eyes": %s,\n   "rows": [\n%s\n   ],\n   "layer": [\n%s\n   ]}' % (
                json.dumps(a['eyes']), ',\n'.join('    "%s"' % r for r in a['rows']), ',\n'.join('    "%s"' % r for r in a['layer'])) for a in out_ages) + '\n ]\n}\n')
    if out:
        preview({'w': W, 'h': H, 'palette': palette, 'color': '#000000'}, grids, out, scale=10)
    print(W, H, [a['eyes'] for a in out_ages])


if __name__ == '__main__':
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    main(*sys.argv[1:5])
