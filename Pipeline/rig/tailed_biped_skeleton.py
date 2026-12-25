"""Skeleton and weights of a biped without arms: a big head with an open jaw and jaw muscles, a small trunk, two
digitigrade legs, one straight tail. System python: numpy + scipy. No Blender; the Blender side is tailed_biped_rig_blender.py.

  python Pipeline/rig/tailed_biped_skeleton.py IN.npz OUT_DIR [--influences 8] [--plan PLAN.json] [--parts PARTS.npz]

IN.npz: V (n, 3), T (m, 3) of the low in metres, one closed surface, ground z = 0, head toward -Y, the creature's left
toward +X, in its rest pose: standing, tail straight, mouth open. No part map, no vertex index and no size is assumed:
every joint comes from sections of the surface, every length from the height H.
  legs    level sections followed up from each foot: hock at the hindmost edge, knee at the foremost centre, ankle where
          the shank widens into the foot; hip inside the bulge that ends the thigh; toes from the claw tips (far ends of
          the foot by surface distance) down to where their rings join.
  tail    upright sections from the tip forward to the step where the pelvis begins; TAIL bones of equal length.
  trunk   the line pelvis - back of the head at 60 % of the height of each section: pelvis, spine, chest, neck.
  head    from where the jaw muscles have narrowed to the ribs, to the muzzle.
  jaw     palate and floor of the mouth fitted in the middle section; the hinge lies on their bisector, HINGE of the way
          from the throat to the back of the head. shut_deg is the largest closing turn at which no triangle of the
          lower jaw, teeth and gum, crosses one of the upper jaw, less half a degree; read again on the skinned mesh.
  teeth   found one by one from their tips; a tooth and the ring of gum round it (collar) hang rigidly on their own jaw.
  muscles masseter_01 from under the skull plate to the belly (the widest point of the cheek), masseter_02 from the jaw to
          the same point: a bow (tailed_biped_pose.Rig.bow).
Bones are ours: root, pelvis, spine, chest, neck, head, jaw, masseter_01-02, tail_01-NN, thigh, shin, hock, foot,
toeK_0J, and the sockets mount (rider, on the back) and mouth (breath, at the throat).
Weights: the parts by position (mouth before its corner is two separate pieces, so a tooth is rigid with its jaw; the
cheek from the plate edge to the jaw along the bow; trunk along the line; thigh by distance from its axis), diffused over
the surface, then evened where a ROM pose turns a triangle over or doubles an edge (`iron`), cut to --influences.
PLAN.json (optional): {"joints": {bone: {"head": [x, y, z], "tail": [x, y, z]}}} replaces single joints before the weights.
Writes OUT_DIR/skeleton.json and OUT_DIR/weights.npz (rows, cols, vals: vertex, deform bone, weight)."""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix, diags
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mesh_crossings  # noqa: E402
import rom_skin_metrics  # noqa: E402
from hexapod_skeleton import diffuse, ramp  # noqa: E402
from tailed_biped_pose import Rig, X, rom  # noqa: E402
from winged_biped_pose import skin  # noqa: E402
from winged_biped_skeleton import chain  # noqa: E402

TAIL = 8
HINGE = 0.22                    # of the way from the throat to the back of the head: near the corner of the mouth, whose folds
ARM = 0.12                      # would be sheared by a hinge further back; the muscle pulls this share of the height before it
MARKS = (0.0, 0.30, 0.56, 0.80)  # pelvis, spine, chest, neck along the line hips - back of the head
SOFT = 0.030                    # share of the height over which soft skin blends (diffusion width)
HARD = ('head', 'jaw')


PULL = 3.6              # times its rest length: an edge pulled further counts as badly as a triangle that turns over
# parts of a named low that hang on one bone, and those that go as a piece with the bone under them
STIFF = {'tooth_low': 'jaw', 'tooth_up': 'head', 'carapace': 'head'}                     # the gum is rigid as far as the lip allows (weigh)
PIECES = ('spike', 'claw')


class Unfit(ValueError):
    pass


class Surface:
    def __init__(self, V, T):
        self.V, self.T = np.asarray(V, float), np.asarray(T, np.int64)
        e = np.concatenate([self.T[:, [0, 1]], self.T[:, [1, 2]], self.T[:, [2, 0]]])
        self.edges = np.unique(np.sort(e, 1), axis=0)
        self.length = np.linalg.norm(self.V[self.edges[:, 0]] - self.V[self.edges[:, 1]], axis=1)
        n, i, j, w = len(self.V), *self.edges.T, self.length
        self.G = coo_matrix((np.r_[w, w], (np.r_[i, j], np.r_[j, i])), (n, n)).tocsr()
        self.H = float(np.ptp(self.V[:, 2]))
        if connected_components(self.G)[0] != 1:
            raise Unfit(f'the body must be one connected surface, found {connected_components(self.G)[0]} pieces')

    def loops(self, axis, at):
        """The closed outlines of a section: [{'P' points, 'S' pieces (k, 2, 3), 'lo', 'hi', 'mid', 'area'}]."""
        s = self.V[:, axis] - at
        s = np.where(np.abs(s) < 1e-9, 1e-9, s)
        t = self.T[(s[self.T].min(1) < 0) & (s[self.T].max(1) > 0)]
        if not len(t):
            return []
        ends = []
        for i, j in ((0, 1), (1, 2), (2, 0)):
            a, b = t[:, i], t[:, j]
            cross = s[a] * s[b] < 0
            ends.append(np.where(cross, np.minimum(a, b) * len(self.V) + np.maximum(a, b), -1))
        ends = np.sort(np.stack(ends, 1), 1)[:, 1:]                   # every cut triangle has two cut edges
        key, inv = np.unique(ends, return_inverse=True)
        inv = inv.reshape(-1, 2)
        a, b = key // len(self.V), key % len(self.V)
        P = self.V[a] + (self.V[b] - self.V[a]) * (s[a] / (s[a] - s[b]))[:, None]
        n = len(key)
        count, label = connected_components(coo_matrix((np.ones(len(inv)), inv.T), (n, n)), directed=False)
        u, v = [k for k in range(3) if k != axis]
        normal = np.cross(self.V[t[:, 1]] - self.V[t[:, 0]], self.V[t[:, 2]] - self.V[t[:, 0]])
        out = []
        for c in range(count):
            q, seg = P[label == c], label[inv[:, 0]] == c
            p0, p1, nn = P[inv[seg, 0]], P[inv[seg, 1]], normal[seg]
            m, d = (p0 + p1) / 2, p1 - p0
            side = np.sign(d[:, v] * nn[:, u] - d[:, u] * nn[:, v])     # the outward normal gives the turn of each piece
            area = abs(0.5 * float((side * (m[:, u] * d[:, v] - m[:, v] * d[:, u])).sum()))
            out.append({'P': q, 'S': np.stack([p0, p1], 1), 'lo': q.min(0), 'hi': q.max(0), 'mid': (q.min(0) + q.max(0)) / 2, 'area': area})
        return out

    def island(self, keep, seed):
        """The vertices of `keep` (bool) joined to vertex `seed` through kept ones."""
        ids = np.flatnonzero(keep)
        label = connected_components(self.G[ids][:, ids])[1]
        return ids[label == label[np.searchsorted(ids, seed)]]

    def far(self, starts, limit=np.inf, inside=None):
        if inside is None:
            return dijkstra(self.G, indices=starts, min_only=True, limit=limit)
        ids = np.flatnonzero(inside)
        out = np.full(len(self.V), np.inf)
        out[ids] = dijkstra(self.G[ids][:, ids], indices=np.searchsorted(ids, starts), min_only=True, limit=limit)
        return out


