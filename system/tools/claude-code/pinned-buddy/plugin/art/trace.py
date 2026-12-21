"""Traces a mascot's ages off a reference sheet into coded pixels: letters and a palette.

    python3 plugin/art/trace.py sheet.png chant            writes plugin/art/chant-parts.json
    python3 plugin/art/trace.py sheet.png chant out.png    and a 4x preview of what it traced

The sheet shows the ages side by side on a plain background, each standing on its ground.
Every age is cut out, shrunk to the pin's size and split in two layers: the ground (stone,
wood, moss, what lies on it) that stays still, and the body that traced.py bends and
moves. The eyes are taken out of the body and noted, so they can be drawn sharp.
Needs pillow, numpy and scipy; only tracing needs them, the mascot does not.
"""

import json
import os
import sys

import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from scipy.cluster.vq import kmeans2

from kit import HERE, preview, rle

W, H, BASE = 138, 126, 122     # the picture, and the row the ground stands on
SCALE, COLORS = 0.26, 66
# The ages are cut apart at that size, where telling body from ground was tuned, and then
# written OUT times as big, on a picture of SMALL: its width, height and ground row.
# MASCOT_SCALE=2 in the environment writes the finer picture, twice the pixels each way, as
# <name>@2-parts.json: what a zoomed-in terminal shows.
FINE = int(os.environ.get('MASCOT_SCALE', 1))
OUT, SMALL = 0.8 * FINE, (110 * FINE, 101 * FINE, 98 * FINE - 1)
# A color's letter is any plain character but a digit (a count in a coded row), '.', and
# what JSON escapes; e and w are the eyes.
LETTERS = ''.join(chr(c) for c in range(33, 127) if chr(c) not in '0123456789."\\ew')
# Per sheet: what its ground is made of, or what colors the body is told by ('cool' teal
# and mint, 'warm' rust and peach) when that is surer. For shelf mushrooms: how many rows
# at the bottom are ground whatever their color, how many shelves the body is at most, and
# 'end' when a shelf is hinged at its end and not at the trunk's middle, 'same' when the
# trunk is the same picture at every age (what is vivid on it at the first age, a knot, a
# sprout, raw wood, is then no shelf later). Shelves hang in front of their trunk; a stalk
# stands behind its moss. 'touching' when neighbouring ages' grounds touch on the sheet
# and have to be parted.
KINDS = {
    'chant': {'ground': ('moss', 'stone')},
    'agaric': {'ground': ('moss', 'wood')},
    'shelf': {'ground': ('wood',), 'band': 9, 'pieces': 3},
    'tail': {'body': 'warm', 'band': 8, 'pieces': 7, 'hinge': 'end', 'same': True},
    'bonnet': {'body': 'cool', 'scale': 0.28, 'touching': True},
}


def cut(sheet, touching):
    """The ages on the sheet, left to right, as (pixels, mask) with the eyes painted over,
    and each age's eyes as (x, y, width, height) on the sheet's own scale."""
    back = sheet[2, 2]
    solid = np.abs(sheet - back).sum(2) > 20
    while True:
        marks, _ = ndi.label(solid)
        boxes = [b for b in ndi.find_objects(marks) if (b[0].stop - b[0].start) * (b[1].stop - b[1].start) > 5000]
        ground = max(b[0].stop for b in boxes)
        standing = [b for b in boxes if b[0].stop > ground - 10]
        wide = [b for b in standing if b[1].stop - b[1].start > 1.6 * min(b[1].stop - b[1].start for b in standing)]
        if not (touching and wide):
            break
        # Two ages whose grounds touch: parted at the thinnest column between them.
        rows, columns = wide[0]
        third = (columns.stop - columns.start) // 3
        thin = columns.start + third + int(np.argmin(solid[rows, columns.start + third:columns.stop - third].sum(0)))
        solid[rows, thin] = False
    out = []
    for box in sorted((b for b in boxes if b[0].stop > ground - 10), key=lambda b: b[1].start):
        mask = ndi.binary_fill_holes(marks[box] == np.bincount(marks[box][marks[box] > 0]).argmax())
        pixels = sheet[box].copy()
        # The eyes: black blobs, their highlights filled in, then painted over with the
        # color next to them.
        black = ndi.binary_fill_holes((pixels.sum(2) < 110) & mask)
        blobs, _ = ndi.label(black)
        # A pair of them: two of like size side by side.
        found = [(b[1].start, b[0].start, b[1].stop - b[1].start, b[0].stop - b[0].start, i + 1)
                 for i, b in enumerate(ndi.find_objects(blobs)) if (blobs[b] == i + 1).sum() > 60]
        pairs = [(p, q) for p in found for q in found if p[0] < q[0] and q[0] - p[0] < 4 * p[2] and abs(q[1] - p[1]) < max(p[2], p[3])
                 and 0.6 < p[2] / q[2] < 1.7 and max(p[2], q[2]) < 3 * max(p[3], q[3]) + 12]
        pair = min(pairs, key=lambda pq: pq[0][1], default=())     # the highest: dark soil lies lower
        eyes = [e[:4] for e in pair]
        black &= np.isin(blobs, [e[4] for e in pair])
        over = ndi.binary_dilation(black, iterations=4)
        near = ndi.distance_transform_edt(over, return_distances=False, return_indices=True)
        pixels = pixels[near[0], near[1]]
        out.append((pixels, mask, sorted(eyes)))
    return out


