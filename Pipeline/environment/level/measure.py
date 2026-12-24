"""Brightness of pictures of a game, 0-255, the interface left out:   python measure.py PICTURE.png ...
Percentiles of the whole picture, then the median of five rings from the hero (centre) to the edge of the screen, saturation and colour of the middle tones.
For a dark dungeon, measured on published pictures of dark action RPGs: median 12-25, darkest twentieth 1-4, brightest twentieth 41-84, rings from 45-69 at the hero down to 5-14 at the edge."""
import sys
from pathlib import Path

import numpy as np
from PIL import Image


def stat(im, name):
    a = np.asarray(im.convert('RGB').resize((600, 338)), float) / 255
    a = a[int(338 * .09):int(338 * .80)]
    Y = a @ [.2126, .7152, .0722]
    h, w = Y.shape
    yy, xx = np.mgrid[:h, :w]
    r = np.hypot((xx - 300) / 300, (yy - (169 - 30)) / 300)
    ring = [(0, .2), (.2, .4), (.4, .6), (.6, .8), (.8, 1.05)]
    mx, mn = a.max(2), a.min(2)
    sat = np.where(mx > .04, (mx - mn) / np.maximum(mx, 1e-3), 0)
    mid = (Y > .06) & (Y < .6)
    c = np.median(a[mid], 0) if mid.any() else [0] * 3
    print(f'{name:14s} pct5/25/50/75/95/99 ' + ' '.join(f'{v * 255:4.0f}' for v in np.percentile(Y, [5, 25, 50, 75, 95, 99])) + '  rings '
          + ' '.join(f'{np.median(Y[(r >= p) & (r < q)]) * 255:4.0f}' for p, q in ring) + f'  sat {np.median(sat[mid]) if mid.any() else 0:.2f} mid rgb ' + ' '.join(f'{v * 255:3.0f}' for v in c))


if __name__ == '__main__':
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    for f in sys.argv[1:]:
        stat(Image.open(f), Path(f).name[:14])
