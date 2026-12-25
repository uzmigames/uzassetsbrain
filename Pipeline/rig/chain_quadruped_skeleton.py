"""Skeleton and weights of a quadruped that carries straight bone-chain appendages on its back (tentacles, back spines).
System python: numpy + scipy. No Blender; the Blender side is chain_quadruped_rig_blender.py.

  python Pipeline/rig/chain_quadruped_skeleton.py IN.npz OUT_DIR [--chains 6] [--chain-bones 8] [--plan PLAN.json]

IN.npz: V (n, 3) vertices and T (m, 3) triangles of the low, in the importer's frame: metres, ground z = 0, head toward
-Y, the creature's left toward +X. Everything is measured on the mesh; no joint is typed by hand:
  chains  the appendages are the --chains tops that stand highest above the pass joining them to a higher one; each is
          followed down from its own tip while it stays separate and its surface does not balloon into the body. A chain's joints are the section centroids at
          --chain-bones + 1 equal stations along its principal axis (the chains are built straight in the rest pose).
  legs    the four pieces that touch the ground, grown up from the feet until two of them meet or the section balloons
          into the trunk. The column of section centroids is fitted with three straight bones (two free joints); when
          the first is a stub above the elbow or knee, that bend becomes the first joint and the foot takes a bone; the
          paw on the ground gives the toe bone; the joints above the column (scapula, shoulder, hip) sit at fixed
          ratios of the distance from the column top to the back line (RATIOS).
  trunk   pelvis, spine_01, spine_02, chest, neck, head along the back line (the mid-sagittal slice, RATIOS['spine']
          below its top); jaw from the mouth opening at the front of the head.
PLAN.json (optional, the creature's own): {"ratios": {...}, "joints": {bone: {"head": [x, y, z], "tail": [x, y, z]}},
"rigid_layers": [3, 4]} overrides ratios and single joints after the measurement and before the weights. rigid_layers:
the values of the low's face layer id_layer that are bone or hold bone (ribs, sternum, the wall of the chest cavity);
the Blender side passes their vertices as `rigid` in IN.npz.
Bones: root; pelvis > spine_01 > spine_02 > chest > neck > head > jaw; chest > scapula > upperarm > forearm > wrist >
hand > toe_front (_l, _r); pelvis > thigh > shin > hock > foot > toe_back (_l, _r); chain_<row>_<side>_<nn> (row 01
is the front pair; side l, r or c) on the nearest trunk bone; helpers without weights: root, position_marker,
mouth_socket, chain_<row>_<side>_tip.
Weights: every vertex takes one bone (a chain vertex its own chain bone by station, a leg vertex the nearest bone of
its own leg, the rest the nearest trunk bone, the upper limb bones only inside their reach and side, the jaw below the
mouth line), then the labels are diffused over the surface, in metres, to a blend width of RATIOS['blend'] of the height, cut
to the --influences largest per vertex and normalised. A rigid piece that is mostly trunk (claws and hooks are not) does
not follow a limb: a rib cage follows the pelvis, the spine and the chest, teeth follow the neck, the head and the jaw. It
is labelled so and held so through the diffusion and the smoothing, and the skin around it makes the whole transition. Where a triangle would turn inside out in the ROM poses (poses,
taken 1.2 times further and mirrored) the weights around it are smoothed again (relax_folds).
Writes OUT_DIR/skeleton.json (bones in parent-first order, measurements) and OUT_DIR/weights.npz (rows, cols, vals:
vertex, deform bone index, weight; label: the bone of each vertex before the diffusion; ribs: the vertices of the rib
cage)."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix, diags
from scipy.sparse.linalg import splu
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

try:
    from . import rom_skin_metrics
    from .chain_quadruped_rig_stage import poses
except ImportError:
    import rom_skin_metrics
    from chain_quadruped_rig_stage import poses

RATIOS = {
    'tall': 0.12,        # an appendage rises at least this share of the height above the pass that separates it
    'balloon': 3.0,      # a piece stops growing when a step adds this many times its median step
    'paw': 0.04,         # the paw is the leg below this share of the height
    'spine': 0.30,       # the back line sits this share of the trunk section below its top
    'pelvis': (0.12, -0.08),      # pelvis head and tail along y from the hip line, as shares of the hip-shoulder length
    'shoulder': (0.9, -0.25, 0.45),   # x factor, y and z shares of the column-top-to-back distance, front leg
    'scapula': (0.6, 0.10, 0.85),
    'hip': (0.7, 0.25, 0.60),
    'head': 0.5,         # the head joint, as a share of the way from the snout tip to the shoulder line
    'reach': 1.6,        # upper limb bones take trunk vertices within this many column radii
    'blend': 0.030,      # weight blend width as a share of the height
}
FRONT = ('scapula', 'upperarm', 'forearm', 'wrist', 'hand', 'toe_front')
HIND = ('thigh', 'shin', 'hock', 'foot', 'toe_back')
TRUNK = ('pelvis', 'spine_01', 'spine_02', 'chest', 'neck', 'head')
GROW = 1 / 80      # growth step as a share of the height (coarser than the mesh edges, so a step is never empty)


class Unfit(Exception):
    """The mesh does not have the construction this tool measures."""


def graph(n, T):
    e = np.vstack([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
    g = coo_matrix((np.ones(len(e), np.float32), (e[:, 0], e[:, 1])), shape=(n, n)).tocsr()
    g = g + g.T
    g.data[:] = 1.0
    return g


def pieces(G, idx):
    """Connected pieces of the sub-mesh on the sorted vertex indices idx: (count, label per idx entry)."""
    return connected_components(G[idx][:, idx], directed=False)


def grow(V, G, seeds, allowed, cuts, above, balloon):
    """Grow each seed piece cut by cut (the sub-mesh above or below each cut) while it holds no other seed and a step
    does not add more than `balloon` times its median step. Returns the member vertices of every seed."""
    members = [s.copy() for s in seeds]
    steps = [[] for _ in seeds]
    active = [True] * len(seeds)
    first = np.array([s[0] for s in seeds])
    for cut in cuts:
        if not any(active):
            break
        idx = np.flatnonzero(allowed & ((V[:, 2] > cut) if above else (V[:, 2] < cut)))
        _, lab = pieces(G, idx)
        where = lab[np.searchsorted(idx, first)]
        for i in range(len(seeds)):
            if not active[i]:
                continue
            comp = idx[lab == where[i]]
            added = len(comp) - len(members[i])
            others = np.delete(where, i)
            if (others == where[i]).any() or (len(steps[i]) >= 3 and added > balloon * np.median(steps[i])):
                active[i] = False
                continue
            steps[i].append(max(added, 1))
            members[i] = comp
    return members


def peaks(V, G):
    """Local tops of the mesh with their persistence: how far a top stands above the pass that joins it to a higher one
    (superlevel sets of z, elder rule). Returns [(persistence, vertex)], the largest first."""
    order = np.argsort(-V[:, 2], kind='stable')
    rank = np.empty(len(V), int)
    rank[order] = np.arange(len(V))
    root = np.full(len(V), -1)

    def find(i):
        while root[i] != i:
            root[i] = root[root[i]]
            i = root[i]
        return i
    out = []
    for v in order:
        root[v] = v
        for u in G.indices[G.indptr[v]:G.indptr[v + 1]]:
            if rank[u] < rank[v]:
                a, b = find(v), find(u)
                if a != b:
                    low, high = (a, b) if rank[a] > rank[b] else (b, a)      # the root of a piece is its highest vertex
                    if low != v:
                        out.append((float(V[low, 2] - V[v, 2]), int(low)))
                    root[low] = high
    out += [(float(V[i, 2] - V[:, 2].min()), int(i)) for i in np.flatnonzero(root == np.arange(len(V)))]
    return sorted(out, reverse=True)


def find_chains(V, T, G, H, count, ratios):
    """The `count` tops that stand highest above their surroundings, each followed down from its own tip until it meets
    another one or its surface balloons into the body. One common cut is not enough: a low chain that leans back can end
    under the creature's hump. Returns (lowest base height, member vertices of every chain)."""
    tops = [(h, v) for h, v in peaks(V, G) if h > ratios['tall'] * H]
    if len(tops) != count:
        raise Unfit(f'{len(tops)} tall separate pieces stand on the body, the contract has {count}: '
                    f'heights {[round(h, 3) for h, _ in tops]} m')
    tips = np.array([v for _, v in tops])
    a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    area = np.bincount(T.ravel(), np.repeat(np.linalg.norm(np.cross(b - a, c - a), axis=1) / 6, 3), len(V))
    step = GROW * H / 2
    bases, members = [], []
    for i, tip in enumerate(tips):
        others = np.delete(tips, i)
        piece, size, added = None, 0.0, []
        for cut in np.arange(V[tip, 2] - step, 0.25 * H, -step):
            idx = np.flatnonzero(V[:, 2] > cut)
            _, lab = pieces(G, idx)
            comp = idx[lab == lab[np.searchsorted(idx, tip)]]
            grown = float(area[comp].sum()) - size
            climbed = V[tip, 2] - cut > 0.6 * ratios['tall'] * H
            if np.isin(others, comp).any() or (climbed and grown > ratios['balloon'] * np.median(added[-8:])):
                break
            piece, size, base = comp, size + grown, float(cut)
            added.append(grown)
        if piece is None or V[tip, 2] - base < 0.6 * ratios['tall'] * H:
            raise Unfit(f'the piece with its tip at {np.round(V[tip], 3).tolist()} joins the body at once')
        bases.append(base)
        members.append(piece)
    return min(bases), members