def shrink(pixels, mask, scale, frame=(W, H, BASE)):
    """An age at a size, standing on the frame's ground row with its ground's middle at the
    frame's."""
    W, H, BASE = frame
    rgba = np.dstack([pixels, mask * 255]).astype(np.uint8)
    size = (round(rgba.shape[1] * scale), round(rgba.shape[0] * scale))
    small = np.asarray(Image.fromarray(rgba, 'RGBA').convert('RGBa').resize(size, Image.BOX).convert('RGBA')).astype(int)
    foot = np.nonzero(mask[-12:].any(0))[0]
    left = W // 2 - 1 - round((foot[0] + foot[-1]) / 2 * scale)
    top = BASE + 1 - size[1]
    canvas = np.zeros((H, W, 4), int)
    canvas[top:top + size[1], left:left + size[0]] = small
    return canvas, left, top


def layers(canvas, kind, before):
    """The solid pixels, the body's pieces (biggest first) and, for shelves, their trunk
    (its left and right edge, and its wood that shows). Ground is what
    has the ground's colors and reaches down to the bottom; the body is the biggest piece
    of the rest (or the biggest few, for shelves), with what it encloses."""
    r, g, b, a = (canvas[..., i] for i in range(4))
    rgb = canvas[..., :3]
    solid = a > 127
    made_of = {'moss': (g > r - 22) & (g > b + 25) & (r < 190),
               'stone': (rgb.max(2) - rgb.min(2) < 34) & (r + g + b < 620),
               'wood': (r > g + 15) & (g > b + 6) & (r < 178) & (r + g + b < 430)}
    if 'body' in kind:
        return (solid, *own(canvas, solid, kind, before))
    like, trunk = np.zeros_like(solid), None
    for name in kind['ground']:
        like |= made_of[name]
    if 'pieces' in kind:
        # An old shelf has patches as brown as the trunk. The trunk is a column, as wide
        # as its wood mostly is; wood outside it is a shelf's.
        wood = (like & solid)[:BASE + 1 - kind['band']]
        rows = [y for y in range(len(wood)) if wood[y].sum() >= 3]
        trunk = [int(np.percentile([np.nonzero(wood[y])[0].min() for y in rows], 30)), int(np.percentile([np.nonzero(wood[y])[0].max() for y in rows], 70))]
        like[:, :trunk[0] - 2] = like[:, trunk[1] + 3:] = False
    like[BASE + 1 - kind.get('band', 0):] = True
    like &= solid
    # Opened first: a dark streak or patch on the body must not tie it to the ground.
    marks, _ = ndi.label(ndi.binary_opening(like))
    standing = np.isin(marks, [m for m in np.unique(marks[BASE - 3:BASE + 1]) if m])
    ground = ndi.binary_dilation(standing) & like
    # Crumbs of the ground's colors at the body's foot are ground too.
    rest = solid & ~ground & ~(like & (np.arange(H)[:, None] >= np.nonzero(standing.any(1))[0].min()))

    def biggest(mask):
        marks, n = ndi.label(mask)
        sizes = ndi.sum(mask, marks, range(1, n + 1)) if n else np.zeros(0)
        return [marks == i + 1 for i in np.argsort(sizes)[::-1][:kind.get('pieces', 1)] if sizes[i] >= max(12, 0.15 * sizes.max())]

    pieces = biggest(rest)
    if len(pieces) < kind.get('pieces', 1):
        # Shelves that touch count as one piece: worn down a little they come apart, and
        # every pixel then goes to the shelf it is nearest.
        whole = np.any(pieces, axis=0)
        cores = max((biggest(ndi.binary_erosion(whole, iterations=i)) for i in (1, 2, 3)), key=len)
        if len(cores) > len(pieces):
            nearest = np.argmin([ndi.distance_transform_edt(~core) for core in cores], axis=0)
            pieces = [whole & (nearest == i) for i in range(len(cores))]
    if trunk:
        # A patch that lies over the trunk was taken for trunk and cut the shelf: closed
        # over, with the shreds it had cut off. The bigger shelf keeps what two would share.
        free, taken, whole = solid & (np.arange(H)[:, None] <= BASE - kind['band']), np.zeros_like(solid), []
        shreds, _ = ndi.label(free & ~ground)
        for piece in pieces:
            piece = ndi.binary_closing(piece, iterations=3) & free
            piece |= np.isin(shreds, [m for m in np.unique(shreds[ndi.binary_dilation(piece)]) if m]) & ~np.any(pieces, axis=0)
            whole.append(ndi.binary_closing(piece, iterations=2) & free & ~taken)
            taken |= whole[-1]
        pieces = whole
    return solid, [ndi.binary_fill_holes(piece) & solid for piece in pieces], trunk and trunk + [ground & made_of['wood'] & free]


