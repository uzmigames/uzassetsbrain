"""Skeleton and weights of a winged biped (two legs, forelimbs that are wings with struts and a skin, one tail chain).
System python: numpy + scipy. No Blender; the Blender side is winged_biped_rig_blender.py.

  python Pipeline/rig/winged_biped_skeleton.py IN.npz OUT_DIR [--influences 8] [--plan PLAN.json]

IN.npz: V (n, 3), T (m, 3) of the low in metres (ground z = 0, head toward -Y, the creature's left toward +X), part (m)
and names: the named physical parts the low/UV stage leaves on the mesh (attribute UV_region, property part_names):
  skull jaw mouth_upper mouth_lower tooth_* neck neck_spike_* ribcage core trunk back_plates tail tail_thorn_* barb
  thigh_S shin_S foot_S talon_S_* upperarm_S forearm_S hand_S strut_S_K wclaw_S_K   (S = L or R, K = 1..n, 1 leading)
  wing_S_K  the skin sheets: K < n between strut K and K + 1, K = n between the last strut, the arm and the flank
Every joint is measured on the borders between those parts (shoulder, elbow, wrist, strut roots, hip, knee, ankle, toe
roots, jaw hinge) or on the centre line of a part (neck, tail, struts with their knuckles, the hock inside the shin).
Bones are ours: root, pelvis, spine_01-02, chest, neck_01-05, head, jaw, tail_01-NN, barb, clavicle, upperarm, forearm,
hand, strutK_0J, thigh, shin, hock, foot, toeK_0J, the sockets mount and mouth, and the pleat bones of the skin webK_0J (they carry the middle line of
a gap, so a folding wing gathers its skin instead of shrinking it; winged_biped_pose.py places them from the struts).
Weights: smooth steps along each chain, hard shells (skull, teeth, claws, ribs) on one bone, a diffusion over the soft
parts only, and on each skin sheet the harmonic blend of its frame plus the pleat bones. PLAN.json (optional):
{"joints": {bone: {"head": [x, y, z], "tail": [x, y, z]}}} replaces single joints before the weights.
Writes OUT_DIR/skeleton.json and OUT_DIR/weights.npz (rows, cols, vals: vertex, deform bone, weight)."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix, diags
from scipy.sparse.csgraph import dijkstra
from scipy.sparse.linalg import splu
from scipy.spatial import cKDTree

NECK, TAIL = 5, 10
BODY = ('neck', 'trunk', 'ribcage', 'core', 'back_plates')
RIGID = ('skull', 'jaw', 'mouth', 'tooth', 'neck_spike', 'ribcage', 'core', 'tail_thorn', 'barb', 'talon', 'wclaw')
SPINE = (0.0, 0.24, 0.44, 0.64)          # pelvis, spine_01, spine_02, chest along the line pelvis -> neck base
SHOULDER = 0.19                          # metres: reach of the clavicle on the body
CREST = 0.14                             # metres: a longer root is a crest, not a single spike
PLEAT = 0.85                             # share of the pleat bones on the middle line of a gap


class Unfit(ValueError):
    pass


def smooth(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


class Low:
    def __init__(self, V, T, part, names):
        self.V, self.T, self.part = np.asarray(V, float), np.asarray(T, np.int64), np.asarray(part, int)
        self.names = [str(n) for n in names]
        self.verts = {n: np.unique(self.T[self.part == i]) for i, n in enumerate(self.names)}
        e = np.concatenate([self.T[:, [0, 1]], self.T[:, [1, 2]], self.T[:, [2, 0]]])
        e = np.unique(np.sort(e, 1), axis=0)
        self.edges = e
        w = np.linalg.norm(self.V[e[:, 0]] - self.V[e[:, 1]], axis=1)
        n = len(self.V)
        self.G = coo_matrix((np.r_[w, w], (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (n, n)).tocsr()

    def of(self, *starts):
        """Vertices of every part whose name starts with one of the given words."""
        found = [v for n, v in self.verts.items() if n.startswith(starts)]
        if not found:
            raise Unfit(f'no part named {starts}')
        return np.unique(np.concatenate(found))

    def ring(self, a, b):
        """The border vertices between two groups of parts."""
        r = np.intersect1d(self.of(*a), self.of(*b))
        if len(r) < 3:
            raise Unfit(f'no border between {a} and {b}')
        return r

    def centre_line(self, part, start, stop, count, mirror=False):
        """count + 1 points along a tube part: centroids of the slices of the share d(start) / (d(start) + d(stop))."""
        v = self.of(part)
        G = self.G[v][:, v]
        at = {int(x): i for i, x in enumerate(v)}
        d0 = dijkstra(G, indices=[at[int(x)] for x in start if int(x) in at], min_only=True)
        d1 = dijkstra(G, indices=[at[int(x)] for x in stop if int(x) in at], min_only=True)
        s = d0 / np.maximum(d0 + d1, 1e-9)
        points = [self.V[start].mean(0)]
        for k in range(1, count):
            m = np.abs(s - k / count) < 0.35 / count
            if m.sum() < 6:
                raise Unfit(f'{part}: slice {k} of {count} is empty')
            points.append((self.V[v[m]].min(0) + self.V[v[m]].max(0)) / 2)
        points.append(self.V[stop].mean(0))
        points = np.array(points)
        if mirror:
            points[:, 0] = 0.0
        return points


def resample(P, count):
    l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    x = np.linspace(0, l[-1], count + 1)
    return np.stack([np.interp(x, l, P[:, i]) for i in range(3)], 1)


def knuckles(low, part, start, stop):
    """The joints of a strut: its ends and the rings where the bone swells between them."""
    a, b = low.V[start].mean(0), low.V[stop].mean(0)
    P = low.centre_line(part, start, stop, 16)
    v = low.V[low.of(part)]
    l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    fine = np.linspace(0, l[-1], 161)
    C = np.stack([np.interp(fine, l, P[:, i]) for i in range(3)], 1)
    d, near = cKDTree(C).query(v)
    r = np.array([np.percentile(d[np.abs(near - i) <= 2], 85) if (np.abs(near - i) <= 2).sum() > 5 else np.nan for i in range(161)])
    r = np.interp(np.arange(161), np.flatnonzero(np.isfinite(r)), r[np.isfinite(r)])
    r = np.convolve(np.pad(r, 2, 'edge'), np.ones(5) / 5, 'valid')
    peaks = []
    for i in np.argsort(-r):
        if 0.18 * 160 < i < 0.80 * 160 and r[i] > 1.12 * np.median(r) and all(abs(i - j) > 26 for j in peaks):
            peaks.append(int(i))
    peaks = sorted(peaks[:2])
    if not peaks:
        peaks = [80]
    return np.array([a] + [C[i] for i in peaks] + [b])


def measure(low, plan=None):
    """{bone: [head, tail, parent, deform]} in parent-first order and the notes of the measurement."""
    V = low.V
    bones, notes = {}, {}

    def add(name, head, tail, parent, deform=True):
        bones[name] = [np.asarray(head, float), np.asarray(tail, float), parent, deform]
    sides = ('L', 'R')
    hip = {s: V[low.ring([f'thigh_{s}'], ['trunk'])].mean(0) for s in sides}
    shoulder = {s: V[low.ring([f'upperarm_{s}'], BODY)] for s in sides}
    base = V[low.ring(['neck'], ['ribcage'])].mean(0) * [0, 1, 1]
    pelvis = (hip['L'] + hip['R']) / 2 * [0, 1, 1] + [0, 0.05, 0.05]
    add('root', (0, 0, 0), (0, 0, 0.25), None, False)
    marks = [pelvis + (base - pelvis) * f for f in SPINE] + [base]
    for name, a, b, parent in zip(('pelvis', 'spine_01', 'spine_02', 'chest'), marks[:-1], marks[1:], ('root', 'pelvis', 'spine_01', 'spine_02')):
        add(name, a, b, parent)
    # neck and head
    skull = low.ring(['skull', 'jaw'], ['neck'])
    collar = low.ring(['neck'], ['ribcage', 'back_plates'])
    line = low.centre_line('neck', skull, collar, 10, mirror=True)[::-1]
    line = np.vstack([base, line[np.linalg.norm(line - base, axis=1).argmin() + 1:]]) if np.linalg.norm(line - base, axis=1).argmin() < 6 else line
    line = resample(line, NECK)
    for k in range(NECK):
        add(f'neck_{k + 1:02d}', line[k], line[k + 1], f'neck_{k:02d}' if k else 'chest')
    beak = V[low.of('skull')]
    add('head', line[-1], beak[beak[:, 1].argmin()] * [0, 1, 1], f'neck_{NECK:02d}')
    hinge = V[low.ring(['skull'], ['jaw'])]
    hinge = np.array([0, np.percentile(hinge[:, 1], 90), np.median(hinge[:, 2])])
    chin = V[low.of('jaw')]
    add('jaw', hinge, chin[chin[:, 1].argmin()] * [0, 1, 1], 'head')
    up, down = (bones[b][1] - hinge for b in ('head', 'jaw'))
    notes['gape_deg'] = round(float(np.degrees(np.arccos(up @ down / np.linalg.norm(up) / np.linalg.norm(down)))), 2)
    # tail
    tv = V[low.of('tail', 'back_plates')]
    end = V[low.ring(['tail'], ['barb'])].mean(0) * [0, 1, 1]
    y0 = pelvis[1] + 0.22 * (0 - pelvis[1]) if pelvis[1] < 0 else pelvis[1] + 0.2
    y0 = max(y0, V[low.of('tail')][:, 1].min())
    ys = np.linspace(y0, end[1], 40)
    zs = [np.mean(np.percentile(tv[np.abs(tv[:, 1] - y) < 0.03][:, 2], [10, 60])) for y in ys]
    tail = resample(np.c_[np.zeros(40), ys, np.convolve(np.pad(zs, 3, 'edge'), np.ones(7) / 7, 'valid')], TAIL)
    for k in range(TAIL):
        add(f'tail_{k + 1:02d}', tail[k], tail[k + 1], f'tail_{k:02d}' if k else 'pelvis')
    tip = V[low.of('barb')]
    add('barb', tail[-1], tip[tip[:, 1].argmax()] * [0, 1, 1], f'tail_{TAIL:02d}')
    count = max(int(n.split('_')[2]) for n in low.names if n.startswith('strut_'))
    notes['struts'] = count
    for s in sides:
        q, sign = '_' + s.lower(), 1 if s == 'L' else -1
        # leg: hip, knee, hock (the farthest point of the shin's centre line from its chord), ankle, toes
        knee = V[low.ring([f'thigh_{s}'], [f'shin_{s}'])].mean(0)
        kr, ar = low.ring([f'thigh_{s}'], [f'shin_{s}']), low.ring([f'shin_{s}'], [f'foot_{s}'])
        ankle = V[ar].mean(0)
        shin = low.centre_line(f'shin_{s}', kr, ar, 14)
        d = ankle - knee
        off = np.linalg.norm(np.cross(shin - knee, d / np.linalg.norm(d)), axis=1)
        hock = shin[off.argmax()]
        notes[f'hock_bend_m{q}'] = round(float(off.max()), 4)
        joint = hip[s] * [0.92, 1, 1] + [0, 0.02, 0.03]
        add('thigh' + q, joint, knee, 'pelvis')
        add('shin' + q, knee, hock, 'thigh' + q)
        add('hock' + q, hock, ankle, 'shin' + q)
        claws = []
        for n in low.names:
            if n.startswith(f'talon_{s}_'):
                r = V[low.ring([n], [f'foot_{s}'])].mean(0)
                v = V[low.verts[n]]
                claws.append((n, r, v[np.linalg.norm(v - r, axis=1).argmax()], np.ptp(v, 0).max()))
        claws = [c for c in claws if c[3] > 0.04]
        middle = np.mean([c[1] for c in claws], 0)
        palm = np.array([ankle[0] * 0.5 + middle[0] * 0.5, middle[1], middle[2] + 0.02])
        add('foot' + q, ankle, palm, 'hock' + q)
        claws.sort(key=lambda c: np.arctan2((c[1][0] - palm[0]) * sign, -(c[1][1] - palm[1])))
        toes = {}
        for k, (n, r, t, _) in enumerate(claws, 1):
            reach = np.linalg.norm(r - palm)
            toes[n] = f'toe{k}_{"02" if reach > 0.085 else "01"}{q}'
            if reach > 0.085:
                add(f'toe{k}_01{q}', palm + 0.30 * (r - palm), r, 'foot' + q)
                add(f'toe{k}_02{q}', r, t, f'toe{k}_01{q}')
            else:
                add(f'toe{k}_01{q}', r, t, 'foot' + q)
        notes['toes' + q] = toes
        # wing
        c = shoulder[s].mean(0)
        c = c + [-sign * 0.02, 0, 0]
        add('clavicle' + q, (sign * 0.05, c[1], c[2] + 0.02), c, 'chest')
        elbow = V[low.ring([f'upperarm_{s}'], [f'forearm_{s}'])].mean(0)
        wrist = V[low.ring([f'forearm_{s}'], [f'hand_{s}'])].mean(0)
        roots = {k: low.ring([f'hand_{s}'], [f'strut_{s}_{k}']) for k in range(1, count + 1)}
        add('upperarm' + q, c, elbow, 'clavicle' + q)
        add('forearm' + q, elbow, wrist, 'upperarm' + q)
        add('hand' + q, wrist, wrist + 0.6 * (np.mean([V[r].mean(0) for r in roots.values()], 0) - wrist), 'forearm' + q)
        for k, r in roots.items():
            stop = low.ring([f'strut_{s}_{k}'], [f'wclaw_{s}_{k}'])
            J = knuckles(low, f'strut_{s}_{k}', r, stop)
            for j in range(len(J) - 1):
                add(f'strut{k}_{j + 1:02d}{q}', J[j], J[j + 1], f'strut{k}_{j:02d}{q}' if j else 'hand' + q)
            notes[f'strut{k}{q}'] = [round(float(x), 3) for x in np.linalg.norm(np.diff(J, axis=0), axis=1)]
    # pleat bones on the middle line of every gap: (gap, s share across, parent, rows)
    webs = {}
    for s in sides:
        q = '_' + s.lower()
        for k in range(1, count + 1):
            sheet = Sheet(low, f'wing_{s}_{k}')
            lines = [(f'web{k}', 0.5, 'hand' + q, (0.12, 0.42, 0.72, 1.0))] if k < count else \
                    [(f'web{k}', 0.30, 'forearm' + q, (0.10, 0.55, 1.0)), (f'web{k + 1}', 0.72, 'upperarm' + q, (0.10, 0.55, 1.0))]
            for name, across, parent, rows in lines:
                P = sheet.at(across, np.array(rows))
                for j in range(len(rows) - 1):
                    bone = f'{name}_{j + 1:02d}{q}'
                    add(bone, P[j], P[j + 1], f'{name}_{j:02d}{q}' if j else parent)
                    webs[bone] = {'sheet': f'wing_{s}_{k}', 'across': across, 'row': rows[j]}
    notes['webs'] = webs
    # sockets, no weights: the rider on the back plates over the middle of the trunk, the breath at the back of the mouth
    seat = (marks[1] + marks[3]) / 2
    back = V[low.of('back_plates')]
    back = back[(np.abs(back[:, 0]) < 0.05) & (np.abs(back[:, 1] - seat[1]) < 0.05)]
    seat = np.array([0, seat[1], back[:, 2].max()])
    add('mount', seat, seat + [0, 0, 0.12], 'spine_02', False)
    throat = V[low.of('mouth')].mean(0) * [0, 1, 1]
    aim = (bones['head'][1] + bones['jaw'][1]) / 2 - throat
    add('mouth', throat, throat + 0.12 * aim / np.linalg.norm(aim), 'head', False)
    for name, joint in ((plan or {}).get('joints') or {}).items():
        if name not in bones:
            raise Unfit(f'plan joint {name} is not a bone of this skeleton')
        for i, key in enumerate(('head', 'tail')):
            if key in joint:
                bones[name][i] = np.asarray(joint[key], float)
    return bones, notes


class Sheet:
    """A skin sheet of the low, a regular grid: column 0 on the leading strut, row 0 at the hand or the arm."""

    def __init__(self, low, name):
        i = low.names.index(name)
        T = low.T[low.part == i]
        self.v = np.unique(T)
        P = low.V[self.v]
        n = len(self.v)
        G = low.G[self.v][:, self.v]
        he = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
        key = np.sort(he, 1) @ np.array([len(low.V), 1])
        u, c = np.unique(key, return_counts=True)
        rim = np.unique(np.c_[u[c == 1] // len(low.V), u[c == 1] % len(low.V)])
        # build_sheets writes the grid column by column, so the vertex order is (column, row)
        s, k = name.split('_')[1], int(name.split('_')[2])
        for rows in range(8, 80):
            if n % rows:
                continue
            grid = np.arange(n).reshape(-1, rows)
            if len(grid) < 4:
                continue
            frame = np.unique(np.r_[grid[0], grid[-1], grid[:, 0], grid[:, -1]])
            if len(frame) == len(rim) and (self.v[frame] == rim).all():
                self.grid = grid
                break
        else:
            raise Unfit(f'{name} is not a regular grid')
        self.P, self.G, self.T = P, G, T
        self.cols, self.rows = self.grid.shape

    def at(self, across, rows):
        """Points at a share across the gap and shares along the rows."""
        g = self.P[self.grid]
        x = across * (self.cols - 1)
        i = min(int(x), self.cols - 2)
        line = g[i] * (1 - (x - i)) + g[i + 1] * (x - i)
        y = np.asarray(rows) * (self.rows - 1)
        j = np.minimum(y.astype(int), self.rows - 2)
        f = (y - j)[:, None]
        return line[j] * (1 - f) + line[j + 1] * f


def chain(P, joints, width):
    """(vertices, segments) weights of a chain: smooth steps across its joints, half width a share of the shorter side."""
    J = np.asarray(joints)
    seg = np.diff(J, axis=0)
    L = np.linalg.norm(seg, axis=1)
    acc = np.r_[0, np.cumsum(L)]
    t = np.full(len(P), 0.0)
    best = np.full(len(P), np.inf)
    for i in range(len(seg)):
        u = ((P - J[i]) @ seg[i]) / L[i] ** 2
        lo, hi = (-9 if i == 0 else 0), (9 if i == len(seg) - 1 else 1)
        c = np.clip(u, lo, hi)
        d = np.linalg.norm(P - J[i] - c[:, None] * seg[i], axis=1)
        m = d < best
        t[m], best[m] = (acc[i] + c * L[i])[m], d[m]
    W = np.ones((len(P), len(seg)))
    for i in range(1, len(seg)):
        h = min(width, 0.45 * min(L[i - 1], L[i]))
        up = smooth((t - acc[i] + h) / (2 * h))
        W[:, i:] *= up[:, None]
        W[:, :i] *= (1 - up)[:, None]
    return W / W.sum(1, keepdims=True)


def weigh(low, bones, notes, influences):
    V, n = low.V, len(low.V)
    deform = [b for b, v in bones.items() if v[3]]
    col = {b: i for i, b in enumerate(deform)}
    W = np.zeros((n, len(deform)))
    done = np.zeros(n, bool)
    hard = np.zeros(n, bool)

    def put(v, names, w):
        W[v] = 0.0
        for b, x in zip(names, np.atleast_2d(w).T if np.ndim(w) > 1 else [w]):
            W[v, col[b]] += x
        done[v] = True
    head = lambda b: bones[b][0]
    joints = lambda *names: [head(b) for b in names] + [bones[names[-1]][1]]
    spine = ('pelvis', 'spine_01', 'spine_02', 'chest')
    necks = tuple(f'neck_{k + 1:02d}' for k in range(NECK))
    tails = tuple(f'tail_{k + 1:02d}' for k in range(TAIL))

    def along(part, names, width):
        v = low.of(part)
        put(v, names, chain(V[v], joints(*names), width))
    along('trunk', spine, 0.07)
    v = low.of('back_plates')
    names = tails[::-1] + spine
    put(v, names, chain(V[v], [bones[tails[-1]][1]] + [head(b) for b in tails[::-1]] + [head(b) for b in spine[1:]] + [bones['chest'][1]], 0.07))
    along('neck', ('chest',) + necks, 0.09)
    v = low.verts['tail']
    put(v, ('pelvis',) + tails, chain(V[v], [head('pelvis')] + joints(*tails), 0.06))
    for s in 'LR':
        q = '_' + s.lower()
        along(f'thigh_{s}', ('thigh' + q,), 0.08)
        along(f'shin_{s}', ('shin' + q, 'hock' + q), 0.05)
        v = low.verts[f'foot_{s}']
        toes = [b for b in bones if b.startswith('toe') and b.endswith('_01' + q)]
        firsts = [b for b in toes if b.replace('_01', '_02') in bones]
        w = np.zeros((len(v), 1 + len(firsts)))
        d = np.stack([np.linalg.norm(V[v] - head(b) - np.clip(((V[v] - head(b)) @ (bones[b][1] - head(b))) / np.sum((bones[b][1] - head(b)) ** 2), 0, 1)[:, None] * (bones[b][1] - head(b)), axis=1) for b in firsts], 1)
        k = d.argmin(1)
        b0 = np.array([head(b) for b in firsts])[k]
        ax = np.array([bones[b][1] - head(b) for b in firsts])[k]
        u = ((V[v] - b0) * ax).sum(1) / (ax ** 2).sum(1)
        w[np.arange(len(v)), 1 + k] = smooth(u / 0.5 + 0.35)
        w[:, 0] = 1 - w.sum(1)
        put(v, ['foot' + q] + firsts, w)
        along(f'upperarm_{s}', ('clavicle' + q, 'upperarm' + q), 0.10)
        # the shoulder: the body round the joint goes with the clavicle, so a wing beat is shared by two joints
        v = np.setdiff1d(low.of('neck', 'back_plates', 'trunk'), low.of('neck_spike'))
        d = np.linalg.norm(V[v] - head('upperarm' + q), axis=1)
        v, share_ = v[d < SHOULDER], smooth(1.3 * (1 - d[d < SHOULDER] / SHOULDER))
        W[v] *= (1 - share_)[:, None]
        W[v, col['clavicle' + q]] += share_
        along(f'forearm_{s}', ('forearm' + q,), 0.08)
        along(f'hand_{s}', ('hand' + q,), 0.05)
        for k in range(1, notes['struts'] + 1):
            names = [b for b in bones if b.startswith(f'strut{k}_') and b.endswith(q)]
            along(f'strut_{s}_{k}', names, 0.03)
    # joints between soft parts: the diffusion below; hard shells keep one bone
    soft = done.copy()
    for name, v in low.verts.items():
        if not name.startswith(RIGID):
            continue
        if name.startswith(('skull', 'mouth_upper', 'tooth')):
            b = 'head'
        elif name.startswith(('jaw', 'mouth_lower')):
            b = 'jaw'
        elif name.startswith(('ribcage', 'core')):
            b = 'chest'
        elif name == 'barb':
            b = 'barb'
        elif name.startswith('wclaw'):
            _, s, k = name.split('_')
            b = [x for x in bones if x.startswith(f'strut{k}_') and x.endswith('_' + s.lower())][-1]
        elif name.startswith('talon'):
            q = '_' + name.split('_')[1].lower()
            b = notes['toes' + q].get(name, 'foot' + q)
        else:
            continue
        if name.startswith('tooth'):                                  # a tooth goes with the jaw its root stands on
            jaw = np.intersect1d(v, np.union1d(low.of('jaw'), low.of('mouth_lower')))
            b = 'jaw' if len(jaw) > len(np.intersect1d(v, np.union1d(low.of('skull'), low.of('mouth_upper')))) else 'head'
        put(v, [b], np.ones(len(v)))
        soft[v] = False
        hard[v] = True
    # the rim of the ribs gives way where the arm and the neck pull on it; the ribs themselves stay hard
    rim = np.intersect1d(low.verts['ribcage'], np.concatenate([low.of('upperarm'), low.verts['neck'], low.verts['trunk']]))
    rim = low.verts['ribcage'][np.isfinite(dijkstra(low.G, indices=rim, min_only=True, limit=0.03)[low.verts['ribcage']])]
    soft[rim] = True
    lips = np.intersect1d(low.of('mouth_upper', 'skull'), low.of('jaw', 'mouth_lower'))
    # diffusion over the closed body: soft vertices follow their neighbours; the cheek opens between skull and jaw
    body = np.flatnonzero(done)
    e = low.edges[np.isin(low.edges[:, 0], body) & np.isin(low.edges[:, 1], body)]
    A = coo_matrix((np.ones(2 * len(e)), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (n, n)).tocsr()
    A = diags(1 / np.maximum(np.asarray(A.sum(1)).ravel(), 1)) @ A
    if len(lips):
        d = dijkstra(low.G, indices=lips, min_only=True, limit=0.05)
        cheek = np.isfinite(d) & done & np.isin(np.arange(n), np.union1d(low.of('mouth_upper', 'mouth_lower'), low.of('skull', 'jaw')))
        near = V[:, 1] > np.percentile(V[lips][:, 1], 30)
        soft |= cheek & near
    mean = float(np.linalg.norm(V[e[:, 0]] - V[e[:, 1]], axis=1).mean())
    rounds = int(np.ceil((0.045 / mean) ** 2 * 2))
    for _ in range(rounds):
        W[soft] = 0.5 * W[soft] + 0.5 * (A @ W)[soft]
    # spikes and thorns stand rigid on the mean weights of their root; a crest longer than a spike follows the neck under it
    for name, v in low.verts.items():
        if name.startswith(('neck_spike', 'tail_thorn')):
            root = np.intersect1d(v, np.concatenate([x for m, x in low.verts.items() if m != name]))
            v = np.setdiff1d(v, root)
            gap, near = cKDTree(V[root]).query(V[v])
            if np.ptp(V[root], 0).max() > CREST:
                w = np.array([np.average(W[root], axis=0, weights=np.exp(-((V[root] - V[root[i]]) ** 2).sum(1) / (2 * 0.03 ** 2))) for i in near])
            else:
                w = W[root].mean(0)
                w[np.argsort(-w)[2:]] = 0
            t = smooth(gap / 0.02)[:, None]
            W[v] = t * w / np.sum(w, -1, keepdims=True) + (1 - t) * W[root[near]]
            done[v] = True

    def cut(M, keep):
        M = M.copy()
        drop = np.argsort(-M, axis=1)[:, keep:]
        np.put_along_axis(M, drop, 0.0, 1)
        M[M < 0.01] = 0
        return M / np.maximum(M.sum(1, keepdims=True), 1e-12)
    W[body] = cut(W[body], min(influences, 6))
    # skin sheets: the frame rides on what it is tucked into, the inside is harmonic, the middle line has the pleat bones
    count = notes['struts']
    for name in [m for m in low.names if m.startswith('wing_')]:
        _, s, k = name.split('_')
        k, q = int(k), '_' + s.lower()
        sh = Sheet(low, name)
        g = sh.grid
        frame = {'left': (g[0], [f'strut_{s}_{k}', f'hand_{s}']),
                 'right': (g[-1], [f'strut_{s}_{k + 1}', f'hand_{s}'] if k < count else ['trunk', 'back_plates', 'ribcage', 'core']),
                 'top': (g[1:-1, 0], [f'hand_{s}'] if k < count else [f'forearm_{s}', f'upperarm_{s}', f'hand_{s}'])}
        U = np.zeros((len(sh.v), len(deform)))
        fixed = np.zeros(len(sh.v), bool)
        for idx, parts in frame.values():
            src = low.of(*parts)
            near = cKDTree(V[src]).query(sh.P[idx], k=6)[1]
            U[idx] = cut(W[src[near]].mean(1), 2)
            fixed[idx] = True
        w = sh.G.copy()
        w.data = 1 / np.maximum(w.data, 1e-6)
        Lp = (diags(np.asarray(w.sum(1)).ravel()) - w).tocsr()
        free = np.flatnonzero(~fixed)
        used = np.flatnonzero(U.any(0))
        U[np.ix_(free, used)] = splu(Lp[free][:, free].tocsc()).solve(-(Lp[free][:, np.flatnonzero(fixed)] @ U[np.ix_(np.flatnonzero(fixed), used)]))
        share = np.repeat(np.linspace(0, 1, sh.cols)[:, None], sh.rows, 1)
        row = np.repeat(np.linspace(0, 1, sh.rows)[None], sh.cols, 0)
        lines = [(f'web{k}', 0.0, 0.5, 1.0)] if k < count else [(f'web{k}', 0.0, 0.30, 0.52), (f'web{k + 1}', 0.52, 0.72, 1.0)]
        total = np.zeros(len(sh.v))
        X = np.zeros_like(U)
        for bone, a, m, b in lines:
            chain_ = [x for x in deform if x.startswith(bone + '_') and x.endswith(q)]
            tent = np.where(share <= m, (share - a) / (m - a), (b - share) / (b - m)).clip(0, 1)
            phi = (PLEAT * tent * smooth(row / 0.25)).ravel()[np.argsort(g.ravel())]
            rows = [notes['webs'][x]['row'] for x in chain_] + [1.0]
            r = row.ravel()[np.argsort(g.ravel())]
            c = np.ones((len(sh.v), len(chain_)))
            for i in range(1, len(chain_)):
                h = 0.3 * min(rows[i] - rows[i - 1], rows[i + 1] - rows[i])
                up = smooth((r - rows[i] + h) / (2 * h))
                c[:, i:] *= up[:, None]
                c[:, :i] *= (1 - up)[:, None]
            for i, x in enumerate(chain_):
                X[:, col[x]] += phi * c[:, i]
            total += phi
        # what the pose module needs to place a pleat bone: the harmonic bind of its ends and of the gap's two edges there
        for x in [b for b in notes['webs'] if notes['webs'][b]['sheet'] == name]:
            web = notes['webs'][x]
            later = [notes['webs'][b]['row'] for b in notes['webs'] if b[:5] == x[:5] and b.endswith(q) and notes['webs'][b]['row'] > web['row']]
            r = [int(round(f * (sh.rows - 1))) for f in (web['row'], min(later) if later else 1.0)]
            c = int(round(web['across'] * (sh.cols - 1)))
            bind = lambda i: {'at': [round(float(z), 5) for z in sh.P[i]], 'weights': {deform[b]: round(float(U[i, b]), 5) for b in np.flatnonzero(U[i] > 0.005)}}
            web['ends'] = [bind(g[c, j]) for j in r]
            web['edges'] = [bind(g[0, r[0]]), bind(g[-1, r[0]])]
        W[sh.v] = cut(U * (1 - total)[:, None] + X, influences)
        done[sh.v] = True
    if not done.all():
        raise Unfit(f'{int((~done).sum())} vertices without a bone, parts ' + str([m for m, v in low.verts.items() if not done[v].all()]))
    return cut(W, influences), deform, {'diffusion_rounds': rounds, 'mean_edge_m': round(mean, 5), 'hard_vertices': int(hard.sum())}


def iron(low, skeleton, W, influences, rounds=7):
    """Evens the body's weights only where a pose of the ROM turns a triangle over or more than doubles an edge: narrow
    folds of the sculpt between two bones. Teeth, claws and the wing skin are left alone. Returns the counts per round."""
    import rom_skin_metrics
    from winged_biped_pose import Rig, rom, skin
    rig, deform, V = Rig(skeleton), skeleton['deform_bones'], low.V
    loose = np.array([not n.startswith(('wing_', 'tooth', 'talon', 'wclaw', 'barb')) for n in low.names])
    T = low.T[loose[low.part]]
    kept = np.zeros(len(V), bool)
    kept[low.T[~loose[low.part]]] = True
    e = np.unique(np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1), axis=0)
    n = len(V)
    A = coo_matrix((np.ones(2 * len(e)), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (n, n)).tocsr()
    mean = diags(1 / np.maximum(np.asarray(A.sum(1)).ravel(), 1)) @ A
    rest = np.linalg.norm(V[e[:, 0]] - V[e[:, 1]], axis=1)
    ids = [rig.at[b] for b in deform]
    poses = [(G[0, ids], H[0, ids]) for name, (G, H) in rom(rig).items() if name != 'rest']
    history = []
    for _ in range(rounds):
        bad, flips, long_ = np.zeros(n, bool), 0, 0
        rows, cols = np.nonzero(W)
        for G, H in poses:
            posed = skin(V, G, H, rig.heads[ids], rows, cols, W[rows, cols])
            f = rom_skin_metrics.normal_metrics(V, posed, T, W, G)['failed']
            far = np.linalg.norm(posed[e[:, 0]] - posed[e[:, 1]], axis=1) > 2.0 * rest
            bad[T[f]] = True
            bad[e[far]] = True
            flips, long_ = flips + int(f.sum()), long_ + int(far.sum())
        history.append([flips, long_])
        if not bad.any():
            break
        for _ in range(3):
            bad |= np.asarray(A @ bad.astype(float)) > 0
        bad &= ~kept
        for _ in range(12):
            W[bad] = 0.4 * W[bad] + 0.6 * (mean @ W)[bad]
        for i in np.flatnonzero(bad):
            w = W[i]
            w[np.argsort(-w)[influences:]] = 0
            w[w < 0.004] = 0
            W[i] = w / w.sum()
    return history


def solve(V, T, part, names, influences=8, plan=None):
    low = Low(V, T, part, names)
    bones, notes = measure(low, plan)
    W, deform, weights = weigh(low, bones, notes, influences)
    clean = lambda v: [round(float(c), 5) for c in v]
    skeleton = {'height_m': round(float(np.ptp(low.V[:, 2])), 4), 'measurement': {**notes, **weights},
                'plan_joints': sorted(((plan or {}).get('joints') or {})), 'bone_count': len(bones), 'deform_bones': deform,
                'bones': [{'name': b, 'head': clean(v[0]), 'tail': clean(v[1]), 'parent': v[2], 'deform': v[3]} for b, v in bones.items()]}
    skeleton['measurement']['ironing'] = iron(low, skeleton, W, influences)
    rows, cols = np.nonzero(W)
    return skeleton, (rows, cols, W[rows, cols])


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('mesh')
    p.add_argument('out')
    p.add_argument('--influences', type=int, default=8)
    p.add_argument('--plan')
    a = p.parse_args(argv)
    d = np.load(a.mesh)
    try:
        skeleton, (rows, cols, vals) = solve(d['V'], d['T'], d['part'], d['names'], a.influences,
                                             json.loads(Path(a.plan).read_text(encoding='utf8')) if a.plan else None)
    except Unfit as exc:
        print(f'UNFIT: {exc}')
        return 1
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / 'skeleton.json').write_text(json.dumps(skeleton, indent=1), encoding='utf8')
    np.savez_compressed(out / 'weights.npz', rows=rows, cols=cols, vals=vals)
    m = skeleton['measurement']
    print('SKELETON', skeleton['bone_count'], 'bones', len(skeleton['deform_bones']), 'deform',
          json.dumps({k: m[k] for k in m if k not in ('webs',)}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
