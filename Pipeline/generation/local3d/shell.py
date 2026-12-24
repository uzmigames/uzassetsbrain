"""The outside of a local high. TRELLIS.2 builds many parts as shells: the axle, the hub and half of the spokes of a wheel were walls of 2 to 3 mm round an empty inside,
with leaks. Left so, the low falls into rags (298 tunnels) and the wear of the paint reads the inner walls too and comes out as grit. A place counts as outside only when it sees the open
from at least `least` of all directions; the rest is full. A bore stays open about three times as deep as its radius."""
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree

CELLS = 370                                                                     # along the longest side: 3 mm on a piece of 1.1 m


def seen(wall, count=300, hands=4):
    """Share of the directions from which each empty cell sees the edge of the grid: the free cells are pushed through the grid slice by slice, some directions at a time in every thread."""
    i = np.arange(count) + .5
    z, a = 1 - 2 * i / count, np.pi * (1 + 5 ** .5) * i
    ways = np.stack([np.cos(a) * np.sqrt(1 - z * z), np.sin(a) * np.sqrt(1 - z * z), z], 1)

    def some(ways):
        total = np.zeros(wall.shape, np.uint16)
        for d in ways:
            k = int(np.abs(d).argmax())
            free, sums = np.moveaxis(~wall, k, 0), np.moveaxis(total, k, 0)
            if d[k] < 0:
                free, sums = free[::-1], sums[::-1]
            dy, dx = np.delete(d, k) / abs(d[k])
            n, ny, nx = free.shape
            now, py, px = np.ones((ny, nx), bool), 0, 0
            for s in range(n - 1, -1, -1):                                      # from the far side back: free when the next cell on the way out is free
                qy, qx = round((n - 1 - s) * dy), round((n - 1 - s) * dx)
                sy, sx, py, px = qy - py, qx - px, qy, qx
                step = np.ones_like(now)
                step[max(0, -sy):ny - max(0, sy), max(0, -sx):nx - max(0, sx)] = now[max(0, sy):ny - max(0, -sy), max(0, sx):nx - max(0, -sx)]
                now = step & free[s]
                sums[s] += now
        return total
    with ThreadPoolExecutor(hands) as ex:
        return sum(ex.map(some, np.array_split(ways, hands))) / count


def clean(f):
    """Without faces of no area in their corners and without the same three corners twice: Blender refuses to bake from them."""
    f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 2] != f[:, 0])]
    return f[np.sort(np.unique(np.sort(f, 1), axis=0, return_index=True)[1])]


def closed(f, n, keep, rings=8):
    """The kept faces with their pinholes shut: grown by some rings over the surface and drawn back by as many. An inner wall hangs on the outer one only at the rim of a leak, so it stays out."""
    for start in (True, False):
        k = keep if start else ~keep
        for _ in range(rings):
            touched = np.zeros(n, bool)
            touched[f[k]] = True
            k = touched[f].any(1)
        keep = k if start else ~k
    return keep


def points(v, f, step):
    """Points on every triangle, never further apart than `step`: with corners and middles alone the large flat ones left gaps in the wall, the light came in and the body fell into rags."""
    a, b, c = (v[f[:, i]] for i in range(3))
    parts = np.ceil(np.sqrt(np.maximum.reduce([((x - y) ** 2).sum(1) for x, y in ((a, b), (b, c), (c, a))])) / step).astype(int).clip(1)
    for k in np.unique(parts):
        m = parts == k
        for i in range(k + 1):
            for j in range(k + 1 - i):
                yield a[m] + (b[m] - a[m]) * (i / k) + (c[m] - a[m]) * (j / k)


def sheets(v, f, h, lo, n):
    """The wide thin parts (a sail is 5 mm thick, a cell 12), three cells thick in depth: as a body they do not hold one whole cell and the low lost its canvas. Threads and cords, less
    than three cells wide, are left to full()."""
    wall = np.zeros(n, bool)
    for p in points(v, f, h / 2):
        wall[tuple(np.clip(np.round((p - lo) / h).astype(int), 0, np.array(n) - 1).T)] = True
    return ndi.binary_opening(ndi.binary_dilation(wall, np.ones((1, 3, 1), bool)), np.ones((3, 1, 3), bool))


