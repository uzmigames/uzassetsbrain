"""V-shaped leather strap (two clean bands of rectangular section) coming out from under a central piece (gem/buckle) and
lying on the support's front envelope (clothing + body) up to under the shoulder pads; new UV in straight strips.
CATALOG_JSON_BEGIN
{
  "schema": 2,
  "id": "retopology-strap-band-builder",
  "stages": ["geometry", "uv"],
  "status": "candidate",
  "runtime": "System Python 3; numpy, scipy",
  "inputs": {
    "support": "npz with 18_v/18_f (clothing) and 00_v/00_f (body) in world space (dump of the approved support)",
    "piece": "npz of the old piece with uv, lt, lv, pz (part_zone per face: 0 strap, !=0 central piece), v (world) — dump of the previous version's .blend"
  },
  "outputs": {"npz": "v, f, uv per corner, pz and side (apply in Blender with put24v4/strap_band_apply), cols (UV strips per side)"},
  "effects": {"files": "writes only --out", "shared_app": false},
  "usage": "python Pipeline/retopology/strap_band_builder.py --support S.npz --piece P.npz --out O.npz [--width 0.016 --thickness 0.0025 --end-x 0.172 --segs 56]",
  "archetypes": ["leather-strap-belt"],
  "limits": ["Specific design: symmetric V with the central piece at x=0; the strap's z height comes from the previous version", "The central piece is moved rigidly to sit on the strap; check the gem afterwards", "No high for the straps: the relief comes from the painting"]
}
CATALOG_JSON_END
"""
import argparse
import numpy as np
from scipy.spatial import cKDTree
from scipy.ndimage import gaussian_filter1d

ap = argparse.ArgumentParser(); ap.add_argument("--support", required=True); ap.add_argument("--piece", required=True); ap.add_argument("--out", required=True)
ap.add_argument("--width", type=float, default=0.016); ap.add_argument("--thickness", type=float, default=0.0025)
ap.add_argument("--end-x", type=float, default=0.172); ap.add_argument("--segs", type=int, default=56)
A = ap.parse_args()
S = np.load(A.support)
d = np.load(A.piece)
uv0, lt0, lv0, pz0, V = d["uv"], d["lt"], d["lv"], d["pz"], d["v"]


def samp(Vv, F, step=0.0015):
    T = Vv[F]
    a = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1) / 2
    n = np.maximum(1, (a / step ** 2).astype(int))
    idx = np.repeat(np.arange(len(F)), n)
    r1, r2 = np.random.default_rng(0).random((2, len(idx)))
    m = r1 + r2 > 1
    r1[m], r2[m] = 1 - r1[m], 1 - r2[m]
    T = T[idx]
    return T[:, 0] + r1[:, None] * (T[:, 1] - T[:, 0]) + r2[:, None] * (T[:, 2] - T[:, 0])


sup = np.vstack([samp(S["18_v"], S["18_f"]), samp(S["00_v"], S["00_f"])])
kxz = cKDTree(sup[:, [0, 2]])


def unit(a):
    return a / (np.linalg.norm(a, axis=-1, keepdims=True) + 1e-12)


def front_y(x, z, r=0.006):
    idx = kxz.query_ball_point([x, z], r)
    return sup[idx, 1].min() if idx else np.nan


W, TH, CLEAR, NSEG = A.width, A.thickness, 0.0012, A.segs

# ---- gem: back sits on top of the strap layer (strap is between gem and sternum)
gemF = pz0 != 0
gv = np.unique(lv0[gemF])
G = V[gv]
gy = np.array([front_y(x, z, 0.004) for x, z in G[:, [0, 2]]])
strap_y_gem = np.nanmin(gy) - CLEAR - TH / 2               # strap mid-plane under the gem
gshift = (strap_y_gem - TH / 2 - 0.0004) - G[:, 1].max()   # gem back just in front of the strap
Vn = V.copy()
Vn[gv, 1] += gshift
G = Vn[gv]
gc = G.mean(0)
half_w_gem = np.abs(G[:, 0] - gc[0]).max()
verts = list(G)
vmap = {int(k): i for i, k in enumerate(gv)}
faces, fuv, fpz, fside = [], [], [], []
for t in np.nonzero(gemF)[0]:
    faces.append([vmap[int(k)] for k in lv0[t]])
    fuv.append(uv0[lt0[t]])
    fpz.append(int(pz0[t]))
    fside.append(0)

