"""Shoulder pad (pauldron) whose shell HUGS its support, with curved ("smile") lames; builds the high and a
construction low with planned UV seams. System Python (numpy/scipy/Pillow/contourpy).

  start: python pauldron_shell.py start --cfg CFG.json --out start.json
  fit:   python pauldron_shell.py fit   --cfg CFG.json --init start.json --out shell.json
  build: python pauldron_shell.py build --cfg CFG.json --shell shell.json --params P.json --out PREFIX
         -> PREFIX_high.npz (V, F, part), PREFIX_low.npz (V, poly_len, poly_idx, part, seams), PREFIX.json

Why not one ellipsoid with lames cut by planes: an ellipsoid had to clear the boxy garment shoulder, so its front and
back walls bulged (28 cm deep in the lateral view against 20 cm in the reference, a "helmet"), and its lames
were rings cut by planes, while in the references every lame rim sags toward the front and the back.

Frame: local u along the arm axis (down), v lateral, w = u x v (front/back), turned by "rot";
origin = "centre" (inside the humerus head). Inner surface S0 = convex hull of (support under the pad + design ellipsoid samples),
every hull plane pushed out by "clearance", creases removed by a max-filter + blur that never goes below it
(shell_mode "convex_union", default; "smax": S0 = smax(Hull, Design, blend_k), which let the fit grow fins). S0 is a
radial function of the direction d around the origin on a spherical grid whose two poles lie outside the pad region:
  Hull   radial function of the convex hull of the support samples under the pad (plus the origin), every hull plane
         pushed out by "clearance": S0 keeps >= clearance from that support by construction and its walls follow the
         garment instead of bulging. Creases are removed by a max-filter + blur that never goes below the hull.
         Support under the pad = samples within "reach" of the origin and inside the region grown by
         select_margin [plane, bottom] (m).
  Design ellipsoid (centre e = ex, ey, ez and radii ru, rv, rw in the local frame): sets the silhouette where the
         support is lower than the reference outline (over the arm). smax(a, b, k) = (a+b+sqrt((a-b)^2+k^2))/2.
Region: opening plane L.n <= cut_d (n = normalise([nu, -1, nw]): removes the medial side where the neck passes) and
  bottom  u - k_bottom w^2 - j_bottom w <= u_bottom (k_bottom > 0: the lower edge sags toward front and back;
  j_bottom tilts it front/back).
Rims (lame boundaries) are level curves on S0 of  F = u - k w^2 - j w  (k > 0: parabolic cylinders around the
  lateral axis, the rim sags toward front and back, the "smile" rims of the references; j tilts it front/back). The
  rows of a band are level curves of F with (k, j) interpolated between its boundaries; the dome's upper rows add
  lambda (cut_d - L.n) so they follow the opening edge (lambda raised until the cap above the first row is under the
  strip); a lame starts on the row t* = 1 - overlap/len of the band above, so it runs under it. Where a lame still
  rises above the band over it (outside the strip), it dips smoothly under it (tuck, reported). build calibrates every rim's
  k and j so that its drop and front-minus-back tilt in the calibration view match the reference
  ("rims": [{frac, drop_m | drop_ratio, end_frac, tilt_m}]: drop/tilt at +-end_frac of the rim's half extent in that
  view; drop_ratio = drop at the rim's ends / its half extent, as measured on the reference: the target is then
  drop_ratio * half extent * end_frac^2, so a deeper pad keeps the reference's arc shape).

fit: Powell over ex..rw, nu, nw, cut_d, u_bottom, k_bottom, j_bottom ("fix" freezes names, "bounds" clamps) minimising
  sum_views view_weight * |mask XOR traced outline| / outline area  +  w_cover * sum(miss_mm^2)
  mask = pixels whose NEAREST region sample (S0 offset by sil_margin) faces the camera (outer face only: looking into
  the bowl through the opening does not count); z-buffer splat of the dense grid. cover_points (support that must be
  under the pad) must lie in the region. The hull selection follows the fitted region ("rounds" refits).
  start: grid of start shapes ("start_grid": {name: [values]} over "start_base"), best by summed outer-face IoU.
cameras: px_per_m, row0, z0 (row = row0 + px_per_m (z0 - z)) and per view right (world axis to the right), col0
  (col = col0 + px_per_m right.p), dir (view direction) and an optional z_offset (m) added to the world z of that view's
  pixels, for a reference view whose figure sits higher or lower than in the others (report it: the references disagree).
outlines: {"outlines": {key: {"view", "px": [[col, row], ...]}}}, the outer outline traced by hand on the references.
CFG: outlines, keys, cameras (both above), view_weight {key: w}, support [npz...], frame {axis,
  lateral, rot, centre}, clearance (0.003), blend_k (0.02), select_margin [0.006, 0.015], reach (0.16), grid
  [n_theta, n_phi] (720, 720), hull_smooth_deg [max-filter half width, blur sigma] ([3, 4]), smooth_deg (3: blur of
  S0, never below the smoothed hull), sil_margin (0.007), cover_points, w_cover (0.01), rounds (2), maxfev (1500).

build params: thickness (0.0035), gap (0.0008), rim_radius (0.0025, rolled rim flush with the inner face at the bottom
  of every band), flare (0.006, outward growth of a band from its top to its rim), overlap (0.012 m along the midline,
  a lame runs up under the band above), band_inset (0.005, bands end inside the opening edge, under the strip),
  dome_lambda (1.0), dome_top_k (0), rims [{frac, drop_m, end_frac (0.9), tilt_m (0)}] (frac of the height from the top to the bottom of the lateral
  midline w = 0 in world z), calib_view (camera key), groove_last (bead across the last band at groove_t 0.6,
  groove_radius 0.002, groove_height 0.0008 above the face),
  strip {width (0.016), rim_scale (1.1), smooth (0.015), row_smooth (0.004), normal_smooth (0.008), end_len / end_lift (m: extra height ramping up over the
  last end_len of each plate end, over the band ends)}: riveted border plate along the opening edge, over the bands,
  rivets [{on: "strip" | band index, z (world m) or t (band row, bands only), clear (m from the plate, 0.002), side: "front" | "back", r}], dents {count, amplitude, sigma}, seed,
  high / low {cols, rows_dome, rows_lame, inner_dome, inner_lame ("all" or a count), arc_deg, strip_cols, strip_rows,
  strip_inner, rivet_seg, tuck_extra (extra tuck depth, m: the low's chords sag below the high), strip_extra (extra
  plate height, m, same reason), cap_islands (low:
  end caps as their own islands), strip_split (low: the strip in two islands, cut at its middle column), split_inner
  (low: list of parts whose hidden inner face is its own island)}.
Every band, the strip and every rivet is its own closed shell (rivets of the low are open domes sunk into the strip).
Low: one closed profile loop per band (outer face, rolled rim, inner face, top edge) swept along the band; seams =
  the loop cut along the hidden top-inner edge + the end caps' boundary except their outer edge, so every band and
  the strip unwrap as ONE island; part = band index, strip = n_bands, rivets = n_bands + 1 (bake parts).
Limits: clearance holds for the selected support samples (planes pushed out by "clearance"); check the built meshes
  with exact distances. The fit mask uses a constant sil_margin for thickness/flare/rims: compare with the built mesh.
"""
import argparse
import json
import sys
from pathlib import Path

import contourpy
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import binary_closing, gaussian_filter, gaussian_filter1d, maximum_filter, maximum_filter1d
from scipy.optimize import minimize
from scipy.spatial import ConvexHull, cKDTree
from scipy.spatial.transform import Rotation

sys.path.insert(0, str(Path(__file__).parent))
from pauldron_parametric import Mesh, tri_samples  # noqa: E402


def outline_distance(a, b):
    """mean and max distance (px) between the boundaries of two masks (symmetric)."""
    from scipy.ndimage import binary_erosion, distance_transform_edt
    ea, eb = a & ~binary_erosion(a), b & ~binary_erosion(b)
    if not ea.any() or not eb.any():
        return float("inf"), float("inf")
    da, db = distance_transform_edt(~ea), distance_transform_edt(~eb)
    d = np.concatenate([db[ea], da[eb]])
    return float(d.mean()), float(d.max())