# ---------------------------------------------------------------- joints

def trace_leg(m, sign):
    """Level sections of one leg from above the foot up to where it joins the body: rows z, centre x, y, front, back, area."""
    V, H = m.V, m.H
    foot = V[(V[:, 2] < 0.05 * H) & (V[:, 0] * sign > 0)]
    if len(foot) < 8:
        raise Unfit('no foot on the ground on the ' + ('left' if sign > 0 else 'right'))
    at, rows = (foot[:, :2].min(0) + foot[:, :2].max(0)) / 2, []
    for z in np.arange(0.07, 0.75, 0.0125) * H:
        own = [q for q in m.loops(2, z) if q['lo'][0] * q['hi'][0] > 0 and q['mid'][0] * sign > 0 and q['area'] > 2e-4 * H * H]
        if not own:
            break
        best = min(own, key=lambda q: np.linalg.norm(q['mid'][:2] - at))
        if np.linalg.norm(best['mid'][:2] - at) > 0.14 * H:
            break
        at = best['mid'][:2]
        rows.append([z, *at, best['lo'][1], best['hi'][1], best['area']])
    if len(rows) < 12:
        raise Unfit('a leg could not be followed up from its foot')
    return np.array(rows)


def toes_of(m, own, ankle, sign):
    """The toes of a foot: [(root, claw base, tip vertex)], the front ones from the outside in, then the rear ones."""
    V, H = m.V, m.H
    inside = np.zeros(len(V), bool)
    inside[own] = True
    top = own[V[own, 2] > V[own, 2].max() - 0.02 * H]
    d = m.far(top, inside=inside)
    most, tips = d[own].max(), []
    for v in own[np.argsort(-d[own])]:
        if d[v] < 0.45 * most:
            break
        near = m.far([v], limit=0.028 * H, inside=inside)
        patch = V[np.isfinite(near)]
        if all(gap[v] > 0.45 * most for _, gap in tips) and np.linalg.norm(np.ptp(patch, axis=0)) < 0.050 * H:   # pointed
            tips.append((v, m.far([v], inside=inside)))
    out, step, e = [], 0.010 * H, m.edges[inside[m.edges].all(1)]
    for v, gap in tips:
        line, wide, (g0, g1) = [], [], gap[e].T
        for k in range(1, 60):                                       # the ring at a distance from the tip, cut through the edges:
            cut_ = np.flatnonzero((g0 < k * step) != (g1 < k * step))      # a claw of few vertices has a whole one too
            if len(cut_) < 3:
                continue
            i, j = e[cut_].T
            ring = V[i] + ((k * step - g0[cut_]) / (g1[cut_] - g0[cut_]))[:, None] * (V[j] - V[i])
            size = np.linalg.norm(np.ptp(ring, axis=0))
            if len(wide) > 4 and size > 0.13 * H:
                break                                                 # the rings of two toes have met: the root
            line.append((ring.min(0) + ring.max(0)) / 2)
            wide.append(size)
        line, wide = np.array(line), np.array(wide)
        if len(line) < 4 or np.linalg.norm(line[-1] - V[v]) < 0.07 * H:  # a knuckle or a pad, not a toe
            continue
        claw = int(np.argmax(wide > 0.72 * np.percentile(wide, 85)))
        out.append((line[-1], line[int(np.clip(claw, 0.3 * len(line), 0.65 * len(line)))], int(v)))
    front = sorted((t for t in out if V[t[2]][1] < t[0][1]), key=lambda t: -sign * V[t[2]][0])
    return front + sorted((t for t in out if V[t[2]][1] >= t[0][1]), key=lambda t: -sign * V[t[2]][0]), len(front)


def mouth_of(m, back):
    """Palate and floor lines of the mouth (slope, value at y = 0), the end of the throat and the corner before which the
    two jaws are separate pieces, with the vertices of each."""
    V, H = m.V, m.H
    front = V[:, 1].min()
    rows, seen = [], False
    for y in np.arange(front + 0.02 * H, back, 0.01 * H):
        s = np.sort([z for q in m.loops(1, y) for z in _at_middle(q)])
        if len(s) >= 4:
            k = int(np.argmax(np.diff(s)[1:-1])) + 1                   # the widest gap between two pieces of flesh
            if s[k + 1] - s[k] > 0.03 * H:
                rows.append((y, s[k], s[k + 1]))
                seen = True
                continue
        if seen:
            break
    if len(rows) < 12:
        raise Unfit('no open mouth in the middle section')
    rows = np.array(rows)
    throat = float(rows[-1, 0])
    use = rows[(rows[:, 0] > rows[0, 0] + 0.30 * np.ptp(rows[:, 0])) & (rows[:, 0] < rows[0, 0] + 0.85 * np.ptp(rows[:, 0]))]
    floor, palate = (np.polyfit(use[:, 0], use[:, i], 1) for i in (1, 2))
    y = throat
    while y > front + 0.05 * H:
        keep = V[:, 1] < y
        ids = np.flatnonzero(keep)
        mid = np.polyval(floor, V[ids, 1]) * 0.5 + np.polyval(palate, V[ids, 1]) * 0.5
        far = V[ids, 2] - mid
        up, low = m.island(keep, ids[far.argmax()]), m.island(keep, ids[far.argmin()])
        if not np.intersect1d(up, low).size and len(up) + len(low) > 0.9 * len(ids):
            return palate, floor, throat, float(y), up, low
        y -= 0.007 * H
    raise Unfit('the upper and the lower jaw are never apart')


