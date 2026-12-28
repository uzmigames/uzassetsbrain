"""LOD of one mesh by half-edge collapse in which every collapse is legal by itself.

  python -S -E Pipeline/engine/lod_collapse.py LOD0.glb SKINNED_LOD0.glb OUT.glb RATIO

The toolbox's geometry.simplify folds UVs, locks the folded corners and starts again; on a mesh with many UV seams the locks
grow until the target is out of reach. Here a collapse that would do harm is refused before it happens. An edge collapses
onto one of its two ends, cheapest first, always from the LOD0, so the vertices are a subset of the LOD0's and positions, UVs
and skin weights are copies, never interpolations. Refused:
- a topology change (link condition), a flipped surface normal, a sliver worse than before;
- a folded UV triangle, a UV density under FLOOR_PX_CM, a UV star that wraps over itself;
- a vertex on a UV seam leaving its seam, a seam corner or an open border moving, an island losing its last triangle;
- an island outline crossing another outline or coming under GAP_PX of another island.
Cost = the distance the texture point of the removed vertex moves on the surface, plus WEIGHT_M metres per unit of change
of the skin weights there, plus half the largest cost already paid by the triangles around it.

OUT.glb carries positions and UVs only, like the toolbox's simplified.glb. A target that cannot be reached legally: exit 3
and no file. Same input, same bytes. The report on stdout is information; the stage judges the mesh with the pinned toolbox.
NumPy, numba and llvmlite come from Tools/uv-relax-lib only (numba refuses the system NumPy 2.4)."""
import heapq
import json
from pathlib import Path
import struct
import sys

LIB = Path(__file__).resolve().parents[2] / 'Tools/uv-relax-lib'
sys.path.insert(0, str(LIB))

import llvmlite
import numba
from numba import njit
import numpy as np

CAP = 96                                   # triangles around one vertex
PX = 4096.0                                # the texture size, density floor and island gap of the stage's uv.islands check
FLOOR_PX_CM = 1.0
GAP_PX = 40.0
WEIGHT_M = 0.02


@njit
def seg_seg2(ax, ay, bx, by, cx, cy, dx, dy):
    def ps(px, py, qx, qy, rx, ry):
        vx, vy = rx - qx, ry - qy
        l = vx * vx + vy * vy
        t = 0.0 if l == 0 else ((px - qx) * vx + (py - qy) * vy) / l
        t = 0.0 if t < 0 else 1.0 if t > 1 else t
        ex, ey = px - qx - t * vx, py - qy - t * vy
        return ex * ex + ey * ey
    def o(px, py, qx, qy, rx, ry):
        return (qx - px) * (ry - py) - (qy - py) * (rx - px)
    o1, o2 = o(ax, ay, bx, by, cx, cy), o(ax, ay, bx, by, dx, dy)
    o3, o4 = o(cx, cy, dx, dy, ax, ay), o(cx, cy, dx, dy, bx, by)
    if ((o1 > 0) != (o2 > 0)) and ((o3 > 0) != (o4 > 0)):
        return 0.0
    return min(ps(ax, ay, cx, cy, dx, dy), ps(bx, by, cx, cy, dx, dy), ps(cx, cy, ax, ay, bx, by), ps(dx, dy, ax, ay, bx, by))


@njit
def angle2(ox, oy, px, py, qx, qy):
    ax, ay, bx, by = px - ox, py - oy, qx - ox, qy - oy
    return abs(np.arctan2(ax * by - ay * bx, ax * bx + ay * by))


@njit
def sigma_min(P0, P1, P2, U0, U1, U2):
    e1, e2 = P1 - P0, P2 - P0
    l1 = np.sqrt((e1 * e1).sum())
    if l1 == 0:
        return 0.0
    x2 = (e2 * e1).sum() / l1
    y2 = np.sqrt(max(0.0, (e2 * e2).sum() - x2 * x2))
    if y2 < 1e-12:
        return 0.0
    d1, d2 = U1 - U0, U2 - U0
    a, c = d1[0] / l1, d1[1] / l1
    b, d = (d2[0] - a * x2) / y2, (d2[1] - c * x2) / y2
    E, G, B = a * a + c * c, b * b + d * d, a * b + c * d
    h = np.sqrt(max(0.0, (E - G) ** 2 / 4 + B * B))
    return np.sqrt(max(0.0, (E + G) / 2 - h))


