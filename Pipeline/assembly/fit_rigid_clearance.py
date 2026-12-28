"""Seat a rigid piece (shoulder pad, bracer, any armour shell) on the body with a minimum clearance: rigid transform
(rotation about the piece centroid + translation, optionally a uniform scale) found by minimising a clearance penalty plus "gravity". System
Python (numpy/scipy); the meshes come from `Pipeline/archive/blender/uv/uv_xatlas_apply.py export` (world-space triangles V, F).

  python Pipeline/assembly/fit_rigid_clearance.py --body body.npz[,tunic.npz] --piece piece.npz --out fit.json
      --params '{"clearance": 0.0035, "gravity": [0, 0, -1], "max_rot_deg": 12}'

Objective (lengths in mm, angles in degrees):
  sum over piece vertices of max(0, clearance - d)^2          d = signed distance to the body (negative = inside)
  + w_gravity * (translation . gravity)                       pulls the piece down/in until it rests on the body
  + w_rot * |rotation|^2                                      keeps the design orientation of the initial pose
The penalty pushes the piece out of the body; the gravity term lets it settle back until the shell rests at about the
clearance distance (contact) on the bones it meets. Straps that loop around a limb are handled like any other part
of the piece: the loop keeps the limb inside it. The signed distance is exact point-triangle distance over the body
triangles near the piece (sign from the closest triangle's normal), so verify the result in Blender anyway with a BVH
overlap test (exact triangle intersections) and signed distances: this tool reports its own numbers, not a proof.

params:
  clearance      target minimum distance (m), default 0.0035
  gravity        direction the piece settles in (world), default [0, 0, -1]
  w_gravity      default 1.0 (per mm); w_rot default 0.5 (per deg^2)
  max_rot_deg    bound for each rotation-vector component, default 12
  max_move       bound for each translation component (m), default 0.06
  scale_range    [lo, hi] enables a uniform scale about the centroid (default [1, 1]: rigid)
  target_box     {"min": [x, y, z], "max": [x, y, z]} (null entries skipped): extents measured on the character
                 references; adds w_box * (extent - target)^2 in mm^2 (w_box default 1). Use w_gravity 0 with it.
  target_modes   one per --body file: "closed" (signed distance, default) or "sheet" (unsigned: open garment)
  start_offset   [dx, dy, dz] (m) applied before the search (e.g. lift above a garment sheet); within max_move
  samples        piece vertices used (random, fixed seed), default 20000
  margin         body triangles within the piece bbox grown by this (m) are used, default 0.06
  step_mm, step_deg  initial compass-search steps (halved when no move improves), default 2 mm and 1 deg
  max_iterations default 600
Output JSON: delta (4x4, world: new = delta @ old), rotation_deg (Euler XYZ of the delta), translation_m, scale,
centre, bbox after, and the clearance statistics before/after on all piece vertices. To fit only the rigid shell of
a piece with flexible straps, pass an npz with the shell vertices only and clear the straps afterwards.
"""
import argparse
import json

import numpy as np
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation


def closest_on_triangles(p, a, b, c):
    """Closest points on triangles (a, b, c) to points p, all (n, 3) arrays (Ericson, Real-Time Collision Detection)."""
    ab, ac, ap = b - a, c - a, p - a
    d1, d2 = (ab * ap).sum(1), (ac * ap).sum(1)
    bp = p - b
    d3, d4 = (ab * bp).sum(1), (ac * bp).sum(1)
    cp = p - c
    d5, d6 = (ab * cp).sum(1), (ac * cp).sum(1)
    va = d3 * d6 - d5 * d4
    vb = d5 * d2 - d1 * d6
    vc = d1 * d4 - d3 * d2
    denom = np.where(np.abs(va + vb + vc) < 1e-30, 1e-30, va + vb + vc)
    v = vb / denom
    w = vc / denom
    out = a + ab * v[:, None] + ac * w[:, None]
    m = (va <= 0) & ((d4 - d3) >= 0) & ((d5 - d6) >= 0)
    t = (d4 - d3) / np.where((d4 - d3) + (d5 - d6) == 0, 1e-30, (d4 - d3) + (d5 - d6))
    out[m] = (b + (c - b) * t[:, None])[m]
    m2 = (vb <= 0) & (d2 >= 0) & (d6 <= 0)
    t = d2 / np.where(d2 - d6 == 0, 1e-30, d2 - d6)
    out[m2] = (a + ac * t[:, None])[m2]
    m3 = (vc <= 0) & (d1 >= 0) & (d3 <= 0)
    t = d1 / np.where(d1 - d3 == 0, 1e-30, d1 - d3)
    out[m3] = (a + ab * t[:, None])[m3]
    out[(d1 <= 0) & (d2 <= 0)] = a[(d1 <= 0) & (d2 <= 0)]
    out[(d3 >= 0) & (d4 <= d3)] = b[(d3 >= 0) & (d4 <= d3)]
    out[(d6 >= 0) & (d5 <= d6)] = c[(d6 >= 0) & (d5 <= d6)]
    return out


