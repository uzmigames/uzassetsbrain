"""The blocks of an open map as meshes.     LEVEL_HOME=<Environments/Name> Tools/mesh-venv/Scripts/python.exe Pipeline/environment/level/openmap/blocks_kit.py [name-prefix ...]
Writes Project/level/base/SM_*.npz (v, f, n and c = cavity, worn edge, tone): metres, origin in the middle of the block at the height of its lower ground. One kit serves every map of the same rock.
Where two blocks meet, every cliff has the same profile, course by course of 4 m: any piece fits beside, over and under any other. What a piece has of its own lies further in.
  Cliff4, Cliff12  _S44A ... _I66B  straight, corner outwards, corner inwards; the two numbers are where the edge crosses the sides (blocks.py line_of), the letter is another rock of the same shape
  Scree            _S44 ...        the foot of a cliff
  Floor8 ... Floor64  _A _B        flat ground, nothing in it higher than a hand
  Ramp_Fan1A ... Ramp_Great6R      natural slopes one to six steps up (ramps.py); origin at the middle of the upper edge, at the height of the lower ground, they go down towards -Y
  Water, Pool, Melt  8 ... 64      water
  Deck                             8 m of causeway, 7 m wide"""
import sys
import zlib
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter, gaussian_filter1d, map_coordinates

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import level_home as H   # noqa: E402
import ramps as W   # noqa: E402
from blocks import FACES, I, O, S, line_of   # noqa: E402

OUT = H.BASE
#                 height in a course and how far the rock stands out there: a foot, a soft bed, a hard one, the edge
COURSE = np.array([(0, .17), (.45, .20), (1.0, .08), (1.5, .15), (2.0, .17), (2.5, .04), (2.9, .06), (3.2, .19), (3.7, .21), (4.0, .17)])       # quiet, or a high cliff looks like a stack of crates


def ss(a, b, v):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def lumps(R, shape, size):
    """Smooth noise of about -1..1 on a sheet of rows and columns, waves of `size` points."""
    q = R.normal(size=tuple(int(np.ceil(n / size)) + 4 for n in shape))
    r, c = np.mgrid[0:shape[0], 0:shape[1]] / size + 1.
    return map_coordinates(q, [r + R.random(), c + R.random()], order=3, mode='nearest') / 1.1


def chips(R, z, s, wide, tall, much):
    """Broken rock: every patch of about `wide` x `tall` metres is one flat face, set in or out and tilted its own way."""
    n = int(np.ptp(s) * np.ptp(z) / (wide * tall)) + 6
    p = np.c_[R.uniform(s.min() - 1, s.max() + 1, n), R.uniform(z.min() - 1, z.max() + 1, n)]
    k = (((s[..., None] - p[:, 0]) / wide) ** 2 + ((z[..., None] - p[:, 1]) / tall) ** 2).argmin(-1)
    out, over, up = R.uniform(-1, 1, n) * much, R.uniform(-.8, .8, n) * much / wide, R.uniform(-.9, .3, n) * much / tall
    return out[k] + over[k] * (s - p[k, 0]) + up[k] * (z - p[k, 1])


def faces(rows, cols, first=0, flip=False):
    e = first + np.arange(rows * cols).reshape(rows, cols)
    a, b, c, d = (w.ravel() for w in (e[:-1, :-1], e[:-1, 1:], e[1:, 1:], e[1:, :-1]))
    f = np.r_[np.c_[a, b, c], np.c_[a, c, d]]
    return f[:, ::-1] if flip else f


def normals(v, f):
    n = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    out = np.stack([np.bincount(f.ravel(), np.repeat(n[:, k], 3), len(v)) for k in range(3)], -1)
    return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9)


def save(name, parts):
    v, f, n, c, k = [], [], [], [], 0
    for q in parts:
        v.append(q[0])
        f.append(q[1] + k)
        n.append(q[2])
        c.append(np.clip(q[3], 0, 1))
        k += len(q[0])
    v, f = np.concatenate(v).astype(np.float32), np.concatenate(f).astype(np.int32)
    used, f = np.unique(f, return_inverse=True)
    OUT.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(OUT / f'{name}.npz', v=v[used], f=f.reshape(-1, 3).astype(np.int32), n=np.concatenate(n)[used].astype(np.float32), c=np.concatenate(c)[used].astype(np.float32))
    return len(f)


