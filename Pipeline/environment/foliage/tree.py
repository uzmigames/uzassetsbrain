"""Branches and leaves for trees and bushes: on a trunk that exists already (a finished prop, its thick limbs only) or on a stem that is grown here.

How a crown grows (space colonisation, http://algorithmicbotany.org/papers/colonization.egwnp2007.html): the wished shape of the crown is filled with points; every branch goes a step toward the points
nearest to it; a point that is reached is taken away; when none is left the crown is full. The thickness follows from the number of tips a branch carries. At the thin ends sit twigs from the sheet.
A tree is kept as its branches and a list of twigs, so a lighter level is fewer and larger twigs, never a mesh that was thinned."""
import json
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

import mesh as M

UP = np.array([0, 0, 1.])
unit = M.unit


# ------------------------------------------------ the trunk of a finished prop
def limbs(v, f, rounds=14):
    """The middle line of a closed mesh as balls that just touch it from inside: middles and radii (shrinking balls)."""
    a, b, c = (v[f[:, k]] for k in range(3))
    n = np.cross(b - a, c - a)
    area = np.linalg.norm(n, axis=1)
    on = area > 1e-9
    p, n = ((a + b + c) / 3)[on], n[on] / area[on, None]
    tree, r = cKDTree(p), np.full(on.sum(), 1.2)
    for _ in range(rounds):
        middle = p - n * r[:, None]
        far, near = tree.query(middle)
        d = p - p[near]
        inside = far < r * .985
        fit = (d ** 2).sum(1) / np.maximum(2 * (d * n).sum(1), 1e-6)
        r = np.where(inside & (fit > 1e-3), np.minimum(fit, r), r)
    return p - n * r[:, None], r


@lru_cache(4)
def trunk(folder, levels=4):
    """A finished prop as the lower part of a tree: its levels, and the middle lines of its limbs. The wood of the prop is not touched."""
    z = np.load(Path(folder) / 'Project/lods.npz')
    out = []
    for i in range(levels):
        if f'co{i}' not in z.files:
            break
        co, tri, uv = z[f'co{i}'].astype(float), z[f'tri{i}'].astype(int), z[f'uv{i}'].astype(float)
        face = np.cross(co[tri[:, 1]] - co[tri[:, 0]], co[tri[:, 2]] - co[tri[:, 0]])
        n = np.zeros_like(co)
        for k in range(3):
            np.add.at(n, tri[:, k], face)
        rows, back = np.unique(np.c_[tri.reshape(-1), np.round(uv.reshape(-1, 2), 6)], axis=0, return_inverse=True)
        at = rows[:, 0].astype(int)
        tall = np.ptp(co[:, 2])
        h = np.clip((co[at, 2] - co[:, 2].min()) / tall, 0, 1)
        out.append({'v': co[at], 'n': unit(n)[at], 'uv': np.c_[rows[:, 1], 1 - rows[:, 2]], 'grey': np.ones((len(at), 1)), 'sway': np.c_[.10 * h ** 2, 0 * h], 'leaf': np.zeros((len(at), 2)), 'f': back.reshape(-1, 3),
                    'm': np.ones(len(tri), int)})
    middle, r = limbs(z['co1' if 'co1' in z.files else 'co0'].astype(float), z['tri1' if 'tri1' in z.files else 'tri0'].astype(int))
    return out, middle, r


# ------------------------------------------------ growing
def cloud(R, inside, lo, hi, gap):
    """Points about `gap` apart in the box, those that `inside` takes."""
    axes = [np.arange(a, b, gap) for a, b in zip(lo, hi)]
    p = np.stack(np.meshgrid(*axes, indexing='ij'), -1).reshape(-1, 3)
    p = p + R.uniform(-.5, .5, p.shape) * gap
    return p[inside(p)]


