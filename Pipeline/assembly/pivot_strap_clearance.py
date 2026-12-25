"""Clear a flexible strap (shoulder-pad arm strap, buckle loop) of the body and garments after the rigid shell of the
piece was seated with fit_rigid_clearance.py. System Python (numpy/scipy).

  python Pipeline/assembly/pivot_strap_clearance.py --piece piece_fitted.npz --mask strap_mask.npy
      --body body.npz,tunic.npz --out piece_cleared.npz --params '{"target_modes": ["closed", "sheet"]}'

piece_fitted.npz: V, F of the whole piece in world space, already placed (rigid fit applied). strap_mask.npy: bool per
vertex, True on the strap (loop, buckle, keepers). The strap is attached to the shell where masked vertices touch
unmasked ones; those attachment vertices are split in two groups (2-means) and the line through their centres is the
hinge, as a real strap pivots on its rivets.
  1. Pivot: every strap vertex turns about the hinge by angle * w, w = smoothstep(distance to the attachments / blend),
     so the strap swings as one piece and bends only next to the rivets (no tearing, the iron shell is not touched).
     The angle is searched in [-max_angle, max_angle] (coarse step, then refined) for the smallest clearance penalty,
     sum of max(0, clearance - d)^2 over strap vertices (d: signed to closed targets, unsigned to sheets).
  2. Residual push: the deficit vectors (outward target normal x deficit, capped at max_step) of the vertices closer
     than the clearance are splatted on a grid and blurred into a smooth spatial field that moves every strap vertex
     (scaled by w, fixed at the attachments, total capped at max_total); repeated until clear.
Prints the angle, the clearance statistics before/after and the largest displacement. Writes V (all vertices; the
shell is unchanged) and F. Verify in Blender (BVH overlap) and look at it: a strap that needs a large push in step 2
was routed badly by the pivot and must be checked against the reference.
params: clearance (0.0035), target_modes ("sheet": unsigned distance, and "under" when a ray straight up hits the
sheet within lift_depth: such vertices count as negative and are pushed up), blend (0.025 m), max_angle (150 deg;
0 = push only), coarse_step (3 deg), push_iterations (40), max_step (0.003 m per push iteration), field_cell
(0.004 m), field_sigma (0.012 m), max_total (0.09 m), lift_depth (0.06 m).
A mask covering the whole mesh has no attachments: no hinge, w = 1, push only (small clearance repair of a low).
Limits measured on the shoulder pads 19/20 (fused Meshy highs, 07-08/10/2026):
  - a whole leather cap must not be pivoted (the search turned the 19 cap -154 deg); the pivot is for a strap loop
    hanging on two rivets;
  - pushes of more than ~2 cm on the fused Meshy leather shredded or spiked it (mesh-smoothed, spatial and vertical
    variants all failed); the shoulder-pad high stayed rigid and the strap route went to a manual pass. Use the push
    for small repairs (e.g. <= 4 mm on a low: max_total 0.004, max_step 0.001) or on a clean strap mesh.
"""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