@njit
def turned(q, a, b, P, wpos, F):
    """The normal of triangle q once point a lies on b."""
    i, j, k = wpos[F[q, 0]], wpos[F[q, 1]], wpos[F[q, 2]]
    x, y, z = P[b if i == a else i], P[b if j == a else j], P[b if k == a else k]
    n = np.cross(y - x, z - x)
    return n / max(np.sqrt((n * n).sum()), 1e-20)


THIN = 0.1                                             # height over longest edge, below which a triangle counts as thin
STEEP = 0.85                                           # cosine to its place on the source (32 degrees), below which a thin one shines as a slit


@njit
def slit(thin, new, old, source):
    """A thin triangle on edge between two good neighbours: no fold, but its own light makes a bright or dark line."""
    now = (new * source).sum()
    return thin < THIN and now < STEEP and now < (old * source).sum() - 0.02


@njit
def folds(t, a, b, P, wpos, F, VT, VN, N0):
    """Would a -> b turn triangle t against its place on the source, or lay it back on a neighbour?"""
    new, old = turned(t, a, b, P, wpos, F), turned(t, -1, -1, P, wpos, F)
    now = (new * N0[t]).sum()
    if now < 0 and now < (old * N0[t]).sum() - 0.02:
        return True
    for k in range(3):
        u, v = wpos[F[t, k]], wpos[F[t, (k + 1) % 3]]
        u, v = b if u == a else u, b if v == a else v
        for corner in (u, a):                                # triangles of a reach the edge only after the collapse
            if corner == a and u != b and v != b:
                continue
            for i in range(VN[corner]):
                q = VT[corner, i]
                if q == t:
                    continue
                hu = hv = ha = hb = False
                for j in range(3):
                    w = wpos[F[q, j]]
                    ha, hb = ha or w == a, hb or w == b
                    w = b if w == a else w
                    hu, hv = hu or w == u, hv or w == v
                if not (hu and hv) or (ha and hb):
                    continue
                now = (new * turned(q, a, b, P, wpos, F)).sum()
                if now < -0.5:
                    if (u == b or v == b) and not ha:
                        return True                          # these two were no neighbours before
                    if now < (old * turned(q, -1, -1, P, wpos, F)).sum() - 0.02:
                        return True
    return False


