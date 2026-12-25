"""Skeleton and weights of a hooked serpent: a legless body that walks on rows of rib hooks, a skull with a
fixed upper jaw, two separate mandibles, a hanging throat flap, a roof of loose slab layers and a tail spike.
First used on the hooked serpent. System python: numpy + scipy. No Blender; the Blender side is Pipeline/rig/hexapod_rig_blender.py
--skeleton hooked_serpent_skeleton.py. The ROM poses the weights are repaired for are those of hooked_serpent_rig_stage.py.

  python Pipeline/rig/hooked_serpent_skeleton.py IN.npz OUT_DIR [--influences 8]

IN.npz: V (n, 3), T (m, 3), part (m,) and names: the low in metres, ground z = 0, head toward -Y, the creature's left toward
+X, straight in the rest pose, with the physical part of every face. The words in a part name say what it is (ROLES below);
a part may hold one piece or all pieces of its kind, the pieces are told apart by the mesh itself.
Nothing is typed by hand:
  body       one bone between two joints; every joint stands in the gap between two hook roots, so a bend folds between two
             hooks. Neighbouring hook roots share a bone where they stand closer than a useful bone is long (the tail).
             The chain runs from the hub, the bone under the middle of the length, to the neck and to the tail, so the whole
             front half can rise without moving the rear. The joints lie high in the body (SPINE), like a backbone: the hard
             roof over them is squeezed little, the soft belly takes the bend.
  head       from the gap between the back of the mouth and the first hooks to the snout; `tail` is the spike.
  mandibles  two bones each: hinge at the corner of the mouth, second joint in the widest gap between teeth near the middle.
  flap       two bones from its root in the throat to its point.
  hooks      a bone for every hook, one for the two points of a fork, from the middle of their roots to the middle of their
             points, numbered from the head to the tail. Left and right count together, so the same number stands on the same
             body bone; where one side has a hook more, that number exists on one side only. The short hooks of the tail
             (under SHORT) have no bone of their own: they ride on the body.
Weights: hooks, teeth, the skull and the spike hold to one bone. Skin, flesh and lining follow the position along Y, eased
from bone middle to bone middle; round a hook the skin follows the hook and lets go over the width of its collar; the skin
between the skull and a mandible is the harmonic blend of what bounds it. A slab of the roof follows the body only up to
OVERHANG before its own rear edge: the free end is stiff, so slabs slide over each other instead of stretching.
Writes OUT_DIR/skeleton.json (parent-first bones, measurements) and OUT_DIR/weights.npz (rows, cols, vals, label)."""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix, diags
from scipy.sparse.csgraph import connected_components
from scipy.sparse.linalg import splu
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rom_skin_metrics  # noqa: E402
from hooked_serpent_rig_stage import BONE, COIL, SIDES, SWING, TUCK, poses  # noqa: E402

# first match wins; the names are compared in lower case
ROLES = (('tooth', ('tooth', 'teeth')), ('hook', ('hook', 'spike', 'tip', 'claw')), ('lining', ('mouth', 'lining', 'palate')),
         ('flesh', ('flap', 'gum', 'flesh', 'throat')), ('plate', ('shield', 'plate', 'slab', 'roof', 'skull', 'scale', 'tile')),
         ('skin', ('skin', 'body', 'mandible', 'jaw', 'arm', 'neck', 'belly', 'flank', 'tube')))
SPINE = 0.75        # height of the joints in the body, share of its thickness from the belly
OVERHANG = 0.10     # metres of the free end of a slab that stay stiff
ROOT_SLIP = 0.5     # share of the radius of its root (5 to 8 mm) a hook may leave its place when it shares a bone: such hooks turn about one point
SWING_LEAST = 14.0  # degrees a hook swings at least by the measure of the gap to its neighbour
SWING_FLOOR = 10.0  # degrees: no lower where the skin between two roots folds and the swing is taken back
FORK = 0.010        # metres between the edges of two roots: under it the two hooks are a fork and share a bone
SHEAR = 0.6         # share of the gap between two roots by which their facing edges may pass each other when both hooks swing
CLEAR = 0.007       # metres that stay between two neighbouring hooks on the inner side of the coil
BEND_MOST = 14.0    # degrees, the largest sideways bend of one joint that is looked at
SHORT = 0.072       # metres from root to point: under it a hook rides on the body bone, its own swing would not be seen


def ramp(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def role_of(name):
    low = name.lower()
    return next((role for role, words in ROLES if any(w in low for w in words)), None)


def pieces(n, T, faces):
    """Vertex lists of the connected pieces of some faces."""
    t = T[faces]
    e = np.vstack([t[:, [0, 1]], t[:, [1, 2]]])
    used = np.unique(t)
    _, lab = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (n, n)), directed=False)
    order = used[np.argsort(lab[used], kind='stable')]
    return np.split(order, np.flatnonzero(np.diff(lab[order])) + 1)


