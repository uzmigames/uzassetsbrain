"""Numpy helpers of the MetaHuman-native hand step (mh_hand_native_blender.py), kept free of bpy so they are unit tested
(tests/test_mh_hand_math.py)."""
import re

import numpy as np


def rmin(a, b):
    """Minimal rotation taking the direction of a onto the direction of b."""
    a, b = np.asarray(a, float) / np.linalg.norm(a), np.asarray(b, float) / np.linalg.norm(b)
    v, c = np.cross(a, b), float(a @ b)
    if np.linalg.norm(v) < 1e-9:
        if c > 0:
            return np.eye(3)
        p = np.cross(a, [1.0, 0.0, 0.0] if abs(a[0]) < 0.9 else [0.0, 1.0, 0.0]); p /= np.linalg.norm(p)
        return 2 * np.outer(p, p) - np.eye(3)                 # half turn about an axis normal to a
    k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + k + k @ k * (1 / (1 + c))


def stretch(c, a, s, j):
    """A phalanx map in the rest pose: the part past the joint c along the unit axis a scales by s, and the whole
    phalanx moves so that c lands on j (the end of the previous lengthened phalanx). Continuous at the joint."""
    c, a, j = np.asarray(c, float), np.asarray(a, float), np.asarray(j, float)

    def f(p):
        t = float((p - c) @ a)
        return j + (p - c) + a * (t * (s - 1) if t > 0 else 0.0)
    return f


def similarity(source, target):
    """Scale, rotation and translation taking source points onto target points in least squares (Umeyama)."""
    ms, mt = source.mean(0), target.mean(0)
    a, b = source - ms, target - mt
    u, d, vt = np.linalg.svd(b.T @ a / len(a))
    sign = np.eye(3)
    if np.linalg.det(u @ vt) < 0:
        sign[2, 2] = -1
    rotation = u @ sign @ vt
    scale = np.trace(np.diag(d) @ sign) / (a ** 2).sum(1).mean()
    return scale, rotation, mt - scale * rotation @ ms


def membrane(target, weight, ia, ib, lam, x0, iters=600, tol=1e-16):
    """x (n x 3) minimising sum_i w_i |x_i - t_i|^2 + lam sum_edges |x_ia - x_ib|^2 by conjugate gradients. An edge
    end of -1 is a fixed zero (a vertex outside the solved region). Weight 0 leaves a vertex to its neighbours: the
    harmonic fill. Matched points pull, the edges keep the field smooth, so a fit never folds into fins."""
    weight = np.asarray(weight, float)
    ia, ib = np.asarray(ia), np.asarray(ib)
    ma, mb = ia >= 0, ib >= 0

    def A(x):
        y = weight[:, None] * x
        xa = np.where(ma[:, None], x[np.maximum(ia, 0)], 0.0)
        xb = np.where(mb[:, None], x[np.maximum(ib, 0)], 0.0)
        d = lam * (xa - xb)
        np.add.at(y, ia[ma], d[ma])
        np.add.at(y, ib[mb], -d[mb])
        return y
    x = np.array(x0, float)
    r = weight[:, None] * target - A(x)
    p = r.copy()
    rr = float((r * r).sum())
    for _ in range(iters):
        if rr < tol:
            break
        Ap = A(p)
        alpha = rr / max(float((p * Ap).sum()), 1e-30)
        x += alpha * p
        r -= alpha * Ap
        new = float((r * r).sum())
        p = r + (new / rr) * p
        rr = new
    return x


def owns(stem, side, group):
    """True when a vertex group belongs to the bone `stem` of `side`: the bone itself or one of its MetaHuman helpers,
    whose names add one or more letter segments (index_01_bulge_l, index_01_side_out_l, thumb_03_side_inn_l). A
    one-segment pattern missed every side_inn/side_out helper (22 weighted hand groups of a humanoid); a metacarpal never
    matches a phalanx stem and the reverse."""
    return re.match(rf'^{stem}(_[A-Za-z]+)*_{side}$', group) is not None