def lumps(p, size, seed):
    """Smooth noise about -1..1: crowns are made of clouds of leaves, not of one ball."""
    R = np.random.default_rng(seed)
    q = np.zeros(len(p))
    for k, much in ((1., .6), (2.1, .3), (4.3, .1)):
        for _ in range(3):
            w, s = unit(R.normal(size=3)), R.uniform(0, 6.28)
            q += much * np.sin(p @ w * k * 6.28 / size + s + .8 * np.sin(p @ unit(R.normal(size=3)) * k * 4 / size)) / 1.7
    return q


def colonise(R, start, goals, step, reach, near, pull=(0, 0, .15), wander=.18, rounds=90):
    """Nodes (n, 3) and the parent of each; the first len(start) are the starts. Grows until every goal is reached or none can be."""
    pos, parent, goals = [np.asarray(start, float)], [np.full(len(start), -1)], np.asarray(goals, float)
    pull = np.asarray(pull, float)
    for _ in range(rounds):
        all_ = np.concatenate(pos)
        d, i = cKDTree(all_).query(goals, distance_upper_bound=reach)
        goals, d, i = goals[d > near], d[d > near], i[d > near]
        seen = np.isfinite(d)
        if not seen.any():
            break
        way = np.zeros_like(all_)
        np.add.at(way, i[seen], (goals[seen] - all_[i[seen]]) / d[seen, None])
        from_ = np.unique(i[seen])
        new = all_[from_] + step * unit(unit(way[from_]) + pull + R.normal(size=(len(from_), 3)) * wander)
        free = cKDTree(all_).query(new)[0] > step * .45                      # a branch that would grow into its own
        if not free.any():
            break
        pos.append(new[free])
        parent.append(from_[free])
    return np.concatenate(pos), np.concatenate(parent)


class Wood:
    """The branches of one tree. root: how thick the wood is that a start grows out of (inf: the start is the root itself)."""

    def __init__(self, pos, parent, starts, tip=.0035, power=2.3, root=None, smooth=3, base=None):
        n = len(pos)
        self.parent = parent
        above = np.flatnonzero(parent >= 0)                                  # all but the roots, parents always before their children
        load = np.zeros(n)
        kids = np.bincount(parent[parent >= 0], minlength=n)
        if base:                                                             # so that the foot becomes `base` metres thick (radius)
            power = float(np.clip(np.log(max((kids == 0).sum() / max((parent < 0).sum(), 1), 2)) / np.log(base / tip), 1.05, 2.6))
        load[kids == 0] = tip ** power
        self.reach = np.zeros(n)                                             # metres to the farthest tip above it
        gap = np.where(parent >= 0, np.linalg.norm(pos - pos[parent], axis=1), 0)
        for i in above[::-1]:
            load[parent[i]] += load[i]
            self.reach[parent[i]] = max(self.reach[parent[i]], self.reach[i] + gap[i])
        self.r = load ** (1 / power)
        if base:                                                             # few tips do not make a thick foot by themselves: the rest is given to what is thick already
            self.r *= 1 + (max(base / self.r.max(), 1) - 1) * self.r / self.r.max()
        if root is not None:
            self.r[:starts] = np.minimum(self.r[:starts], root)
        for i in above:
            self.r[i] = min(self.r[i], self.r[parent[i]] * .96)
        self.main = np.full(n, -1)                                           # the thickest child goes on, the others branch off
        for i in np.argsort(self.r)[::-1]:
            if parent[i] >= 0 and self.main[parent[i]] < 0:
                self.main[parent[i]] = i
        pos = pos.copy()
        for _ in range(smooth):
            i = np.flatnonzero((parent >= 0) & (self.main >= 0))
            pos[i] = .5 * pos[i] + .25 * (pos[parent[i]] + pos[self.main[i]])
        self.pos, self.kids = pos, kids
        self.far = np.zeros(n)                                               # metres from the start, for the wind
        for i in above:
            self.far[i] = self.far[parent[i]] + np.linalg.norm(pos[i] - pos[parent[i]])

    def chains(self):
        """Every branch from where it leaves its parent to its tip."""
        n = len(self.pos)
        first = [i for i in range(n) if (self.main[i] >= 0 if self.parent[i] < 0 else self.main[self.parent[i]] != i)]
        for i in first:
            line = [i] if self.parent[i] < 0 else [self.parent[i], i]
            while self.main[line[-1]] >= 0:
                line.append(self.main[line[-1]])
            yield np.array(line)