def own(canvas, solid, kind, before):
    """The body's pieces and the trunk, for a body told by its own colors: the pieces that
    have them, with what they enclose. A piece needs its share of the strongest of those
    colors (raw wood is warm too, but never rust), and may not start at the very top (a
    stump's splinters). `before` is the first age laid over this one, where the ground is
    the same picture at every age: what was vivid then (a knot, a sprout, raw wood) is
    never body, and what has changed since, next to a piece, is body however dull."""
    r, g, b = (canvas[..., i] for i in range(3))
    free = solid & (np.arange(H)[:, None] <= BASE - kind.get('band', 0))
    fixed = changed = np.zeros_like(solid)
    if before is not None:
        fixed = ndi.binary_dilation(before[..., :3].max(2) - before[..., :3].min(2) > 40, iterations=2)
        changed = np.min([np.abs(canvas - np.roll(before, d, (0, 1))).sum(2) for d in ((0, 0), (0, 1), (1, 0), (0, -1), (-1, 0), (1, 1), (-1, -1), (1, -1), (-1, 1))], axis=0) > 120
    vivid = canvas[..., :3].max(2) - canvas[..., :3].min(2) > 40       # not the grey of weathered wood
    has, strong = {'cool': ((g > r + 15) & (b > r), (g > r + 15) & (b > r)), 'warm': (vivid, r > g + 45)}[kind['body']]
    marks, n = ndi.label(ndi.binary_closing(has & free & ~fixed, iterations=2) & free)
    top = np.nonzero(solid.any(1))[0].min()
    found = [marks == i + 1 for i in range(n)]
    found = [m for m in found if m.sum() >= 4 and (strong & m).sum() >= 0.2 * m.sum()
             and ('pieces' not in kind or fixed.any() or np.nonzero(m.any(1))[0].min() > top + 6)]
    found.sort(key=lambda m: -m.sum())
    if 'pieces' not in kind:
        # One body of several pieces (a tuft's caps and pins): those close to the biggest.
        body = found[0]
        for _ in range(4):
            reach = ndi.binary_dilation(body, iterations=3)
            body = np.any([m for m in found if (m & reach).any()], axis=0)
        # With the pale pixels round its edge, or they stay behind as an outline.
        return [ndi.binary_fill_holes(ndi.binary_dilation(body) & free)], None
    found = [m for m in found if m.sum() >= max(4, 0.03 * found[0].sum())]
    pieces = []
    for m in found:
        # Shelves that overlap count as one piece: worn down they come apart, and every
        # pixel then goes to the shelf it is nearest.
        m |= changed & free & ~fixed & ndi.binary_dilation(m, iterations=4)     # an old shelf's dull middle
        m = ndi.binary_fill_holes(ndi.binary_closing(m, iterations=4 if before is not None else 2)) & free
        cores = [m]
        for i in (2, 3, 4):
            marks, n = ndi.label(ndi.binary_erosion(m, iterations=i))
            split = [marks == j + 1 for j in range(n) if (marks == j + 1).sum() >= 6]
            if len(split) > len(cores):
                cores = split
        nearest = np.argmin([ndi.distance_transform_edt(~core) for core in cores], axis=0)
        pieces += [m & (nearest == i) for i in range(len(cores))]
    pieces = sorted(pieces, key=lambda m: -m.sum())[:kind['pieces']]
    # A crumb of one shelf lying at another's edge would stay behind when that one moves:
    # it goes to the shelf it touches most.
    for i, m in enumerate(pieces):
        marks, n = ndi.label(m)
        sizes = ndi.sum(m, marks, range(1, n + 1)) if n else []
        for j in range(n):
            if sizes[j] < max(sizes) and sizes[j] < 40:
                crumb = marks == j + 1
                touch = [(ndi.binary_dilation(crumb, iterations=2) & other).sum() if k != i else 0 for k, other in enumerate(pieces)]
                if max(touch):
                    pieces[i] = pieces[i] & ~crumb
                    pieces[int(np.argmax(touch))] = pieces[int(np.argmax(touch))] | crumb
    body = np.any(pieces, axis=0) if pieces else np.zeros_like(solid)
    across = np.nonzero((free & ~body).any(0))[0]
    return pieces, [int(np.percentile(across, 10)), int(np.percentile(across, 90)), free & ~body]