def chain_joints(P, bones):
    """Joints of a straight chain: section centroids at bones + 1 equal stations along the principal axis, base first.
    Returns (joints (bones + 1, 3), station parameter of every point in 0..bones)."""
    mean = P.mean(0)
    axis = np.linalg.svd(P - mean, full_matrices=False)[2][0]
    if axis[2] < 0:
        axis = -axis
    t = (P - mean) @ axis
    t0, t1 = t.min(), t.max()
    s = (t - t0) / max(t1 - t0, 1e-9) * bones
    joints = []
    for k in range(bones + 1):
        near = np.abs(s - k) < 0.25
        if k == bones:
            near = s > bones - 0.08
        joints.append(P[near].mean(0) if near.sum() >= 3 else mean + axis * (t0 + (t1 - t0) * k / bones))
    return np.array(joints), s


def polyline_fit(P, segments=3):
    """Indices of the interior joints of the best polyline with `segments` straight bones through the ordered points P
    (least squared distance of the points to their bone)."""
    n = len(P)
    if n < segments + 1:
        return [int(round(i * (n - 1) / segments)) for i in range(1, segments)]

    def cost(a, b):
        d = P[b] - P[a]
        q = P[a:b + 1] - P[a]
        t = np.clip(q @ d / max(d @ d, 1e-12), 0, 1)
        return float(((q - np.outer(t, d)) ** 2).sum())
    best, pick = np.inf, None
    for i in range(1, n - 2):
        ci = cost(0, i)
        if ci >= best:
            continue
        for j in range(i + 1, n - 1):
            c = ci + cost(i, j) + cost(j, n - 1)
            if c < best:
                best, pick = c, [i, j]
    return pick


