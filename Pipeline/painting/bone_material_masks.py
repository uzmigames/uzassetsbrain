"""Material masks for aged bone (skeletons, bone props). Same 3D-per-texel idea as garment/book masks.

Every value comes from the 3D position and normal of each texel of the low (work/raster.npz written by
`garment_material_masks.py fields`), plus AO (work/ao.npy) and the ridge field from the baked normal
(work/ridge.npy), so patterns cross UV seams and do not depend on the UV layout.

  python bone_material_masks.py masks --work W --out W/masks --rules bone_rules.json

Rules JSON (metres, world space of the low as extracted):
  {"skull": {"centre": [x, y, z], "radius": r, "front": [0, -1, 0], "up": [0, 0, 1]},   # optional: painted sutures
                                                      # (omit when the high already has modelled sutures: M_gap finds them)
   "ao_deep": 0.45,                                   # AO below this -> M_deep (near black)
   "deep_regions": [{"centre": [x, y, z], "radius": r, "ao_deep": 0.7, "ao_floor": 0.3}],   # stronger cut in a sphere
   "regions": {"M_teeth": {"box": [[x0, y0, z0], [x1, y1, z1]], "soft": 0.002, "convex": true}},  # soft world boxes
   "relief_radius": 0.004, "seed": 0}
Masks (16-bit PNG, padded):
  M_cav       AO cavities (grime in recesses and joints)       M_groove   concave lines from the normal (sutures, gaps)
  M_deep      deep cavities (eye sockets, nasal, gaps), near black
  M_halo      soft dirt halo around cavities and grooves        M_edge     convex edges, broken (lighter worn bone)
  M_pores     fine dark pores ~0.5 mm                           M_speck    sparse larger dark specks
  M_cracks    thin branching hairline cracks                    M_stain    broad brown stains (warped fbm)
  M_yellow    low-frequency yellowing between bones             M_dust     dust on upward-facing surfaces
  M_sutures   jagged skull sutures (coronal, sagittal, lambdoid) when "skull" is given
  M_gap/M_bump  fine local relief of the HIGH (teeth gaps, cracks / small bumps) when --high-features is given
  <regions>   any named soft box from "regions" (e.g. M_teeth: lighter enamel on convex texels of the teeth band)
Calibrate on the piece: print AO per (z, x) cell over the face to place deep_regions and the teeth box (00-Corpo v2:
sockets 1.68-1.70 AO 0.14-0.4, nasal 1.65-1.67, teeth 1.606-1.645 at the 1.80 m character scale).
"""
import argparse
import json
import runpy
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

G = runpy.run_path(str(Path(__file__).with_name("garment_material_masks.py")), run_name="lib")
sstep, fbm, vnoise = G["sstep"], G["fbm"], G["vnoise"]


