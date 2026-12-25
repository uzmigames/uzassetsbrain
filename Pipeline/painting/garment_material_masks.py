"""3D-space material masks for a garment low mesh, written into its validated UV.

Every mask is evaluated per texel from the 3D position and normal of the low mesh,
so patterns stay continuous across UV islands whatever their cuts or rotation.
Run with a Python that has NumPy, SciPy and Pillow (not Blender's).

  fields     low.npz [+ highnormal.npy] -> raster.npz, ridge.npy, rim_sd.npy, geo.npz
  masks      fields + ao.npy + recipe   -> M_*.png (16-bit, padded) in --out
  composite  stack JSON + M_*.png       -> preview_{BaseColor,Roughness,Metallic,Height}.png

Inputs come from garment_blender_io.py extract. Distances are metres, Z is up.
The work directory is temporary: everything in it can be regenerated.
Recipe values default to the 18-Tunica study; pass --recipe to override per piece.
"""
import argparse
import heapq
import json
import time
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

DEFAULTS = {
    "fields": {
        "ridge_sigma_px": [0.8, 6.0],
        "hem": {"z_max": 0.60, "seed_inward_z": 0.30, "grow_inward_z": -0.10, "grow_steps": 3, "min_run_m": 0.10,
                "ray_cone": 0.15, "ray_max_m": 0.45, "seed_votes": 4, "grow_votes": 3},
        "convexity_iterations": 8,
    },
    "masks": {
        "outer_transition_m": [-0.0010, 0.0012],
        "pores": {"pitch_m": 0.0046, "radius": [0.20, 0.42], "seed": 7, "warp_m": 0.003, "warp_freq": 45, "direction_power": 28},
        "fiber": {"freq": 230.0, "range": [0.48, 0.78], "seed": 101},
        "stains": {"blob": [9.0, 0.52, 0.72, 0.45], "blob_small": [26.0, 0.58, 0.76, 0.35], "streak": [42.0, 0.16, 0.57, 0.76, 0.55],
                   "speck": [130.0, 0.70, 0.80, 0.5]},
        "dye_freq": 5.0,
        "edge_band": {"width_m": 0.026, "inset_m": [0.004, 0.007], "motif_period_m": 0.021, "line": [0.035, 0.085], "wear": [38.0, 0.30, 0.55]},
        "piping": {"ridge": [0.11, 0.24], "rim_exclusion_m": [0.0045, 0.008], "bead_freq": 300.0, "wear_freq": 22.0,
                   "suppress_z": [[1.09, 1.12, 1.18, 1.21, 0.85]], "soften": [0.7, 1.7]},
        "hem_band": {"width_m": 0.062, "inset_m": [0.003, 0.006], "axis_xy": [0.0, 0.045], "arc_radius_m": 0.40, "cell_m": 0.0135,
                     "rows_m": [0.007, 0.010, 0.046, 0.050], "hole": [0.15, 0.27], "ring": [0.37, 0.03, 0.08], "line_m": 0.055,
                     "line_width_m": [0.0008, 0.0026]},
        "fray": {"width_m": [0.0035, 0.0085], "freq": 160.0, "tips_m": [0.004, 0.022], "tips_z": [0.60, 0.20]},
        "hem_dirt": {"z": [0.66, 0.14], "power": 1.4, "freq": 14.0},
        "cavity": {"ao": [0.95, 0.45], "valley_m": [0.0, -0.010], "valley_weight": 0.6},
        "ridge_wear": {"convexity_m": [0.008, 0.020], "freq": 60.0},
    },
}


def deep_update(base, extra):
    out = dict(base)
    for key, value in (extra or {}).items():
        out[key] = deep_update(base[key], value) if isinstance(value, dict) and isinstance(base.get(key), dict) else value
    return out


def load_recipe(path, key):
    if not path:
        return DEFAULTS
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    for part in (key.split(".") if key else []):
        data = data[part]
    return deep_update(DEFAULTS, data)


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def hash3(ix, iy, iz, seed):
    u = np.uint64
    h = (ix.astype(u) * u(374761393) + iy.astype(u) * u(668265263) + iz.astype(u) * u(2246822519) + u(seed) * u(3266489917)) & u(0xFFFFFFFF)
    h = ((h ^ (h >> u(13))) * u(1274126177)) & u(0xFFFFFFFF)
    h = h ^ (h >> u(16))
    return (h & u(0xFFFF)).astype(np.float64) / 65535.0


