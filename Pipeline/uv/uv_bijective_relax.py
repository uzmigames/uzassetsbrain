"""Free-boundary, injectivity-preserving UV relaxation of one triangulated disk.

Smith and Schaefer, *Bijective Parameterization with Free Boundaries* (2015)
motivate the symmetric-Dirichlet energy plus boundary distance barrier. This
implementation uses projected Newton steps and continuous vertex/edge collision
detection; it needs neither a scaffold nor Triangle. Distortion bounds are
measured, not promised: nonconvex minimization can stop above the requested gate.

CLI: python Pipeline/uv/uv_bijective_relax.py --in chart.npz --out result.npz
Input V: (n,3), F: (m,3), optional uv: (n,2). Output preserves other NPZ fields
and adds uv and report_json. A successful execution does not imply p95 <= 2.
"""
from __future__ import annotations

import argparse
from fractions import Fraction
import json
import math
from pathlib import Path
import time

import numpy as np
from numba import njit
from scipy import sparse
from scipy.sparse.linalg import spsolve


@njit(cache=False)
def _cross(a, b):
    return a[0] * b[1] - a[1] * b[0]


@njit(cache=False)
def _orient(a, b, c):
    return _cross(b - a, c - a)


def _exact_orient(a, b, c):
    ax, ay = map(Fraction.from_float, map(float, a))
    bx, by = map(Fraction.from_float, map(float, b))
    cx, cy = map(Fraction.from_float, map(float, c))
    det = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
    return (det > 0) - (det < 0)


@njit(cache=False)
def _orientation_filter(a, b, c):
    x, y = b - a, c - a
    p, q = x[0] * y[1], x[1] * y[0]
    det = p - q
    bound = 8.0 * np.finfo(np.float64).eps * (abs(p) + abs(q))
    if abs(det) > bound:
        return 1 if det > 0 else -1
    # Identical endpoints and axis-aligned collinearity are exact in binary.
    if (p == 0.0 and q == 0.0):
        return 0
    return 2


@njit(cache=False)
def _overlap_candidates(tri):
    count = 0
    uncertain = []
    lo, hi = np.empty((len(tri), 2)), np.empty((len(tri), 2))
    for i in range(len(tri)):
        for k in range(2):
            lo[i, k] = min(tri[i, 0, k], tri[i, 1, k], tri[i, 2, k])
            hi[i, k] = max(tri[i, 0, k], tri[i, 1, k], tri[i, 2, k])
    for i in range(len(tri)):
        for j in range(i + 1, len(tri)):
            if (hi[i, 0] <= lo[j, 0] or hi[j, 0] <= lo[i, 0]
                    or hi[i, 1] <= lo[j, 1] or hi[j, 1] <= lo[i, 1]):
                continue
            separated, ambiguous = False, False
            for side in range(2):
                a, b = (tri[i], tri[j]) if side == 0 else (tri[j], tri[i])
                sign = _orientation_filter(a[0], a[1], a[2])
                if sign == 0:
                    separated = True
                    break
                if sign == 2:
                    ambiguous = True
                    continue
                for e in range(3):
                    outside, edge_ambiguous = True, False
                    for k in range(3):
                        s = _orientation_filter(a[e], a[(e + 1) % 3], b[k])
                        if s == 2:
                            edge_ambiguous = True
                        elif s * sign > 0:
                            outside = False
                    if outside and not edge_ambiguous:
                        separated = True
                        break
                    ambiguous = ambiguous or edge_ambiguous
                if separated:
                    break
            if not separated:
                if ambiguous:
                    uncertain.append((i, j))
                else:
                    count += 1
    return count, uncertain


