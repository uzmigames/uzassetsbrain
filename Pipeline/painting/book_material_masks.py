"""Material labels and masks for a bound book (covers, cloth spine, bands, pages, straps, iron fittings, gem).

Same idea as garment_material_masks.py: every value is computed per texel from the 3D position and
normal of the low (work/raster.npz from `garment_material_masks.py fields`), so patterns cross UV seams.
Labels come from simple construction rules in book space (JSON, metres, book centred at the origin,
spine on -X, front cover on -Y, height on Z); measure them on the piece before use.

  python book_material_masks.py features --work W --high-features high_feat.npz
  python book_material_masks.py labels   --work W --rules rules.json        -> labels.npy, dbg_labels.png
  python book_material_masks.py masks    --work W --out W/masks             -> M_*.png (16-bit, padded)

high_feat.npz holds co/no/relief of the high (written by Blender; see the grimoire report, v3 painting).
Rules (grimoire v3 values in report.json -> painting_v3.label_rules):
  spine_x, spine_bands_z, spine_band_half, page_y, page_x_min, strap_x, strap_z, strap_half,
  corner_x, corner_z, plate_x, plate_half, gem [cx, cz, rx, rz], rim [rx, rz], front_plane, back_plane, raised.
Labels: 0 cover leather, 1 spine cloth, 2 spine bands, 3 pages, 4 straps, 5 iron, 6 gem.
"""
import argparse
import json
import runpy
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from scipy.spatial import cKDTree

G = runpy.run_path(str(Path(__file__).with_name("garment_material_masks.py")), run_name="lib")
sstep, fbm, vnoise = G["sstep"], G["fbm"], G["vnoise"]
NAMES = ["leather", "spine", "band", "pages", "strap", "metal", "gem"]


def load(work):
    rz = np.load(work / "raster.npz")
    return rz, rz["tri_id"] >= 0


def cmd_features(a):
    work = Path(a.work)
    rz, valid = load(work)
    P = rz["P"][valid].astype(np.float64)
    hf = np.load(a.high_features)
    d, idx = cKDTree(hf["co"]).query(P, k=6)
    w = 1 / (d + 1e-5)
    w /= w.sum(1, keepdims=True)
    np.savez(work / "book_feat.npz", relief=(hf["relief"][idx] * w).sum(1), P=P, N=rz["N"][valid].astype(np.float64))
    print("FEATURES_DONE", len(P))


def bezel_regions(P, b, high_co):
    """Gem and bezel from the high's front relief, angle by angle around the gem centre.

    The gem ends at the groove bottom (first minimum going outward that the bezel then rises from by `rise`);
    the bezel ends where the height falls back to the cover (`foot` above the cover level). Median filtering
    around the circle removes the spikes where tooled lines touch the bezel.
    b = {"center": [x, z], "r_start": m, "r_max": m, "rise": m, "foot": m, "margin": m}
    """
    cx, cz = b["center"]
    R = b["r_max"] + 0.004
    x0, z0, step = cx - R, cz - R, 0.00015
    sel = (high_co[:, 1] < -0.012) & (np.abs(high_co[:, 0] - cx) < R) & (np.abs(high_co[:, 2] - cz) < R)
    hc = high_co[sel]
    n = int(np.ceil(2 * R / step)) + 1
    hm = np.full((n, n), -np.inf)
    np.maximum.at(hm, (((hc[:, 2] - z0) / step).astype(int), ((hc[:, 0] - x0) / step).astype(int)), -hc[:, 1])
    idx = ndi.distance_transform_edt(~np.isfinite(hm), return_distances=False, return_indices=True)
    hm = ndi.gaussian_filter(hm[idx[0], idx[1]], 1.0)
    th = np.linspace(0, 2 * np.pi, 720, endpoint=False)
    rs = np.arange(b.get("r_start", 0.006), b["r_max"], 0.0001)
    X, Z = cx + np.outer(np.cos(th), rs), cz + np.outer(np.sin(th), rs)
    prof = ndi.map_coordinates(hm, [(Z - z0) / step - 0.5, (X - x0) / step - 0.5], order=1)
    cover = np.percentile(prof[:, -40:], 20)
    rg, ro = np.zeros(len(th)), np.zeros(len(th))
    for i, p in enumerate(prof):
        m, jm, jg = p[0], 0, None
        for j in range(1, len(p)):
            if p[j] < m:
                m, jm = p[j], j
            elif p[j] > m + b.get("rise", 0.0006):
                jg = jm
                break
        jg = jm if jg is None else jg
        jp = jg + int(np.argmax(p[jg:jg + 60]))
        below = np.flatnonzero(p[jp:] < cover + b.get("foot", 0.0005))
        rg[i], ro[i] = rs[jg], rs[jp + below[0]] if len(below) else rs[-1]
    rg, ro = ndi.median_filter(rg, 15, mode="wrap"), ndi.median_filter(ro, 15, mode="wrap")
    dx, dz = P[:, 0] - cx, P[:, 2] - cz
    r, t = np.hypot(dx, dz), np.mod(np.arctan2(dz, dx), 2 * np.pi) / (2 * np.pi) * len(th)
    k = np.arange(len(th) + 1)
    rgt, rot = np.interp(t, k, np.r_[rg, rg[0]]), np.interp(t, k, np.r_[ro, ro[0]])
    front = P[:, 1] < -0.012
    print("BEZEL", json.dumps({"groove_mm": [round(rg.min() * 1000, 2), round(rg.max() * 1000, 2)],
                               "outer_mm": [round(ro.min() * 1000, 2), round(ro.max() * 1000, 2)], "cover_mm": round(cover * 1000, 2)}))
    return front & (r < rgt), front & (r >= rgt) & (r < rot + b.get("margin", 0.0002))


