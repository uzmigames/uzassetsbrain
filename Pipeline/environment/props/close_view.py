"""The high itself, grey, a box of it from one side with a grid in metres: to read where a hoop, a plate or a rope ends, for areas.py (grid_view.py shows the whole piece with its substances).
    PROPS_HOME=<biome> PYTHONPATH=Tools/uv-relax-lib python close_view.py OUT.jpg NAME "az,x0,x1,z0,z1[,d0,d1]" ...      metres to the right and up in that view, d = depth away from the eye"""
import sys

import cv2
import numpy as np

from prop_home import HOME
from prop_look import raster

S = 1200


def draw(v, t, view):
    az, x0, x1, z0, z1, *d = map(float, view.split(','))
    d, a = d or [-9, 9], np.radians(az)
    r, fw = np.array([np.cos(a), np.sin(a), 0]), np.array([-np.sin(a), np.cos(a), 0])
    q = np.stack([v @ r, v[:, 2], v @ fw], 1)
    k = (q[:, 0] > x0) & (q[:, 0] < x1) & (q[:, 1] > z0) & (q[:, 1] < z1) & (q[:, 2] > d[0]) & (q[:, 2] < d[1])
    g, m = t[k[t].all(1)], max(x1 - x0, z1 - z0)
    X, Y = lambda x: (x - x0) / m * S, lambda y: (z1 - y) / m * S                                               # noqa: E731
    n = np.cross(v[g[:, 1]] - v[g[:, 0]], v[g[:, 2]] - v[g[:, 0]])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    fi, _ = raster(np.stack([X(q[:, 0]), Y(q[:, 1]), q[:, 2]], 1), g, S)
    L = np.clip(n @ (-fw * .6 + np.array([0, 0, 1]) * .5 - r * .45), 0, 1)
    im, k = np.full((S, S, 3), 60, np.uint8), fi >= 0
    im[k] = (50 + 185 * L)[fi[k], None]
    s = .05 if m < 1.2 else .1
    for i in np.arange(np.ceil(x0 / s), x1 / s):
        x = int(X(i * s))
        cv2.line(im, (x, 0), (x, S), (120, 90, 40), 1)
        cv2.putText(im, f'{i * s:.2f}', (x + 2, 12), 0, .42, (60, 220, 255), 1)
    for i in np.arange(np.ceil(z0 / s), z1 / s):
        y = int(Y(i * s))
        cv2.line(im, (0, y), (S, y), (120, 90, 40), 1)
        cv2.putText(im, f'{i * s:.2f}', (2, y - 3), 0, .42, (60, 220, 255), 1)
    return im


if __name__ == '__main__':
    out, name, *views = sys.argv[1:]
    z = np.load(HOME / f'Props/{name}/Project/high.npz')
    cv2.imwrite(out, np.hstack([draw(z['v'].astype(float), z['f'].astype(np.int64), w) for w in views]))
    print('CLOSE', out)
