"""Detail masks read from the baked high->low tangent normal, plus the inner face of a tube-like piece.
Works on the work dir of garment_material_masks.py fields (raster.npz with the metal split in L, highnormal.npy).
  python normal_detail_masks.py --work W --out W/masks [--rules R.json]
Rules (all optional): {"band_px": [0.7, 2.5], "stitch_range": [0.25, 0.6], "groove_range": [0.3, 0.7],
  "axis_point": [x,y,z], "axis_dir": [x,y,z], "inner_range": [0.15, -0.25], "edge_range": [0.025, 0.08],
  "holes": {"ao_thr": 0.5, "min_area_px": 15, "max_area_px": 450, "max_extent_px": 30, "metal_margin_px": 13},
  "wear": {"freq": 18.0, "range": [0.4, 0.62], "floor": 0.2, "ends_t": [0.055, 0.085], "seed": 31},
  "crackle": {"cells_m": [0.0026, 0.0013], "weights": [1.0, 0.55], "width_m": 0.00022, "break_freq": 260.0,
              "break_range": [0.4, 0.6], "scratch_cell_m": 0.004, "scratch_len_m": [0.002, 0.006],
              "scratch_width_m": 0.00018, "scratch_keep": 0.45, "seed": 41}}
Masks (16-bit PNG, padded): M_stitch (thread beads: positive band of the normal divergence, leather only),
  M_stitch_groove (negative band: stitch channels, outlines of rivet heads; leather only),
  M_inner (faces whose normal points to the tube axis: lining side, 1 = inner),
  M_edge_roll (rolled strap edges: convex ridge from fields' ridge.npy, minus the stitch beads; leather only),
  M_holes (strap holes: small compact low-AO blobs of the high->low AO (ao.npy) on outer leather, away from metal; needs axis_point).
    With "hole_rings": {"ring_thr": 0.3, "area_px": [40, 450], "max_extent_px": 30, "grow_px": 1, "close_px": 0} the holes are ALSO found as
    the interiors of closed rings of the positive normal band (the hole rims), for holes too shallow to darken the AO;
    M_holes = max(AO rule, ring rule). With "hole_points": {"points": [[x,y,z], ...], "radius_m": 0.0011, "soft_m": 0.0004}
    (hole centres picked in renders through a position pass) each point adds a 3D disc (distance to the point,
    smooth edge) on leather: robust for holes with no depth in the bake.
  M_stitch_worn / M_edge_worn (with "wear" and axis_point): the same lines kept only where worn - 3D noise along the
  length (freq per metre, smoothstep range) raised toward the tube openings (|t| along the axis between ends_t), with a floor.
  M_crack_fine / M_scratch_fine (with "crackle"): fine leather crack network = edges (F2-F1 < width) of 3D Voronoi cells
  at two sizes, broken into fragments by high-frequency noise; short scratches = one random
  straight segment per 3D grid cell (random length/direction, tapered ends), kept with probability scratch_keep. Only high frequencies: no macro patches. Leather only, outside the inner face.
  Leather family (opt-in rule "leather_family", 22 r4 pilot, meant for 23/24/21):
    M_pebble      rounded grain cells: dome of each 3D Voronoi cell (1 at the cell centre, 0 at its border), "pebble_cell_m"
    M_pebble_gap  the crevices between pebbles (F2-F1 < "pebble_gap_m")
    M_crack_cells small irregular cells over the pebbles: Voronoi edges at "crack_cell_m" on a warped position, broken by fbm
    M_expo        exposure: 3D proximity to rolled edges (M_edge_roll), metal and creases ("expo_dist_m"), clustered by fbm
    M_scratch_expo  M_scratch_fine (needs "crackle") x M_expo: scratches only where handled
    M_burnish     rolled edges (blurred) + open raised areas (high AO) clustered by fbm: lighter, glossier leather
Used on 22-Bracal-Direito (painting v2); thresholds are per piece and resolution, check the masks in 3D before syncing."""
import argparse, json, runpy, numpy as np
from pathlib import Path
from PIL import Image
from scipy import ndimage as ndi
def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
p = argparse.ArgumentParser(); p.add_argument('--work', required=True); p.add_argument('--out', required=True); p.add_argument('--rules')
a = p.parse_args(); work, out = Path(a.work), Path(a.out); out.mkdir(parents=True, exist_ok=True)
R = json.loads(Path(a.rules).read_text(encoding='utf-8')) if a.rules else {}
rz = np.load(work / 'raster.npz'); valid = rz['tri_id'] >= 0
metal = np.clip(rz['L'], 0, 1); lea = 1 - sstep(0.4, 0.6, metal)
hn = np.load(work / 'highnormal.npy').astype(np.float64)
div = np.gradient(hn[..., 0], axis=1) + np.gradient(hn[..., 1], axis=0)
w = valid.astype(float)
def blur(x, s): return ndi.gaussian_filter(x * w, s) / np.maximum(ndi.gaussian_filter(w, s), 1e-6)
lo, hi = R.get('band_px', [0.7, 2.5]); band = blur(div, lo) - blur(div, hi); band[~valid] = 0
scale = np.percentile(np.abs(band[valid]), 99)
pad = ndi.distance_transform_edt(~valid, return_distances=False, return_indices=True)
written = {}
def save(name, v):
    v = np.where(valid, np.clip(v, 0, 1), 0)[pad[0], pad[1]]
    Image.fromarray((v[::-1] * 65535 + 0.5).astype(np.uint16)).save(out / (name + '.png')); written[name] = round(float(v[valid].mean()), 4)
