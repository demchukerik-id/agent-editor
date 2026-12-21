#!/usr/bin/env python3
"""Build "Agent Mascots": a color font (COLRv0) with every pinned-buddy mascot in every pin color as
two characters in Supplementary Private Use Area-B, so a mascot can sit in plain text (a tmux-bridge
message header) and a terminal that has the font draws it in color.

usage: mascot_font.py SPRITES_TS OUT_DIR
writes OUT_DIR/AgentMascots.ttf and OUT_DIR/map.json ({"<mascot> <#COLOR>": "<two chars>"}).
Code points are stable: base + (mascot index * 16 + color index) * 2 (+1 for the right half).
"""
import json, os, re, sys
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.colorLib.builder import buildCOLR, buildCPAL

BASE = 0x100000           # Supplementary Private Use Area-B: Nerd Fonts use area A (U+F0000 on)
# Order fixes the code points: append new mascots or colors, never reorder.
MASCOT_ORDER = ['morel', 'inkcap', 'puff', 'chanty', 'enoki', 'deathcap', 'parasol', 'chicken', 'sakura']
EM, CELL = 1000, 550          # a terminal cell is about 0.55 em wide (Consolas, Cascadia)
PX_W, PX_H = 64, 128          # one sprite pixel is 1 wide and 2 tall, as in the half-block art
BLEED = 60                    # units the left half reaches into the right cell
BOTTOM = -130                 # sprite's lowest row sits a little under the baseline


def load(sprites_ts):
    text = open(sprites_ts, encoding='utf-8').read()
    colors = re.findall(r"^  (\w+): '(#[0-9A-Fa-f]{6})',", text.split('export const COLORS')[1].split('}')[0], re.M)
    sprites = {}
    for m in re.finditer(r"\n  (\w+): \{\n(.*?)\n    anims:", text, re.S):
        body = m.group(2)
        rows = re.findall(r"'([.bdlkwz]+)'", body.split('eyes:')[0])
        eyes = re.search(r'eyes: (\[\[.*?\]\])', body)
        if rows and eyes:
            sprites[m.group(1)] = (rows, json.loads(eyes.group(1)))
    return colors, sprites


def shade(hex_color, amount):  # same as sprites.ts / sessions.py
    n = int(hex_color[1:], 16)
    mix = lambda c: round(c * (1 + amount) if amount < 0 else c + (255 - c) * amount)
    return '#%02x%02x%02x' % (mix((n >> 16) & 255), mix((n >> 8) & 255), mix(n & 255))


def pixels(rows, eyes, color):
    pal = {'b': shade(color, 0), 'd': shade(color, -0.35), 'l': shade(color, 0.45), 'k': shade(color, -0.8), 'w': '#cbbba6'}
    grid = [[pal.get(ch) for ch in row] for row in rows]
    for x, y in eyes:
        if 0 <= y < len(grid) and 0 <= x < len(grid[y]):
            grid[y][x] = '#000000'
    # crop empty rows and columns, as the sessions view does
    grid = [r for r in grid if any(r)]
    cols = [x for x in range(max(map(len, grid))) if any(x < len(r) and r[x] for r in grid)]
    return [[r[x] if x < len(r) else None for x in range(cols[0], cols[-1] + 1)] for r in grid]


def rect_glyph(rects):
    pen = TTGlyphPen(None)
    for x0, y0, x1, y1 in rects:      # clockwise outer contour
        pen.moveTo((x0, y0)); pen.lineTo((x0, y1)); pen.lineTo((x1, y1)); pen.lineTo((x1, y0)); pen.closePath()
    return pen.glyph()