class Body:
    def __init__(self, V, F, lo, hi):
        tri = V[F]
        cen = tri.mean(1)
        keep = np.all((cen > lo) & (cen < hi), axis=1)
        self.tri = tri[keep]
        n = np.cross(self.tri[:, 1] - self.tri[:, 0], self.tri[:, 2] - self.tri[:, 0])
        self.n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-30)
        self.tree = cKDTree(self.tri.mean(1))
        # Dense surface samples (barycentric grid, spacing <= h): distance to them minus h bounds the true distance.
        self.h = 0.003
        pts, nrm, tid = [], [], []
        for k, (t, tn) in enumerate(zip(self.tri, self.n)):
            m = int(np.ceil(max(np.linalg.norm(t[1] - t[0]), np.linalg.norm(t[2] - t[0]),
                                np.linalg.norm(t[2] - t[1])) / self.h))
            i, j = np.meshgrid(np.arange(m + 1), np.arange(m + 1))
            keep = (i + j) <= m
            u, v = i[keep] / m, j[keep] / m
            pts.append(t[0] + np.outer(u, t[1] - t[0]) + np.outer(v, t[2] - t[0]))
            nrm.append(np.repeat(tn[None], len(u), 0))
            tid.append(np.full(len(u), k))
        _, first = np.unique(np.concatenate(pts).round(6), axis=0, return_index=True)
        self.samples = cKDTree(np.concatenate(pts)[first])
        self.sample_n = np.concatenate(nrm)[first]
        self.sample_tri = np.concatenate(tid)[first]

    def signed(self, p, k=12, near=0.015):
        """Exact signed distance for points whose lower bound (distance to the surface samples - spacing) is below
        `near`; farther points get that lower bound, signed by the nearest sample's normal."""
        ds, si = self.samples.query(p, k=1, distance_upper_bound=0.08)
        lb = np.minimum(ds, 1.0) - self.h
        out = lb.copy()
        # Far points still need a sign: a vertex 2 cm deep inside a thick bone is not "far" from contact. The
        # nearest sample's normal gives it (points beyond 8 cm of any sample are outside: no bone is that thick).
        far = (lb >= near) & np.isfinite(ds)
        out[far] *= np.sign(((p[far] - self.samples.data[si[far]]) * self.sample_n[si[far]]).sum(1) + 1e-12)
        m = lb < near
        if m.any():
            out[m] = self._exact(p[m], k)
        return out

    def _exact(self, p, k):
        # Candidate triangles from the nearest dense surface samples (each knows its triangle) plus the nearest
        # centroids. Centroids alone missed large triangles (body low: edges up to 15 cm on the scapula plate), so a
        # point next to the middle of a big triangle got the distance to a far small one.
        _, si = self.samples.query(p, k=min(k, self.samples.n))
        _, ci = self.tree.query(p, k=min(4, len(self.tri)))
        idx = np.c_[self.sample_tri[si], ci]
        best = np.full(len(p), np.inf)
        sign = np.ones(len(p))
        for j in range(idx.shape[1]):
            t = self.tri[idx[:, j]]
            q = closest_on_triangles(p, t[:, 0], t[:, 1], t[:, 2])
            d = np.linalg.norm(p - q, axis=1)
            better = d < best
            best[better] = d[better]
            s = np.sign(((p - q) * self.n[idx[:, j]]).sum(1))
            sign[better] = np.where(s == 0, 1, s)[better]
        return best * sign