sr, gr = R.get('stitch_range', [0.25, 0.6]), R.get('groove_range', [0.3, 0.7])
save('M_stitch', sstep(sr[0], sr[1], band / scale) * lea)
save('M_stitch_groove', sstep(gr[0], gr[1], -band / scale) * lea)
if (work / 'ridge.npy').exists():          # rolled strap edges: convex ridge of the baked normal (fields), without the stitch beads
    ridge = np.load(work / 'ridge.npy'); er = R.get('edge_range', [0.08, 0.2])
    st = ndi.maximum_filter(sstep(sr[0], sr[1], band / scale), size=5)
    save('M_edge_roll', sstep(er[0], er[1], ridge) * (1 - st) * lea)
if 'axis_point' in R:
    A, ax = np.array(R['axis_point']), np.array(R['axis_dir']); ax /= np.linalg.norm(ax)
    q = rz['P'] - A; q = q - (q @ ax)[..., None] * ax; q /= np.linalg.norm(q, axis=-1, keepdims=True) + 1e-12; q_ = q
    ir = R.get('inner_range', [0.15, -0.25])
    inner = sstep(ir[0], ir[1], (rz['N'] * q).sum(-1)); save('M_inner', inner)
    if (work / 'ao.npy').exists():
        H = R.get('holes', {}); inner = sstep(ir[0], ir[1], (rz['N'] * q).sum(-1))
        ao = np.load(work / 'ao.npy').astype(np.float64)
        aos = ndi.gaussian_filter(ao * w, 1.0) / np.maximum(ndi.gaussian_filter(w, 1.0), 1e-6)
        mnear = ndi.maximum_filter(metal, size=int(H.get('metal_margin_px', 13)))
        m = valid & (aos < H.get('ao_thr', 0.5)) & (inner < 0.5) & (mnear < 0.3)
        lab, n = ndi.label(m); area = ndi.sum(m, lab, range(1, n + 1)); sl = ndi.find_objects(lab)
        keep = np.zeros(n + 1, bool)
        for i, (ar, s_) in enumerate(zip(area, sl)):
            if H.get('min_area_px', 15) <= ar <= H.get('max_area_px', 450) and max(s_[0].stop - s_[0].start, s_[1].stop - s_[1].start) <= H.get('max_extent_px', 30):
                keep[i + 1] = True
        hm = ndi.binary_dilation(keep[lab], iterations=1) & valid
        if 'hole_rings' in R:
            HR = R['hole_rings']; ring = (band / scale > HR.get('ring_thr', 0.3)) & valid & (lea > 0.5)
            if HR.get('close_px', 0): ring = ndi.binary_closing(ring, iterations=int(HR['close_px'])) & valid
            inside = ndi.binary_fill_holes(ring) & ~ring
            lab2, n2 = ndi.label(inside); a2 = ndi.sum(inside, lab2, range(1, n2 + 1)); s2 = ndi.find_objects(lab2)
            k2 = np.zeros(n2 + 1, bool); A0, A1 = HR.get('area_px', [40, 450]); E0 = HR.get('max_extent_px', 30)
            for i, (ar, sl_) in enumerate(zip(a2, s2)):
                if A0 <= ar <= A1 and max(sl_[0].stop - sl_[0].start, sl_[1].stop - sl_[1].start) <= E0: k2[i + 1] = True
            ring_holes = ndi.binary_dilation(k2[lab2], iterations=int(HR.get('grow_px', 1))) & valid & (mnear < 0.3)
            hm = hm | ring_holes
        hv = np.clip(ndi.gaussian_filter(hm.astype(float), 0.7) * 1.4, 0, 1)
        if 'hole_points' in R:
            from scipy.spatial import cKDTree
            HP = R['hole_points']; pts = np.asarray(HP['points'], float); rr = float(HP.get('radius_m', 0.0011)); sf = float(HP.get('soft_m', 0.0004))
            Pv = rz['P'][valid].astype(np.float64); dd, _ = cKDTree(pts).query(Pv)
            disc = np.zeros(valid.shape); disc[valid] = (1 - sstep(rr - sf, rr + sf, dd)) * lea[valid]
            hv = np.maximum(hv, disc)
        save('M_holes', hv)
    if 'wear' in R and 'axis_point' in R:
        W = R['wear']; G = runpy.run_path(str(Path(__file__).with_name('garment_material_masks.py')), run_name='lib')
        Pv = rz['P'][valid].astype(np.float64); t = (Pv - A) @ ax
        noise = np.zeros(valid.shape); noise[valid] = G['fbm'](Pv, float(W.get('freq', 18.0)), 3, int(W.get('seed', 31)))
        ends = np.zeros(valid.shape); e0, e1 = W.get('ends_t', [0.055, 0.085]); ends[valid] = sstep(e0, e1, np.abs(t - np.median(t)))
        r0, r1 = W.get('range', [0.4, 0.62]); fl = W.get('floor', 0.2)
        wear = np.clip(fl + (1 - fl) * np.maximum(sstep(r0, r1, noise), ends), 0, 1)
        save('M_stitch_worn', sstep(sr[0], sr[1], band / scale) * lea * wear)
        if (work / 'ridge.npy').exists():
            save('M_edge_worn', sstep(er[0], er[1], ridge) * (1 - st) * lea * wear)
    if 'crackle' in R:
        C = R['crackle']; G = runpy.run_path(str(Path(__file__).with_name('garment_material_masks.py')), run_name='lib')
        Pv = rz['P'][valid].astype(np.float64); 

        def vor_edge(X, cell, seed):
            # distance between nearest and second-nearest jittered feature points (3D), in metres
            c0 = np.floor(X / cell).astype(np.int64); f1 = np.full(len(X), np.inf); f2 = np.full(len(X), np.inf)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for dz in (-1, 0, 1):
                        c = c0 + np.array([dx, dy, dz])
                        j = np.stack([G['hash3'](c[:, 0], c[:, 1], c[:, 2], seed + k) for k in range(3)], 1)
                        d = np.linalg.norm(X - (c + j) * cell, axis=1)
                        f2 = np.where(d < f1, f1, np.minimum(f2, d)); f1 = np.minimum(f1, d)
            return f2 - f1
        wv = float(C.get('width_m', 0.00022)); crack = np.zeros(len(Pv))
        for cell, wt, k in zip(C.get('cells_m', [0.0026, 0.0013]), C.get('weights', [1.0, 0.55]), range(9)):
            crack = np.maximum(crack, wt * (1 - sstep(0, wv * (cell / C['cells_m'][0]) ** 0.5, vor_edge(Pv, cell, 900 + k))))
        b0, b1 = C.get('break_range', [0.35, 0.55]); crack *= sstep(b0, b1, G['fbm'](Pv, float(C.get('break_freq', 260.0)), 2, 950))
        # scratches: one random short segment per grid cell (kept with probability scratch_keep), thin distance band
        scr = np.zeros(len(Pv)); sc = float(C.get('scratch_cell_m', 0.004)); L0, L1 = C.get('scratch_len_m', [0.002, 0.006])
        c0 = np.floor(Pv / sc).astype(np.int64); Nv = rz['N'][valid].astype(np.float64)
        Nv /= np.linalg.norm(Nv, axis=1, keepdims=True) + 1e-12
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    c = c0 + np.array([dx, dy, dz]); h = lambda k: G['hash3'](c[:, 0], c[:, 1], c[:, 2], 980 + k)
                    a = (c + np.stack([h(0), h(1), h(2)], 1)) * sc
                    u = np.stack([h(3), h(4), h(5)], 1) * 2 - 1; u /= np.linalg.norm(u, axis=1, keepdims=True) + 1e-9
                    ln = L0 + (L1 - L0) * h(6); on = h(7) < float(C.get('scratch_keep', 0.45))
                    # segment drawn in each texel's tangent plane: a 3D segment would only pierce the surface at a point
                    ut = u - (u * Nv).sum(1)[:, None] * Nv; ut /= np.linalg.norm(ut, axis=1, keepdims=True) + 1e-9
                    w_ = Pv - a; w_ = w_ - (w_ * Nv).sum(1)[:, None] * Nv
                    tpar = np.clip(-(w_ * ut).sum(1), 0, ln)
                    d = np.linalg.norm(w_ + tpar[:, None] * ut, axis=1)
                    taper = sstep(0, 0.25, tpar / ln) * sstep(1, 0.75, tpar / ln)
                    scr = np.maximum(scr, on * (1 - sstep(0, float(C.get('scratch_width_m', 0.00018)), d)) * taper * (0.5 + 0.5 * h(8)))
        keep = lea[valid] * (1 - sstep(ir[0], ir[1], (rz['N'][valid] * q_[valid]).sum(-1)))
        full = np.zeros(valid.shape); full[valid] = crack * keep; save('M_crack_fine', full)
        full = np.zeros(valid.shape); full[valid] = scr * keep; save('M_scratch_fine', full)
    if 'leather_family' in R:
        LF = R['leather_family']; G = runpy.run_path(str(Path(__file__).with_name('garment_material_masks.py')), run_name='lib')
        from scipy.spatial import cKDTree
        Pv = rz['P'][valid].astype(np.float64); sd = int(LF.get('seed', 61)); lv = lea[valid] * (1 - (inner[valid] if 'axis_point' in R else 0))

        def vor(X, cell, seed):
            c0 = np.floor(X / cell).astype(np.int64); f1 = np.full(len(X), np.inf); f2 = np.full(len(X), np.inf)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for dz in (-1, 0, 1):
                        cc = c0 + np.array([dx, dy, dz]); j = np.stack([G['hash3'](cc[:, 0], cc[:, 1], cc[:, 2], seed + k) for k in range(3)], 1)
                        d = np.linalg.norm(X - (cc + j) * cell, axis=1); f2 = np.where(d < f1, f1, np.minimum(f2, d)); f1 = np.minimum(f1, d)
            return f1, f2
        pc = float(LF.get('pebble_cell_m', 0.0012)); f1, f2 = vor(Pv, pc, sd)
        peb = np.clip(1 - (f1 / (0.5 * (f1 + f2) + 1e-12)) ** 2, 0, 1); gap = 1 - sstep(0, float(LF.get('pebble_gap_m', 0.00012)), f2 - f1)
        wp = np.stack([G['fbm'](Pv, float(LF.get('crack_warp_freq', 300.0)), 2, sd + 10 + k) for k in range(3)], 1) - 0.5
        g1, g2 = vor(Pv + wp * 2 * float(LF.get('crack_warp_m', 0.0006)), float(LF.get('crack_cell_m', 0.0028)), sd + 20)
        crk = (1 - sstep(0, float(LF.get('crack_width_m', 0.00015)), g2 - g1)) * sstep(*LF.get('crack_keep_range', [0.45, 0.6]), G['fbm'](Pv, float(LF.get('crack_keep_freq', 120.0)), 3, sd + 30))
        dist_m = float(LF.get('expo_dist_m', 0.006)); src = []
        if (work / 'ridge.npy').exists(): src.append(sstep(er[0], er[1], ridge)[valid] > 0.5)
        src.append(metal[valid] > 0.5)
        if 'M_l_crease' in LF.get('expo_extra', []):
            src.append(np.asarray(Image.open(out / 'M_l_crease.png')).astype(np.float64)[::-1][valid] / 65535 > 0.5)
        near = np.zeros(len(Pv))
        for m_ in src:
            if m_.any():
                dd, _ = cKDTree(Pv[m_]).query(Pv, distance_upper_bound=dist_m * 3); near = np.maximum(near, 1 - sstep(0, dist_m, np.where(np.isfinite(dd), dd, 9)))
        clus = sstep(*LF.get('expo_cluster_range', [0.4, 0.62]), G['fbm'](Pv, float(LF.get('expo_cluster_freq', 45.0)), 3, sd + 40))
        expo = np.clip(near * (0.35 + 0.65 * clus), 0, 1)
        ao_v = np.clip(ndi.zoom(np.load(work / 'ao.npy').astype(np.float64), valid.shape[0] / np.load(work / 'ao.npy').shape[0], order=1), 0, 1)[valid]
        edge_soft = np.zeros(valid.shape); edge_soft[valid] = sstep(er[0], er[1], ridge)[valid]; edge_soft = np.clip(blur(edge_soft, float(LF.get('burnish_edge_blur_px', 3.0))) * 2.0, 0, 1)[valid]
        raised = sstep(*LF.get('burnish_ao_range', [0.8, 0.95]), ao_v) * sstep(*LF.get('burnish_cluster_range', [0.45, 0.65]), G['fbm'](Pv, float(LF.get('burnish_cluster_freq', 25.0)), 3, sd + 50))
        burn = np.clip(edge_soft * 0.8 + raised * 0.6 + expo * 0.3, 0, 1)
        outs = [('M_pebble', peb), ('M_pebble_gap', gap), ('M_crack_cells', crk), ('M_expo', expo), ('M_burnish', burn)]
        if (out / 'M_scratch_fine.png').exists() and 'crackle' in R:
            scf = np.asarray(Image.open(out / 'M_scratch_fine.png')).astype(np.float64)[::-1][valid] / 65535; outs.append(('M_scratch_expo', scf * expo))
        for name_, v_ in outs:
            full = np.zeros(valid.shape); full[valid] = np.clip(v_, 0, 1) * lv; save(name_, full)
print('NORMAL_DETAIL_MASKS_DONE', json.dumps({'band_p99': float(scale), **written}))