@njit
def evaluate(a, b, P, U, WT, wpos, F, O, VT, VN, segw, segc, segn, chart, sign, bound, opt, wmap, N0):
    """Cost of the collapse a -> b, or -1 when it is not legal. wmap: filled with (wedge of a, wedge of b) pairs."""
    floor, eps, cosn, gap, wl, border, flat = opt
    na = VN[a]
    nm = 0
    nab = 0
    opp0 = opp1 = -1
    outa = False
    about = 0
    other = -1                       # the other outline neighbour of a
    for i in range(na):
        t = VT[a, i]
        ka = 0
        while wpos[F[t, ka]] != a:
            ka += 1
        w1, w2 = F[t, (ka + 1) % 3], F[t, (ka + 2) % 3]
        for nb, seg in ((wpos[w1], O[t, ka]), (wpos[w2], O[t, (ka + 2) % 3])):
            if seg >= 0:
                outa = True
                if nb == b:
                    about += 1
                elif other == -1 or other == nb:
                    other = nb
                else:
                    return -1.0       # three or more outline edges meet at a: a corner stays
        if wpos[w1] == b or wpos[w2] == b:
            wb = w1 if wpos[w1] == b else w2
            c = wpos[w2] if wpos[w1] == b else wpos[w1]
            if nab == 0:
                opp0 = c
            else:
                opp1 = c
            nab += 1
            hit = False
            for j in range(nm):
                if wmap[j, 0] == F[t, ka]:
                    hit = True
                    if wmap[j, 1] != wb:
                        return -1.0
            if not hit:
                if nm >= 2:
                    return -1.0
                wmap[nm, 0], wmap[nm, 1] = F[t, ka], wb
                nm += 1
    if nab == 0 or nab > 2:
        return -1.0
    if outa:
        if about != nab or other == -1:
            return -1.0
        if nab == 1:
            if border == 0 or nm != 1:
                return -1.0       # an open border stays as it is, unless the caller lets it get simpler along itself
        elif nm != 2:
            return -1.0
    elif nab != 2:
        return -1.0
    # link condition
    for i in range(na):
        t = VT[a, i]
        for k in range(3):
            v = wpos[F[t, k]]
            if v == a or v == b or v == opp0 or v == opp1:
                continue
            for j in range(VN[b]):
                q = VT[b, j]
                if wpos[F[q, 0]] == v or wpos[F[q, 1]] == v or wpos[F[q, 2]] == v:
                    return -1.0
    if na + VN[b] - 2 * nab > 28 and na + VN[b] - 2 * nab > VN[b]:
        return -1.0
    # deleted triangles: both far edges an outline = the last triangle of a chart (or an ear on both sides)
    for i in range(na):
        t = VT[a, i]
        ka = kb = -1
        for k in range(3):
            if wpos[F[t, k]] == a:
                ka = k
            elif wpos[F[t, k]] == b:
                kb = k
        if kb < 0:
            continue
        kc = 3 - ka - kb
        eac = ka if (ka + 1) % 3 == kc else kc
        ebc = kb if (kb + 1) % 3 == kc else kc
        if O[t, eac] >= 0 and O[t, ebc] >= 0:
            return -1.0
    oldb = 0.0
    best = np.full(2, 1e30)               # per chart side of a: how far the texture point of a moves on the surface
    worstbar = np.full(2, -1e30)
    ang = np.zeros(2)
    angb = np.zeros(2)
    left = 0
    wdiff = np.zeros(2)
    for i in range(na):
        t = VT[a, i]
        oldb = max(oldb, bound[t])
        ka = isb = 0
        for k in range(3):
            if wpos[F[t, k]] == a:
                ka = k
            if wpos[F[t, k]] == b:
                isb = 1
        if isb:
            continue
        left += 1
        wa, w1, w2 = F[t, ka], F[t, (ka + 1) % 3], F[t, (ka + 2) % 3]
        j = 0
        while j < nm and wmap[j, 0] != wa:
            j += 1
        if j == nm:
            return -1.0
        wb = wmap[j, 1]
        p1, p2, pa, pb = P[wpos[w1]], P[wpos[w2]], P[a], P[b]
        n0, n1 = np.cross(p1 - pa, p2 - pa), np.cross(p1 - pb, p2 - pb)
        l0, l1 = np.sqrt((n0 * n0).sum()), np.sqrt((n1 * n1).sum())
        if l1 < 1e-12 or (l0 > 1e-12 and (n0 * n1).sum() < cosn * l0 * l1):
            return -1.0
        if flat > 0 and folds(t, a, b, P, wpos, F, VT, VN, N0):
            return -1.0
        m = max(((p1 - pb) ** 2).sum(), ((p2 - pb) ** 2).sum(), ((p1 - p2) ** 2).sum())
        m0 = max(((p1 - pa) ** 2).sum(), ((p2 - pa) ** 2).sum(), ((p1 - p2) ** 2).sum())
        if l1 / m < 0.03 and l1 / m < l0 / m0:
            return -1.0
        if flat > 0 and slit(l1 / m, n1 / l1, n0 / max(l0, 1e-20), N0[t]):
            return -1.0
        ub, u1, u2, ua = U[wb], U[w1], U[w2], U[wa]
        area = ((u1[0] - ub[0]) * (u2[1] - ub[1]) - (u1[1] - ub[1]) * (u2[0] - ub[0])) * sign[t]
        if area < eps:
            return -1.0
        if sigma_min(pb, p1, p2, ub, u1, u2) < floor:
            return -1.0
        ang[j] += angle2(ub[0], ub[1], u1[0], u1[1], u2[0], u2[1])
        # texture deviation: where uv(a) lands on the new triangle
        b1 = ((ua[0] - ub[0]) * (u2[1] - ub[1]) - (ua[1] - ub[1]) * (u2[0] - ub[0])) * sign[t] / area
        b2 = ((u1[0] - ub[0]) * (ua[1] - ub[1]) - (u1[1] - ub[1]) * (ua[0] - ub[0])) * sign[t] / area
        b0 = 1 - b1 - b2
        lo = min(b0, b1, b2)
        if lo > worstbar[j]:
            worstbar[j] = lo
            c0, c1, c2 = max(b0, 0.0), max(b1, 0.0), max(b2, 0.0)
            z = c0 + c1 + c2
            c0, c1, c2 = c0 / z, c1 / z, c2 / z
            q = c0 * pb + c1 * p1 + c2 * p2 - pa
            best[j] = np.sqrt((q * q).sum())
            wdiff[j] = np.abs(c0 * WT[b] + c1 * WT[wpos[w1]] + c2 * WT[wpos[w2]] - WT[a]).sum()
    if left == 0:
        return -1.0
    dev = 0.0
    for j in range(nm):
        if best[j] < 1e29:
            dev = max(dev, best[j] + wl * wdiff[j])
    # the star of b in each chart stays embedded
    for i in range(VN[b]):
        t = VT[b, i]
        kb = 0
        isa = False
        for k in range(3):
            if wpos[F[t, k]] == b:
                kb = k
            if wpos[F[t, k]] == a:
                isa = True
        if isa:
            continue
        for j in range(nm):
            if F[t, kb] == wmap[j, 1]:
                u0, u1, u2 = U[F[t, kb]], U[F[t, (kb + 1) % 3]], U[F[t, (kb + 2) % 3]]
                ang[j] += angle2(u0[0], u0[1], u1[0], u1[1], u2[0], u2[1])
    for j in range(nm):
        if ang[j] > 2 * np.pi + 1e-6 or (outa and ang[j] > 2 * np.pi - 0.02):
            return -1.0
    if outa:
        # the outline x-a-b becomes x-b on every side: 3D distance, UV slide, crossings and the gap to the other islands
        pa, pb, px = P[a], P[b], P[other]
        d = pb - px
        l = (d * d).sum()
        tt = ((pa - px) * d).sum() / l
        tt = 0.0 if tt < 0 else 1.0 if tt > 1 else tt
        q = px + tt * d - pa
        d3 = np.sqrt((q * q).sum())
        dev = max(dev, d3)
        la, lb = np.sqrt(((pa - px) ** 2).sum()), np.sqrt(((pa - pb) ** 2).sum())
        for i in range(na):
            t = VT[a, i]
            for k in range(3):
                if O[t, k] < 0:
                    continue
                wa, wx = F[t, k], F[t, (k + 1) % 3]
                if wpos[wa] != a:
                    wa, wx = wx, wa
                if wpos[wa] != a or wpos[wx] != other:
                    continue
                j = 0
                while j < nm and wmap[j, 0] != wa:
                    j += 1
                if j == nm:
                    return -1.0
                wb = wmap[j, 1]
                u, x, y = U[wa], U[wx], U[wb]
                e = x + tt * (y - x) - u
                dens = (np.sqrt(((u - x) ** 2).sum()) + np.sqrt(((u - y) ** 2).sum())) / (la + lb)
                dev = max(dev, np.sqrt((e * e).sum()) / dens)
                x0, x1 = min(x[0], y[0], u[0]), max(x[0], y[0], u[0])
                y0, y1 = min(x[1], y[1], u[1]), max(x[1], y[1], u[1])
                ch = chart[t]
                for g in range(segn):
                    s0, s1 = segw[g, 0], segw[g, 1]
                    if s0 < 0:
                        continue
                    A, B = U[s0], U[s1]
                    r = gap if segc[g] != ch else 0.0
                    if max(A[0], B[0]) < x0 - r or min(A[0], B[0]) > x1 + r or max(A[1], B[1]) < y0 - r or min(A[1], B[1]) > y1 + r:
                        continue
                    if segc[g] != ch:
                        if seg_seg2(x[0], x[1], y[0], y[1], A[0], A[1], B[0], B[1]) < gap * gap:
                            return -1.0
                    else:
                        if s0 == wa or s1 == wa:
                            continue
                        for sv in (s0, s1):          # an outline vertex swept by the triangle x-a-b
                            if sv == wx or sv == wb:
                                continue
                            v = U[sv]
                            if v[0] < x0 or v[0] > x1 or v[1] < y0 or v[1] > y1:
                                continue          # on a straight seam x-a-b has no area: every point of its line, however far, would pass for inside
                            c1 = (u[0] - x[0]) * (v[1] - x[1]) - (u[1] - x[1]) * (v[0] - x[0])
                            c2 = (y[0] - u[0]) * (v[1] - u[1]) - (y[1] - u[1]) * (v[0] - u[0])
                            c3 = (x[0] - y[0]) * (v[1] - y[1]) - (x[1] - y[1]) * (v[0] - y[0])
                            if (c1 >= 0 and c2 >= 0 and c3 >= 0) or (c1 <= 0 and c2 <= 0 and c3 <= 0):
                                return -1.0
                        if s0 == wx or s1 == wx or s0 == wb or s1 == wb:
                            continue
                        if seg_seg2(x[0], x[1], y[0], y[1], A[0], A[1], B[0], B[1]) < 0.25:
                            return -1.0
    return dev + 0.5 * oldb + 1e-9