def cmd_masks(a):
    work, out = Path(a.work), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rz = np.load(work / "raster.npz")
    valid = rz["tri_id"] >= 0
    R = valid.shape[0]
    P = rz["P"][valid].astype(np.float64)
    N = rz["N"][valid].astype(np.float64)
    N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-12
    x, y, z = P.T
    ridge = np.load(work / "ridge.npy")[valid].astype(np.float64)
    ao = np.load(work / "ao.npy").astype(np.float32)
    ao = ndi.zoom(ao, R / ao.shape[0], order=1)[valid]
    rules = json.loads(Path(a.rules).read_text(encoding="utf-8")) if a.rules else {}
    pad = ndi.distance_transform_edt(~valid, return_distances=False, return_indices=True)

    def tex(v):
        t = np.zeros((R, R), np.float32)
        t[valid] = v
        return t

    def soft(v, s):
        return ndi.gaussian_filter(tex(v)[pad[0], pad[1]], s)[valid]

    written = {}

    def save(n, v):
        t = tex(np.clip(v, 0, 1))[pad[0], pad[1]]
        Image.fromarray((t[::-1] * 65535 + 0.5).astype(np.uint16)).save(out / (n + ".png"))
        written[n] = round(float(np.mean(v)), 4)

    warp = np.stack([fbm(P, 30.0, 2, 900 + k) for k in range(3)], 1) - 0.5
    cav = sstep(float(rules.get("ao_open", 0.8)), float(rules.get("ao_closed", 0.35)), ao)
    groove = sstep(0.025, 0.1, -ridge)
    save("M_cav", cav)
    deep = sstep(float(rules.get("ao_deep", 0.3)), 0.08, ao)                  # eye sockets, nasal cavity, gaps: near black
    for r_ in rules.get("deep_regions", []):          # stronger AO cut inside a sphere (e.g. sockets that are shallow in AO)
        w = sstep(1.0, 0.7, np.linalg.norm(P - np.asarray(r_["centre"], float), axis=1) / float(r_["radius"]))
        deep = np.maximum(deep, w * sstep(float(r_["ao_deep"]), float(r_.get("ao_floor", 0.25)), ao))
    save("M_deep", deep)
    for name, r_ in rules.get("regions", {}).items():  # soft boxes in world space, optionally convex texels only (teeth)
        lo_, hi_ = np.asarray(r_["box"][0], float), np.asarray(r_["box"][1], float); sft = float(r_.get("soft", 0.002))
        m = np.prod([sstep(lo_[k] - sft, lo_[k] + sft, P[:, k]) * sstep(hi_[k] + sft, hi_[k] - sft, P[:, k]) for k in range(3)], axis=0)
        if r_.get("convex"):
            m = m * sstep(-0.03, 0.02, ridge) * sstep(0.35, 0.6, ao)
        save(name, m)
    save("M_groove", groove * (0.6 + 0.4 * fbm(P, 90.0, 2, 901)))
    save("M_halo", np.clip(soft(np.maximum(groove, cav * cav), 6.0) * 1.3, 0, 1))
    save("M_edge", sstep(0.03, 0.1, ridge) * sstep(0.4, 0.6, fbm(P, 140.0, 3, 902)))
    save("M_pores", sstep(0.76, 0.88, vnoise(P, 1700.0, 903)) * sstep(0.5, 0.7, fbm(P, 45.0, 3, 904)))
    save("M_speck", sstep(0.78, 0.88, vnoise(P, 500.0, 905)) * sstep(0.4, 0.6, fbm(P, 25.0, 2, 906)))
    lines = 1 - np.abs(2 * fbm(P + warp * 0.004, 220.0, 3, 907) - 1)
    save("M_cracks", sstep(0.955, 0.99, lines) * sstep(0.5, 0.68, fbm(P, 20.0, 3, 908)))
    save("M_stain", sstep(0.52, 0.75, fbm(P + warp * 0.02, 12.0, 4, 909)) * (0.6 + 0.4 * fbm(P, 80.0, 2, 910)))
    save("M_yellow", sstep(0.35, 0.7, fbm(P, 3.0, 3, 911)))
    save("M_dust", sstep(0.35, 0.8, N[:, 2]) * sstep(0.4, 0.65, fbm(P, 40.0, 3, 912)))
    hf = Path(a.high_features) if getattr(a, "high_features", None) else None
    if hf and hf.exists():                           # fine cavities from the HIGH's real relief (teeth gaps, sutures, cracks)
        from scipy.spatial import cKDTree
        h = np.load(hf)
        co, rel = h["co"].astype(np.float64), h["relief"].astype(np.float64)
        tree = cKDTree(co)
        # local mean of the relief within relief_radius, from a sparse random support (kNN in chunks): bounded memory
        # on dense highs (a ball query over every vertex of a 650k-vertex high does not fit in memory)
        rr = float(rules.get("relief_radius", 0.004))
        sup = np.random.default_rng(int(rules.get("seed", 0))).choice(len(co), min(len(co), 60000), replace=False)
        ts = cKDTree(co[sup])
        local = np.empty(len(co))
        for s in range(0, len(co), 100000):
            dd, ii = ts.query(co[s:s + 100000], k=64, distance_upper_bound=rr)
            ok = np.isfinite(dd)
            vals = np.where(ok, rel[sup][np.minimum(ii, len(sup) - 1)], 0.0)
            n = ok.sum(1)
            local[s:s + 100000] = np.where(n > 0, vals.sum(1) / np.maximum(n, 1), rel[s:s + 100000])
        hp = rel - local                                # local relief: negative in narrow gaps only
        d, idx = tree.query(P, k=4)
        w = 1.0 / (d + 1e-5)
        hp_t = (hp[idx] * w).sum(1) / w.sum(1)
        save("M_gap", sstep(0.0003, 0.0012, -hp_t))
        save("M_bump", sstep(0.0004, 0.0015, hp_t))
    if "skull" in rules:
        s = rules["skull"]
        c, r = np.asarray(s["centre"], float), float(s["radius"])
        fw = np.asarray(s.get("front", [0, -1, 0]), float)
        up = np.asarray(s.get("up", [0, 0, 1]), float)
        side = np.cross(fw, up)
        q = P - c
        u, v, w = q @ side, q @ fw, q @ up                    # side, front, up in the skull frame
        inside = (np.linalg.norm(q, axis=1) < r * 1.15) & (w > -0.15 * r)
        jag = lambda t, seed: 0.0012 * np.sin(t * 2 * np.pi / 0.004) + 0.0015 * (fbm(P, 400.0, 2, seed) - 0.5)
        width = float(s.get("suture_width", 0.0009))
        cor = np.abs(v - 0.28 * r - jag(u, 913))              # coronal: across the top, ear to ear, a third from the front
        sag = np.abs(u - jag(v, 914))                         # sagittal: midline, from coronal to the back
        lam = np.abs(w - (0.25 * r - 0.9 * np.abs(u)) - jag(u, 915))   # lambdoid: inverted V at the back
        sut = np.zeros(len(P))
        sut = np.maximum(sut, (cor < width) * (w > 0.1 * r))
        sut = np.maximum(sut, (sag < width) * (w > 0.35 * r) * (v < 0.28 * r) * (v > -0.6 * r))
        sut = np.maximum(sut, (lam < width) * (v < -0.45 * r) * (w > -0.1 * r))
        save("M_sutures", sut * inside * sstep(0.25, 0.4, fbm(P, 150.0, 2, 916)))
    print("BONE_MASKS_DONE", json.dumps(written))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)
    m = sub.add_parser("masks")
    m.add_argument("--work", required=True)
    m.add_argument("--out", required=True)
    m.add_argument("--rules")
    m.add_argument("--high-features", help="high_feat.npz from garment_blender_io.py highrelief: fine gaps (M_gap) and bumps (M_bump)")
    a = p.parse_args()
    {"masks": cmd_masks}[a.command](a)


if __name__ == "__main__":
    main()
