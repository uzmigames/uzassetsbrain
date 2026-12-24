"""The substances the function rules() of the biome gives, and the way of its wood and straw, drawn on the high without writing anything: a trial of seconds before areas.py itself.
    PROPS_HOME=<biome> PYTHONPATH=Tools/uv-relax-lib python rule_view.py OUT.jpg NAME az[,el] ...      upper row: substances (black: left to the picture); lower row: colour = direction, stripes run along it"""
import sys

import cv2
import numpy as np

from prop_home import HOME, TABLES
import paint
import prop_id
from prop_look import colour, raster

out, name = sys.argv[1:3]
q = np.load(HOME / f'Project/kit/raw/{name}.npz')
v, f, n, mats = q['v'].astype(float), q['f'].astype(np.int64), q['n'].astype(float), [str(m) for m in q['mats']]
S = getattr(TABLES, 'rules', prop_id.rules)(name, v, f, n, q['lab'].astype(int), mats)
way = paint.Piece(v, f, n, q['cav'], q['edge'], q['lab'], mats, q['region'], name).way
shown = np.array([colour(m) for m in mats] + [(0, 0, 0)], float)[S]
grain = np.abs(way) * 200 + 40
u = np.cross(way, n)
u /= np.maximum(np.linalg.norm(u, axis=1, keepdims=True), 1e-9)
grain[(np.floor((v * u).sum(1) / .012) % 2) > 0] *= .55
rows = [[], []]
for a in sys.argv[3:] or ['-35,20', '145,20']:
    az, el = (list(map(float, a.split(','))) + [0.])[:2]
    a, e, W = np.radians(az), np.radians(el), 1100
    fw = -np.array([np.sin(a) * np.cos(e), -np.cos(a) * np.cos(e), np.sin(e)])
    r = np.array([np.cos(a), np.sin(a), 0])
    p = np.stack([v @ r, v @ np.cross(r, fw), v @ fw], 1)
    lo, hi = p[:, :2].min(0), p[:, :2].max(0)
    c, x = (lo + hi) / 2, (hi - lo).max() * 1.04
    fi, _ = raster(np.stack([((p[:, 0] - c[0]) / x + .5) * W, (.5 - (p[:, 1] - c[1]) / x) * W, p[:, 2]], 1), f, W)
    k = fi >= 0
    shade = .55 + .45 * np.clip(n[f[fi[k], 0]] @ (-fw * .7 + [0, 0, .6]), 0, 1)
    for row, col in zip(rows, (shown, grain)):
        im = np.full((W, W, 3), 70, np.uint8)
        im[k] = np.clip(col[f[fi[k], 0]] * shade[:, None], 0, 255)
        row.append(im)
cv2.imwrite(out, np.vstack([np.hstack(r) for r in rows])[:, :, ::-1])
print('RULES', out)