@njit
def run(P, U, WT, wpos, F, O, alive, VT, VN, segw, segc, segn, chart, sign, target, opt, N0):
    bound = np.zeros(len(F))
    stamp = np.zeros(len(P), np.int64)
    gone = np.zeros(len(P), np.uint8)
    wmap = np.zeros((2, 2), np.int64)
    heap = [(0.0, 0, 0, np.int64(0))]
    heap.pop()

    def push(a):
        best, bb = 1e30, -1
        for i in range(VN[a]):
            t = VT[a, i]
            for k in range(3):
                b = wpos[F[t, k]]
                if b == a:
                    continue
                c = evaluate(a, b, P, U, WT, wpos, F, O, VT, VN, segw, segc, segn, chart, sign, bound, opt, wmap, N0)
                if c >= 0 and c < best:
                    best, bb = c, b
        stamp[a] += 1
        if bb >= 0:
            heapq.heappush(heap, (best, a, bb, stamp[a]))
    for a in range(len(P)):
        if VN[a]:
            push(a)
    count = 0
    for t in range(len(F)):
        count += alive[t]
    last = 0.0
    while count > target and len(heap):
        c, a, b, st = heapq.heappop(heap)
        if gone[a] or stamp[a] != st:
            continue
        now = evaluate(a, b, P, U, WT, wpos, F, O, VT, VN, segw, segc, segn, chart, sign, bound, opt, wmap, N0)
        if now < 0 or now > c * 1.0001 + 1e-9:
            push(a)
            continue
        last = c
        m0a, m0b, m1a, m1b = wmap[0, 0], wmap[0, 1], wmap[1, 0], wmap[1, 1]
        two = False
        for i in range(VN[a]):
            for k in range(3):
                if F[VT[a, i], k] == m1a and m1a != m0a and wpos[m1a] == a and wpos[m1b] == b:
                    two = True
        ring = np.zeros(CAP * 2, np.int64)
        nr = 0
        dead = np.full(2, -1, np.int64)
        nd = 0
        for i in range(VN[a]):
            t = VT[a, i]
            for k in range(3):
                v = wpos[F[t, k]]
                if v != a:
                    f = False
                    for j in range(nr):
                        if ring[j] == v:
                            f = True
                    if not f:
                        ring[nr] = v
                        nr += 1
                if v == b:
                    dead[nd] = t
                    nd += 1
        # outline flags carried across the deleted triangles
        for q in range(nd):
            t = dead[q]
            ka = kb = 0
            for k in range(3):
                if wpos[F[t, k]] == a:
                    ka = k
                elif wpos[F[t, k]] == b:
                    kb = k
            kc = 3 - ka - kb
            vc = wpos[F[t, kc]]
            eab = ka if (ka + 1) % 3 == kb else kb
            eac = ka if (ka + 1) % 3 == kc else kc
            ebc = kb if (kb + 1) % 3 == kc else kc
            if O[t, eab] >= 0:
                segw[O[t, eab], 0] = -1
            src, far = -1, -1
            if O[t, ebc] >= 0:
                src, far = O[t, ebc], a            # the triangle beyond a-c takes it
            elif O[t, eac] >= 0:
                src, far = O[t, eac], b
            if src >= 0:
                for i in range(VN[far]):
                    n = VT[far, i]
                    if n == t:
                        continue
                    for k in range(3):
                        x, y = wpos[F[n, k]], wpos[F[n, (k + 1) % 3]]
                        if (x == far and y == vc) or (x == vc and y == far):
                            O[n, k] = src
        for g in range(nd):
            t = dead[g]
            alive[t] = 0
            count -= 1
            for k in range(3):
                v = wpos[F[t, k]]
                for i in range(VN[v]):
                    if VT[v, i] == t:
                        VN[v] -= 1
                        VT[v, i] = VT[v, VN[v]]
                        break
        nb = 0.0
        for i in range(VN[a]):
            t = VT[a, i]
            for k in range(3):
                if F[t, k] == m0a:
                    F[t, k] = m0b
                elif two and F[t, k] == m1a:
                    F[t, k] = m1b
            for k in range(3):
                if O[t, k] >= 0:
                    segw[O[t, k], 0], segw[O[t, k], 1] = F[t, k], F[t, (k + 1) % 3]
            bound[t] = max(bound[t], c)
            VT[b, VN[b]] = t
            VN[b] += 1
        VN[a] = 0
        gone[a] = 1
        for i in range(nr):
            push(ring[i])
    return count, last