def teeth_of(m, notes, collar=0.020):
    """Every tooth with the ring of gum round it: [{'jaw': 'head' or 'jaw', 'tip', 'long' metres, 'ids' tooth and collar,
    'own' the tooth alone}]. The mouth is flooded from the tips (the height over the line of its own gum, the highest vertex
    first): a tooth is what grows from one tip until it meets the next tooth or gets wider than a tooth."""
    V, H = m.V, m.H
    y = V[:, 1]
    palate, floor = np.polyval(notes['palate_line'], y), np.polyval(notes['floor_line'], y)
    start, near = np.unique(np.r_[m.edges[:, 0], m.edges[:, 1]], return_counts=True)[1], np.r_[m.edges[:, 1], m.edges[:, 0]]
    near = near[np.argsort(np.r_[m.edges[:, 0], m.edges[:, 1]], kind='stable')]
    start = np.r_[0, np.cumsum(start)]
    lips, low_side, out = y < notes['mouth_corner_y'] + 0.06 * H, V[:, 2] < (palate + floor) / 2, []
    apart = np.flatnonzero(y < notes['mouth_corner_y'])               # before the corner a long tooth may cross the middle
    label = connected_components(m.G[apart][:, apart], directed=False)[1]
    for c in np.flatnonzero(np.bincount(label) > 0.02 * len(apart)):
        low_side[apart[label == c]] = low_side[apart[label == c]].mean() > 0.5

    def across(P, tip):
        """Width of a tooth square to its own axis."""
        d = unit(P.mean(0) - tip)
        return float(np.linalg.norm(np.ptp((P - tip) - np.outer((P - tip) @ d, d), axis=0)))
    for jaw, high, side in (('head', palate - V[:, 2], ~low_side), ('jaw', V[:, 2] - floor, low_side)):
        over = np.flatnonzero(lips & side & (high > -0.02 * H))
        order = over[np.argsort(-high[over])]
        up, pool, done = np.full(len(V), -1), {}, []
        for v in order:
            roots = {up[k] for k in near[start[v]:start[v + 1]] if up[k] >= 0}
            for r in list(roots):
                while up[r] != r:
                    roots.discard(r)
                    r = up[r]
                    roots.add(r)
            if not roots:
                up[v] = v
                pool[v] = [[v], False]
                continue
            tall = [r for r in roots if not pool[r][1] and high[r] - high[v] > 0.010 * H]
            keep = max(roots, key=lambda r: high[r])
            met = len(tall) > 1 or any(pool[r][1] for r in roots)
            for r in tall:
                wide = across(V[pool[r][0]], V[r])
                if met or wide > max(0.034 * H, 0.62 * (high[r] - high[v])):
                    done.append((r, pool[r][0], high[r] - high[v], wide))
                    pool[r][1] = True
            for r in roots - {keep}:
                up[r] = keep
                pool[keep][0] = pool[keep][0] + pool[r][0]
                pool[keep][1] |= pool[r][1]
            up[v] = keep
            pool[keep][0].append(v)
        for r, own, long_, wide in done:
            peak = high[near[start[r]:start[r + 1]]].max() < high[r]     # not the edge of the flooded part
            if not peak or len(own) < 4 or long_ < 0.60 * wide:
                continue
            ids = np.flatnonzero(np.isfinite(m.far(own, limit=collar * H)))
            out.append({'jaw': jaw, 'tip': V[r], 'long': float(long_), 'ids': ids, 'own': np.array(own)})
    return sorted(out, key=lambda t: (t['jaw'], t['tip'][0]))


def _at_middle(q):
    """Heights, rising, at which an outline of an upright section crosses the middle plane (a hair beside x = 0)."""
    a, b = q['S'][:, 0], q['S'][:, 1]
    x = a[:, 0] - 1e-5, b[:, 0] - 1e-5
    on = x[0] * x[1] < 0
    return np.sort((a[:, 2] + (b[:, 2] - a[:, 2]) * x[0] / np.where(on, x[0] - x[1], 1))[on])