def bark_uv(cell):
    """Places on the strip of bark that runs along the whole sheet; it is mirrored round the stem, so there is no seam."""
    x0, y0, w, h = cell['rect']
    long = cell['metres'][0]
    def uv(along, round_):
        fold = 1 - np.abs(1 - 2 * round_)
        return np.stack([x0 + along / long * w, y0 + (.03 + .94 * fold) * h], 1)
    return uv


def wood_mesh(wood, uv, thinnest, sides, skip=1, phase=None, tall=1., mat=0, flare=None, between=(0, 9)):
    """The branches as tubes. thinnest: what is thinner is left away; between: only branches whose foot is that thick."""
    out = []
    for line in wood.chains():
        r = wood.r[line]
        if len(line) < 2 or r[1:].max() < thinnest or not between[0] <= r[1] < between[1]:
            continue
        last = len(line) if thinnest <= 0 else max(int(np.flatnonzero(r >= thinnest).max(initial=1)) + 2, 2)
        line, r = line[:last], r[:last].copy()
        if wood.main[line[0]] != line[1]:
            r[0] = min(r[0], r[1] * 1.25)                                    # a side branch begins as thick as itself, not as its parent
        keep = np.unique(np.r_[0, np.arange(0, len(line) - 1, skip), len(line) - 1])
        p, r = wood.pos[line[keep]], r[keep]
        if flare is not None and wood.parent[line[0]] < 0:
            r = flare(p, r)
        k = next(s for t, s in sides if r.max() >= t)
        h = np.clip(p[:, 2] / tall, 0, 1)
        sway = np.clip(.10 * h ** 2 + .16 * wood.far[line[keep]], 0, .75)
        out.append(M.tube(p, r, k, uv, sway=sway, phase=0. if phase is None else phase[line[keep][-1]], mat=mat))
    return M.join(out)


def tile_uv(metres, round_):
    """For a stem with a bark of its own that repeats both ways."""
    return lambda along, a: np.stack([a * round_, along / metres], 1)


# ------------------------------------------------ twigs
def set_twigs(R, wood, cells, thick=.011, every=1, size=(.85, 1.2), droop=.0, lift=.35, flatness=.55, more=1.):
    """Where the twigs sit: one at the end of every branch, others by turns along what is thin. {P, along, S, cell, r}"""
    P, D = [], []
    turn = R.random() * 6.28
    for line in wood.chains():
        d = unit(np.gradient(wood.pos[line], axis=0)) if len(line) > 1 else np.array([UP])
        P.append(wood.pos[line[-1]])
        D.append(d[-1] + R.normal(size=3) * .15)
        for j, i in enumerate(line[1:-1], 1):
            if wood.r[i] > thick or (j + i) % every or R.random() > more:
                continue
            turn += 2.4 + R.normal() * .3
            a = np.cross(d[j], UP if abs(d[j, 2]) < .9 else (1., 0, 0))
            a = unit(a)
            side = a * np.cos(turn) * (1 if R.random() < flatness else .7) + np.cross(d[j], a) * np.sin(turn) * (1 - .45 * flatness)
            P.append(wood.pos[i])
            D.append(d[j] * .55 + side)
    P, D = np.array(P), unit(np.array(D))
    D = unit(D + UP * (lift - droop) * (1 - np.abs(D[:, 2:])) + R.normal(size=D.shape) * .08)
    return {'P': P, 'along': D, 'S': R.uniform(*size, len(P)), 'cell': R.integers(len(cells), size=len(P)), 'beat': R.random(len(P)), 'order': R.permutation(len(P))}


