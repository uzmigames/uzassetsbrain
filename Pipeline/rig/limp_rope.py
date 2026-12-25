"""Chains (tentacles, tails) as ropes that go limp on the body and on the ground (used by chain_quadruped_clips.py).

follow_through() moves every bone of a chain as a pendulum of its own: right for a chain held up by muscle, wrong for a
limp one - a bone never feels the weight of the ones after it, so the chain stops as an arch on its tip, like the leg of
a spider. Here a chain is a rope
of points with length and bend constraints that pull both ways, lying with friction on the skin of the posed body, on the
ground and on the other chains. Position based dynamics with small substeps, numpy and scipy."""
from __future__ import annotations

import numpy as np
from scipy.spatial import cKDTree


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def swing(a, b):
    """Rotations (..., 3, 3) of the smallest turn from unit vectors a to unit vectors b."""
    v = np.cross(a, b)
    w = (a * b).sum(-1)[..., None, None]
    K = np.zeros(v.shape[:-1] + (3, 3))
    K[..., 0, 1], K[..., 0, 2], K[..., 1, 2] = -v[..., 2], v[..., 1], -v[..., 0]
    K -= np.swapaxes(K, -1, -2)
    return np.eye(3) + K + K @ K / np.maximum(1 + w, 1e-6)


def shell(s, chains, cell=0.022):
    """The outer skin of the body without its chains, thinned to one vertex per cell: vertex ids and their outward
    directions in the rest pose, away from the axis of the bone that owns them (an open rib cage has faces that look
    inward; a rope must never be pushed that way)."""
    m = s.mesh
    skip = {s.index[b] for ch in chains for b in ch['bones']}
    ids = np.flatnonzero(~np.isin(m['owner'], list(skip)))
    own, V = m['owner'][ids], m['V'][ids]
    axis = unit(s.tail[own] - s.head[own])
    d = V - s.head[own]
    out = d - (d * axis).sum(-1, keepdims=True) * axis
    far = np.linalg.norm(out, axis=1)
    out = unit(out)
    size = cell * s.height / 2.475
    # the outermost vertex of each piece of skin: same bone, same slice along it, same direction around it
    side = np.round(out * 3).astype(int)
    slice_ = np.round((d * axis).sum(-1) / (2 * size)).astype(int)
    _, piece = np.unique(np.column_stack([own, slice_, side]), axis=0, return_inverse=True)
    most = np.zeros(piece.max() + 1)
    np.maximum.at(most, piece.ravel(), far)
    keep = far > 0.8 * most[piece.ravel()]
    ids, out, V = ids[keep], out[keep], V[keep]
    _, first = np.unique(np.floor(V / size).astype(int), axis=0, return_index=True)
    return ids[first], out[first]


def thickness(s, chain):
    """Radius of a chain at its points (bone starts and the tip), measured on its skin."""
    got = []
    for b in chain['bones']:
        i = s.index[b]
        own = np.flatnonzero(s.mesh['owner'] == i) if s.mesh is not None else []
        if len(own):
            axis = unit(s.tail[i] - s.head[i])
            d = s.mesh['V'][own] - s.head[i]
            got.append(float(np.median(np.linalg.norm(d - np.outer(d @ axis, axis), axis=1))))
        else:
            got.append(0.012 * s.height)
    return np.array(got + [got[-1] * 0.6])


