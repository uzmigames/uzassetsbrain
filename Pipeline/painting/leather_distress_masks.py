"""Distressed-leather masks computed per texel in 3D (positions/normals of the low), for the leather family (22 r6 pilot).
Reads the work dir of garment_material_masks.py fields (raster.npz with the metal split in L) and an exposure mask
(M_expo from normal_detail_masks.py leather_family). Writes 16-bit padded PNGs in the same orientation as the other masks.
  python leather_distress_masks.py --work W --out OUT --rules R.json [--expo M_expo.png] [--loops-only MASK.png ...]
Rules (lengths in metres, frequencies per metre):
  {"axis_point": [x,y,z], "axis_dir": [x,y,z], "inner_range": [0.15, -0.25],          # inner face excluded (optional)
   "cracks": [{"name": "M_crack_open", "cell_m": 0.0045, "width_m": [0.00015, 0.0006], "width_freq": 700.0,
               "warp_m": 0.0012, "warp_freq": 200.0, "break_freq": 260.0, "break_range": [0.42, 0.58],
               "junction": [0.08, 0.2], "junction_keep": 0.25, "seed": 101, "rim_m": 0.00025}],   # rim_m optional
   "mottle": {"freq": 160.0, "octaves": 3, "warp_m": 0.002, "light_range": [0.55, 0.72], "dark_range": [0.45, 0.28], "seed": 131},
   "abrasion": {"freq": 1300.0, "range": [0.72, 0.8], "expo_floor": 0.25, "cluster_freq": 120.0, "cluster_range": [0.35, 0.6], "seed": 151}}
  abrasion with "mode": "scratch" (needs axis_point/axis_dir) draws elongated marks instead of fbm flecks:
   {"mode": "scratch", "cell_m": 0.0012, "len_m": [0.0008, 0.0025], "width_m": [0.00012, 0.0003], "keep": 0.5,
    "dir_jitter_deg": 35.0, "expo_floor": 0.25, "cluster_freq": 120.0, "cluster_range": [0.35, 0.6], "seed": 151}
Masks:
  <crack name>  OPEN crack lines: edges of 3D Voronoi cells on a warped position, kept where an fbm "break" field passes
                (most cells do not close), with the zones around Voronoi vertices removed except with probability
                junction_keep (fewer crossings, dead ends), and a width varying along each line between width_m[0] and [1].
  <crack name>_rim  (with rim_m) the lifted edge beside each crack: the same line widened by rim_m on each side, minus the
                crack itself (a thin band on both sides, same breaks and junctions), for a lighter rim that catches light.
  M_mottle_light / M_mottle_dark  tonal mottling: warped fbm (3-10 mm at the defaults), lighter and darker patches;
                optional "light_freq"/"light_octaves" give the light patches their own finer noise.
  M_abrasion    small light flecks: high-frequency fbm above a threshold, density raised by the exposure mask; in
                "scratch" mode, one short tapered segment per 3D grid cell (kept with probability keep x density), drawn in
                the tangent plane along the tube's circumferential direction (axis x normal) turned by a random angle up to
                dir_jitter_deg: elongated marks roughly along the straps wrapped round the tube.
Each crack mask also gets a closed-cell check (printed and in the summary): on the leather texels (UV islands only), the
crack binarised at 0.5; a background component fully enclosed by crack pixels (not touching the leather boundary,
>= 20 texels) is a closed cell. Reported: crack components, those enclosing at least one cell, closed cells per cm2.
--loops-only runs only that check on existing mask PNGs (e.g. an earlier round's crack layers, max-combined).
  M_convex (rule "convexity": {"blur_px": 3.0, "range": [0.53, 0.62], "exclude_stitch_px": 2, "expo_mix": 0.3}, needs
                --curvature <UzPainter Curvature map PNG>, optional --stitch M_stitch.png): raised curvature of the baked
                curvature map, blurred, without the stitch beads, optionally weighted by the exposure mask; drives a
                burnish roughness drop so highlights follow the form.
  Hammered metal (opt-in rule "hammer", pauldron 19/20 pilot; not leather-specific: on a piece without the metal split
  in L and without axis_point every valid texel is used): a list of dimple fields
   [{"name": "M_hammer", "cell_m": 0.004, "radius_m": [0.0012, 0.003], "depth": [0.35, 1.0], "gate_m": 0.0012,
     "keep": 1.0, "seed": 201}, ...]
                one jittered 3D point per grid cell of cell_m (kept with probability keep), each with its own radius and
                depth; a texel takes the deepest dimple whose point lies within gate_m of its tangent plane (so the two
                faces of a thin plate get independent dents) and within the radius in that plane. Profile 1 - (d/r)^2
                with a soft edge; value = depth (0..1), for a negative Height and a slight albedo darkening."""
