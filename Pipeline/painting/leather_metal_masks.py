"""Material masks for leather goods with metal hardware (belts, straps, bracers, pauldron straps, pouches).

Same 3D-per-texel method as garment/book/bone masks: every value comes from the 3D position and normal of each texel
of the low (work/raster.npz from `garment_material_masks.py fields`), the AO baked from the high (work/ao.npy), the
ridge field of the baked normal (work/ridge.npy) and, optionally, the local relief of the HIGH (high_feat.npz from
`garment_blender_io.py highrelief`), so patterns cross UV seams and follow the real construction.

  python leather_metal_masks.py masks --work W --out W/masks [--rules rules.json] [--high-features high_feat.npz]

Leather/metal split: the extract's per-vertex attribute (`--lining-attribute MetalMask` on extract: 1 on metal
vertices, 0 on leather) arrives as raster L. Metal parts must not share vertices with leather (separate islands).
Rules (metres; all optional): {"mottle_scale": 9.0, "mottle_range": [0.35, 0.7], "scuff_scale": 35.0, "scuff_range": [0.5, 0.72],
"distress_scale": 180.0, "distress_range": [0.62, 0.74], "distress_density_scale": 14.0, "crack_scale": 900.0,
"crack_range": [0.93, 0.985], "crack_patch_range": [0.45, 0.65], "edge_lo": 0.03,
"edge_hi": 0.1, "stitch_relief": [0.00012, 0.0004], "gap_relief": [0.0002, 0.0008], "relief_radius": 0.003,
"ao_open": 0.85, "ao_closed": 0.45, "ao_deep": 0.25, "up": [0, 0, 1], "seed": 0}
Masks (16-bit PNG, padded):
  M_leather / M_metal     material split
  M_l_mottle  broad tonal patches        M_l_scuff  abrasion patches, biased to convex/exposed areas
  M_l_distress  fine light wear marks (2-7 mm) with varying density (worn finish, ref. 23 belt)
  M_l_edge    worn convex edges (broken) M_l_stitch thread beads from the high relief (leather only)
  M_l_crease  creases, grooves, gaps     M_l_cav    grime in AO recesses
  M_l_crack   fine crackle network       M_l_dirt   dust on upward faces
  M_m_edge    polished metal edges       M_m_cav    dark recesses on metal
  M_m_patina  patina/oxide patches       M_m_pits   small corrosion pits
  M_deep      near-closed cavities (holes, slots, under parts): near black
Calibrate opacities/colours in the stack against the piece reference under the common render standard.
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
    metal = np.clip(rz["L"][valid].astype(np.float64), 0, 1) if "L" in rz.files else np.zeros(len(P))
    ridge = np.load(work / "ridge.npy")[valid].astype(np.float64)
    ao = np.load(work / "ao.npy").astype(np.float32)
    ao = ndi.zoom(ao, R / ao.shape[0], order=1)[valid]
    rules = json.loads(Path(a.rules).read_text(encoding="utf-8")) if a.rules else {}
    g = lambda k, d: rules.get(k, d)
    pad = ndi.distance_transform_edt(~valid, return_distances=False, return_indices=True)
    written = {}

    def tex(v):
        t = np.zeros((R, R), np.float32)
        t[valid] = v
        return t

    def soft(v, s):
        return ndi.gaussian_filter(tex(v)[pad[0], pad[1]], s)[valid]

    def save(name, v):
        t = tex(np.clip(v, 0, 1))[pad[0], pad[1]]
        Image.fromarray((t[::-1] * 65535 + 0.5).astype(np.uint16)).save(out / (name + ".png"))
        written[name] = round(float(np.mean(v)), 4)

    m_metal = sstep(0.4, 0.6, metal)
    m_lea = 1.0 - m_metal
    save("M_leather", m_lea)
    save("M_metal", m_metal)
    seed = int(g("seed", 0))
    warp = np.stack([fbm(P, 25.0, 2, 700 + seed + k) for k in range(3)], 1) - 0.5
    cav = sstep(float(g("ao_open", 0.85)), float(g("ao_closed", 0.45)), ao)
    deep = sstep(float(g("ao_deep", 0.25)), 0.05, ao)
    convex = sstep(float(g("edge_lo", 0.03)), float(g("edge_hi", 0.1)), ridge)
    groove = sstep(0.03, 0.1, -ridge)
    up = np.asarray(g("up", [0, 0, 1]), float)
    # leather
    ml, mh = g("mottle_range", [0.35, 0.7])
    mottle = sstep(ml, mh, fbm(P + warp * 0.03, float(g("mottle_scale", 9.0)), 4, 710 + seed))
    save("M_l_mottle", mottle * m_lea)
    expo = np.clip(0.55 + 0.45 * (1 - cav), 0, 1)
    scuff_n = fbm(P + warp * 0.01, float(g("scuff_scale", 35.0)), 4, 711 + seed)
    sl, sh = g("scuff_range", [0.5, 0.72])
    scuff2 = fbm(P + warp * 0.004, float(g("scuff_scale", 35.0)) * 3.0, 3, 716 + seed)      # finer breakup inside the patches
    scuff = sstep(sl, sh, (scuff_n * 0.75 + 0.25 * expo) * 0.8 + 0.2 * scuff2) * (0.6 + 0.4 * convex)
    save("M_l_scuff", scuff * m_lea)
    # fine distress: small light marks where the dark finish wore off (2-7 mm), density varying over the piece
    dl, dh = g("distress_range", [0.62, 0.74])
    dens = sstep(0.3, 0.7, fbm(P + warp * 0.02, float(g("distress_density_scale", 14.0)), 3, 717 + seed))
    fine = fbm(P + warp * 0.002, float(g("distress_scale", 180.0)), 3, 718 + seed)
    save("M_l_distress", sstep(dl, dh, fine * (0.75 + 0.35 * dens) + 0.08 * expo) * m_lea)
    brk = sstep(0.38, 0.6, fbm(P, 120.0, 3, 712 + seed))
    save("M_l_edge", np.clip(convex * brk * 1.2, 0, 1) * (1 - sstep(0.75, 0.45, soft(ao, 2.0))) * m_lea)
    lines = 1 - np.abs(2 * fbm(P + warp * 0.002, float(g("crack_scale", 900.0)) / 4.0, 3, 713 + seed) - 1)
    cr, cp = g("crack_range", [0.93, 0.985]), g("crack_patch_range", [0.45, 0.65])   # lower range: denser, wider veins
    save("M_l_crack", sstep(cr[0], cr[1], lines) * sstep(cp[0], cp[1], fbm(P, 30.0, 2, 714 + seed)) * m_lea)
    save("M_l_cav", np.clip(np.maximum(cav * 0.9, soft(cav, 3.0)), 0, 1) * m_lea)
    save("M_l_dirt", sstep(0.4, 0.85, N @ up) * sstep(0.45, 0.7, fbm(P, 40.0, 3, 715 + seed)) * m_lea)
    stitch = np.zeros(len(P)); gap = np.zeros(len(P))
    hf = Path(a.high_features) if getattr(a, "high_features", None) else None
    if hf and hf.exists():
        from scipy.spatial import cKDTree
        h = np.load(hf)
        co, rel = h["co"].astype(np.float64), h["relief"].astype(np.float64)
        rr = float(g("relief_radius", 0.003))
        sup = np.random.default_rng(seed).choice(len(co), min(len(co), 60000), replace=False)
        ts = cKDTree(co[sup])
        local = np.empty(len(co))
        for s in range(0, len(co), 100000):
            dd, ii = ts.query(co[s:s + 100000], k=48, distance_upper_bound=rr)
            ok = np.isfinite(dd)
            vals = np.where(ok, rel[sup][np.minimum(ii, len(sup) - 1)], 0.0)
            nn = ok.sum(1)
            local[s:s + 100000] = np.where(nn > 0, vals.sum(1) / np.maximum(nn, 1), rel[s:s + 100000])
        hp = rel - local
        tree = cKDTree(co)
        d, idx = tree.query(P, k=4)
        w = 1.0 / (d + 1e-5)
        hp_t = (hp[idx] * w).sum(1) / w.sum(1)
        sr, gr = g("stitch_relief", [0.00012, 0.0004]), g("gap_relief", [0.0002, 0.0008])
        stitch = sstep(sr[0], sr[1], hp_t)
        gap = sstep(gr[0], gr[1], -hp_t)
    save("M_l_stitch", stitch * m_lea)
    save("M_l_crease", np.clip(np.maximum(groove * 0.8, gap), 0, 1) * m_lea)
    # metal
    save("M_m_edge", np.clip(convex * sstep(0.3, 0.55, fbm(P, 200.0, 3, 720 + seed)) * 1.3, 0, 1) * m_metal)
    save("M_m_cav", np.clip(np.maximum(cav, soft(groove, 2.0)), 0, 1) * m_metal)
    pl, ph = g("patina_range", [0.45, 0.72])
    save("M_m_patina", sstep(pl, ph, fbm(P + warp * 0.01, 60.0, 4, 721 + seed)) * (0.5 + 0.5 * cav) * m_metal)
    save("M_m_pits", sstep(0.8, 0.9, vnoise(P, 1800.0, 722 + seed)) * sstep(0.4, 0.6, fbm(P, 50.0, 2, 723 + seed)) * m_metal)
    save("M_deep", deep)
    print("LEATHER_METAL_MASKS_DONE", json.dumps(written))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)
    m = sub.add_parser("masks")
    m.add_argument("--work", required=True)
    m.add_argument("--out", required=True)
    m.add_argument("--rules")
    m.add_argument("--high-features", help="high_feat.npz from garment_blender_io.py highrelief: stitches and gaps of the high")
    a = p.parse_args()
    {"masks": cmd_masks}[a.command](a)


if __name__ == "__main__":
    main()