def crown_light(P, radius=1.1):
    """Which way out of the leaves is at every twig, and how deep it lies in them (1 outside, 0 inside): from where its neighbours are."""
    tree, away, open_ = cKDTree(P), np.zeros_like(P), np.zeros(len(P))
    for i, near in enumerate(tree.query_ball_point(P, radius)):
        d = P[i] - P[near].mean(0)
        away[i], open_[i] = d, np.linalg.norm(d) / radius
    whole = P - (P.mean(0) - (0, 0, .25 * np.ptp(P[:, 2])))
    out = unit(unit(away) * np.minimum(open_ * 3, 1)[:, None] + .8 * unit(whole) + UP * .45)
    s = np.clip(open_ / .42, 0, 1)
    return out, s * s * (3 - 2 * s)


def dress(cells, names, twigs, much, rows=3, fold=.22, own=.38, bend=.5, tall=1., tilt=.45, seed=0):
    """The cards of a level: `much` of the twigs, each the larger the fewer they are; a twig that is left on a lighter level is left on all heavier ones."""
    R = np.random.default_rng(seed)
    n = len(twigs['P'])
    out, open_ = crown_light(twigs['P'])
    noise, roll = R.normal(size=(n, 3)), R.uniform(.6, 1.5, n)
    on = np.sort(np.argsort(twigs['order'])[:max(int(n * much), 1)])
    more = min(much ** -.44, 3.2)
    face = unit(out[on] * .75 + UP * .55 + noise[on] * tilt)                 # the leaves of a twig look to the light
    along = twigs['along'][on]
    side = unit(np.cross(along, face))
    F = np.stack([side, along, np.cross(side, along)], -1)
    grey = .38 + .62 * open_[on]
    sway = np.clip(.18 + .55 * twigs['P'][on][:, 2] / tall, 0, .8)
    parts = []
    for k, name in enumerate(names):
        q = twigs['cell'][on] == k
        c = cells[name]
        parts.append(M.cards(c, twigs['P'][on][q], F[q], twigs['S'][on][q] * more, rows, bend * roll[on][q], fold, out=out[on][q], own=own, grey=grey[q], sway=(sway[q], np.minimum(sway[q] + .2, 1)), phase=twigs['beat'][on][q],
                             flutter=1., drop=twigs['beat'][on][q] * .97 + .01))
    return M.join(parts)


def fruit(cell, twigs, many, size, seed, much=1.):
    """Apples that hang from the twigs: balls with the photograph on their front and, mirrored, on their back."""
    R = np.random.default_rng(seed)
    out, open_ = crown_light(twigs['P'])
    may = np.flatnonzero(open_ > .45)
    on = R.choice(may, min(many, len(may)), replace=False)[:max(int(many * much), 1)]
    rings, seg = (5, 8) if much > .6 else (4, 6) if much > .2 else (3, 5)
    t, a = np.linspace(0, np.pi, rings + 1), np.linspace(0, 2 * np.pi, seg + 1)
    ball = np.stack([np.sin(t)[:, None] * np.cos(a), np.sin(t)[:, None] * np.sin(a), np.broadcast_to(np.cos(t)[:, None], (rings + 1, seg + 1))], -1).reshape(-1, 3)
    x0, y0, w, h = cell['rect']
    uv = np.stack([x0 + (.5 + .40 * np.abs(1 - 2 * (np.tile(a, rings + 1) / (2 * np.pi))) * np.repeat(np.sin(t), seg + 1) * np.where(np.tile(a, rings + 1) < np.pi, 1, 1)) * w - .20 * w * np.repeat(np.sin(t), seg + 1),
                   y0 + (.60 - .36 * ball[:, 2]) * h], 1)
    i = (np.arange(rings)[:, None] * (seg + 1) + np.arange(seg)).ravel()
    f = np.concatenate([np.stack([i, i + seg + 1, i + seg + 2], 1), np.stack([i, i + seg + 2, i + 1], 1)])
    parts = []
    for j in on:
        s = size * R.uniform(.8, 1.15) / 2
        place = twigs['P'][j] + twigs['along'][j] * twigs['S'][j] * R.uniform(.10, .30) + out[j] * .06 - (0, 0, s * 1.5)
        parts.append(M.moved({'v': ball * (s, s, s * .92), 'n': ball, 'uv': uv, 'grey': np.ones((len(ball), 1)), 'sway': np.tile([[.6, twigs['beat'][j]]], (len(ball), 1)), 'leaf': np.zeros((len(ball), 2)), 'f': f, 'm': np.zeros(len(f), int)}, place, R.random() * 6.28))
    return M.join(parts)