def count_self_overlaps(uv, F):
    """Count positive-area triangle intersections, including adjacent faces.

    Separating-axis predicates, with exact rational fallback for uncertain
    binary64 orientations. Shared edges/points alone are not overlaps. No
    rasterization, area cutoff, or adjacency exclusion is used.
    """
    uv, F = np.asarray(uv, dtype=np.float64), np.asarray(F, dtype=np.int64)
    if uv.ndim != 2 or uv.shape[1] != 2 or not np.isfinite(uv).all():
        raise ValueError('uv must be a finite (n, 2) array')
    if F.ndim != 2 or F.shape[1] != 3 or np.any(F < 0) or np.any(F >= len(uv)):
        raise ValueError('F must contain valid triangle indices')
    tri = np.ascontiguousarray(uv[F])
    count, uncertain = _overlap_candidates(tri)
    for i, j in uncertain:
        separated = False
        for a, b in ((tri[i], tri[j]), (tri[j], tri[i])):
            sign = _exact_orient(*a)
            if not sign:
                separated = True
                break
            for e in range(3):
                if all(sign * _exact_orient(a[e], a[(e + 1) % 3], p) <= 0 for p in b):
                    separated = True
                    break
            if separated:
                break
        count += not separated
    return int(count)


def _rest_data(V, F):
    x, y = V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]
    lengths = np.linalg.norm(x, axis=1)
    twice_area = np.linalg.norm(np.cross(x, y), axis=1)
    if np.any(lengths <= 0) or np.any(twice_area <= 0):
        raise ValueError('V/F contains a zero-area source triangle')
    height = twice_area / lengths
    along = np.einsum('ij,ij->i', x, y) / lengths
    G = np.zeros((len(F), 3, 2))
    G[:, 1, 0] = 1.0 / lengths
    G[:, 1, 1] = -along / (lengths * height)
    G[:, 2, 1] = 1.0 / height
    G[:, 0] = -G[:, 1] - G[:, 2]
    return G, twice_area * .5


def measure(V, F, uv):
    """Measure orientation and 3D-area-weighted singular-value ratios."""
    V, F, uv = np.asarray(V, float), np.asarray(F, np.int64), np.asarray(uv, float)
    G, area = _rest_data(V, F)
    if uv.shape != (len(V), 2) or not np.isfinite(uv).all():
        raise ValueError('uv must be finite with one 2D coordinate per vertex')
    triangles = uv[F]
    signs = []
    for t in triangles:
        sign = _orientation_filter(*t)
        signs.append(_exact_orient(*t) if sign == 2 else sign)
    signs = np.asarray(signs)
    J = np.einsum('mki,mkj->mij', triangles, G)
    singular = np.linalg.svd(J, compute_uv=False)
    ratio = np.divide(singular[:, 0], singular[:, 1],
                      out=np.full(len(F), np.inf), where=singular[:, 1] > 0)
    order = np.argsort(ratio)
    cumulative = np.cumsum(area[order])
    quantiles = {f'p{q}': float(np.interp(q * .01 * cumulative[-1], cumulative, ratio[order]))
                 for q in (50, 90, 95, 99)}
    return {'flips': int(np.sum(signs < 0)), 'zero_area': int(np.sum(signs == 0)),
            'overlap_pairs': count_self_overlaps(uv, F), 'sigma_ratio': quantiles}