def sort_out(V, T, part, names):
    """What every piece of the mesh is: skin, lining, gum, flap, plates, teeth, hooks (by side), mandible points, spike."""
    roles = [role_of(n) for n in names]
    unknown = [n for n, r in zip(names, roles) if r is None and (part == names.index(n)).any()]
    if unknown:
        raise SystemExit(f'part names without a role in ROLES: {unknown}')
    role = np.array([r or '' for r in roles])[part]
    of = {r: pieces(len(V), T, role == r) for r, _ in ROLES if (role == r).any()}
    for r, _ in ROLES:
        if r not in of:
            raise SystemExit(f'the low has no part of the kind {r}')
    front, back = V[:, 1].min(), V[:, 1].max()
    long = back - front
    out = {'skin': np.unique(np.concatenate(of['skin'])), 'lining': of['lining'], 'plate': of['plate'], 'tooth': of['tooth'],
           'flap': [], 'gum': [], 'tip_l': [], 'tip_r': [], 'hook_l': [], 'hook_r': [], 'spike': []}
    for v in of['flesh']:
        q = V[v]
        hangs = q[:, 1].max() < front + 0.2 * long and np.ptp(q[:, 2]) > 0.25 * V[:, 2].max() and np.abs(q[np.argmin(q[:, 2]), 0]) < 0.05 * long / 3.57
        out['flap' if hangs else 'gum'].append(v)
    for v in of['hook']:
        q = V[v]
        side = 'l' if q[:, 0].mean() > 0 else 'r'
        if q[:, 1].max() > back - 0.01 * long and np.ptp(q[:, 1]) > 0.04 * long:
            out['spike'].append(v)
        elif q[:, 1].max() < front + 0.1 * long:
            out['tip_' + side].append(v)
        else:
            out['hook_' + side].append(v)
    if len(out['flap']) != 1 or len(out['spike']) != 1 or not out['hook_l'] or not out['hook_r']:
        raise SystemExit('expected one throat flap, one spike and hooks on both sides, found '
                         + str({k: len(v) for k, v in out.items() if k not in ('skin', 'lining')}))
    return out


def bend_room(V, a, b, m, sign):
    """Degrees the body may bend sideways at y = m before hook b, behind the joint, comes nearer than CLEAR to hook a, in
    front of it, on the inner side of the bend, both folded under the body as in the coil. At most BEND_MOST."""
    def folded(h):
        q = V[h['v']] if h['short'] else Rotation.from_rotvec([0, sign * np.radians(TUCK), 0]).apply(V[h['v']] - h['root']) + h['root']
        t = q[h['faces']]
        return np.vstack([q, t.mean(1), (t + t[:, [1, 2, 0]]).reshape(-1, 3) / 2])
    front, rear = cKDTree(folded(a)), folded(b) - [0, m, 0]
    need = min(CLEAR, 0.5 * front.query(rear + [0, m, 0])[0].min())
    for turn in np.arange(0.5, BEND_MOST + 0.1, 0.5):
        if front.query(Rotation.from_euler('z', -sign * turn, degrees=True).apply(rear) + [0, m, 0])[0].min() < need:
            return float(turn - 0.5)
    return BEND_MOST


def joints_between(V, hooks, start, end):
    """Body joints from the neck to the spike: places between two hook roots on both sides, chosen so that the bones come
    out near BONE long, carry two hooks a side at most (four of those that ride on the body), and every joint stands near
    the middle of its gap and has room for the turn of the coil. Least sum, dynamic programming over a 1 cm grid. Returns
    the joints and how far each may bend sideways, degrees (bend_room, the closer side)."""
    first, last_ = min(side[0]['root'][1] for side in hooks), max(side[-1]['root'][1] for side in hooks)
    mid = np.arange(first + 0.01, last_, 0.01)
    free, middle = np.full(len(mid), BEND_MOST), np.ones(len(mid))
    for side, sign in zip(hooks, (1, -1)):
        at = np.array([h['root'][1] for h in side])
        for i, m in enumerate(mid):
            k = int(np.searchsorted(at, m))
            if 0 < k < len(side):
                middle[i] = min(middle[i], 2 * min(m - at[k - 1], at[k] - m) / (at[k] - at[k - 1]))      # 1 half way, 0 on a root
                if middle[i] > 0.3:
                    free[i] = min(free[i], bend_room(V, side[k - 1], side[k], m, sign))
    fits = (middle > 0.3) & (free >= 0.7 * COIL)
    room = np.r_[BEND_MOST, free[fits], BEND_MOST]
    place = np.r_[0, 0.5 * (1 - middle[fits]) ** 2 + 2 * np.maximum(1 - free[fits] / (1.1 * COIL), 0) ** 2, 0]
    at = np.r_[start, mid[fits], end]
    load = np.array([np.r_[0, np.cumsum([0.5 if h['short'] else 1.0 for h in side])][np.searchsorted([h['root'][1] for h in side], at)] for side in hooks])
    cost, last = np.full(len(at), np.inf), np.zeros(len(at), int)
    cost[0] = 0
    for j in range(1, len(at)):
        c = cost[:j] + place[j] + ((at[j] - at[:j]) / BONE - 1) ** 2 + np.maximum((load[:, j, None] - load[:, :j]).max(0) - 2, 0)
        last[j] = int(np.argmin(c))
        cost[j] = c[last[j]]
    path = [len(at) - 1]
    while path[-1]:
        path.append(last[path[-1]])
    return at[path[::-1]], room[path[::-1]]


