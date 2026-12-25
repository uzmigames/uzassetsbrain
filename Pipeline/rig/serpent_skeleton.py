"""Skeleton and weights of a legless creature with a ringed body, a plated head with a jaw and hooks round the tail tip.
System python: numpy + scipy. No Blender; the Blender side is hexapod_rig_blender.py --skeleton serpent_skeleton.py.

  python Pipeline/rig/serpent_skeleton.py IN.npz OUT_DIR [--influences 8]

IN.npz: V (n, 3), T (m, 3), part (m,) and names: the low in metres, ground z = 0, head toward -Y, the creature's left
toward +X, straight in the rest pose, with the physical part of every face: body (one tube), skull, jaw, throat,
mouth_upper, mouth_lower, cheek_<side>, tooth_up_<nn>, tooth_low_<nn>, ridge_<n>, hook_<n>.
Nothing is typed by hand:
  body    the grooves are the minima of the tube's radius along Y; one bone per ring, its joint in the groove on the side
          of the hub. The hub is the ring under the middle of the volume: the chain runs from it to the head and to the tail,
          so a turn in the front half never swings the rear one. body_01 is the ring behind the head, `tail` the blunt tip.
  head    from the first groove to the nose; jaw from the hinge (the back end of the mouth lining) to its tip.
  hooks   four pairs by their angle round the tip: hooks_top, hooks_left, hooks_right, hooks_low.
Weights: on the body and on everything that lies on it they depend on the position along Y alone, straight from ring centre
to ring centre, so the collar rides on the skin and can never sink into it; every ridge plate is stiff and follows the skin
under its middle, all its vertices with the same weights; the pieces of the head hold to the
head or the jaw, the skin between them (throat, cheeks, the corner of the mouth) is the harmonic blend of what bounds it,
smoothed again round every triangle that would turn over in the ROM poses (relax_folds of chain_quadruped_skeleton.py).
Writes OUT_DIR/skeleton.json (parent-first bones, measurements) and OUT_DIR/weights.npz (rows, cols, vals, label)."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.signal import find_peaks
from scipy.sparse import coo_matrix, diags
from scipy.sparse.csgraph import dijkstra
from scipy.sparse.linalg import splu

try:
    from .chain_quadruped_skeleton import relax_folds
    from .serpent_rig_stage import poses
except ImportError:
    from chain_quadruped_skeleton import relax_folds
    from serpent_rig_stage import poses

CORNER = 0.016      # metres of skin each side of the line where the head and the jaw meet
PAIRS = {'top': (0, 1), 'left': (1, 0), 'low': (0, -1), 'right': (-1, 0)}       # direction round the tip, (x, z)


def ramp(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def measure(V, T, part, names):
    index = {n: i for i, n in enumerate(names)}
    of = lambda *stems: np.unique(T[np.isin(part, [i for n, i in index.items() if n.startswith(stems)])])
    body = V[of('body')]
    y = np.linspace(body[:, 1].min(), body[:, 1].max(), 2400)
    tri = V[T[part == index['body']]]
    lo, hi = tri[:, :, 1].min(1), tri[:, :, 1].max(1)
    area, level = np.zeros(len(y)), np.zeros(len(y))                    # area and middle height of the section at each plane
    for k, yy in enumerate(y):
        t = tri[(lo < yy) & (hi > yy)]
        if len(t) < 3:
            continue
        p = []
        for a, b in ((0, 1), (1, 2), (2, 0)):
            da, db = t[:, a, 1] - yy, t[:, b, 1] - yy
            c = da * db < 0
            s = np.where(c, da / np.where(da == db, 1, da - db), np.nan)[:, None]
            p.append(t[:, a] + s * (t[:, b] - t[:, a]))
        p = np.stack(p, 1)
        good = np.isfinite(p[:, :, 0])
        q = np.array([r[g][:2] for r, g in zip(p, good) if g.sum() == 2])
        level[k] = (q[..., 2].min() + q[..., 2].max()) / 2
        x, z = q[..., 0], q[..., 2] - level[k]
        area[k] = np.abs(x[:, 0] * z[:, 1] - x[:, 1] * z[:, 0]).sum() / 2
    radius = np.sqrt(area / np.pi)
    solid = area > 0.12 * np.median(area[area > 0])
    line = np.polyfit(y[solid], level[solid], 3, w=np.sqrt(area[solid]))    # the rest pose is straight: a smooth axis
    dy = y[1] - y[0]
    pits, _ = find_peaks(-radius, prominence=0.0012, distance=int(0.025 / dy))
    grooves = y[pits]
    if y[0] + 0.02 < grooves[0]:                                        # the tube starts inside the skull, in a groove
        grooves = np.r_[y[0] + 0.002, grooves]
    rings = len(grooves) - 1
    centre = (grooves[1:] + grooves[:-1]) / 2
    z_at = lambda v: float(np.polyval(line, v))
    volume = np.cumsum(area)
    hub = int(np.argmin(np.abs(centre - y[np.searchsorted(volume, volume[-1] / 2)])))
    at = lambda v: [0.0, float(v), z_at(v)]
    bones = []
    add = lambda name, head, tail, parent, deform=True: bones.append(
        {'name': name, 'head': [float(c) for c in head], 'tail': [float(c) for c in tail], 'parent': parent, 'deform': deform})
    ring = lambda k: f'body_{k + 1:02d}'
    add('root', (0, 0, 0), (0, 0.1, 0), None, False)
    add(ring(hub), at(centre[hub]), at(grooves[hub + 1]), 'root')
    for k in range(hub - 1, -1, -1):
        add(ring(k), at(grooves[k + 1]), at(grooves[k]), ring(k + 1))
    for k in range(hub + 1, rings):
        add(ring(k), at(grooves[k]), at(grooves[k + 1]), ring(k - 1))
    skull, jaw, low = V[of('skull')], V[of('jaw')], V[of('mouth_lower')]
    nose, chin = skull[np.argmin(skull[:, 1])], jaw[np.argmin(jaw[:, 1])]
    neck = at((grooves[0] + centre[0]) / 2)
    add('head', neck, (0, nose[1], nose[2]), ring(0))
    back = low[low[:, 1] > np.percentile(low[:, 1], 92)]
    hinge = (0.0, float(back[:, 1].max()) - 0.012, float(back[:, 2].max()))
    add('jaw', hinge, (0, chin[1], chin[2]), 'head')
    end = at(y[-1])
    add('tail', at(grooves[-1]), end, ring(rings - 1))
    hooks = {}
    for n in names:
        if n.startswith('hook_'):
            v = V[of(n)]
            base, tip = v[v[:, 1] < v[:, 1].min() + 0.012].mean(0), v[np.argmax(v[:, 1])]
            hooks[n] = (base, tip)
    middle = np.mean([h[0] for h in hooks.values()], 0)
    ang = {n: float(np.degrees(np.arctan2(h[0][2] - middle[2], h[0][0] - middle[0]))) for n, h in hooks.items()}
    pair = {k: [] for k in PAIRS}                                       # two hooks a pair, taken in their order round the tip
    order = sorted(ang, key=lambda n: (ang[n] + 45) % 360)              # from the lower left diagonal upward
    for i, n in enumerate(order):
        pair[('left', 'top', 'right', 'low')[i * 4 // len(order)]].append(n)
    for k, own in pair.items():
        add(f'hooks_{k}', np.mean([hooks[n][0] for n in own], 0), np.mean([hooks[n][1] for n in own], 0), 'tail')
    add('mouth_socket', (0, nose[1] + 0.05, (nose[2] + chin[2]) / 2), (0, nose[1] + 0.02, (nose[2] + chin[2]) / 2), 'head', False)
    add('position_marker', (0, 0, 0), (0, 0, 0.1), 'root', False)
    info = {'rings': rings, 'hub': ring(hub), 'grooves_y': grooves.tolist(), 'ring_centres_y': centre.tolist(),
            'ring_radius': [float(radius[(y > a) & (y < b)].max()) for a, b in zip(grooves, grooves[1:])],
            'groove_radius': np.interp(grooves, y, radius).tolist(), 'jaw_hinge': list(hinge), 'hook_pairs': pair, 'hook_angles': ang}
    return bones, info, of


def weights(V, T, part, names, bones, info, of, influences):
    deform = [b['name'] for b in bones if b['deform']]
    col = {n: i for i, n in enumerate(deform)}
    joint = {b['name']: b for b in bones}
    n = len(V)
    chain = ['head'] + [f'body_{k + 1:02d}' for k in range(info['rings'])] + ['tail']
    c = np.array(info['ring_centres_y'])
    tip = V[of('body')][:, 1].max()
    knots = np.r_[info['grooves_y'][0], c, min(info['grooves_y'][-1] + (c[-1] - c[-2]) * 0.4, tip)]
    along = np.interp(V[:, 1], knots, np.arange(len(knots)))
    W = np.zeros((n, len(deform)))
    k = np.minimum(along.astype(int), len(chain) - 2)
    f = along - k
    f = 0.5 * f + 0.5 * f * f * (3 - 2 * f)                             # half straight, half eased: a ring keeps its middle
    ids = np.array([col[b] for b in chain])
    W[np.arange(n), ids[k]] = 1 - f
    W[np.arange(n), ids[k + 1]] += f
    fixed = np.ones(n, bool)
    hold = lambda v, bone: (W.__setitem__(v, 0), W.__setitem__((v, col[bone]), 1))
    soft = np.union1d(np.union1d(of('throat'), of('cheek_')), of('mouth_lower'))
    hinge = np.array(joint['jaw']['head'])
    collar = V[:, 1] > info['grooves_y'][0]                             # what lies on the body rides on it
    fixed[soft[~collar[soft]]] = False
    v = of('skull', 'mouth_upper', 'tooth_up')
    v = v[~collar[v]]
    hold(v, 'head')
    fixed[v] = True
    v = np.union1d(of('jaw', 'tooth_low'), (lambda m: m[V[m, 1] < hinge[1] - 0.045])(of('mouth_lower')))
    hold(v, 'jaw')
    fixed[v] = True
    e = np.unique(np.sort(np.vstack([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1), axis=0)
    ln = np.maximum(np.linalg.norm(V[e[:, 0]] - V[e[:, 1]], axis=1), 1e-5)
    net = coo_matrix((np.r_[ln, ln], (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (n, n)).tocsr()
    held = {b: np.flatnonzero(fixed & (W[:, col[b]] == 1)) for b in ('head', 'jaw')}
    teeth = of('tooth_')
    for b, other in (('head', 'jaw'), ('jaw', 'head')):                 # no step at the corner of the mouth: the skin on both
        near = dijkstra(net, indices=held[other], min_only=True, limit=CORNER)      # sides of it blends, the teeth stay whole
        fixed[np.setdiff1d(held[b][np.isfinite(near[held[b]])], teeth)] = False
    w = 1 / ln
    A = coo_matrix((np.r_[w, w], (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (n, n)).tocsr()
    L = (diags(np.asarray(A.sum(1)).ravel()) - A).tocsr()
    free = np.flatnonzero(~fixed)
    if len(free):
        # a free vertex with no way to a fixed one would make the system singular: a tiny pull to the head
        M = (L[free][:, free] + diags(np.full(len(free), 1e-6))).tocsc()
        pull = np.zeros((len(free), len(deform)))
        pull[:, col['head']] = 1e-6
        W[free] = np.maximum(splu(M).solve(-(L[free][:, np.flatnonzero(fixed)] @ W[fixed]) + pull), 0)
    for pair, own in info['hook_pairs'].items():
        v = of(*own)
        a = ramp(V[v, 1], V[v, 1].min() + 0.002, V[v, 1].min() + 0.012)  # the root of a hook sits in the skin of the tip
        W[v] = 0
        W[v, col[f'hooks_{pair}']] = a
        W[v, col['tail']] = 1 - a
    label = W.argmax(1)

    def finish(W):
        W = np.where(W >= np.sort(W, 1)[:, -influences][:, None], W, 0) if W.shape[1] > influences else W
        W = np.where(W > 0.004, W, 0)
        return W / W.sum(1, keepdims=True)
    A = (net > 0).astype(float)
    A = diags(1 / np.maximum(np.asarray(A.sum(1)).ravel(), 1)) @ A
    turned = {k: {b: t for b, t in v.items() if t[0] != 'MOVE'} for k, v in poses({b['name']: b for b in bones}).items()}   # a shift folds nothing
    tree = {b['name']: (np.array(b['head']), np.array(b['tail']), b['parent'], b['deform']) for b in bones}
    along_y = finish(W.astype(float))
    W, before, after = relax_folds(V, T, A, W, tree, deform, turned, finish)
    for plate in sorted({n.replace('_under', '') for n in names if n.startswith('ridge_')}):
        v = of(plate)                                                   # shell does not bend: one set of weights, that of its middle
        W[v] = along_y[v[np.argmin(np.abs(V[v, 1] - np.median(V[v, 1])))]]
    info['folds'] = [before, after]
    return deform, W, label


def main():
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('mesh')
    p.add_argument('out')
    p.add_argument('--influences', type=int, default=8)
    a = p.parse_args()
    z = np.load(a.mesh)
    V, T, part, names = z['V'].astype(float), z['T'].astype(np.int64), z['part'].astype(np.int64), [str(x) for x in z['names']]
    bones, info, of = measure(V, T, part, names)
    deform, W, label = weights(V, T, part, names, bones, info, of, a.influences)
    r, c = np.nonzero(W)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    np.savez(out / 'weights.npz', rows=r, cols=c, vals=W[r, c], label=label)
    (out / 'skeleton.json').write_text(json.dumps({'bones': bones, 'bone_count': len(bones), 'deform_bones': deform, 'measurement': info}, indent=1), encoding='utf8')
    print('SKELETON', len(bones), 'bones', len(deform), 'deform', info['rings'], 'rings', 'influences', int((W > 0).sum(1).max()))


if __name__ == '__main__':
    main()