def up_hit(tri, q, max_dist):
    """Distance along +Z from each point of q to the triangles tri (n, 3, 3); inf if no hit within max_dist.
    Moller-Trumbore with an xy bounding-box prefilter. Used for open garment sheets: a point is UNDER the garment when
    a ray straight up hits it (sheet normals are not consistent, so a signed distance is not reliable there)."""
    out = np.full(len(q), np.inf)
    lo2, hi2 = tri[:, :, :2].min(1), tri[:, :, :2].max(1)
    e1, e2 = tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]
    d = np.array([0.0, 0.0, 1.0])
    for s0 in range(0, len(q), 256):
        p = q[s0:s0 + 256]
        cand = np.argwhere(((p[:, None, :2] >= lo2[None]) & (p[:, None, :2] <= hi2[None])).all(2))
        if not len(cand):
            continue
        pi, ti = cand[:, 0], cand[:, 1]
        h = np.cross(d, e2[ti])
        det = (e1[ti] * h).sum(1)
        ok = np.abs(det) > 1e-14
        inv = np.where(ok, 1 / np.where(ok, det, 1), 0)
        sv = p[pi] - tri[ti, 0]
        u = (sv * h).sum(1) * inv
        qv = np.cross(sv, e1[ti])
        v = (d * qv).sum(1) * inv
        tt = (e2[ti] * qv).sum(1) * inv
        hit = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (tt > 0) & (tt < max_dist)
        if hit.any():
            np.minimum.at(out[s0:s0 + 256], pi[hit], tt[hit])
    return out