def simulate(P, length, radius, stiff, weight, body=None, limit=42.0, root=24.0, friction=0.3, drag=1.2, damp=0.7, fps=30,
             substeps=24, wide=0.0):
    """P (samples, chains, points, 3): the authored chains in the world, the first point is where a chain hangs on the
    body. length (chains, bones), radius (chains, points). stiff (samples, chains, bones): the muscle, in Hz, that pulls
    a bone back to its authored bend against the bone before it. weight (samples, chains): share of gravity the
    muscles do not carry. body: (skin (samples, n, 3), outward directions (samples, n, 3)). limit, root: the bend in degrees of a joint
    and of the first bone against the body. wide: metres added to the radius. Returns the directions of the bones,
    (samples, chains, bones, 3)."""
    n, chains, points, _ = P.shape
    bones = points - 1
    h = 1.0 / fps / substeps
    want = unit(np.diff(P, axis=2))
    L = length[..., None]
    x = P[0].copy()
    old = x.copy()
    out = np.empty((n, chains, bones, 3))
    out[0] = want[0]
    # a joint bent by the limit brings the two bones' far ends this close, never closer
    near = np.sqrt(length[:, :-1] ** 2 + length[:, 1:] ** 2 + 2 * length[:, :-1] * length[:, 1:] * np.cos(np.radians(limit)))
    w = np.ones(points)
    w[0] = 0.0
    r = radius + wide
    rm = 0.5 * (r[:, 1:] + r[:, :-1])
    trees = [cKDTree(v) for v in body[0]] if body is not None else None
    who = np.repeat(np.arange(chains), bones)
    for f in range(1, n):
        first, last = want[f - 1], want[f]
        for k in range(1, substeps + 1):
            a = k / substeps
            aim = unit(first + (last - first) * a)
            before = x.copy()
            v = (x - old) / h
            slow = np.linalg.norm(v, axis=-1, keepdims=True) < 0.05
            v *= np.exp(-(drag + 6.0 * slow * weight[f][:, None, None]) * h)
            v[:, :, 2] -= 9.81 * weight[f][:, None] * h
            hz = stiff[f - 1] + (stiff[f] - stiff[f - 1]) * a
            omega = 2 * np.pi * hz
            anchor = P[f - 1, :, 0] + (P[f, :, 0] - P[f - 1, :, 0]) * a
            # the muscles: every bone toward its authored direction, carried by the turn of the bone before it
            e = unit(np.diff(x, axis=1))
            carried = np.tile(np.eye(3), (chains, 1, 1))
            rate = np.diff(v, axis=1)
            for i in range(bones):
                target = np.einsum('cij,cj->ci', carried, aim[:, i])
                pull = omega[:, i, None] ** 2 * (target - e[:, i]) * L[:, i] - 2 * damp * omega[:, i, None] * (rate[:, i] - (rate[:, i] * e[:, i]).sum(-1, keepdims=True) * e[:, i])
                v[:, i + 1:] += (pull * h)[:, None]                # what is after the joint goes with it
                carried = swing(target, e[:, i]) @ carried
            x = x + v * h
            x[:, 0] = anchor
            # the first bone stands out of the body within its own small cone
            e0 = unit(x[:, 1] - x[:, 0])
            c0 = (e0 * aim[:, 0]).sum(-1)
            over = c0 < np.cos(np.radians(root))
            if over.any():
                off = unit(e0 - aim[:, 0] * c0[:, None])
                e0 = np.where(over[:, None], aim[:, 0] * np.cos(np.radians(root)) + off * np.sin(np.radians(root)), e0)
                x[:, 1] = x[:, 0] + e0 * L[:, 0]
            for _ in range(2):
                for odd in (0, 1):                                 # joints that share no point are solved together
                    i = np.arange(odd, points - 2, 2)
                    d = x[:, i + 2] - x[:, i]
                    g = np.linalg.norm(d, axis=-1)
                    lack = np.maximum(near[:, i] - g, 0) / np.maximum(g, 1e-9) / (w[i] + w[i + 2])
                    x[:, i] -= (w[i] * lack)[..., None] * d
                    x[:, i + 2] += (w[i + 2] * lack)[..., None] * d
                for odd in (0, 1):
                    i = np.arange(odd, bones, 2)
                    d = x[:, i + 1] - x[:, i]
                    g = np.linalg.norm(d, axis=-1)
                    more = (g - length[:, i]) / np.maximum(g, 1e-9) / (w[i] + w[i + 1])
                    x[:, i] += (w[i] * more)[..., None] * d
                    x[:, i + 1] -= (w[i + 1] * more)[..., None] * d
            # contact: points and the middles of the bones, from the second bone on
            push = np.zeros_like(x)
            held = np.zeros((chains, points))
            carry = np.zeros_like(x)
            mid = 0.5 * (x[:, 1:] + x[:, :-1])
            spots = np.concatenate([x[:, 2:], mid[:, 1:]], 1)      # chains, (points - 2) + (bones - 1)
            rs = np.concatenate([r[:, 2:], rm[:, 1:]], 1)
            m2 = points - 2
            fix = np.zeros_like(spots)
            under = np.maximum(rs - spots[..., 2], 0)
            fix[..., 2] = under
            touch = under > 0
            flow = np.zeros_like(spots)
            if trees is not None:
                if k % 6 == 1:
                    _, idx = trees[f if a > 0.5 else f - 1].query(spots.reshape(-1, 3), k=3, distance_upper_bound=0.3)
                    miss = idx >= len(body[0][f])
                    idx = np.where(miss, 0, idx)
                skin = body[0][f - 1][idx] + (body[0][f][idx] - body[0][f - 1][idx]) * a
                look = body[1][f][idx]
                deep = rs.reshape(-1, 1) - ((spots.reshape(-1, 1, 3) - skin) * look).sum(-1)
                aside = np.linalg.norm(spots.reshape(-1, 1, 3) - skin, axis=-1)
                deep = np.where(miss | (aside > rs.reshape(-1, 1) + 0.12), 0, np.clip(deep, 0, 0.002))
                best = deep.argmax(1)
                row = np.arange(len(best))
                dig = deep[row, best].reshape(chains, -1)
                fix += dig[..., None] * look[row, best].reshape(chains, -1, 3)
                step = (body[0][f] - body[0][f - 1])[idx[row, best]].reshape(chains, -1, 3) / substeps
                flow = np.where((dig > 0)[..., None], step, 0.0)
                touch |= dig > 0
            if chains > 1:                                         # chain on chain, at the middles
                M = mid.reshape(-1, 3)
                R = rm.reshape(-1)
                D = M[:, None] - M[None]
                g = np.linalg.norm(D, axis=-1) + 1e3 * (who[:, None] == who[None])
                lap = np.clip(R[:, None] + R[None] - g, 0, 0.004)
                if lap.max() > 0:
                    both = 0.5 * (D / np.maximum(g, 1e-9)[..., None] * lap[..., None]).sum(1).reshape(chains, bones, 3)
                    fix[:, m2:] += both[:, 1:]
                    touch[:, m2:] |= np.abs(both[:, 1:]).sum(-1) > 0
            for part, (i, share) in zip((slice(0, m2), slice(m2, None), slice(m2, None)),
                                        ((np.arange(2, points), 1.0), (np.arange(1, bones), 1.0), (np.arange(2, points), 1.0))):
                push[:, i] += fix[:, part] * share
                held[:, i] = np.maximum(held[:, i], touch[:, part])
                carry[:, i] = np.where((flow[:, part] != 0).any(-1, keepdims=True), flow[:, part], carry[:, i])
            x += push / np.maximum(1, 1.5 * (held > 0))[..., None]
            if held.any():                                         # friction: what lies on something goes with it
                slip = x - before - carry
                normal = unit(push)
                slip -= (slip * normal).sum(-1, keepdims=True) * normal
                far = np.linalg.norm(slip, axis=-1)
                grip = np.minimum(1.0, friction * (np.linalg.norm(push, axis=-1) + 2e-6) / np.maximum(far, 1e-12))
                x -= (held * grip)[..., None] * slip
                # a contact stops a rope, it never throws it
                gone = ((x - before - carry) * normal).sum(-1)
                before = before + np.maximum(gone, 0)[..., None] * normal
            old = before
            x[:, 0] = anchor
        out[f] = unit(np.diff(x, axis=1))
    return out