def corner_plates(P, N, c, cell=0.0003, tol=0.00035, strip_m=0.003):
    """Iron corner plates from the low texels' own height: inside each corner window, the leather plane is the
    connected region at the board level that reaches the window's inner corner; everything else is plate, from the
    stepped (scalloped) edge out to the board edge. The edge strip, where the plate slopes down, takes the label of
    its nearest cell outside the strip; edge faces map to the same cells."""
    x, y, z = P.T
    faceY = np.abs(N[:, 1]) > 0.5
    plate_all = np.zeros(len(P), bool)
    for side in (y < 0, y > 0):
        for zs in (1, -1):
            w = side & (x > c["corner_x"]) & (zs * z > c["corner_z"])
            t = w & faceY
            if t.sum() < 100:
                continue
            h, u, v = np.abs(y), x, zs * z
            umax, vmax = np.percentile(u[t], 99.9), np.percentile(v[t], 99.9)
            nu, nv = int((umax - c["corner_x"]) / cell) + 2, int((vmax - c["corner_z"]) / cell) + 2
            gi = lambda uu, vv: (np.clip(((vv - c["corner_z"]) / cell).astype(int), 0, nv - 1), np.clip(((uu - c["corner_x"]) / cell).astype(int), 0, nu - 1))
            H = np.full((nv, nu), -np.inf)
            np.maximum.at(H, gi(u[t], v[t]), h[t])
            idx = ndi.distance_transform_edt(~np.isfinite(H), return_distances=False, return_indices=True)
            H = H[idx[0], idx[1]]
            plane = np.percentile(H, 20)
            vv, uu = np.mgrid[0:nv, 0:nu]
            strip = (uu * cell > umax - c["corner_x"] - strip_m) | (vv * cell > vmax - c["corner_z"] - strip_m)
            lab_cc, _ = ndi.label((np.abs(H - plane) < tol) & ~strip)
            seed = lab_cc[1, 1]
            leather = (lab_cc == seed) if seed else np.zeros_like(strip)
            plate = ~leather & ~strip
            j = ndi.distance_transform_edt(strip, return_distances=False, return_indices=True)
            plate = np.where(strip, plate[j[0], j[1]], plate)
            plate = ndi.binary_opening(plate, iterations=1)
            plate_all |= w & plate[gi(u, v)]
    return plate_all


def spine_bands(P, c):
    """Raised cords on the spine: radial height above the local cloth (median radius per angle away from the cords)."""
    x, y, z = P.T
    sp = x < c["spine_x"]
    cx = c.get("spine_axis_x", -0.060)
    rr, th = np.hypot(x - cx, y), np.arctan2(y, x - cx)
    near = np.min([np.abs(z - zc) for zc in c["spine_bands_z"]], axis=0)
    cloth = sp & (near > 0.010)
    bins = np.linspace(-np.pi, np.pi, 91)
    k = np.clip(np.digitize(th, bins) - 1, 0, 89)
    med = np.array([np.median(rr[cloth & (k == i)]) if (cloth & (k == i)).sum() > 20 else np.nan for i in range(90)])
    med = np.where(np.isnan(med), np.nanmedian(med), med)
    cand = sp & (near < c.get("band_reach", 0.009) + 0.002)
    score = np.where(cand, rr - med[k] - c.get("band_rise", 0.0006), -1.0)
    ids = np.flatnonzero(cand)                      # 3D smoothing of the score (UV seams ignored): no hairy border
    tree = cKDTree(P[ids])
    nb = tree.query_ball_point(P[ids], r=0.0009)
    sm = np.array([score[ids[n]].mean() for n in nb])
    out = np.zeros(len(P), bool)
    out[ids] = (sm > 0) & (near[ids] < c.get("band_reach", 0.009))
    return out


def cmd_labels(a):
    work = Path(a.work)
    _, valid = load(work)
    R = valid.shape[0]
    f = np.load(work / "book_feat.npz")
    P, N = f["P"], f["N"]
    x, y, z = P.T
    ay = np.abs(y)
    c = json.loads(Path(a.rules).read_text(encoding="utf-8"))

    def ell(cx, cz, rx, rz):
        return ((x - cx) / rx) ** 2 + ((z - cz) / rz) ** 2
    lab = np.zeros(len(P), np.int8)
    spine = x < c["spine_x"]
    lab[spine] = 1
    if c.get("band_mode") == "radial":
        lab[spine_bands(P, c)] = 2
    else:
        for zc in c["spine_bands_z"]:
            lab[spine & (np.abs(z - zc) < c["spine_band_half"]) & (x < c.get("band_x", -0.080))] = 2
    pages = (ay < c.get("pages_y", c["page_y"])) & (x > c["page_x_min"]) & ((np.abs(N[:, 2]) > 0.6) | (N[:, 0] > 0.6))
    if "pages_recess" in c:                    # the block sits inside the boards: top/bottom/fore-edge below the board edges
        zt, xf = c["pages_recess"]
        pages &= ((N[:, 2] > 0.6) & (z < zt)) | ((N[:, 2] < -0.6) & (z > -zt)) | ((N[:, 0] > 0.6) & (x < xf))
    lab[pages] = 3
    for zc in c["strap_z"]:
        lab[(x > c["strap_x"]) & (np.abs(z - zc) < c["strap_half"])] = 4
    raised = (y < c["front_plane"] - c["raised"]) | (y > c["back_plane"] + c["raised"])
    faceY = np.abs(N[:, 1]) > 0.5
    if c.get("corner_mode") == "plane":
        metal = corner_plates(P, N, c) & (ay > c.get("corner_ay", c["page_y"] - 0.002))
    else:
        metal = (x > c["corner_x"]) & (np.abs(z) > c["corner_z"]) & (ay > c.get("corner_ay", c["page_y"] - 0.002)) & (raised | ~faceY)
    relief = f["relief"]
    for zc in c["strap_z"]:
        plate = (x > c["plate_x"][0]) & (x < c["plate_x"][1]) & (np.abs(z - zc) < c["plate_half"]) & (ay > c["page_y"]) & (raised | ~faceY)
        if "bar_x" in c:                      # leather tongue under the plate box; iron only on the retainer bar and rivets
            bar = plate & (x > c["bar_x"][0]) & (x < c["bar_x"][1])
            rivet = plate & ~bar & (relief > c.get("rivet_relief", 0.0009))
            lab[plate & ~bar] = 4
            metal |= bar | rivet
        else:
            metal |= plate
    front = y < 0
    if "bezel" in c and a.high_features:
        gem, rim = bezel_regions(P, c["bezel"], np.load(a.high_features)["co"])
        metal |= rim
        lab[metal] = 5
        lab[gem] = 6
    else:
        metal |= (ell(c["gem"][0], c["gem"][1], c["rim"][0], c["rim"][1]) < 1) & front & (y < c["front_plane"] - 0.0002)
        lab[metal] = 5
        lab[(ell(*c["gem"]) < 1) & front & (y < c["front_y"])] = 6
    np.save(work / "labels.npy", lab)
    pal = np.array([[90, 60, 40], [150, 40, 35], [70, 30, 25], [220, 205, 170], [120, 80, 50], [160, 160, 170], [60, 90, 200]], np.uint8)
    img = np.zeros((R, R, 3), np.uint8)
    img[valid] = pal[lab]
    Image.fromarray(img[::-1]).save(work / "dbg_labels.png")
    print("LABELS_DONE", dict(zip(NAMES, np.bincount(lab, minlength=7).tolist())))