def measure(V, T, part, names):
    got = sort_out(V, T, part, names)
    skin = V[got['skin']]
    near = cKDTree(skin)
    cavity = max(V[v][:, 1].max() for v in got['lining'] if len(v) > 40)              # the deepest point of the mouth
    lip = max((V[v][:, 1].max() for v in got['gum'] if np.ptp(V[v][:, 1]) > 0.1), default=cavity - 0.1)
    hooks = {s: [] for s, _ in SIDES}
    for s, _ in SIDES:
        for v in got['hook_' + s]:
            d = near.query(V[v])[0]
            root = V[v[d < 0.004]] if (d < 0.004).sum() >= 3 else V[v[V[v][:, 2] > np.percentile(V[v][:, 2], 80)]]
            faces = np.searchsorted(v, T[np.isin(T, v).all(1)])
            hooks[s].append({'v': v, 'faces': faces, 'root': root.mean(0), 'tip': V[v[np.argmin(V[v][:, 2])]], 'rim': root,
                             'radius': float(np.sqrt(((root - root.mean(0)) ** 2).sum(1).mean()))})
        hooks[s].sort(key=lambda h: h['root'][1])
    first = min(h['root'][1] for s in hooks for h in hooks[s])
    spike = V[got['spike'][0]]
    stub = float(spike[:, 1].min())
    neck, end = (cavity + first) / 2, stub - 0.012
    for s in hooks:                                                       # the last hooks grow on the edge of the spike and belong to it
        got['spike'] += [h['v'] for h in hooks[s] if h['root'][1] > stub - 0.02]
        hooks[s] = [h for h in hooks[s] if h['root'][1] <= stub - 0.02]
        for h in hooks[s]:
            h['short'] = h['root'][2] - h['tip'][2] < SHORT
        at_ = next((h['root'][1] for i, h in enumerate(hooks[s]) if all(k['short'] for k in hooks[s][i:])), np.inf)
        for h in hooks[s]:
            h['short'] = h['root'][1] >= at_
    ride = min((h['root'][1] for s in hooks for h in hooks[s] if h['short']), default=np.inf) - 0.01      # both sides change over at one place
    for s in hooks:
        for h in hooks[s]:
            h['short'] = h['root'][1] >= ride
    at, room = joints_between(V, [hooks[s] for s, _ in SIDES], neck, end)
    # height of the backbone: belly and back of the skin tube, smoothed along the body
    y = np.linspace(neck, stub - 0.02, 60)
    lo, hi = np.array([np.percentile(skin[np.abs(skin[:, 1] - k) < 0.03][:, 2], (1, 99)) for k in y]).T
    body = np.concatenate([V[v] for v in got['plate']] + [skin])
    top = np.array([np.percentile(body[(np.abs(body[:, 1] - k) < 0.03) & (np.abs(body[:, 0]) < 0.05)][:, 2], 50) for k in y])
    hi = np.where(y > y[-1] - 0.45 * (y[-1] - y[0]), np.maximum(hi, np.minimum(top, hi * 1.3)), hi)      # the slabs are the back where they are grown on
    line = np.polyfit(y, lo + SPINE * (hi - lo), 4)
    z_at = lambda k: float(np.polyval(line, np.clip(k, y[0], y[-1])))
    point = lambda k: [0.0, float(k), z_at(k)]
    count = len(at) - 1
    centre = (at[1:] + at[:-1]) / 2
    hub = int(np.argmin(np.abs(centre - (V[:, 1].min() + V[:, 1].max()) / 2)))
    name = lambda k: f'body_{k + 1:02d}'
    bones = []
    add = lambda n, head, tail, parent, deform=True: bones.append(
        {'name': n, 'head': [float(c) for c in head], 'tail': [float(c) for c in tail], 'parent': parent, 'deform': deform})
    add('root', (0, 0, 0), (0, 0.1, 0), None, False)
    add(name(hub), point(at[hub]), point(at[hub + 1]), 'root')
    for k in range(hub - 1, -1, -1):
        add(name(k), point(at[k + 1]), point(at[k]), name(k + 1))
    for k in range(hub + 1, count):
        add(name(k), point(at[k]), point(at[k + 1]), name(k - 1))
    head_faces = np.concatenate([V[v] for v in got['plate']])
    snout = head_faces[np.argmin(head_faces[:, 1])]
    add('head', point(neck), (0, snout[1], snout[2]), name(0))
    # mandibles: middle line of the arm, from the skin in front of the hinge
    hinge_y = (cavity + lip) / 2
    arms = {}
    jaw = cKDTree(V[np.concatenate(got['gum'] + got['lining'])])
    for s, sign in SIDES:
        tip = V[np.concatenate(got['tip_' + s])] if got['tip_' + s] else skin[(skin[:, 0] * sign > 0) & (skin[:, 1] < skin[:, 1].min() + 0.03)]
        end_point = tip[np.argmin(tip[:, 1])]
        arm = skin[(skin[:, 0] * sign > 0.06) & (skin[:, 1] < hinge_y + 0.03) & (skin[:, 2] < V[:, 2].max() * 0.56)]
        steps = np.linspace(hinge_y, end_point[1] + 0.05, 10)
        middle = []
        for k in steps:
            q = arm[np.abs(arm[:, 1] - k) < 0.022]
            middle.append((q.min(0) + q.max(0)) / 2 if len(q) > 3 else middle[-1])
        line_ = np.vstack([np.c_[np.array(middle)[:, 0], steps, np.array(middle)[:, 2]], end_point])
        long = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line_, axis=0), axis=1))]
        teeth = []
        for v in got['tooth']:                                            # a tooth that grows out of skin is on a mandible, out of the gum on the skull
            q = V[v]
            d = near.query(q)[0]
            if q[:, 0].mean() * sign > 0 and (d < 0.004).sum() > (jaw.query(q)[0] < 0.004).sum():
                root = q[d < 0.004].mean(0)
                teeth.append((float(np.interp(-root[1], -line_[:, 1], long)), v))
        own = np.sort([t for t, _ in teeth])
        gaps = [(b - a) - 0.6 * abs((a + b) / 2 - 0.5 * long[-1]) for a, b in zip(own, own[1:])]
        middle_joint = float((own[int(np.argmax(gaps))] + own[int(np.argmax(gaps)) + 1]) / 2) if len(own) > 1 else 0.5 * long[-1]
        on = lambda d: [float(np.interp(d, long, line_[:, i])) for i in range(3)]
        add(f'mandible_01_{s}', on(0), on(middle_joint), 'head')
        add(f'mandible_02_{s}', on(middle_joint), end_point, f'mandible_01_{s}')
        arms[s] = {'line': line_, 'long': long, 'joint': middle_joint, 'teeth': teeth}
    flap = V[got['flap'][0]]
    point_ = flap[np.argmin(flap[:, 2])]
    rear = flap[(flap[:, 1] > hinge_y - 0.012) & (flap[:, 1] < hinge_y + 0.012)]
    rear = (rear.min(0) + rear.max(0)) / 2 if len(rear) > 4 else flap[flap[:, 1] > np.percentile(flap[:, 1], 85)].mean(0)
    rear[0] = 0
    half = flap[np.abs((flap - rear) @ (point_ - rear) / ((point_ - rear) @ (point_ - rear)) - 0.5) < 0.08].mean(0)
    half[0] = 0
    add('flap_01', rear, half, 'head')
    add('flap_02', half, (0, point_[1], point_[2]), 'flap_01')
    add('tail', point(end), (0, float(spike[np.argmax(spike[:, 1]), 1]), float(spike[np.argmax(spike[:, 1]), 2])), name(count - 1))
    def swing_of(g):
        """How far hooks that turn about one point may swing before a root leaves its collar, degrees."""
        off = max(abs(h['root'][1] - np.mean([o['root'][1] for o in g])) for h in g)
        slip = float(np.clip(ROOT_SLIP * np.mean([h['radius'] for h in g]), 0.005, 0.008))
        return float(np.degrees(np.arcsin(min(slip / max(off, 1e-6), 1))))
    groups, number = [], 0                                                # {'bone', 'body', 'side', 'hooks'}
    for k in range(count):
        own = {}
        for s, _ in SIDES:
            own[s] = []
            for h in hooks[s]:
                if int(np.clip(np.searchsorted(at, h['root'][1]) - 1, 0, count - 1)) != k:
                    continue
                last_ = own[s][-1] if own[s] else None
                if last_ and last_[0]['short'] == h['short'] and (h['short'] or cKDTree(last_[-1]['rim']).query(h['rim'])[0].min() < FORK):
                    last_.append(h)
                else:
                    own[s].append([h])
        for i in range(max(len(g) for g in own.values())):
            turning = any(i < len(g) and not g[i][0]['short'] for g in own.values())
            number += turning
            for s, _ in SIDES:
                if i < len(own[s]):
                    ride_ = own[s][i][0]['short']
                    groups.append({'bone': name(k) if ride_ else f'hook_{number:02d}_{s}', 'body': name(k), 'side': s, 'hooks': own[s][i], 'rides': ride_})
    for g in groups:
        if not g['rides']:
            add(g['bone'], np.mean([h['root'] for h in g['hooks']], 0), np.mean([h['tip'] for h in g['hooks']], 0), g['body'])
    swing = {g['bone']: min(swing_of(g['hooks']), SWING) for g in groups if not g['rides']}
    for s, _ in SIDES:                                                    # two hooks that swing alike shear the skin between their roots
        turning = [g for g in groups if g['side'] == s and not g['rides']]
        for a, b in zip(turning, turning[1:]):
            rim_a, rim_b = a['hooks'][-1]['rim'], b['hooks'][0]['rim']
            gap = cKDTree(rim_a).query(rim_b)[0].min()
            arm = rim_a[:, 1].max() - np.mean([h['root'][1] for h in a['hooks']]) + np.mean([h['root'][1] for h in b['hooks']]) - rim_b[:, 1].min()
            most = max(float(np.degrees(np.arcsin(min(SHEAR * gap / max(arm, 1e-6), 1)))), SWING_LEAST)
            for g in (a, b):
                swing[g['bone']] = min(swing[g['bone']], most)
    mouth = (rear + np.array([0, snout[1], snout[2]])) / 2
    add('mouth_socket', mouth, mouth + [0, -0.05, 0], 'head', False)
    add('position_marker', (0, 0, 0), (0, 0, 0.1), 'root', False)
    info = {'rings': count, 'hub': name(hub), 'joints_y': at.tolist(), 'middles_y': centre.tolist(), 'back_of_the_mouth_y': float(cavity),
            'hinge_y': float(hinge_y), 'spike_y': stub, 'spine_height': [z_at(k) for k in at],
            'hook_pieces': {s: len(hooks[s]) for s in hooks}, 'hooks_on_a_bone': {g['bone']: len(g['hooks']) for g in groups if not g['rides']},
            'hooks_riding_on_the_body': {s: sum(len(g['hooks']) for g in groups if g['rides'] and g['side'] == s) for s in hooks},
            'hook_swing_limit_deg': {k: round(v, 1) for k, v in sorted(swing.items())},
            'bend_limit_deg': {**{name(k): float(room[k + 1]) for k in range(hub)}, **{name(k): float(room[k]) for k in range(hub + 1, count)},
                               'head': float(room[0]), 'tail': float(room[-1])},
            'teeth_on_a_mandible': {s: len(arms[s]['teeth']) for s in arms}}
    return bones, info, got, groups, arms


