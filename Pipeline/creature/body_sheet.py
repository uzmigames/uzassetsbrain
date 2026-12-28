"""The clay sheet of body_check.py: leg from six sides, hand from six sides, closed fist, each beside a photograph of the same side. On the processor, no Blender.
The drawing of triangles is the one of the mesh pictures of an earlier high."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'Tools/uv-relax-lib'))          # numba with the NumPy it wants
import cv2
import numpy as np
from numba import njit

from body_form import FINGERS, unit

cv2.setNumThreads(4)
LEG = (('leg-front', 0), ('leg-front45', 45), ('leg-outside', 90), ('leg-back45', 135), ('leg-back', 180), ('leg-inside', 270))
HAND = ('hand-back', 'hand-turned', 'hand-thumb', 'hand-palm', 'hand-little', 'hand-tips')
FIST = ('fist-palm', 'fist-front')


@njit(cache=False)
def _draw(q, f, H, W, face, bary, deep):
    for t in range(len(f)):
        a, b, c = q[f[t, 0]], q[f[t, 1]], q[f[t, 2]]
        d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(d) < 1e-14:
            continue
        x0, x1 = max(int(np.ceil(min(a[0], b[0], c[0]) - .5)), 0), min(int(np.floor(max(a[0], b[0], c[0]) - .5)), W - 1)
        y0, y1 = max(int(np.ceil(min(a[1], b[1], c[1]) - .5)), 0), min(int(np.floor(max(a[1], b[1], c[1]) - .5)), H - 1)
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                u = ((b[1] - c[1]) * (x + .5 - c[0]) + (c[0] - b[0]) * (y + .5 - c[1])) / d
                w = ((c[1] - a[1]) * (x + .5 - c[0]) + (a[0] - c[0]) * (y + .5 - c[1])) / d
                if u < -1e-6 or w < -1e-6 or u + w > 1 + 1e-6:
                    continue
                h = u * a[2] + w * b[2] + (1 - u - w) * c[2]
                if h > deep[y, x]:
                    deep[y, x], face[y, x], bary[y, x, 0], bary[y, x, 1] = h, t, u, w


def normals(V, T):
    """Smooth normals over the seams of a UV as well."""
    _, i = np.unique(np.round(V * 1e5).astype(np.int64), axis=0, return_inverse=True)
    i = i.ravel()
    c = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    n = np.stack([sum(np.bincount(i[T[:, k]], c[:, a], i.max() + 1) for k in range(3)) for a in range(3)], 1)
    n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-20)
    return n[i]


def clay(V, T, N, at, out, up, height, size, two=2):
    """One picture, size (width, height) pixels, height in metres, looking against `out`."""
    W, H = size[0] * two, size[1] * two
    out = unit(np.asarray(out, float))
    right = unit(np.cross(up, out))
    up = np.cross(out, right)
    k, d = H / height, V - at
    q = np.stack([W / 2 + d @ right * k, H / 2 - d @ up * k, d @ out], 1)
    face, bary, deep = np.full((H, W), -1, np.int64), np.zeros((H, W, 2)), np.full((H, W), -1e9)
    _draw(q, T, H, W, face, bary, deep)
    on = face >= 0
    im = np.full((H, W, 3), 46.)
    if on.any():
        b = bary[on]
        n = np.einsum('ij,ijk->ik', np.c_[b, 1 - b.sum(1)], N[T[face[on]]])
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        n = np.where((n @ out)[:, None] < 0, -n, n)
        lamp = lambda x, y, z: np.clip(n @ unit(x * right + y * up + z * out), 0, None)
        light = .16 + .62 * lamp(-.55, .75, .55) + .20 * lamp(.8, .1, .6) + .10 * lamp(0, .2, 1) + .10 * (1 - np.abs(n @ out)) ** 3
        flat, shade = np.where(on, deep, deep[on].min()), np.zeros((H, W))
        for r in (3, 9, 27):
            near = cv2.GaussianBlur(np.where(on, flat, 0), (0, 0), r) / np.maximum(cv2.GaussianBlur(on.astype(float), (0, 0), r), 1e-6)
            shade += np.clip((near - flat) * k / r, -.6, .9)
        light = light * (1 - .28 * np.clip(shade[on], -.35, 1.6))
        im[on] = np.clip(light, 0, 1.25)[:, None] ** .8 * np.array([196., 200, 205])
    return cv2.resize(np.clip(im, 0, 255).astype(np.uint8), size, interpolation=cv2.INTER_AREA)


def turn(axis, deg):
    a, c, s = unit(axis), np.cos(np.radians(deg)), np.sin(np.radians(deg))
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) * c + s * K + (1 - c) * np.outer(a, a)


def over_fingers(h, closed, bend=(25, 35), tries=((0, 0, 0), (0, 0, .7), (0, 0, -.7))):
    """How the thumb turns to lie outside over the closed index and middle finger: (rotation of its base, bends of its two joints in degrees, axis of these joints).
    closed: {finger: its four points in the fist}. Lengths, thicknesses and the way the nail looks are the hand's own."""
    from scipy.optimize import least_squares
    t, s = h['fingers']['thumb'], h['size']
    P, up = t['points'], unit(t['up'])
    half = lambda f: float(np.median([r['depth'] for k, r in h['fingers'][f]['rows'].items() if r and k in ('mid2', 'dip', 'pad')]) / 2)          # nearer to the palm a cut through the thumb takes the palm with it
    rt, out = half('thumb'), -h['back']
    hinge = unit(np.cross(P[2] - P[1], up))
    hinge = hinge if np.cross(hinge, P[2] - P[1]) @ up < 0 else -hinge          # bends away from the nail
    seg = [(closed[f][k], closed[f][k + 1], half(f)) for f in ('index', 'middle', 'ring') for k in (0, 1)]
    lie = [closed[f][1] + (closed[f][2] - closed[f][1]) * m + out * (rt + half(f)) for f, m in (('index', .3), ('middle', .5))]

    def pose(x):
        v = np.asarray(x[:3], float)
        a = np.linalg.norm(v)
        R0 = turn(v, np.degrees(a)) if a > 1e-9 else np.eye(3)
        R1 = R0 @ turn(hinge, x[3])
        R2 = R1 @ turn(hinge, x[4])
        q1 = P[0] + R0 @ (P[1] - P[0])
        q2 = q1 + R1 @ (P[2] - P[1])
        return R0, q1, q2, q2 + R2 @ (P[3] - P[2]), R2 @ up

    def cost(x):
        _, q1, q2, q3, nail = pose(x)
        r = list((q2 - lie[0]) / s * 5) + list((q3 - lie[1]) / s * 6) + [1.2 * (1 - nail @ out)]
        for a, b, rf in seg:                       # no finger inside the thumb
            for m in np.linspace(0, 1, 5):
                for p in (q1 + (q2 - q1) * m, q2 + (q3 - q2) * m):
                    d = np.linalg.norm(p - a - np.clip((p - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1) * (b - a))
                    r.append(30 * max(0., rt + rf - d) / s)
        return r + [.15 * np.linalg.norm(x[:3]), .012 * (x[3] - bend[0]), .012 * (x[4] - bend[1])]
    best = min((least_squares(cost, (*v, *bend), bounds=([-2.2] * 3 + [-5, -5], [2.2] * 3 + [65, 80])) for v in tries), key=lambda q: q.cost)
    v = best.x
    return turn(v[:3], np.degrees(np.linalg.norm(v[:3]))), v[3:], hinge


def fist(body, h, bend=(82, 100, 60)):
    """The points with the left hand closed by the model's own weights: the fingers side by side, the thumb outside over them; None without weights."""
    if body.W is None:
        return None
    index = {n: i for i, n in enumerate(body.names)}
    out = np.zeros_like(body.V)
    rest = np.ones(len(body.V))
    closed, thumb = {}, None
    for f in FINGERS + ('thumb',):
        P = h['fingers'][f]['points']
        R, move, now = np.eye(3), np.zeros(3), [P[0]]
        if f == 'thumb':
            thumb = over_fingers(h, closed)
        for k in range(3):
            d = unit(P[k + 1] - P[k])
            if f == 'thumb':
                q = thumb[0] if k == 0 else turn(thumb[2], thumb[1][k - 1])
            else:
                axis = unit(np.cross(h['back'], d)) * -1
                axis = axis if np.cross(axis, d) @ h['back'] < 0 else -axis
                q = turn(axis, bend[k])
                if k == 0:           # a bent finger cannot stay spread: it closes toward its neighbours
                    flat = unit(d - h['back'] * (d @ h['back']))
                    side = np.cross(flat, h['along'])
                    q = turn(axis, bend[0]) @ turn(h['back'], np.degrees(np.arcsin(np.clip(side @ h['back'], -1, 1))) * .8)
            move = R @ P[k] + move - R @ q @ P[k]
            R = R @ q
            now.append(R @ P[k + 1] + move)
            w = body.W[:, index[f'{f}_0{k + 1}_l']]
            on = w > 0
            out[on] += w[on, None] * (body.V[on] @ R.T + move)
            rest -= w
        closed[f] = now
    return out + rest[:, None] * body.V


def words(im, s, at, size=.5, tone=(235, 235, 235)):
    (w, h), low = cv2.getTextSize(s, cv2.FONT_HERSHEY_SIMPLEX, size, 1)
    cv2.rectangle(im, (at[0] - 3, at[1] - h - 3), (at[0] + w + 3, at[1] + low), (20, 20, 20), -1)
    cv2.putText(im, s, at, cv2.FONT_HERSHEY_SIMPLEX, size, tone, 1, cv2.LINE_AA)


def photo(folder, name, size, sex):
    f = next((d / f'{name}{e}' for d in (folder / sex, folder) for e in ('.jpg', '.png') if (d / f'{name}{e}').is_file()), None)
    known = folder / 'sources.json'
    known = json.loads(known.read_text(encoding='utf8')) if known.is_file() else {}
    im = np.full((size[1], size[0], 3), 70, np.uint8)
    if f is None:
        words(im, 'no photograph', (12, size[1] // 2))
        words(im, name, (12, size[1] // 2 + 22))
        return im, False
    p = cv2.imdecode(np.frombuffer(f.read_bytes(), np.uint8), cv2.IMREAD_COLOR)
    k = min(size[0] / p.shape[1], size[1] / p.shape[0])
    p = cv2.resize(p, (max(int(p.shape[1] * k), 1), max(int(p.shape[0] * k), 1)), interpolation=cv2.INTER_AREA)
    y, x = (size[1] - p.shape[0]) // 2, (size[0] - p.shape[1]) // 2
    im[y:y + p.shape[0], x:x + p.shape[1]] = p
    words(im, known.get(f.relative_to(folder).as_posix(), 'source not written down')[:46], (6, size[1] - 8), .36)
    return im, True


def make(leg_body, hand_body, l, h, path, photos, name, sex, report, concept=()):
    """Writes the sheet; returns {view: whether a photograph stood beside it}."""
    a, b, rows, seen = (290, 620), (290, 330), [], {}

    def pair(tags, tiles, size):
        for t, im in zip(tags, tiles):
            words(im, t, (8, 20))
        real = []
        for t in tags:
            im, seen[t] = photo(photos, t, size, sex)
            real.append(im)
        rows.append(cv2.hconcat(list(tiles))), rows.append(cv2.hconcat(real))

    if l:
        N = normals(leg_body.V, leg_body.T)
        H, K, A, _ = l['joints']
        near = np.minimum(*(np.linalg.norm(leg_body.V - p - np.clip((leg_body.V - p) @ (q - p) / ((q - p) @ (q - p)), 0, 1)[:, None] * (q - p), axis=1) for p, q in ((H, K), (K, A - [0, 0, .08]))))
        T = leg_body.T[((near < .24 * l['length']) & (leg_body.V[:, 0] > -.004))[leg_body.T].all(1)]
        mid, tiles = (H + A) / 2 - [0, 0, .01], []
        for _, deg in LEG:
            out = turn([0, 0, 1], deg) @ l['ahead']
            tiles.append(clay(leg_body.V, T, N, mid, out, [0, 0, 1.], l['length'] * 1.28, a))
        pair([t for t, _ in LEG], tiles, a)
    if h:
        V, F = hand_body.V, hand_body.T
        keep = np.linalg.norm(V - h['wrist'] - h['along'] * h['length'] * .5, axis=1) < .72 * h['length']
        T, N, mid = F[keep[F].all(1)], normals(V, F), h['wrist'] + h['along'] * h['length'] * .48
        way = {'hand-back': h['back'], 'hand-turned': h['back'] + h['thumb_side'] * .9, 'hand-thumb': h['thumb_side'], 'hand-palm': -h['back'], 'hand-little': -h['thumb_side'], 'hand-tips': h['along'] * 1.1 + h['back'] * .8}
        up = lambda t: h['back'] if t == 'hand-tips' else h['along']          # noqa: E731
        pair(HAND, [clay(V, T, N, mid, way[t], up(t), h['length'] * 1.32, b) for t in HAND], b)
        P = fist(hand_body, h)
        tags, tiles = list(FIST), []
        if P is not None:
            M = normals(P, F)
            c = h['wrist'] + h['along'] * h['size'] * .75
            for o, u in ((h['back'], h['along']), (h['along'] * 1.2 + h['back'] * .5, h['back']), (h['thumb_side'], h['along']), (-h['back'], h['along'])):
                tiles.append(clay(P, T, M, c, o, u, h['length'] * 1.0, b))
        else:
            tiles = [np.full((b[1], b[0], 3), 46, np.uint8) for _ in range(4)]
            words(tiles[0], 'no weights: no fist', (8, 60))
        for t, im in zip(('fist-back', 'fist-front', 'fist-thumb side', 'fist-palm'), tiles):
            words(im, t, (8, 20))
        real = []
        for t in tags:
            im, seen[t] = photo(photos, t, b, sex)
            real.append(im)
        rows.append(cv2.hconcat(tiles + real))
    for c in concept:
        p = cv2.imdecode(np.frombuffer(c.read_bytes(), np.uint8), cv2.IMREAD_COLOR)
        rows.append(cv2.copyMakeBorder(cv2.resize(p, None, fx=min(1740 / p.shape[1], 700 / p.shape[0]), fy=min(1740 / p.shape[1], 700 / p.shape[0]), interpolation=cv2.INTER_AREA), 0, 0, 0, 0, cv2.BORDER_CONSTANT))
    wide = max(r.shape[1] for r in rows)
    rows = [cv2.copyMakeBorder(r, 0, 4, 0, wide - r.shape[1], cv2.BORDER_CONSTANT, value=(20, 20, 20)) for r in rows]
    bad = [f for f in report['failed'] if '_l:' in f]
    head = np.full((46 + 20 * ((len(bad) + 1) // 2), wide, 3), 20, np.uint8)
    words(head, f"{name}   {'numbers inside' if report['passed'] else str(len(bad)) + ' numbers outside'}   above: the model, below: photograph", (10, 26), .7, (140, 230, 140) if report['passed'] else (110, 130, 255))
    for i, f in enumerate(bad):
        words(head, f[:98], (10 + (i % 2) * wide // 2, 50 + 20 * (i // 2)), .43)
    cv2.imencode('.jpg', cv2.vconcat([head] + rows), [cv2.IMWRITE_JPEG_QUALITY, 88])[1].tofile(str(path))
    return seen