def edge(kind, p, q, step=.25):
    """The edge of a block in even steps, one more point at each end straight on, with the direction to the lower side and the distance along it."""
    e = line_of(kind, p, q, 400)
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(e, axis=0).T))]
    n = int(round(s[-1] / step)) + 1
    t = np.linspace(0, s[-1], n)
    e = np.c_[np.interp(t, s, e[:, 0]), np.interp(t, s, e[:, 1])] - 4
    first, last = np.array([-1., 0]), np.array([-1., 0]) if kind == S else np.array([0., 1])
    e = np.r_[[e[0] - first * step], e, [e[-1] + last * step]]
    d = np.gradient(e, axis=0)
    d[:2], d[-2:] = first, last
    d /= np.hypot(*d.T)[:, None]
    low = np.c_[-d[:, 1], d[:, 0]] * (-1 if kind == I else 1)
    return e, low, np.r_[-step, t, t[-1] + step]


def cliff(high, kind, p, q, letter):
    name = f'SM_Cliff{high}_{"SOI"[kind]}{p}{q}{letter}'
    R = np.random.default_rng(zlib.crc32(name.encode()))
    e, low, s = edge(kind, p, q)
    z = np.r_[np.arange(-.8, high - .4, .25), high - .36, high - .2, high - .08, high]
    course = np.interp(np.where(z >= high, 4, np.maximum(z, 0) % 4), *COURSE.T)
    own = ss(.0, .5, s) * ss(.0, .5, s[-2] - s)                            # 0 where it meets its neighbours
    a, b = np.meshgrid(z, s, indexing='ij')
    # beds and broken faces: the rock of this piece alone
    much = .26 if high == 4 else .42
    warp = lumps(R, a.shape, 9) * .35
    beds = gaussian_filter1d(np.repeat(R.uniform(-1, 1, 60), R.integers(2, 6, 60))[:120], .4)
    push = much * .75 * np.interp(a * 4 + 6 + warp * 4, np.arange(120), beds)
    push += chips(R, a, b, 1.9 if high == 4 else 3.0, 1.5 if high == 4 else 2.6, much * 1.15) + chips(R, a, b, .8, .6, much * .30)
    push = gaussian_filter(push, .35) + much * .25 * lumps(R, a.shape, 15)
    if kind == I:
        push = np.minimum(push, .55)
    out = course[:, None] * (1 - .6 * own) + push * own
    round_off = np.interp(z, [high - .4, high - .2, high - .08, high], [0, .03, .08, .20])
    out = out - round_off[:, None]
    v = np.concatenate([e[None] + low[None] * out[..., None], np.broadcast_to(z[:, None, None], (*out.shape, 1))], -1)
    rows, cols = out.shape
    side = faces(rows, cols, flip=kind != I)
    n = normals(v.reshape(-1, 3), side).reshape(rows, cols, 3)
    cave = gaussian_filter(out, 3, mode='nearest') - out
    rim = ss(high - .9, high - .1, a) * .9 + ss(-.05, -.18, cave) * .5
    c = np.stack([.5 + cave * 1.2, rim, np.full_like(cave, .5)], -1)
    # a hem at both ends that runs in behind the neighbour: far away Unreal's Nanite draws every piece a little smaller, and daylight comes through between them
    hem = v.copy()
    for i, j, on in ((0, 1, e[0] - e[1]), (-1, -2, e[-1] - e[-2])):
        hem[:, i, :2] = v[:, j, :2] + on / np.hypot(*on) * .7 - low[i] * 1.1
        n[:, i], c[:, i] = n[:, j], c[:, j]
    wall = hem.reshape(-1, 3), side, n.reshape(-1, 3), c.reshape(-1, 3)
    v = v[:, 1:-1]
    # the ground on top, from the edge to the sides of the block
    lip = v[-1, :, :2]
    if kind == S:
        ring = np.array([(4., 4.), (-4., 4.)])
    elif kind == O:
        ring = np.array([(4., p - 4.), (4., 4.), (4. - q, 4.)])
    else:
        ring = np.array([(4., p - 4.), (4., -4.), (-4., -4.), (-4., 4.), (4. - q, 4.)])
    far = np.r_[0, np.cumsum(np.hypot(*np.diff(ring, axis=0).T))]
    # corners of the block are points of the sheet, or a triangle of ground would be missing there
    t = np.linspace(0, far[-1], len(lip))
    for w in far[1:-1]:
        t[np.abs(t - w).argmin()] = w
    ring = np.c_[np.interp(t, far, ring[:, 0]), np.interp(t, far, ring[:, 1])]
    k = np.linspace(0, 1, 9)[:, None, None]
    top = lip[None] * (1 - k) + ring[None] * k
    top = np.concatenate([top, np.full((*top.shape[:2], 1), float(high))], -1)
    f = faces(9, len(lip))
    v = top.reshape(-1, 3)
    up = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])[:, 2]
    f = np.where(up[:, None] < 0, f[:, ::-1], f)[np.abs(up) > 1e-6]
    n = np.tile([0., 0, 1], (len(v), 1))
    top = slice((rows - 1) * cols + 1, rows * cols - 1)                    # the uppermost row of the face without its hems
    n[:len(lip)] = wall[2][top] * .5 + (0, 0, .5)
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    wall[2][top] = n[:len(lip)]
    c = np.tile([.5, 0, .5], (len(v), 1))
    c[:len(lip), 1] = .6
    return save(name, [wall, (v, f, n, c)])