import argparse, json, runpy, numpy as np
from pathlib import Path
from PIL import Image
from scipy import ndimage as ndi


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


p = argparse.ArgumentParser(); p.add_argument('--work', required=True); p.add_argument('--out'); p.add_argument('--rules', required=True)
p.add_argument('--expo'); p.add_argument('--loops-only', nargs='+'); p.add_argument('--curvature'); p.add_argument('--stitch')
a = p.parse_args(); work = Path(a.work)
R = json.loads(Path(a.rules).read_text(encoding='utf-8'))
G = runpy.run_path(str(Path(__file__).with_name('garment_material_masks.py')), run_name='lib')
rz = np.load(work / 'raster.npz'); valid = rz['tri_id'] >= 0
lea = 1 - sstep(0.4, 0.6, np.clip(rz['L'], 0, 1))
if 'axis_point' in R:
    A, ax = np.array(R['axis_point'], float), np.array(R['axis_dir'], float); ax /= np.linalg.norm(ax)
    q = rz['P'] - A; q = q - (q @ ax)[..., None] * ax; q /= np.linalg.norm(q, axis=-1, keepdims=True) + 1e-12
    ir = R.get('inner_range', [0.15, -0.25]); inner = sstep(ir[0], ir[1], (rz['N'] * q).sum(-1))
else:
    inner = np.zeros(valid.shape)
lv_full = np.where(valid, lea * (1 - inner), 0)
texel_m = None
P3 = rz['P'][valid].astype(np.float64)
uvpos = np.argwhere(valid)
if len(P3) > 1:   # mean texel size in metres, from neighbouring texels along rows (for the per-cm2 count)
    Pf = rz['P'].astype(np.float64); dx = np.linalg.norm(Pf[:, 1:] - Pf[:, :-1], axis=-1); ok = valid[:, 1:] & valid[:, :-1]
    texel_m = float(np.median(dx[ok]))


def loops(mask_img):
    """closed-cell check on a mask in raster orientation (0-1)"""
    reg = lv_full > 0.5
    crack = (mask_img > 0.5) & reg
    lab, n = ndi.label(crack, structure=np.ones((3, 3)))
    bg = reg & ~crack; blab, bn = ndi.label(bg)
    touch = set(np.unique(blab[ndi.binary_dilation(~reg) & bg]).tolist())
    sizes = ndi.sum(bg, blab, range(1, bn + 1))
    cells = [i + 1 for i in range(bn) if (i + 1) not in touch and sizes[i] >= 20]
    closing = set()
    if cells:
        cellmask = np.isin(blab, cells); ring = ndi.binary_dilation(cellmask, structure=np.ones((3, 3))) & crack
        closing = set(np.unique(lab[ring]).tolist()) - {0}
    area_cm2 = reg.sum() * (texel_m * 100) ** 2 if texel_m else None
    return {"crack_components": int(n), "components_enclosing_a_cell": len(closing),
            "closed_fraction": round(len(closing) / max(n, 1), 4), "closed_cells": len(cells),
            "closed_cells_per_cm2": round(len(cells) / area_cm2, 3) if area_cm2 else None, "crack_cover": round(float(crack.sum() / max(reg.sum(), 1)), 4)}


if a.loops_only:
    m = np.max([np.asarray(Image.open(f)).astype(np.float64)[::-1] / 65535 for f in a.loops_only], axis=0)
    print('LOOPS', json.dumps(loops(m))); raise SystemExit(0)
out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
pad = ndi.distance_transform_edt(~valid, return_distances=False, return_indices=True)
written = {}


def save(name, v):
    full = np.zeros(valid.shape); full[valid] = np.clip(v, 0, 1) * lv_full[valid]
    img = full[pad[0], pad[1]]
    Image.fromarray((img[::-1] * 65535 + 0.5).astype(np.uint16)).save(out / (name + '.png')); written[name] = round(float(full[valid].mean()), 4)
    return full


def vor3(X, cell, seed):
    """F1, F2, F3 distances to jittered 3D feature points"""
    c0 = np.floor(X / cell).astype(np.int64); F = np.full((len(X), 3), np.inf)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                cc = c0 + np.array([dx, dy, dz]); j = np.stack([G['hash3'](cc[:, 0], cc[:, 1], cc[:, 2], seed + k) for k in range(3)], 1)
                d = np.linalg.norm(X - (cc + j) * cell, axis=1)
                F = np.sort(np.concatenate([F, d[:, None]], 1), axis=1)[:, :3]
    return F[:, 0], F[:, 1], F[:, 2]


