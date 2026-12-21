"""Find faint vertical bands: columns whose per-column median brightness (letters cancel) is >= 6 levels above a
31-px moving average for 3-12 consecutive columns. usage: python strips.py shot.png [y0 y1]"""
import sys, numpy as np
from PIL import Image
a = np.asarray(Image.open(sys.argv[1]).convert('L')).astype(float)
y0, y1 = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else (40, a.shape[0] // 5)
m = np.median(a[y0:y1], 0); d = m - np.convolve(m, np.ones(31) / 31, mode='same')
bands, x = [], 16
while x < len(d) - 16:
    if d[x] >= 6:
        s = x
        while x < len(d) - 16 and d[x] >= 6: x += 1
        if 3 <= x - s <= 12: bands.append((s, x - 1, round(float(d[s:x].mean()), 1)))
    x += 1
print('bands (x0, x1, excess levels):', bands)