def vnoise(p, freq, seed):
    q = p * freq + 1000.0
    i = np.floor(q).astype(np.int64)
    f = q - i
    u = f * f * (3 - 2 * f)
    acc = np.zeros(len(p))
    for dx in (0, 1):
        wx = u[:, 0] if dx else 1 - u[:, 0]
        for dy in (0, 1):
            wy = u[:, 1] if dy else 1 - u[:, 1]
            for dz in (0, 1):
                wz = u[:, 2] if dz else 1 - u[:, 2]
                acc += wx * wy * wz * hash3(i[:, 0] + dx, i[:, 1] + dy, i[:, 2] + dz, seed)
    return acc


def fbm(p, freq, octaves, seed, gain=0.5):
    acc = np.zeros(len(p))
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        acc += amp * vnoise(p, freq * (2 ** o), seed + o * 17)
        tot += amp
        amp *= gain
    return acc / tot


# ---------------------------------------------------------------- fields

def rasterize(low, res):
    """Per-texel triangle, barycentrics, position, corner normal, lining value and UV island."""
    co, lt, lv, uv, cn, lining = (low[k] for k in ("co", "lt", "lv", "uv", "cn", "lining"))
    count = len(lt)
    tv = lv[lt]
    uvp = uv[lt] * res
    tri_id = -np.ones((res, res), np.int32)
    bary = np.zeros((res, res, 3), np.float32)
    for t in range(count):
        p = uvp[t]
        x0 = max(int(np.floor(p[:, 0].min() - 0.5)), 0)
        x1 = min(int(np.ceil(p[:, 0].max() + 0.5)), res - 1)
        y0 = max(int(np.floor(p[:, 1].min() - 0.5)), 0)
        y1 = min(int(np.ceil(p[:, 1].max() + 0.5)), res - 1)
        if x1 < x0 or y1 < y0:
            continue
        X, Y = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        (ax, ay), (bx, by), (cx, cy) = p
        den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(den) < 1e-9:
            continue
        w0 = ((by - cy) * (X - cx) + (cx - bx) * (Y - cy)) / den
        w1 = ((cy - ay) * (X - cx) + (ax - cx) * (Y - cy)) / den
        w2 = 1 - w0 - w1
        ins = (w0 >= -1e-4) & (w1 >= -1e-4) & (w2 >= -1e-4)
        if not ins.any():
            continue
        tri_id[y0:y1 + 1, x0:x1 + 1][ins] = t
        bary[y0:y1 + 1, x0:x1 + 1][ins] = np.stack([w0[ins], w1[ins], w2[ins]], -1)
    valid = tri_id >= 0
    tid = tri_id[valid]
    b = bary[valid]
    P = np.zeros((res, res, 3), np.float32)
    N = np.zeros((res, res, 3), np.float32)
    L = np.zeros((res, res), np.float32)
    P[valid] = (co[tv[tid]] * b[..., None]).sum(1)
    n = (cn[lt[tid]] * b[..., None]).sum(1)
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    N[valid] = n
    L[valid] = (lining[tv[tid]] * b).sum(1)
    # UV islands: triangles joined across edges that share both vertices and UVs
    parent = np.arange(count)

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    edges = {}
    uvq = np.round(uv[lt] * 1e6).astype(np.int64)
    for t in range(count):
        for k in range(3):
            a = (tv[t, k], tuple(uvq[t, k]))
            c = (tv[t, (k + 1) % 3], tuple(uvq[t, (k + 1) % 3]))
            key = (a, c) if a < c else (c, a)
            if key in edges:
                ra, rb = find(edges[key]), find(t)
                if ra != rb:
                    parent[ra] = rb
            else:
                edges[key] = t
    roots = np.array([find(t) for t in range(count)])
    uniq, isl_of_tri = np.unique(roots, return_inverse=True)
    island = -np.ones((res, res), np.int32)
    island[valid] = isl_of_tri[tid]
    return {"tri_id": tri_id, "bary": bary, "P": P, "N": N, "L": L, "island": island, "isl_of_tri": isl_of_tri, "islands": len(uniq)}