NAMES = ["ex", "ey", "ez", "ru", "rv", "rw", "nu", "nw", "cut_d", "u_bottom", "k_bottom", "j_bottom"]
STEPS = [0.01, 0.01, 0.01, 0.01, 0.01, 0.01, 0.1, 0.1, 0.005, 0.005, 1.0, 0.1]


# ------------------------------------------------------------------------------------------------------ geometry
class Frame:
    def __init__(self, f):
        a = np.array(f["axis"], float)
        a /= np.linalg.norm(a)
        lat = np.array(f["lateral"], float)
        v = lat - (lat @ a) * a
        v /= np.linalg.norm(v)
        R0 = np.stack([a, v, np.cross(a, v)], 1)
        self.R = Rotation.from_rotvec(np.radians(f.get("rot", [0, 0, 0]))).as_matrix() @ R0
        self.c = np.array(f["centre"], float)

    def local(self, P):
        return (np.asarray(P) - self.c) @ self.R

    def world(self, L):
        return self.c + np.asarray(L) @ self.R.T

    def wdir(self, N):
        return np.asarray(N) @ self.R.T


class Region:
    def __init__(self, x):
        n = np.array([x["nu"], -1.0, x["nw"]])
        self.n = n / np.linalg.norm(n)
        self.d, self.ub, self.kb = x["cut_d"], x["u_bottom"], x["k_bottom"]
        self.jb = x.get("j_bottom", 0.0)

    def plane(self, L):
        return L @ self.n - self.d

    def bottom(self, L):
        return L[..., 0] - self.kb * L[..., 2] ** 2 - self.jb * L[..., 2] - self.ub


def smax(a, b, k):
    return (a + b + np.sqrt((a - b) ** 2 + k * k)) / 2


def ellipsoid_radial(D, e, r):
    q, f = D / r, np.asarray(e) / r
    A, B, C = (q * q).sum(-1), (q * f).sum(-1), (f * f).sum() - 1
    disc = B * B - A * C
    return np.where(disc > 0, (B + np.sqrt(np.maximum(disc, 0))) / A, 0.0)


def pole_basis(x, r_est=0.11):
    """pole p (and its antipode) outside the region: p tilted from up-the-axis (-u) toward the medial side by the
    angle that maximises the smaller of the two margins (p beyond the opening plane, -p below the bottom)."""
    reg = Region(x)
    eu = np.array([1.0, 0, 0])
    m = reg.n - (reg.n @ eu) * eu
    m /= np.linalg.norm(m)
    best = None
    for al in np.radians(np.arange(0, 80.5, 0.5)):
        p = -np.cos(al) * eu + np.sin(al) * m
        marg = min(r_est * (p @ reg.n) - reg.d, -r_est * p[0] - reg.ub)
        if best is None or marg > best[0]:
            best = (marg, p)
    p = best[1]
    v = np.array([0, 1.0, 0])
    q1 = v - (v @ p) * p
    q1 /= np.linalg.norm(q1)
    return p, q1, np.cross(p, q1), float(best[0])


class Surface:
    """S0 on a spherical (theta, phi) grid around pole p: radius R, points P, outward normals N (local frame)."""

    def __init__(self, cfg, SL, x):
        nt, nph = cfg.get("grid", [720, 720])[:2]
        self.p, self.q1, self.q2, self.pole_margin = pole_basis(x)
        self.th = np.linspace(0, np.pi, nt)
        self.ph = np.linspace(-np.pi, np.pi, nph, endpoint=False)
        self.dth, self.dph = self.th[1] - self.th[0], self.ph[1] - self.ph[0]
        self.D = self.dirs(self.th[:, None], self.ph[None, :])
        self.k = cfg.get("blend_k", 0.02)
        self.cpd = np.array([(nt - 1) / 180.0, nph / 360.0])          # grid cells per degree (theta, phi)
        self.hs = cfg.get("hull_smooth_deg", [3.0, 4.0])
        self.fs = cfg.get("smooth_deg", 3.0)
        self.mode = cfg.get("shell_mode", "convex_union")
        self.Rh = self.hull_radial(SL, cfg.get("clearance", 0.003))

    def dirs(self, th, ph):
        th, ph = np.broadcast_arrays(th, ph)
        return (np.cos(th)[..., None] * self.p + (np.sin(th) * np.cos(ph))[..., None] * self.q1
                + (np.sin(th) * np.sin(ph))[..., None] * self.q2)

    def angles(self, q):
        th = np.arccos(np.clip(q @ self.p, -1, 1))
        return th, np.arctan2(q @ self.q2, q @ self.q1)

    def planes_radial(self, pts, delta):
        """radial function of the convex hull of pts (plus the origin) with every plane pushed out by delta."""
        h = ConvexHull(np.vstack([pts, np.zeros((1, 3))]))
        A, b = h.equations[:, :3], h.equations[:, 3]
        G = (A / (delta - b)[:, None]).T              # 1/R(d) = max_i A_i.d / (delta - b_i) (origin inside)
        Df = self.D.reshape(-1, 3)
        out = np.empty(len(Df))
        for i in range(0, len(Df), 100000):
            out[i:i + 100000] = 1.0 / (Df[i:i + 100000] @ G).max(1)
        return out.reshape(self.D.shape[:2]), h

    def smooth_up(self, Rraw):
        """max-filter + blur that never goes below the input (removes hull creases, keeps the clearance)."""
        size = tuple(int(2 * round(self.hs[0] * c) + 1) for c in self.cpd)
        Rs = maximum_filter(Rraw, size=size, mode=("nearest", "wrap"))
        Rs = gaussian_filter(Rs, tuple(self.hs[1] * self.cpd), mode=("nearest", "wrap"))
        return np.maximum(Rs, Rraw)

    def hull_radial(self, SL, delta):
        Rraw, h = self.planes_radial(SL, delta)
        self.SV = h.points[h.vertices]
        self.delta = delta
        self.n_hull_planes = len(h.equations)
        return self.smooth_up(Rraw)

    def set_design(self, x):
        e, r = np.array([x["ex"], x["ey"], x["ez"]]), np.array([x["ru"], x["rv"], x["rw"]])
        if self.mode == "convex_union":           # S0 = smoothed convex hull of (support under the pad + design)
            al, be = np.meshgrid(np.linspace(0, np.pi, 26)[1:-1], np.linspace(-np.pi, np.pi, 48, endpoint=False))
            E = e + r * np.stack([np.cos(al), np.sin(al) * np.cos(be), np.sin(al) * np.sin(be)], -1).reshape(-1, 3)
            E = np.vstack([E, e + [r[0], 0, 0], e - [r[0], 0, 0]])
            Rraw, h = self.planes_radial(np.vstack([self.SV, E]), self.delta)
            self.n_union_planes = len(h.equations)
            self.R = np.maximum(self.smooth_up(Rraw), self.Rh)
        else:                                     # "smax": smooth maximum of the support hull and the design
            R = smax(self.Rh, ellipsoid_radial(self.D, e, r), self.k)
            self.R = np.maximum(gaussian_filter(R, tuple(self.fs * self.cpd), mode=("nearest", "wrap")), self.Rh)
        self.P = self.R[..., None] * self.D
        dt = np.gradient(self.P, self.dth, axis=0)
        dp = (np.roll(self.P, -1, 1) - np.roll(self.P, 1, 1)) / (2 * self.dph)
        N = np.cross(dt, dp)
        nn = np.linalg.norm(N, axis=-1, keepdims=True)
        N = np.where(nn > 1e-12, N / np.maximum(nn, 1e-12), self.D)
        flip = (N * self.D).sum(-1) < 0
        N[flip] *= -1
        self.N = N
        return self

    def interp(self, A, ti, pj):
        """bilinear lookup of a grid array A at fractional grid indices (ti rows, pj columns, columns wrap)."""
        ti = np.clip(ti, 0, len(self.th) - 1.001)
        pj = pj % len(self.ph)
        i0, j0 = np.floor(ti).astype(int), np.floor(pj).astype(int)
        a, b = ti - i0, pj - j0
        j1 = (j0 + 1) % len(self.ph)
        if A.ndim == 3:
            a, b = a[..., None], b[..., None]
        return ((1 - a) * (1 - b) * A[i0, j0] + a * (1 - b) * A[i0 + 1, j0] + (1 - a) * b * A[i0, j1]
                + a * b * A[i0 + 1, j1])

    def idx_of(self, X):
        r = np.linalg.norm(X, axis=-1)
        th, ph = self.angles(X / np.maximum(r, 1e-12)[..., None])
        return th / self.dth, (ph + np.pi) / self.dph, r

    def radius(self, X):
        ti, pj, r = self.idx_of(X)
        return self.interp(self.R, ti, pj), r

    def normal_at(self, X):
        ti, pj, _ = self.idx_of(X)
        N = self.interp(self.N, ti, pj)
        return N / np.linalg.norm(N, axis=-1, keepdims=True)

    def contour(self, field, level, cut, n_out, near=None):
        """the level curve field = level on S0, the run where cut(P) <= 0 that contains the point nearest to
        `near` (default: crossing of the lateral midline w = 0), resampled by arc length into n_out points.
        None if that run is a closed loop or absent."""
        lines = contourpy.contour_generator(z=field).lines(level)
        best = None
        for ln in lines:
            if len(ln) < 3:
                continue
            P = self.interp(self.P, ln[:, 1], ln[:, 0])
            g = cut(P)
            key = (np.abs(P[:, 2]) if near is None else np.linalg.norm(P - near, axis=1))
            key = np.where(g <= 0, key, np.inf)
            i = int(np.argmin(key))
            if not np.isfinite(key[i]):
                continue
            if best is None or key[i] < best[0]:
                closed = np.allclose(ln[0], ln[-1])
                best = (key[i], P[:-1] if closed else P, g[:-1] if closed else g, i, closed)
        if best is None:
            return None
        _, P, g, c, closed = best
        return run_resample(P, g, c % len(P), n_out, closed)


