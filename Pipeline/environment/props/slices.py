"""Cuts through high, middle mesh and low of a piece, one row each: to see whether two walls that belong apart grew together, or a hollow was filled.
    PROPS_HOME=<biome> python slices.py OUT.png NAME AXIS(0 x, 1 y, 2 z) at,at,... [half width in metres] [middle of the picture: a,b]"""
import sys

import numpy as np
from PIL import Image, ImageDraw

from prop_home import HOME

out, name, ax = sys.argv[1], sys.argv[2], int(sys.argv[3])
at = [float(x) for x in sys.argv[4].split(',')]
half = float(sys.argv[5]) if len(sys.argv) > 5 else .15
mid = [float(x) for x in sys.argv[6].split(',')] if len(sys.argv) > 6 else None
hi, mi, lo = (np.load(HOME / f'Props/{name}/Project/{n}.npz') for n in ('high', 'mid', 'packed'))
S = {'high': (hi['v'], hi['f']), 'mid': (mi['co'], mi['tri']), 'low': (lo['co'], lo['tri'])}
W, e = 440, [i for i in range(3) if i != ax]
o = Image.new('RGB', (W * len(at), W * 3), 'white')
d = ImageDraw.Draw(o)
for c, y in enumerate(at):
    for r, (k, (v, f)) in enumerate(S.items()):
        s = v[f][:, :, ax] - y
        m = (s.min(1) < 0) & (s.max(1) > 0)
        T, Q = v[f[m]], s[m]
        if r == 0:
            z = np.median(T.reshape(-1, 3)[:, e], 0) if mid is None and len(T) else np.array(mid or (0, 0))
        for a, b in zip(T, Q):
            p = [a[i] + (a[j] - a[i]) * b[i] / (b[i] - b[j]) for i, j in ((0, 1), (1, 2), (2, 0)) if b[i] * b[j] < 0]
            if len(p) == 2:
                d.line([tuple(W * np.array([c + .5, r + .5]) + (q[e] - z) * [1, -1] * W / 2 / half) for q in p], fill='black' if r < 2 else 'red')
        d.text((c * W + 6, r * W + 6), f'{k} at {y}', fill='blue')
o.save(out)
print('SLICES', out)