def stats(d):
    d = d * 1000
    return {"min_mm": round(float(d.min()), 2), "p1_mm": round(float(np.percentile(d, 1)), 2),
            "inside_verts": int((d < 0).sum()), "within_2mm": int((np.abs(d) < 2).sum()),
            "within_4mm": int((np.abs(d) < 4).sum())}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--body", required=True)
    ap.add_argument("--piece", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--params", default="{}", help="JSON string or path to a JSON file")
    a = ap.parse_args()
    prm = json.loads(open(a.params).read()) if a.params.endswith(".json") else json.loads(a.params)
    clear = prm.get("clearance", 0.0035)
    g = np.array(prm.get("gravity", [0, 0, -1]), float)
    g /= np.linalg.norm(g)
    wg, wr, wb = prm.get("w_gravity", 1.0), prm.get("w_rot", 0.5), prm.get("w_box", 1.0)
    max_rot, max_move = prm.get("max_rot_deg", 12.0), prm.get("max_move", 0.06)
    s_lo, s_hi = prm.get("scale_range", [1.0, 1.0])
    box = prm.get("target_box")
    p = np.load(a.piece)
    P_all = p["V"].astype(float)
    rng = np.random.default_rng(0)
    P = P_all[rng.choice(len(P_all), min(prm.get("samples", 20000), len(P_all)), replace=False)]
    margin = prm.get("margin", 0.06) + max_move
    paths = a.body.split(",")
    modes = prm.get("target_modes", ["closed"] * len(paths))
    targets = []
    for path, mode in zip(paths, modes):
        b = np.load(path)
        targets.append((Body(b["V"].astype(float), b["F"], P_all.min(0) - margin, P_all.max(0) + margin), mode))

    class Union:
        """Several targets: closed ones use the signed distance, sheets (an open garment shell whose normals are
        not consistent) the unsigned distance; the piece keeps the clearance from all of them. A sheet blocks the
        piece only if it starts on the right side: start above it (start_offset) and let the gravity settle it."""
        tri = sum(len(t.tri) for t, _ in targets)

        @staticmethod
        def signed(q, k=12, near=0.015):
            out = None
            for t, mode in targets:
                d = t.signed(q, k, near)
                d = np.abs(d) if mode == "sheet" else d
                out = d if out is None else np.minimum(out, d)
            return out
    body = Union
    c = P.mean(0)

    def matrix(x):
        return Rotation.from_rotvec(np.radians(x[:3])).as_matrix() * (1 + x[6] / 100)

    def place(x, pts):
        return (pts - c) @ matrix(x).T + c + x[3:6] / 1000.0

    def box_cost(q):
        if not box:
            return 0.0
        cost = 0.0
        for k in range(3):
            for bound, ext in ((box["min"][k], q[:, k].min()), (box["max"][k], q[:, k].max())):
                if bound is not None:
                    cost += ((ext - bound) * 1000) ** 2
        return wb * cost

    # Compass (pattern) search with small steps: a step never exceeds step_mm / step_deg / step_scale_pct, so the
    # piece cannot jump through a thin bone between two evaluations (Powell's line search did: a scapula plate ended
    # up inside the cap). The evaluated points are a random sample plus every vertex near the body, refreshed often.
    lim_lo = np.array([-max_rot] * 3 + [-max_move * 1000] * 3 + [(s_lo - 1) * 100])
    lim_hi = np.array([max_rot] * 3 + [max_move * 1000] * 3 + [(s_hi - 1) * 100])
    step = np.array([prm.get("step_deg", 1.0)] * 3 + [prm.get("step_mm", 2.0)] * 3 + [prm.get("step_scale_pct", 1.0)])
    min_step = step / 32
    active = [i for i in range(7) if lim_hi[i] > lim_lo[i]]
    x = np.zeros(7)
    x[3:6] = np.array(prm.get("start_offset", [0, 0, 0])) * 1000
    before = stats(body.signed(place(x, P_all)))   # at the start pose (start_offset included)

    def refresh(x):
        d = body.signed(place(x, P_all), near=0.02)
        return np.concatenate([P, P_all[d < 0.02]])

    def f(x):
        q = place(x, P_eval)
        d = body.signed(q) * 1000
        pen = np.maximum(0, clear * 1000 - d)
        return ((pen ** 2).sum() - wg * float(x[3:6] @ g) + wr * float(x[:3] @ x[:3])
                + box_cost(place(x, P) if box else q))

    it = 0
    P_eval = refresh(x)
    fx = f(x)
    for _ in range(4):                       # outer passes: stop only when every vertex agrees with the evaluated set
        while np.any(step[active] > min_step[active]) and it < prm.get("max_iterations", 600):
            it += 1
            if it % 5 == 0:                  # at most 5 moves between refreshes (<= 10 mm), inside the 20 mm band
                P_eval = refresh(x)
                fx = f(x)
            improved = False
            for i in active:
                for sgn in (1, -1):
                    y = x.copy()
                    y[i] = np.clip(y[i] + sgn * step[i], lim_lo[i], lim_hi[i])
                    fy = f(y)
                    if fy < fx - 1e-9:
                        x, fx, improved = y, fy, True
                        break
            if not improved:
                step = step / 2
        P_eval = refresh(x)
        f_full = f(x)
        if f_full <= fx + 1e-6:
            break
        fx, step = f_full, np.maximum(step, min_step * 8)
    M = matrix(x)
    D = np.eye(4)
    D[:3, :3] = M
    D[:3, 3] = c - M @ c + x[3:6] / 1000.0
    q_all = place(x, P_all)
    after = stats(body.signed(q_all))
    R = Rotation.from_rotvec(np.radians(x[:3])).as_matrix()
    res = {"delta": D.tolist(), "rotation_vector_deg": x[:3].round(3).tolist(),
           "rotation_deg_xyz": np.degrees(Rotation.from_matrix(R).as_euler("xyz")).round(3).tolist(),
           "translation_m": (x[3:6] / 1000).round(5).tolist(), "scale": round(1 + x[6] / 100, 5),
           "centre": c.round(5).tolist(), "params": prm, "objective": float(fx), "iterations": it,
           "bbox_after": [q_all.min(0).round(4).tolist(), q_all.max(0).round(4).tolist()],
           "before": before, "after": after, "body_triangles_used": body.tri}
    json.dump(res, open(a.out, "w"), indent=1)
    print("RIGID_FIT", json.dumps({k: res[k] for k in ("rotation_deg_xyz", "translation_m", "scale", "bbox_after",
                                                        "before", "after")}))


if __name__ == "__main__":
    main()
