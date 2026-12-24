"""A piece drawn straight from one side with a grid in metres over it, its substances in colour: to read where a pole or a border runs, for areas.py.
    PROPS_HOME=<biome> PYTHONPATH=Tools/uv-relax-lib python grid_view.py OUT.jpg NAME "az,el[,axis<value ...]" ["az,el ..."] [--size=1100] [--ext=metres]
Views as in prop_look.py (0 = from the front, 90 = from +X). `x<.3` or `y>0` after the angles leaves out what does not fulfil it. The numbers on top are metres to the right of the origin in that view, at the
left metres up in it."""
import re
import sys

import cv2
import numpy as np

from prop_home import HOME
from prop_look import colour, light, raster


def camera(az, el):
    a, e = np.radians(az), np.radians(el)
    fwd = -np.array([np.sin(a) * np.cos(e), -np.cos(a) * np.cos(e), np.sin(e)])
    right = np.cross(fwd, [0, 0, 1.]) if abs(el) < 89.9 else np.array([1., 0, 0])
    right /= np.linalg.norm(right)
    return fwd, right, np.cross(right, fwd)


def load(name):
    q = np.load(HOME / f'Project/kit/raw/{name}.npz')
    return q['v'].astype(float), q['f'].astype(np.int64), q['n'].astype(float), q['lab'], [str(m) for m in q['mats']]


def kept(c, tests):
    ok = np.ones(len(c), bool)
    for axis, sign, value in tests:
        x = c[:, 'xyz'.index(axis)]
        ok &= x < float(value) if sign == '<' else x > float(value)
    return ok


def draw(name, view, S=1100, ext=0., lab=None):
    v, f, n, own, mats = load(name)
    lab = own if lab is None else lab
    az, el, *_ = re.split(r'[,\s]+', view)
    tests = re.findall(r'([xyz])([<>])(-?[\d.]+)', view)
    fwd, right, up = camera(float(az), float(el))
    g = f[kept(v[f].mean(1), tests)]
    q = v[np.unique(g)]
    u, w = q @ right, q @ up
    ext = ext or 1.08 * max(np.ptp(u), np.ptp(w))
    cu, cw = (u.min() + u.max()) / 2, (w.min() + w.max()) / 2
    fi, bc = raster(np.stack([((v @ right - cu) / ext + .5) * S, (.5 - (v @ up - cw) / ext) * S, v @ fwd], 1), g, S)
    on = fi >= 0
    t = g[fi[on]]
    N = (n[t] * bc[on][:, :, None]).sum(1)
    im = np.full((S, S, 3), .74)
    im[on] = np.array([colour(m) for m in mats])[np.sort(lab[t], 1)[:, 1]] / 255 * light(N, fwd, right, up)[:, None]
    im = (np.clip(im, 0, 1) * 255).astype(np.uint8)[..., ::-1].copy()
    step = next(s for s in (.05, .1, .2, .5, 1.) if ext / s < 20)
    for k in range(int(np.ceil((cu - ext / 2) / step)), int((cu + ext / 2) / step) + 1):
        x = int(((k * step - cu) / ext + .5) * S)
        cv2.line(im, (x, 0), (x, S), (40, 40, 40) if k == 0 else (110, 90, 60), 1)
        cv2.putText(im, f'{k * step:.2f}'.rstrip('0').rstrip('.'), (x + 2, 12), cv2.FONT_HERSHEY_SIMPLEX, .42, (0, 0, 170), 1, cv2.LINE_AA)
    for k in range(int(np.ceil((cw - ext / 2) / step)), int((cw + ext / 2) / step) + 1):
        y = int((.5 - (k * step - cw) / ext) * S)
        cv2.line(im, (0, y), (S, y), (40, 40, 40) if k == 0 else (110, 90, 60), 1)
        cv2.putText(im, f'{k * step:.2f}'.rstrip('0').rstrip('.'), (2, y - 2), cv2.FONT_HERSHEY_SIMPLEX, .42, (0, 0, 170), 1, cv2.LINE_AA)
    cv2.putText(im, f'{name}  {view}', (40, S - 10), cv2.FONT_HERSHEY_SIMPLEX, .5, (0, 0, 170), 1, cv2.LINE_AA)
    return im


if __name__ == '__main__':
    opt = dict(a[2:].split('=') for a in sys.argv[1:] if a.startswith('--'))
    out, name, *views = [a for a in sys.argv[1:] if not a.startswith('--')]
    ims = [draw(name, w, int(opt.get('size', 1100)), float(opt.get('ext', 0))) for w in views]
    cv2.imwrite(out, np.hstack(ims), [1, 88])
    print('GRID', out, load(name)[4])