def seg_dist(P, a, b):
    d = b - a
    t = np.clip(((P - a) @ d) / max(d @ d, 1e-12), 0, 1)
    return np.linalg.norm(P - (a + np.outer(t, d)), axis=1)


def pose_matrices(bones, turns):
    """(names, 4 by 4 matrices) of every bone under world-axis turns about the bone heads, or moves ('MOVE', metres), parents
    carrying children."""
    from scipy.spatial.transform import Rotation
    axes = {'X': (-1.0, 0.0, 0.0), 'Y': (0.0, 1.0, 0.0), 'Z': (0.0, 0.0, 1.0)}
    out = {}
    for name, (head, _, parent, _deform) in bones.items():
        M = np.eye(4) if parent is None else out[parent].copy()
        if name in turns and turns[name][0] == 'MOVE':
            M[:3, 3] += turns[name][1]
        elif name in turns:
            axis, degrees = turns[name]
            R = Rotation.from_rotvec(np.radians(degrees) * np.array(axes[axis])).as_matrix()
            at = M[:3, :3] @ head + M[:3, 3]
            M[:3, :3] = R @ M[:3, :3]
            M[:3, 3] = R @ (M[:3, 3] - at) + at
        out[name] = M
    return out


def rigid_pieces(T, rigid, body):
    """The rigid pieces (joined through rigid vertices) that lie mostly on the trunk, as lists of vertices; body: (n,) bool."""
    idx = np.flatnonzero(rigid)
    if not len(idx):
        return []
    count, lab = pieces(graph(len(body), T), idx)
    order = np.argsort(lab, kind='stable')
    return [p for p in np.split(idx[order], np.searchsorted(lab[order], np.arange(1, count))) if body[p].mean() > 0.5]


def along_spine(y, middles):
    """Weights (points, bones) of a rib cage: shared by the two bones whose middles lie on both sides along the spine, so
    all points of one ring of ribs move as one and the cage bends evenly. middles: y of the bones, rear to front (+Y to -Y)."""
    at = np.interp(-y, -np.asarray(middles), np.arange(len(middles)))
    return np.maximum(0, 1 - np.abs(at[:, None] - np.arange(len(middles))))


def hold_rigid(W, banned, label, ribs, given):
    """Weights (n, bones) with the ribs on the given ones and without the banned ones, (n, bones) bool; a vertex left with
    nothing takes its own label."""
    own = np.flatnonzero(banned.any(1))
    rows = np.where(banned[own], 0.0, W[own])
    left = rows.sum(1)
    empty = left < 1e-6
    rows[empty] = 0.0
    rows[empty, label[own][empty]] = 1.0
    W[own] = rows / np.where(empty, 1.0, left)[:, None]
    W[ribs] = given
    return W