def cmd_masks(a):
    work, out = Path(a.work), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rz, valid = load(work)
    R = valid.shape[0]
    f = np.load(work / "book_feat.npz")
    P = f["P"]
    x, y, z = P.T
    lab = np.load(work / "labels.npy")
    ridge = np.load(work / "ridge.npy")[valid].astype(np.float64)
    ao = np.load(work / "ao.npy").astype(np.float32)
    ao = ndi.zoom(ao, R / ao.shape[0], order=1)[valid]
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
    for i, n in enumerate(NAMES):
        save("M_" + n, soft((lab == i).astype(float), 1.2))
    cav = sstep(0.95, 0.45, ao)
    save("M_cav", cav)
    save("M_edge", sstep(0.06, 0.20, ridge))
    save("M_grain", sstep(0.45, 0.75, fbm(P, 900.0, 2, 3)))                       # leather pores ~1 mm
    save("M_mottle", sstep(0.45, 0.85, fbm(P, 28.0, 5, 7)) * (0.6 + 0.4 * fbm(P, 300.0, 2, 8)))
    save("M_darkpatch", sstep(0.5, 0.72, fbm(P, 14.0, 4, 47)))
    save("M_crack", sstep(0.90, 0.98, 1 - np.abs(2 * fbm(P, 650.0, 2, 41) - 1)))  # fine dark crackle
    save("M_speck", sstep(0.72, 0.85, vnoise(P, 1400.0, 43)))
    save("M_scratch", sstep(0.93, 0.985, 1 - np.abs(2 * fbm(P, 55.0, 2, 13) - 1)))
    save("M_weave", sstep(0.35, 0.8, 0.5 + 0.5 * np.sin(z * 2 * np.pi / 0.0016 + 0.6 * np.sin((x + y) * 2 * np.pi / 0.0016))))
    save("M_rust", sstep(0.5, 0.78, fbm(P, 70.0, 4, 17)))
    save("M_veins", sstep(0.86, 0.97, 1 - np.abs(2 * fbm(P * np.array([1, 1, 2.2]), 160.0, 4, 23) - 1)))
    save("M_sheets", sstep(0.55, 0.95, 0.5 + 0.5 * np.sin(y * 2 * np.pi / 0.00045 + 6 * fbm(P, 30.0, 2, 29))))
    save("M_grime", np.clip(cav * 0.8 + 0.4 * sstep(0.55, 0.8, fbm(P, 18.0, 3, 31)), 0, 1))
    # v4 detail masks (grimoire): short scratches in four directions, pits, stitches, basket weave, gem blotches
    ns = np.zeros(len(P))
    rng_dirs = [np.array(d, float) / np.linalg.norm(d) for d in ((1, 0, 0.3), (0.2, 1, -0.4), (-0.6, 0.3, 1), (1, -0.8, 0.2))]
    for k, d in enumerate(rng_dirs):
        q = P + np.outer(P @ d, d) * 6.0                  # stretch along d -> strokes
        line = 1 - np.abs(2 * fbm(q, 320.0, 1, 200 + k) - 1)
        ns = np.maximum(ns, sstep(0.94, 0.985, line) * sstep(0.55, 0.7, fbm(P, 90.0, 2, 210 + k)))
    save("M_scratch_fine", ns)
    save("M_wornzone", sstep(0.42, 0.68, fbm(P, 9.0, 4, 220)) * (0.5 + 0.5 * sstep(0.3, 0.7, fbm(P, 60.0, 3, 221))))
    save("M_pits", sstep(0.70, 0.82, fbm(P, 700.0, 2, 230)))
    save("M_dark_speck", sstep(0.78, 0.9, vnoise(P, 900.0, 231)))
    strap = (lab == 4).astype(np.float32)
    inside = ndi.distance_transform_edt(tex(strap) > 0.5)[valid]
    band = sstep(5.5, 6.5, inside) * (1 - sstep(7.5, 8.5, inside))
    dash = sstep(0.2, 0.5, np.sin((x + y + z) * 2 * np.pi / 0.0035))
    save("M_stitch", band * dash * strap)
    p = 0.0009
    u_, v_ = z / p, (y + x) / p
    basket = np.where((np.floor(u_) + np.floor(v_)) % 2 == 0, np.abs(np.sin(np.pi * u_)), np.abs(np.sin(np.pi * v_)))
    save("M_basket", sstep(0.35, 0.95, basket) * (0.7 + 0.3 * fbm(P, 400.0, 2, 240)))
    save("M_fuzz", sstep(0.55, 0.8, fbm(P, 180.0, 3, 241)))
    save("M_gemblot", sstep(0.45, 0.65, fbm(P, 260.0, 4, 250)))
    save("M_gemspot", sstep(0.80, 0.9, fbm(P, 900.0, 2, 251)))
    save("M_pagedirt", sstep(0.4, 0.75, fbm(P, 35.0, 3, 260)))
    # craquelure: distance to the nearest Voronoi cell border in 3D (cells ~4 mm), warped
    def voronoi_edge(Q, cell, seed):
        g = np.floor(Q / cell).astype(np.int64)
        best1 = np.full(len(Q), 1e9)
        best2 = np.full(len(Q), 1e9)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    gg = g + np.array([dx, dy, dz])
                    jitter = np.stack([G["hash3"](gg[:, 0], gg[:, 1], gg[:, 2], seed + k) for k in range(3)], 1)
                    d = np.linalg.norm(Q - (gg + jitter) * cell, axis=1)
                    best2 = np.where(d < best1, best1, np.minimum(best2, d))
                    best1 = np.minimum(best1, d)
        return best2 - best1
    warpc = np.stack([fbm(P, 40.0, 2, 270 + k) for k in range(3)], 1) - 0.5
    edge_d = np.zeros(len(P))
    for i0 in range(0, len(P), 400000):
        sl = slice(i0, i0 + 400000)
        edge_d[sl] = voronoi_edge(P[sl] + warpc[sl] * 0.003, 0.003, 280)
    save("M_craquelure", (1 - sstep(0.0002, 0.0007, edge_d)) * (0.55 + 0.45 * fbm(P, 50.0, 2, 281)))
    pebble = sstep(0.5, 0.8, fbm(P, 1100.0, 2, 290))
    save("M_pebble", pebble)
    band = (lab == 2).astype(np.float32)
    bin_ = ndi.distance_transform_edt(tex(band) > 0.5)[valid]
    save("M_bandstitch", sstep(1.5, 2.5, bin_) * (1 - sstep(4.5, 5.5, bin_)) * sstep(0.1, 0.4, np.sin((x + y + z) * 2 * np.pi / 0.003)) * band)
    save("M_rim", soft(((lab == 5) & (np.abs(x) < 0.03) & (np.abs(z) < 0.045) & (y < 0)).astype(float), 1.0))  # gem setting (bronze), not the corner iron
    # cover border wear: distance to the outer border of the leather plates (Y faces); board edges count as border
    N = f["N"]
    faceY = np.abs(N[:, 1]) > 0.7
    plate = (lab == 0) & faceY
    xmin, xmax = np.percentile(x[plate], [0.2, 99.8])
    zmin, zmax = np.percentile(z[plate], [0.2, 99.8])
    dist = np.clip(np.minimum.reduce([x - xmin, xmax - x, z - zmin, zmax - z]), 0, None)
    near = np.where(faceY, 1 - dist / 0.012, 1.0)
    save("M_border", sstep(0.45, 0.85, near + 0.45 * (fbm(P, 45.0, 3, 300) - 0.5)))
    # definition from the baked normal: concave grooves (tooled lines, seams), a soft grime halo around them and
    # around AO cavities, and convex edges broken into fragments (iron wear without a continuous outline)
    groove = sstep(0.04, 0.14, -ridge)
    save("M_groove", groove * (0.5 + 0.5 * fbm(P, 80.0, 2, 541)))
    save("M_halo", np.clip(soft(np.maximum(groove, cav), 5.0) * 1.6, 0, 1))
    save("M_edgefrag", sstep(0.10, 0.28, ridge) * sstep(0.5, 0.62, fbm(P, 120.0, 3, 320)) * (0.6 + 0.4 * fbm(P, 400.0, 2, 321)))
    # iron: mid-size oxidation blotches and fine pits; gem: thin white veins
    # marbled oxidation: domain-warped fbm with soft, broken edges; pits only inside the marbling, soft
    warp = np.stack([fbm(P, 60.0, 2, 332 + k) for k in range(3)], 1) - 0.5
    marble = fbm(P + warp * 0.006, 140.0, 5, 330)
    save("M_ironmottle", sstep(0.40, 0.68, marble) * (0.55 + 0.45 * fbm(P, 600.0, 2, 334)))
    save("M_ironpits", sstep(0.55, 0.80, fbm(P, 1100.0, 2, 331)) * sstep(0.35, 0.6, marble))
    # gem: broad diffuse inner blotches and a few fine, broken, faint veins
    save("M_gemcloud", sstep(0.38, 0.72, fbm(P + warp * 0.004, 120.0, 4, 342)))
    save("M_gemlight", sstep(0.5, 0.72, fbm(P + warp * 0.003, 220.0, 4, 344)) * sstep(0.35, 0.55, fbm(P, 420.0, 2, 345)))   # milky patches 2-5 mm, broken
    save("M_gemvein", sstep(0.94, 0.985, 1 - np.abs(2 * fbm(P + warp * 0.002, 520.0, 3, 340) - 1)) * sstep(0.4, 0.6, fbm(P, 110.0, 2, 341)))

    def scuffs(cell, per_cell, length, width, keep, seed, chunk=200000):
        """Short curved strokes (quadratic Bezier, 3 segments) scattered in 3D cells, measured in each texel's
        tangent plane so every stroke lies on the surface; keep(c) gives the survival probability by stroke centre."""
        H = G["hash3"]
        out = np.zeros(len(P))
        for i0 in range(0, len(P), chunk):
            Q, Nq = P[i0:i0 + chunk], f["N"][i0:i0 + chunk]
            g = np.floor(Q / cell).astype(np.int64)
            acc = np.zeros(len(Q))
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for dz in (-1, 0, 1):
                        gg = g + np.array([dx, dy, dz])
                        for k in range(per_cell):
                            h = [H(gg[:, 0], gg[:, 1], gg[:, 2], seed + 31 * k + j) for j in range(12)]
                            c = (gg + np.stack(h[0:3], 1)) * cell
                            th, u = h[3] * 2 * np.pi, h[4] * 2 - 1
                            d = np.stack([np.sqrt(1 - u * u) * np.cos(th), np.sqrt(1 - u * u) * np.sin(th), u], 1)
                            L = length[0] + (length[1] - length[0]) * h[5] ** 1.5
                            w = width[0] + (width[1] - width[0]) * h[6]
                            side = np.cross(d, np.stack(h[7:10], 1) - 0.5)
                            side /= np.linalg.norm(side, axis=1, keepdims=True) + 1e-12
                            C = c + side * ((h[10] * 2 - 1) * 0.45 * L)[:, None]
                            A, B = c - d * (L / 2)[:, None], c + d * (L / 2)[:, None]
                            alive = keep(c) > h[11]
                            pts = [A, (4 * A + 4 * C + B) / 9, (A + 4 * C + 4 * B) / 9, B]   # Bezier at t = 0, 1/3, 2/3, 1
                            best = np.full(len(Q), np.inf)
                            for s0, s1 in zip(pts[:-1], pts[1:]):
                                a0 = s0 - ((s0 - Q) * Nq).sum(1, keepdims=True) * Nq        # project onto the texel's tangent plane
                                a1 = s1 - ((s1 - Q) * Nq).sum(1, keepdims=True) * Nq
                                e, v = a1 - a0, Q - a0
                                t = np.clip((v * e).sum(1) / ((e * e).sum(1) + 1e-14), 0, 1)
                                best = np.minimum(best, np.linalg.norm(v - e * t[:, None], axis=1))
                            val = (1 - sstep(w * 0.5 - 0.00008, w * 0.5 + 0.00008, best)) * alive * (0.55 + 0.45 * h[1])
                            acc = np.maximum(acc, val)
            out[i0:i0 + chunk] = acc
        return out
    clusters = lambda c: 0.03 + 0.30 * sstep(0.45, 0.72, fbm(c, 22.0, 3, 360))

    def cached(name, params, fn):
        """Skip a slow mask when its parameters and book_feat.npz did not change since it was written."""
        meta, png = out / (name + ".params.json"), out / (name + ".png")
        key = json.dumps(params, sort_keys=True)
        if png.exists() and meta.exists() and meta.read_text(encoding="utf-8") == key and meta.stat().st_mtime > (work / "book_feat.npz").stat().st_mtime:
            written[name] = "cached"
            return
        save(name, fn())
        meta.write_text(key, encoding="utf-8")
    sp = {"cell": 0.0035, "per_cell": 2, "length": [0.0015, 0.0055], "width": [0.0003, 0.00045], "seed": 361, "clusters": [0.03, 0.30, 0.45, 0.72, 22.0, 360]}
    cached("M_scuff", sp, lambda: scuffs(sp["cell"], sp["per_cell"], tuple(sp["length"]), tuple(sp["width"]), clusters, sp["seed"]))

    # grime of an old, handled book (harmony with the tunic and hat: soot smudges, dust, handling grease, stains)
    bottom = sstep(-0.05, -0.115, z)                                  # soot and dirt rise from the lower edge
    nearedge = np.where(faceY, np.clip(1 - dist / 0.02, 0, 1), 1.0)
    gw = np.stack([fbm(P, 25.0, 2, 410 + k) for k in range(3)], 1) - 0.5
    soot = sstep(0.5, 0.78, fbm(P + gw * 0.012, 16.0, 4, 400) + 0.25 * bottom + 0.2 * nearedge - 0.15)
    save("M_soot", soot * (0.55 + 0.45 * fbm(P, 120.0, 3, 401)))
    save("M_dust", np.clip((groove + 0.6 * cav + 0.4 * np.clip(soft(np.maximum(groove, cav), 5.0) * 1.6, 0, 1)
                            + 0.4 * (N[:, 2] > 0.6)) * (0.35 + 0.65 * fbm(P, 300.0, 2, 402)), 0, 1))
    corner = (np.abs(z) > 0.09) & (x > 0.05)
    save("M_grease", np.clip(sstep(0.055, 0.085, x) * sstep(0.35, 0.65, fbm(P, 30.0, 3, 403)) + 0.5 * corner * fbm(P, 60.0, 2, 407), 0, 1))
    v = fbm(P, 9.0, 3, 404)
    save("M_stain", np.clip(0.9 * sstep(0.62, 0.64, v) * (1 - sstep(0.66, 0.70, v)) + 0.4 * sstep(0.64, 0.70, v), 0, 1)
         * (0.6 + 0.4 * fbm(P, 80.0, 2, 408)))
    save("M_rustcrev", (lab == 5) * sstep(0.45, 0.9, np.clip(1.2 * cav + groove, 0, 1)) * sstep(0.35, 0.65, fbm(P, 200.0, 3, 405)))
    fingers = (x > 0.065) & (np.abs(z) < 0.06)
    save("M_pagesdirt2", (lab == 3) * np.clip(0.6 * sstep(0.4, 0.75, fbm(P, 40.0, 3, 406)) + 0.7 * fingers * sstep(0.45, 0.7, fbm(P, 70.0, 3, 409)) + 0.5 * bottom, 0, 1))

    def voronoi_f12(Q, cell, seed):
        g = np.floor(Q / cell).astype(np.int64)
        b1, b2 = np.full(len(Q), 1e9), np.full(len(Q), 1e9)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    gg = g + np.array([dx, dy, dz])
                    jit = np.stack([G["hash3"](gg[:, 0], gg[:, 1], gg[:, 2], seed + k) for k in range(3)], 1)
                    d = np.linalg.norm(Q - (gg + jit) * cell, axis=1)
                    b2 = np.where(d < b1, b1, np.minimum(b2, d))
                    b1 = np.minimum(b1, d)
        return b1, b2

    def cells_on(region, cell, warp_amp, seed):
        """Voronoi F1, F2 (in cell units) computed only on a label region; elsewhere 1."""
        f1, f2 = np.ones(len(P)), np.ones(len(P))
        ids = np.flatnonzero(region)
        if len(ids):
            a1, a2 = voronoi_f12(P[ids] + warpc[ids] * warp_amp, cell, seed)
            f1[ids], f2[ids] = a1 / cell, a2 / cell
        return f1, f2
    iron = lab == 5
    h1, h2 = cells_on(iron, 0.0012, 0.0008, 500)                     # hammered iron: ~1.2 mm dimples
    flat_iron = iron * (1 - sstep(0.0005, 0.0009, f["relief"]))      # rivet heads stay smooth
    g1, g2 = cells_on(iron, 0.0022, 0.0012, 503)                       # second, coarser hammer scale
    mixh = sstep(0.4, 0.6, fbm(P, 25.0, 2, 504))                       # where the coarse blows dominate
    dimple = np.maximum((1 - sstep(0.05, 0.55, h1)) * (1 - 0.6 * mixh), (1 - sstep(0.05, 0.5, g1)) * mixh)
    save("M_hammer", flat_iron * dimple * (0.55 + 0.45 * fbm(P, 500.0, 2, 501)))
    save("M_hammerrim", flat_iron * np.maximum((1 - sstep(0.0, 0.10, h2 - h1)) * (1 - mixh), (1 - sstep(0.0, 0.08, g2 - g1)) * mixh)
         * sstep(0.35, 0.6, fbm(P, 250.0, 2, 502)))
    rivet = iron & (f["relief"] > 0.0009)
    ri = np.flatnonzero(rivet)
    if len(ri):
        dr = cKDTree(P[ri]).query(P, k=1, distance_upper_bound=0.004)[0]
        base_ring = iron & ~rivet & (dr < 0.004)
        save("M_rivetbase", base_ring * (1 - sstep(0.0005, 0.0025, np.where(np.isfinite(dr), dr, 1))) * sstep(0.35, 0.65, fbm(P, 400.0, 2, 505)))
    me = np.flatnonzero(iron)
    dm = cKDTree(P[me]).query(P, k=1, distance_upper_bound=0.005)[0] if len(me) else np.full(len(P), np.inf)
    save("M_undermetal", (~iron) * (lab != 3) * (1 - sstep(0.0005, 0.004, np.where(np.isfinite(dm), dm, 1))) * (0.5 + 0.5 * fbm(P, 150.0, 2, 506)))
    rv = fbm(P, 12.0, 3, 540)
    rq = np.percentile(rv[lab == 0], 33)                                # calmer zones: ~1/3 of the cover, fewer marks
    save("M_rest", (lab == 0) * (1 - sstep(rq - 0.015, rq + 0.015, rv)))
    for nm, lb, cell, seed in (("M_strapcrack", 4, 0.0026, 510), ("M_bandcrack", 2, 0.0022, 512)):
        c1, c2 = cells_on(lab == lb, cell, 0.002, seed)               # cracked strap leather: polygon cells ~2-3 mm
        save(nm, (lab == lb) * (1 - sstep(0.04, 0.13, c2 - c1)) * (0.55 + 0.45 * fbm(P, 60.0, 2, seed + 1)))
    # light worn border of the boards: thickness faces fully, a broken 0.5-1.8 cm band on the covers, cracked inside
    leatherL = lab == 0
    thick = leatherL & (np.abs(N[:, 1]) < 0.5) & (dist < 0.003)
    reach = 0.005 + 0.014 * fbm(P + warp * 0.02, 18.0, 3, 520)         # abrasion reaches 5-19 mm, irregular
    tt = np.clip(dist / reach, 0, 1.5)
    patches = fbm(P + warp * 0.012, 70.0, 4, 523)
    ab = sstep(0.0, 0.3, (1.0 - tt) + (patches - 0.5) * 1.1)            # solid at the edge, broken patches inwards
    bridges = sstep(0.60, 0.70, fbm(P, 160.0, 3, 524))                  # dark unworn bridges inside the abrasion
    ew = np.where(thick, 1.0 - 0.5 * bridges, ab * faceY * (1 - 0.8 * bridges)) * (0.6 + 0.4 * fbm(P, 300.0, 2, 521))
    save("M_edgewear", leatherL * ew)
    near_e = np.flatnonzero(leatherL & ((dist < 0.03) | thick))          # fine cracks only where they can show
    fine = np.ones(len(P))
    if len(near_e):
        e1, e2 = voronoi_f12(P[near_e] + warpc[near_e] * 0.0015, 0.0014, 525)
        fine[near_e] = (e2 - e1) / 0.0014
    ridged = sstep(0.93, 0.985, 1 - np.abs(2 * fbm(P + warp * 0.004, 140.0, 3, 526) - 1))
    cracks = np.maximum.reduce([1 - sstep(0.0002, 0.0006, edge_d), 0.75 * (1 - sstep(0.03, 0.10, fine)), 0.6 * ridged])
    save("M_edgecrack", leatherL * ew * cracks)
    save("M_edgepits", leatherL * thick * sstep(0.6, 0.75, fbm(P, 900.0, 2, 522)))

    def edge_distance(region):
        """3D distance (m) from each texel of a label region to the nearest texel outside it (UV seams ignored)."""
        out = np.full(len(P), np.inf)
        inside = np.flatnonzero(region)
        if len(inside) == 0:
            return out
        lo, hi = P[inside].min(0) - 0.01, P[inside].max(0) + 0.01
        other = np.flatnonzero(~region & np.all((P > lo) & (P < hi), 1))
        out[inside] = cKDTree(P[other]).query(P[inside], k=1)[0]
        return out

    def stitches(region, inset, half, along, period, seed):
        d = edge_distance(region)
        line = sstep(inset - half - 0.0003, inset - half, d) * (1 - sstep(inset + half, inset + half + 0.0003, d))
        dash = sstep(0.15, 0.55, np.sin(along * 2 * np.pi / period + 0.4 * fbm(P, 300.0, 1, seed)))
        return line * dash * (0.75 + 0.25 * fbm(P, 200.0, 2, seed + 1))
    broken = sstep(0.22, 0.34, fbm(P, 150.0, 2, 353))                 # worn thread: a few stitches missing

    def long_edge_stitches(region, centres, inset, half, along, period, seed):
        """Stitch lines along the long edges of bands that wrap at constant z (straps, spine cords): the inset is
        measured in z from each band's real half-width, so no stitch line crosses the band ends."""
        out_s = np.zeros(len(P))
        cz = np.asarray(centres)
        k = np.argmin(np.abs(z[:, None] - cz[None, :]), axis=1)
        dzc = np.abs(z - cz[k])
        for i in range(len(cz)):
            m = region & (k == i)
            if m.sum() < 50:
                continue
            mw = m & (x > rules.get("strap_x", -1.0)) if region is not lab_band else m
            mw = mw if mw.sum() >= 50 else m
            z_top, z_bot = np.percentile(z[mw], 99.7), np.percentile(z[mw], 0.3)
            d = np.minimum(z_top - z, z - z_bot)
            line = sstep(inset - half - 0.0003, inset - half, d) * (1 - sstep(inset + half, inset + half + 0.0003, d))
            dash = sstep(0.15, 0.55, np.sin(along * 2 * np.pi / period + 0.4 * fbm(P, 300.0, 1, seed)))
            out_s = np.where(m, line * dash * (0.75 + 0.25 * fbm(P, 200.0, 2, seed + 1)), out_s)
        return out_s
    rules = json.loads(Path(a.rules).read_text(encoding="utf-8")) if getattr(a, "rules", None) else None
    lab_band = None
    if rules:
        lab_band = lab == 2
        save("M_stitch3d", long_edge_stitches(lab == 4, rules["strap_z"], 0.0019, 0.00045, x + np.abs(y), 0.0034, 350) * broken)
        save("M_bandstitch3d", long_edge_stitches(lab_band, rules["spine_bands_z"], 0.0014, 0.0003, y - x, 0.003, 352) * broken)
    else:
        save("M_stitch3d", stitches(lab == 4, 0.0019, 0.00045, x + np.abs(y), 0.0034, 350) * broken)
        save("M_bandstitch3d", stitches(lab == 2, 0.0014, 0.0004, y - x, 0.003, 352) * broken)
    # abraded edges are clean: no soot or hand grease over the light worn band; darker cover centre
    save("M_soot", soot * (0.55 + 0.45 * fbm(P, 120.0, 3, 401)) * (1 - 0.85 * ew))
    save("M_grease", np.clip(sstep(0.055, 0.085, x) * sstep(0.35, 0.65, fbm(P, 30.0, 3, 403)) + 0.5 * corner * fbm(P, 60.0, 2, 407), 0, 1) * (1 - ew))
    save("M_center", leatherL * faceY * sstep(0.02, 0.05, dist) * (0.6 + 0.4 * fbm(P, 20.0, 3, 530)))
    print("MASKS_DONE", json.dumps(written))