def main(sprites_ts, out_dir):
    colors, sprites = load(sprites_ts)
    assert len(colors) <= 16, 'code points leave room for 16 colors per mascot'
    order = [m for m in MASCOT_ORDER if m in sprites] + sorted(m for m in sprites if m not in MASCOT_ORDER)
    glyphs, cmap, layers, palette, mapping = {}, {}, {}, [], {}
    for mi, mascot in enumerate(order):
        rows, eyes = sprites[mascot]
        for ci, (cname, chex) in enumerate(colors):
            grid = pixels(rows, eyes, chex)
            w, h = len(grid[0]), len(grid)
            x_off = (2 * CELL - w * PX_W) // 2
            cp = BASE + (mi * 16 + ci) * 2
            for half in (0, 1):
                base = f'{mascot}.{cname}.{half}'
                by_color = {}
                for y, row in enumerate(grid):
                    for x, c in enumerate(row):
                        if not c:
                            continue
                        gx = x_off + x * PX_W - half * CELL
                        if gx + PX_W <= 0 or gx >= CELL:
                            continue          # pixel belongs to the other half
                        x0, x1 = max(gx, 0), min(gx + PX_W, CELL)
                        # The left half reaches BLEED into the right cell: a terminal rounds its cell
                        # width to whole pixels, so halves drawn edge to edge can leave a hairline gap.
                        if half == 0 and x1 == CELL:
                            x1 += BLEED
                        y1 = BOTTOM + (h - y) * PX_H
                        by_color.setdefault(c.lower(), []).append((x0, y1 - PX_H, x1, y1))
                # The base glyph is the silhouette: a renderer without color draws it, and Chrome takes
                # the glyph's bounds from it (an empty base glyph clipped the halves at the seam).
                glyphs[base] = rect_glyph([r for rects in by_color.values() for r in rects])
                lay = []
                for c, rects in sorted(by_color.items()):
                    if c not in palette:
                        palette.append(c)
                    name = f'{base}.{c[1:]}'
                    glyphs[name] = rect_glyph(rects)
                    lay.append((name, palette.index(c)))
                layers[base] = lay
                cmap[cp + half] = base
            mapping[f'{mascot} {chex.upper()}'] = chr(cp) + chr(cp + 1)

    order_names = ['.notdef', 'space'] + list(glyphs)
    fb = FontBuilder(EM, isTTF=True)
    fb.setupGlyphOrder(order_names)
    fb.setupCharacterMap({0x20: 'space', **cmap})
    fb.setupGlyf({'.notdef': rect_glyph([]), 'space': rect_glyph([]), **glyphs})
    # left side bearing = the glyph's xMin, or renderers shift the drawing onto the origin
    glyf = fb.font['glyf']
    fb.setupHorizontalMetrics({n: (CELL, getattr(glyf[n], 'xMin', 0)) for n in order_names})
    fb.setupHorizontalHeader(ascent=800, descent=-200)
    # Windows' GDI loader refuses a font without full and PostScript names, Regular flags and a code page.
    fb.setupNameTable({'familyName': 'Agent Mascots', 'styleName': 'Regular', 'fullName': 'Agent Mascots',
                       'psName': 'AgentMascots-Regular', 'uniqueFontIdentifier': 'AgentMascots-Regular-1.0',
                       'version': 'Version 1.000'})
    fb.setupOS2(sTypoAscender=800, sTypoDescender=-200, sTypoLineGap=0, usWinAscent=800, usWinDescent=200,
                fsSelection=0x40, achVendID='NONE', ulCodePageRange1=1, ulUnicodeRange1=1,
                ulUnicodeRange3=1 << (90 - 64))   # bit 90: Supplementary Private Use Area-B
    fb.font['head'].macStyle = 0
    fb.setupPost()
    fb.font['COLR'] = buildCOLR(layers, version=0)
    fb.font['CPAL'] = buildCPAL([[tuple(int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)) + (1.0,) for c in palette]])
    os.makedirs(out_dir, exist_ok=True)
    fb.save(os.path.join(out_dir, 'AgentMascots.ttf'))
    json.dump(mapping, open(os.path.join(out_dir, 'map.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    print(f'{len(mapping)} mascots, {len(glyphs)} glyphs, {len(palette)} colors -> {out_dir}')


if __name__ == '__main__':
    main(*sys.argv[1:3])
