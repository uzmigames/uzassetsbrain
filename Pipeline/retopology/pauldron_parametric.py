"""Compact shoulder pad (pauldron) built over the shoulder + garment support: dome cap, nested lames with rolled
rims, riveted bars, standing neck flange, as shells that keep a clearance from the support. System Python
(numpy/scipy). Writes an npz with V, F (triangles), part per face (0 iron, 1 leather, 2 buckle metal) and the frame.

  python Pipeline/retopology/pauldron_parametric.py --support body.npz,tunic.npz --out pad.npz --params P.json

Why (shoulder pads 19/20 v2, 08/10/2026): the Meshy pad 19 is one fused 6-8 mm shell whose lames are only slits and
whose two riveted bars span the whole stack, so it cannot be telescoped; warping it to the reference size cracked the
lames. The reference shows a compact cap resting on the robe's shoulder with lames hugging the upper arm.

Frame (cylindrical, on the arm): origin O (humerus head), axis a down the arm, e1 the world "lateral" direction made
perpendicular to a, e2 = a x e1. A point is O + h a + r (cos(phi) e1 + sin(phi) e2): phi 0 lateral, +-90 front/back,
180 medial (shoulder top / neck side above the head). Envelope E(h, phi) = largest distance from the axis of the
support samples in that cell (support within "reach"), dilated and blurred. Every shell uses
r = max(design radius, E + clearance) + its stacking offset, so it keeps the clearance by construction; the design
radius sets the silhouette where the support is lower. The dome is the outermost layer and every lame tucks under the
one above (upper lames overlap lower ones, as in the reference).

params (JSON):
  O, a, lateral                 frame (m, unit vectors)
  h_range [h0, h1]              envelope extent along the axis (m)
  reach, d_h, d_phi             envelope sampling (0.13 m, 0.002 m, 2 deg); env_margin (0.025 m): support farther
                                than this outside the shell radius is beyond the pad and ignored (iterated env_iterations=3 times on the
                                shell it produces); env_blur (cells, 2), env_slack (m, 0.001)
  clearance, thickness, gap     0.003, 0.0025, 0.0008 m; blend_k (0.006 m) softness of the design/support maximum
  rim_radius                    rolled-rim tube radius (0.0022 m)
  ellipse [ax, ay]              cross-section scale lateral/front-back (1, 1)
  dome {h_top, radius, medial_rise, rivets_phi, band, frame}
                                ellipsoidal cap (cross-section scaled by "ellipse") from h_top down to its equator,
                                centre on the arm axis; medial_rise (m) raises the lower edge toward the medial side;
                                rivets_phi (deg list) rivets on the rim; band (m) radius of a thick rim band; frame
                                "spherical" (default: own spherical support envelope, so the clearance lifts the cap
                                over the robe's shoulder) or "cylindrical" (clearance from the arm-axis envelope, added
                                to the design radius: no inflation over the humerus head; on 19/20 it made fins at the
                                medial edge, so the delivered v2 uses "spherical" plus a push-only post pass);
                                cut_plane {point, normal, support_band}: support farther than support_band (m, 0.03)
                                beyond this plane (the pad's medial line measured on the ref) is dropped from the
                                envelopes (otherwise the neck/collar support drags the cap toward the neck)
  lames [[h0, h1, r0, r1], ...] design radius at the top/bottom of each lame; phi_span (deg, default 135)
  groove_last                   true: a groove line across the middle of the last lame
  bars {phi: [...], width}      riveted bars over the lames; rivet_radius
  flange {phi: [a, b], height, row}  standing plate on the dome near its edge (row = fraction of the dome rows,
                                0.85) over the phi range (neck side), rolled top edge and a rivet
  dents {count, amplitude, sigma}   hammered dents on the outer faces; seed
  flap {x: [a, b], y: [a, b], thickness, on}   leather piece lying on the top of the support files listed by
                                index in "on" (default [-1]: the last, the garment), part 1
  arm_strap {h, width, thickness, gap, arm_radius_max, buckle_phi, holes, hole_step_deg}
                                strap ring around the upper arm (part 1), buckle frame + prong (part 2, metal);
                                the hole centres and directions are saved to <out>_holes.npy for a boolean cut
"""
import argparse
import json

