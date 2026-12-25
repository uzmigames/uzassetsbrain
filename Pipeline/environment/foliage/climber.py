"""Ivy: on a wall and over an edge. The wall is the plane y = 0, the plant stands before it on the side of -y, its root at the origin; z up."""
import numpy as np

import mesh as M
import tree as T

LEAVES = tuple(f'ivy_{i}' for i in range(8))
OUT = np.array([0, -1., 0])


def leaves(C, R, P, size, hang, much, own, lift, sway):
    """Single leaves that lie over each other like tiles: tips down, faces to the light. They stand a little off the wall, the upper over the lower."""
    n = len(P)
    kind, beat = R.integers(len(LEAVES), size=n), R.random(n)
    along = M.unit(np.c_[R.normal(size=n) * .55, -R.uniform(.05, .5, n) - hang, -np.ones(n)])
    face = M.unit(OUT + np.c_[R.normal(size=n) * .35, np.zeros(n), R.uniform(.0, .6, n)])
    side = M.unit(np.cross(along, face))
    F = np.stack([side, along, np.cross(side, along)], -1)
    big, order = R.uniform(*size, n), R.permutation(n)
    foot = P + OUT * (lift * R.random(n))[:, None]
    on = np.sort(order[:max(int(n * much), 4)])
    more = min(much ** -.5, 2.6)
    parts = []
    for k, name in enumerate(LEAVES):
        q = on[kind[on] == k]
        parts.append(M.cards(C[name], foot[q], F[q], big[q] * more, 3 if much > .6 else 2, R.uniform(.1, .6, n)[q], .25 if much > .6 else 0, out=face[q], own=own, sway=(sway[q], sway[q] + .05), phase=beat[q], flutter=.8, drop=beat[q] * .97 + .01))
    return parts


def wall(C, seed, wide=1.6, tall=2.4, foot=.35, much=1., dense=400):
    """Ivy that climbs from the ground: its stems branch up the wall, the leaves close over them; its outline is ragged."""
    R = np.random.default_rng(seed)
    edge = lambda x: tall * (1 - .55 * np.abs(x / (wide * .5)) ** 2.2) * (1 + .22 * np.sin(x * 9 + seed) + .10 * np.sin(x * 23 + 2 * seed))       # noqa: E731    how high it has come at every place
    g = np.c_[R.uniform(-wide / 2, wide / 2, 520), np.zeros(520), R.uniform(.1, tall * 1.25, 520)]
    half = foot + (wide / 2 - foot) * np.clip(g[:, 2] / (tall * .35), 0, 1)
    g = g[(g[:, 2] < edge(g[:, 0])) & (np.abs(g[:, 0]) < half)]
    start = np.c_[R.uniform(-foot * .6, foot * .6, 3), np.full(3, -.012), np.full(3, -.03)]
    pos, parent = T.colonise(R, start, g, .06, 1.2, .07, pull=(0, 0, .35), wander=.22, rounds=70)
    pos[:, 1] = -.012 - .006 * R.random(len(pos))
    wood = T.Wood(pos, parent, 3, tip=.0022, power=2.6, smooth=2)
    i = 0 if much > .6 else 1 if much > .2 else 2
    parts = [T.wood_mesh(wood, T.bark_uv(C['bark']), (0, .004, .009)[i], ((.012, 5), (0, 3)), 1 + i, tall=99.)]
    parts[0]['sway'][:] = 0
    many = min(int(dense * wide * tall * .55), 4 * len(pos))                 # every leaf hangs from a stem
    at = pos[3:][R.integers(len(pos) - 3, size=many)] + np.c_[R.normal(size=many) * .035, np.zeros(many), R.normal(size=many) * .035]
    at[:, 2] = np.maximum(at[:, 2], .05)
    under = pos[3:][R.permutation(len(pos) - 3)[:int(len(pos) * .10)]]       # mats close the gaps behind the leaves
    n = len(under)
    along = np.tile([0, 0, 1.], (n, 1)) + np.c_[R.normal(size=n) * .35, np.zeros(n), np.zeros(n)]
    along = M.unit(along)
    side = M.unit(np.cross(along, OUT))
    F = np.stack([side, along, np.cross(side, along)], -1)
    size = R.uniform(.38, .60, n)
    parts.append(M.cards(C['ivy_mat'], under - along * (.24 * size)[:, None] + OUT * .014 * R.uniform(.6, 1.6, n)[:, None], F, size, 2, 0., 0, out=np.tile(OUT, (n, 1)), own=.4, grey=.62, sway=(.02, .02), phase=.5, flutter=.15))
    parts += leaves(C, R, at, (.55, 1.1), .25, much, .6, .06, np.full(many, .04))
    p = M.join(parts)
    p['v'][:, 1] = np.minimum(p['v'][:, 1], -.002)                           # nothing goes into the wall
    return p


def hanging(C, seed, wide=1.4, long=(.35, 1.1), strings=16, much=1.):
    """Strings of ivy that hang from an edge at the origin (z = 0) and a cushion that lies on it: for walls, beams and roofs."""
    R = np.random.default_rng(seed)
    parts, at, sway = [], [], []
    keep = set(R.permutation(strings)[:max(int(strings * max(much, .35)), 4)].tolist())
    for i in range(strings):
        x, l = (i + R.uniform(.1, .9)) / strings * wide - wide / 2, R.uniform(*long) * R.uniform(.7, 1.)
        t = np.linspace(0, 1, 7)
        line = np.c_[x + .05 * np.sin(t * 4 + i) * t, .10 - .16 * np.minimum(t * 5, 1) - .03 * np.sin(t * 5 + 2 * i), .03 - l * np.maximum(t - .12, 0) / .88]
        if i in keep:
            parts.append(M.tube(line, np.linspace(.0032, .0012, 7), 3, T.bark_uv(C['bark']), sway=(0., .9), phase=i / strings))
        n = int(l * 44)
        s = R.random(n)
        at.append(np.c_[[np.interp(s, t, line[:, k]) for k in range(3)]].T + R.normal(size=(n, 3)) * (.022, .012, .012))
        sway.append(.9 * s)
    n = int(wide * 70)
    at.append(np.c_[R.uniform(-wide / 2, wide / 2, n), R.uniform(-.10, .12, n), .02 + .05 * R.random(n)])
    sway.append(np.zeros(n))
    return M.join(parts + leaves(C, R, np.concatenate(at), (.45, .95), .15, much, .6, .05, np.concatenate(sway)))