def blend_labels(V, T, W, width, steps=4, hold=None):
    """Diffuse the weights over the surface by heat flow (cotangent weights, implicit steps). The width is a distance
    in metres, so the transition is as wide on small triangles as on large ones; counting edges made it too sharp there.
    hold: applied to the weights after every step (what may not take a weight keeps the flow out)."""
    n = len(V)
    area2 = np.linalg.norm(np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]), axis=1)
    rows, cols, vals = [], [], []
    for a, b, c in ((0, 1, 2), (1, 2, 0), (2, 0, 1)):
        u, v = V[T[:, a]] - V[T[:, c]], V[T[:, b]] - V[T[:, c]]
        cot = np.clip((u * v).sum(1) / np.maximum(area2, 1e-14), 0.0, 20.0) / 2      # never negative: weights stay 0-1
        rows += [T[:, a], T[:, b]]
        cols += [T[:, b], T[:, a]]
        vals += [cot, cot]
    K = coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(n, n)).tocsr()
    mass = np.bincount(T.ravel(), np.repeat(area2 / 6, 3), minlength=n) + 1e-12
    flow = splu((diags(mass) + width ** 2 / 8 / steps * (diags(np.asarray(K.sum(1)).ravel()) - K)).tocsc())
    W = W.astype(np.float64)
    for _ in range(steps):
        W = flow.solve(mass[:, None] * W)
        W = W if hold is None else hold(W)
    W = np.maximum(W, 0.0)
    return W / W.sum(1, keepdims=True)


def relax_folds(V, T, A, W, bones, deform, pose_set, finish, rounds=30, soft=20, margin=1.2, stiff=None, hold=None):
    """Smooth the weights only around triangles that turn inside out in the ROM poses, taken margin times further and
    also mirrored, so the weights are not fitted to one side of the gate. The first soft rounds widen the smoothed zone and
    its strength while folds remain; what is left after all rounds is smoothed by distance. All of it runs twice, gently
    first: strong smoothing takes the skin of a short bone (the upper arm) from it, so only the folds that stay get it.
    finish: the influence cut applied before judging. stiff, hold: the vertices that keep to the trunk (hold_rigid); a fold at their edge moves with them.
    Returns (weights, folded triangles before, after)."""
    mirror = lambda name: name[:-2] + {'_l': '_r', '_r': '_l'}[name[-2:]] if name[-2:] in ('_l', '_r') else name
    probes = []
    for turns in pose_set.values():
        if not turns:
            continue
        wide = {b: (axis, np.multiply(amount, margin)) for b, (axis, amount) in turns.items()}
        other = {mirror(b): (axis, amount * [-1, 1, 1] if axis == 'MOVE' else amount if axis == 'X' else -amount) for b, (axis, amount) in wide.items()}
        for probe in [wide] + ([other] if not any(b.startswith('chain_') for b in turns) else []):
            M = pose_matrices(bones, probe)
            probes.append(np.array([M[b] for b in deform]))

    def folded(weights, before=None):
        """Triangles that fold; before: (weights, their folds), so that only what has changed since is posed again."""
        faces, bad = np.arange(len(T)), np.zeros(len(T), bool)
        if before is not None:
            changed = np.abs(weights - before[0]).max(1) > 1e-12
            faces, bad = np.flatnonzero(changed[T].any(1)), before[1].copy()
            bad[faces] = False
        if not len(faces):
            return bad
        verts, t = np.unique(T[faces], return_inverse=True)
        t, w = t.reshape(-1, 3), weights[verts]
        for M in probes:
            skin = np.einsum('nb,bij->nij', w, M[:, :3, :4])
            posed = np.einsum('nij,nj->ni', skin[:, :, :3], V[verts]) + skin[:, :, 3]
            bad[faces] |= rom_skin_metrics.normal_metrics(V[verts], posed, t, w, M)['failed']
        return bad
    best = finish(W.astype(np.float64))
    bad = folded(best)
    start = best, bad
    first = count = int(bad.sum())
    work, heat = best.copy(), np.zeros(len(V))
    space, reach = cKDTree(V), 0.012 * float(np.ptp(V[:, 2]))
    area = np.bincount(T.ravel(), np.repeat(np.linalg.norm(np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]), axis=1), 3), len(V))
    for turn in range(2 * (rounds + 15)):
        if not bad.any():
            break
        strong, turn = divmod(turn, rounds + 15)
        if strong and turn == 0:
            work, bad, heat = best.copy(), folded(best, start), np.zeros(len(V))
        if rounds <= turn < rounds + 8:                         # tiny triangles: rings of them reach nowhere, so by distance
            if turn == rounds:
                work = best.copy()
                bad = folded(work, start)
            far, _ = cKDTree(V[T[bad]].mean(1)).query(V, distance_upper_bound=3 * reach)
            ids = np.flatnonzero(np.isfinite(far))
            near = cKDTree(V[ids]).sparse_distance_matrix(space, 2.5 * reach, output_type='coo_matrix')
            K = coo_matrix((np.exp(-0.5 * (near.data / reach) ** 2) * area[near.col], (near.row, near.col)), shape=near.shape).tocsr()
            mean = (K @ work) / np.asarray(K.sum(1))
            work[ids] += np.exp(-0.5 * (far[ids] / (1.5 * reach)) ** 2)[:, None] * (mean - work[ids])
        elif turn < soft:                                         # wide folds: a softer transition around them
            hot = np.zeros(len(V))
            hot[T[bad].ravel()] = 1.0
            heat = np.maximum(heat * 0.9, hot)
            mask = heat > 0.5
            for _ring in range(3 + turn // 3 if strong else 2 + turn // 6):
                mask |= (A @ mask.astype(float)) > 0
            ids = np.flatnonzero(mask)
            for _pass in range(8 + 2 * turn if strong else 4 + turn // 2):
                work[ids] = 0.4 * work[ids] + 0.6 * (A[ids] @ work)
                work = work if hold is None else hold(work)
        else:                                                   # slivers: the corners of a fold move as one piece
            if turn == soft:
                work = best.copy()
                bad = folded(work, start)
            t = T[bad]
            e = np.vstack([t[:, [0, 1]], t[:, [1, 2]]])
            _, piece = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(len(V), len(V))), directed=False)
            ids = np.unique(t)
            _, piece = np.unique(piece[ids], return_inverse=True)
            share = np.ones(len(ids))
            if stiff is not None:
                fixed = np.bincount(piece, stiff[ids].astype(float)) > 0
                share = np.where(fixed[piece], stiff[ids], 1.0)
            mean = np.zeros((piece.max() + 1, work.shape[1]))
            np.add.at(mean, piece, work[ids] * share[:, None])
            work[ids] = (mean / np.bincount(piece, share)[:, None])[piece]
        cut = finish(work)
        bad = folded(cut, start)
        if bad.sum() < count:
            best, count = cut, int(bad.sum())
    return best, first, count