# ------------------------------------------------ whole plants
SIDES = {0: ((.12, 12), (.05, 8), (.02, 6), (.009, 4), (0, 3)), 1: ((.12, 9), (.05, 6), (.02, 4), (0, 3)), 2: ((.12, 7), (.05, 4), (0, 3)), 3: ((.12, 5), (0, 3))}
THIN = {0: 0., 1: .0075, 2: .016, 3: .03}


@lru_cache(8)
def _crowned(folder, seed, spread, floor, gap, thickest, clouds, twig, size, more, lift):
    """Branches and twigs on the limbs of a finished trunk: the crown is what lies within `spread` metres of a limb thinner than `thickest`."""
    R = np.random.default_rng(seed)
    levels, middle, r = trunk(folder)
    on = (r < thickest) & (r > .008) & (middle[:, 2] > floor)
    start, rr = middle[on], r[on]
    _, first = np.unique(np.floor(start / .16).astype(int), axis=0, return_index=True)
    start, rr = start[first], rr[first]
    tree = cKDTree(start)
    def inside(p):
        d, i = tree.query(p)
        far = d - rr[i]
        return (far > .10) & (far < spread * (1 + .55 * lumps(p, clouds, seed + 1)) * np.clip((p[:, 2] - floor) / (spread * .8) + .35, .35, 1.)) & (p[:, 2] > floor)
    goals = cloud(R, inside, start.min(0) - spread * 1.6, start.max(0) + spread * 1.6, gap)
    pos, parent = colonise(R, start, goals, .17, max(1.5, spread * 1.4), gap * .72, pull=(0, 0, .12))
    wood = Wood(pos, parent, len(start), root=rr * .8)
    return levels, wood, set_twigs(R, wood, twig, size=size, more=more, lift=lift)


def crowned(C, much, folder, seed, twigs, spread=1.3, floor=2.4, gap=.42, thickest=.30, clouds=2.6, size=(.85, 1.2), more=1., lift=.35, apples=0, level=None, cover=(1., .5, .22, .08)):
    """A finished bare tree with its thin branches and its leaves."""
    i = level if level is not None else int(np.argmin(np.abs(np.array(cover) - much)))
    levels, wood, set_ = _crowned(str(folder), seed, spread, floor, gap, thickest, clouds, tuple(twigs), tuple(size), more, lift)
    tall = float(set_['P'][:, 2].max())
    beat = np.random.default_rng(seed).random(len(wood.pos))
    parts = [levels[min(i, len(levels) - 1)], wood_mesh(wood, bark_uv(C['bark']), THIN[i], SIDES[i], 1 + i, beat, tall), dress(C, twigs, set_, cover[i], (3, 3, 2, 2)[i], (.40, .30, 0, 0)[i], tall=tall, seed=seed)]
    if apples and i < 3:
        parts.append(fruit(C['apple_fruit'], set_, apples, .075, seed + 5, cover[i]))
    return M.join(parts)


