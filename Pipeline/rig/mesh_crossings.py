"""Exact crossings between two parts of a posed mesh (numpy + scipy, no Blender): which triangles of part A pass through
part B, and how deep. Used by the tailed biped tools to say "nothing passes through anything" with numbers: teeth against
the other jaw, legs against the head, the tail against the legs.

  pairs(P, A, B)      (k, 2) rows of A and B whose triangles cross; P (n, 3) posed vertices, A, B (m, 3) vertex triples
  depth(P, A, B, hit) metres the vertices of A near the crossing lie inside B (0 when only edges graze)
  gap(P, A, B)        metres between the two parts: every vertex of one against the nearest triangles of the other"""
import numpy as np
from scipy.spatial import cKDTree


def _pierce(P, edges, tris):
    """For matched rows: does the segment pass through the triangle (Moeller and Trumbore 1997)."""
    a, b = P[edges[:, 0]], P[edges[:, 1]]
    v0, v1, v2 = (P[tris[:, i]] for i in range(3))
    d, e1, e2, s = b - a, v1 - v0, v2 - v0, a - v0
    h = np.cross(d, e2)
    det = (e1 * h).sum(1)
    ok = np.abs(det) > 1e-18
    inv = 1.0 / np.where(ok, det, 1.0)
    u = (s * h).sum(1) * inv
    q = np.cross(s, e1)
    v = (d * q).sum(1) * inv
    t = (e2 * q).sum(1) * inv
    return ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t >= 0) & (t <= 1)


def candidates(P, A, B, gap=0.0):
    """Row pairs whose triangles' boxes come within gap metres."""
    lo_a, hi_a, lo_b, hi_b = P[A].min(1) - gap, P[A].max(1) + gap, P[B].min(1), P[B].max(1)
    if not len(A) or not len(B):
        return np.zeros((0, 2), int)
    ia = np.flatnonzero((lo_a <= hi_b.max(0)).all(1) & (hi_a >= lo_b.min(0)).all(1))
    ib = np.flatnonzero((lo_b <= hi_a.max(0)).all(1) & (hi_b >= lo_a.min(0)).all(1))
    if not len(ia) or not len(ib):
        return np.zeros((0, 2), int)
    ca, cb = (lo_a[ia] + hi_a[ia]) / 2, (lo_b[ib] + hi_b[ib]) / 2
    ra, rb = np.linalg.norm(hi_a[ia] - lo_a[ia], axis=1) / 2, np.linalg.norm(hi_b[ib] - lo_b[ib], axis=1) / 2
    near = cKDTree(ca).sparse_distance_matrix(cKDTree(cb), ra.max() + rb.max(), output_type='coo_matrix')
    i, j = ia[near.row], ib[near.col]
    keep = ((lo_a[i] <= hi_b[j]) & (hi_a[i] >= lo_b[j])).all(1)
    return np.stack([i[keep], j[keep]], 1)


def pairs(P, A, B):
    A, B = np.asarray(A), np.asarray(B)
    c = candidates(P, A, B)
    if not len(c):
        return c
    ta, tb = A[c[:, 0]], B[c[:, 1]]
    c, ta, tb = (x[~(ta[:, :, None] == tb[:, None]).any((1, 2))] for x in (c, ta, tb))    # neighbours share a corner
    hit = np.zeros(len(c), bool)
    for k in ((0, 1), (1, 2), (2, 0)):
        hit |= _pierce(P, ta[:, k], tb) | _pierce(P, tb[:, k], ta)
    return c[hit]


def depth(P, A, B, hit, reach=0.03):
    """How far the vertices of A within reach of the crossing lie behind the surface of B, metres."""
    if not len(hit):
        return 0.0
    A, B = np.asarray(A), np.asarray(B)
    where = P[A[hit[:, 0]]].mean(1)
    va = np.unique(A)
    va = va[cKDTree(where).query(P[va])[0] < reach]
    tri = B[cKDTree(where).query(P[B].mean(1))[0] < 3 * reach]
    n = np.cross(P[tri[:, 1]] - P[tri[:, 0]], P[tri[:, 2]] - P[tri[:, 0]])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-15)
    centre = P[tri].mean(1)
    d, k = cKDTree(centre).query(P[va], k=min(6, len(tri)))
    d, k = d.reshape(len(va), -1), k.reshape(len(va), -1)
    side = ((P[va][:, None] - centre[k]) * n[k]).sum(2)
    inside = (side < 0).all(1)                                       # every near triangle agrees, so a fold is no alarm
    return float(np.maximum(-side[inside, 0], 0).max(initial=0.0))


def gap(P, A, B, near=16):
    """Smallest distance from a vertex of one part to a triangle of the other, both ways, metres (two edges that pass each
    other between their ends are not seen: use pairs for contact)."""
    A, B = np.asarray(A), np.asarray(B)
    best = np.inf
    for S, T in ((A, B), (B, A)):
        v = np.unique(S)
        centre = cKDTree(P[T].mean(1))
        d, _ = centre.query(P[v])
        v = v[d < d.min() + 0.05]
        k = centre.query(P[v], k=min(near, len(T)))[1].reshape(len(v), -1)
        p = np.repeat(P[v], k.shape[1], 0)
        a, b, c = (P[T[k.ravel(), i]] for i in range(3))
        n = np.cross(b - a, c - a)
        n2 = np.maximum((n * n).sum(1), 1e-24)
        h = ((p - a) * n).sum(1) / n2
        q = p - n * h[:, None]
        inside = np.ones(len(p), bool)
        for s, e in ((a, b), (b, c), (c, a)):
            inside &= (np.cross(e - s, q - s) * n).sum(1) >= 0
        far = np.where(inside, np.abs(h) * np.sqrt(n2), np.inf)
        for s, e in ((a, b), (b, c), (c, a)):
            u = np.clip(((p - s) * (e - s)).sum(1) / np.maximum(((e - s) ** 2).sum(1), 1e-24), 0, 1)
            far = np.minimum(far, np.linalg.norm(p - s - (e - s) * u[:, None], axis=1))
        best = min(best, float(far.min()))
    return best