sys.path.insert(0, str(Path(__file__).parent))
from fit_rigid_clearance import Body, stats, up_hit  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--piece", required=True)
    ap.add_argument("--mask", required=True)
    ap.add_argument("--body", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--params", default="{}")
    a = ap.parse_args()
    prm = json.loads(open(a.params).read()) if a.params.endswith(".json") else json.loads(a.params)
    clear = prm.get("clearance", 0.0035)
    blend = prm.get("blend", 0.025)
    d = np.load(a.piece)
    V, F = d["V"].astype(float), d["F"].astype(np.int64)
    strap = np.load(a.mask)
    S = V[strap]
    paths = a.body.split(",")
    modes = prm.get("target_modes", ["closed"] * len(paths))
    lo, hi = V.min(0) - 0.15, V.max(0) + 0.15
    targets = [(Body(np.load(pth)["V"].astype(float), np.load(pth)["F"], lo, hi), m) for pth, m in zip(paths, modes)]
    # Sheets (open garment shells, inconsistent normals): distance is unsigned, and a vertex counts as UNDER the
    # garment (negative) when a ray straight up (+Z) hits the sheet within lift_depth; it is then pushed up. Orienting
    # the sheet normals away from the body gave false "70 mm under" readings at the collar/armholes and folds (19/20).
    lift_depth = prm.get("lift_depth", 0.06)
    sheet_tris = {}
    for i, (t, m) in enumerate(targets):
        if m == "sheet":
            sheet_tris[i] = t.tri

    def dist(q):
        out, under = None, np.zeros(len(q), bool)
        for i, (t, mode) in enumerate(targets):
            x = t.signed(q, near=0.03)
            if mode == "sheet":
                x = np.abs(x)
                hz = up_hit(sheet_tris[i], q, lift_depth)
                u = np.isfinite(hz)
                x = np.where(u, -hz, x)
                under |= u
            out = x if out is None else np.minimum(out, x)
        dist.under = under
        return out

    def normal(q):
        """Push direction: +Z under a sheet, radial off a sheet, outward normal of a closed target."""
        best, nrm = np.full(len(q), np.inf), np.zeros_like(q)
        for i, (t, mode) in enumerate(targets):
            dd, si = t.samples.query(q, k=1)
            if mode == "sheet":
                r = q - t.samples.data[si]
                n = r / np.maximum(np.linalg.norm(r, axis=1, keepdims=True), 1e-9)
            else:
                n = t.sample_n[si]
            better = dd < best
            best[better], nrm[better] = dd[better], n[better]
        dist(q)
        nrm[dist.under] = [0.0, 0.0, 1.0]
        return nrm

    # attachments: strap vertices sharing an edge with the shell
    e = np.r_[F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]
    cross = strap[e[:, 0]] != strap[e[:, 1]]
    att_idx = np.unique(np.where(strap[e[cross, 0]], e[cross, 0], e[cross, 1]))
    if len(att_idx):
        A = V[att_idx]
        c0, c1 = A[np.argmin(A[:, 0])], A[np.argmax(A[:, 0])]
        for _ in range(20):                      # 2-means
            lab = np.linalg.norm(A - c0, axis=1) > np.linalg.norm(A - c1, axis=1)
            c0, c1 = A[~lab].mean(0), A[lab].mean(0)
        axis = (c1 - c0) / np.linalg.norm(c1 - c0)
        r = cKDTree(A).query(S)[0]
        t = np.clip(r / blend, 0, 1)
        w = t * t * (3 - 2 * t)
    else:                                        # whole mesh masked (e.g. small clearance repair of a low): no hinge
        c0 = c1 = S.mean(0)
        axis = np.array([1.0, 0, 0])
        w = np.ones(len(S))
        prm["max_angle"] = 0.0

    def pivot(angle):
        R = Rotation.from_rotvec(np.outer(np.radians(angle) * w, axis)).as_matrix()
        return np.einsum("nij,nj->ni", R, S - c0) + c0

    def cost(q):
        return float((np.maximum(0, clear - dist(q)) ** 2).sum())

    before = stats(dist(S))
    max_a, step = prm.get("max_angle", 150.0), prm.get("coarse_step", 3.0)
    angles = np.arange(-max_a, max_a + 1e-9, step)
    costs = [cost(pivot(x)) for x in angles]
    best = angles[int(np.argmin(costs))]
    for s in (step / 3, step / 9):
        cand = np.clip(best + np.arange(-3, 4) * s, -max_a, max_a)
        best = cand[int(np.argmin([cost(pivot(x)) for x in cand]))]
    Q = pivot(best)
    after_pivot = stats(dist(Q))

    from scipy.ndimage import gaussian_filter

    # Residual push by a smoothed SPATIAL field (skill character-assembly: "smoothed field"): the deficit vectors of
    # the violating vertices are splatted on a grid, blurred (Gaussian, field_sigma) and read back at every strap
    # vertex, so both sides of a leather shell move together and keep their thickness. Smoothing over the mesh graph
    # moved the inner side of the 19 cap more than the outer one (they meet only at the rims) and ran away (228 mm).
    cell, sig = prm.get("field_cell", 0.004), prm.get("field_sigma", 0.012)
    max_total = prm.get("max_total", 0.09)
    fixed = w < 1e-3
    disp_total = np.zeros_like(Q)
    g0 = Q.min(0) - 4 * sig
    shape = np.ceil((Q.max(0) + 4 * sig - g0) / cell).astype(int) + 1
    for _ in range(prm.get("push_iterations", 40)):
        dd = dist(Q)
        deficit = np.maximum(0, clear * 1.15 - dd)
        bad = deficit > 0
        if not bad.any():
            break
        u = normal(Q[bad]) * np.minimum(deficit[bad], prm.get("max_step", 0.003))[:, None]
        ijk = np.clip(np.floor((Q[bad] - g0) / cell).astype(int), 0, shape - 1)
        acc = np.zeros(tuple(shape) + (3,))
        cnt = np.zeros(tuple(shape))
        for k in range(3):
            np.add.at(acc[..., k], (ijk[:, 0], ijk[:, 1], ijk[:, 2]), u[:, k])
        np.add.at(cnt, (ijk[:, 0], ijk[:, 1], ijk[:, 2]), 1)
        sg = sig / cell
        cb = gaussian_filter(cnt, sg)
        peak = gaussian_filter(np.pad(np.ones((1, 1, 1)), 4 * int(np.ceil(sg))), sg).max()
        field = np.stack([gaussian_filter(acc[..., k], sg) for k in range(3)], -1) / np.maximum(cb, peak)[..., None]
        q = np.clip(np.floor((Q - g0) / cell).astype(int), 0, shape - 1)
        disp = field[q[:, 0], q[:, 1], q[:, 2]] * w[:, None]
        disp[fixed] = 0
        room = np.maximum(0, max_total - np.linalg.norm(disp_total, axis=1))
        n = np.linalg.norm(disp, axis=1)
        disp *= np.minimum(1, room / np.maximum(n, 1e-12))[:, None]
        Q = Q + disp
        disp_total += disp
    after = stats(dist(Q))
    out = V.copy()
    out[strap] = Q
    np.savez(a.out, V=out.astype(np.float32), F=d["F"])
    res = {"hinge": [c0.round(4).tolist(), c1.round(4).tolist()], "pivot_deg": round(float(best), 2),
           "before": before, "after_pivot": after_pivot, "after": after,
           "push_max_mm": round(float(np.linalg.norm(disp_total, axis=1).max() * 1000), 2),
           "strap_vertices": int(strap.sum()), "attachment_vertices": int(len(att_idx))}
    Path(a.out).with_suffix(".json").write_text(json.dumps(res, indent=1))
    print("STRAP_CLEAR", json.dumps(res))


if __name__ == "__main__":
    main()