def _disk_boundary(V, F):
    edges = {}
    incident = [[] for _ in V]
    for fi, tri in enumerate(F):
        if len(set(map(int, tri))) != 3:
            raise ValueError('triangle has repeated vertex indices')
        for v in tri:
            incident[v].append(fi)
        for a, b in zip(tri, np.roll(tri, -1)):
            edges.setdefault(tuple(sorted((int(a), int(b)))), []).append((int(a), int(b), fi))
    adjacency = [[] for _ in F]
    following, preceding = {}, {}
    for entries in edges.values():
        if len(entries) > 2:
            raise ValueError('nonmanifold edge; one oriented disk is required')
        if len(entries) == 2:
            a, b, i = entries[0]
            c, d, j = entries[1]
            if a != d or b != c:
                raise ValueError('inconsistently oriented faces')
            adjacency[i].append(j)
            adjacency[j].append(i)
        else:
            a, b, _ = entries[0]
            if a in following or b in preceding:
                raise ValueError('nonmanifold boundary vertex')
            following[a], preceding[b] = b, a
    if not following or len(V) - len(edges) + len(F) != 1:
        raise ValueError('one topological disk is required; no automatic cuts are made')
    if any(not faces for faces in incident):
        raise ValueError('unreferenced vertex')
    seen, pending = set(), [0]
    while pending:
        f = pending.pop()
        if f not in seen:
            seen.add(f)
            pending.extend(adjacency[f])
    if len(seen) != len(F):
        raise ValueError('disconnected chart')
    boundary, vertex = [], min(following)
    while vertex not in boundary:
        boundary.append(vertex)
        if vertex not in following:
            raise ValueError('open boundary chain')
        vertex = following[vertex]
    if vertex != boundary[0] or len(boundary) != len(following):
        raise ValueError('multiple boundary loops')
    # Connected vertex links exclude pinched interior vertices that Euler alone misses.
    for faces in incident:
        allowed = set(faces)
        visited, pending = set(), [faces[0]]
        while pending:
            f = pending.pop()
            if f not in visited:
                visited.add(f)
                pending.extend(g for g in adjacency[f] if g in allowed and g not in visited)
        if visited != allowed:
            raise ValueError('nonmanifold vertex fan')
    return np.asarray(boundary, dtype=np.int64), np.asarray(list(edges), dtype=np.int64)


def _tutte(V, F, boundary, edges):
    lengths = np.linalg.norm(V[np.roll(boundary, -1)] - V[boundary], axis=1)
    lengths = .9 * lengths + .1 * np.mean(lengths)
    angles = 2 * np.pi * np.r_[0., np.cumsum(lengths[:-1])] / lengths.sum()
    uv = np.zeros((len(V), 2))
    uv[boundary] = np.column_stack((np.cos(angles), np.sin(angles)))
    row = np.r_[edges[:, 0], edges[:, 1]]
    col = np.r_[edges[:, 1], edges[:, 0]]
    A = sparse.coo_matrix((np.ones(len(row)), (row, col)), shape=(len(V), len(V))).tocsr()
    L = sparse.diags(np.asarray(A.sum(axis=1)).ravel()) - A
    interior = np.setdiff1d(np.arange(len(V)), boundary)
    if len(interior):
        uv[interior] = spsolve(L[interior][:, interior].tocsc(), -L[interior][:, boundary] @ uv[boundary])
    return uv


@njit(cache=False)
def _quadratic_roots(a, b, c):
    if a == 0.0:
        if b == 0.0:
            return math.inf, math.inf
        return -c / b, math.inf
    disc = b * b - 4.0 * a * c
    tolerance = 16 * np.finfo(np.float64).eps * (b * b + abs(4 * a * c))
    if disc < -tolerance:
        return math.inf, math.inf
    root = math.sqrt(max(disc, 0.0))
    q = -.5 * (b + math.copysign(root, b))
    if q == 0.0:
        return -b / (2.0 * a), math.inf
    return q / a, c / q