def plate_edge(m, floor, y0, y1):
    """The lower edge of the skull plate over the cheek as a line z(y): in every upright strip the first dent above the
    belly of the muscle. Falls back to None when the skull carries no plate."""
    V, H = m.V, m.H
    found = []
    for y in np.arange(y0, y1, 0.012 * H):
        for sign in (1, -1):
            v = V[(np.abs(V[:, 1] - y) < 0.010 * H) & (V[:, 0] * sign > 0)]
            z = np.arange(np.polyval(floor, y), v[:, 2].max(), 0.009 * H)
            w = np.array([np.abs(v[near, 0]).max() if (near := np.abs(v[:, 2] - k) < 0.007 * H).any() else np.nan for k in z])
            if np.isfinite(w).sum() < 12:
                continue
            w = np.interp(np.arange(len(w)), np.flatnonzero(np.isfinite(w)), w[np.isfinite(w)])
            top = int(w[: max(4, len(w) * 2 // 3)].argmax())
            for i in range(top + 2, len(w) - 2):
                if w[i] <= w[i - 1] and w[i + 1: i + 5].max(initial=0) > w[i] + 0.006 * H:
                    found.append((y, z[i]))
                    break
    if len(found) < 6:
        return None
    y, z = np.array(found).T
    i, j = np.triu_indices(len(y), 1)
    ok = np.abs(y[i] - y[j]) > 0.02 * H
    slope = float(np.median((z[i] - z[j])[ok] / (y[i] - y[j])[ok]))       # Theil and Sen: a spike does not turn it
    return np.array([slope, float(np.median(z - slope * y))])


def measure(m, plan=None):
    """{bone: [head, tail, parent, deform]} in parent-first order and the notes of the measurement."""
    V, H = m.V, m.H
    bones, notes = {}, {'height_m': round(H, 4)}

    def add(name, head, tail, parent, deform=True):
        bones[name] = [np.asarray(head, float), np.asarray(tail, float), parent, deform]
    legs = {}
    for q, sign in (('l', 1), ('r', -1)):
        r = trace_leg(m, sign)
        low = r[:, 0] < 0.40 * H
        k = int(np.argmin(np.where(r[:, 0] > 0.2 * H, r[:, 2], 9)))       # knee: the foremost centre
        h = int(np.argmax(np.where(np.arange(len(r)) < k, r[:, 4], -9)))    # hock: the hindmost edge below it
        thin = r[:h + 1, 5].min()
        a = int(np.flatnonzero(r[:h + 1, 5] < 1.35 * thin)[0])
        if not (0 < h < k and low[h]):
            raise Unfit('the leg has no knee in front of a hock')
        legs[q] = {'rows': r, 'knee': np.array([r[k, 1], r[k, 2], r[k, 0]]), 'hock': np.array([r[h, 1], r[h, 2] + 0.15 * (r[h, 4] - r[h, 2]), r[h, 0]]),
                   'ankle': np.array([r[a, 1], r[a, 2], r[a, 0]]), 'top': r[-1, 0], 'sign': sign}
    # tail: from the tip forward to the step into the pelvis
    tip = V[V[:, 1].argmax()]
    ys, half, mid = np.arange(tip[1] - 0.03 * H, max(l['knee'][1] for l in legs.values()), -0.0125 * H), [], []
    root = None
    for y in ys:
        own = [q for q in m.loops(1, y) if q['lo'][0] * q['hi'][0] < 0]
        q = max(own, key=lambda q: q['area']) if own else None
        w = (q['hi'][0] - q['lo'][0]) / 2 if q else half[-1]
        if len(half) > 8 and w > 1.45 * max(half[-4:]) and w > 0.08 * H or len(half) > 8 and w > 1.7 * np.median(half[-8:]) and w > 0.08 * H:
            root = y
            break
        half.append(w)
        mid.append(q['mid'][2] if q else mid[-1])
    if root is None:
        raise Unfit('no step from the tail into the pelvis')
    root += 0.0125 * H
    tail_z = np.poly1d(np.polyfit(ys[:len(mid)], mid, 2))
    # hips: the bulge at the upper end of each thigh
    base = np.array([0, root, tail_z(root)])
    for q, l in legs.items():
        knee, x0 = l['knee'], 0.78 * abs(l['knee'][0])
        d = base[1:] - knee[1:]
        d = d / np.linalg.norm(d)
        own = (V[:, 0] * l['sign'] > x0) & (V[:, 1] > knee[1] - 0.02 * H) & (V[:, 1] < root + 0.05 * H) & (V[:, 2] > knee[2])
        P = V[own][:, 1:] - knee[1:]
        s, off = P @ d, P @ np.array([-d[1], d[0]])
        half_way = np.abs(s - 0.5 * s.max()) < 0.1 * s.max()
        thick = np.ptp(np.percentile(off[half_way], [4, 96])) / 2
        end = s > 0.93 * s.max()
        at = knee[1:] + d * (s.max() - 0.75 * thick) + np.array([-d[1], d[0]]) * np.clip(np.median(off[end]), -0.15 * thick, 0.15 * thick)
        skin_x = np.percentile(np.abs(V[own][np.abs(s - (s.max() - 0.75 * thick)) < 0.03 * H][:, 0]), 95)
        l.update(hip=np.array([l['sign'] * max(skin_x - 0.85 * thick, 0.55 * abs(knee[0])), *at]), thick=float(thick))
    hip_y = float(np.mean([l['hip'][1] for l in legs.values()]))
    # trunk line and the back of the head
    knee_y = float(np.mean([l['knee'][1] for l in legs.values()]))
    ys = np.arange(root, V[:, 1].min() + 0.5 * np.ptp(V[:, 1]) * 0.6, -0.0125 * H)
    line, width = [], []
    for y in ys:
        own = [q for q in m.loops(1, y) if q['lo'][0] * q['hi'][0] < 0]
        q = max(own, key=lambda q: q['area'])
        low_z, high_z = _at_middle(q)[[0, -1]]
        line.append(low_z + 0.60 * (high_z - low_z))
        band = q['P'][np.abs(q['P'][:, 2] - line[-1] + 0.02 * H) < 0.05 * H]
        width.append(np.abs(band[:, 0]).max(initial=0))
    line, width = np.array(line), np.array(width)
    axis = np.poly1d(np.polyfit(ys[ys > knee_y - 0.12 * H], line[ys > knee_y - 0.12 * H], 1))
    ribs = width[(ys < hip_y - 0.05 * H) & (ys > knee_y - 0.04 * H)].min()
    ahead = ys < knee_y
    wide = width[ahead].max()
    back = float(ys[ahead][np.argmax(width[ahead] > ribs + 0.28 * (wide - ribs))])
    palate, floor, throat, corner, up, low = mouth_of(m, back)
    notes.update(back_of_head_y=round(back, 4), throat_y=round(throat, 4), mouth_corner_y=round(corner, 4),
                 gape_deg=round(float(np.degrees(np.arctan(palate[0]) - np.arctan(floor[0])) * -1), 2))
    on = lambda y: np.array([0.0, y, float(axis(y))])
    add('root', (0, 0, 0), (0, 0.25 * H, 0), None, False)
    start = on(hip_y + 0.3 * (root - hip_y))
    marks = [start + (on(back) - start) * f for f in MARKS] + [on(back)]
    for name, a, b, parent in zip(('pelvis', 'spine', 'chest', 'neck'), marks[:-1], marks[1:], ('root', 'pelvis', 'spine', 'chest')):
        add(name, a, b, parent)
    nose = V[up][V[up][:, 1].argmin()] * [0, 1, 1]
    nose[2] = np.polyval(palate, nose[1]) + 0.25 * (V[up][V[up][:, 1] < nose[1] + 0.1 * H][:, 2].max() - np.polyval(palate, nose[1]))
    add('head', marks[-1], nose, 'neck')
    y = throat + HINGE * (back - throat)
    hinge = np.array([0, y, 0.5 * np.polyval(palate, y) + 0.5 * np.polyval(floor, y)])
    chin = V[low][V[low][:, 1].argmin()] * [0, 1, 1]
    add('jaw', hinge, chin, 'head')
    notes['shut_deg'], notes['touch_deg'] = closing(m, up, low, hinge)
    # teeth, and the jaw muscles
    edge = plate_edge(m, floor, corner, back - 0.02 * H)
    notes['plate_edge_measured'] = edge is not None
    if edge is None:
        edge = palate + np.array([0, 0.09 * H])
    notes.update(plate_line=edge.round(4).tolist(), floor_line=floor.round(4).tolist(), palate_line=palate.round(4).tolist())
    teeth = teeth_of(m, notes)
    notes['teeth'] = {'upper': sum(t['jaw'] == 'head' for t in teeth), 'lower': sum(t['jaw'] == 'jaw' for t in teeth),
                      'longest_mm': round(1000 * max((t['long'] for t in teeth), default=0), 1)}
    if min(notes['teeth']['upper'], notes['teeth']['lower']) < 1:
        raise Unfit('a jaw without teeth')
    low_end, belly = max(hinge[1] - ARM * H, corner), {}
    for q, sign in (('l', 1), ('r', -1)):                             # the widest point of the middle of the muscle: nearer to
        part = (V[:, 2] - np.polyval(floor, V[:, 1])) / np.maximum(np.polyval(edge - floor, V[:, 1]), 0.02 * H)    # an end it has no bow
        v = V[(V[:, 0] * sign > 0) & (np.abs(V[:, 1] - low_end - 0.03 * H) < 0.05 * H) & (part > 0.3) & (part < 0.7)]
        belly[q] = v[np.argsort(-np.abs(v[:, 0]))[:max(8, len(v) // 60)]].mean(0)
    both = (belly['l'] + belly['r'])[1:] / 2                           # one height for both, so that they work alike
    for q in 'lr':
        wide = belly[q][0]
        o, i = (np.array([0.66 * wide, y, z]) for y, z in ((low_end + 0.06 * H, np.polyval(edge, low_end + 0.06 * H)),
                                                          (low_end, np.polyval(floor, low_end) - 0.03 * H)))
        add('masseter_01_' + q, o, (0.90 * wide, *both), 'head')
        add('masseter_02_' + q, i, (0.90 * wide, *both), 'jaw')
    for k, y in enumerate(np.linspace(root, tip[1], TAIL + 1)[:-1]):
        end = root + (tip[1] - root) * (k + 1) / TAIL
        add(f'tail_{k + 1:02d}', (0, y, tail_z(y)), (0, end, tail_z(end) if k < TAIL - 1 else tip[2]), f'tail_{k:02d}' if k else 'pelvis')
    notes['toes'] = {}
    for q, l in legs.items():
        add('thigh_' + q, l['hip'], l['knee'], 'pelvis')
        add('shin_' + q, l['knee'], l['hock'], 'thigh_' + q)
        add('hock_' + q, l['hock'], l['ankle'], 'shin_' + q)
        own = m.island((V[:, 2] < l['ankle'][2]) & (V[:, 0] * l['sign'] > 0), np.where((V[:, 2] < 0.05 * H) & (V[:, 0] * l['sign'] > 0))[0][0])
        toes, front = toes_of(m, own, l['ankle'], l['sign'])
        if not front:
            raise Unfit('a foot without a front toe')
        ball = np.mean([t[0] for t in toes[:front]], 0)
        ball[2] = min(ball[2], 0.05 * H)
        add('foot_' + q, l['ankle'], ball, 'hock_' + q)
        for k, (r, c, t) in enumerate(toes, 1):
            add(f'toe{k}_01_{q}', r, c, 'foot_' + q)
            add(f'toe{k}_02_{q}', c, V[t], f'toe{k}_01_{q}')
        notes['toes'][q] = {'front': front, 'rear': len(toes) - front}
        notes['leg_joins_body_z_' + q] = round(float(l['top']), 4)
    seat = (marks[1] + marks[2]) / 2
    top = V[(np.abs(V[:, 0]) < 0.05 * H) & (np.abs(V[:, 1] - seat[1]) < 0.05 * H), 2].max()
    add('mount', (0, seat[1], top), (0, seat[1], top + 0.15 * H), 'chest', False)
    mouth = np.array([0, throat, 0.5 * np.polyval(palate, throat) + 0.5 * np.polyval(floor, throat)])
    aim = unit(0.5 * nose + 0.5 * chin - mouth)
    add('mouth', mouth - 0.03 * H * aim, mouth + 0.12 * H * aim, 'head', False)
    for name, joint in ((plan or {}).get('joints') or {}).items():
        if name not in bones:
            raise Unfit(f'plan joint {name} is not a bone of this skeleton')
        for i, key in enumerate(('head', 'tail')):
            if key in joint:
                bones[name][i] = np.asarray(joint[key], float)
    keep = {'corner': corner, 'throat': throat, 'back': back, 'palate': palate, 'floor': floor, 'edge': edge, 'up': up, 'low': low, 'root': root, 'teeth': teeth,
            'thick': {q: l['thick'] for q, l in legs.items()}, 'top': {q: l['top'] for q, l in legs.items()}}
    return bones, notes, keep


def unit(v):
    return np.asarray(v, float) / (np.linalg.norm(v) + 1e-12)


def closing(m, up, low, hinge, step=0.25):
    """(degrees the jaw may close, degrees at which a triangle of the lower jaw first crosses the upper jaw): teeth against
    teeth and teeth against the opposite gum, half a degree before the first touch."""
    inside = lambda ids: m.T[np.isin(m.T, ids).all(1)]
    A, B = inside(low), inside(up)
    for a in np.arange(step, 45, step):
        P = m.V.copy()
        P[low] = hinge + (m.V[low] - hinge) @ X(float(a)).T
        if len(mesh_crossings.pairs(P, A, B)):
            return round(float(max(a - 0.5, 0)), 2), float(a)
    raise Unfit('the jaw closes without ever meeting the skull')


# ---------------------------------------------------------------- weights

def weigh(m, bones, notes, keep, influences, parts=None, soft=0.04):
    V, H, n = m.V, m.H, len(m.V)
    deform = [b for b, v in bones.items() if v[3]]
    col = {b: i for i, b in enumerate(deform)}
    head = lambda b: bones[b][0]
    y, x = V[:, 1], np.abs(V[:, 0])
    W = np.zeros((n, len(deform)))
    # along the body: head, neck, chest, spine, pelvis, tail
    tails = [b for b in deform if b.startswith('tail_')]
    line = ['head', 'neck', 'chest', 'spine', 'pelvis'] + tails
    cuts = [bones['head'][0][1], bones['neck'][0][1], bones['chest'][0][1], bones['spine'][0][1], keep['root']] + [head(b)[1] for b in tails[1:]]
    S = np.ones((n, len(line)))
    for i, c in enumerate(cuts):
        reach = 0.045 * H if i < 5 else 0.030 * H
        k = ramp(y, c - reach, c + reach)
        S[:, i + 1:] *= k[:, None]
        S[:, :i + 1] *= (1 - k)[:, None]
    for i, b in enumerate(line):
        W[:, col[b]] = S[:, i]
    # the crest hangs over the nape: what is nearer to the skull than to the back by the surface belongs to the skull
    skull = np.flatnonzero((y < keep['back'] - 0.10 * H) & (V[:, 2] > np.polyval(keep['edge'], y) + 0.02 * H))
    rump = np.flatnonzero((y > bones['chest'][0][1]) & (y < keep['root']) & (V[:, 2] > np.polyval(keep['palate'], y) - 0.05 * H))
    lid, nape = overhang(m, keep['back'] - 0.06 * H, bones['pelvis'][0][1], skull)
    d_skull, d_rump = m.far(np.union1d(skull, lid)), m.far(np.union1d(np.setdiff1d(rump, lid), nape))
    crest = d_skull < 0.80 * d_rump
    over = crest & (V[:, 2] > np.polyval(keep['edge'], y)) & (y > keep['throat'])
    W[over] = 0
    W[over, col['head']] = 1
    # head, cheek and jaw between the plate edge and the jaw line
    floor, palate, edge = (np.polyval(keep[k], y) for k in ('floor', 'palate', 'edge'))
    side = ramp(x, 0.13 * H, 0.21 * H)
    top = palate + (edge - palate) * side
    t = (V[:, 2] - floor) / np.maximum(top - floor, 0.02 * H)
    hinge = head('jaw')
    hold = 1 - ramp(y, hinge[1] - 0.10 * H, hinge[1] + 0.10 * H)          # the jaw ends behind its hinge
    h = W[:, col['head']] * ~over
    share = (1 - ramp(t, 0.05, 0.95)) * hold * h
    for q in 'lr':
        o, b, i = head('masseter_01_' + q), bones['masseter_01_' + q][1], head('masseter_02_' + q)
        own = V[:, 0] * o[0] > 0
        # a tent over the belly of the bow, wide along the muscle, gone at the plate edge, the jaw line, the corner and the nape
        lam = ramp(x, 0.55 * abs(b[0]), 0.88 * abs(b[0])) * own * ramp(y, keep['corner'] - 0.02 * H, keep['corner'] + 0.10 * H) \
            * (1 - ramp(y, keep['back'] - 0.16 * H, keep['back'] + 0.0 * H)) * ramp(t, -0.10, 0.30) * (1 - ramp(t, 0.70, 1.0)) * 0.85 * h
        upper = ramp(t, 0.25, 0.75)
        for name, w in (('masseter_01_' + q, lam * upper), ('masseter_02_' + q, lam * (1 - upper))):
            W[:, col[name]] = w
    muscle = W[:, [col[b] for b in deform if b.startswith('masseter')]].sum(1)
    rest = np.maximum(h - muscle, 0)
    jaw = np.minimum(share, h) / np.maximum(h, 1e-9) * rest
    W[:, col['jaw']] = jaw
    W[:, col['head']] = np.where(over, 1, rest - jaw)
    # legs: thigh by the distance from its axis, below the join by the height along the leg
    for q in 'lr':
        J = np.array([head(b + '_' + q) for b in ('thigh', 'shin', 'hock', 'foot')] + [bones['foot_' + q][1]])
        own = V[:, 0] * J[0, 0] > 0
        a, d = J[0], J[1] - J[0]
        s = ((V - a) @ d) / (d @ d)
        off = np.linalg.norm(V - a - np.clip(s, 0, 1)[:, None] * d, axis=1) / keep['thick'][q]
        thigh = (1 - ramp(off, 1.05, 1.75)) * ramp(s, -0.30, 0.25) * ramp(x, 0.20 * abs(a[0]), 0.75 * abs(a[0])) * own * (y > keep['back'] + 0.02 * H)
        # the free leg: what hangs together under its join, as long as that is a leg and does not run on into the jaw
        high, sole = keep['top'][q], np.flatnonzero((V[:, 2] < 0.05 * H) & own)[0]
        while True:
            free = np.zeros(n, bool)
            free[m.island((V[:, 2] < high) & own, sole)] = True
            shank = free & (V[:, 2] > J[3, 2])
            if high <= J[2, 2] or np.minimum(_to_segment(V[shank], *J[:3]), _to_segment(V[shank], *J[1:4])).max(initial=0) < 1.5 * keep['thick'][q]:
                break
            high -= 0.005 * H
        thigh = np.where(free, 1.0, thigh)
        W *= (1 - thigh)[:, None]
        ids = np.flatnonzero(thigh > 0)
        names = [b + '_' + q for b in ('thigh', 'shin', 'hock', 'foot')]
        L = chain(V[ids], J, 0.035 * H)
        for i, b in enumerate(names):
            W[ids, col[b]] += thigh[ids] * L[:, i]
        # toes: from the ring where they part, each with its claw rigid
        foot = np.flatnonzero(free & (V[:, 2] < J[3, 2]))
        toes = [b for b in deform if b.startswith('toe') and b.endswith('_01_' + q)]
        far = np.stack([_to_segment(V[foot], head(b), bones[b][1], bones[b.replace('_01_', '_02_')][1]) for b in toes], 1)
        k = far.argmin(1)
        for i, b in enumerate(toes):
            c = b.replace('_01_', '_02_')
            v = foot[k == i]
            r, e = head(b), bones[b][1]
            u = ((V[v] - r) @ unit(e - r)) / np.linalg.norm(e - r)
            w = ramp(u, -0.25, 0.45)
            f = bones[c][1] - e
            g = ramp(((V[v] - e) @ unit(f)) / np.linalg.norm(f), -0.12, 0.12)
            W[v] *= (1 - w)[:, None]
            W[v, col[b]] += w * (1 - g)
            W[v, col[c]] += w * g
    W /= np.maximum(W.sum(1, keepdims=True), 1e-12)
    # soft skin blends over the surface; the two jaws before the corner, the plate and the claws stay on one bone
    rigid = np.full(n, -1)
    for ids, other, b in ((keep['up'], keep['low'], 'head'), (keep['low'], keep['up'], 'jaw')):
        rigid[ids[~np.isfinite(m.far(other, limit=soft * H)[ids])]] = col[b]      # the lip that joins the jaws stays soft
    plate = ~np.isfinite(m.far(keep['low'], limit=soft * H))
    rigid[plate & (over & (d_skull < 0.60 * d_rump) | (y < keep['back'] - 0.06 * H) & (V[:, 2] > edge + 0.01 * H))] = col['head']
    for t in keep['teeth']:
        rigid[t['ids']] = col[t['jaw']]
    for b in deform:
        if b.startswith('toe') and '_02_' in b:
            rigid[W[:, col[b]] > 0.98] = col[b]
    claws = [b for b in deform if b.startswith('toe') and '_02_' in b]
    for name, ids in (parts or {}).items():                         # a low with named parts says itself what is one piece
        b = next((b for starts, b in STIFF.items() if name.startswith(starts) and 'under' not in name), None)    # the under side
        if name.startswith('claw') and claws:                       # of the plate is where the muscle and the nape begin
            b = min(claws, key=lambda c: np.linalg.norm(V[ids].mean(0) - (bones[c][0] + bones[c][1]) / 2))
        if b or name.startswith(PIECES):
            rigid[ids] = col[b] if b else W[ids].sum(0).argmax()
    held = rigid >= 0
    width = np.full(n, SOFT * H)
    leg = W[:, [col[b] for b in deform if b.startswith(('shin', 'hock', 'foot', 'toe'))]].sum(1) > 0.5
    width[leg] = 0.012 * H
    width[W[:, [col[b] for b in tails]].sum(1) > 0.5] = 0.015 * H
    for last in (False, True):
        W[held] = 0
        W[held, rigid[held]] = 1
        if last:
            break
        w = np.where(held, 1e-5, width)
        W = np.maximum(diffuse(W, V, m.edges, m.length, w), 0)
    return cut(W, influences), deform, held


def overhang(m, front, end, skull):
    """Where the crest of the skull hangs over the back, between front and end along y: (the vertices on top that have skin
    under them, the vertices of that skin). Only what is one piece with the skull is crest: ribs and folds of the thigh lie
    over skin too."""
    n = np.zeros_like(m.V)
    face = np.cross(m.V[m.T[:, 1]] - m.V[m.T[:, 0]], m.V[m.T[:, 2]] - m.V[m.T[:, 0]])
    for i in range(3):
        np.add.at(n, m.T[:, i], face)
    level = 0.5 * (m.V[:, 2].min() + m.V[:, 2].max())
    up = np.flatnonzero((n[:, 2] > 0.5 * np.linalg.norm(n, axis=1)) & (m.V[:, 1] > front) & (m.V[:, 1] < end) & (m.V[:, 2] > level))
    if not len(up):
        return up, up
    i, j = cKDTree(m.V[up, :2]).query_pairs(0.014 * m.H, output_type='ndarray').T
    drop = m.V[up[i], 2] - m.V[up[j], 2]
    far = np.abs(drop) > 0.035 * m.H
    top, low = np.where(drop > 0, i, j)[far], np.where(drop > 0, j, i)[far]
    high = np.zeros(len(m.V), bool)
    high[up[top]] = True
    high[up[low]] = False
    near = np.isfinite(m.far(np.flatnonzero(high), limit=0.035 * m.H)) if high.any() else high.copy()
    near[skull] = True
    crest = np.zeros(len(m.V), bool)
    crest[m.island(near, skull[m.V[skull, 1].argmax()])] = True
    lid, under = np.unique(up[top[crest[up[top]] & high[up[top]]]]), np.unique(up[low[crest[up[top]]]])
    return lid, np.setdiff1d(under, lid)


def _to_segment(P, a, b, c):
    """Distance to the bent line a - b - c."""
    out = np.full(len(P), np.inf)
    for p, q in ((a, b), (b, c)):
        d = q - p
        s = np.clip(((P - p) @ d) / (d @ d), 0, 1)
        out = np.minimum(out, np.linalg.norm(P - p - s[:, None] * d, axis=1))
    return out


def cut(W, keep):
    W = W.copy()
    np.put_along_axis(W, np.argsort(-W, axis=1)[:, keep:], 0.0, 1)
    W[W < 0.005] = 0
    return W / np.maximum(W.sum(1, keepdims=True), 1e-12)


def iron(m, rig, deform, W, held, influences, rounds=8, welds=40):
    """Evens the weights only where a ROM pose turns a triangle over or more than doubles an edge: narrow folds of the
    sculpt between two bones. The sleep counts too, for the skin of throat and belly alone, that its folded legs pull. From `rounds` on, the corners of a triangle that still turns over share one weight (it moves as a
    piece) and the skin around it evens out again. Teeth, plate and claws are left alone. Returns [turned or torn triangles,
    doubled edges] per round; the best round is the one kept."""
    V, T, e, n = m.V, m.T, m.edges, len(m.V)
    A = coo_matrix((np.ones(2 * len(e)), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (n, n)).tocsr()
    mean = diags(1 / np.maximum(np.asarray(A.sum(1)).ravel(), 1)) @ A
    ids = [rig.at[b] for b in deform]
    trunk = W[:, [i for i, b in enumerate(deform) if b.startswith(('thigh', 'shin', 'hock', 'foot', 'toe', 'tail'))]].sum(1) < 0.2
    all_, own = (np.ones(len(T), bool), np.ones(len(e), bool)), (trunk[T].all(1), trunk[e].all(1))
    poses = [(G[0, ids], H[0, ids], *(own if name == 'lair' else all_)) for name, (G, H) in rom(rig, asleep=True).items() if name != 'rest']
    history, welded, best, wide, rest = [], np.zeros(len(T), bool), None, 0, np.linalg.norm(V[T] - V[T[:, [1, 2, 0]]], axis=2)
    for k in range(rounds + welds):
        turned, long_ = np.zeros(len(T), int), np.zeros(len(e), int)
        rows, cols = np.nonzero(W)
        for G, H, faces, edges in poses:
            P = skin(V, G, H, rig.heads[ids], rows, cols, W[rows, cols])
            sides = np.linalg.norm(P[T] - P[T[:, [1, 2, 0]]], axis=2)
            turned += (rom_skin_metrics.normal_metrics(V, P, T, W, G)['failed'] | (sides > PULL * rest).any(1)) & faces
            long_ += (np.linalg.norm(P[e[:, 0]] - P[e[:, 1]], axis=1) > 2.0 * m.length) & edges
        history.append([int(turned.sum()), int(long_.sum())])
        if best is None or history[-1] < best[0]:
            best = history[-1], W.copy(), turned, long_
            since = k
        if k > rounds and (history[-1][0] > 3 * best[0][0] + 40 or k - since > 4):
            if wide == 3:
                break
            W[:], welded[:], wide, since = best[1], False, wide + 1, k   # the ties grew into each other or go round in a circle:
            turned, long_ = best[2:]                                   # back to the best, evened wider
        bad = np.zeros(n, bool)
        bad[T[turned > 0]] = True
        if k < rounds:
            bad[e[long_ > 0]] = True
        else:
            welded |= turned > 0
        if not turned.any() and (k >= rounds or not (bad & ~held).any()):
            break
        for _ in range(3 + 3 * wide):
            bad |= np.asarray(A @ bad.astype(float)) > 0
        bad &= ~held
        groups = lambda t: connected_components(coo_matrix((np.ones(2 * len(t)), (np.r_[t[:, 0], t[:, 1]], np.r_[t[:, 1], t[:, 2]])), (n, n)), directed=False)[1]
        group = groups(T[welded])
        bone = W.argmax(1)
        hands = np.unique(np.stack([group[held], bone[held]], 1), axis=0)[:, 0]
        torn = hands[1:][hands[1:] == hands[:-1]]                      # a fold tied to two rigid bones has to give way
        welded[welded] = ~np.isin(group[T[welded, 0]], torn)
        t = T[welded]
        group, tied = groups(t), np.unique(t)
        name, at = np.unique(group[tied], return_inverse=True)
        weight = np.where(held[tied], 1e6, 1.0)                      # a fold that touches the skull takes the skull's weight
        share = coo_matrix((weight, (at, np.arange(len(tied)))), (len(name), len(tied))).tocsr()
        share = diags(1 / np.maximum(np.asarray(share.sum(1)).ravel(), 1e-12)) @ share
        keep = W[held].copy()
        for _ in range(12 * (1 + 2 * wide)):
            W[bad] = 0.4 * W[bad] + 0.6 * (mean @ W)[bad]
            if len(tied):
                W[tied] = (share @ W[tied])[at]
        W[held] = keep
        move = bad.copy()
        move[tied] = True
        move &= ~held
        W[move] = cut(W[move], influences)
    W[:] = best[1]
    return history


def named(V, file):
    """{part: vertices} of a parts file (co, tri, part per triangle, names) laid on V: the same low, moved at most."""
    with np.load(file, allow_pickle=True) as z:
        co, tri, part, names = z['co'].astype(float), z['tri'], z['part'], [str(n) for n in z['names']]
    far, at = cKDTree(V).query(co - co.min(0) + V.min(0))
    if far.max() > 1e-4 * np.ptp(V[:, 2]):
        raise Unfit(f'the parts file is of another mesh: a vertex is {1000 * far.max():.2f} mm away')
    return {n: np.unique(at[tri[part == i]]) for i, n in enumerate(names)}


def solve(V, T, influences=8, plan=None, parts=None):
    m = Surface(V, T)
    bones, notes, keep = measure(m, plan)
    clean = lambda v: [round(float(c), 5) for c in v]
    skeleton = {'height_m': round(m.H, 4), 'measurement': notes, 'plan_joints': sorted(((plan or {}).get('joints') or {})),
                'bone_count': len(bones), 'deform_bones': [b for b, v in bones.items() if v[3]],
                'bones': [{'name': b, 'head': clean(v[0]), 'tail': clean(v[1]), 'parent': v[2], 'deform': v[3]} for b, v in bones.items()]}
    tried = []
    for soft in (0.04, 0.07, 0.10):                                    # the coarser the low, the more lip it takes to fold clean
        W, deform, held = weigh(m, bones, notes, keep, influences, parts, soft)
        history = iron(m, Rig(skeleton), deform, W, held, influences, welds=40 if soft == 0.10 else 14)
        tried.append((min(history), soft, W, held, history))
        if min(history)[0] == 0:
            break
    (_, notes['soft_lip'], W, held, notes['ironing']) = min(tried, key=lambda k: k[0])
    notes['rigid_vertices'] = int(held.sum())
    rows, cols = np.nonzero(W)
    rig = Rig(skeleton)
    on = Skin(m.V, m.T, rows, cols, W[rows, cols], deform, rig)
    for a in np.arange(notes['shut_deg'], 0, -0.25):                   # the same question to the skinned mouth, lining and all
        G, H = rig.pose({'jaw': X(float(a))})
        P = on.pose(G[0], H[0])
        if not on.crossings(P, Skin.MOUTH):
            break
    notes['shut_deg'] = float(a)
    notes['clearance_mm'] = round(1000 * mesh_crossings.gap(P, on.parts['jaw'], on.parts['skull']), 1)
    return skeleton, (rows, cols, W[rows, cols])


class Skin:
    """The low on its rig, for the checks of the ROM and of the clips: poses it and says which parts pass through which.
    Parts are read from the weights and from the teeth: each jaw where it is rigid, its teeth, its gum, the soft lining of
    the mouth with its corners, the face (head, jaw, cheeks), the trunk, each leg, the tail."""
    MOUTH = (('teeth_low', 'teeth_up'), ('teeth_low', 'gum_up'), ('teeth_up', 'gum_low'), ('jaw', 'skull'), ('teeth_low', 'lining'), ('teeth_up', 'lining'))
    BODY = (('leg_l', 'face'), ('leg_r', 'face'), ('leg_l', 'leg_r'), ('tail', 'leg_l'), ('tail', 'leg_r'), ('skull', 'back'),
            ('foot_l', 'under'), ('foot_r', 'under'))
    PAIRS = MOUTH + BODY             # the part that enters, the part it enters

    def __init__(self, V, T, rows, cols, vals, deform, rig):
        self.V, self.T, self.w, self.rig = np.asarray(V, float), np.asarray(T, np.int64), (rows, cols, vals), rig
        self.ids, n, m = [rig.at[b] for b in deform], len(V), Surface(V, T)
        most = np.zeros(len(deform))
        np.maximum.at(most, cols, vals)
        self.numb = [b for b, w in zip(deform, most) if w < 0.5]     # bones that move no part of the mesh by themselves
        self.edges, self.length = m.edges, m.length
        W = np.zeros((n, len(deform)))
        W[rows, cols] = vals
        total = lambda *names: W[:, [i for i, b in enumerate(deform) if b.startswith(names)]].sum(1)
        side = lambda q, *names: W[:, [i for i, b in enumerate(deform) if b.startswith(names) and b.endswith('_' + q)]].sum(1)
        inside = lambda mask: self.T[mask[self.T].all(1)]
        leg = ('thigh', 'shin', 'hock', 'foot', 'toe')
        jaw, skull, face = total('jaw') > 0.999, total('head') > 0.999, total('head', 'jaw', 'masseter')
        self.teeth = teeth_of(m, rig.notes)
        # a tooth or its collar that is not wholly on its own jaw would bend
        self.bent = [[round(float(c), 3) for c in t['tip']] for t in self.teeth if not (jaw if t['jaw'] == 'jaw' else skull)[t['ids']].all()]
        tooth = {k: np.isin(np.arange(n), np.concatenate([t['own'] for t in self.teeth if t['jaw'] == k] or [[]])) for k in ('head', 'jaw')}
        # skin that a leg moves although it is nowhere near the leg (a leg that leaked into the jaw)
        self.stray = 0
        for q in 'lr':
            J = [rig.head[b + '_' + q] for b in ('thigh', 'shin', 'hock', 'foot')] + [rig.ball[q]]
            near = np.minimum(_to_segment(self.V, *J[:3]), _to_segment(self.V, *J[2:]))
            self.stray += int(((side(q, *leg) > 0.15) & (near > 0.30 * m.H)).sum())
        level, y = [np.polyval(rig.notes[k], self.V[:, 1]) for k in ('floor_line', 'palate_line')], self.V[:, 1]
        self.soft = (face > 0.9) & ~jaw & ~skull                      # what stretches between the jaws
        lining = self.soft & (y < rig.notes['throat_y'] + 0.04 * m.H) & (self.V[:, 2] > level[0] - 0.02 * m.H) & (self.V[:, 2] < level[1] + 0.02 * m.H)
        self.cheek = {q: np.flatnonzero(side(q, 'masseter') > 0.5) for q in 'lr'}
        self.parts = {'jaw': inside(jaw), 'skull': inside(skull), 'teeth_low': inside(tooth['jaw']), 'teeth_up': inside(tooth['head']),
                      'gum_low': inside(jaw & ~tooth['jaw']), 'gum_up': inside(skull & ~tooth['head'] & (y < rig.notes['throat_y'])),
                      'lining': inside(lining), 'face': inside(face > 0.6), 'back': inside(total('spine', 'chest', 'pelvis') > 0.7),
                      'tail': inside(total('tail') > 0.9), 'under': inside(total('spine', 'chest', 'pelvis', 'thigh', 'tail') > 0.8)}
        for q in 'lr':
            self.parts['leg_' + q] = inside(side(q, *leg) > 0.9)
            self.parts['foot_' + q] = inside(side(q, 'hock', 'foot', 'toe') > 0.9)
        self.sole = np.flatnonzero(total('foot', 'toe', 'hock') > 0.5)
        self.at_rest = {pair: {tuple(x) for x in mesh_crossings.pairs(self.V, *(self.parts[k] for k in pair))} for pair in self.PAIRS}

    def pose(self, G, H):
        return skin(self.V, G[self.ids], H[self.ids], self.rig.heads[self.ids], *self.w)

    def crossings(self, P, pairs=None):
        """{'part>part': [triangle pairs that cross in this pose and not at rest, depth in mm]} of the parts that cross."""
        out = {}
        for pair in pairs or self.PAIRS:
            A, B = (self.parts[k] for k in pair)
            hit = mesh_crossings.pairs(P, A, B)
            hit = np.array([x for x in hit if tuple(x) not in self.at_rest[pair]], int).reshape(-1, 2)
            if len(hit):
                out['>'.join(pair)] = [len(hit), round(1000 * mesh_crossings.depth(P, A, B, hit), 1)]
        return out

    def colour(self):
        """(n, 3) for the review pictures: teeth, flesh between the jaws, skull plate, skin."""
        c = np.tile([0.52, 0.42, 0.38], (len(self.V), 1))
        c[self.soft] = [0.55, 0.16, 0.13]
        y, z = self.V[:, 1], self.V[:, 2]
        c[np.unique(self.parts['skull'])] = [0.36, 0.34, 0.33]
        palate, floor = (np.polyval(self.rig.notes[k], y) for k in ('palate_line', 'floor_line'))
        front = y < self.rig.notes['throat_y']
        c[front & (z < palate + 0.01) & (z > floor - 0.01)] = [0.55, 0.16, 0.13]
        for t in self.teeth:
            c[t['ids']] = [0.55, 0.20, 0.16]
        for t in self.teeth:
            c[t['own']] = [0.86, 0.80, 0.62]
        return c

    def mouth(self, G, H):
        """What the mouth does in a pose: the clearance between the jaws, the stretch of the skin between them, and the jaw
        muscles against rest (length of the bow, height of the belly out of the skull)."""
        P, r = self.pose(G, H), self.rig
        e = self.edges[self.soft[self.edges].any(1)]
        ratio = np.linalg.norm(P[e[:, 0]] - P[e[:, 1]], axis=1) / np.linalg.norm(self.V[e[:, 0]] - self.V[e[:, 1]], axis=1)
        out = {'clearance_mm': round(1000 * mesh_crossings.gap(P, self.parts['jaw'], self.parts['skull']), 1),
               'skin_stretch_p99': round(float(np.percentile(ratio, 99)), 3), 'skin_stretch_max': round(float(ratio.max()), 3)}
        k = r.at['head']
        local = (P - H[k]) @ G[k] + r.heads[k]                         # the head held still
        for q in 'lr':
            i, j = r.at['masseter_01_' + q], r.at['masseter_02_' + q]
            out['muscle_length_pct_' + q] = round(100 * float(np.linalg.norm(H[j] - H[i]) / np.linalg.norm(r.heads[j] - r.heads[i]) - 1), 1)
            wide = lambda Q: np.sort(np.abs(Q[self.cheek[q], 0]))[-max(5, len(self.cheek[q]) // 50):].mean()
            out['muscle_belly_mm_' + q] = round(1000 * float(wide(local) - wide(self.V)), 1)
        return out


def main():
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('mesh')
    p.add_argument('out')
    p.add_argument('--influences', type=int, default=8)
    p.add_argument('--plan')
    p.add_argument('--parts', help='named parts of the low: npz with co, tri, part, names')
    a = p.parse_args()
    with np.load(a.mesh) as z:
        V, T = z['V'], z['T']
    plan = json.loads(Path(a.plan).read_text(encoding='utf8')) if a.plan else None
    try:
        skeleton, (rows, cols, vals) = solve(V, T, a.influences, plan, named(V, a.parts) if a.parts else None)
    except Unfit as exc:
        print(f'UNFIT: {exc}')
        return 1
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    np.savez(out / 'weights.npz', rows=rows, cols=cols, vals=vals)
    (out / 'skeleton.json').write_text(json.dumps(skeleton, indent=1), encoding='utf8')
    print('SKELETON', skeleton['bone_count'], 'bones', len(skeleton['deform_bones']), 'deform, influences', int(np.bincount(rows).max()))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