report = {}
for C in R.get('cracks', []):
    sd = int(C.get('seed', 101)); cell = float(C['cell_m'])
    wp = np.stack([G['fbm'](P3, float(C.get('warp_freq', 200.0)), 2, sd + 10 + k) for k in range(3)], 1) - 0.5
    X = P3 + wp * 2 * float(C.get('warp_m', 0.0012))
    f1, f2, f3 = vor3(X, cell, sd)
    w0, w1 = C.get('width_m', [0.00015, 0.0006])
    width = w0 + (w1 - w0) * sstep(0.3, 0.7, G['fbm'](P3, float(C.get('width_freq', 700.0)), 2, sd + 20))
    line = 1 - sstep(0.5 * width, width, f2 - f1)          # F2-F1 ~ twice the distance to the cell edge
    brk = sstep(*C.get('break_range', [0.42, 0.58]), G['fbm'](P3, float(C.get('break_freq', 260.0)), 3, sd + 30))
    j0, j1 = C.get('junction', [0.08, 0.2])
    # keep a vertex zone only where a value noise at ~0.6 cell is below junction_keep (a fraction of the junctions survive)
    jzone = 1 - sstep(j0 * cell, j1 * cell, f3 - f2)
    jkeep = (G['vnoise'](X, 1.0 / (0.6 * cell), sd + 40) < float(C.get('junction_keep', 0.25))).astype(float)
    v = line * brk * (1 - jzone * (1 - jkeep))
    full = save(C['name'], v); report[C['name']] = loops(full)
    if 'rim_m' in C:
        wide = width + 2 * float(C['rim_m'])
        rim = np.clip((1 - sstep(0.5 * wide, wide, f2 - f1)) - line, 0, 1) * brk * (1 - jzone * (1 - jkeep))
        save(C['name'] + '_rim', rim)
if 'mottle' in R:
    Mo = R['mottle']; sd = int(Mo.get('seed', 131))
    wp = np.stack([G['fbm'](P3, float(Mo.get('freq', 160.0)) * 0.5, 2, sd + k) for k in range(3)], 1) - 0.5
    n = G['fbm'](P3 + wp * 2 * float(Mo.get('warp_m', 0.002)), float(Mo.get('freq', 160.0)), int(Mo.get('octaves', 3)), sd + 5)
    nl = n
    if 'light_freq' in Mo:   # light patches on their own, finer noise (dark patches keep freq)
        nl = G['fbm'](P3 + wp * 2 * float(Mo.get('warp_m', 0.002)), float(Mo['light_freq']), int(Mo.get('light_octaves', 2)), sd + 9)
    save('M_mottle_light', sstep(*Mo.get('light_range', [0.55, 0.72]), nl))
    save('M_mottle_dark', sstep(*Mo.get('dark_range', [0.45, 0.28]), n))