@njit(cache=False)
def _step_limit(uv, direction, F, boundary):
    """First triangle collapse or boundary contact along a linear step (<= 1)."""
    limit = 1.0
    for tri in F:
        e, f = uv[tri[1]] - uv[tri[0]], uv[tri[2]] - uv[tri[0]]
        de, df = direction[tri[1]] - direction[tri[0]], direction[tri[2]] - direction[tri[0]]
        a, b, c = _cross(de, df), _cross(de, f) + _cross(e, df), _cross(e, f)
        for t in _quadratic_roots(a, b, c):
            if t > 0 and t <= limit:
                limit = t
    for i in range(len(boundary)):
        p = boundary[i]
        for j in range(len(boundary)):
            a, b = boundary[j], boundary[(j + 1) % len(boundary)]
            if p == a or p == b:
                continue
            e, f = uv[a] - uv[p], uv[b] - uv[p]
            de, df = direction[a] - direction[p], direction[b] - direction[p]
            qa, qb, qc = _cross(de, df), _cross(de, f) + _cross(e, df), _cross(e, f)
            if qa == 0.0 and qb == 0.0 and qc == 0.0:
                # Persistently collinear: first contact is an endpoint coincidence.
                for r, dr in ((e, de), (f, df)):
                    k = 0 if abs(dr[0]) >= abs(dr[1]) else 1
                    if dr[k] != 0.0:
                        t = -r[k] / dr[k]
                        if 0 < t <= limit:
                            residual = r + t * dr
                            if np.linalg.norm(residual) <= 1e-12 * (np.linalg.norm(r) + np.linalg.norm(dr)):
                                limit = t
                continue
            for t in _quadratic_roots(qa, qb, qc):
                if 0 < t <= limit:
                    at, bt = e + t * de, f + t * df
                    edge = bt - at
                    length2 = np.dot(edge, edge)
                    dot = -np.dot(at, edge)
                    tol = 1e-12 * max(length2, np.dot(at, at))
                    if -tol <= dot <= length2 + tol:
                        limit = t
    return min(1.0, .9 * limit) if limit < 1.0 else 1.0