def written(age, pixels, mask, scale, left, top, bare=None):
    """The age as it is written: its colors shrunk afresh from the sheet at the smaller
    size, its layers and marks carried over from the size it was cut apart at. `bare` is
    the first age (its pixels, mask and how far it is shifted against this one) where the
    ground is the same picture at every age: under the body and a little round it the
    ground is then that bare ground, so a shelf that lifts leaves no outline or shadow
    of itself behind."""
    w, h, base = SMALL
    canvas, left2, top2 = shrink(pixels, mask, scale * OUT, SMALL)
    ix = np.clip(np.floor(left + (np.arange(w) + 0.5 - left2) / OUT).astype(int), 0, W - 1)
    iy = np.clip(np.floor(top + (np.arange(h) + 0.5 - top2) / OUT).astype(int), 0, H - 1)
    pick = lambda m: m[iy][:, ix]
    px, py = lambda x: left2 + (x - left) * OUT, lambda y: top2 + (y - top) * OUT
    solid = canvas[..., 3] > 127
    small = {'canvas': canvas, 'solid': solid, 'body': pick(age['body']) & solid, 'which': pick(age['which']),
             'eyes': [[round(px(x), 2), round(py(y), 2), round(rx * OUT, 2), round(ry * OUT, 2)] for x, y, rx, ry in age['eyes']]}
    if 'pieces' in age:
        small.update(under=pick(age['under']) & small['body'], trunk=pick(age['trunk']), foot=base, rim=base - 8 * FINE, axis=w // 2 - 1, radius=8 * FINE,
                     pieces=[{'hinge': [round(px(p['hinge'][0])), round(py(p['hinge'][1]))], 'side': p['side'], 'reach': max(1, round(p['reach'] * OUT)),
                              'box': [int(px(p['box'][0])), int(py(p['box'][1])), int(px(p['box'][2])) + 1, int(py(p['box'][3])) + 1]} for p in age['pieces']])
    else:
        small.update(foot=round(py(age['foot'])), rim=round(py(age['rim'])), axis=round(px(age['axis']), 1), radius=round(age['radius'] * OUT, 1))
    if bare:
        first = np.roll(shrink(bare[0], bare[1], scale * OUT, SMALL)[0], (round(bare[2][0] * OUT), round(bare[2][1] * OUT)), (0, 1))
        near, stump = pick(ndi.binary_dilation(age['body'], iterations=3)), first[..., 3] > 127
        small['under'], small['trunk'] = near & stump, first
        # What is left of a shelf's soft edge out in the air is the shelf's too.
        edge = solid & ~small['body'] & near & ~stump
        nearest = ndi.distance_transform_edt(age['which'] == 0, return_distances=False, return_indices=True)
        small['which'][edge] = pick(age['which'][nearest[0], nearest[1]])[edge]
        small['body'] = small['body'] | edge
    return small