@njit
def nearest(points, cloud):
    """Index of the nearest cloud point of every point, and the largest of those distances."""
    index = np.zeros(len(points), np.int64)
    far = 0.0
    for i in range(len(points)):
        best = 1e30
        for j in range(len(cloud)):
            d = (points[i, 0] - cloud[j, 0]) ** 2
            if d >= best:
                continue
            d += (points[i, 1] - cloud[j, 1]) ** 2 + (points[i, 2] - cloud[j, 2]) ** 2
            if d < best:
                best = d
                index[i] = j
        far = max(far, best)
    return index, np.sqrt(far)


def read_glb(path):
    """(document, accessor reader) of a GLB."""
    raw = Path(path).read_bytes()
    length = struct.unpack_from('<I', raw, 12)[0]
    doc = json.loads(raw[20:20 + length])
    binary = raw[28 + length:]

    def accessor(index):
        a = doc['accessors'][index]
        view = doc['bufferViews'][a['bufferView']]
        kind = {5121: '<u1', 5123: '<u2', 5125: '<u4', 5126: '<f4'}[a['componentType']]
        width = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}[a['type']]
        if view.get('byteStride', width * int(kind[2])) != width * int(kind[2]):
            raise ValueError(f'{path}: interleaved vertex data is not supported')
        return np.frombuffer(binary, kind, a['count'] * width,
                             view.get('byteOffset', 0) + a.get('byteOffset', 0)).reshape(-1, width)
    return doc, accessor


