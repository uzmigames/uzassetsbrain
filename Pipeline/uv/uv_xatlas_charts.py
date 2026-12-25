"""Organic UV charts + parametrization with xatlas (runs in Tools/mesh-venv, not in Blender).

  Tools/mesh-venv/Scripts/python.exe Pipeline/uv/uv_xatlas_charts.py --tris _tmp/<agent>/low_tris.npz
      --out _tmp/<agent>/low_xa.npz [--max-cost 4] [--iterations 2] [--resolution 4096] [--padding 16]
      [--texels-per-unit 3060 --normal-deviation-weight 1]

Input: `uv_xatlas_apply.py export` (world-space triangles of the low). Output: per-corner UVs in the input corner
order, for `uv_xatlas_apply.py apply`. Only the charts and their parametrization are used downstream: xatlas packs
a non-square atlas with its own padding, so normalization and the final pack are done in Blender
(normalize_uv_islands.py, uv_fold_repair_pack.py --mode pack). Chain and pitfalls: skill professional-uv,
"Variant: full anatomy (00-Corpo, skeleton)".
With --texels-per-unit, xatlas packs the charts itself into as many square pages of --resolution as that density needs
(texels per metre; 30 px/cm = 3000), with winding fixed so no chart is mirrored; the output then carries the page of
every face ("page") and per-page utilization, and the UVs are final (part_low_uv_blender.py --unwrap xatlas-pages).
xatlas mirrors about half of the charts (fix_winding off keeps the corner order, not the orientation): apply
un-mirrors them. Option names are camelCase in the Python binding (bruteForce, not bruteforce).
"""
import argparse
import json
import time

import numpy as np
import xatlas


def dilate(mask, disk):
    """Binary dilation of mask by the boolean structuring element disk (odd square), numpy only (Tools/mesh-venv has
    no SciPy)."""
    r = disk.shape[0] // 2
    padded = np.pad(mask, r)
    out = np.zeros_like(mask)
    h, w = mask.shape
    for dy, dx in np.argwhere(disk):
        out |= padded[dy:dy + h, dx:dx + w]
    return out


def correlate_valid(image, kernel):
    """Valid-mode correlation of image with kernel through the FFT (sum of image * kernel at every placement)."""
    ih, iw = image.shape
    kh, kw = kernel.shape
    sh, sw = ih + kh - 1, iw + kw - 1
    f = np.fft.irfft2(np.fft.rfft2(image, (sh, sw)) * np.fft.rfft2(kernel[::-1, ::-1], (sh, sw)), (sh, sw))
    return f[kh - 1:ih, kw - 1:iw]


def raster(tri, shape, origin=(0, 0)):
    """Boolean coverage of triangles given in pixel coordinates (n, 3, 2: x right, y down) over an array of shape,
    whose pixel (0, 0) sits at origin; a pixel is covered when its centre is inside or on a triangle."""
    m = np.zeros(shape, bool)
    h, w = shape
    for t in tri:
        x0 = max(int(np.floor(t[:, 0].min())) - origin[0], 0); x1 = min(int(np.ceil(t[:, 0].max())) - origin[0], w - 1)
        y0 = max(int(np.floor(t[:, 1].min())) - origin[1], 0); y1 = min(int(np.ceil(t[:, 1].max())) - origin[1], h - 1)
        if x1 < x0 or y1 < y0:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + origin[0] + 0.5, np.arange(y0, y1 + 1) + origin[1] + 0.5)
        (ax, ay), (bx, by), (cx, cy) = t
        d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(d) < 1e-12:
            continue
        l0 = ((by - cy) * (gx - cx) + (cx - bx) * (gy - cy)) / d
        l1 = ((cy - ay) * (gx - cx) + (ax - cx) * (gy - cy)) / d
        inside = (l0 >= -1e-3) & (l1 >= -1e-3) & (1 - l0 - l1 >= -1e-3)
        m[y0:y1 + 1, x0:x1 + 1] |= inside
    # charts thinner than a pixel still claim their pixels: the vertices themselves
    v = np.floor(tri.reshape(-1, 2)).astype(int) - np.array(origin)
    ok = (v[:, 0] >= 0) & (v[:, 0] < w) & (v[:, 1] >= 0) & (v[:, 1] < h)
    m[v[ok, 1], v[ok, 0]] = True
    return m