def scree(kind, p, q):
    name = f'SM_Scree_{"SOI"[kind]}{p}{q}'
    R = np.random.default_rng(zlib.crc32(name.encode()))
    e, low, s = edge(kind, p, q)
    own = ss(.0, 1.6, s) * ss(.0, 1.6, s[-2] - s)
    t = np.linspace(0, 1, 13)[:, None]
    high = .85 + own * (.35 + .55 * lumps(R, (1, len(s)), 9)[0])
    wide = 1.5 + own * (.45 + .6 * lumps(R, (1, len(s)), 11)[0])
    if kind == I:
        wide = np.minimum(wide, 1.5 + own * .1)
    stones = own * ss(0, .25, t) * ss(1., .7, t) * (.17 * np.abs(lumps(R, (13, len(s)), 3.2)) + .06 * lumps(R, (13, len(s)), 1.6))
    out = -.35 + (wide + .35) * t
    z = np.maximum(high, .35) * (1 - t) ** 1.45 + stones - .16 * t ** 4
    v = np.concatenate([e[None] + low[None] * out[..., None], z[..., None]], -1)
    f = faces(13, len(s), flip=kind == I)
    n = normals(v.reshape(-1, 3), f).reshape(v.shape)[:, 1:-1]
    v = v[:, 1:-1]
    c = np.stack([.5 + .5 * (gaussian_filter(z, 1.5) - z)[:, 1:-1] * 4, np.zeros_like(z)[:, 1:-1], np.full_like(z, .9)[:, 1:-1]], -1)
    return save(name, [(v.reshape(-1, 3), faces(13, len(s) - 2, flip=kind == I), n.reshape(-1, 3), c.reshape(-1, 3))])


def ground(size, letter):
    name = f'SM_Floor{size}_{letter}'
    R = np.random.default_rng(zlib.crc32(name.encode()))
    n = size * 2 + 1 if size <= 16 else size + 1
    a = np.linspace(-size / 2, size / 2, n)
    x, y = np.meshgrid(a, a)
    step = a[1] - a[0]
    side = ss(0, 2.5, size / 2 - np.maximum(np.abs(x), np.abs(y)))
    z = side * (.10 * lumps(R, x.shape, 7 / step) + .05 * lumps(R, x.shape, 2.6 / step))
    v = np.stack([x, y, z], -1).reshape(-1, 3)
    gy, gx = np.gradient(z, step)
    nn = np.stack([-gx * side, -gy * side, np.ones_like(z)], -1).reshape(-1, 3)
    return save(name, [(v, faces(n, n), nn / np.linalg.norm(nn, axis=1, keepdims=True), np.tile([.5, 0, .5], (len(v), 1)))])