def ridge_from_normal(normal_rgb, valid, island, sigmas):
    """Sharp convex lines of the high: divergence of the tangent normal (OpenGL), band-passed inside each island."""
    nx = normal_rgb[..., 0] * 2 - 1
    ny = normal_rgb[..., 1] * 2 - 1

    def dcent(a, axis):
        f = np.roll(a, -1, axis)
        bk = np.roll(a, 1, axis)
        okf = valid & np.roll(valid, -1, axis) & (np.roll(island, -1, axis) == island)
        okb = valid & np.roll(valid, 1, axis) & (np.roll(island, 1, axis) == island)
        return np.where(okf & okb, (f - bk) * 0.5, np.where(okf, f - a, np.where(okb, a - bk, 0)))

    def blur_in(a, sigma):
        w = ndi.gaussian_filter(valid.astype(np.float32), sigma)
        v = ndi.gaussian_filter(np.where(valid, a, 0).astype(np.float32), sigma)
        return np.where(valid, v / np.maximum(w, 1e-6), 0)

    div = dcent(nx, 1) + dcent(ny, 0)
    return (blur_in(div, sigmas[0]) - blur_in(div, sigmas[1])).astype(np.float32)


class MeshGraph:
    def __init__(self, co, tv):
        self.co, self.tv, self.nv = co, tv, len(co)
        self.adj = [[] for _ in range(self.nv)]
        self.edges = set()
        for a, b, c in tv:
            for u, v in ((a, b), (b, c), (c, a)):
                if (u, v) not in self.edges and (v, u) not in self.edges:
                    self.edges.add((u, v))
                    w = float(np.linalg.norm(co[u] - co[v]))
                    self.adj[u].append((v, w))
                    self.adj[v].append((u, w))

    def dijkstra(self, init):
        dist = np.full(self.nv, 1e9)
        pq = []
        for node, dd in init:
            if dd < dist[node]:
                dist[node] = dd
                heapq.heappush(pq, (dd, node))
        while pq:
            d, u = heapq.heappop(pq)
            if d > dist[u]:
                continue
            for v, w in self.adj[u]:
                if d + w < dist[v]:
                    dist[v] = d + w
                    heapq.heappush(pq, (d + w, v))
        return dist


def rim_signed_distance(graph, lining):
    """Geodesic distance to the outer/lining boundary: positive on the outer cloth, negative on the lining."""
    co = graph.co
    init = []
    for u, v in graph.edges:
        lu, lv_ = lining[u] - 0.5, lining[v] - 0.5
        if lu * lv_ < 0:
            t = lu / (lu - lv_)
            w = float(np.linalg.norm(co[u] - co[v]))
            init += [(u, t * w), (v, (1 - t) * w)]
    dist = graph.dijkstra(init)
    return np.where(lining > 0.5, -dist, dist)


