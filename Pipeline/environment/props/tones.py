"""The tones of every substance on every picture -> Project/tones.json: dark, middle and light (sRGB 0-255). Values only: where a tone lies on the piece is decided by the paint, never by the picture.
    PROPS_HOME=<biome> python tones.py [Name ...]
A substance that is small on the picture, or that the map of colours mixes with shade and bindings, has its tones read by hand: table TONES of the biome, {piece: {substance: [[r, g, b], [..], [..]]}}. They
win over what is measured here."""
import json
import sys

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

from prop_home import HOME
from props import P
from props_id import INK

PICS = HOME / 'Concept/Props'


def pixels(name, few=60):
    """The pixels of every substance on the picture of the piece."""
    mats = P[name][5].split()
    a = np.asarray(Image.open(PICS / f'{name}.png').convert('RGB')).astype(float)
    ground = np.median(np.r_[a[:8].reshape(-1, 3), a[-8:].reshape(-1, 3)], 0)
    grey = a.mean(-1)                                                           # the ground and the shadow on it are smooth and as grey as the ground; seen between legs and spokes they would make a table or a
    rough = np.sqrt(np.maximum(ndi.uniform_filter(grey ** 2, 7) - ndi.uniform_filter(grey, 7) ** 2, 0)) > 3.5      # wheel pale
    warm = np.abs((a - grey[..., None]) - (ground - ground.mean())).sum(-1) > 14
    body = ndi.binary_opening(ndi.binary_closing(rough | warm, iterations=2) & (np.abs(a - ground).sum(-1) > 40), iterations=3)
    f = PICS / f'{name}-ID.png'
    if len(mats) > 1 and f.is_file():                                           # a small second substance without a colour map has its tones read by hand (TONES)
        b = np.asarray(Image.open(f).convert('RGB').resize((a.shape[1], a.shape[0]), Image.NEAREST)).astype(int)
        i = np.stack([np.abs(b - np.array(INK[m])).sum(-1) for m in mats] + [np.abs(b - 128).sum(-1)], -1).argmin(-1)
        body = i < len(mats)                                                     # the colour map knows where the piece is; by brightness, cream plaster is taken for the light ground
    else:
        i = np.zeros(a.shape[:2], int)
    body = ndi.binary_erosion(body, iterations=3)
    out = {}
    for k, m in enumerate(mats):
        on = ndi.binary_erosion(i == k, iterations=1) & body
        if on.sum() < 200:
            on = (i == k) & body
        if on.sum() < few:
            print('  ', name, 'has no', m)
            continue
        out[m] = a[on]
    return out


def tones(name):
    out = {}
    for m, q in pixels(name).items():
        grey = q @ [.299, .587, .114]
        cut = np.percentile(grey, (6, 24, 42, 58, 78, 95))
        out[m] = [[int(round(x)) for x in np.median(q[(grey >= lo) & (grey <= hi)], 0)] for lo, hi in ((cut[0], cut[1]), (cut[2], cut[3]), (cut[4], cut[5]))]
    return out


if __name__ == '__main__':
    f = HOME / 'Project/tones.json'
    T = json.loads(f.read_text()) if f.exists() else {}
    for n in sys.argv[1:] or [n for n in P if (PICS / f'{n}.png').exists()]:
        if ' ' in P[n][5] and not (PICS / f'{n}-ID.png').exists():
            print('no ID yet', n)
            continue
        T[n] = tones(n)
    f.write_text(json.dumps(T, indent=0))
    for m in sorted({m for t in T.values() for m in t}):
        rows = [np.array(t[m]) for t in T.values() if m in t]
        if rows:
            print(f'{m:8}', len(rows), *[tuple(int(x) for x in np.median(rows, 0)[k]) for k in range(3)])
