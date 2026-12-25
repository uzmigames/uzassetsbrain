"""What grows on the ground: tufts of grass with their seed heads. Every plant is real blades and stems with their picture from the sheet, a card only where the plant is flat itself.
Each function gives one level of detail: `much` 1 is the first, .5 half as many blades that are broader, and so on; the same seed grows the same plant."""
import numpy as np

import mesh as M
from sheet import frame

UP = np.array([0, 0, 1.])
GOLD = 2.399963


def fan(R, n, radius, lean, turn=0., clumps=1):
    """Feet and turns of n blades that stand round a middle, or round several, and lean outward: more, the further out."""
    a = np.arange(n) * GOLD + turn + R.normal(size=n) * .5
    own = radius / clumps ** .5
    r = own * np.sqrt(R.random(n)) * .8
    away = np.c_[np.cos(a), np.sin(a), 0 * a]
    middle = np.c_[R.normal(size=(clumps, 2)) * radius * .55 * (clumps > 1), np.zeros(clumps)][R.integers(clumps, size=n)]
    tilt = (lean * (.25 + .9 * r / max(own, 1e-6)) * R.uniform(.3, 1.5, n))[:, None]
    along = M.unit(UP * np.cos(tilt) + away * np.sin(tilt) + R.normal(size=(n, 3)) * .07)
    # the flat of a blade looks up and outward where it leans, so that it bends down under its own weight
    return middle + away * r[:, None] + (0, 0, -.012), np.array([frame(d, UP * .7 + R.normal(size=3) * .35 - o * .7) for d, o in zip(along, away)]), a


def thin(R, n, much):
    """Which of n blades are left on this level, and how much broader they are. The random numbers are drawn for all of them, so the levels agree."""
    order = R.permutation(n)
    return np.sort(order[:max(3, int(round(n * much)))]), min(much ** -.62, 3.4)


def life(cell):
    """The length of the photographed plant in its cell, in metres."""
    return cell['metres'][1] * cell['foot'][1]


def grass(C, seed, blades, tall, radius, lean=.55, bend=(.4, 1.5), wide=.011, kinds=(0, 1, 2, 3), heads=0, head_tall=(.5, .75), much=1., rows=4, clumps=3):
    """A tuft. tall: (from, to) metres; wide: metres at the middle of a blade; clumps: middles it stands round."""
    R, out = np.random.default_rng(seed), []
    P, F, a = fan(R, blades, radius, lean, clumps=clumps)
    long, curve, kind, w, beat = R.uniform(*tall, blades), R.uniform(*bend, blades), R.choice(kinds, blades), wide * R.uniform(.7, 1.25, blades), R.random(blades)
    keep, more = thin(R, blades, much)
    rows = rows if much > .6 else 3 if much > .2 else 2
    for k in np.unique(kind[keep]):
        c, on = C[f'grass_{k}'], keep[kind[keep] == k]
        middle = np.array(c['rows'])[3:6]
        own = (middle[:, 1] - middle[:, 0]).mean() * c['metres'][0]          # how broad the photographed blade is
        size = long[on] / life(c)
        up = M.unit(UP + .35 * np.c_[np.cos(a[on]), np.sin(a[on]), 0 * a[on]])
        out.append(M.cards(c, P[on], F[on], size, rows, curve[on], wide=w[on] * more / (own * size), out=up, own=.30, sway=(0., 1.), phase=beat[on], flutter=.4))
    if heads:
        P, F, _a = fan(R, heads, radius * .6, lean * .45, 1.)
        long, curve, kind = R.uniform(*head_tall, heads), R.uniform(.1, .6, heads), 4 + R.integers(4, size=heads)
        keep = np.arange(max(1, int(round(heads * max(much, .3)))))
        for k in np.unique(kind[keep]):
            c, on = C[f'grass_{k}'], keep[kind[keep] == k]
            out.append(M.cards(c, P[on], F[on], long[on] / life(c), max(rows - 1, 2), curve[on], wide=.62 * min(more, 1.8), out=np.tile(UP, (len(on), 1)), own=.35, sway=(0., 1.), phase=.5, flutter=.3))
    return grounded(M.join(out))


def grounded(p, over=.004):
    """What bends down lies on the ground and does not go through it; only the feet stand in it."""
    free = p['sway'][:, 0] > .03
    p['v'][free, 2] = np.maximum(p['v'][free, 2], over + .008 * (np.arange(free.sum()) % 5) / 5)
    return p


# ------------------------------------------------ flowers and leaves
def stem_uv(cell, metres=.5):
    """A stem takes its green from the middle of a photographed blade; it runs up and down along it, so there is no seam."""
    x0, y0, w, h = cell['rect']
    reach = np.array(cell['rows'])
    def uv(along, round_):
        t = .12 + .62 * (1 - np.abs(1 - (along / metres) % 2))
        left, right = (np.interp(t, np.linspace(0, 1, len(reach)), reach[:, k]) for k in (0, 1))
        across = .5 + .28 * np.abs(1 - 2 * round_) - .14
        return np.stack([x0 + (left + (right - left) * across) * w, y0 + cell['foot'][1] * (1 - t) * h], 1)
    return uv