def ramp(kind):
    """A way up as ramps.py has it: what lies under the ground is left out."""
    z, o0, d0, out = W.heights(kind)
    y, x = np.mgrid[0:z.shape[0], 0:z.shape[1]] * W.CELL + np.array([d0, o0])[:, None, None]
    v = np.stack([x, y, np.maximum(z, -.9)], -1).reshape(-1, 3)
    high = np.maximum.reduce([z[:-1, :-1], z[1:, :-1], z[:-1, 1:], z[1:, 1:]]).ravel() > -.35
    f = faces(*z.shape)[np.r_[high, high]]
    cave = gaussian_filter(np.maximum(z, -.9), 2) - np.maximum(z, -.9)
    c = np.stack([.5 + cave * 1.1, ss(.2, .9, out) * ss(3., .9, out) * .5, np.where(out > .4, .5, .7)], -1).reshape(-1, 3)
    return save(f'SM_Ramp_{kind}', [(v, f, normals(v, f), c)])


def sheet(name, size):
    a = np.linspace(-size / 2, size / 2, 3)
    x, y = np.meshgrid(a, a)
    return save(name, [(np.stack([x, y, 0 * x], -1).reshape(-1, 3), faces(3, 3), np.tile([0., 0, 1], (9, 1)), np.full((9, 3), .5))])


def deck():
    """Planks on two beams, 8 m along +X; its top at 0."""
    R, parts = np.random.default_rng(12), []

    def box(x0, x1, y0, y1, z0, z1, tone):
        p = np.array([(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)])
        for a, b, c, d in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (1, 5, 7, 3), (0, 2, 6, 4)):
            v = p[[a, b, c, d]]
            n = np.cross(v[1] - v[0], v[2] - v[0])
            parts.append((v, np.array([(0, 1, 2), (0, 2, 3)]), np.tile(n / np.linalg.norm(n), (4, 1)), np.tile([.5, .2, tone], (4, 1))))
    x = -4.
    while x < 3.9:
        w = min(R.uniform(.28, .46), 4 - x)
        box(x + .015, x + w - .015, -3.5 - R.uniform(0, .25), 3.5 + R.uniform(0, .25), -.14 - R.uniform(0, .02), -R.uniform(0, .035), R.uniform(.3, .7))
        x += w
    for y in (-2.6, 2.6):
        box(-4, 4, y - .2, y + .2, -.62, -.15, .4)
        box(-.25, .25, y - .25, y + .25, -4.5, -.6, .3)
    return save('SM_Deck', parts)


def main():
    jobs = [(f'SM_Cliff{h}_{"SOI"[k]}{p}{q}{x}', cliff, (h, k, p, q, x)) for h in (4, 12) for k in (S, O, I) for p in (2, 4, 6) for q in (2, 4, 6) for x in FACES(f'{"SOI"[k]}{p}{q}')]
    jobs += [(f'SM_Scree_{"SOI"[k]}{p}{q}', scree, (k, p, q)) for k in (S, O, I) for p in (2, 4, 6) for q in (2, 4, 6)]
    jobs += [(f'SM_Floor{s}_{a}', ground, (s, a)) for s in (8, 16, 32, 64) for a in 'AB'] + [(f'SM_Ramp_{k}', ramp, (k,)) for k in W.NAMES]
    jobs += [(f'SM_{n}{s}', sheet, (f'SM_{n}{s}', s)) for n in ('Water', 'Pool', 'Melt') for s in (8, 16, 32, 64)] + [('SM_Deck', deck, ())]
    count = {n: f(*a) for n, f, a in jobs if not sys.argv[1:] or n.startswith(tuple(sys.argv[1:]))}
    print(len(count), 'blocks', sum(count.values()), 'triangles; the largest', max(count, key=count.get), max(count.values()))


if __name__ == '__main__':
    main()