def shut(s, h, lo, close, box):
    """Holes and slits narrower than `close` cells shut everywhere but in the box ((x0, y0, z0), (x1, y1, z1)) in metres: the back of a door is eaten through, but its ring has to stay a ring."""
    whole = s | (ndi.distance_transform_edt(ndi.distance_transform_edt(~s) <= close) > close)
    a, b = (np.clip(np.round((np.array(c) - lo) / h).astype(int), 0, s.shape) for c in box)
    part = tuple(slice(i, j) for i, j in zip(a, b))
    whole[part] = s[part]
    return whole


def combed(s, close, soft):
    """One smooth form with no single stalk standing off: slits up to `close` cells shut, then rounded over `soft` cells. For hay and straw: a low that follows every stalk is all thorns, and its shading fights
    the stalks of the normal map."""
    s = s | (ndi.distance_transform_edt(ndi.distance_transform_edt(~s) <= close) > close)
    s = ndi.binary_fill_holes(s)
    size = s.sum((0, 1))
    foot = np.flatnonzero(size > .5 * size.max())[0]                            # the first whole slice; what hangs under it in rags is cut, and the round goes on below it so that the foot stays sharp and flat
    s[:, :, :foot] = (ndi.gaussian_filter(s[:, :, foot].astype(np.float32), 3 * soft) > .5)[:, :, None]          # rounder than the rest: a tuft that stood out there became a square corner down to the ground
    s = ndi.gaussian_filter(s.astype(np.float32), soft, mode='nearest') > .5
    s[:, :, :np.flatnonzero(size)[0]] = False
    return s


def full(v, f, h, lo, n, least, bottomless=False, hollows=()):
    """The full body on the grid, and which faces look into the open. `bottomless`: the piece has no underside, so that the light comes in from below; what its outline
    encloses at one height is full. A well or a bucket names its `hollows`, (x, y, from, to) in metres: what lies round that point at those heights stays open."""
    c = v[f].mean(1)
    normal = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-20)
    cell = lambda p: tuple(np.clip(np.round((p - lo) / h).astype(int), 0, np.array(n) - 1).T)
    wall = np.zeros(n, bool)
    for p in points(v, f, h / 2):
        wall[cell(p)] = True
    body = np.zeros(n, bool)
    if bottomless:
        for z in range(n[2]):
            body[:, :, z] = ndi.binary_fill_holes(ndi.binary_dilation(wall[:, :, z])) & ~ndi.binary_dilation(wall[:, :, z])
            for x, y, low, high in hollows:
                if low <= z * h + lo[2] < high:
                    part = ndi.label(body[:, :, z])[0]
                    i = part[cell(np.array([[x, y, z * h + lo[2]]]))[:2]][0]
                    body[:, :, z] &= (part != i) | (i == 0)
        foot, r = np.argwhere(wall.any((0, 1)))[0][0], max(3, int(.08 / h))         # the foot is cut flat and open, logs and posts ended in thorns there: its first centimetres are one plate
        sole = np.pad(wall[:, :, foot:foot + max(3, int(.03 / h))].any(2), r)
        near = ndi.distance_transform_edt(~sole) <= r
        sole = ndi.binary_fill_holes(ndi.distance_transform_edt(near) > r)[r:-r, r:-r]
        for z in range(foot, foot + max(2, int(.02 / h))):
            if not hollows:
                body[:, :, z] |= sole & ~wall[:, :, z]
    light = seen(wall | body)
    out = ~wall & ~body & (light >= least)
    near = ndi.binary_dilation(out, np.ones((3, 3, 3), bool))
    outer = near[cell(c + normal * h)] & near[cell(c)]                          # faces that look into the open
    w = np.argwhere(wall)
    j = cKDTree(c[outer]).query(w * h + lo, workers=4)[1]
    inside = ((w * h + lo - c[outer][j]) * normal[outer][j]).sum(1) < 0
    s = ~wall & ~out
    s[tuple(w[inside].T)] = True
    return s, outer


def outside(v, f, least=.03):
    """The faces that look into the open, as a mesh of its own: vertices, faces and which vertices they were."""
    h = np.ptp(v, 0).max() / CELLS
    outer = full(v, f, h, v.min(0) - 5 * h, tuple(np.ceil(np.ptp(v, 0) / h).astype(int) + 10), least)[1]
    used, inv = np.unique(clean(f[closed(f, len(v), outer)]), return_inverse=True)
    return v[used], inv.reshape(-1, 3), used