def rear_edge(V, T, v):
    """For the vertices v of a roof piece: how far back (y) the slab a vertex lies on reaches. A slab ends where a walk over
    the surface toward the tail has to turn back, so the longest walk that only goes backward finds its edge."""
    where = np.full(len(V), -1)
    where[v] = np.arange(len(v))
    t = where[T[(where[T] >= 0).all(1)]]
    e = np.vstack([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
    e = np.unique(np.sort(e, 1), axis=0)
    P = V[v]
    d = P[e[:, 1]] - P[e[:, 0]]
    e[d[:, 1] < 0] = e[d[:, 1] < 0][:, ::-1]                              # every edge points to the tail
    d = P[e[:, 1]] - P[e[:, 0]]
    steep = d[:, 1] > 0.6 * np.linalg.norm(d, axis=1)
    edge = P[:, 1].copy()
    a, b = e[steep].T
    for k in np.argsort(-P[a, 1]):                                       # from the tail forward: the reach is known behind
        edge[a[k]] = max(edge[a[k]], edge[b[k]])
    A = coo_matrix((np.ones(2 * len(e)), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (len(v),) * 2).tocsr()
    A = diags(1 / np.maximum(np.asarray(A.sum(1)).ravel(), 1)) @ A
    for _ in range(12):
        edge = 0.5 * edge + 0.5 * (A @ edge)
    return edge


def weights(V, T, part, names, bones, info, got, groups, arms, influences):
    deform = [b['name'] for b in bones if b['deform']]
    col = {n: i for i, n in enumerate(deform)}
    n = len(V)
    count = info['rings']
    chain = np.array([col[b] for b in ['head'] + [f'body_{k + 1:02d}' for k in range(count)] + ['tail']])
    knots = np.r_[info['back_of_the_mouth_y'], info['middles_y'], info['spike_y']]

    def along(y):
        at = np.interp(y, knots, np.arange(len(knots)))
        k = np.minimum(at.astype(int), len(chain) - 2)
        f = at - k
        f = 0.5 * f + 0.5 * f * f * (3 - 2 * f)
        W = np.zeros((len(y), len(deform)))
        W[np.arange(len(y)), chain[k]] = 1 - f
        W[np.arange(len(y)), chain[k + 1]] += f
        return W
    y = V[:, 1].copy()
    edge = y + 1.0
    for v in got['plate']:                                                # the free end of a slab is stiff
        edge[v] = rear_edge(V, T, v)
        knee = edge[v] - OVERHANG
        soft = 0.03
        y[v] = np.where(y[v] < knee - soft, y[v], np.where(y[v] > knee + soft, knee, knee - (knee + soft - y[v]) ** 2 / (4 * soft)))
    W = along(y)
    e = np.unique(np.sort(np.vstack([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1), axis=0)
    w = 1 / np.maximum(np.linalg.norm(V[e[:, 0]] - V[e[:, 1]], axis=1), 1e-5)
    A = coo_matrix((np.r_[w, w], (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (n, n)).tocsr()
    L = (diags(np.asarray(A.sum(1)).ravel()) - A).tocsr()
    is_skin = np.zeros(n, bool)
    is_skin[got['skin']] = True
    loose = is_skin.copy()                                                # what may bend: skin, the lining and flesh that bound it
    for v in got['lining'] + got['gum']:
        loose[v] = True
    for v in got['plate'] + got['tooth'] + got['spike'] + got['hook_l'] + got['hook_r']:
        loose[v] = False
    rigid = {}                                                            # vertex list -> bone
    for k, v in enumerate(got['spike']):
        rigid[f'spike {k}'] = (v, 'tail')
    # mandibles
    for s, sign in SIDES:
        arm = arms[s]
        hinge = arm['line'][0]
        reach = np.linalg.norm(V - hinge, axis=1)
        size = 0.055
        front = is_skin & (V[:, 0] * sign > 0) & (V[:, 1] < info['hinge_y'] - 0.8 * size) & (V[:, 2] < hinge[2] + 0.075)
        for v in got['tip_' + s]:
            front[v] = True
        own_teeth = np.concatenate([v for _, v in arm['teeth']])
        front[own_teeth] = True
        still = (~loose & ~front) | (reach > 2.1 * size) | (V[:, 1] > info['hinge_y'] + 1.3 * size) | (V[:, 0] * sign < 0.03)
        still &= ~front
        free = np.flatnonzero(~front & ~still)
        m = front.astype(float)
        if len(free):
            M = (L[free][:, free] + diags(np.full(len(free), 1e-6))).tocsc()
            m[free] = np.clip(splu(M).solve(-(L[free][:, np.flatnonzero(front)] @ np.ones(front.sum()))), 0, 1)
        d = np.interp(-V[:, 1], -arm['line'][:, 1], arm['long'])
        far = ramp(d, arm['joint'] - 0.028, arm['joint'] + 0.028)
        for at_, v in arm['teeth']:
            far[v] = float(at_ > arm['joint'])
        for v in got['tip_' + s]:
            far[v] = 1.0
        W *= (1 - m)[:, None]
        W[:, col[f'mandible_01_{s}']] += m * (1 - far)
        W[:, col[f'mandible_02_{s}']] += m * far
        for k, (at_, v) in enumerate(arm['teeth']):
            rigid[f'mandible tooth {s}{k}'] = (v, f'mandible_0{1 + int(at_ > arm["joint"])}_{s}')
        for k, v in enumerate(got['tip_' + s]):
            rigid[f'tip {s}{k}'] = (v, f'mandible_02_{s}')
    # throat flap
    joint = {b['name']: b for b in bones}
    v = got['flap'][0]
    a, b, c = (np.array(joint['flap_01']['head']), np.array(joint['flap_02']['head']), np.array(joint['flap_02']['tail']))
    first = (V[v] - a) @ (b - a) / np.linalg.norm(b - a)
    second = (V[v] - b) @ (c - b) / np.linalg.norm(c - b)
    hold = ramp(first, 0.0, 0.055)
    far = ramp(second, -0.03, 0.03)
    W[v] *= (1 - hold)[:, None]
    W[v, col['flap_01']] += hold * (1 - far)
    W[v, col['flap_02']] += hold * far
    # skull and upper teeth
    taken = {id(v) for v, _ in rigid.values()}
    for k, v in enumerate(got['tooth']):
        if id(v) not in taken:
            rigid[f'upper tooth {k}'] = (v, 'head')
    # hooks and their collars; between two hooks of one bone the skin goes with them, so the strip there does not crumple
    collar, share = np.zeros_like(W), np.zeros_like(W)
    near_skin = cKDTree(V[got['skin']]).query(V, distance_upper_bound=0.004)[0] < 0.004
    for number, g in enumerate(groups):
        group, bone = g['hooks'], g['bone']
        for i, h in enumerate(group):
            rigid[f'hook {number} {i}'] = (h['v'], bone)
        size = float(np.mean([h['radius'] for h in group]))
        wide = float(np.clip(2.4 * size, 0.022, 0.055))
        edge = [e[np.isin(e, h['v']).all(1) & near_skin[e].all(1)] for h in group]                    # the rim as a line, not as loose corners
        rims = [h['rim'] for h in group] + [V[q[:, 0]] + (V[q[:, 1]] - V[q[:, 0]]) * t for q in edge for t in (0.25, 0.5, 0.75)] + [a['root'] + (b['root'] - a['root']) * t for a, b in zip(group, group[1:]) for t in np.linspace(0.1, 0.9, 9)[:, None]]
        d = cKDTree(np.vstack(rims)).query(V[got['skin']], distance_upper_bound=wide)[0]
        near = got['skin'][np.isfinite(d)]
        x = d[np.isfinite(d)] / wide
        collar[near, col[bone]] = 0.7 * (1 - x) + 0.3 * (1 - ramp(x, 0, 1))      # nearly straight: no steep place for a triangle to turn over in
        share[near, col[bone]] = collar[near, col[bone]] / np.maximum(d[np.isfinite(d)], 0.0005)
    held_by = np.minimum(collar.sum(1, keepdims=True), 1)                # two collars share the skin between them by distance, so the shear spreads over the gap
    W = W * (1 - held_by) + held_by * share / np.maximum(share.sum(1, keepdims=True), 1e-12)

    def harden(W):
        for v, bone in rigid.values():
            W[v] = 0
            W[v, col[bone]] = 1
        return W

    def finish(W):
        W = np.where(W >= np.sort(W, 1)[:, -influences][:, None], W, 0) if W.shape[1] > influences else W
        W = np.where(W > 0.004, W, 0)
        return W / W.sum(1, keepdims=True)
    W = harden(W)
    B = A.multiply(A).tocsr()                                             # near neighbours count most: a corner close to a stiff edge stays with it
    B = diags(1 / np.maximum(np.asarray(B.sum(1)).ravel(), 1)) @ B
    turned = lambda: {k: p for k, p in poses({b['name']: b for b in bones}, info).items() if p}
    held = np.zeros(n, bool)
    for v, _ in rigid.values():
        held[v] = True
    W, before, after = unfold(V, T, B, W, bones, deform, turned(), finish, held)
    limits, lowered = info['hook_swing_limit_deg'], {}
    while after:                                                          # skin too narrow for the swing of its two hooks: these hooks swing less
        tight = set()
        for way in ('hooks_forward', 'hooks_back'):
            tight |= {deform[k] for k in np.flatnonzero(W[T[folds(V, T, W, bones, deform, turned()[way])]].any((0, 1)))}
        tight = [b for b in tight if limits.get(b, 0) > SWING_FLOOR]
        if not tight:
            break
        for b in tight:
            lowered.setdefault(b, limits[b])
            limits[b] = round(max(0.88 * limits[b], SWING_FLOOR), 1)
        W, _, after = unfold(V, T, B, W, bones, deform, turned(), finish, held)
    info['hook_swing_lowered_from_deg'] = lowered
    info['folds'] = [before, after]
    info['rigid_pieces'] = {'count': len(rigid), 'vertices': int(sum(len(v) for v, _ in rigid.values()))}
    info['slab_free_end_m'] = OVERHANG
    return deform, W, W.argmax(1)


def pose_matrices(bones, turns):
    """4 by 4 matrices of the bones under the turns of one pose, applied as quadruped_rom_blender.py does: from the root
    outward, about the place where the head of the bone is by then. A move carries everything alike and folds nothing."""
    out = {}
    for b in bones:
        M = np.eye(4) if b['parent'] is None else out[b['parent']].copy()
        axis, degrees = turns.get(b['name'], ('X', 0.0))
        if axis != 'MOVE' and degrees:
            k = np.array({'X': (-1.0, 0, 0), 'Y': (0, 1.0, 0), 'Z': (0, 0, 1.0)}[axis] if isinstance(axis, str) else axis, float)
            R = Rotation.from_rotvec(np.radians(degrees) * k / np.linalg.norm(k)).as_matrix()
            at = M[:3, :3] @ np.array(b['head']) + M[:3, 3]
            M[:3, :3], M[:3, 3] = R @ M[:3, :3], R @ (M[:3, 3] - at) + at
        out[b['name']] = M
    return out


def folds(V, T, W, bones, deform, turns, margin=1.05):
    """Triangles that turn over in one pose taken margin times further."""
    M = pose_matrices(bones, {b: (a, d if a == 'MOVE' else d * margin) for b, (a, d) in turns.items()})
    M = np.array([M[b] for b in deform])
    skin = np.einsum('nb,bij->nij', W, M[:, :3, :4])
    posed = np.einsum('nij,nj->ni', skin[:, :, :3], V) + skin[:, :, 3]
    return np.flatnonzero(rom_skin_metrics.normal_metrics(V, posed, T, W, M)['failed'])


def unfold(V, T, B, W, bones, deform, pose_set, finish, held, rounds=60, margin=1.05):
    """Repair the weights round every triangle that turns over in a ROM pose taken margin times further; B: mean over the
    neighbours. The held vertices (hooks, teeth, spike) are never touched, the skin round them gives way. Every fold is
    judged for itself: a change stays where it leaves fewer folds than before and is taken back elsewhere. Wide folds are
    smoothed, in every second round the corners of a triangle move as one; loosen() takes what neither reaches."""
    probes = []
    for turns in pose_set.values():
        M = pose_matrices(bones, {b: (a, d if a == 'MOVE' else d * margin) for b, (a, d) in turns.items()})
        probes.append(np.array([M[b] for b in deform]))

    def folded(w, faces):
        bad = np.zeros(len(faces), bool)
        verts, t = np.unique(T[faces], return_inverse=True)
        t, x = t.reshape(-1, 3), w[verts]
        for M in probes:
            skin = np.einsum('nb,bij->nij', x, M[:, :3, :4])
            posed = np.einsum('nij,nj->ni', skin[:, :, :3], V[verts]) + skin[:, :, 3]
            bad |= rom_skin_metrics.normal_metrics(V[verts], posed, t, x, M)['failed']
        return bad
    link = lambda e: connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (len(V),) * 2), directed=False)[1]
    e = np.vstack([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
    W = finish(W)
    bad = folded(W, np.arange(len(T)))
    first = int(bad.sum())
    for turn in range(rounds):
        if not bad.any():
            break
        power, whole = divmod(turn, 2)
        near = np.zeros(len(V))
        near[T[bad].ravel()] = 1
        work, keep = W.copy(), held.copy()
        if whole:
            t = T[bad]
            piece, ids = link(np.vstack([t[:, [0, 1]], t[:, [1, 2]]])), np.unique(t)
            for q in np.unique(piece[ids]):
                v = ids[piece[ids] == q]
                work[v[~held[v]]] = work[v[held[v]]].mean(0) if held[v].any() else work[v].mean(0)
            keep[ids] = True
        for _ in range(2 + power % 6):
            near = np.maximum(near, B @ near > 0)
        near = near > 0
        ids = np.flatnonzero(near & ~keep)
        for _ in range(1 + power % 9 if whole else 3 + 2 * (power % 12)):
            work[ids] = 0.4 * work[ids] + 0.6 * (B[ids] @ work)
        work[near] = finish(work[near])
        faces = np.flatnonzero(near[T].any(1))
        zone = link(e[near[e].all(1)])                                    # one number for every separate place
        place = zone[T[faces][np.arange(len(faces)), near[T[faces]].argmax(1)]]
        after = folded(work, faces)
        better = np.bincount(place, after, zone.max() + 1) < np.bincount(place, bad[faces], zone.max() + 1)
        take = near & better[zone]
        W[take] = work[take]
        bad = folded(W, np.arange(len(T)))
    # what is left are needles between two stiff pieces
    star = coo_matrix((np.ones(T.size), (T.ravel(), np.repeat(np.arange(len(T)), 3))), (len(V), len(T))).tocsr()
    for f in np.flatnonzero(bad):
        ring = np.unique(star[np.unique(T[star[T[f]].indices])].indices)
        area = np.unique(T[ring])
        old = W[area].copy()
        most, keep = folded(W, ring).sum(), old
        for v, u in [(None, None)] + [(v, u) for v in T[f][~held[T[f]]] for u in np.setdiff1d(T[star[v].indices], v)]:      # as it stands, then one corner fixed to each of its neighbours in turn
            if not most:
                break
            W[area] = old
            if v is not None:
                W[v] = W[u]
            loosen(ring, V, T, W, star, np.array(probes), finish, held, v)
            now = folded(W, ring).sum()
            if now < most:
                most, keep = now, W[area].copy()
        W[area] = keep
    return W, first, int(folded(W, np.arange(len(T))).sum())


def loosen(ring, V, T, W, star, probes, finish, held, fixed=None, steps=60, bound=-0.3):
    """Free the folded triangles of a small area: its loose corners (all but the fixed one) move one at a time toward the
    weights of a neighbour, always the move that lowers the sum of how far the triangles are turned beyond bound (the cosine
    of rom_skin_metrics, which fails at -0.5), so several corners can make room together. Changes W in place."""
    loose = np.unique(T[ring])
    loose = loose[~held[loose] & (loose != (-1 if fixed is None else fixed))]

    def turned(v, rows):
        """For every row of weights tried on corner v: how far the triangles round it are turned over, all poses."""
        faces = star[v].indices
        verts, t = np.unique(T[faces], return_inverse=True)
        t = t.reshape(-1, 3)
        w = np.repeat(W[verts][None], len(rows), 0)
        w[:, np.searchsorted(verts, v)] = rows
        used = np.flatnonzero(w.any((0, 1)))
        skin = np.einsum('cvb,pbij->cpvij', w[:, :, used], probes[:, used, :3, :4])
        posed = np.einsum('cpvij,vj->cpvi', skin[..., :3], V[verts]) + skin[..., 3]
        rest = V[verts]
        flat = np.cross(rest[t[:, 1]] - rest[t[:, 0]], rest[t[:, 2]] - rest[t[:, 0]])
        a, b, c = (posed[:, :, t[:, k]] for k in range(3))
        now = np.cross(b - a, c - a)
        det = np.linalg.det(skin[..., :3])
        back = np.linalg.inv(np.where((det > 1e-6)[..., None, None], skin[..., :3], np.eye(3)))      # its transpose carries a normal
        due = np.einsum('cptji,tj->cpti', back[:, :, t].mean(3), flat)
        cosine = (due * now).sum(-1) / np.maximum(np.linalg.norm(due, axis=-1) * np.linalg.norm(now, axis=-1), 1e-30)
        return np.maximum(bound - cosine, 0).sum((1, 2)) + 10.0 * (det <= 1e-6).sum((1, 2))
    dirty, found = set(loose.tolist()), {}
    for _ in range(steps):
        for v in dirty:
            near = np.setdiff1d(T[star[v].indices], v)
            rows = np.vstack([W[v]] + [finish((1 - share) * W[v][None] + share * W[near]) for share in (0.15, 0.4, 0.7, 1.0)])
            cost = turned(v, rows)
            k = int(np.argmin(cost))
            found[v] = (cost[0] - cost[k], rows[k])
        v = max(found, key=lambda k: found[k][0], default=None)
        if v is None or found[v][0] < 1e-6:
            return
        W[v] = found[v][1]
        dirty = set(np.unique(T[star[np.unique(T[star[v].indices])].indices]).tolist()) & set(loose.tolist())      # only what the move can have changed


def main():
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('mesh')
    p.add_argument('out')
    p.add_argument('--influences', type=int, default=8)
    a = p.parse_args()
    z = np.load(a.mesh)
    V, T, part, names = z['V'].astype(float), z['T'].astype(np.int64), z['part'].astype(np.int64), [str(x) for x in z['names']]
    bones, info, got, groups, arms = measure(V, T, part, names)
    deform, W, label = weights(V, T, part, names, bones, info, got, groups, arms, a.influences)
    r, c = np.nonzero(W)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    np.savez(out / 'weights.npz', rows=r, cols=c, vals=W[r, c], label=label)
    (out / 'skeleton.json').write_text(json.dumps({'bones': bones, 'bone_count': len(bones), 'deform_bones': deform, 'measurement': info}, indent=1), encoding='utf8')
    print('SKELETON', len(bones), 'bones', len(deform), 'deform', info['rings'], 'body bones', 'folds', info['folds'], 'influences', int((W > 0).sum(1).max()))


if __name__ == '__main__':
    main()
