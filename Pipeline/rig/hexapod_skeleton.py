"""Skeleton and weights of a six-legged creature with a pressure sac and a plated crust, measured on the low.
System python: numpy + scipy. No Blender; the Blender side is hexapod_rig_blender.py.

  python Pipeline/rig/hexapod_skeleton.py IN.npz OUT_DIR [--influences 8]

IN.npz: V (n, 3), T (m, 3), part (m,) and names: the low in metres, ground z = 0, head toward -Y, the creature's left
toward +X, with the physical part of every face (low_uv stage: attribute UV_region and mesh property part_names):
leg_<L|R>_<front|middle|rear>, claw_<...>, hook_<L|R>, head_plate, waist_throat, belly, sac, rupture, plate_<nn>; optional
eye_<...> and eyerim_<...> (eyeballs and the flesh round them): rigid on the head with the head plate.
No joint is typed by hand:
  legs    rings of equal surface distance from each claw tip give the centreline; claw joint at the ankle knuckle (the
          widest ring just above the claw), knee where the centreline is furthest from the chord ankle - coxa ring,
          hip at the coxa ring, coxa from the body axis to it.
  body    pelvis and chest along the belly between the rear, middle and front hips; neck from the waist ring to the back
          of the head plate, head to its nose; jaw_l, jaw_r along the hooks.
  sac     bone sac from the back of the waist into the sac centre; six pressure bones sac_<front|back|left|right|top|low>
          half way out from the centre: they swell the sac by moving outward (no scale). plate_<nn>: one bone per crust
          plate at its centre, along its normal; the middle of a plate moves with it, its edge with the skin.
Weights: a vertex takes its part's bones (legs by position along the centreline; the sac by the squared direction
cosines to the pressure bones, which sum to one, fading into the bone sac toward the waist and the belly), then the
weights are diffused over the surface to BLEND metres, claws, hooks and head plate kept rigid, cut to the largest --influences, normalised.
Writes OUT_DIR/skeleton.json (parent-first bones, measurements) and OUT_DIR/weights.npz (rows, cols, vals, label)."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix, diags, eye
from scipy.sparse.csgraph import dijkstra
from scipy.sparse.linalg import splu

WHERE = ('front', 'middle', 'rear')
SIDES = (('L', 'l'), ('R', 'r'))
PRESSURE = {'front': (0, -1, 0), 'back': (0, 1, 0), 'left': (1, 0, 0), 'right': (-1, 0, 0), 'top': (0, 0, 1), 'low': (0, 0, -1)}
RING = 0.006         # ring step along a leg, metres
BLEND = 0.009        # weight blend width on the surface, metres (legs and body)
SAC_BLEND = 0.030    # the same between the pressure bones and round the waist
PLATE_HOLD = 0.75    # share of the plate bone in the middle of a crust plate; the rest and the edge follow the sac skin


def unit(v):
    return np.asarray(v, float) / (np.linalg.norm(v) + 1e-12)


def measure(V, T, part, names):
    index = {n: i for i, n in enumerate(names)}
    has = lambda n: np.unique(T[part == index[n]])
    e = np.unique(np.sort(np.vstack([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), axis=1), axis=0)
    ln = np.linalg.norm(V[e[:, 0]] - V[e[:, 1]], axis=1)
    G = coo_matrix((np.r_[ln, ln], (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (len(V),) * 2).tocsr()
    area = np.linalg.norm(np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]), axis=1) / 2
    normal = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    centre = lambda n: np.average(V[T[part == index[n]]].mean(1), axis=0, weights=area[part == index[n]])
    border = lambda a, b: np.intersect1d(has(a), has(b))
    bones, legs, along = [], {}, {}
    add = lambda name, head, tail, parent, deform=True: bones.append(
        {'name': name, 'head': [float(x) for x in head], 'tail': [float(x) for x in tail], 'parent': parent, 'deform': deform})
    for S, s in SIDES:
        for w in WHERE:
            claw, leg = has(f'claw_{S}_{w}'), has(f'leg_{S}_{w}')
            tip = claw[np.argmin(V[claw, 2])]
            d = dijkstra(G, indices=tip, limit=0.8)
            own = np.union1d(claw, leg)
            coxa = np.setdiff1d(border(f'leg_{S}_{w}', 'belly') if f'leg_{S}_{w}' in index else [], claw)
            if len(coxa) < 3:
                coxa = np.array([v for v in leg if (part[np.isin(T, v).any(1)] != index[f'leg_{S}_{w}']).any() and v not in claw])
            end = float(np.median(d[coxa]))
            k = np.minimum((d[own] / RING).astype(int), int(end / RING))
            line = np.array([V[own[k == i]].mean(0) for i in range(int(end / RING)) if (k == i).sum() > 3])
            radius = np.array([np.linalg.norm(V[own[k == i]] - V[own[k == i]].mean(0), axis=1).mean() for i in range(int(end / RING)) if (k == i).sum() > 3])
            step = RING * np.arange(len(line))
            near = (step > 0.06) & (step < 0.13)
            ankle = int(np.flatnonzero(near)[np.argmax(radius[near])])
            hip = V[coxa].mean(0)
            chord = unit(hip - line[ankle])
            off = line - line[ankle]
            away = np.linalg.norm(off - (off @ chord)[:, None] * chord, axis=1)
            away[:ankle] = 0
            knee = int(np.argmax(away))
            legs[f'{w}_{s}'] = {'tip': V[tip], 'ankle': line[ankle], 'knee': line[knee], 'hip': hip,
                                'ankle_s': step[ankle], 'knee_s': step[knee], 'hip_s': end}
            along[f'{w}_{s}'] = (own, d[own])
    hips = {w: (legs[f'{w}_l']['hip'] + legs[f'{w}_r']['hip']) / 2 for w in WHERE}
    axis_z = float(np.mean([h[2] for h in hips.values()]))
    at = lambda y: np.array([0.0, y, axis_z])
    ring = V[border('waist_throat', 'sac')].mean(0)
    plate_back = V[has('head_plate')][:, 1].max()
    head_v = V[np.union1d(has('head_plate'), has('waist_throat'))]
    neck_top = head_v[np.abs(head_v[:, 1] - (plate_back - 0.03)) < 0.01].mean(0)
    nose = V[has('head_plate')][np.argmin(V[has('head_plate')][:, 1])]
    flat = lambda p: np.array([0.0, p[1], p[2]])
    add('root', (0, 0, 0), (0, 0.1, 0), None, False)
    add('pelvis', at(hips['rear'][1]), at(hips['middle'][1]), 'root')
    add('chest', at(hips['middle'][1]), at(hips['front'][1] - 0.02), 'pelvis')
    add('neck', flat(at(hips['front'][1] - 0.02)), flat(neck_top), 'chest')
    add('head', flat(neck_top), flat(nose), 'neck')
    for S, s in SIDES:
        hook = has(f'hook_{S}')
        base = border(f'hook_{S}', 'waist_throat')
        far = hook[np.argmax(np.linalg.norm(V[hook] - V[base].mean(0), axis=1))]
        add(f'jaw_{s}', V[base].mean(0), V[far], 'head')
    for w in WHERE:
        for S, s in SIDES:
            q = legs[f'{w}_{s}']
            inner = np.array([q['hip'][0] * 0.35, q['hip'][1] * 0.75 + hips[w][1] * 0.25, axis_z])
            add(f'coxa_{w}_{s}', inner, q['hip'], 'chest' if w == 'front' else 'pelvis')
            add(f'femur_{w}_{s}', q['hip'], q['knee'], f'coxa_{w}_{s}')
            add(f'tibia_{w}_{s}', q['knee'], q['ankle'], f'femur_{w}_{s}')
            add(f'claw_{w}_{s}', q['ankle'], q['tip'], f'tibia_{w}_{s}')
    shell = np.unique(T[np.isin(part, [index[n] for n in names if n == 'sac' or n.startswith('plate_')])])
    lo, hi = V[shell].min(0), V[shell].max(0)
    mid = np.array([0.0, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2])
    back = V[shell][:, 1].max()
    radius = float(np.median(np.linalg.norm(V[shell] - mid, axis=1)))
    mid[1] = back - radius
    add('sac', at(hips['middle'][1]) + np.array([0, 0, 0.02]), mid, 'pelvis')
    for name, d in PRESSURE.items():
        add(f'sac_{name}', mid + 0.5 * radius * np.array(d, float), mid + 0.9 * radius * np.array(d, float), 'sac')
    plates = {}
    for n in names:
        if n.startswith('plate_'):
            f = part == index[n]
            c, nn = centre(n), unit((normal[f]).sum(0))
            add(n, c - 0.004 * nn, c + 0.05 * nn, 'sac')
            plates[n] = {'centre': c.tolist(), 'normal': nn.tolist()}
    add('mouth_socket', flat(nose), flat(nose) + np.array([0, -0.03, 0]), 'head', False)
    add('core_socket', centre('rupture'), centre('rupture') + 0.05 * unit(centre('rupture') - mid), 'sac', False)
    add('position_marker', (0, 0, 0), (0, 0, 0.1), 'root', False)
    return bones, legs, along, {'sac_centre': mid.tolist(), 'sac_radius': radius, 'waist': ring.tolist(), 'axis_z': axis_z,
                                'plates': plates, 'legs': {k: {a: (b.tolist() if hasattr(b, 'tolist') else b) for a, b in v.items()} for k, v in legs.items()}}, index, e, ln


def pressure(P, mid):
    """Squared direction cosines to the six pressure bones (they sum to one), in the order of PRESSURE."""
    u = P - mid
    u = u / (np.linalg.norm(u, axis=1, keepdims=True) + 1e-12)
    return np.stack([np.maximum(u @ np.array(d, float), 0) ** 2 for d in PRESSURE.values()], 1)


def diffuse(W, V, e, ln, width):
    """Implicit smoothing over the surface to about `width` metres (cotangent-free: inverse edge length weights)."""
    n = len(V)
    w = 1 / np.maximum(ln, 1e-5)
    A = coo_matrix((np.r_[w, w], (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (n, n)).tocsr()
    mass = np.bincount(np.r_[e[:, 0], e[:, 1]], np.r_[ln, ln], n) / 2
    L = diags(np.asarray(A.sum(1)).ravel()) - A
    width = np.broadcast_to(np.asarray(width, float), (n,))
    M = diags(mass / np.maximum(width, 1e-6) ** 2)
    return splu((M + L).tocsc()).solve(M @ W)


def ramp(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def weights(V, T, part, names, bones, legs, along, info, index, e, ln, influences):
    deform = [b['name'] for b in bones if b['deform']]
    col = {n: i for i, n in enumerate(deform)}
    n = len(V)
    W = np.zeros((n, len(deform)))
    owner = np.full(n, -1)                                    # the part of a vertex; borders go to the later one below
    order = ['belly', 'waist_throat', 'sac', 'rupture', 'head_plate'] + [f'leg_{S}_{w}' for S, _ in SIDES for w in WHERE] \
        + [p for p in names if p.startswith('plate_')] + [f'claw_{S}_{w}' for S, _ in SIDES for w in WHERE] + ['hook_L', 'hook_R']
    eyes = [p for p in names if p.startswith(('eye_', 'eyerim_'))]
    for p in order + eyes:
        owner[T[part == index[p]].ravel()] = index[p]
    of = lambda p: np.flatnonzero(owner == index[p])
    joint = {b['name']: (np.array(b['head']), np.array(b['tail'])) for b in bones}
    y = lambda name, i: joint[name][i][1]
    for p in ('belly', 'waist_throat', 'head_plate'):          # along the body axis
        v = of(p)
        c = V[v, 1]
        hd = 1 - ramp(c, y('head', 0) - 0.015, y('head', 0) + 0.02)
        nk = (1 - hd) * (1 - ramp(c, y('neck', 0) - 0.02, y('neck', 0) + 0.02))
        ch = (1 - hd - nk) * (1 - ramp(c, y('chest', 0) - 0.03, y('chest', 0) + 0.03))
        if p == 'head_plate':
            hd, nk, ch = np.ones(len(v)), 0 * nk, 0 * ch
        for name, w in (('head', hd), ('neck', nk), ('chest', ch), ('pelvis', 1 - hd - nk - ch)):
            W[v, col[name]] = w
    mid, waist = np.array(info['sac_centre']), np.array(info['waist'])
    for p in ('sac', 'rupture', *[q for q in names if q.startswith('plate_')]):
        v = of(p)
        press = pressure(V[v], mid)
        free = ramp(np.linalg.norm(V[v] - waist, axis=1), 0.07, 0.24) * ramp(V[v, 2], info['axis_z'] + 0.005, info['axis_z'] + 0.12)
        for i, name in enumerate(PRESSURE):
            W[v, col[f'sac_{name}']] = 0.85 * free * press[:, i]
        rest = 1 - 0.85 * free
        hold = 1 - ramp(np.linalg.norm(V[v] - waist, axis=1), 0.03, 0.16)          # the folds of the waist follow the body
        W[v, col['neck']] += rest * hold * 0.35
        W[v, col['chest']] += rest * hold * 0.65
        W[v, col['sac']] += rest * (1 - hold)
    low = of('belly')                                          # the belly hangs between the body and the sac
    lift = ramp(V[low, 2], info['axis_z'] + 0.0, info['axis_z'] + 0.04) + ramp(V[low, 1], y('pelvis', 0) + 0.02, y('pelvis', 0) + 0.12)
    lift = np.clip(lift, 0, 1)
    W[low] *= (1 - lift)[:, None]
    W[low, col['sac']] += lift
    for w in WHERE:
        for S, s in SIDES:
            q, (own, d) = legs[f'{w}_{s}'], along[f'{w}_{s}']
            v = own
            a = 1 - ramp(d, q['ankle_s'] - 0.012, q['ankle_s'] + 0.012)
            k = (1 - a) * (1 - ramp(d, q['knee_s'] - 0.022, q['knee_s'] + 0.022))
            h = (1 - a - k) * (1 - ramp(d, q['hip_s'] - 0.035, q['hip_s'] + 0.012))
            W[v] = 0
            for name, x in ((f'claw_{w}_{s}', a), (f'tibia_{w}_{s}', k), (f'femur_{w}_{s}', h), (f'coxa_{w}_{s}', 1 - a - k - h)):
                W[v, col[name]] = x
    width = np.full(n, BLEND)
    width[np.isin(owner, [index['sac'], index['belly'], index['waist_throat']])] = SAC_BLEND
    rigid = np.zeros(n, bool)
    W[:] = np.maximum(W, 0)
    hard = {}
    for S, s in SIDES:
        hard[f'jaw_{s}'] = of(f'hook_{S}')
        for w in WHERE:
            hard[f'claw_{w}_{s}'] = of(f'claw_{S}_{w}')
    head = np.concatenate([of('head_plate')] + [of(p) for p in eyes])
    W = diffuse(W, V, e, ln, width)
    W = np.maximum(W, 0)
    for name, v in {**hard, 'head': head}.items():             # rigid pieces: one bone, a soft skin band outside them
        W[v] = 0
        W[v, col[name]] = 1
        rigid[v] = True
    width[:] = 0.006
    width[rigid] = 1e-5                                        # rigid vertices hold; the skin beside them blends to them
    W = np.maximum(diffuse(W, V, e, ln, width), 0)
    for name, v in {**hard, 'head': head}.items():
        W[v] = 0
        W[v, col[name]] = 1
    side = np.zeros((n, len(names)), bool)                     # crust: the skin's weights at the edge of a plate, its own bone
    side[T.ravel(), np.repeat(part, 3)] = True                 # toward the middle; a swelling sac never tears the plate walls
    net = coo_matrix((np.r_[ln, ln], (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (n, n)).tocsr()
    edge = dijkstra(net, indices=np.flatnonzero(side.sum(1) > 1), min_only=True, limit=0.05)
    for p in [q for q in names if q.startswith('plate_')]:
        v = of(p)
        own = PLATE_HOLD * ramp(np.minimum(edge[v], 0.05), 0.002, 0.022)
        W[v] *= (1 - own)[:, None]
        W[v, col[p]] += own
    label = W.argmax(1)
    cut = np.sort(W, axis=1)[:, -influences][:, None] if W.shape[1] > influences else 0
    W = np.where((W >= cut) & (W > 0.004), W, 0)
    W /= W.sum(1, keepdims=True)
    return deform, W, label


def main():
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('mesh')
    p.add_argument('out')
    p.add_argument('--influences', type=int, default=8)
    a = p.parse_args()
    z = np.load(a.mesh)
    V, T, part, names = z['V'], z['T'].astype(np.int64), z['part'].astype(np.int64), [str(x) for x in z['names']]
    bones, legs, along, info, index, e, ln = measure(V, T, part, names)
    deform, W, label = weights(V, T, part, names, bones, legs, along, info, index, e, ln, a.influences)
    r, c = np.nonzero(W)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    np.savez(out / 'weights.npz', rows=r, cols=c, vals=W[r, c], label=label)
    (out / 'skeleton.json').write_text(json.dumps({'bones': bones, 'bone_count': len(bones), 'deform_bones': deform, 'measurement': info}, indent=1), encoding='utf8')
    print('SKELETON', len(bones), 'bones', len(deform), 'deform', 'influences', int((W > 0).sum(1).max()))


if __name__ == '__main__':
    main()