def primitives(path):
    doc, accessor = read_glb(path)
    return [(p['attributes'], accessor(p['indices'])[:, 0].astype(np.int64), accessor)
            for mesh in doc['meshes'] for p in mesh['primitives']]


def triangles(path):
    """Positions (T, 3, 3) and glTF UVs (T, 3, 2) of every triangle."""
    parts = [(accessor(at['POSITION'])[index], accessor(at['TEXCOORD_0'])[index])
             for at, index, accessor in primitives(path)]
    return tuple(np.concatenate([p[k] for p in parts]).astype(np.float64).reshape(-1, 3, 3 - k) for k in (0, 1))


def skin(path):
    """Positions and dense joint weights (V, joints) of a skinned GLB."""
    rows = [(accessor(at['POSITION']), accessor(at['JOINTS_0']).astype(np.int64), accessor(at['WEIGHTS_0']).astype(np.float64))
            for at, _, accessor in primitives(path)]
    position, joint, weight = (np.concatenate([r[k] for r in rows]) for k in range(3))
    dense = np.zeros((len(position), int(joint.max()) + 1))
    np.add.at(dense, (np.arange(len(position))[:, None], joint), weight)
    return position.astype(np.float64), dense / np.maximum(dense.sum(1, keepdims=True), 1e-12)