def run_resample(P, g, c, n_out, closed):
    m = len(P)
    lo = c
    while (closed or lo - 1 >= 0) and g[(lo - 1) % m] <= 0 and (c - lo) < m - 1:
        lo -= 1
    hi = c
    while (closed or hi + 1 < m) and g[(hi + 1) % m] <= 0 and (hi - c) < m - 1:
        hi += 1
    if hi - lo >= m - 1 and closed:
        return None
    idx = np.arange(lo, hi + 1) % m
    pts = [P[idx]]
    if closed or lo - 1 >= 0:
        a0, b0 = (lo - 1) % m, lo % m
        t = g[b0] / (g[b0] - g[a0])
        pts.insert(0, (P[b0] + t * (P[a0] - P[b0]))[None])
    if closed or hi + 1 < m:
        a1, b1 = hi % m, (hi + 1) % m
        t = g[a1] / (g[a1] - g[b1])
        pts.append((P[a1] + t * (P[b1] - P[a1]))[None])
    C = np.vstack(pts)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))])
    q = np.linspace(0, s[-1], n_out)
    return np.stack([np.interp(q, s, C[:, i]) for i in range(3)], -1)


# ----------------------------------------------------------------------------------------------- support, views
def load_support(cfg, frame):
    S = []
    for path in cfg["support"]:
        b = np.load(path)
        V, F = b["V"].astype(float), b["F"].astype(int)
        near = np.linalg.norm(V[F].mean(1) - frame.c, axis=1) < cfg.get("reach", 0.16) + 0.05
        S.append(tri_samples(V, F[near], cfg.get("support_spacing", 0.004)))
    return frame.local(np.concatenate(S))


def select(SLall, x, cfg):
    reg = Region(x)
    mp, mb = cfg.get("select_margin", [0.006, 0.015])
    keep = ((reg.plane(SLall) <= mp) & (reg.bottom(SLall) <= mb)
            & (np.linalg.norm(SLall, axis=1) < cfg.get("reach", 0.16)))
    return SLall[keep]


class Views:
    def __init__(self, cfg, pad=60):
        cams = json.loads(Path(cfg["cameras"]).read_text())
        outl = json.loads(Path(cfg["outlines"]).read_text())["outlines"]
        self.s, self.cams, self.items = cams["px_per_m"], cams, []
        for k in cfg["keys"]:
            o = outl[k]
            cam = dict(cams[o["view"]])
            px = np.array(o["px"], float)
            c0, r0 = np.floor(px.min(0)) - pad
            c1, r1 = np.ceil(px.max(0)) + pad
            W, H = int(c1 - c0), int(r1 - r0)
            im = Image.new("L", (W, H), 0)
            ImageDraw.Draw(im).polygon([(a - c0, b - r0) for a, b in px], fill=255)
            self.items.append(dict(key=k, cam=cam, ref=np.array(im) > 127, origin=(c0, r0), shape=(H, W),
                                   w=cfg.get("view_weight", {}).get(k, 1.0)))

    def project(self, cam, Pw):
        col = cam["col0"] + self.s * (Pw @ np.array(cam["right"], float))
        row = self.cams["row0"] + self.s * (self.cams["z0"] + cam.get("z_offset", 0.0) - Pw[..., 2])
        return col, row

    def masks(self, Pw, Nw):
        out = {}
        for it in self.items:
            cam = it["cam"]
            dv = np.array(cam["dir"], float)
            col, row = self.project(cam, Pw)
            H, W = it["shape"]
            c = np.floor(col - it["origin"][0]).astype(int)
            r = np.floor(row - it["origin"][1]).astype(int)
            ok = (c >= 0) & (c < W) & (r >= 0) & (r < H)
            depth = Pw[ok] @ dv
            front = (Nw[ok] @ dv) < 0
            pix = r[ok] * W + c[ok]
            o = np.argsort(depth, kind="stable")
            u, first = np.unique(pix[o], return_index=True)
            near = o[first]
            fm = np.zeros(H * W, bool)
            bm = np.zeros(H * W, bool)
            fm[u[front[near]]] = True
            bm[u[~front[near]]] = True
            out[it["key"]] = binary_closing(fm.reshape(H, W), iterations=2) & ~bm.reshape(H, W)
        return out


def region_points(surf, frame, x, margin, sub=2):
    """region samples of S0 offset by margin, densified to sub x sub samples per grid cell (bilinear)."""
    reg = Region(x)
    O = surf.P + surf.N * margin
    out_p, out_n = [], []
    for a in np.arange(sub) / sub:
        for b in np.arange(sub) / sub:
            P = ((1 - a) * (1 - b) * O[:-1] + (1 - a) * b * np.roll(O, -1, 1)[:-1] + a * (1 - b) * O[1:]
                 + a * b * np.roll(O, -1, 1)[1:])
            N = ((1 - a) * (1 - b) * surf.N[:-1] + (1 - a) * b * np.roll(surf.N, -1, 1)[:-1]
                 + a * (1 - b) * surf.N[1:] + a * b * np.roll(surf.N, -1, 1)[1:])
            Ls = P - N * margin
            inside = (reg.plane(Ls) <= 0) & (reg.bottom(Ls) <= 0)
            out_p.append(P[inside])
            out_n.append(N[inside])
    return frame.world(np.concatenate(out_p)), frame.wdir(np.concatenate(out_n))


def cover_miss(cfg, frame, x):
    CP = np.array(cfg.get("cover_points", []), float).reshape(-1, 3)
    if not len(CP):
        return np.zeros(0)
    reg, L = Region(x), frame.local(CP)
    return (np.maximum(0, reg.plane(L)) + np.maximum(0, reg.bottom(L))) * 1000


def mask_report(views, ms):
    rep = {}
    for it in views.items:
        m, r = ms[it["key"]], it["ref"]
        md, mx = outline_distance(m, r)
        rep[it["key"]] = {"xor_px": int((m ^ r).sum()), "ref_px": int(r.sum()), "model_px": int(m.sum()),
                          "iou": round(float((m & r).sum() / max((m | r).sum(), 1)), 4),
                          "outline_mean_px": round(md, 2), "outline_max_px": round(mx, 2),
                          "outline_mean_mm": round(md / views.s * 1000, 1),
                          "outline_max_mm": round(mx / views.s * 1000, 1)}
    return rep