# ---- straps
UV_COLS = {1: (0.06, 0.24), -1: (0.29, 0.47)}
ALLCOLS = []   # u range per side inside the old strap region
for sg in (1, -1):
    # z profile of the old strap (keeps the reference angle), from the gem centre outward
    band = (pz0 == 0) & (np.sign(V[lv0].mean(1)[:, 0]) == sg)
    P = V[np.unique(lv0[band])]
    ax = np.abs(P[:, 0])
    xs_o = np.linspace(ax.min(), ax.max(), 40)
    zo = np.array([P[np.abs(ax - x) < 0.006, 2].mean() if (np.abs(ax - x) < 0.006).any() else np.nan for x in xs_o])
    ok = ~np.isnan(zo)
    zo = gaussian_filter1d(np.interp(xs_o, xs_o[ok], zo[ok]), 2)
    xs = np.linspace(0.0, A.end_x, 160)
    zs = np.interp(xs, xs_o, zo)
    zs[xs < xs_o[0]] = gc[2] + (zo[0] - gc[2]) * xs[xs < xs_o[0]] / xs_o[0]   # from the gem centre to where the old strap began
    fy = np.array([front_y(sg * x, z) for x, z in zip(xs, zs)])
    fy = np.where(np.isnan(fy), np.nanmax(fy), fy)
    pts = np.c_[xs, fy]
    hull = [0]
    for k in range(1, len(pts)):
        hull.append(k)
        while len(hull) >= 3:
            a, b, c = pts[hull[-3]], pts[hull[-2]], pts[hull[-1]]
            if (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) <= 0:
                hull.pop(-2)
            else:
                break
    ys = np.interp(xs, pts[hull, 0], pts[hull, 1]) - CLEAR - TH / 2
    under = xs <= half_w_gem + 0.002
    ys[under] = np.minimum(ys[under], strap_y_gem)            # flat under the gem
    ys = gaussian_filter1d(ys, 4)
    zs = gaussian_filter1d(zs, 3)
    C = np.c_[sg * xs, ys, zs]
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]
    su = np.linspace(0, L[-1], NSEG + 1)
    C = np.c_[[np.interp(su, L, C[:, k]) for k in range(3)]].T
    T = unit(np.gradient(C, axis=0))
    N = []
    for c in C:
        idx = kxz.query_ball_point([c[0], c[2]], 0.015)
        Q = sup[idx]
        Q = Q[Q[:, 1] < np.percentile(Q[:, 1], 25)] if len(Q) > 30 else Q
        if len(Q) < 6:
            N.append([0, -1.0, 0])
            continue
        w, U = np.linalg.eigh(np.cov((Q - Q.mean(0)).T))
        n = U[:, 0]
        N.append(n * np.sign(-n[1] + 1e-9))
    N = np.array(N)
    N[su <= half_w_gem + 0.004] = [0, -1.0, 0]                 # flat (facing front) under the gem
    N = unit(gaussian_filter1d(N, 5, axis=0))
    N = unit(N - (N * T).sum(1, keepdims=True) * T)
    B = unit(np.cross(T, N))
    if B[:, 2].mean() < 0:
        B = -B
    base = len(verts)
    for k in range(NSEG + 1):    # ring corners: 0 front-low, 1 front-high, 2 back-high, 3 back-low (N points to the front, -y)
        for bb, nn in ((-1, 1), (1, 1), (1, -1), (-1, -1)):
            verts.append(C[k] + bb * W / 2 * B[k] + nn * TH / 2 * (-N[k]) * -1)
    # UV: straight strips, v along the length (true arc length), u across; front strip, back strip, two thin sides
    u0, u1 = UV_COLS[sg]
    vlen = 0.90
    scale = vlen / L[-1]
    wu = W * scale
    tu = TH * scale
    cols = {"front": (u0, u0 + wu), "back": (u0 + wu + 0.012, u0 + 2 * wu + 0.012),
            "high": (u0 + 2 * wu + 0.024, u0 + 2 * wu + 0.024 + tu), "low": (u0 + 2 * wu + 0.036 + tu, u0 + 2 * wu + 0.036 + 2 * tu)}
    vv = 0.05 + su * scale
    for nm_, (a_, b_) in cols.items(): ALLCOLS.append([sg, ["front", "back", "high", "low"].index(nm_), a_, b_, 0.05, 0.05 + L[-1] * scale, L[-1]])

    def q(k, j):
        return base + 4 * k + j

    for k in range(NSEG):
        for name, a, b2 in (("front", 0, 1), ("back", 2, 3), ("high", 1, 2), ("low", 3, 0)):
            ua, ub = cols[name]
            quad = [q(k, a), q(k + 1, a), q(k + 1, b2), q(k, b2)]
            uvq = np.array([[ua, vv[k]], [ua, vv[k + 1]], [ub, vv[k + 1]], [ub, vv[k]]])
            for tri in ((0, 1, 2), (0, 2, 3)):
                faces.append([quad[t] for t in tri])
                fuv.append(uvq[list(tri)])
                fpz.append(0)
                fside.append(sg)
    ua, ub = cols["front"]
    for k, flip in ((NSEG, False), (0, True)):
        quad = [q(k, 0), q(k, 1), q(k, 2), q(k, 3)]
        uvq = np.array([[ua, vv[k]], [ub, vv[k]], [ub, vv[k] + 0.002], [ua, vv[k] + 0.002]])
        if flip:
            quad = quad[::-1]
            uvq = uvq[::-1]
        for tri in ((0, 1, 2), (0, 2, 3)):
            faces.append([quad[t] for t in tri])
            fuv.append(uvq[list(tri)])
            fpz.append(0)
            fside.append(sg)
    print("side", sg, "length mm", round(L[-1] * 1000, 1), "start", C[0].round(3), "end", C[-1].round(3), "uv cols", {k: tuple(round(x, 3) for x in v) for k, v in cols.items()})

ALLCOLS.update({}) if False else None
np.savez(A.out, v=np.array(verts), f=np.array(faces), uv=np.array(fuv), pz=np.array(fpz), side=np.array(fside), cols=np.array(ALLCOLS))
print("BUILD24V4", len(verts), len(faces), "gem shift mm", round(gshift * 1000, 1), "gem half width mm", round(half_w_gem * 1000, 1))
