"""Single leaves, flowers and blades cut out of their photographs (Environments/<Biome>/Concept/Plants/, pictures.py there), ready to be laid on a twig.
A part: rgb (float 0-1, sRGB, its own colour carried on past the rim so that no ground shows in small mips), a (cut-out 0-1), relief (tangent-space x, y of its veins), foot (pixel of the stalk's end)."""
import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from scipy import ndimage

KEY = {'blue': 2, 'green': 1}


@dataclass
class Part:
    rgb: np.ndarray
    a: np.ndarray
    relief: np.ndarray
    foot: tuple

    @property
    def tall(self):
        return self.a.shape[0]


def bleed(rgb, a, least=.6):
    """The colour of the nearest pixel that is wholly the plant's, everywhere outside it."""
    at = ndimage.distance_transform_edt(a < least, return_distances=False, return_indices=True)
    return rgb[at[0], at[1]]


def cut(im, key):
    """rgb and alpha of a photograph on a plain blue or green ground: the ground's own channel over the higher of the two others says how much ground is seen."""
    k = KEY[key]
    rgb = im.astype(np.float32) / 255
    over = rgb[..., k] - np.max(rgb[..., [c for c in range(3) if c != k]], -1)
    edge = np.concatenate([over[:6].ravel(), over[-6:].ravel(), over[:, :6].ravel(), over[:, -6:].ravel()])
    a = np.clip((1 - over / np.median(edge) - .12) / .76, 0, 1)
    ground = np.median(rgb[a < .02], 0)
    clean = np.clip((rgb - (1 - a[..., None]) * ground) / np.maximum(a[..., None], .25), 0, 1)
    others = np.max(clean[..., [c for c in range(3) if c != k]], -1)
    clean[..., k] = np.where(a < .98, np.minimum(clean[..., k], others), clean[..., k])
    return clean, a


def veins(rgb, a, depth):
    """x, y of the normal: the pale veins lie in grooves, the flesh between them is swollen. Read from the brightness against its surroundings."""
    grey = cv2.GaussianBlur(rgb @ np.array([.3, .59, .11], np.float32), (0, 0), .8)
    fine = grey - cv2.GaussianBlur(grey, (0, 0), 7)
    h = -np.clip(fine, -.10, .10) * a * depth
    return np.stack([-cv2.Sobel(h, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(h, cv2.CV_32F, 0, 1, ksize=3)], -1)      # y up


@lru_cache(None)
def load(folder, name, depth=5.):
    """The parts of one picture in the order of its grid, row by row."""
    folder = Path(folder)
    book = json.loads((folder / 'pictures.json').read_text(encoding='utf8'))[name]
    im = cv2.imread(str(folder / f'{name}.png'))[..., ::-1]
    (cols, rows), (h, w) = book['grid'], im.shape[:2]
    rgb, a = cut(im, book['key'])
    label, n = ndimage.label(a > .3)
    size = ndimage.sum_labels(np.ones_like(a), label, range(1, n + 1))
    mid = np.array(ndimage.center_of_mass(a > .3, label, range(1, n + 1)))
    cell = (mid[:, 0] * rows / h).astype(int) * cols + (mid[:, 1] * cols / w).astype(int)
    out = []
    for i in range(cols * rows):
        mine = np.flatnonzero((cell == i) & (size > 25))
        keep = np.isin(label, mine + 1)
        y, x = np.nonzero(keep)
        box = slice(max(y.min() - 3, 0), y.max() + 4), slice(max(x.min() - 3, 0), x.max() + 4)
        own = a[box] * (ndimage.binary_dilation(keep, iterations=2)[box])
        whole = bleed(rgb[box], own)
        low = np.flatnonzero(own[-14:].max(0) > .5)
        out.append(Part(whole.astype(np.float32), own.astype(np.float32), veins(whole, own, depth), (float(low.mean()) if len(low) else own.shape[1] / 2, own.shape[0] - 4.)))
    return out
