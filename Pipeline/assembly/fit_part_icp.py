"""Fit a replacement part (e.g. a new Meshy skull) onto the part it replaces in a fused base mesh: similarity
transform (scale, rotation, translation) by vault-sphere initialisation + trimmed symmetric ICP. System Python
(numpy/scipy); the meshes come from `Pipeline/archive/blender/assembly/swap_fused_part.py dump`.

  python Pipeline/assembly/fit_part_icp.py --base base_mesh.npz --part part_mesh.npz --out fit.npz
      --params '{"base_box": [[-0.12, -1, 1.575], [0.12, 1, 9]], "cap": 0.07, "icp_zmin": 1.64}'

params:
  base_box   world box selecting the old part inside the base (the old skull: above the neck, inside the shoulders)
  cap        height (m) of the top cap used for the sphere fit of both vaults (initial scale and position)
  icp_zmin   only points above this world height drive the ICP (cranium + upper face: the jaw and the neck of the
             two parts differ in design and must not pull the fit)
  scale      true: similarity (fits size too); false: rigid after the sphere scale
  iterations, trim (fraction of nearest pairs kept each way, 0.85)
Both parts must use the same orientation convention (front -Y, up +Z after the glTF import). The result is printed
(scale, Euler XYZ in degrees, translation, RMS both ways) and saved as s, R, t: world = s * R @ part + t.
00-Corpo v2: s 0.1152, pitch 7.4 deg, RMS 3.0 mm part->base and 4.9 mm base->part over the cranium.
"""
import argparse
import json

import numpy as np
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation


def sphere_fit(p):
    A = np.c_[2 * p, np.ones(len(p))]
    x = np.linalg.lstsq(A, (p ** 2).sum(1), rcond=None)[0]
    c = x[:3]
    return c, float(np.sqrt(x[3] + c @ c))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", required=True)
    ap.add_argument("--part", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--params", required=True, help="JSON string or path to a JSON file")
    a = ap.parse_args()
    P = json.loads(open(a.params, encoding="utf-8").read() if a.params.endswith(".json") else a.params)
    base = np.load(a.base)["co"].astype(float)
    part = np.load(a.part)["co"].astype(float)
    lo, hi = np.asarray(P["base_box"][0], float), np.asarray(P["base_box"][1], float)
    O = base[np.all((base >= lo) & (base <= hi), 1)]
    cap = float(P.get("cap", 0.07))
    co_, ro = sphere_fit(O[O[:, 2] > O[:, 2].max() - cap])
    top, height = part[:, 2].max(), np.ptp(part[:, 2])
    c0, r0 = sphere_fit(part[part[:, 2] > top - 0.18 * height])          # rough vault in the part's own units
    cn, rn = sphere_fit(part[part[:, 2] > top - cap / ro * r0])           # same angular cap as the base
    s = ro / rn
    t = co_ - s * cn
    R = np.eye(3)
    zmin = float(P.get("icp_zmin", -1e9))
    rng = np.random.default_rng(int(P.get("seed", 0)))
    Ob = O[O[:, 2] > zmin]
    Ob = Ob[rng.choice(len(Ob), min(40000, len(Ob)), replace=False)]
    Np = part[rng.choice(len(part), min(120000, len(part)), replace=False)]
    to = cKDTree(Ob)
    trim = float(P.get("trim", 0.85))
    for it in range(int(P.get("iterations", 40))):
        X = s * Np @ R.T + t
        m = X[:, 2] > zmin
        Xm, Nm = X[m], Np[m]
        d1, i1 = to.query(Xm)
        d2, i2 = cKDTree(Xm).query(Ob)
        k1, k2 = d1 < np.quantile(d1, trim), d2 < np.quantile(d2, trim)
        src = np.r_[Nm[k1], Nm[i2[k2]]]
        dst = np.r_[Ob[i1[k1]], Ob[k2]]
        ms, md = src.mean(0), dst.mean(0)
        xs, xd = src - ms, dst - md
        U, S, Vt = np.linalg.svd(xd.T @ xs / len(src))
        D = np.eye(3)
        D[2, 2] = np.sign(np.linalg.det(U @ Vt))
        R = U @ D @ Vt
        if P.get("scale", True):
            s = float(np.trace(np.diag(S) @ D) / (xs ** 2).sum(1).mean())
        t = md - s * R @ ms
    rms = (round(float(np.sqrt((d1[k1] ** 2).mean())) * 1000, 2), round(float(np.sqrt((d2[k2] ** 2).mean())) * 1000, 2))
    np.savez(a.out, s=s, R=R, t=t)
    X = s * part @ R.T + t
    print("FIT_PART", json.dumps({"base_vault": [co_.round(4).tolist(), round(ro, 4)], "scale": round(s, 5),
                                  "euler_xyz_deg": Rotation.from_matrix(R).as_euler("xyz", degrees=True).round(2).tolist(),
                                  "t": t.round(4).tolist(), "rms_mm_part_to_base_base_to_part": rms,
                                  "placed_bbox": [X.min(0).round(3).tolist(), X.max(0).round(3).tolist()]}))


if __name__ == "__main__":
    main()