@njit(cache=False)
def _barrier(uv, boundary, distance, weight, need_hessian):
    gradient = np.zeros_like(uv)
    rows, cols, values = [], [], []
    energy = 0.0
    for i in range(len(boundary)):
        p = boundary[i]
        for j in range(len(boundary)):
            a, b = boundary[j], boundary[(j + 1) % len(boundary)]
            if p == a or p == b:
                continue
            edge = uv[b] - uv[a]
            length2 = np.dot(edge, edge)
            if length2 == 0:
                return math.inf, gradient, rows, cols, values
            t = min(1.0, max(0.0, np.dot(uv[p] - uv[a], edge) / length2))
            delta = uv[p] - (uv[a] + t * edge)
            d = np.linalg.norm(delta)
            if d >= distance:
                continue
            if d <= 0:
                return math.inf, gradient, rows, cols, values
            s = d / distance
            log_s = math.log(s)
            energy -= weight * (s - 1) ** 2 * log_s
            derivative = weight * (-2 * (s - 1) * log_s - (s - 1) ** 2 / s) / distance
            second = weight * (-2 * log_s - 4 * (s - 1) / s + (s - 1) ** 2 / (s * s)) / distance ** 2
            ids = (p, a, b)
            coeff = (1.0, t - 1.0, -t)
            normal = delta / d
            for k in range(3):
                gradient[ids[k]] += derivative * coeff[k] * normal
            if need_hessian:
                # PSD Gauss-Newton approximation of the distance barrier.
                for k in range(6):
                    for l in range(6):
                        rows.append(2 * ids[k // 2] + k % 2)
                        cols.append(2 * ids[l // 2] + l % 2)
                        values.append(second * coeff[k // 2] * coeff[l // 2] * normal[k % 2] * normal[l % 2])
    return energy, gradient, rows, cols, values


def _sd(uv, F, G, area, need_hessian=False):
    J = np.einsum('mki,mkj->mij', uv[F], G).reshape(-1, 4)
    a, b, c, d = J.T
    det = a * d - b * c
    if np.any(det <= 0) or not np.isfinite(det).all():
        return math.inf, None, None
    norm2 = np.einsum('mi,mi->m', J, J)
    inv = 1. / det
    cofactor = np.column_stack((d, -c, -b, a))
    energy = np.dot(area, norm2 * (1 + inv ** 2))
    gradient_j = 2 * (1 + inv ** 2)[:, None] * J - (2 * norm2 * inv ** 3)[:, None] * cofactor
    gradient_local = np.einsum('mij,mkj->mki', gradient_j.reshape(-1, 2, 2), G) * area[:, None, None]
    gradient = np.zeros_like(uv)
    np.add.at(gradient, F.ravel(), gradient_local.reshape(-1, 2))
    if not need_hessian:
        return float(energy), gradient, None
    K = np.array([[0., 0., 0., 1.], [0., 0., -1., 0.],
                  [0., -1., 0., 0.], [1., 0., 0., 0.]])
    outer = np.einsum('mi,mj->mij', J, cofactor)
    H = (2 * (1 + inv ** 2)[:, None, None] * np.eye(4)
         - 4 * inv[:, None, None] ** 3 * (outer + outer.transpose(0, 2, 1))
         + (6 * norm2 * inv ** 4)[:, None, None] * np.einsum('mi,mj->mij', cofactor, cofactor)
         - (2 * norm2 * inv ** 3)[:, None, None] * K)
    eigenvalues, eigenvectors = np.linalg.eigh(H)
    H = np.einsum('mik,mk,mjk->mij', eigenvectors, np.maximum(eigenvalues, 1e-8), eigenvectors)
    stencil = np.zeros((len(F), 4, 6))
    stencil[:, 0, 0::2], stencil[:, 1, 0::2] = G[:, :, 0], G[:, :, 1]
    stencil[:, 2, 1::2], stencil[:, 3, 1::2] = G[:, :, 0], G[:, :, 1]
    local = np.einsum('mki,mkl,mlj->mij', stencil, H, stencil) * area[:, None, None]
    dofs = (2 * F[:, :, None] + np.arange(2)).reshape(-1, 6)
    rows = np.broadcast_to(dofs[:, :, None], local.shape).ravel()
    cols = np.broadcast_to(dofs[:, None, :], local.shape).ravel()
    matrix = sparse.coo_matrix((local.ravel(), (rows, cols)), shape=(uv.size, uv.size)).tocsc()
    return float(energy), gradient, matrix


def relax(V, F, uv0=None, iterations=200):
    """Return a locally optimized injective UV and measured report for one disk.

    An injective uv0 is used directly after energy-optimal uniform scaling.
    An overlapping, flipped, or touching start is replaced by a convex Tutte
    embedding. No topology, source geometry, or seam is changed. The returned
    coordinates use source metre units, not packed texture coordinates.
    """
    started = time.perf_counter()
    V = np.array(V, dtype=np.float64, copy=True)
    raw_f = np.asarray(F)
    if (V.ndim != 2 or V.shape[1] != 3 or not np.isfinite(V).all()
            or len(V) < 3 or raw_f.ndim != 2 or raw_f.shape[1] != 3 or not len(raw_f)):
        raise ValueError('expected finite V (n,3) and nonempty F (m,3)')
    if not np.issubdtype(raw_f.dtype, np.integer):
        raise ValueError('F must have integer dtype')
    F = np.array(F, dtype=np.int64, copy=True)
    if np.any(F < 0) or np.any(F >= len(V)):
        raise ValueError('face index outside V')
    if not isinstance(iterations, (int, np.integer)) or iterations < 0:
        raise ValueError('iterations must be a nonnegative integer')
    boundary, edges = _disk_boundary(V, F)
    _, source_area = _rest_data(V, F)
    scale = math.sqrt(source_area.sum())
    Vn = (V - V.mean(axis=0)) / scale
    G, area = _rest_data(Vn, F)
    initialization = 'tutte'
    uv = None
    initial_report = None
    if uv0 is not None:
        given = np.array(uv0, dtype=float, copy=True)
        initial_report = measure(V, F, given)
        if not any(initial_report[k] for k in ('flips', 'zero_area', 'overlap_pairs')):
            candidate = (given - given.mean(axis=0)) / scale
            b_energy = _barrier(candidate, boundary, 1.0, 1.0, False)[0]
            if math.isfinite(b_energy):
                uv, initialization = candidate, 'uv0'
    if uv is None:
        uv = _tutte(Vn, F, boundary, edges)
    J = np.einsum('mki,mkj->mij', uv[F], G)
    s = np.linalg.svd(J, compute_uv=False)
    if np.any(s[:, 1] <= 0):
        raise ValueError('Tutte initialization is numerically degenerate')
    uv *= (np.sum(area[:, None] / s ** 2) / np.sum(area[:, None] * s ** 2)) ** .25
    check = measure(Vn, F, uv)
    if any(check[k] for k in ('flips', 'zero_area', 'overlap_pairs')):
        raise ValueError('could not construct a verified injective disk embedding')
    distance = .2 * float(np.median(np.linalg.norm(Vn[np.roll(boundary, -1)] - Vn[boundary], axis=1)))
    weight = 1e-4 / len(boundary)
    history = []
    status = 'iteration_limit'
    for iteration in range(iterations):
        e_sd, gradient, H = _sd(uv, F, G, area, True)
        e_b, g_b, rows, cols, vals = _barrier(uv, boundary, distance, weight, True)
        energy = e_sd + e_b
        if not math.isfinite(energy):
            raise RuntimeError('nonfinite energy at accepted iterate')
        gradient += g_b
        if vals:
            H += sparse.coo_matrix((vals, (rows, cols)), shape=H.shape).tocsc()
        damping = max(float(np.mean(H.diagonal())) * 1e-9, 1e-10)
        H += sparse.eye(uv.size, format='csc') * damping
        direction = spsolve(H, -gradient.ravel()).reshape(-1, 2)
        direction -= direction.mean(axis=0)
        slope = float(np.sum(gradient * direction))
        if not np.isfinite(direction).all() or slope >= 0:
            status = 'stationary' if np.linalg.norm(gradient) < 1e-7 else 'linear_solve_failed'
            break
        step = _step_limit(uv, direction, F, boundary)
        accepted = False
        for _ in range(50):
            trial = uv + step * direction
            trial_sd = _sd(trial, F, G, area)[0]
            trial_b = _barrier(trial, boundary, distance, weight, False)[0]
            trial_energy = trial_sd + trial_b
            if math.isfinite(trial_energy) and trial_energy <= energy + 1e-4 * step * slope:
                accepted = True
                break
            step *= .5
        if not accepted:
            status = 'line_search_stalled'
            break
        uv = trial - trial.mean(axis=0)
        history.append({'iteration': iteration + 1, 'energy': float(trial_energy),
                        'symmetric_dirichlet': float(trial_sd), 'step': float(step)})
        if np.max(np.abs(step * direction)) < 1e-10 and abs(energy - trial_energy) < 1e-11:
            status = 'converged'
            break
    uv *= scale
    report = measure(V, F, uv)
    if any(report[k] for k in ('flips', 'zero_area', 'overlap_pairs')):
        raise RuntimeError('final injectivity validation failed')
    report.update({'seconds': float(time.perf_counter() - started),
                   'iterations': len(history), 'status': status, 'initialization': initialization,
                   'input_metrics': initial_report, 'history': history,
                   'method': 'symmetric_dirichlet_boundary_barrier_projected_newton',
                   'distortion_gate_pass': bool(report['sigma_ratio']['p95'] <= 2.0)})
    return uv, report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--in', dest='input', required=True, type=Path)
    parser.add_argument('--out', dest='output', required=True, type=Path)
    parser.add_argument('--iterations', type=int, default=200)
    args = parser.parse_args(argv)
    if args.input.resolve() == args.output.resolve():
        parser.error('input and output must differ')
    with np.load(args.input, allow_pickle=False) as data:
        payload = {k: data[k] for k in data.files}
    uv, report = relax(payload['V'], payload['F'], payload.get('uv'), args.iterations)
    payload['uv'] = uv
    payload['report_json'] = np.asarray(json.dumps(report, allow_nan=False))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('wb') as stream:
        np.savez_compressed(stream, **payload)
    print(json.dumps({k: v for k, v in report.items() if k != 'history'}, allow_nan=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