@lru_cache(8)
def _grown(seed, tall, crown, foot, gap, step, stems, twig, size, more, lift, thick, lean, clouds, power, droop, base):
    """A tree or a bush from its root: `crown` = (radius, from, to, form) in metres, form: how the radius goes with the height."""
    R = np.random.default_rng(seed)
    radius, low, high, form = crown
    line, parent = [], []
    for s in range(stems):                                                   # the stem up to where the crown begins
        a = s * 2.4 + R.random()
        at = np.array([np.cos(a), np.sin(a), 0]) * foot * (stems > 1) * R.uniform(.4, 1.)
        way = unit(UP + np.array([np.cos(a), np.sin(a), 0]) * lean * (stems > 1) + R.normal(size=3) * (lean * .3, lean * .3, 0))
        k = max(int(low / step) + 2, 2)
        for j in range(k):
            line.append(at.copy() - (0, 0, .15 * (j == 0)))
            parent.append(-1 if j == 0 else len(line) - 2)
            way = unit(way + R.normal(size=3) * .05 + UP * .05)
            at = at + way * step
    line, parent = np.array(line), np.array(parent)
    lead = line[-1] - (line[-1] * (1, 1, 0)) * .5
    def inside(p):
        h = (p[:, 2] - low) / (high - low)
        r = np.hypot(p[:, 0] - lead[0], p[:, 1] - lead[1]) / radius
        return (h > 0) & (h < 1) & (r < np.interp(h, *form) * (1 + .30 * lumps(p, clouds, seed + 1)))
    goals = cloud(R, inside, (-radius * 1.5, -radius * 1.5, low), (radius * 1.5, radius * 1.5, high), gap)
    pos, par = colonise(R, line, goals, step, max(2.2 * radius, 2.), gap * .72, pull=(0, 0, .10 - droop))
    par[:len(line)] = parent
    wood = Wood(pos, par, 0, tip=thick, power=power, base=base)
    return wood, set_twigs(R, wood, twig, size=size, more=more, lift=lift, droop=droop, thick=max(.011, thick * 2.4))


BALL = ((0, .12, .35, .65, .88, 1), (.35, .80, 1., .95, .62, .15))
EGG = ((0, .10, .30, .55, .80, 1), (.30, .78, 1., .82, .48, .06))
BUSH = ((0, .15, .45, .75, 1), (.75, .95, 1., .80, .30))