def write_glb(path, position, uv, faces):
    blobs = [position.astype('<f4').tobytes(), uv.astype('<f4').tobytes(), faces.astype('<u4').tobytes()]
    views, offset = [], 0
    for blob, target in zip(blobs, (34962, 34962, 34963)):
        views.append({'buffer': 0, 'byteOffset': offset, 'byteLength': len(blob), 'target': target})
        offset += len(blob)
    low, high = (f(position.astype('<f4'), axis=0).tolist() for f in (np.min, np.max))
    doc = {'asset': {'version': '2.0', 'generator': 'lod_collapse.py'}, 'scene': 0, 'scenes': [{'nodes': [0]}],
           'nodes': [{'mesh': 0, 'name': 'simplified'}], 'materials': [{'name': 'domain_0'}],
           'meshes': [{'name': 'simplified', 'primitives': [
               {'attributes': {'POSITION': 0, 'TEXCOORD_0': 1}, 'indices': 2, 'material': 0}]}],
           'buffers': [{'byteLength': offset}], 'bufferViews': views,
           'accessors': [{'bufferView': 0, 'componentType': 5126, 'count': len(position), 'type': 'VEC3', 'min': low, 'max': high},
                         {'bufferView': 1, 'componentType': 5126, 'count': len(uv), 'type': 'VEC2'},
                         {'bufferView': 2, 'componentType': 5125, 'count': faces.size, 'type': 'SCALAR'}]}
    text = json.dumps(doc).encode()
    text += b' ' * (-len(text) % 4)
    body = b''.join(blobs)
    Path(path).write_bytes(struct.pack('<4sII', b'glTF', 2, 28 + len(text) + len(body))
                           + struct.pack('<I4s', len(text), b'JSON') + text
                           + struct.pack('<I4s', len(body), b'BIN\0') + body)