def cmd_project(a):
    """Project a colour image (e.g. a leather sample) onto the low, per texel, for a stack layer's base_tex.

    Covers (Y faces) get one planar placement each, no repeat when --size >= cover height: the front reads the
    image as seen from -Y, the back as seen from +Y with an offset. Other faces use triplanar with |N|^4 weights.
    The image should tile (offsets wrap). --gain multiplies linear RGB (calibration). Writes T_<name>.png, sRGB.
    """
    work, out = Path(a.work), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    _, valid = load(work)
    R = valid.shape[0]
    f = np.load(work / "book_feat.npz")
    P, N = f["P"], f["N"]
    x, y, z = P.T
    img = np.asarray(Image.open(a.image).convert("RGB"), np.float64) / 255.0
    img = np.where(img <= 0.04045, img / 12.92, ((img + 0.055) / 1.055) ** 2.4)
    if a.prefilter > 0:
        img = ndi.gaussian_filter(img, (a.prefilter, a.prefilter, 0))
    if a.contrast != 1.0 or a.saturation != 1.0:              # tame a busy sample (pages: paper, not bark)
        lum0 = img @ np.array([0.2126, 0.7152, 0.0722])
        img = lum0[..., None] + (img - lum0[..., None]) * a.saturation
        mean0 = img.mean((0, 1))
        img = np.clip(mean0 + (img - mean0) * a.contrast, 0, 1)
    img = img * np.asarray(a.gain)
    H, W = img.shape[:2]

    def sample(u, v):
        rows, cols = (1 - np.mod(v, 1.0)) * H - 0.5, np.mod(u, 1.0) * W - 0.5
        return np.stack([ndi.map_coordinates(img[..., k], [rows, cols], order=1, mode="grid-wrap") for k in range(3)], 1)
    S = a.size
    if S <= 0 or (a.height is not None and a.height <= 0):
        raise ValueError('Projection dimensions must be positive metres')
    mode = a.mode
    w = np.abs(N) ** 4 + 1e-9
    w /= w.sum(1, keepdims=True)
    front = y < 0
    if mode == 'spine':
        # Cylindrical arc length keeps the vertical cloth grain continuous around the spine.
        angle = np.arctan2(y - a.spine_center[1], -(x - a.spine_center[0]))
        su, sv = angle * a.spine_radius / S + 0.5, z / (a.height or S) + 0.5
    elif mode == 'pages':
        # Unroll the exposed rectangular perimeter in XZ. Every edge uses the SAME Y
        # coordinate for page depth, so horizontal leaf lines continue around corners.
        xmin, xmax, zmin, zmax = a.page_bounds
        if xmax <= xmin or zmax <= zmin:
            raise ValueError('Page bounds must be xmin<xmax and zmin<zmax')
        width, height = xmax - xmin, zmax - zmin
        on_x = np.where(N[:, 0] >= 0, width + z - zmin, 2 * width + height + zmax - z)
        on_z = np.where(N[:, 2] < 0, x - xmin, width + height + xmax - x)
        wx, wz = np.abs(N[:, 0]) ** 4 + 1e-9, np.abs(N[:, 2]) ** 4 + 1e-9
        su = (on_x * wx + on_z * wz) / (wx + wz) / S + 0.13
        sv = y / (a.height or S * H / W) + 0.5

    def projected():
        if mode == 'spine':                     # cylinder on the sides, planar XY on the caps (V=z collapses there)
            wz = sstep(0.55, 0.85, np.abs(N[:, 2]))[:, None]
            return sample(su, sv) * (1 - wz) + sample(x / S + 0.37, y / S + 0.61) * wz
        if mode == 'pages':
            return sample(su, sv)
        cy = sample(np.where(front, x / S + 0.5, -x / S + 0.87), np.where(front, z / S + 0.5, z / S + 0.71))
        cx = sample(np.where(N[:, 0] > 0, -y, y) / S + 0.13, z / S + 0.5)
        cz = sample(x / S + 0.5, y / S + 0.29)
        return cx * w[:, :1] + cy * w[:, 1:2] + cz * w[:, 2:3]

    col = projected()
    t = np.zeros((R, R, 3), np.float32)
    t[valid] = col
    pad = ndi.distance_transform_edt(~valid, return_distances=False, return_indices=True)
    t = np.clip(t[pad[0], pad[1]], 0, 1)
    s = np.where(t <= 0.0031308, t * 12.92, 1.055 * t ** (1 / 2.4) - 0.055)
    Image.fromarray((s[::-1] * 255 + 0.5).astype(np.uint8)).save(out / f"T_{a.name}.png")
    # detail masks from the same image: high-pass of luminance (bright lines = scratches/cracks, dark = grain pits)
    lum = img @ np.array([0.2126, 0.7152, 0.0722])
    hp = lum - ndi.gaussian_filter(lum, 6.0, mode="wrap")
    keep, img = img, np.repeat(hp[..., None], 3, 2)
    h = projected()[:, 0]
    img = keep
    scale = np.percentile(np.abs(h), 99) + 1e-9
    lines = sstep(0.12, 0.55, h / scale)
    cluster = sstep(0.42, 0.68, fbm(P, a.cluster_freq, 3, 310))   # where the sample's lines stay bright (scuff clusters)
    for nm, v in (("lines", lines), ("pits", sstep(0.15, 0.6, -h / scale)), ("lines_out", lines * (1 - cluster))):
        m = np.zeros((R, R), np.float32)
        m[valid] = v
        Image.fromarray((m[pad[0], pad[1]][::-1] * 65535 + 0.5).astype(np.uint16)).save(out / f"M_{a.name}_{nm}.png")
    print("PROJECT_DONE", a.name, json.dumps({"mode": mode, "size_m": S, "height_m": a.height, "px_per_cm_source": round(W / S / 100, 1), "gain": a.gain}))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)
    f = sub.add_parser("features")
    f.add_argument("--work", required=True)
    f.add_argument("--high-features", required=True)
    lb = sub.add_parser("labels")
    lb.add_argument("--work", required=True)
    lb.add_argument("--rules", required=True)
    lb.add_argument("--high-features", help="high_feat.npz; needed by the optional bezel rule")
    m = sub.add_parser("masks")
    m.add_argument("--work", required=True)
    m.add_argument("--out", required=True)
    m.add_argument("--rules", help="label rules JSON (strap_z, spine_bands_z) for stitches along long edges")
    pj = sub.add_parser("project")
    pj.add_argument("--work", required=True)
    pj.add_argument("--out", required=True)
    pj.add_argument("--image", required=True)
    pj.add_argument("--name", required=True)
    pj.add_argument("--size", type=float, required=True, help="metres covered by the whole image")
    pj.add_argument("--mode", choices=['leather', 'spine', 'pages'], default='leather')
    pj.add_argument("--height", type=float, help="vertical physical span; pages default preserves image aspect, spine defaults to --size")
    pj.add_argument("--spine-center", type=float, nargs=2, default=[-0.060, 0.0], help="book-space XY centre in metres")
    pj.add_argument("--spine-radius", type=float, default=0.030, help="arc-length radius in metres")
    pj.add_argument("--page-bounds", type=float, nargs=4, default=[-0.074, 0.090, -0.111, 0.111], help="page-block xmin xmax zmin zmax in metres")
    pj.add_argument("--gain", type=float, nargs=3, default=[1.0, 1.0, 1.0])
    pj.add_argument("--prefilter", type=float, default=0.6, help="gaussian sigma in source pixels before sampling")
    pj.add_argument("--contrast", type=float, default=1.0, help="scale colour deviations from the sample mean (linear)")
    pj.add_argument("--saturation", type=float, default=1.0, help="scale chroma around the luminance (linear)")
    pj.add_argument("--cluster-freq", type=float, default=22.0, help="1/m; M_<name>_lines_out = lines outside the clusters")
    a = p.parse_args()
    {"features": cmd_features, "labels": cmd_labels, "masks": cmd_masks, "project": cmd_project}[a.command](a)


if __name__ == "__main__":
    main()