def grown(C, much, seed, twigs, tall=9., radius=3., low=2.2, form=EGG, foot=.0, gap=.5, step=.22, stems=1, size=(.9, 1.25), more=1., lift=.35, thick=.004, lean=.0, clouds=2.2, power=2.35, droop=0., bark=None, level=None,
          cover=(1., .5, .22, .08), own=.38, base=None):
    """A tree (one stem) or a bush (several) that needs no generated trunk. bark: metres of the tile of its own bark (material 1); None: the strip of the sheet."""
    i = level if level is not None else int(np.argmin(np.abs(np.array(cover) - much)))
    wood, set_ = _grown(seed, tall, (radius, low, tall, form), foot, gap, step, stems, tuple(twigs), tuple(size), more, lift, thick, lean, clouds, power, droop, base)
    beat = np.random.default_rng(seed).random(len(wood.pos))
    strip = bark_uv(C['bark'])
    if bark:
        foot_ = wood.r[0]
        flare = lambda p, r: r * (1 + .9 * np.exp(-np.maximum(p[:, 2], 0) / (foot_ * 2.2)))           # noqa: E731    the foot spreads into the roots
        parts = [wood_mesh(wood, tile_uv(bark, max(round(foot_ * 6.28 / bark), 1)), THIN[i], SIDES[i], 1 + i // 2, beat, tall, mat=1, flare=flare, between=(.045, 9)),
                 wood_mesh(wood, strip, THIN[i], SIDES[i], 1 + i, beat, tall, between=(0, .045))]
    else:
        parts = [wood_mesh(wood, strip, THIN[i], SIDES[i], 1 + i, beat, tall)]
    p = M.join([*parts, dress(C, twigs, set_, cover[i], (3, 3, 2, 2)[i], (.40, .30, 0, 0)[i], own=own, tall=tall, seed=seed)])
    free = p['sway'][:, 0] > .03                                             # low twigs lie on the ground, they do not go into it
    p['v'][free, 2] = np.maximum(p['v'][free, 2], .012)
    return p


def cells_of(folder):
    return json.loads((Path(folder) / 'cells.json').read_text(encoding='utf8'))


def spruce(C, much, seed, tall=13., radius=2.5, low=.9, whorl=.30, boughs=8, size=1.15, bark=.6, level=None, cover=(1., .5, .22, .08)):
    """A spruce: one straight stem, boughs in rings that hang and turn up at their ends, flat sprays of needles on both their sides."""
    R = np.random.default_rng(seed)
    i = level if level is not None else int(np.argmin(np.abs(np.array(cover) - much)))
    z = np.r_[np.linspace(-.15, tall * .97, (14, 9, 6, 4)[i]), tall]
    r0 = tall * .0125
    r = r0 * np.clip(1 - z / tall, 0, 1) ** .85 + .004 + r0 * .8 * np.exp(-np.maximum(z, 0) / (r0 * 2.5))
    stem = np.c_[.05 * np.sin(z * .5 + seed), .05 * np.cos(z * .43), z]
    parts = [M.tube(stem, r, (10, 7, 5, 4)[i], tile_uv(bark, max(round(r0 * 6.28 / bark), 1)), sway=np.clip(.12 * (z / tall) ** 2, 0, 1), mat=1)]
    P, A, S, G, W, B, strip = [], [], [], [], [], [], bark_uv(C['bark'])
    height, turn = low, 0.
    while height < tall * .975:
        h = height / tall
        reach = radius * (1 - h) ** .82 * R.uniform(.82, 1.12) * min(1, .62 + (height - low) * .35)
        turn += 1.1
        for b in range(max(int(round(boughs * (1 - .35 * h))), 3)):
            a, l = turn + b / boughs * 6.28 * (1 + .35 * h) + R.normal() * .16, reach * R.uniform(.78, 1.15) + .12
            k = max(int(l / .19) + 2, 4)
            t, away = np.linspace(0, 1, k), np.array([np.cos(a), np.sin(a), 0])
            up = np.interp(h, (0, .5, .85, 1), (-.42, -.22, .20, .95))       # old boughs hang, young ones rise
            line = np.array([stem[:, 0][np.argmin(abs(z - height))], stem[:, 1][np.argmin(abs(z - height))], height]) + l * t[:, None] * away + UP * (l * (up * t + .30 * t ** 3))[:, None]
            beat = R.random()
            if i < 2 or l > (0, 0, 1.2, 9)[i]:
                parts.append(M.tube(line[:: 1 + i], np.linspace(.008 + .008 * l, .003, len(line[:: 1 + i])), (4, 3, 3, 3)[i], strip, sway=(.1, .45), phase=beat))
            d = unit(np.gradient(line, axis=0))
            across = unit(np.cross(d, UP))
            for j in range(1, k):
                if j < k - 1 and t[j] * l < .22:
                    continue
                for s in ((1, -1) if j < k - 1 else (0,)):
                    P.append(line[j])
                    A.append(d[j] * .75 + s * across[j] * R.uniform(.65, 1.) + UP * (-.10 + R.normal() * .08))
                    S.append(size * R.uniform(.8, 1.1) * min(1., .30 + .55 * l * (1 - .55 * t[j]) if s else .5 + .3 * l))
                    G.append(.38 + .62 * t[j] ** .8)
                    W.append(.15 + .5 * t[j] * min(l / 2, 1))
                    B.append(beat)
        height += whorl * R.uniform(.8, 1.2) * (1 - .45 * h)
    P, A, S, G, W, B = np.array(P), unit(np.array(A)), np.array(S), np.array(G), np.array(W), np.array(B)
    n = len(P)
    kind, noise, order = R.integers(3, size=n), R.normal(size=(n, 3)), R.permutation(n)
    on = np.sort(order[:int(n * cover[i])])
    more = min(cover[i] ** -.42, 3.)
    face = unit(UP + noise[on] * .28)
    side = unit(np.cross(A[on], face))
    F = np.stack([side, A[on], np.cross(side, A[on])], -1)
    out = unit(P[on] * (1, 1, 0) / radius + UP * .55)
    for k, name in enumerate(('spruce_a', 'spruce_b', 'spruce_c')):
        q = kind[on] == k
        parts.append(M.cards(C[name], P[on][q], F[q], S[on][q] * more, (3, 3, 2, 2)[i], .35, (.30, 0, 0, 0)[i], out=out[q], own=.45, grey=G[on][q], sway=(W[on][q], W[on][q] + .12), phase=B[on][q], flutter=.35))
    return M.join(parts)