def main(sheet_path, name, out=None):
    kind = KINDS[name]
    shelves, scale = 'pieces' in kind, kind.get('scale', SCALE)
    sheet = np.asarray(Image.open(sheet_path).convert('RGB')).astype(int)
    ages, first, bare = [], None, None
    for pixels, mask, eyes in cut(sheet, kind.get('touching')):
        canvas, left, top = shrink(pixels, mask, scale)
        before = None
        if kind.get('same') and first is not None:
            # The first age laid over this one where the two agree best.
            apart = lambda d: np.median(np.abs(canvas - np.roll(first, d, (0, 1))).sum(2)[canvas[..., 3] > 127])
            shift = min(((dy, dx) for dx in range(-4, 5) for dy in range(-4, 5)), key=apart)
            before, bare = np.roll(first, shift, (0, 1)), (bare[0], bare[1], shift)
        if first is None:
            first, bare = canvas, (pixels, mask, (0, 0))
        solid, pieces, trunk = layers(canvas, kind, before)
        body = np.any(pieces, axis=0) if pieces else np.zeros((H, W), bool)
        age = {'canvas': canvas, 'solid': solid, 'body': body, 'which': np.zeros((H, W), int)}
        for i, piece in reversed(list(enumerate(pieces))):
            age['which'][piece] = i + 1
        if shelves:
            # A shelf is hinged where it meets the trunk's middle, and reaches out from there.
            west, east, wood = trunk
            age['pieces'] = []
            for piece in pieces:
                ys, xs = np.nonzero(piece)
                hx = int(np.clip((west + east) // 2, xs.min(), xs.max()))
                side = 1 if (xs.min() + xs.max()) / 2 >= hx else -1
                if kind.get('hinge') == 'end':
                    side = 1 if (xs.min() + xs.max()) / 2 >= (west + east) / 2 else -1
                    hx = int(xs.min() if side > 0 else xs.max())
                age['pieces'].append({'hinge': [hx, int(round(ys[xs == hx].mean()))], 'side': side,
                                      'reach': int(xs.max() - hx if side > 0 else hx - xs.min()),
                                      'box': [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())]})
            # The trunk goes on a little way behind its shelves, in the bark next to it: a
            # shelf that lifts must not show a hole.
            near = ndi.distance_transform_edt(~wood, return_distances=False, return_indices=True)
            age['under'], age['trunk'] = body & ndi.binary_dilation(wood, iterations=5), canvas[near[0], near[1]]
            age.update(foot=BASE, rim=BASE - 10, axis=W // 2 - 1, radius=10)
        else:
            ys, xs = np.nonzero(body)
            widths = body.sum(1)
            upper = np.arange(H) <= (ys.min() + ys.max()) / 2 if ys.max() - ys.min() > 12 else np.ones(H, bool)
            rim = int(np.nonzero(upper & (widths >= (widths * upper).max() - 1))[0].max())
            across = np.nonzero(body[rim])[0]
            age.update(foot=int(np.nonzero(widths >= min(5, widths.max()))[0].max()), rim=rim,
                       axis=round(float(across[0] + across[-1]) / 2, 1), radius=round(float(across[-1] - across[0] + 1) / 2, 1))
        spots = [[round(left + (x + w / 2) * scale, 2), round(top + (y + h / 2) * scale, 2), round(w * scale / 2, 2), round(h * scale / 2, 2)]
                 for x, y, w, h in eyes]
        age['eyes'] = spots if len(spots) == 2 and all(body[int(e[1]), int(e[0])] for e in spots) else []    # both on the body, or none
        ages.append(written(age, pixels, mask, scale, left, top, bare if kind.get('same') and before is not None else None))

    write(name, ages, shelves, out)


def write(name, ages, shelves, out):
    """The ages as <name>-parts.json, in one palette, and a preview when asked."""
    W, H, BASE = SMALL
    # One palette for every age: the colors that stand for all of them best.
    colors = np.concatenate([a['canvas'][a['solid']][:, :3] for a in ages]).astype(float)
    centers, _ = kmeans2(colors, COLORS, minit='++', seed=7, iter=40)
    centers = centers[np.argsort(centers @ [0.3, 0.59, 0.11])[::-1]]
    # And for the eyes' edges, which lie between pixels when the body glides: each age's
    # own color round its eyes, darkened toward the eye and lightened toward its highlight.
    eye, edges = np.array([23, 17, 15]), []
    for a in ages:
        if a['eyes']:
            near = np.hypot(np.arange(W)[None, :] - np.mean([e[0] for e in a['eyes']]), np.arange(H)[:, None] - a['eyes'][0][1]) < 7 * FINE
            skin = np.median(a['canvas'][near & a['body']][:, :3], axis=0)
            edges += [skin + (eye - skin) * 0.4, skin + (eye - skin) * 0.72, skin + (255 - skin) * 0.5]
    centers = np.concatenate([centers, edges]) if edges else centers
    palette = {LETTERS[i]: '#%02x%02x%02x' % tuple(int(round(v)) for v in c) for i, c in enumerate(centers)}
    palette.update(e='#%02x%02x%02x' % tuple(eye), w='#ffffff')

    parts = {'w': W, 'h': H, 'base': BASE, 'skeleton': 'shelves' if shelves else 'stalk', 'front': 'body' if shelves else 'ground',
             'palette': palette, 'ages': []}
    grids = []
    letters = lambda rgb: np.array(list(LETTERS))[np.argmin(((rgb[..., :3].reshape(-1, 1, 3).astype(float) - centers) ** 2).sum(2), 1).reshape(H, W)]
    rows = lambda keep, letter: [rle(''.join(np.where(keep[y], letter[y], '.')).rstrip('.')) for y in range(H)]
    for a in ages:
        letter = under = letters(a['canvas'])
        ground = a['solid'] & ~a['body']
        if shelves:     # the trunk's own letters where a shelf hides it, and which shelf a body pixel is part of: a for the biggest
            under, ground = np.where(a['under'], letters(a['trunk']), letter), ground | a['under']
            a['shelf'] = rows(a['body'], np.array(list('.abcdefgh'))[a['which']])
        parts['ages'].append({**{k: a[k] for k in ('foot', 'rim', 'axis', 'radius', 'eyes', 'pieces', 'shelf') if k in a},
                              'ground': rows(ground, under), 'body': rows(a['body'], letter)})
        grids.append([''.join(np.where(a['solid'][y], letter[y], '.')) for y in range(H)])
        if out:     # the body alone and the ground alone beside it, to see what will move
            grids.append([''.join(np.where(a['body'][y], letter[y], '.')) for y in range(H)])
            grids.append([''.join(np.where(ground[y], under[y], '.')) for y in range(H)])
    with open(os.path.join(HERE, name + ('@%d' % FINE if FINE > 1 else '') + '-parts.json'), 'w') as f:
        f.write('{\n' + ',\n'.join(
            f' {json.dumps(k)}: ' + ('[\n' + ',\n'.join('  ' + json.dumps(a, separators=(',', ':')) for a in v) + '\n ]' if k == 'ages'
                                     else json.dumps(v, separators=(',', ':'))) for k, v in parts.items()) + '\n}\n')
    if out:
        preview({'w': W, 'h': H, 'palette': palette}, grids, out)
    for i, a in enumerate(parts['ages']):
        print(i + 1, {k: a[k] for k in ('foot', 'rim', 'axis', 'radius', 'pieces') if k in a})


if __name__ == '__main__':
    if len(sys.argv) < 3 or sys.argv[2] not in KINDS:
        sys.exit(__doc__)
    main(*sys.argv[1:4])