def solve(V, T, chains=6, chain_bones=8, influences=8, plan=None, rigid=None):
    V = np.asarray(V, float)
    T = np.asarray(T, np.int64)
    plan = plan or {}
    ratios = {**RATIOS, **plan.get('ratios', {})}
    n = len(V)
    H = float(V[:, 2].max())
    if not H > 0 or abs(float(V[:, 2].min())) > 0.02 * H:
        raise Unfit('the mesh must stand on z = 0 (ground) with z up')
    G = graph(n, T)
    step = H / 200.0
    bones = {}                                   # name -> [head, tail, parent, deform]
    label = np.full(n, -1)

    def add(name, head, tail, parent, deform=True):
        bones[name] = [np.asarray(head, float), np.asarray(tail, float), parent, deform]

    # appendage chains
    cut, chain_members = find_chains(V, T, G, H, chains, ratios)
    chain_of = np.full(n, -1)
    measured = []
    for i, m in enumerate(chain_members):
        chain_of[m] = i
        joints, s = chain_joints(V[m], chain_bones)
        measured.append((joints, s, m))
    # rows from the front (-Y) in pairs, sides by x
    order = sorted(range(chains), key=lambda i: measured[i][0][0][1])
    lateral = max(abs(measured[i][0][0][0]) for i in range(chains))
    chain_names = {}
    row = 0
    k = 0
    while k < len(order):
        row += 1
        group = [order[k]]
        if k + 1 < len(order) and np.sign(measured[order[k]][0][0][0]) != np.sign(measured[order[k + 1]][0][0][0]):
            group.append(order[k + 1])
        for i in group:
            x = measured[i][0][0][0]
            side = 'c' if abs(x) < 0.05 * lateral or len(group) == 1 and abs(x) < 0.2 * lateral else ('l' if x > 0 else 'r')
            chain_names[i] = f'chain_{row:02d}_{side}'
        k += len(group)

    # legs
    free = chain_of < 0
    paw = ratios['paw'] * H
    idx = np.flatnonzero(free & (V[:, 2] < paw))
    count, lab = pieces(G, idx)
    feet = [idx[lab == c] for c in range(count) if (lab == c).sum() >= 8 and V[idx[lab == c], 2].min() < 0.5 * paw]
    if len(feet) != 4:
        raise Unfit(f'{len(feet)} pieces touch the ground below {paw:.3f} m; a quadruped has 4 feet')
    legs = grow(V, G, feet, free, np.arange(paw + GROW * H, 0.8 * H, GROW * H), False, ratios['balloon'])
    leg_of = np.full(n, -1)
    centres = np.array([V[f].mean(0) for f in feet])
    mid_y = np.median(centres[:, 1])
    leg_info = {}
    for i, m in enumerate(legs):
        leg_of[m] = i
        key = ('front' if centres[i, 1] < mid_y else 'back', 'l' if centres[i, 0] > 0 else 'r')
        if key in leg_info:
            raise Unfit(f'two feet fall on the {key[0]} {key[1]} corner')
        P = V[m]
        top_z = P[:, 2].max()
        zs = np.arange(top_z - step, paw, -2 * step)
        column = np.array([P[np.abs(P[:, 2] - z) <= step].mean(0) for z in zs if (np.abs(P[:, 2] - z) <= step).sum() >= 3])
        ground = P[P[:, 2] < paw]
        ball = np.array([ground[:, 0].mean(), ground[:, 1].mean(), paw / 2])
        tip = np.array([ball[0], ground[:, 1].min(), paw / 2])
        pts = np.vstack([column, ball[None]])
        i1, i2 = polyline_fit(pts)
        joints = [column[0], pts[i1], pts[i2], ball, tip]
        if np.linalg.norm(joints[1] - joints[0]) < 0.45 * np.linalg.norm(joints[2] - joints[1]):
            # the column starts just above the elbow or knee: that bend is the first joint, not the cut of the column,
            # and the last long bone is divided: a forepaw carries its heel, so it starts just under the carpus; a hind
            # foot stands on its toes, so the long bone under the hock keeps most of the length
            share = 0.3 if key[0] == 'front' else 0.7
            joints = [pts[i1], pts[i2], pts[i2] + share * (ball - pts[i2]), ball, tip]
        radius = float(np.linalg.norm(P[P[:, 2] > top_z - 6 * step][:, :2] - column[0][:2], axis=1).mean())
        leg_info[key] = {'members': m, 'joints': joints, 'radius': radius}
    if len(leg_info) != 4:
        raise Unfit('the four feet do not fall on four corners')

    # trunk
    body = (chain_of < 0) & (leg_of < 0)
    B = V[body]
    half = 0.5 * max(abs(c[0]) for c in centres)

    def section(y, band=None):
        band = band or 2 * step
        s_ = B[(np.abs(B[:, 1] - y) < band) & (np.abs(B[:, 0]) < half)]
        if len(s_) < 6:
            s_ = B[np.argsort(np.abs(B[:, 1] - y))[:40]]
        return float(np.percentile(s_[:, 2], 3)), float(np.percentile(s_[:, 2], 97))

    def back(y):
        lo, hi = section(y)
        return np.array([0.0, y, hi - ratios['spine'] * (hi - lo)])
    y_sh = float(np.mean([leg_info[('front', s)]['joints'][0][1] for s in 'lr']))
    y_hip = float(np.mean([leg_info[('back', s)]['joints'][0][1] for s in 'lr']))
    L = y_hip - y_sh
    if L <= 0:
        raise Unfit('the front feet must be toward -Y of the hind feet')
    y_rear = float(B[:, 1].max())
    p_head = min(y_hip + ratios['pelvis'][0] * L, y_rear - step)
    p_tail = y_hip + ratios['pelvis'][1] * L
    ys = [p_head, p_tail, p_tail + (y_sh - p_tail) / 3, p_tail + 2 * (y_sh - p_tail) / 3, y_sh]
    pts = [back(y) for y in ys]
    add('root', (0, 0, 0), (0, -0.12 * H, 0), None, False)
    add('position_marker', (0, 0, 0), (0, 0, 0.04 * H), 'root', False)
    add('pelvis', pts[0], pts[1], 'root')
    add('spine_01', pts[1], pts[2], 'pelvis')
    add('spine_02', pts[2], pts[3], 'spine_01')
    add('chest', pts[3], pts[4], 'spine_02')
    front = B[B[:, 1] < y_sh]
    if len(front) < 20:
        raise Unfit('no head in front of the shoulders')
    snout_pts = front[front[:, 1] <= np.percentile(front[:, 1], 0.5)]
    snout = np.array([0.0, float(snout_pts[:, 1].mean()), float(snout_pts[:, 2].mean())])
    y_head = snout[1] + ratios['head'] * (y_sh - snout[1])
    lo, hi = section(y_head)
    neck_end = np.array([0.0, y_head, hi - 0.4 * (hi - lo)])
    add('neck', pts[4], neck_end, 'chest')
    add('head', neck_end, snout, 'neck')
    # mouth: the widest empty gap in z among the front third of the head, else a fixed share
    head_len = y_head - snout[1]
    muzzle = front[front[:, 1] < snout[1] + 0.35 * head_len]
    z_sorted = np.sort(muzzle[:, 2])
    inner = z_sorted[int(0.1 * len(z_sorted)): max(int(0.9 * len(z_sorted)), int(0.1 * len(z_sorted)) + 2)]
    gaps = np.diff(inner)
    g = int(np.argmax(gaps))
    m_lo, m_hi = float(muzzle[:, 2].min()), float(muzzle[:, 2].max())
    mouth_z = float((inner[g] + inner[g + 1]) / 2) if gaps[g] > 0.08 * (m_hi - m_lo) else m_lo + 0.4 * (m_hi - m_lo)
    hinge = np.array([0.0, y_head - 0.1 * head_len, lo + 0.4 * (hi - lo)])
    below = muzzle[muzzle[:, 2] < mouth_z]
    jaw_tip = np.array([0.0, snout[1] + 0.05 * head_len, float(below[:, 2].mean()) if len(below) else mouth_z])
    add('jaw', hinge, jaw_tip, 'head')
    add('mouth_socket', (0, snout[1], mouth_z), (0, snout[1] - 0.03 * H, mouth_z), 'head', False)

    # limbs
    for (end, side), info in leg_info.items():
        j = info['joints']
        d = section(j[0][1])[1] - j[0][2]
        if end == 'front':
            fx, fy, fz = ratios['shoulder']
            shoulder = np.array([j[0][0] * fx, j[0][1] + fy * d, j[0][2] + fz * d])
            fx, fy, fz = ratios['scapula']
            blade = np.array([j[0][0] * fx, j[0][1] + fy * d, j[0][2] + fz * d])
            chain = [blade, shoulder, *j]
            names, parent = FRONT, 'chest'
        else:
            fx, fy, fz = ratios['hip']
            hip = np.array([j[0][0] * fx, j[0][1] + fy * d, j[0][2] + fz * d])
            chain = [hip, *j]
            names, parent = HIND, 'pelvis'
        for k, name in enumerate(names):
            add(f'{name}_{side}', chain[k], chain[k + 1], parent if k == 0 else f'{names[k - 1]}_{side}')
    trunk_names = ['pelvis', 'spine_01', 'spine_02', 'chest']
    for i in range(chains):
        joints = measured[i][0]
        base = min(trunk_names, key=lambda b: seg_dist(joints[0][None], bones[b][0], bones[b][1])[0])
        for k in range(chain_bones):
            add(f'{chain_names[i]}_{k + 1:02d}', joints[k], joints[k + 1], base if k == 0 else f'{chain_names[i]}_{k:02d}')
        direction = joints[-1] - joints[-2]
        add(f'{chain_names[i]}_tip', joints[-1], joints[-1] + direction / max(np.linalg.norm(direction), 1e-9) * 0.02 * H,
            f'{chain_names[i]}_{chain_bones:02d}', False)
    for name, joint in plan.get('joints', {}).items():
        if name not in bones:
            raise Unfit(f'plan joint for an unknown bone: {name}')
        for k, key in enumerate(('head', 'tail')):
            if key in joint:
                bones[name][k] = np.asarray(joint[key], float)

    # labels
    deform = [b for b in bones if bones[b][3]]
    index = {b: i for i, b in enumerate(deform)}
    for i in range(chains):
        s, m = measured[i][1], measured[i][2]
        seg = np.clip(np.floor(s).astype(int), 0, chain_bones - 1)
        label[m] = [index[f'{chain_names[i]}_{k + 1:02d}'] for k in seg]
    for (end, side), info in leg_info.items():
        m = info['members']
        own = [f'{name}_{side}' for name in (FRONT[1:] if end == 'front' else HIND)]
        D = np.stack([seg_dist(V[m], bones[b][0], bones[b][1]) for b in own], 1)
        label[m] = np.array([index[b] for b in own])[np.argmin(D, 1)]
    rest = np.flatnonzero(body)
    cand, dist = [], []
    for b in TRUNK:
        cand.append(index[b])
        dist.append(seg_dist(V[rest], bones[b][0], bones[b][1]))
    for (end, side), info in leg_info.items():
        sign = 1 if side == 'l' else -1
        for name in (FRONT[:2] if end == 'front' else HIND[:1]):
            b = f'{name}_{side}'
            d = seg_dist(V[rest], bones[b][0], bones[b][1])
            x_min = 0.35 * abs(info['joints'][0][0])
            d[(d > ratios['reach'] * info['radius']) | (V[rest, 0] * sign < x_min)] = np.inf
            cand.append(index[b])
            dist.append(d)
    label[rest] = np.array(cand)[np.argmin(np.stack(dist, 1), 1)]
    y = V[:, 1]
    span = max(hinge[1] - snout[1], 1e-9)
    line = mouth_z + (hinge[2] - mouth_z) * np.clip((y - snout[1]) / span, 0, 1)
    label[body & (y < hinge[1]) & (V[:, 2] < line) & (label == index['head'])] = index['jaw']

    # bone does not bend: a rigid piece of the trunk follows the trunk alone, a rib cage without the neck
    nb = len(deform)
    banned, ribs, moved = np.zeros((n, nb), bool), np.zeros(n, bool), 0
    for own in rigid_pieces(T, np.zeros(n, bool) if rigid is None else np.asarray(rigid, bool), body):
        near = np.stack([seg_dist(V[own], bones[b][0], bones[b][1]) for b in TRUNK], 1)
        cage = np.median(near[:, :4].min(1) - near[:, 4:].min(1)) < 0
        ribs[own] = cage
        allowed = [index[b] for b in (TRUNK[:4] if cage else (*TRUNK[4:], 'jaw'))]
        banned[own] = ~np.isin(np.arange(nb), allowed)
        wrong = own[~np.isin(label[own], allowed)]
        moved += len(wrong)
        at = slice(0, 4) if cage else slice(4, 6)
        label[wrong] = np.array([index[b] for b in TRUNK[at]])[np.argmin(near[~np.isin(label[own], allowed)][:, at], 1)]
    stiff = banned.any(1)
    given = np.zeros((int(ribs.sum()), nb))
    given[:, [index[b] for b in TRUNK[:4]]] = along_spine(V[ribs, 1], [(bones[b][0][1] + bones[b][1][1]) / 2 for b in TRUNK[:4]])
    hold = (lambda W: hold_rigid(W, banned, label, ribs, given)) if stiff.any() else None

    # weights: the labels diffused over the surface, then the largest influences
    W = np.zeros((n, nb), np.float32)
    W[np.arange(n), label] = 1.0
    W = W if hold is None else hold(W)
    e = np.vstack([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
    edge = float(np.linalg.norm(V[e[:, 0]] - V[e[:, 1]], axis=1).mean())
    width = ratios['blend'] * H
    degree = np.asarray(G.sum(1)).ravel()
    A = diags(1.0 / np.maximum(degree, 1.0)) @ G
    W = blend_labels(V, T, W, width, 4 if hold is None else 12, hold)
    keep = min(influences, nb)

    def finish(W):
        W = W.copy()
        if keep < nb:
            drop = np.argpartition(W, nb - keep, axis=1)[:, :nb - keep]
            np.put_along_axis(W, drop, 0.0, axis=1)
        W[W < 0.01] = 0.0
        W = W if hold is None else hold(W)
        return W / W.sum(1, keepdims=True)
    W, folds_before, folds_after = relax_folds(V, T, A, W, bones, deform, poses(bones, chain_bones), finish,
                                              stiff=stiff if hold else None, hold=hold)
    rows, cols = np.nonzero(W)
    skeleton = {
        'height_m': round(H, 4), 'chain_cut_z': round(float(cut), 4), 'mean_edge_m': round(edge, 5),
        'blend_width_m': round(width, 4), 'folds': {'before': folds_before, 'after': folds_after}, 'mouth_z': round(mouth_z, 4),
        'chains': {chain_names[i]: {'vertices': int(len(measured[i][2])),
                                    'length_m': round(float(np.linalg.norm(np.diff(measured[i][0], axis=0), axis=1).sum()), 4)}
                   for i in range(chains)},
        'legs': {f'{end}_{side}': {'vertices': int(len(info['members'])), 'top_z': round(float(info['joints'][0][2]), 4),
                                   'radius_m': round(info['radius'], 4)} for (end, side), info in leg_info.items()},
        'rigid': {'given': rigid is not None, 'trunk_vertices': int(stiff.sum()), 'rib_vertices': int(ribs.sum()),
                  'relabelled': moved, 'on_a_wrong_bone': int((np.where(banned, W, 0).sum(1) > 0.01).sum())},
        'rib_vertices': np.flatnonzero(ribs).tolist(),
        'plan_joints': sorted(plan.get('joints', {})), 'ratios': {k: v for k, v in ratios.items()},
        'bone_count': len(bones), 'deform_bones': deform,
        'bones': [{'name': b, 'head': [round(float(c), 5) for c in v[0]], 'tail': [round(float(c), 5) for c in v[1]],
                   'parent': v[2], 'deform': v[3]} for b, v in bones.items()],
    }
    return skeleton, (rows, cols, W[rows, cols]), label


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('mesh')
    p.add_argument('out')
    p.add_argument('--chains', type=int, default=6)
    p.add_argument('--chain-bones', type=int, default=8)
    p.add_argument('--influences', type=int, default=8)
    p.add_argument('--plan')
    a = p.parse_args(argv)
    data = np.load(a.mesh)
    plan = json.loads(Path(a.plan).read_text(encoding='utf8')) if a.plan else None
    try:
        skeleton, (rows, cols, vals), label = solve(data['V'], data['T'], a.chains, a.chain_bones, a.influences, plan,
                                                  data['rigid'] if 'rigid' in data.files else None)
    except Unfit as exc:
        print(f'UNFIT: {exc}')
        return 1
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    ribs = np.array(skeleton.pop('rib_vertices'), int)
    (out / 'skeleton.json').write_text(json.dumps(skeleton, indent=1), encoding='utf8')
    np.savez_compressed(out / 'weights.npz', rows=rows, cols=cols, vals=vals, label=label, ribs=ribs)
    print('SKELETON', json.dumps({k: skeleton[k] for k in ('bone_count', 'chain_cut_z', 'blend_width_m', 'folds', 'rigid',
                                                                'chains', 'legs')}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