def rosette(C, seed, names, leaves, size, radius=.02, lean=.9, bend=(.3, .9), much=1., rows=4, fold=.25, own=.55, high=0., flutter=.4):
    """Leaves that stand round one foot: fern, plantain, dandelion, dock, clover. size: (from, to), 1 is the size of the photographed leaf."""
    R, out = np.random.default_rng(seed), []
    P, F, a = fan(R, leaves, radius, lean)
    P[:, 2] += high
    big, curve, kind, beat = R.uniform(*size, leaves), R.uniform(*bend, leaves), R.integers(len(names), size=leaves), R.random(leaves)
    keep, more = thin(R, leaves, much)
    rows, fold = (rows, fold) if much > .6 else (3, 0) if much > .2 else (2, 0)
    for k, name in enumerate(names):
        on = keep[kind[keep] == k]
        up = M.unit(UP + .5 * np.c_[np.cos(a[on]), np.sin(a[on]), 0 * a[on]])
        out.append(M.cards(C[name], P[on], F[on], big[on] * more ** .6, rows, curve[on], fold, wide=more ** .5, out=up, own=own, sway=(0., .8), phase=beat[on], flutter=flutter))
    return grounded(M.join(out))


def flower(C, seed, heads, stems, tall, size=(.85, 1.15), radius=.12, lean=.35, cup=.3, look=.55, leaf=None, leaves=0, leaf_size=(.5, .8), leaf_lean=.9, grass_=0, much=1., thick=.0016):
    """A patch of one flower: stems that bend, each with its open head, over their own leaves. look: how far the heads turn from the sky to the side."""
    R, out = np.random.default_rng(seed), []
    P, _F, a = fan(R, stems, radius, lean, clumps=2)
    long, curve, big, kind, beat, tilt = R.uniform(*tall, stems), R.uniform(.2, .9, stems), R.uniform(*size, stems), R.integers(len(heads), size=stems), R.random(stems), R.uniform(.3, 1.3, stems) * lean
    keep, more = thin(R, stems, much ** .7)
    points, sides, ring = ((6, 4, 8) if much > .6 else (4, 3, 6) if much > .2 else (3, 3, 4))
    uv, tips, looks = stem_uv(C['grass_0']), [], []
    for i in range(stems):
        t = np.linspace(0, 1, points)
        away = np.array([np.cos(a[i]), np.sin(a[i]), 0])
        line = P[i] + long[i] * (t[:, None] * (UP * np.cos(tilt[i])) + (np.sin(tilt[i]) * t + .16 * curve[i] * t ** 2.5)[:, None] * away)
        line[:, :2] += .012 * np.sin(t * 5 + beat[i] * 6)[:, None] * (np.cos(a[i] + 1.5), np.sin(a[i] + 1.5))
        tips.append(line[-1])
        looks.append(M.unit(UP * (1 - look) + look * (away * .8 + R.normal(size=3) * .5)))
        if i in keep:
            out.append(M.tube(line, np.linspace(thick, thick * .7, points) * min(more, 1.6), sides, uv, sway=(0., 1.), phase=beat[i], tip=False))
    tips, looks = np.array(tips), np.array(looks)
    F = np.array([frame(M.unit(np.cross(k, (np.cos(q), np.sin(q), .3))), k) for k, q in zip(looks, beat * 6.28)])
    for k, name in enumerate(heads):
        on = keep[kind[keep] == k]
        out.append(M.heads(C[f'flower_{name}'], tips[on] - looks[on] * .002, F[on], big[on] * more ** .7, cup, ring, sway=1., phase=beat[on]))
    if leaf:
        out.append(rosette(C, seed + 1, leaf, leaves, leaf_size, radius * .75, leaf_lean, much=much, rows=3))
    if grass_:
        out.append(grass(C, seed + 2, grass_, (tall[0] * .35, tall[0] * .85), radius, much=much, rows=3))
    return grounded(M.join(out))


def fallen(C, seed, names, many, radius=.7, size=(.8, 1.2), much=1.):
    """Leaves on the ground: single ones, curled, denser toward the middle; to be strewn over each other."""
    R, out = np.random.default_rng(seed), []
    a, r = R.random(many) * 6.28, radius * R.random(many) ** .75
    big, curve, kind = R.uniform(*size, many), R.uniform(-1.1, 1.1, many), R.integers(len(names), size=many)
    P = np.c_[np.cos(a) * r, np.sin(a) * r, .004 + .022 * R.random(many) * (1 - r / radius)]
    turn = R.random(many) * 6.28
    F = np.array([frame(M.unit(np.array([np.cos(q), np.sin(q), g])), UP + R.normal(size=3) * .28) for q, g in zip(turn, R.normal(size=many) * .12)])
    keep, more = thin(R, many, much)
    for k, name in enumerate(names):
        on = keep[kind[keep] == k]
        out.append(M.cards(C[name], P[on], F[on], big[on] * more ** .8, 3 if much > .6 else 2, curve[on], .2 if much > .6 else 0, out=np.tile(UP, (len(on), 1)), own=.6, sway=(0., 0.), phase=0., flutter=.05))
    p = M.join(out)
    p['v'][:, 2] = np.maximum(p['v'][:, 2], .003)
    return p