def hem_distance(graph, lining, cfg):
    """Distance to the true hem: outer rim vertices with cloth above them and open air below."""
    co, tv, nv, adj = graph.co, graph.tv, graph.nv, graph.adj
    ls = lining - 0.5
    crossing = [(u, v) for (u, v) in graph.edges if ls[u] * ls[v] < 0]
    rim_all = graph.dijkstra([(int(u), 0.0) for u, v in crossing] + [(int(v), 0.0) for u, v in crossing])
    is_rim = np.zeros(nv, bool)
    for u, v in crossing:
        is_rim[u if ls[u] < 0 else v] = True
    inward_z = np.zeros(nv)
    for v in np.nonzero(is_rim)[0]:
        acc = np.zeros(3)
        for u, w in adj[v]:
            if ls[u] < 0 and not is_rim[u]:
                acc += (co[u] - co[v]) / max(w, 1e-9)
        n_ = np.linalg.norm(acc)
        inward_z[v] = acc[2] / n_ if n_ > 0 else 0.0
    T0, T1, T2 = co[tv[:, 0]], co[tv[:, 1]], co[tv[:, 2]]

    def free_below(origins, direction):
        e1, e2 = T1 - T0, T2 - T0
        pv = np.cross(direction, e2)
        det = (e1 * pv).sum(1)
        ok = np.abs(det) > 1e-12
        inv = np.where(ok, 1.0 / np.where(ok, det, 1), 0)
        free = np.ones(len(origins), bool)
        for i0 in range(0, len(origins), 256):
            o = origins[i0:i0 + 256]
            tvec = o[:, None, :] - T0[None]
            u = (tvec * pv[None]).sum(2) * inv
            qv = np.cross(tvec, e1[None])
            v = (qv * direction[None, None]).sum(2) * inv
            t = (qv * e2[None]).sum(2) * inv
            hit = ok[None] & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 0.004) & (t < cfg["ray_max_m"])
            free[i0:i0 + 256] = ~hit.any(1)
        return free

    rim_idx = np.nonzero(is_rim)[0]
    votes = np.zeros(len(rim_idx))
    c = cfg["ray_cone"]
    for d in ((0, 0, -1), (c, 0, -1), (-c, 0, -1), (0, c, -1), (0, -c, -1)):
        d = np.array(d, float) / np.linalg.norm(d)
        votes += free_below(co[rim_idx] + d * 0.002, d)
    seed_free = np.zeros(nv, bool)
    seed_free[rim_idx[votes >= cfg["seed_votes"]]] = True
    grow_free = np.zeros(nv, bool)
    grow_free[rim_idx[votes >= cfg["grow_votes"]]] = True
    low_z = co[:, 2] < cfg["z_max"]
    hemlike = seed_free & (inward_z > cfg["seed_inward_z"]) & low_z
    cand = grow_free & (inward_z > cfg["grow_inward_z"]) & low_z      # tooth sides between seeds
    for _ in range(cfg["grow_steps"]):
        grow = np.zeros(nv, bool)
        for v in np.nonzero(hemlike)[0]:
            for u, w in adj[v]:
                if cand[u] and not hemlike[u]:
                    grow[u] = True
        hemlike |= grow
    comp = -np.ones(nv, int)
    runs = []
    for v in np.nonzero(hemlike)[0]:
        if comp[v] >= 0:
            continue
        stack = [v]
        comp[v] = len(runs)
        length = 0.0
        members = [v]
        while stack:
            x = stack.pop()
            for u, w in adj[x]:
                if hemlike[u] and comp[u] < 0:
                    comp[u] = len(runs)
                    stack.append(u)
                    members.append(u)
                    length += w
        runs.append((length, members))
    keep = np.zeros(nv, bool)
    for length, members in runs:
        if length >= cfg["min_run_m"]:
            keep[members] = True
    d_hem = graph.dijkstra([(int(v), float(rim_all[v])) for v in np.nonzero(keep)[0]])
    stats = {"rim_vertices": int(is_rim.sum()), "hem_runs": len(runs), "hem_runs_kept": int(sum(1 for l, m in runs if l >= cfg["min_run_m"])),
             "hem_vertices": int(keep.sum())}
    return d_hem, rim_all, is_rim, stats


def convexity(graph, lv, cn, iterations):
    """Displacement of the low from a Laplacian-smoothed copy, along the vertex normal: pleat crests > 0."""
    co, nv = graph.co, graph.nv
    vn = np.zeros((nv, 3))
    np.add.at(vn, lv, cn.astype(np.float64))
    vn /= np.linalg.norm(vn, axis=1, keepdims=True) + 1e-12
    ed = np.array(list(graph.edges))
    deg = np.bincount(ed.ravel(), minlength=nv).astype(np.float64)
    s = co.copy()
    for _ in range(iterations):
        acc = np.zeros_like(s)
        np.add.at(acc, ed[:, 0], s[ed[:, 1]])
        np.add.at(acc, ed[:, 1], s[ed[:, 0]])
        s = 0.5 * s + 0.5 * acc / deg[:, None]
    return ((co - s) * vn).sum(1)