def score(cfg, frame, surf, views, x, detail=False):
    surf.set_design(x)
    Pw, Nw = region_points(surf, frame, x, cfg.get("sil_margin", 0.007))
    ms = views.masks(Pw, Nw)
    sil = sum(it["w"] * (ms[it["key"]] ^ it["ref"]).sum() / max(it["ref"].sum(), 1) for it in views.items)
    miss = cover_miss(cfg, frame, x)
    J = sil + cfg.get("w_cover", 0.01) * (miss ** 2).sum()
    if not detail:
        return J
    return J, mask_report(views, ms), ms, miss


def save_masks(views, ms, prefix):
    for it in views.items:
        m, r = ms[it["key"]], it["ref"]
        im = np.zeros(m.shape + (3,), np.uint8)
        im[r] = (200, 40, 40)
        im[m] = (40, 200, 40)
        im[m & r] = (230, 210, 60)
        Image.fromarray(im).save("%s_%s.png" % (prefix, it["key"]))


def to_vec(x):
    return np.array([x.get(n, 0.0) for n in NAMES], float)


def to_dict(v, base):
    x = dict(base)
    x.update({n: float(a) for n, a in zip(NAMES, v)})
    return x


def setup(a):
    cfg = json.loads(Path(a.cfg).read_text())
    frame = Frame(cfg["frame"])
    return cfg, frame, load_support(cfg, frame), Views(cfg)


def start(a):
    cfg, frame, SLall, views = setup(a)
    base = dict(cfg["start_base"])
    grid = cfg["start_grid"]
    names = list(grid)
    surf = Surface(cfg, select(SLall, base, cfg), base)
    best = None
    for vals in np.array(np.meshgrid(*[grid[n] for n in names], indexing="ij")).reshape(len(names), -1).T:
        x = dict(base)
        x.update(dict(zip(names, map(float, vals))))
        J, rep, _, miss = score(cfg, frame, surf, views, x, detail=True)
        iou = sum(r["iou"] for r in rep.values()) - 0.01 * float((miss ** 2).sum())
        if best is None or iou > best[0]:
            best = (iou, rep, x)
    print("START", round(best[0], 3), json.dumps(best[1]))
    Path(a.out).write_text(json.dumps(best[2], indent=1))


def fit(a):
    cfg, frame, SLall, views = setup(a)
    x = json.loads(Path(a.init).read_text())
    x = {k: x.get(k, 0.0) for k in NAMES}
    fixed = set(cfg.get("fix", []))
    free = [i for i, n in enumerate(NAMES) if n not in fixed]
    bnd = cfg.get("bounds", {})
    step = np.array([cfg.get("steps", {}).get(n, s) for n, s in zip(NAMES, STEPS)])[free]
    log = []
    for rnd in range(cfg.get("rounds", 2)):
        surf = Surface(cfg, select(SLall, x, cfg), x)
        v0 = to_vec(x)

        def full(z):
            v = v0.copy()
            v[free] = v0[free] + z * step
            for n, (lo, hi) in bnd.items():
                i = NAMES.index(n)
                v[i] = min(max(v[i], lo), hi)
            return v

        def J(z):
            v = full(z)
            if np.any(v[3:6] < 0.03):
                return 1e3
            return score(cfg, frame, surf, views, to_dict(v, x))

        res = minimize(J, np.zeros(len(free)), method="Powell",
                       options={"xtol": 0.01, "ftol": 1e-5, "maxfev": cfg.get("maxfev", 1500)})
        x = to_dict(full(res.x), x)
        log.append({"round": rnd, "objective": float(res.fun), "nfev": int(res.nfev)})
        print("FIT round", rnd, round(float(res.fun), 4), int(res.nfev), flush=True)
    sel = select(SLall, x, cfg)
    surf = Surface(cfg, sel, x)
    J, rep, ms, miss = score(cfg, frame, surf, views, x, detail=True)
    save_masks(views, ms, a.out.replace(".json", ""))
    x["fit_report"] = {"objective": float(J), "views": rep, "cover_miss_mm": [round(float(m), 2) for m in miss],
                       "sil_margin": cfg.get("sil_margin", 0.007), "rounds": log,
                       "hull_planes": int(surf.n_hull_planes), "support_selected": int(len(sel)),
                       "pole_margin_m": round(surf.pole_margin, 4)}
    Path(a.out).write_text(json.dumps(x, indent=1))
    print("FITTED", json.dumps(rep))


# ------------------------------------------------------------------------------------------------------- build
def profile_loops(P, N, off, T, rim, arc_deg, inner_rows, dent=None):
    """closed cross-section loops of a band swept along its columns.
    P, N (rows, cols, 3) on S0 (world), off (rows, cols) inner offsets. Loop order: outer rows 0..n-2, rolled rim
    (arc from the outer face round the bottom row to the inner face), inner rows (indices, bottom to top), then back
    to outer row 0 across the top edge. Returns loops (L, cols, 3), the number of outer-face edges (cap edges kept
    attached in the UV), the index of the inner top vertex (the seam line) and of the inner bottom vertex."""
    n = P.shape[0]
    O = P + N * (off + T)[..., None]
    if dent is not None:
        O = O + N * dent(O)[..., None]
    I = P + N * off[..., None]
    t = P[-1] - P[-2]
    B = t - (t * N[-1]).sum(-1, keepdims=True) * N[-1]
    B /= np.linalg.norm(B, axis=-1, keepdims=True)
    # where the band pinches (column height < 4 rim radii) the rolled rim shrinks, so it cannot fold back over the
    # rows above it
    a0 = -np.degrees(np.arccos(np.clip((T - rim) / rim, -1, 1)))
    span = np.linalg.norm(np.diff(P, axis=0), axis=-1).sum(0)        # band height per column (resolution free)
    rim = np.clip(span / 4, 0.3 * rim, rim)
    rim = np.minimum(rim, gaussian_filter1d(rim, 2.0, mode="nearest")) if len(rim) > 4 else rim
    C = P[-1] + N[-1] * (off[-1] + rim)[..., None]
    arc = [a0] + [a for a in arc_deg if a0 < a < 180] + [180.0]
    rows = [O[i] for i in range(n - 1)]
    for al in arc:
        r = np.radians(al)
        rows.append(C + rim[..., None] * (np.cos(r) * N[-1] + np.sin(r) * B))
    i_arc_end = len(rows) - 1                    # the inner face at the bottom row (end of the rolled rim)
    for i in inner_rows:
        if i < n - 1:
            rows.append(I[i])
    return np.stack(rows), n - 1, len(rows) - 1, i_arc_end


def cap_zipper(L, i_bot):
    """triangles (loop indices) of a band's end cap: the loop runs outer top (0) -> ... -> inner bottom (i_bot) -> ...
    -> inner top (last); zip the chain 0..i_bot with the chain last..i_bot by normalised arc length."""
    n = len(L)
    A = list(range(0, i_bot + 1))
    B = [0] + list(range(n - 1, i_bot - 1, -1))
    B = B[1:]                                    # B starts at the inner top (n - 1); the top edge closes A[0]-B[0]

    def cum(ix):
        c = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(L[ix], axis=0), axis=1))])
        return c / max(c[-1], 1e-12)
    ta, tb = cum(A), cum(B)
    i = j = 0
    tris = []
    while i < len(A) - 1 or j < len(B) - 1:
        if j == len(B) - 1 or (i < len(A) - 1 and ta[i + 1] <= tb[j + 1]):
            tris.append([A[i], A[i + 1], B[j]])
            i += 1
        else:
            tris.append([A[i], B[j + 1], B[j]])
            j += 1
    return np.array([t for t in tris if len(set(t)) == 3])