import numpy as np
from scipy.ndimage import gaussian_filter, maximum_filter


def tri_samples(V, F, h):
    T = V[F]
    L = np.max(np.linalg.norm(T - np.roll(T, 1, axis=1), axis=2), axis=1)
    out = []
    for m in np.unique(np.ceil(L / h).astype(int)):
        sel = np.ceil(L / h).astype(int) == m
        t = T[sel]
        i, j = np.meshgrid(np.arange(m + 1), np.arange(m + 1))
        k = (i + j) <= m
        u, v = i[k] / m, j[k] / m
        out.append((t[:, None, 0] + u[None, :, None] * (t[:, None, 1] - t[:, None, 0])
                    + v[None, :, None] * (t[:, None, 2] - t[:, None, 0])).reshape(-1, 3))
    return np.concatenate(out)


class Frame:
    def __init__(self, O, a, lateral):
        self.O = np.array(O, float)
        self.a = np.array(a, float) / np.linalg.norm(a)
        e1 = np.array(lateral, float) - np.dot(lateral, self.a) * self.a
        self.e1 = e1 / np.linalg.norm(e1)
        self.e2 = np.cross(self.a, self.e1)

    def radial(self, ph):
        ph = np.radians(ph)
        return np.cos(ph)[..., None] * self.e1 + np.sin(ph)[..., None] * self.e2

    def point(self, h, ph, r):
        return self.O + np.asarray(h)[..., None] * self.a + np.asarray(r)[..., None] * self.radial(ph)

    def coords(self, P):
        d = P - self.O
        h = d @ self.a
        q = d - np.outer(h, self.a)
        return h, np.degrees(np.arctan2(q @ self.e2, q @ self.e1)), np.linalg.norm(q, axis=1)


class Envelope:
    """Largest distance from the arm axis of the support per (h, phi) cell. Only support within env_margin outside the
    current shell radius counts (farther support is beyond the pad's edge); build() is iterated with the shell radius
    it produces, so the shell never passes through support it ignored."""

    def __init__(self, fr, support, prm):
        self.prm = prm
        self.h0, self.h1 = prm["h_range"]
        self.dh, self.dp = prm.get("d_h", 0.002), prm.get("d_phi", 2.0)
        parts = []
        for s in support:
            V, F = np.load(s)["V"].astype(float), np.load(s)["F"].astype(int)
            near = np.linalg.norm(V[F].mean(1) - fr.O, axis=1) < prm.get("reach", 0.13) + 0.15
            parts.append(tri_samples(V, F[near], 0.002))
        S = np.concatenate(parts)
        h, ph, r = fr.coords(S)
        keep = (r < prm.get("reach", 0.13)) & (h > self.h0 - 0.02) & (h < self.h1 + 0.02)
        cut = prm.get("dome", {}).get("cut_plane")   # support beyond the pad's medial line is beyond its edge
        if cut:
            keep &= (S - np.array(cut["point"])) @ np.array(cut["normal"], float) <= cut.get("support_band", 0.03)
        self.h, self.ph, self.r = h[keep], ph[keep], r[keep]
        self.S = S[keep]
        self.nh, self.np_ = int((self.h1 - self.h0) / self.dh) + 1, int(360 / self.dp)
        self.E = np.zeros((self.nh, self.np_))

    def build(self, shell_r):
        prm = self.prm
        keep = self.r < shell_r(self.h, self.ph) + prm.get("env_margin", 0.025)
        ih = np.clip(((self.h[keep] - self.h0) / self.dh).astype(int), 0, self.nh - 1)
        ip = ((self.ph[keep] + 180) / self.dp).astype(int) % self.np_
        E = np.zeros((self.nh, self.np_))
        np.maximum.at(E, (ih, ip), self.r[keep])
        bl = prm.get("env_blur", 2.0)
        E = maximum_filter(E, size=(5, 5), mode=("nearest", "wrap"))
        E = np.maximum(gaussian_filter(E, (bl, bl), mode=("nearest", "wrap")), E - prm.get("env_slack", 0.001))
        self.E = gaussian_filter(E, (bl / 2, bl / 2), mode=("nearest", "wrap"))
        return self

    def __call__(self, h, ph):
        h, ph = np.asarray(h, float), np.asarray(ph, float)
        fh = np.clip((h - self.h0) / self.dh, 0, self.nh - 1.001)
        fp = ((ph + 180) / self.dp) % self.np_
        i0, j0 = np.floor(fh).astype(int), np.floor(fp).astype(int)
        a, b = fh - i0, fp - j0
        j1 = (j0 + 1) % self.np_
        E = self.E
        return ((1 - a) * (1 - b) * E[i0, j0] + a * (1 - b) * E[i0 + 1, j0] + (1 - a) * b * E[i0, j1]
                + a * b * E[i0 + 1, j1])