if 'abrasion' in R:
    Ab = R['abrasion']; sd = int(Ab.get('seed', 151))
    expo = np.ones(len(P3))
    if a.expo:
        expo = (np.asarray(Image.open(a.expo)).astype(np.float64)[::-1] / 65535)[valid]
    fl = float(Ab.get('expo_floor', 0.25))
    clus = sstep(*Ab.get('cluster_range', [0.35, 0.6]), G['fbm'](P3, float(Ab.get('cluster_freq', 120.0)), 2, sd + 7))
    dens = np.clip((fl + (1 - fl) * expo) * (0.4 + 0.6 * clus), 0, 1)
    if Ab.get('mode') == 'scratch':
        Nv = rz['N'][valid].astype(np.float64); Nv /= np.linalg.norm(Nv, axis=1, keepdims=True) + 1e-12
        circ = np.cross(ax, Nv); circ /= np.linalg.norm(circ, axis=1, keepdims=True) + 1e-12; side = np.cross(Nv, circ)
        sc = float(Ab.get('cell_m', 0.0012)); L0, L1 = Ab.get('len_m', [0.0008, 0.0025]); W0, W1 = Ab.get('width_m', [0.00012, 0.0003])
        jit = np.radians(float(Ab.get('dir_jitter_deg', 35.0))); keep = float(Ab.get('keep', 0.5))
        c0 = np.floor(P3 / sc).astype(np.int64); scr = np.zeros(len(P3))
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    c = c0 + np.array([dx, dy, dz]); h = lambda k: G['hash3'](c[:, 0], c[:, 1], c[:, 2], sd + 200 + k)
                    a0 = (c + np.stack([h(0), h(1), h(2)], 1)) * sc
                    ang = (h(3) * 2 - 1) * jit; ut = np.cos(ang)[:, None] * circ + np.sin(ang)[:, None] * side
                    ln = L0 + (L1 - L0) * h(4); wd = W0 + (W1 - W0) * h(5); on = h(6) < keep * dens
                    w_ = P3 - a0; w_ = w_ - (w_ * Nv).sum(1)[:, None] * Nv          # in the texel's tangent plane
                    tpar = np.clip((w_ * ut).sum(1) + 0.5 * ln, 0, ln)
                    d = np.linalg.norm(w_ + (0.5 * ln - tpar)[:, None] * ut, axis=1)
                    taper = sstep(0, 0.2, tpar / ln) * sstep(1, 0.8, tpar / ln)
                    scr = np.maximum(scr, on * (1 - sstep(0.5 * wd, wd, d)) * taper * (0.6 + 0.4 * h(7)))
        save('M_abrasion', scr)
    else:
        nz = G['fbm'](P3, float(Ab.get('freq', 1300.0)), 2, sd)
        r0, r1 = Ab.get('range', [0.72, 0.8])
        save('M_abrasion', sstep(r0, r1, nz + 0.12 * (dens - 0.5)) * dens)
if 'hammer' in R:         # hammered metal: jittered 3D dimples measured in each texel's tangent plane
    Nh = rz['N'][valid].astype(np.float64); Nh /= np.linalg.norm(Nh, axis=1, keepdims=True) + 1e-12
    for Hm in R['hammer']:
        sd = int(Hm.get('seed', 201)); hc = float(Hm['cell_m']); R0, R1 = Hm.get('radius_m', [0.0012, 0.003])
        D0, D1 = Hm.get('depth', [0.35, 1.0]); gate = float(Hm.get('gate_m', 0.3 * hc)); keep = float(Hm.get('keep', 1.0))
        c0 = np.floor(P3 / hc).astype(np.int64); dep = np.zeros(len(P3))
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    c = c0 + np.array([dx, dy, dz]); h = lambda k: G['hash3'](c[:, 0], c[:, 1], c[:, 2], sd + k)
                    w_ = P3 - (c + np.stack([h(0), h(1), h(2)], 1)) * hc
                    dn = (w_ * Nh).sum(1); dt = np.linalg.norm(w_ - dn[:, None] * Nh, axis=1)
                    rad = R0 + (R1 - R0) * h(3); q = dt / rad
                    prof = np.clip(1 - q * q, 0, 1) * sstep(1.0, 0.8, q) * sstep(gate, 0.7 * gate, np.abs(dn))
                    dep = np.maximum(dep, (h(5) < keep) * (D0 + (D1 - D0) * h(4)) * prof)
        save(Hm['name'], dep)
if 'convexity' in R:      # raised curvature for a burnish roughness drop: UzPainter's baked Curvature map (0.5 = flat)
    Cv = R['convexity']
    if not a.curvature: raise SystemExit('convexity needs --curvature (the UzPainter Curvature mesh map exported as PNG)')
    cu = np.asarray(Image.open(a.curvature).convert('RGB')).astype(np.float64).mean(2)[::-1] / 255
    w = valid.astype(float); bl = float(Cv.get('blur_px', 3.0))
    cb = ndi.gaussian_filter(cu * w, bl) / np.maximum(ndi.gaussian_filter(w, bl), 1e-6)
    cvx = sstep(*Cv.get('range', [0.53, 0.62]), cb)
    if a.stitch and Cv.get('exclude_stitch_px', 0):
        st = np.asarray(Image.open(a.stitch)).astype(np.float64)[::-1] / 65535
        cvx = cvx * (1 - ndi.maximum_filter((st > 0.3).astype(float), size=2 * int(Cv['exclude_stitch_px']) + 1))
    if a.expo and Cv.get('expo_mix', 0):
        ex = np.asarray(Image.open(a.expo)).astype(np.float64)[::-1] / 65535; m_ = float(Cv['expo_mix'])
        cvx = cvx * (1 - m_ + m_ * ex)
    save('M_convex', cvx[valid])
print('LEATHER_DISTRESS_MASKS_DONE', json.dumps({'texel_m': texel_m, 'means': written, 'closed_cells': report}))