def inner_row_list(spec, nr):
    if spec == "all":
        return list(range(nr - 2, -1, -1))
    return [int(round(v)) for v in np.linspace(nr - 1, 0, int(spec) + 1)[1:]]


def build(a):
    cfg = json.loads(Path(a.cfg).read_text())
    x = json.loads(Path(a.shell).read_text())
    prm = json.loads(Path(a.params).read_text())
    frame = Frame(cfg["frame"])
    SLall = load_support(cfg, frame)
    sup_tree = cKDTree(SLall)
    surf = Surface(cfg, select(SLall, x, cfg), x).set_design(x)
    reg = Region(x)
    T, gap, rim = prm.get("thickness", 0.0035), prm.get("gap", 0.0008), prm.get("rim_radius", 0.0025)
    flare, ov, inset = prm.get("flare", 0.006), prm.get("overlap", 0.012), prm.get("band_inset", 0.005)
    stp = prm.get("strip", {})
    sw = stp.get("width", 0.016)
    cams = json.loads(Path(cfg["cameras"]).read_text())
    right = np.array(cams[prm.get("calib_view", "Lateral")]["right"], float)
    info = {"pole_margin_m": round(surf.pole_margin, 4)}
    Pg, dist_g = surf.P, -reg.plane(surf.P)

    def cut_bands(P):
        return np.maximum(reg.plane(P) + inset, reg.bottom(P) - 0.03)

    def field(k, lam, j=0.0):
        return Pg[..., 0] - k * Pg[..., 2] ** 2 - j * Pg[..., 2] + lam * dist_g

    def Fval(P, k, lam, j=0.0):
        return P[..., 0] - k * P[..., 2] ** 2 - j * P[..., 2] + lam * (-reg.plane(P))

    # lateral midline: S0 cut by the local plane w = 0, inside the region, from the opening edge to the bottom
    mid = surf.contour(Pg[..., 2], 0.0, lambda P: np.maximum(reg.plane(P), reg.bottom(P)), 2000,
                       near=np.array([0, 0.12, 0]))
    if frame.world(mid[0])[2] < frame.world(mid[-1])[2]:
        mid = mid[::-1]
    sm = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(mid, axis=0), axis=1))])
    zmid = frame.world(mid)[:, 2]
    zt, zb = zmid.max(), zmid.min()
    dmid = -reg.plane(mid)

    # the same midline continued 3 cm past the bottom (the band fields cross their zero inside it); same arc origin
    mid2 = surf.contour(Pg[..., 2], 0.0, lambda P: np.maximum(reg.plane(P), reg.bottom(P) - 0.03), 3000,
                        near=np.array([0, 0.12, 0]))
    if frame.world(mid2[0])[2] < frame.world(mid2[-1])[2]:
        mid2 = mid2[::-1]
    sm2 = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(mid2, axis=0), axis=1))])
    sm2 = sm2 - sm2[int(np.argmin(np.linalg.norm(mid2 - mid[0], axis=1)))]

    def mid_at(s):
        return np.stack([np.interp(s, sm2, mid2[:, i]) for i in range(3)], -1)

    i_peak = int(np.argmax(zmid))

    def s_of_frac(f):
        z = zt - f * (zt - zb)
        i = i_peak + int(np.argmax(zmid[i_peak:] <= z))
        i = max(i, 1)
        t = (zmid[i - 1] - z) / max(zmid[i - 1] - zmid[i], 1e-12)
        return float(sm[i - 1] + t * (sm[i] - sm[i - 1]))

    def row_curve(U, k, lam, n, j=0.0):
        return surf.contour(field(k, lam, j), U, cut_bands, n)

    def view_shape(U, k, j, end_frac):
        """drop (middle above the mean of the two sides) and tilt (front side minus back side) of the rim in the
        calibration view, at +-end_frac of its half extent from the middle of its extent (the visible ends of the
        rim, where it runs under the border plate, as measured on the reference)."""
        row = row_curve(U, k, 0.0, 400, j)
        W = frame.world(row)
        y, z = W @ right, W[:, 2]
        o = np.argsort(y)
        ym, hw = (y.max() + y.min()) / 2, end_frac * (y.max() - y.min()) / 2
        zl, zr, zm = (np.interp(ym - hw, y[o], z[o]), np.interp(ym + hw, y[o], z[o]), np.interp(ym, y[o], z[o]))
        zf, zbk = (zl, zr) if (right @ [0, 1, 0]) > 0 else (zr, zl)       # front = smaller world y
        return float(zm - (zl + zr) / 2), float(zf - zbk), float((y.max() - y.min()) / 2)

    def solve(fun, x0, x1, target, it=6):
        f0, f1 = fun(x0) - target, fun(x1) - target
        for _ in range(it):
            if abs(f1) < 0.0002 or f1 == f0:
                break
            x0, f0, x1 = x1, f1, x1 - f1 * (x1 - x0) / (f1 - f0)
            f1 = fun(x1) - target
        return x1

    rims = []
    for rs in prm.get("rims", []):
        s_r = s_of_frac(rs["frac"])
        U = float(mid_at(s_r)[0])
        hw, tilt_t = rs.get("end_frac", 0.9), rs.get("tilt_m", 0.0)

        def drop_err(kk, jj):                     # absolute drop (drop_m) or relative to the rim's half extent:
            dr_, _, half = view_shape(U, kk, jj, hw)   # drop_ratio * half * end_frac^2 (parabola through the ends)
            return dr_ - (rs["drop_m"] if "drop_m" in rs else rs["drop_ratio"] * half * hw ** 2)
        k, j = 2.0, 0.0
        for _ in range(3):                        # drop is set by k, tilt by j: alternate the two 1-D solves
            k = solve(lambda kk: drop_err(kk, j), 0.0, 4.0, 0.0)
            j = solve(lambda jj: view_shape(U, k, jj, hw)[1], 0.0, 0.2, tilt_t)
        dr, tl, half = view_shape(U, k, j, hw)
        target = rs["drop_m"] if "drop_m" in rs else rs["drop_ratio"] * half * hw ** 2
        rims.append({"s": s_r, "U": U, "k": float(k), "j": float(j), "frac": rs["frac"],
                     "drop_target_mm": target * 1000, "drop_built_mm": round(dr * 1000, 2),
                     "tilt_target_mm": tilt_t * 1000, "tilt_built_mm": round(tl * 1000, 2), "end_frac": hw,
                     "half_extent_mm": round(half * 1000, 1), "drop_ratio": rs.get("drop_ratio")})
    nb = len(rims) + 1
    s_bot = float(sm[-1])

    # dome top: midline point at (strip width - 3 mm) from the opening edge; lambda makes the upper dome rows follow
    # the edge, so the cap above the first row stays under the strip
    i_d = int(np.argmax(dmid >= sw - 0.003))
    s_top = float(sm[i_d])
    # dome rows: level curves of F with an extra lambda (cut_d - L.n) term that makes the upper rows follow the opening
    # edge; lambda is raised until the cap above the first row lies under the strip
    lam0 = prm.get("dome_lambda", 1.0)
    k_dome, j_dome = prm.get("dome_top_k", 0.0), 0.0
    inside = (reg.plane(Pg) <= 0) & (reg.bottom(Pg) <= 0)
    for _ in range(12):
        U0 = float(Fval(mid_at(s_top), k_dome, lam0, j_dome))
        cap = inside & (Fval(Pg, k_dome, lam0, j_dome) < U0)
        cap_max = float(dist_g[cap].max(initial=0))
        if cap_max <= sw - 0.002:
            break
        lam0 *= 1.5
    info["dome_cap"] = {"s_top_m": round(s_top, 4), "lambda": round(lam0, 3),
                        "cap_max_dist_to_edge_mm": round(cap_max * 1000, 2), "strip_width_mm": sw * 1000}

    # band rows: level sets of H = A / (A - B) with A >= 0 below the band's top boundary (A = 0 on it) and B <= 0 above
    # its bottom boundary (B = 0 on it), both normalised on the midline: one field per band, so its rows never cross;
    # H < 0 above the band and H > 1 below it. Top: the dome's edge-following curve, or for a lame the row t* =
    # 1 - overlap/len of the band above (so it runs under it); bottom: the calibrated rim or the region bottom.
    def mid_vals(fld):
        ti, pj, _ = surf.idx_of(mid2)
        return surf.interp(fld, ti, pj)

    def s_where(fld, level, hint=None):
        """arc position on the midline where fld crosses level (the crossing nearest to `hint`)."""
        v = mid_vals(fld) - level
        cr = np.flatnonzero(np.abs(np.diff(np.sign(v))) > 0)
        i = int(cr[0] if hint is None else cr[np.argmin(np.abs(sm2[cr] - hint))])
        t_ = v[i] / (v[i] - v[i + 1])
        return float(sm2[i] + t_ * (sm2[i + 1] - sm2[i]))

    bot_fields = [field(r["k"], 0.0, r["j"]) - r["U"] for r in rims] + [reg.bottom(Pg)]
    bands = []
    for i in range(nb):
        if i == 0:
            A = Fval(Pg, k_dome, lam0, j_dome) - U0
        else:
            pb = bands[-1]                             # row t* of the band above: (1 - t*) An + t* Bn = 0 (a
            ts_ = 1 - ov / pb["len"]                   # blend of smooth fields, monotone also outside that band)
            A = (1 - ts_) * pb["An"] + ts_ * pb["Bn"]
        B = bot_fields[i]
        h0 = s_top if i == 0 else bands[-1]["s1"] - ov
        h1 = rims[i]["s"] if i < nb - 1 else s_bot
        s0, s1 = s_where(A, 0, h0), s_where(B, 0, h1)
        if float(np.interp(s0 + 0.004, sm2, mid_vals(A))) < 0:
            A = -A                                       # A grows downward from the top boundary
        if float(np.interp(s1 - 0.004, sm2, mid_vals(B))) > 0:
            B = -B                                       # B is negative above the bottom boundary
        sm_ = (s0 + s1) / 2
        ti, pj, _ = surf.idx_of(mid_at(sm_)[None])
        a_m, b_m = float(surf.interp(A, ti, pj)[0]), float(surf.interp(B, ti, pj)[0])
        An, Bn = A / abs(a_m), B / abs(b_m)
        den = An - Bn
        H = np.where(np.abs(den) > 1e-9, An / np.where(np.abs(den) > 1e-9, den, 1.0), 0.5)
        bands.append({"H": H, "An": An, "Bn": Bn, "s0": s0, "s1": s1, "len": s1 - s0})
    base = [0.0]
    for i in range(1, nb):
        f = min(1 - ov / bands[i - 1]["len"], 1 - ov / bands[i]["len"])
        base.append(base[-1] + flare * f - T - gap)
    mb = min(base)
    base = [b_ - mb for b_ in base]
    for b_, bi in zip(bands, base):
        b_["base"] = bi

    def band_grid(b, nrows, ncols):
        ts = np.linspace(0, 1, nrows)
        rows = []
        for t in ts:
            r = surf.contour(b["H"], t, cut_bands, ncols,
                             near=mid_at(s_where(b["H"], t, b["s0"] + t * b["len"])))
            if r is None:
                raise RuntimeError("band row without an open run at t=%.3f" % t)
            if frame.world(r[0])[1] > frame.world(r[-1])[1]:
                r = r[::-1]                               # every row runs from the front (smaller world y)
            rows.append(r)
        P = np.stack(rows)
        return P, surf.normal_at(P), ts

    rng = np.random.default_rng(prm.get("seed", 0))
    dn = prm.get("dents", {})
    if dn.get("count"):
        Dr = rng.normal(size=(dn["count"], 3))
        Dr /= np.linalg.norm(Dr, axis=1, keepdims=True)
        DP = frame.world(surf.radius(Dr)[0][:, None] * Dr)
        DA = rng.uniform(-1, 1, dn["count"]) * dn.get("amplitude", 0.0003)

    def dents(Pw):
        if not dn.get("count"):
            return np.zeros(Pw.shape[:-1])
        Q = Pw.reshape(-1, 3)
        out = np.zeros(len(Q))
        s2 = 2 * dn.get("sigma", 0.005) ** 2
        for j in range(0, len(DP), 200):
            d2 = ((Q[:, None] - DP[j:j + 200][None]) ** 2).sum(-1)
            out += (DA[j:j + 200][None] * np.exp(-d2 / s2)).sum(-1)
        return out.reshape(Pw.shape[:-1])

    def footprint(Pl, off):
        """a band's footprint on S0 (local points) with its lowest (inner face) and highest (outer face, rolled rim)
        offset; the rim's footprint extends one rim radius past the last row."""
        t = Pl[-1] - Pl[-2]
        B = t / np.linalg.norm(t, axis=-1, keepdims=True)
        L = np.concatenate([Pl.reshape(-1, 3), (Pl[-1] + B * rim * 0.5).reshape(-1, 3), (Pl[-1] + B * rim).reshape(-1, 3)])
        hi_ = np.broadcast_to(off + T, Pl.shape[:2]).copy()
        hi_[-1] = off[-1] + 2 * rim
        n = int(np.ceil(2 * rim / max(np.linalg.norm(Pl[-1] - Pl[-2], axis=-1).min(), 1e-4)))
        hi_[-n:] = np.maximum(hi_[-n:], off[-n:] + 2 * rim)
        lo_ = np.broadcast_to(off, Pl.shape[:2]).reshape(-1)
        return {"L": L, "lo": np.concatenate([lo_, off[-1], off[-1]]),
                "hi": np.concatenate([hi_.reshape(-1), off[-1] + 2 * rim, off[-1] + rim])}

    def fp_query(Lq, fps, reduce, radius=0.003):
        """min of the inner offsets / max of the outer offsets of the footprints within `radius` on S0 (NaN: none)."""
        L = np.concatenate([f["L"] for f in fps])
        val = np.concatenate([f["lo" if reduce == "min" else "hi"] for f in fps])
        d, ix = cKDTree(L).query(Lq.reshape(-1, 3), k=48, distance_upper_bound=radius)
        ok = np.isfinite(d)
        v = val[np.where(ok, ix, 0)]
        r = np.where(ok, v, np.inf).min(1) if reduce == "min" else np.where(ok, v, -np.inf).max(1)
        r[~np.isfinite(r)] = np.nan
        return r.reshape(Lq.shape[:-1])

    def support_floor(Pl, Nl, lateral=0.004):
        """lowest allowed inner offset at S0 points: every support sample (selected or not) near the normal line
        stays >= clearance below the face. The hull only covers the support selected inside the region; the plate's
        rolled edge reaches past the opening edge, over support (collar) the hull did not include."""
        P, N = Pl.reshape(-1, 3), Nl.reshape(-1, 3)
        d, ix = sup_tree.query(P, k=64, distance_upper_bound=0.03)
        ok = np.isfinite(d)
        Q = SLall[np.where(ok, ix, 0)]
        v = Q - P[:, None]
        sN = (v * N[:, None]).sum(-1)
        lat = np.linalg.norm(v - sN[..., None] * N[:, None], axis=-1)
        ok &= lat < lateral
        r = np.where(ok, sN, -np.inf).max(1) + cfg.get("clearance", 0.003)
        return np.where(np.isfinite(r), r, -1.0).reshape(Pl.shape[:-1])

    def strip_rows(nrows, ncols):
        """rows of the plate: plane-level curves on S0, smoothed along their length (sigma row_smooth, 4 mm; they
        then sit up to ~0.1 mm inside S0), with normals smoothed the same way (normal_smooth, 8 mm): near the opening
        edge the level curves cross small creases of S0, and the curves and the normals jumped there (a dashed dark
        line along the plate in v4b; a ~10 mm offset along a jumping normal kinks the plate). Both are computed on a
        dense resolution-free sampling and then resampled, so the high and the low get the same plate."""
        levels = np.linspace(reg.d - sw, reg.d, nrows)
        top = mid[0]
        Ps, Ns = [], []
        nd = 800
        for lv in levels:
            r = surf.contour(Pg @ reg.n, lv, reg.bottom, nd, near=top)
            if r is None:
                raise RuntimeError("strip row without an open run at level %.4f" % lv)
            if frame.world(r[0])[1] > frame.world(r[-1])[1]:
                r = r[::-1]
            step = np.linalg.norm(np.diff(r, axis=0), axis=1).mean()
            r = gaussian_filter1d(r, stp.get("row_smooth", 0.004) / max(step, 1e-6), axis=0, mode="nearest")
            n_ = gaussian_filter1d(surf.normal_at(r), stp.get("normal_smooth", 0.008) / max(step, 1e-6), axis=0,
                                   mode="nearest")
            n_ /= np.linalg.norm(n_, axis=-1, keepdims=True)
            sr = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(r, axis=0), axis=1))])
            q = np.linspace(0, sr[-1], ncols)
            Ps.append(np.stack([np.interp(q, sr, r[:, i]) for i in range(3)], -1))
            Nq = np.stack([np.interp(q, sr, n_[:, i]) for i in range(3)], -1)
            Ns.append(Nq / np.linalg.norm(Nq, axis=-1, keepdims=True))
        return np.stack(Ps), np.stack(Ns)

    strip_profile = {}

    def strip_grid(nrows, ncols, clouds, extra=0.0):
        """the plate's height above S0 is ONE profile along its length, computed on a dense resolution-free sampling
        (600 columns, 9 rows across) from the band geometry under it (+ gap) and the support floor, then smoothed with
        a plateau wider than the blur (max-filter 2 x smooth, blur sigma smooth / 2: the blur never dips under a
        narrow peak, so no "max with the raw profile" bumps), and sampled at the requested columns by arc fraction;
        the high and the low share it (the low adds `extra` for its chords)."""
        if "o" not in strip_profile:
            Pd, Nd = strip_rows(9, 600)
            o = fp_query(Pd, clouds, "max")
            o = np.where(np.isnan(o) | (o < 0), 0.0, o).max(0) + gap
            o = np.maximum(o, support_floor(Pd, Nd, lateral=0.006).max(0))
            sd = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(Pd[4], axis=0), axis=1))])
            step = sd[-1] / (len(sd) - 1)
            w = max(3, int(round(stp.get("smooth", 0.015) / step)))
            sm_o = gaussian_filter1d(maximum_filter1d(o, 2 * w + 1, mode="nearest"), w / 2, mode="nearest")
            el, eh = stp.get("end_len", 0.0), stp.get("end_lift", 0.0)
            if eh > 0:                             # lift the plate toward its two ends (over the band ends and rims)
                dist_end = np.minimum(sd, sd[-1] - sd)
                sm_o = sm_o + eh * np.clip(1 - dist_end / el, 0, 1) ** 2
            strip_profile.update(o=np.maximum(sm_o, o), raw_above_smooth=int((o > sm_o + 5e-5).sum()),
                                 frac=sd / sd[-1], window_m=round(w * step, 4))
        P, N = strip_rows(nrows, ncols)
        s_ = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P[nrows // 2], axis=0), axis=1))])
        o = np.interp(s_ / s_[-1], strip_profile["frac"], strip_profile["o"]) + extra
        return P, N, np.broadcast_to(o[None], P.shape[:2]).copy()

    def make(res, high, fixed_sites=None, clouds=None):
        """clouds: footprints of the high's bands; the low stacks against the high's, so both stack the same way."""
        own_clouds = []
        tuck = {}
        V, F, part, polys, ppart, seams = [], [], [], [], [], []
        nverts = [0]
        sites = []
        out_band = {}

        def add_band(Pl, Nl, off, rim_, pid, inner_rows, split=False):
            Pw, Nw = frame.world(Pl), frame.wdir(Nl)
            loops, n_out, i_top, i_bot = profile_loops(Pw, Nw, off, T, rim_, res["arc_deg"], inner_rows,
                                                dent=dents if high else None)
            Lp, C = loops.shape[:2]
            b0 = nverts[0]
            Vb = loops.transpose(1, 0, 2).reshape(-1, 3)
            idx = np.arange(C * Lp).reshape(C, Lp) + b0
            jj, pp = np.meshgrid(np.arange(C - 1), np.arange(Lp), indexing="ij")
            p1 = (pp + 1) % Lp
            q = np.stack([idx[jj, pp], idx[jj, p1], idx[jj + 1, p1], idx[jj + 1, pp]], -1).reshape(-1, 4)
            V.append(Vb)
            nverts[0] += len(Vb)
            if high:
                F.append(np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]]))
                part.append(np.full(2 * len(q), pid))
                for j in (0, C - 1):                # end caps: zipper between the outer and the inner side of the
                    tri = idx[j][cap_zipper(loops[:, j], i_bot)]   # loop (a long curved cap: a fan from its
                    F.append(tri if j == C - 1 else tri[:, ::-1])  # centroid cut through the support)
                    part.append(np.full(len(tri), pid))
            else:
                for f in q:
                    polys.append([int(v) for v in f])
                    ppart.append(pid)
                for j in (0, C - 1):
                    for tr in cap_zipper(loops[:, j], i_bot):
                        polys.append([int(v) for v in (idx[j][tr] if j == C - 1 else idx[j][tr][::-1])])
                        ppart.append(pid)
                    for p in range(0 if res.get("cap_islands") else n_out, Lp):
                        seams.append([int(idx[j, p]), int(idx[j, (p + 1) % Lp])])   # outer edges p < n_out may stay
                for j in range(C - 1):
                    seams.append([int(idx[j, i_top]), int(idx[j + 1, i_top])])
                if pid in res.get("split_inner", []):   # inner face as its own island (cut along the inner bottom)
                    for j in range(C - 1):
                        seams.append([int(idx[j, i_bot]), int(idx[j + 1, i_bot])])
                if split:                          # a cut across the band at its middle column: two islands
                    for p in range(Lp):
                        seams.append([int(idx[C // 2, p]), int(idx[C // 2, (p + 1) % Lp])])
            return Pw, Nw

        for i, b in enumerate(bands):
            nr = res["rows_dome"] if i == 0 else res["rows_lame"]
            Pl, Nl, ts = band_grid(b, nr, res["cols"])
            off = np.broadcast_to((b["base"] + flare * ts)[:, None], Pl.shape[:2]).copy()
            if i > 0:                              # tuck under the band above: outer face <= its lowest point - gap
                above = (clouds if clouds is not None else own_clouds)[i - 1]
                lim = fp_query(Pl, [above], "min") - gap - T - res.get("tuck_extra", 0.0)   # low: room for chords
                need = np.where(np.isnan(lim), 0.0, np.maximum(off - lim, 0.0))
                # deep under the border plate the band ends converge (hidden): the dip stops tuck_under_strip (m)
                # inside the plate's edge, so its transition is hidden too
                need = np.where(-reg.plane(Pl) > sw - prm.get("tuck_under_strip", 0.005), need, 0.0)
                hit = need > 0
                tuck[i] = {"points_lowered": int(hit.sum()), "max_lowered_mm": round(float(need.max()) * 1000, 2)}
                if hit.any():                      # smooth dip (never less than needed): no steps in the lame
                    wc = max(3, int(0.06 * need.shape[1]) | 1)
                    sm_ = gaussian_filter(maximum_filter(need, size=(3, wc), mode="nearest"), (0.7, wc / 3),
                                          mode="nearest")
                    off = np.maximum(off - np.maximum(sm_, need), -0.001)
                tuck[i]["min_inner_offset_mm"] = round(float(off.min()) * 1000, 2)
            off = np.maximum(off, support_floor(Pl, Nl))   # (no-op where the hull already clears the support)
            spec = res["inner_dome"] if i == 0 else res["inner_lame"]
            Pw, Nw = add_band(Pl, Nl, off, rim, i, inner_row_list(spec, nr))
            own_clouds.append(footprint(Pl, off))
            out_band[i] = {"P": Pw, "N": Nw, "off": off, "L": Pl}
            if high and prm.get("groove_last") and i == nb - 1:
                k = int(round(prm.get("groove_t", 0.6) * (nr - 1)))
                gr, gh = prm.get("groove_radius", 0.002), prm.get("groove_height", 0.0008)
                path = Pw[k] + Nw[k] * (off[k] + T + gh - gr)[:, None]   # a low, wide bead (bakes into the normal)
                M = Mesh()
                M.tube(path, gr, 0, n=12)
                V.append(M.V[0])
                F.append(M.F[0] + nverts[0])
                part.append(np.full(len(M.F[0]), i))
                nverts[0] += len(M.V[0])
        nrs = res["strip_rows"]
        Pl, Nl, off = strip_grid(nrs, res["strip_cols"], clouds if clouds is not None else own_clouds,
                                 extra=res.get("strip_extra", 0.0))
        SPw, SNw = add_band(Pl, Nl, off, rim * stp.get("rim_scale", 1.1), nb,
                            inner_row_list(res.get("strip_inner", "all"), nrs), split=res.get("strip_split", False))
        strip = {"P": SPw, "N": SNw, "off": off, "L": Pl}
        for ri, rv in enumerate(prm.get("rivets", [])):
            if fixed_sites is not None:            # the low reuses the high's rivet sites (same rivet, same place)
                site, nrm = np.array(fixed_sites[ri]["site"]), np.array(fixed_sites[ri]["normal"])
            elif rv["on"] == "strip":
                r_ = nrs // 2
                Q = SPw[r_] + SNw[r_] * (off[r_] + T)[:, None]
                Nq = SNw[r_]
                half = np.arange(len(Q)) < len(Q) // 2 if rv["side"] == "front" else np.arange(len(Q)) >= len(Q) // 2
                jj = np.flatnonzero(half)[np.argmin(np.abs(Q[half, 2] - rv["z"]))]
                site, nrm = Q[jj], Nq[jj]
            else:
                bb = out_band[int(rv["on"])]
                Q = bb["P"] + bb["N"] * (bb["off"] + T)[..., None]
                plv = reg.plane(bb["L"])
                C_ = Q.shape[1]
                half = (np.arange(C_) < C_ // 2) if rv["side"] == "front" else (np.arange(C_) >= C_ // 2)
                if "t" in rv:                          # on the band's row t (mid-lame), as near the plate as allowed,
                    rowm = np.zeros(Q.shape[:2], bool)     # where the rivet clears the band above's overlap
                    kr = int(round(rv["t"] * (Q.shape[0] - 1)))
                    below_top = np.linalg.norm(bb["P"][kr] - bb["P"][0], axis=-1)
                    rowm[kr] = below_top >= ov + rv["r"] + rv.get("over_gap", 0.004)
                else:
                    rowm = np.abs(Q[..., 2] - rv["z"]) < 0.005
                okm = (plv <= -(sw + rv["r"] + rv.get("clear", 0.002))) & rowm & half[None, :]
                ii, jj = np.nonzero(okm)
                if not len(ii):
                    raise RuntimeError("no site for rivet %s" % rv)
                kb_ = np.argmax(plv[ii, jj])
                site, nrm = Q[ii[kb_], jj[kb_]], bb["N"][ii[kb_], jj[kb_]]
            sites.append({"spec": rv, "site": [float(v) for v in site], "normal": [float(v) for v in nrm]})
            nrm = nrm / np.linalg.norm(nrm)
            if high:
                M = Mesh()
                M.rivet(site, nrm, rv["r"], 0, n=16, k=6)
                V.append(M.V[0])
                F.append(M.F[0] + nverts[0])
                part.append(np.full(len(M.F[0]), nb + 1))
                nverts[0] += len(M.V[0])
            else:
                ns = res.get("rivet_seg", 8)
                e1 = np.cross(nrm, [0, 0, 1.0])
                e1 /= np.linalg.norm(e1)
                e2 = np.cross(nrm, e1)
                ang = np.linspace(0, 2 * np.pi, ns, endpoint=False)

                def ring(rr, hh):
                    return site + rr * (np.cos(ang)[:, None] * e1 + np.sin(ang)[:, None] * e2) + hh * nrm
                Vr = np.vstack([ring(rv["r"], -0.0006), ring(rv["r"] * 0.62, 0.58 * rv["r"]),
                                site + 0.75 * rv["r"] * nrm])
                b0 = nverts[0]
                for jx in range(ns):
                    j1 = (jx + 1) % ns
                    polys.append([b0 + jx, b0 + j1, b0 + ns + j1, b0 + ns + jx])
                    polys.append([b0 + ns + jx, b0 + ns + j1, b0 + 2 * ns])
                    ppart += [nb + 1, nb + 1]
                V.append(Vr)
                nverts[0] += len(Vr)
        res_out = {"V": np.concatenate(V), "rivets": sites, "bands": out_band, "strip": strip, "clouds": own_clouds,
                   "tuck": tuck}
        if high:
            res_out.update(F=np.concatenate(F), part=np.concatenate(part))
        else:
            res_out.update(polys=polys, part=np.array(ppart), seams=np.array(seams))
        return res_out

    hi = make(prm["high"], True)
    lo = make(prm["low"], False, fixed_sites=hi["rivets"], clouds=hi["clouds"])
    np.savez(a.out + "_high.npz", V=hi["V"].astype(np.float32), F=hi["F"].astype(np.uint32),
             part=hi["part"].astype(np.int32))
    np.savez(a.out + "_low.npz", V=lo["V"].astype(np.float64),
             poly_len=np.array([len(p) for p in lo["polys"]], np.int32),
             poly_idx=np.concatenate(lo["polys"]).astype(np.int32), part=lo["part"].astype(np.int32),
             seams=lo["seams"].astype(np.int32))
    rimw = {str(i): (b["P"][-1] + b["N"][-1] * (b["off"][-1] + T + 0.0015)[:, None]).round(5).tolist()
            for i, b in hi["bands"].items()}
    info.update({"n_bands": nb, "rims": rims,
                 "bands": [{k: round(float(v), 5) for k, v in b.items() if k not in ("H", "An", "Bn")} for b in bands],
                 "band_base_mm": [round(b * 1000, 2) for b in base], "midline_z_top_bottom": [float(zt), float(zb)],
                 "midline_length_m": round(s_bot, 4),
                 "high": {"verts": int(len(hi["V"])), "tris": int(len(hi["F"]))},
                 "low": {"verts": int(len(lo["V"])), "polys": int(len(lo["polys"])),
                         "tris": int(sum(len(p) - 2 for p in lo["polys"])), "seam_edges": int(len(lo["seams"]))},
                 "parts": {"bands": list(range(nb)), "strip": nb, "rivets": nb + 1},
                 "strip_offset_mm_min_max": [round(float(lo["strip"]["off"].min()) * 1000, 2),
                                             round(float(lo["strip"]["off"].max()) * 1000, 2)],
                 "tuck_high": hi["tuck"], "tuck_low": lo["tuck"],
                 "strip_profile": {"raw_columns_above_smoothed": strip_profile["raw_above_smooth"],
                                   "plateau_window_m": strip_profile["window_m"]},
                 "rivets": hi["rivets"], "bbox_high": [hi["V"].min(0).round(4).tolist(), hi["V"].max(0).round(4).tolist()],
                 "rim_curves_world": rimw})
    Path(a.out + ".json").write_text(json.dumps(info, indent=1))
    print("PAULDRON_SHELL", json.dumps({k: info[k] for k in ("high", "low", "band_base_mm", "dome_cap")}),
          json.dumps([{k: r[k] for k in ("frac", "k", "j", "drop_built_mm", "tilt_built_mm")} for r in rims]))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("start")
    s.add_argument("--cfg", required=True)
    s.add_argument("--out", required=True)
    f = sp.add_parser("fit")
    for k in ("--cfg", "--init", "--out"):
        f.add_argument(k, required=True)
    b = sp.add_parser("build")
    for k in ("--cfg", "--shell", "--params", "--out"):
        b.add_argument(k, required=True)
    a = ap.parse_args()
    {"start": start, "fit": fit, "build": build}[a.cmd](a)


if __name__ == "__main__":
    main()
