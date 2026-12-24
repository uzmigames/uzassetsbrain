"""The colours a piece will get, laid on its high beside its picture, before any bake: a mistake of substance or tone costs seconds here.
    PROPS_HOME=<biome> PYTHONPATH=Tools/uv-relax-lib python try_paint.py OUT.jpg Name ... [-c COLUMNS] [-s SIZE]
Left the picture, then the piece from its two sides. Photograph and flat colours are laid as prop_paint.py lays them, but on the 420,000 triangles of kit/raw and not on the texels of a sheet:
the finest grain is missing. A check, never a delivery picture."""
import sys
from concurrent.futures import ProcessPoolExecutor

import cv2
import numpy as np

from prop_home import HOME, swatches
import paint
import prop_look as L
import prop_paint as U
import props

VIEWS = ((-35, 18), (145, 18))


def ground(v, n, file, cm):
    """The colour of the swatch on every point, from three sides."""
    im = cv2.cvtColor(cv2.imread(str(swatches(file))), cv2.COLOR_BGR2RGB).astype(np.float32)
    im = cv2.resize(im, (512, 512), interpolation=cv2.INTER_AREA)
    w = np.abs(n) ** 4
    w /= np.maximum(w.sum(1, keepdims=True), 1e-9)
    at = lambda a, b: im[(-v[:, b] * 51200 / cm).astype(int) % 512, (v[:, a] * 51200 / cm).astype(int) % 512]
    return (at(1, 2) * w[:, :1] + at(0, 2) * w[:, 1:2] + at(0, 1) * w[:, 2:]) / 255


def colours(name):
    q = np.load(HOME / f'Project/kit/raw/{name}.npz')
    mats, v, n = [str(x) for x in q['mats']], q['v'].astype(float), q['n'].astype(float)
    Q = paint.Piece(v, q['f'].astype(np.int64), n, q['cav'], q['edge'], q['lab'], mats, q['region'], name)
    options = props.how(name)
    C, seen = np.full((len(v), 3), .5), {}
    for i, m in enumerate(mats):
        on = np.nonzero(Q.lab == i)[0]
        if not len(on):
            continue
        steps, keep = U.Steps(), paint.mix
        paint.mix = steps
        try:
            paint.MATERIAL[m](Q, **options.get(m, {}))
        finally:
            paint.mix = keep
        cm, first, later = U.SKIN[m][:3]
        file = options.get('swatch', {}).get(m, U.PHOTO.get(m, m))
        c = ground(v[on], n[on], f'{file}_tile.png', cm * options.get('tile', 1.))
        for j, (colour, t) in enumerate(steps):
            k = np.ones(len(on)) if t is None else np.broadcast_to(t, (len(v),))[on]
            k = (np.clip(k, 0, 1) * (first if j < 2 else later))[:, None]
            c = c * (1 - k) + np.asarray(colour) * k
        C[on] = c
        seen[m] = round(len(on) / len(v), 3)
    return v, q['f'].astype(np.int64), n, C, seen


def row(a):
    name, S = a
    v, f, n, C, seen = colours(name)
    photo = cv2.imread(str(HOME / f'Concept/Props/{name}.png'))
    k = S / max(photo.shape[:2])
    photo = cv2.resize(photo, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    out = np.full((S, S, 3), photo[2, 2], np.uint8)
    y, x = (S - photo.shape[0]) // 2, (S - photo.shape[1]) // 2
    out[y:y + photo.shape[0], x:x + photo.shape[1]] = photo
    out = [out]
    for az, el in VIEWS:
        fi, bc, fwd, right, up = L.view(v, f, az, el, 2 * S)
        on = fi >= 0
        t, b = f[fi[on]], bc[on][:, :, None]
        N = (n[t] * b).sum(1)
        N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
        im = np.full((2 * S, 2 * S, 3), .74)
        im[on] = np.clip((C[t] * b).sum(1), 0, 1) ** 2.2 * np.clip(L.light(N, fwd, right, up), 0, 1.4)[:, None]
        im[on] = np.clip(im[on] * 1.25, 0, 1) ** (1 / 2.2)
        out.append(cv2.resize((im[..., ::-1] * 255).astype(np.uint8), (S, S), interpolation=cv2.INTER_AREA))
    out = np.hstack(out)
    cv2.putText(out, f'{name}  ' + '  '.join(f'{m} {p:.0%}' for m, p in seen.items()), (6, 18), cv2.FONT_HERSHEY_SIMPLEX, .5, (0, 0, 200), 1, cv2.LINE_AA)
    return out


if __name__ == '__main__':
    a, opt = sys.argv[1:], {'-c': 2, '-s': 360}
    for k in opt:
        if k in a:
            i = a.index(k)
            opt[k] = int(a[i + 1])
            del a[i:i + 2]
    with ProcessPoolExecutor(3) as ex:
        P = list(ex.map(row, [(n, opt['-s']) for n in a[1:]]))
    while len(P) % opt['-c']:
        P.append(np.full_like(P[0], 60))
    cv2.imwrite(a[0], np.vstack([np.hstack(P[i:i + opt['-c']]) for i in range(0, len(P), opt['-c'])]), [1, 88])
    print('LOOK', a[0])