class Mesh:
    def __init__(self):
        self.V, self.F, self.part = [], [], []
        self.n = 0

    def add(self, V, F, part):
        self.V.append(V)
        self.F.append(F + self.n)
        self.part.append(np.full(len(F), part))
        self.n += len(V)

    def grid_shell(self, inner, outer, part, wrap_phi=False, apex=None):
        """inner/outer (n_h, n_phi, 3) -> closed shell with side walls on the open borders."""
        nt, npp = inner.shape[:2]
        idx = np.arange(nt * npp).reshape(nt, npp)
        jr = np.arange(npp if wrap_phi else npp - 1)
        i = np.arange(nt - 1)
        I, J = np.meshgrid(i, jr, indexing="ij")
        J1 = (J + 1) % npp
        q = np.stack([idx[I, J], idx[I, J1], idx[I + 1, J1], idx[I + 1, J]], -1).reshape(-1, 4)
        off = nt * npp
        F = [q[:, [0, 2, 1]], q[:, [0, 3, 2]], q[:, [0, 1, 2]] + off, q[:, [0, 2, 3]] + off]
        borders = [[(nt - 1, j) for j in range(npp)] + ([(nt - 1, 0)] if wrap_phi else [])]
        if apex is None:
            borders.append([(0, j) for j in range(npp)] + ([(0, 0)] if wrap_phi else []))
        if not wrap_phi:
            borders += [[(k, 0) for k in range(nt)], [(k, npp - 1) for k in range(nt)]]
        for b in borders:
            for (i0, j0), (i1, j1) in zip(b[:-1], b[1:]):
                a0, a1 = idx[i0, j0], idx[i1, j1]
                F.append(np.array([[a0, a1, a1 + off], [a0, a1 + off, a0 + off]]))
        V = np.concatenate([inner.reshape(-1, 3), outer.reshape(-1, 3)])
        if apex is not None:                      # close the first row with fans to an inner and an outer apex
            ai, ao = len(V), len(V) + 1
            V = np.vstack([V, apex[0], apex[1]])
            j = np.arange(npp)
            j1 = (j + 1) % npp
            F.append(np.stack([np.full(npp, ai), idx[0, j1], idx[0, j]], -1))
            F.append(np.stack([np.full(npp, ao), idx[0, j] + off, idx[0, j1] + off], -1))
        self.add(V, np.concatenate(F), part)

    def tube(self, path, radius, part, n=10):
        t = np.gradient(path, axis=0)
        t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-12)
        b1 = np.cross(t, [0, 0, 1.0])
        bad = np.linalg.norm(b1, axis=1) < 1e-6
        b1[bad] = np.cross(t[bad], [1.0, 0, 0])
        b1 /= np.linalg.norm(b1, axis=1, keepdims=True)
        b2 = np.cross(t, b1)
        ang = np.linspace(0, 2 * np.pi, n, endpoint=False)
        ring = path[:, None] + radius * (np.cos(ang)[None, :, None] * b1[:, None] + np.sin(ang)[None, :, None] * b2[:, None])
        m = len(path)
        idx = np.arange(m * n).reshape(m, n)
        F = []
        for i in range(m - 1):
            for j in range(n):
                j1 = (j + 1) % n
                F += [[idx[i, j], idx[i + 1, j], idx[i + 1, j1]], [idx[i, j], idx[i + 1, j1], idx[i, j1]]]
        V = np.vstack([ring.reshape(-1, 3), path[0], path[-1]])
        c0, c1 = m * n, m * n + 1
        for j in range(n):
            j1 = (j + 1) % n
            F += [[c0, idx[0, j1], idx[0, j]], [c1, idx[m - 1, j], idx[m - 1, j1]]]
        self.add(V, np.array(F), part)

    def rivet(self, center, normal, radius, part, n=12, k=5):
        normal = normal / np.linalg.norm(normal)
        a = np.cross(normal, [0, 0, 1.0])
        a = a / np.linalg.norm(a) if np.linalg.norm(a) > 1e-6 else np.array([1.0, 0, 0])
        b = np.cross(normal, a)
        P = [center - normal * 0.0015]
        for q in range(k):
            el = np.pi / 2 * q / k
            for f in np.linspace(0, 2 * np.pi, n, endpoint=False):
                P.append(center + radius * np.cos(el) * (np.cos(f) * a + np.sin(f) * b) + 0.75 * radius * np.sin(el) * normal)
        P.append(center + 0.75 * radius * normal)
        P = np.array(P)
        F = []
        for j in range(n):
            F.append([0, 1 + (j + 1) % n, 1 + j])
        for q in range(k - 1):
            r0, r1 = 1 + q * n, 1 + (q + 1) * n
            for j in range(n):
                j1 = (j + 1) % n
                F += [[r0 + j, r0 + j1, r1 + j1], [r0 + j, r1 + j1, r1 + j]]
        top, rl = len(P) - 1, 1 + (k - 1) * n
        for j in range(n):
            F.append([rl + j, rl + (j + 1) % n, top])
        self.add(P, np.array(F), part)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--support", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--params", required=True)
    a = ap.parse_args()
    prm = json.loads(open(a.params).read()) if a.params.endswith(".json") else json.loads(a.params)
    fr = Frame(prm["O"], prm["a"], prm["lateral"])
    clear, t, gap = prm.get("clearance", 0.003), prm.get("thickness", 0.0025), prm.get("gap", 0.0008)
    rim = prm.get("rim_radius", 0.0022)
    ax, ay = prm.get("ellipse", [1.0, 1.0])
    rng = np.random.default_rng(prm.get("seed", 0))
    dn = prm.get("dents", {})
    lames = prm["lames"]
    nl = len(lames)
    dome = prm["dome"]
    h_top, Rd = dome["h_top"], dome["radius"]
    hc = h_top + Rd
    M = Mesh()

    def ani(ph):
        ph = np.radians(ph)
        return 1.0 / np.sqrt((np.cos(ph) / ax) ** 2 + (np.sin(ph) / ay) ** 2)

    def design_r(h, ph):
        """design radius of the outer silhouette (dome sphere above hc, lames below), used to filter the support"""
        h = np.asarray(h, float)
        rd = np.sqrt(np.maximum(Rd ** 2 - (np.minimum(h, hc) - hc) ** 2, 0))
        hs = np.array([l[0] for l in lames] + [lames[-1][1]])
        rs = np.array([l[2] for l in lames] + [lames[-1][3]])
        rl = np.interp(h, hs, rs)
        return np.where(h <= hc, np.maximum(rd, 0.01), np.maximum(rl, rd)) * ani(ph)

    env = Envelope(fr, a.support.split(","), prm)
    k_b = prm.get("blend_k", 0.006)
    env.build(design_r)
    for _ in range(prm.get("env_iterations", 3)):  # follow the shell radius the support itself produces
        env.build(lambda h, ph: (design_r(h, ph) + env(h, ph) + clear
                                 + np.sqrt((design_r(h, ph) - env(h, ph) - clear) ** 2 + k_b * k_b)) / 2 + 0.015)
    if dn.get("count"):
        DP = fr.point(rng.uniform(h_top, lames[-1][1], dn["count"]), rng.uniform(-180, 180, dn["count"]),
                      np.full(dn["count"], 0.05))
        DA = rng.uniform(-1, 1, dn["count"]) * dn.get("amplitude", 0.0003)

    def dents(H, PH):
        if not dn.get("count"):
            return 0.0
        Q = fr.point(H, PH, np.full(H.shape, 0.05)).reshape(-1, 3)
        out = np.zeros(len(Q))
        s2 = 2 * dn.get("sigma", 0.005) ** 2
        for k in range(0, len(DP), 200):
            d2 = ((Q[:, None] - DP[k:k + 200][None]) ** 2).sum(-1)
            out += (DA[k:k + 200][None] * np.exp(-d2 / s2)).sum(-1)
        return out.reshape(H.shape)

    def smax(x, y, k=prm.get("blend_k", 0.006)):    # smooth maximum (>= both): no crease where the support takes over
        return (x + y + np.sqrt((x - y) ** 2 + k * k)) / 2

    def shell(H, PH, design, off, detail=True):
        R = smax(design, env(H, PH) + clear) + off
        Ro = R + t + (dents(H, PH) if detail else 0.0)
        return fr.point(H, PH, R), fr.point(H, PH, Ro), R, Ro

    stack = (nl + 1) * (t + gap)
    # Dome: a spherical cap built in spherical coordinates around its own centre Cd (on the arm axis at the equator),
    # with its own support envelope in that frame: near the top "radially outward" points up, so the clearance lifts
    # the cap over the robe's shoulder instead of pushing it sideways (the cylindrical frame cannot do that there).
    ph = np.linspace(-180, 180, 361)[:-1]
    Cd = fr.O + hc * fr.a
    pole = -fr.a
    v = env.S - Cd
    rs = np.linalg.norm(v, axis=1)
    ths = np.degrees(np.arccos(np.clip((v @ pole) / np.maximum(rs, 1e-12), -1, 1)))
    phs = np.degrees(np.arctan2(v @ fr.e2, v @ fr.e1))
    ks = (rs < Rd * max(ax, ay) + prm.get("env_margin", 0.025) + stack) & (ths < 105)
    dth = 1.0
    nth, nph = int(105 / dth) + 1, 360
    Es = np.zeros((nth, nph))
    np.maximum.at(Es, ((ths[ks] / dth).astype(int), ((phs[ks] + 180)).astype(int) % nph), rs[ks])
    bl = prm.get("env_blur", 2.0)
    Es = maximum_filter(Es, size=(5, 5), mode=("nearest", "wrap"))
    Es = np.maximum(gaussian_filter(Es, (bl, bl), mode=("nearest", "wrap")), Es - prm.get("env_slack", 0.001))
    Es = gaussian_filter(Es, (bl / 2, bl / 2), mode=("nearest", "wrap"))

    def env_s(th, ph_):
        ft = np.clip(th / dth, 0, nth - 1.001)
        fp = (ph_ + 180) % 360
        i0, j0 = np.floor(ft).astype(int), np.floor(fp).astype(int) % nph
        aa, bb = ft - i0, fp - np.floor(fp)
        j1 = (j0 + 1) % nph
        return ((1 - aa) * (1 - bb) * Es[i0, j0] + aa * (1 - bb) * Es[i0 + 1, j0] + (1 - aa) * bb * Es[i0, j1]
                + aa * bb * Es[i0 + 1, j1])

    rise = np.degrees(np.arcsin(np.clip(dome.get("medial_rise", 0.0) / Rd, 0, 0.95)))
    th_end = 90 - rise * (1 - np.cos(np.radians(ph))) / 2          # the medial edge sits higher (over the shoulder)
    sv = 1 - np.cos(np.linspace(0.03, np.pi / 2, 70))
    TH = sv[:, None] * th_end[None]
    PH = np.broadcast_to(ph[None], TH.shape)
    U = np.cos(np.radians(TH))[..., None] * pole + np.sin(np.radians(TH))[..., None] * fr.radial(PH)
    ell = Rd * np.sqrt(np.cos(np.radians(TH)) ** 2 + (np.sin(np.radians(TH)) * ani(PH)) ** 2)   # ellipsoid: round pole
    if dome.get("frame", "spherical") == "spherical":
        R = smax(ell, env_s(TH, PH) + clear) + stack - (t + gap)
    else:                                          # cylindrical clearance (the cap does not inflate over the head)
        P0 = Cd + U * ell[..., None]
        Hc0, PHc0, Rc0 = fr.coords(P0.reshape(-1, 3))
        Rc = smax(Rc0, env(Hc0, PHc0) + clear).reshape(ell.shape)
        R = ell + (Rc - Rc0.reshape(ell.shape)) + stack - (t + gap)   # additive: no blow-up near the axis
    inner = Cd + U * R[..., None]
    Hc, PHc, _ = fr.coords(inner.reshape(-1, 3))
    Ro = R + t + np.asarray(dents(Hc.reshape(R.shape), PHc.reshape(R.shape)))
    outer = Cd + U * Ro[..., None]
    apex_in = Cd + pole * R[0].mean()
    M.grid_shell(inner, outer, 0, wrap_phi=True, apex=(apex_in, apex_in + pole * t))
    M.tube(np.vstack([outer[-1], outer[-1][:1]]), rim, 0)
    dome_outer, dome_ph = outer, ph
    for prv in dome.get("rivets_phi", []):         # rivets on the dome rim (ref 20: front and back of the rim band)
        j = int(np.argmin(np.abs(((ph - prv + 180) % 360) - 180)))
        rr = int(outer.shape[0] * 0.93)
        M.rivet(outer[rr, j], fr.radial(np.array(float(ph[j]))), prm.get("rivet_radius", 0.004), 0)
    if dome.get("band"):                           # thick rim band at the dome's lower edge
        M.tube(np.vstack([outer[-1], outer[-1][:1]]) + np.vstack([fr.radial(ph), fr.radial(ph[:1])]) * 0.001,
               dome["band"], 0)
    span = prm.get("phi_span", 135)
    lame_outer = []
    for k, (h0, h1, r0, r1) in enumerate(lames):
        hh = np.linspace(h0, h1, 30)
        ph = np.linspace(-span, span, 140)
        H, PH = np.meshgrid(hh, ph, indexing="ij")
        design = (r0 + (r1 - r0) * (H - h0) / (h1 - h0)) * ani(PH)
        inner, outer, R, Ro = shell(H, PH, design, stack - (k + 2) * (t + gap))
        M.grid_shell(inner, outer, 0)
        M.tube(outer[-1], rim, 0)
        lame_outer.append((hh, ph, Ro))
        if k == nl - 1 and prm.get("groove_last"):
            M.tube(outer[len(hh) // 2] + fr.radial(ph) * 0.0005, rim * 0.55, 0)
    bars = prm.get("bars", {})
    for phc in bars.get("phi", []):
        hh = np.linspace(lames[0][0] - 0.004, lames[-1][1], 60)
        half = np.degrees(bars.get("width", 0.018) / 2 / 0.05)
        ph = np.linspace(phc - half, phc + half, 8)
        H, PH = np.meshgrid(hh, ph, indexing="ij")
        top = env(H, PH) + clear
        for (lh, lp, LRo) in lame_outer:
            ii = np.clip(np.searchsorted(lh, H[:, 0]), 0, len(lh) - 1)
            inside = (H[:, 0] >= lh[0]) & (H[:, 0] <= lh[-1])
            jj = np.argmin(np.abs(lp[:, None] - ph[None]), axis=0)
            vals = LRo[ii][:, jj]
            top = np.where(inside[:, None], np.maximum(top, vals), top)
        Ri = top + gap + rim * 1.5
        M.grid_shell(fr.point(H, PH, Ri), fr.point(H, PH, Ri + t), 0)
        for (h0, h1, r0, r1) in lames:
            i = np.argmin(np.abs(hh - (h0 + h1) / 2))
            c = fr.point(np.array(hh[i]), np.array(float(phc)), np.array(Ri[i].max() + t))
            M.rivet(c, fr.radial(np.array(float(phc))), prm.get("rivet_radius", 0.004), 0)
    fl = prm.get("flange")
    if fl:                                         # standing plate along the dome's medial edge (neck side)
        rel = (dome_ph - fl["phi"][0]) % 360
        cols = np.flatnonzero(rel <= (fl["phi"][1] - fl["phi"][0]) % 360)
        cols = cols[np.argsort(rel[cols])]
        row = int(dome_outer.shape[0] * fl.get("row", 0.85))
        base = dome_outer[row, cols]
        nrm = fr.radial(dome_ph[cols])
        up = np.array([0, 0, 1.0])
        top = base + up * fl["height"]
        M.grid_shell(np.stack([base, top]), np.stack([base, top]) + nrm[None] * t, 0)
        M.tube(top + nrm * t / 2, rim * 1.3, 0)
        mid = len(cols) // 2
        M.rivet(base[mid] + up * fl["height"] * 0.4 + nrm[mid] * t, nrm[mid], prm.get("rivet_radius", 0.004), 0)
    fp = prm.get("flap")
    if fp:                                         # leather flap lying on the garment top (height map + clearance)
        Ssup = []
        lie_on = [a.support.split(",")[k] for k in fp.get("on", [-1])]   # the garment(s) it lies on (default: last)
        for sp in lie_on:
            Vs, Fs = np.load(sp)["V"].astype(float), np.load(sp)["F"].astype(int)
            c = Vs[Fs].mean(1)
            near = (c[:, 0] > min(fp["x"]) - 0.03) & (c[:, 0] < max(fp["x"]) + 0.03) &                    (c[:, 1] > fp["y"][0] - 0.03) & (c[:, 1] < fp["y"][1] + 0.03)
            Ssup.append(tri_samples(Vs, Fs[near], 0.002))
        Ssup = np.concatenate(Ssup)
        gx = np.linspace(fp["x"][0], fp["x"][1], 40)
        gy = np.linspace(fp["y"][0], fp["y"][1], 60)
        X, Y = np.meshgrid(gx, gy, indexing="ij")
        cell = 0.004
        ij = np.floor((Ssup[:, :2] - [min(fp["x"]) - 0.03, fp["y"][0] - 0.03]) / cell).astype(int)
        Hm = np.full(ij.max(0) + 1, -np.inf)
        np.maximum.at(Hm, (ij[:, 0], ij[:, 1]), Ssup[:, 2])
        Hm = maximum_filter(Hm, size=3)
        Hm[~np.isfinite(Hm)] = Hm[np.isfinite(Hm)].min()
        Hs = gaussian_filter(Hm, 2.0)                  # smooth top; the slack keeps it above the raw maxima
        q = np.floor((np.stack([X, Y], -1) - [min(fp["x"]) - 0.03, fp["y"][0] - 0.03]) / cell).astype(int)
        Z = Hs[q[..., 0], q[..., 1]]
        Z = Z + np.max(Hm[q[..., 0], q[..., 1]] - Z) * 0 + gaussian_filter(np.maximum(Hm[q[..., 0], q[..., 1]] - Z, 0), 3) + clear
        Z = gaussian_filter(Z, 1.0)
        lower = np.stack([X, Y, Z], -1)
        M.grid_shell(lower, lower + [0, 0, fp.get("thickness", 0.003)], 1)
    st = prm.get("arm_strap")
    if st:                                         # strap around the upper arm (between humerus and garment)
        hs, w, th = st["h"], st.get("width", 0.018), st.get("thickness", 0.0035)
        ph = np.linspace(-180, 180, 145)[:-1]
        Sb = np.load(a.support.split(",")[0])
        hh_, pp_, rr_ = fr.coords(tri_samples(Sb["V"].astype(float), Sb["F"].astype(int)[
            np.linalg.norm(Sb["V"][Sb["F"].astype(int)].mean(1) - fr.point(np.array(hs), np.array(0.0), np.array(0.0)), axis=1) < 0.08], 0.002))
        arm = (np.abs(hh_ - hs) < w) & (rr_ < st.get("arm_radius_max", 0.035))
        ra = np.zeros(len(ph))
        ip = ((pp_[arm] + 180) / 2.5).astype(int) % len(ph)
        np.maximum.at(ra, ip, rr_[arm])
        ra = gaussian_filter(maximum_filter(ra, size=5, mode="wrap"), 2, mode="wrap") + st.get("gap", 0.004)
        hh = np.linspace(hs - w / 2, hs + w / 2, 8)
        H, PH = np.meshgrid(hh, ph, indexing="ij")
        R = np.broadcast_to(ra[None], H.shape)
        M.grid_shell(fr.point(H, PH, R), fr.point(H, PH, R + th), 1, wrap_phi=True)
        pb = st.get("buckle_phi", -60.0)           # buckle: rectangular frame + prong on the outer face
        jb = int(np.argmin(np.abs(ph - pb)))
        rb = ra[jb] + th + 0.0025
        half = np.degrees(0.014 / rb)
        corners_ph = [pb - half, pb + half, pb + half, pb - half, pb - half]
        corners_h = [hs - w * 0.7, hs - w * 0.7, hs + w * 0.7, hs + w * 0.7, hs - w * 0.7]
        for k in range(4):
            seg_h = np.linspace(corners_h[k], corners_h[k + 1], 12)
            seg_p = np.linspace(corners_ph[k], corners_ph[k + 1], 12)
            M.tube(fr.point(seg_h, seg_p, np.full(12, rb)), 0.0022, 2)
        seg_p = np.linspace(pb, pb + half * 1.4, 10)
        M.tube(fr.point(np.full(10, hs), seg_p, np.full(10, rb - 0.0005)), 0.0011, 2)
        holes = [pb + half * 1.6 + k * st.get("hole_step_deg", 9.0) for k in range(st.get("holes", 5))]
        hole_pts = fr.point(np.full(len(holes), hs), np.array(holes), np.array([ra[int(np.argmin(np.abs(ph - ((x + 180) % 360 - 180))))] for x in holes]))
        np.save(a.out.replace(".npz", "_holes.npy"), np.c_[hole_pts, fr.radial(np.array(holes))])
    V = np.concatenate(M.V)
    F = np.concatenate(M.F)
    part = np.concatenate(M.part)
    np.savez(a.out, V=V.astype(np.float32), F=F.astype(np.uint32), part=part.astype(np.int32),
             frame=np.array([fr.O, fr.a, fr.e1, fr.e2]))
    print("PAULDRON", json.dumps({"verts": len(V), "tris": len(F),
                                  "bbox": [V.min(0).round(4).tolist(), V.max(0).round(4).tolist()]}))


if __name__ == "__main__":
    main()