def unmirror_pages(uv, page, chart, res, gap_px, forced=()):
    """Flip every mirrored chart (negative signed UV area) back about its own centre, keeping gap_px (at res) to every
    other chart: first across the vertical axis, else the horizontal one, else at the first free place of any page,
    else on a new page. `forced` charts (faces xatlas left without a page, laid flat at the density) are not mirrored
    and go straight to the first free place. uv (faces, 3, 2) in 0-1 per page; returns uv, page and counts. Works on a
    raster of res/2."""
    R = res // 2
    gap = max(1, int(round(gap_px / 2)))
    disk = np.hypot(*np.mgrid[-gap:gap + 1, -gap:gap + 1]) <= gap
    uv = uv.copy(); page = page.copy()
    t = uv
    area = (t[:, 1, 0] - t[:, 0, 0]) * (t[:, 2, 1] - t[:, 0, 1]) - (t[:, 2, 0] - t[:, 0, 0]) * (t[:, 1, 1] - t[:, 0, 1])
    faces_of = {}
    for f, c in enumerate(chart):
        faces_of.setdefault(int(c), []).append(f)
    forced = [int(c) for c in forced]
    mirrored = [c for c, fs in faces_of.items() if area[fs].sum() < 0 and c not in forced] + forced
    owner = {k: np.full((R, R), -1, np.int64) for k in np.unique(page)}

    def px(tri):
        return np.stack([tri[..., 0] * R, (1 - tri[..., 1]) * R], -1)
    for c, fs in faces_of.items():
        m = raster(px(uv[fs]), (R, R))
        owner[int(page[fs[0]])][m] = c
    counts = {'mirrored': len(mirrored) - len(forced), 'unplaced': len(forced), 'flipped_u': 0, 'flipped_v': 0,
              'moved': 0, 'new_pages': 0}

    def clear_of_others(own, mask, c, origin):
        y0, x0 = origin[1], origin[0]
        sub_ = own[y0:y0 + mask.shape[0], x0:x0 + mask.shape[1]]
        other = (sub_ >= 0) & (sub_ != c)
        return not (dilate(mask, disk) & other).any()
    for c in mirrored:
        fs = faces_of[c]
        k = int(page[fs[0]])
        own = owner[k]
        tri = uv[fs]
        lo, hi = tri.reshape(-1, 2).min(0), tri.reshape(-1, 2).max(0)
        centre = (lo + hi) / 2
        own[own == c] = -1
        placed = False
        for axis, key in (() if c in forced else ((0, 'flipped_u'), (1, 'flipped_v'))):
            cand = tri.copy()
            cand[..., axis] = 2 * centre[axis] - cand[..., axis]
            p_ = px(cand)
            ox, oy = max(int(np.floor(p_[..., 0].min())) - gap, 0), max(int(np.floor(p_[..., 1].min())) - gap, 0)
            ex, ey = min(int(np.ceil(p_[..., 0].max())) + gap + 1, R), min(int(np.ceil(p_[..., 1].max())) + gap + 1, R)
            mask = raster(p_, (ey - oy, ex - ox), (ox, oy))
            if clear_of_others(own, mask, c, (ox, oy)):
                uv[fs] = cand
                own[oy:ey, ox:ex][mask] = c
                counts[key] += 1
                placed = True
                break
        if placed:
            continue
        cand = tri.copy()
        if c not in forced:
            cand[..., 0] = 2 * centre[0] - cand[..., 0]
        p_ = px(cand)
        lo_p = np.floor(p_.reshape(-1, 2).min(0)).astype(int)
        size = np.ceil(p_.reshape(-1, 2).max(0)).astype(int) - lo_p + 1
        local = raster(p_, (size[1], size[0]), (lo_p[0], lo_p[1]))
        grown = dilate(np.pad(local, gap), disk)
        for kk in [k for k in owner if k >= 0] + ['new']:
            if kk == 'new':
                kk = max(owner) + 1
                owner[kk] = np.full((R, R), -1, np.int64)
                counts['new_pages'] += 1
            busy = (owner[kk] >= 0).astype(np.float32)
            hits = correlate_valid(busy, grown.astype(np.float32))
            free = np.argwhere(hits < 0.5)
            if len(free):
                y, x = free[0]
                shift = np.array([x + gap - lo_p[0], y + gap - lo_p[1]], np.float64)
                p_new = p_ + shift
                uv[fs] = np.stack([p_new[..., 0] / R, 1 - p_new[..., 1] / R], -1)
                page[fs] = kk
                ys, xs = np.nonzero(local)
                owner[kk][ys + int(y) + gap, xs + int(x) + gap] = c
                counts['moved'] += 1
                break
    return uv, page, counts


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--tris", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--max-cost", type=float, default=4.0, help="chart growth cost (higher: fewer, larger charts)")
    p.add_argument("--iterations", type=int, default=2)
    p.add_argument("--resolution", type=int, default=4096)
    p.add_argument("--padding", type=int, default=16)
    p.add_argument("--texels-per-unit", type=float, default=0.0,
                   help="texels per metre: pack into square pages of --resolution at this density (0: one atlas)")
    p.add_argument("--brute-force", action="store_true",
                   help="exhaustive packing (tighter, but over 12 min for the robe's cloth at 4096: off by default)")
    p.add_argument("--max-chart-area", type=float, default=0.0,
                   help="largest chart area in the input units squared (m2); 0 = no limit. A simple low makes charts "
                        "larger than one tile holds at the density floor")
    p.add_argument("--max-boundary-length", type=float, default=0.0,
                   help="longest chart boundary in the input units (m); 0 = no limit. Pages: a chart longer than one "
                        "page at the density cannot be placed (xatlas leaves it without a page)")
    p.add_argument("--normal-deviation-weight", type=float, default=2.0,
                   help="chart cost of normal deviation (lower: larger charts across gentle folds)")
    a = p.parse_args()
    d = np.load(a.tris)
    V, F = d["V"], d["F"]
    atlas = xatlas.Atlas()
    atlas.add_mesh(V, F)
    co = xatlas.ChartOptions()
    co.max_cost = a.max_cost
    co.max_iterations = a.iterations
    co.normal_deviation_weight = a.normal_deviation_weight
    if a.max_chart_area > 0:
        co.max_chart_area = a.max_chart_area
    if a.max_boundary_length > 0:
        co.max_boundary_length = a.max_boundary_length
    pages = a.texels_per_unit > 0
    co.fix_winding = pages
    po = xatlas.PackOptions()
    po.resolution = a.resolution
    po.padding = a.padding
    po.bilinear = True
    po.rotate_charts = True
    po.bruteForce = a.brute_force
    if pages:
        po.texels_per_unit = a.texels_per_unit
    t = time.time()
    atlas.generate(co, po)
    vmap, idx, uvs = atlas[0]
    corners = idx.reshape(-1, 3)
    if bool((vmap[corners] == F).all()):
        order = corners
    else:
        # fixed winding swaps corners: find, for every input corner, the output corner of the same vertex
        out_v = vmap[corners]
        pos = np.argmax(out_v[:, None, :] == F[:, :, None], axis=2)
        if not bool((np.take_along_axis(out_v, pos, 1) == F).all()):
            raise SystemExit("xatlas output corners do not match the input faces: cannot map UVs back to the low")
        order = np.take_along_axis(corners, pos, 1)
    extra = {}
    if pages:
        page_of_vertex = np.asarray(atlas.get_mesh_vertex_assignment(0)[0])
        extra["page"] = page_of_vertex[order[:, 0]].astype(np.int32)
    uv_out = uvs[order].astype(np.float64)
    if pages:
        chart_of_vertex = np.asarray(atlas.get_mesh_vertex_assignment(0)[1], np.int64)
        chart = chart_of_vertex[order[:, 0]]
        chart = np.where(chart < 10_000_000, chart, -1 - np.arange(len(chart)))   # faces without a chart: alone
        page = extra["page"].astype(np.int64)
        lost = np.flatnonzero((page < 0) | (page >= 1000))              # unsigned "none" read as int32 is -1
        if len(lost) > 0.002 * len(page):
            raise SystemExit(f"xatlas left {len(lost)} faces without a page: their charts do not fit one page at this "
                             "density; lower --max-boundary-length")
        for f in lost:                                                  # a few faces: each laid flat at the density
            p0, p1, p2 = V[F[f]].astype(np.float64)
            e1, e2 = p1 - p0, p2 - p0
            L = max(np.linalg.norm(e1), 1e-9)
            cx = float(e1 @ e2) / L
            cy = float(np.sqrt(max(e2 @ e2 - cx * cx, 0.0)))
            uv_out[f] = np.array([[0, 0], [L, 0], [cx, cy]]) * a.texels_per_unit / a.resolution
            chart[f] = -1 - f
            page[f] = -1
        uv_out, page, fixed = unmirror_pages(uv_out, page, chart, a.resolution, 2 * a.padding,
                                             forced=[-1 - f for f in lost])
        if (page < 0).any():
            raise SystemExit("faces without a page remain after placement")
        extra["page"] = page.astype(np.int32)
        extra["unmirror"] = np.array(json.dumps(fixed))
    np.savez(a.out, uv=uv_out.astype(np.float32), atlas_wh=np.array([atlas.width, atlas.height]), **extra)
    util = [round(float(u), 3) for u in np.ravel(atlas.utilization)]
    print("XATLAS_CHARTS", json.dumps({"charts": atlas.chart_count, "atlas_size": [atlas.width, atlas.height],
                                       "pages": int(atlas.atlas_count), "utilization": util,
                                       "seconds": round(time.time() - t, 1), "max_cost": a.max_cost,
                                       "iterations": a.iterations, "texels_per_unit": a.texels_per_unit,
                                       "unmirror": json.loads(str(extra["unmirror"])) if "unmirror" in extra else None}))


if __name__ == "__main__":
    main()