def collapse(position, uv, skin_position, skin_weights, target, borders=False, flat=False):
    """(positions, UVs, faces, report) of the mesh collapsed to at most target triangles; faces is None when no legal
    collapse is left before the target. borders: an open border may lose points along itself, at the cost of the distance
    it moves (straps and cloth are strips with open borders, and with every border point held they stop far above the target)."""
    n = len(position)
    P, pi = np.unique(position.reshape(-1, 3), axis=0, return_inverse=True)
    corners = pi.ravel().reshape(-1, 3)
    if any((corners[:, k] == corners[:, (k + 1) % 3]).any() for k in range(3)):
        raise ValueError('a triangle uses the same position twice')
    if np.bincount(corners.ravel()).max() > CAP:
        raise ValueError(f'more than {CAP} triangles meet at one vertex')
    wedge, wi = np.unique(np.c_[pi.ravel(), uv.reshape(-1, 2)], axis=0, return_inverse=True)
    F = wi.ravel().reshape(-1, 3).astype(np.int64)          # corners as wedges: one per position and UV
    wpos = wedge[:, 0].astype(np.int64)
    U = np.c_[wedge[:, 1], 1 - wedge[:, 2]] * PX
    a, b, c = U[F[:, 0]], U[F[:, 1]], U[F[:, 2]]
    sign = np.sign((b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0]))
    edges = {}
    for t in range(n):
        for k in range(3):
            x, y = F[t, k], F[t, (k + 1) % 3]
            px, py = wpos[x], wpos[y]
            edges.setdefault((min(px, py), max(px, py)), []).append((t, k, x if px < py else y, y if px < py else x))
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    O = np.full((n, 3), -1, np.int64)                       # triangle edge -> outline segment (seam or border), or -1
    segments = []
    for e in edges.values():
        if len(e) == 2 and e[0][2:] == e[1][2:] and sign[e[0][0]] == sign[e[1][0]]:
            parent[find(e[0][0])] = find(e[1][0])
        else:
            for t, k, _, _ in e:
                O[t, k] = len(segments)
                segments.append((F[t, k], F[t, (k + 1) % 3], t))
    chart = np.array([find(t) for t in range(n)], np.int64)
    segw = np.array([s[:2] for s in segments], np.int64).reshape(-1, 2)
    segc = np.array([chart[s[2]] for s in segments], np.int64)
    VT = np.full((len(P), CAP), -1, np.int64)
    VN = np.zeros(len(P), np.int64)
    for t in range(n):
        for k in range(3):
            v = wpos[F[t, k]]
            VT[v, VN[v]] = t
            VN[v] += 1
    index, far = nearest(P, skin_position)
    alive = np.ones(n, np.int64)
    options = (FLOOR_PX_CM * 100 * 1.001, 0.02, 0.2, GAP_PX + 0.05, WEIGHT_M, 1.0 if borders else 0.0, 1.0 if flat else 0.0)
    corner = P[wpos[F]]
    N0 = np.cross(corner[:, 1] - corner[:, 0], corner[:, 2] - corner[:, 0])
    N0 = np.ascontiguousarray(N0 / np.maximum(np.linalg.norm(N0, axis=1, keepdims=True), 1e-20))
    count, last = run(P, U, skin_weights[index], wpos, F, O, alive, VT, VN, segw, segc, len(segw), chart, sign, target, options, N0)
    report = {'source_triangles': n, 'target_triangles': target, 'triangles': int(count), 'islands': len(np.unique(chart)),
              'last_cost_m': float(last), 'farthest_skin_vertex_m': float(far)}
    if count > target:
        return None, None, None, report
    used, faces = np.unique(F[alive == 1], return_inverse=True)
    return P[wpos[used]], wedge[used, 1:], faces.reshape(-1, 3), report


def main(argv):
    source, skinned, out, ratio = argv
    for module in (np, numba, llvmlite):
        if LIB not in Path(module.__file__).resolve().parents:
            raise SystemExit(f'{module.__name__} comes from {module.__file__}, not from {LIB}: refused')
    if Path(out).exists():
        raise SystemExit(f'{out} exists: refused')
    position, uv = triangles(source)
    points, uvs, faces, report = collapse(position, uv, *skin(skinned), int(len(position) * float(ratio)))
    report['versions'] = {'python': sys.version.split()[0], 'numpy': np.__version__, 'numba': numba.__version__,
                          'llvmlite': llvmlite.__version__}
    print(json.dumps(report))
    if faces is None:
        print(f'the target of {report["target_triangles"]} triangles cannot be reached legally: no legal collapse is left '
              f'at {report["triangles"]}', file=sys.stderr)
        return 3
    write_glb(out, points, uvs, faces)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