def cmd_fields(args):
    work = Path(args.work)
    cfg = load_recipe(args.recipe, args.recipe_key)["fields"]
    low = dict(np.load(work / "low.npz"))
    res = args.resolution
    t0 = time.time()
    rz = rasterize(low, res)
    valid = rz["tri_id"] >= 0
    np.savez(work / "raster.npz", tri_id=rz["tri_id"], P=rz["P"], N=rz["N"], L=rz["L"], island=rz["island"], isl_of_tri=rz["isl_of_tri"],
             bary=rz["bary"].astype(np.float16))
    report = {"resolution": res, "coverage": float(valid.mean()), "islands": int(rz["islands"])}
    normal_path = work / "highnormal.npy"
    if normal_path.exists():
        ridge = ridge_from_normal(np.load(normal_path), valid, rz["island"], cfg["ridge_sigma_px"])
        np.save(work / "ridge.npy", ridge)
        report["ridge_percentiles"] = np.percentile(ridge[valid], [50, 90, 97, 99, 99.7]).round(4).tolist()
    else:
        print("no highnormal.npy: ridge.npy skipped (piping mask will be empty)")
    co = low["co"].astype(np.float64)
    tv = low["lv"][low["lt"]]
    graph = MeshGraph(co, tv)
    lining = low["lining"]
    tid = rz["tri_id"][valid]
    bary = rz["bary"][valid]

    def to_tex(vattr):
        return (vattr[tv[tid]] * bary).sum(1).astype(np.float32)

    sd = rim_signed_distance(graph, lining)
    SD = np.zeros((res, res), np.float32)
    SD[valid] = to_tex(sd)
    np.save(work / "rim_sd.npy", SD)
    d_hem, rim_all, is_rim, stats = hem_distance(graph, lining, cfg["hem"])
    conv = convexity(graph, low["lv"], low["cn"], cfg["convexity_iterations"])
    np.savez(work / "geo.npz", sd_hem=to_tex(d_hem), sd_other=to_tex(rim_all), conv=to_tex(conv), d_hem=d_hem, is_rim=is_rim)
    report.update(stats)
    report["convexity_percentiles_m"] = np.percentile(conv, [5, 25, 50, 75, 95]).round(5).tolist()
    report["seconds"] = round(time.time() - t0, 1)
    (work / "fields_report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print("FIELDS_DONE", json.dumps(report))


# ---------------------------------------------------------------- masks

def cmd_masks(args):
    work, out = Path(args.work), Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    M = load_recipe(args.recipe, args.recipe_key)["masks"]
    rz = np.load(work / "raster.npz")
    tri_id = rz["tri_id"]
    res = tri_id.shape[0]
    valid = tri_id >= 0
    Pv = rz["P"][valid].astype(np.float64)
    Nv = rz["N"][valid].astype(np.float64)
    SD = np.load(work / "rim_sd.npy")[valid].astype(np.float64)
    ridge = np.load(work / "ridge.npy")[valid].astype(np.float64) if (work / "ridge.npy").exists() else np.zeros(len(Pv))
    geo = np.load(work / "geo.npz")
    sd_hem = geo["sd_hem"].astype(np.float64)
    conv = geo["conv"].astype(np.float64)
    z = Pv[:, 2]
    n = len(Pv)
    padding = ndi.distance_transform_edt(~valid, return_distances=False, return_indices=True)

    def tex(v):
        a = np.zeros((res, res), np.float32)
        a[valid] = v
        return a

    def pad(a):   # nearest-valid fill so bilinear sampling and mips never read background
        return a[padding[0], padding[1]]

    written = {}

    def save(name, v):
        a = pad(tex(np.clip(v, 0, 1)))
        Image.fromarray((a[::-1] * 65535 + 0.5).astype(np.uint16)).save(out / (name + ".png"))
        written[name] = round(float(np.mean(v)), 5)

    t0 = time.time()
    outer = sstep(M["outer_transition_m"][0], M["outer_transition_m"][1], SD)      # 1 outer cloth, 0 lining
    # honeycomb pores, multi-planar: 13 projection directions keep stretch under ~12%
    pc = M["pores"]
    wf = pc["warp_freq"]
    warp = np.stack([vnoise(Pv, wf, 11), vnoise(Pv, wf, 12), vnoise(Pv, wf, 13)], 1) - 0.5
    Pw = Pv + warp * pc["warp_m"]
    dirs = np.array([[1, 0, 0], [0, 1, 0], [0, 0, 1], [1, 1, 0], [1, -1, 0], [1, 0, 1], [1, 0, -1], [0, 1, 1], [0, 1, -1],
                     [1, 1, 1], [1, 1, -1], [1, -1, 1], [-1, 1, 1]], np.float64)
    dirs /= np.linalg.norm(dirs, axis=1, keepdims=True)
    wk = np.abs(Nv @ dirs.T) ** pc["direction_power"]
    wk /= wk.sum(1, keepdims=True)
    pores = np.zeros(n)
    for k, d in enumerate(dirs):
        m = wk[:, k] > 1e-3
        if not m.any():
            continue
        up = np.array([0, 0, 1.0]) if abs(d[2]) < 0.9 else np.array([0, 1.0, 0])
        e2 = up - (up @ d) * d
        e2 /= np.linalg.norm(e2)
        e1 = np.cross(e2, d)
        a, b = Pw[m] @ e1, Pw[m] @ e2
        q = a / pc["pitch_m"]
        r = b / (pc["pitch_m"] * 0.866)
        row = np.floor(r)
        qq = q + 0.5 * (row % 2)
        col = np.floor(qq)
        dx = (qq % 1.0) - 0.5
        dy = ((r % 1.0) - 0.5) * 0.866
        dist = np.sqrt(dx * dx + dy * dy)
        rnd = hash3(col.astype(np.int64), row.astype(np.int64), np.zeros(len(a), np.int64), pc["seed"] + k)
        pores[m] += wk[m, k] * (1 - sstep(pc["radius"][0], pc["radius"][1], dist)) * (0.25 + 0.75 * rnd)
    fc = M["fiber"]
    fiber = sstep(fc["range"][0], fc["range"][1], fbm(Pv, fc["freq"], 2, fc["seed"])) * (1 - pores)
    # stains: soft blobs, vertical streaks and specks
    sc = M["stains"]
    f1 = fbm(Pv + 0.03 * (warp[:, [1, 2, 0]]), sc["blob"][0], 4, 21)
    f2 = fbm(Pv, sc["blob_small"][0], 3, 31)
    streak = sstep(sc["streak"][2], sc["streak"][3], fbm(Pv * np.array([1.0, 1.0, sc["streak"][1]]), sc["streak"][0], 3, 111))
    speck = sstep(sc["speck"][1], sc["speck"][2], vnoise(Pv, sc["speck"][0], 121))
    stains = np.clip(sstep(sc["blob"][1], sc["blob"][2], f1) * sc["blob"][3] + sstep(sc["blob_small"][1], sc["blob_small"][2], f2) * sc["blob_small"][3]
                     + sc["streak"][4] * streak + sc["speck"][3] * speck, 0, 1)
    dye = fbm(Pv, M["dye_freq"], 3, 41)
    # hem band with lace, measured from the true hem
    hc = M["hem_band"]
    hem_zone = 1 - sstep(0.9, 1.0, sd_hem / hc["width_m"])
    hemband = outer * hem_zone * sstep(hc["inset_m"][0], hc["inset_m"][1], sd_hem)
    theta = np.arctan2(Pv[:, 1] - hc["axis_xy"][1], Pv[:, 0] - hc["axis_xy"][0])
    t_h = theta * hc["arc_radius_m"]
    la = sd_hem / hc["cell_m"]
    lb = t_h / hc["cell_m"] + 0.5 * (np.floor(la) % 2)
    ldd = np.sqrt(((lb % 1.0) - 0.5) ** 2 + ((la % 1.0) - 0.5) ** 2)
    rows = hc["rows_m"]
    lace_rows = sstep(rows[0], rows[1], sd_hem) * sstep(rows[3], rows[2], sd_hem)
    lace_holes = hemband * lace_rows * (1 - sstep(hc["hole"][0], hc["hole"][1], ldd)) * sstep(0.30, 0.50, fbm(Pv, 30.0, 2, 131))
    lace_rings = hemband * lace_rows * (1 - sstep(hc["ring"][1], hc["ring"][2], np.abs(ldd - hc["ring"][0])))
    hem_line = hemband * (1 - sstep(hc["line_width_m"][0], hc["line_width_m"][1], np.abs(sd_hem - hc["line_m"]))) \
        * (0.5 + 0.5 * sstep(0.30, 0.55, vnoise(Pv, 300.0, 62)))
    rw = M["ridge_wear"]
    ridgewear = outer * sstep(rw["convexity_m"][0], rw["convexity_m"][1], conv) * (0.45 + 0.55 * fbm(Pv, rw["freq"], 2, 141))
    cv = M["cavity"]
    valley = sstep(cv["valley_m"][0], cv["valley_m"][1], conv)
    # edge band with a worn embroidered motif (follows rim distance and height)
    ec = M["edge_band"]
    sig = np.clip(SD / ec["width_m"], 0, 1)
    band = outer * (1 - sstep(0.90, 1.0, SD / ec["width_m"])) * sstep(ec["inset_m"][0], ec["inset_m"][1], SD) * (1 - hem_zone)
    zig = np.abs(((z / ec["motif_period_m"]) % 1.0) - 0.5) * 2
    l1 = 1 - sstep(ec["line"][0], ec["line"][1], np.abs(sig - (0.22 + 0.56 * zig)))
    l2 = 1 - sstep(ec["line"][0], ec["line"][1], np.abs(sig - (0.78 - 0.56 * zig)))
    embro = band * np.maximum(l1, l2) * sstep(ec["wear"][1], ec["wear"][2], fbm(Pv, ec["wear"][0], 3, 51))
    # piping: sharp convex lines of the high, not the rim fold itself
    pp = M["piping"]
    pip_raw = sstep(pp["ridge"][0], pp["ridge"][1], ridge) * sstep(pp["rim_exclusion_m"][0], pp["rim_exclusion_m"][1], np.abs(SD))
    beads = 0.55 + 0.45 * sstep(0.30, 0.55, vnoise(Pv, pp["bead_freq"], 61))
    wear = sstep(0.22, 0.42, fbm(Pv, pp["wear_freq"], 3, 71))
    keep = np.ones(n)
    for z0, z1, z2, z3, amount in pp["suppress_z"]:      # gathered folds (a waist tie) are not piping
        keep = keep * (1 - amount * sstep(z0, z1, z) * sstep(z3, z2, z))
    piping = pip_raw * beads * (0.35 + 0.65 * wear) * keep
    # frayed rim
    fr = M["fray"]
    fw = fr["width_m"][0] + fr["width_m"][1] * vnoise(Pv, fr["freq"], 81)
    fray = 1 - sstep(0.0, 1.0, np.abs(SD) / fw)
    tips = (1 - sstep(fr["tips_m"][0], fr["tips_m"][1], np.abs(SD))) * sstep(fr["tips_z"][0], fr["tips_z"][1], z)
    fray = np.clip(fray + 0.6 * tips * (0.4 + 0.6 * vnoise(Pv, 90.0, 82)), 0, 1)
    # hem dirt: height and rim proximity, broken by noise
    hd = M["hem_dirt"]
    hem = np.clip(sstep(hd["z"][0], hd["z"][1], z) ** hd["power"] * (0.25 + 0.95 * fbm(Pv, hd["freq"], 4, 91)) + 0.5 * tips, 0, 1)
    ao_path = work / "ao.npy"
    if ao_path.exists():
        ao = np.load(ao_path).astype(np.float32)
        ao = ndi.zoom(ao, res / ao.shape[0], order=1)[valid]
        cav = np.clip(np.maximum(sstep(cv["ao"][0], cv["ao"][1], ao), cv["valley_weight"] * valley), 0, 1)
    else:
        print("no ao.npy: cavity uses pleat valleys only")
        cav = np.clip(cv["valley_weight"] * valley, 0, 1)
    piping = np.clip(ndi.gaussian_filter(pad(tex(piping)), pp["soften"][0])[valid] * pp["soften"][1], 0, 1)
    for name, v in (("M_fiber", fiber), ("M_hemband", hemband), ("M_laceholes", lace_holes), ("M_lacerings", lace_rings), ("M_hemline", hem_line),
                    ("M_ridgewear", ridgewear), ("M_lining", 1 - outer), ("M_dyeinv", 1 - dye), ("M_cav", cav), ("M_pores", pores),
                    ("M_stains", stains), ("M_band", band), ("M_embro", embro), ("M_piping", piping), ("M_fray", fray), ("M_hem", hem)):
        save(name, v)
    (out / "masks_report.json").write_text(json.dumps({"mean": written, "seconds": round(time.time() - t0, 1)}, indent=1), encoding="utf-8")
    print("MASKS_DONE", json.dumps(written))


# ---------------------------------------------------------------- composite

def cmd_composite(args):
    """Numpy composite of the same layer list the UzPainter stack uses. Matches UzPainter's linear mixing closely."""
    work, masks_dir, out = Path(args.work), Path(args.masks), Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    valid = np.load(work / "raster.npz")["tri_id"] >= 0
    res = valid.shape[0]
    S = json.loads(Path(args.stack).read_text(encoding="utf-8"))
    for part in (args.stack_key.split(".") if args.stack_key else []):
        S = S[part]
    cache = {}

    def mask(name):
        if name not in cache:
            cache[name] = (np.asarray(Image.open(masks_dir / (name + ".png")), np.float32)[::-1] / 65535.0)[valid].astype(np.float64)
        return cache[name]

    def lin(c):
        c = np.asarray(c, np.float64)
        return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)

    def srgb(x):
        x = np.clip(x, 0, 1)
        return np.where(x <= 0.0031308, x * 12.92, 1.055 * x ** (1 / 2.4) - 0.055)

    n = int(valid.sum())
    col = np.zeros((n, 3))
    rough = np.zeros(n)
    metal = np.zeros(n)
    height = np.zeros(n)
    for G in S["groups"]:
        c = np.zeros((n, 3))
        r = np.zeros(n)
        me = np.zeros(n)
        h = np.zeros(n)
        for L in [x for x in S["layers"] if x["group"] == G["key"]]:
            m = np.ones(n) if L["mask"] is None else mask(L["mask"])
            if L.get("base_tex"):                         # UV-space sRGB colour map in the masks folder
                if L["base_tex"] not in cache:
                    t = np.asarray(Image.open(masks_dir / (L["base_tex"] + ".png")).convert("RGB"), np.float64)[::-1] / 255.0
                    cache[L["base_tex"]] = lin(t[valid])
                base = cache[L["base_tex"]]
            else:
                base = lin(L["base"])
            c += (base - c) * (m * L.get("op", 1.0))[:, None]
            if "rough" in L:
                r += (L["rough"] - r) * m
            if "metal" in L:
                me += (L["metal"] - me) * m
            if "height" in L:
                h += L["height"] * m                      # UzPainter adds Height (Linear Dodge)
        gm = np.ones(n) if G["mask"] is None else mask(G["mask"])
        col += (c - col) * gm[:, None]
        rough += (r - rough) * gm
        metal += (me - metal) * gm
        height = height + (h - height) * gm if G.get("replace_height") else height + h * gm
    padding = ndi.distance_transform_edt(~valid, return_distances=False, return_indices=True)

    def tex(v, channels):
        a = np.zeros((res, res, channels) if channels > 1 else (res, res), np.float32)
        a[valid] = v
        return a[padding[0], padding[1]][::-1]

    Image.fromarray((srgb(tex(col, 3)) * 255 + 0.5).astype(np.uint8)).save(out / "preview_BaseColor.png")
    Image.fromarray((np.clip(tex(rough, 1), 0, 1) * 255 + 0.5).astype(np.uint8)).save(out / "preview_Roughness.png")
    Image.fromarray((np.clip(tex(metal, 1), 0, 1) * 255 + 0.5).astype(np.uint8)).save(out / "preview_Metallic.png")
    Image.fromarray((np.clip(tex(0.5 + height * args.height_gain, 1), 0, 1) * 65535 + 0.5).astype(np.uint16)).save(out / "preview_Height.png")
    print("COMPOSITE_DONE", json.dumps({"mean_srgb": (srgb(col.mean(0)) * 255).round().tolist(), "layers": len(S["layers"])}))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    f = sub.add_parser("fields")
    f.add_argument("--work", required=True)
    f.add_argument("--resolution", type=int, default=4096)
    m = sub.add_parser("masks")
    m.add_argument("--work", required=True)
    m.add_argument("--out", required=True)
    for p in (f, m):
        p.add_argument("--recipe", help="JSON with overrides of DEFAULTS; a piece report.json works with --recipe-key")
        p.add_argument("--recipe-key", help="dotted path inside the recipe file, e.g. painting_v9.mask_recipe")
    c = sub.add_parser("composite")
    c.add_argument("--work", required=True)
    c.add_argument("--stack", required=True)
    c.add_argument("--stack-key", help="dotted path inside the stack file, e.g. painting_v9.stack")
    c.add_argument("--masks", required=True)
    c.add_argument("--out", required=True)
    c.add_argument("--height-gain", type=float, default=6.0, help="preview-only scale of the summed Height around mid grey")
    args = parser.parse_args()
    {"fields": cmd_fields, "masks": cmd_masks, "composite": cmd_composite}[args.command](args)


if __name__ == "__main__":
    main()
