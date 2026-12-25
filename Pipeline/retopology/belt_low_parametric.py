"""Parametric low for a belt/strap ring with holes, overlapping strap end, keeper and buckle (pilot: 23-Cinto).

  blender -b PIECE.blend --python belt_low_parametric.py -- PARAMS.json OUT.blend

Reads the high named in PARAMS from the open piece file (world space) and writes a copy with a new low (any previous
low of that name is replaced). Everything is built in unrolled coordinates around the ring centre: theta, z and n
(offset from the band's fitted inner face), each part fitted to area-weighted samples of the high:
  band     sections every degree (top/bottom/inner/outer faces by normal class), 8-vertex profile, holes found by rays
           and built as 8-point ellipse cells with a tunnel; no base section is kept inside a hole cell
  strap    overlapping end from inside the buckle to the tip: outer height fitted on clean ranges, top/bottom edges
           measured per section (never within 0.25 mm of a band edge), tip sections from the high's nub top/bottom
           surfaces with the measured lifted underside
  keeper   loop from the measured outer profile, swept across its width
  buckle   rounded frame whose front/back are planes n(theta, z) fitted to the high's bars (tilted frames are common),
           bevelled, walls cut at every corner; prong box measured from the high
UV: band strips get a constructed UV (arc length x height, or x radius for top/bottom; segments split at uv_cuts_deg);
the other parts are unwrapped (MINIMUM_STRETCH) along their construction seams. Then run the UV chain of the
professional-uv skill (normalize -> pack -> validate) before baking.
PARAMS (metres/degrees): high, low, centre [x, y], band_n_max, sections, min_gap_deg, interp_ranges_deg,
outer_covered_deg, holes{theta_min, theta_max, step_deg, step_z, min_samples}, hole_cell_scale, smooth_deg,
strap{theta_start, theta_tip_base, theta_tip, sections, n_min, n_max, thickness, fit_ranges_deg, prong_z,
edge_skip_deg, tip_sections, rest_overlap}, keeper{theta, thickness, measure_theta}, frame{outer_theta, outer_z,
inner_theta, inner_z, chamfer_*, corner_deg, corner_z, corner_segments, bevel_deg, bevel_z, bar_probe},
prong{theta, z}, uv_cuts_deg, sharp_deg, samples, dump_samples (diagnostic npz of the unrolled high).
Prints BAND_FIT, HOLES, STRAP, KEEPER, FRAME_PLANES_MM and BELT_LOW (tris and high<->low distances in mm).
A built low is not a fidelity pass: bake and compare low+normal x high (AGENTS.md).
"""
import bpy, bmesh, sys, json, math, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
a = sys.argv[sys.argv.index('--')+1:]
P = json.loads(open(a[0], encoding="utf-8").read()); out = a[1]
bpy.context.preferences.filepaths.save_version = 0; bpy.context.preferences.filepaths.file_preview_type = 'NONE'
sc = bpy.context.scene
old_low = bpy.data.objects.get(P["low"])
if old_low is not None: bpy.data.objects.remove(old_low)             # rebuilding: the piece file may hold the previous low
high = bpy.data.objects[P["high"]]
me = high.data; M = np.array(high.matrix_world)
co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
c = np.array(P["centre"], float)
th = np.arctan2(co[:, 1] - c[1], co[:, 0] - c[0]); r = np.hypot(co[:, 0] - c[0], co[:, 1] - c[1]); z = co[:, 2]
hb = bmesh.new(); hb.from_mesh(me); hb.transform(high.matrix_world); tree = BVHTree.FromBMesh(hb)

def circ_smooth(v, w):
    k = np.ones(w) / w; return np.convolve(np.r_[v[-w:], v, v[:w]], k, mode="same")[w:-w]

# 1. dense area-weighted surface samples of the high (flat areas have few vertices), with face normals
me.calc_loop_triangles()
tri = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get("vertices", tri); tri = tri.reshape(-1, 3)
A_, B_, C_ = co[tri[:, 0]], co[tri[:, 1]], co[tri[:, 2]]
cr = np.cross(B_ - A_, C_ - A_); ar = 0.5 * np.linalg.norm(cr, axis=1); fn = cr / (2 * ar[:, None] + 1e-15)
rng = np.random.default_rng(0); NSMP = P.get("samples", 1500000)
fi = rng.choice(len(tri), NSMP, p=ar / ar.sum()); u1, u2 = rng.random(NSMP), rng.random(NSMP)
flip = u1 + u2 > 1; u1[flip], u2[flip] = 1 - u1[flip], 1 - u2[flip]
sp = A_[fi] + u1[:, None] * (B_[fi] - A_[fi]) + u2[:, None] * (C_[fi] - A_[fi]); sn = fn[fi]
sth = np.arctan2(sp[:, 1] - c[1], sp[:, 0] - c[0]); sr = np.hypot(sp[:, 0] - c[0], sp[:, 1] - c[1]); sz = sp[:, 2]
radial = np.stack([np.cos(sth), np.sin(sth)], 1); nr = (sn[:, :2] * radial).sum(1); nz = sn[:, 2]
# unrolling: inner face radius per angle -> offset n from it
NB = 720
bb = np.clip(((sth + np.pi) / (2 * np.pi) * NB).astype(int), 0, NB - 1)
rin = np.full(NB, np.nan)
for i in range(NB):
    m = (bb == i) & (nr < -0.8)
    if m.sum() > 20: rin[i] = np.percentile(sr[m], 2)
ok = np.isfinite(rin); rin = np.interp(np.arange(NB), np.flatnonzero(ok), rin[ok], period=NB)
rin = circ_smooth(rin, 7)
sn_off = sr - rin[bb]
NMAX = P["band_n_max"]
b = np.clip(((th + np.pi) / (2 * np.pi) * NB).astype(int), 0, NB - 1); n = r - rin[b]

# 2. section fit every 1 deg from face-classified samples: inner face (normal in), outer face (normal out, below the
#    strap layer), top and bottom faces (normal +-z); buckle/keeper zones interpolated, outer face from the thickness
#    where the strap covers it
ND = 360
thd = -np.pi + (np.arange(ND) + 0.5) * 2 * np.pi / ND
skip = [tuple(np.radians(v)) for v in P["interp_ranges_deg"]]
covered = [tuple(np.radians(v)) for v in P["outer_covered_deg"]]
sec = np.full((ND, 6), np.nan)
for i, t in enumerate(thd):
    if any(lo <= t <= hi for lo, hi in skip): continue
    cv = any(lo <= t <= hi for lo, hi in covered)
    near = np.abs(np.angle(np.exp(1j * (sth - t)))) < np.radians(0.6)
    lay = near & (sn_off > -0.0008) & (sn_off < NMAX)
    top = lay & (nz > 0.8); bot = lay & (nz < -0.8)
    if top.sum() < 10 or bot.sum() < 10: continue
    zt, zb = np.median(sz[top]), np.median(sz[bot]); zm = 0.5 * (zb + zt)
    core = (sz > zb + 0.004) & (sz < zt - 0.004)
    inn = lay & core & (nr < -0.8) & (sn_off < 0.0015)
    if inn.sum() < 10: continue
    bi = np.polyfit(sz[inn] - zm, sr[inn], 1); bo = [np.nan, np.nan]
    if not cv:
        mo = lay & core & (nr > 0.8) & (sn_off > 0.002)
        if mo.sum() >= 10: bo = np.polyfit(sz[mo] - zm, sr[mo], 1)
    sec[i] = [zb, zt, bi[1], bi[0], bo[1], bo[0]]
ok = np.isfinite(sec[:, 0]); oko = np.isfinite(sec[:, 4])
tmed = float(np.median(sec[oko, 4] - sec[oko, 2]))
for j in range(4): sec[:, j] = np.interp(np.arange(ND), np.flatnonzero(ok), sec[ok, j], period=ND)
sec[~oko, 4] = sec[~oko, 2] + tmed; sec[~oko, 5] = sec[~oko, 3]
for j in range(6): sec[:, j] = circ_smooth(sec[:, j], P.get('smooth_deg', 11))
def S(t):                                   # section parameters at any angle (linear interpolation, periodic)
    f = (t + np.pi) / (2 * np.pi) * ND - 0.5; i0 = int(np.floor(f)) % ND; w = f - np.floor(f)
    return (1 - w) * sec[i0] + w * sec[(i0 + 1) % ND]
SA = np.array([S(t) for t in np.radians(np.arange(-180, 180.01, 0.25))])
def rinS_vec(tt, zz):
    f = (np.degrees(tt) + 180) / 0.25; i0 = np.clip(np.floor(f).astype(int), 0, len(SA) - 2); w = f - i0
    sa = (1 - w)[:, None] * SA[i0] + w[:, None] * SA[i0 + 1]
    return sa[:, 2] + sa[:, 3] * (zz - 0.5 * (sa[:, 0] + sa[:, 1]))
nS = sr - rinS_vec(sth, sz)
if P.get("dump_samples"):                                               # diagnostics: unrolled high samples
    np.savez_compressed(P["dump_samples"], sth=sth.astype(np.float32), sz=sz.astype(np.float32), nS=nS.astype(np.float32), nr=nr.astype(np.float32), nz=nz.astype(np.float32), SA=SA, centre=c)
def measure_keeper(t0d, t1d, step=0.001):
    m = (np.degrees(sth) > t0d) & (np.degrees(sth) < t1d)
    zs = np.arange(sz[m].min(), sz[m].max() + 1e-9, step); front, back = [], []
    for z0 in zs:
        mm = m & (np.abs(sz - z0) < step * 0.6)
        if mm.sum() < 8: continue
        front.append((np.percentile(nS[mm], 99), z0)); back.append((np.percentile(nS[mm], 1), z0))
    front = front[::max(1, len(front) // 14)] + [front[-1]]; back = back[::max(1, len(back) // 10)] + [back[-1]]
    zlo, zhi = sz[m].min(), sz[m].max()
    loop = [(0.5 * (front[0][0] + back[0][0]), zlo)] + front + [(0.5 * (front[-1][0] + back[-1][0]), zhi)] + back[::-1]
    out_ = []
    for q in loop:
        if not out_ or abs(q[0] - out_[-1][0]) + abs(q[1] - out_[-1][1]) > 1e-4: out_.append(q)
    return out_
print("BAND_FIT", json.dumps({"fitted_deg": int(ok.sum()), "thickness_mm": round(tmed * 1000, 2), "height_mm_p50": round(float(np.median(sec[:, 1] - sec[:, 0])) * 1000, 1)}))

# 3. holes: rays through the band (both layers) along -radial
H = P["holes"]; samples = []
for tdeg in np.arange(H["theta_min"], H["theta_max"], H["step_deg"]):
    t = math.radians(tdeg); zb, zt, ia, ib, oa, ob = S(t); zm = 0.5 * (zb + zt); u = Vector((math.cos(t), math.sin(t), 0))
    for zz in np.arange(zb + 0.006, zt - 0.006, H["step_z"]):
        ro = oa + ob * (zz - zm) + 0.02; ri = ia + ib * (zz - zm) - 0.002
        if tree.ray_cast(Vector((c[0], c[1], zz)) + u * ro, -u, ro - ri)[0] is None: samples.append((tdeg, zz))
samples = np.array(samples); holes = []
if len(samples):
    tg = np.round((samples[:, 0] - H["theta_min"]) / H["step_deg"]).astype(int); zg = np.round((samples[:, 1] - 1.0) / H["step_z"]).astype(int)
    g = np.zeros((tg.max() + 2, zg.max() - zg.min() + 3), bool); g[tg, zg - zg.min() + 1] = True
    lab = np.zeros(g.shape, int); k = 0
    for i0, j0 in zip(*np.nonzero(g)):
        if lab[i0, j0]: continue
        k += 1; st = [(i0, j0)]; lab[i0, j0] = k
        while st:
            i1, j1 = st.pop()
            for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                a1, b1 = i1 + di, j1 + dj
                if 0 <= a1 < g.shape[0] and 0 <= b1 < g.shape[1] and g[a1, b1] and not lab[a1, b1]: lab[a1, b1] = k; st.append((a1, b1))
    for kk in range(1, k + 1):
        ii, jj = np.nonzero(lab == kk)
        if len(ii) < H["min_samples"]: continue
        tt = H["theta_min"] + ii * H["step_deg"]; zz = 1.0 + (jj + zg.min() - 1) * H["step_z"]
        holes.append({"t": float(np.radians(tt.mean())), "hw": float(np.radians((tt.max() - tt.min()) / 2 + H["step_deg"] / 2)),
                      "z": float(zz.mean()), "hz": float((zz.max() - zz.min()) / 2 + H["step_z"] / 2)})
holes.sort(key=lambda h: h["t"])
fr = float(np.median([(h["z"] - S(h["t"])[0]) / (S(h["t"])[1] - S(h["t"])[0]) for h in holes])) if holes else 0.5
hz = float(np.median([h["hz"] for h in holes])) if holes else 0.003
print("HOLES", len(holes), "row frac", round(fr, 3), "half height mm", round(hz * 1000, 2),
      "angles deg", [round(math.degrees(h["t"]), 1) for h in holes], "half width deg", [round(math.degrees(h["hw"]), 2) for h in holes])

# 4. section angles: uniform base + both edges of every hole (base sections too close to a hole edge are dropped)
base = list(-np.pi + (np.arange(P["sections"]) + 0.5) * 2 * np.pi / P["sections"])
edges = []
CS = P.get("hole_cell_scale", [1.7, 1.55])
for h in holes: edges += [h["t"] - CS[0] * h["hw"], h["t"] + CS[0] * h["hw"]]
gap_ = np.radians(P["min_gap_deg"])                                       # no base section inside a hole cell or near its edges
keep = [t for t in base if all(abs(np.angle(np.exp(1j * (t - h["t"])))) > CS[0] * h["hw"] + gap_ for h in holes)]
angles = sorted(keep + edges)
hole_cells = {angles.index(h["t"] - CS[0] * h["hw"]): h for h in holes}
NS = len(angles)
# 5. band mesh, 8-vertex profile: inner bottom, outer bottom, outer lo, outer hi, outer top, inner top, inner hi, inner lo
bm = bmesh.new(); ring = []; holes_geo = []
FT = bm.faces.layers.int.new("ftype")          # 1 bottom, 2 outer, 3 top, 4 inner (UV by construction); 0 unwrapped
UVL = bm.loops.layers.uv.new("UVMap")
KK_TYPE = {0: 1, 1: 2, 2: 2, 3: 2, 4: 3, 5: 4, 6: 4, 7: 4}
for t in angles:
    zb, zt, ia, ib, oa, ob = S(t); zm = 0.5 * (zb + zt); u = np.array([math.cos(t), math.sin(t)])
    zh = zb + fr * (zt - zb); zl, zu = zh - CS[1] * hz, zh + CS[1] * hz
    rI = lambda zz: ia + ib * (zz - zm); rO = lambda zz: oa + ob * (zz - zm)
    prof = [(rI(zb), zb), (rO(zb), zb), (rO(zl), zl), (rO(zu), zu), (rO(zt), zt), (rI(zt), zt), (rI(zu), zu), (rI(zl), zl)]
    ring.append([bm.verts.new((c[0] + rr * u[0], c[1] + rr * u[1], zz)) for rr, zz in prof])
for i in range(NS):
    A, B = ring[i], ring[(i + 1) % NS]
    for kk in range(8):
        if i in hole_cells and kk in (2, 6): continue                     # outer and inner cells of a hole stay open
        bm.faces.new((A[kk], A[(kk + 1) % 8], B[(kk + 1) % 8], B[kk]))[FT] = KK_TYPE[kk]
    if i in hole_cells:                                                   # 8-point ellipse hole inside the cell, tunnel through
        h = hole_cells[i]; tA, tB = angles[i], angles[(i + 1) % NS]
        def ell(side):
            pts_ = []
            for k8 in range(8):
                a8 = 2 * math.pi * k8 / 8
                tt = h["t"] + h["hw"] * math.cos(a8)
                zb_, zt_, ia_, ib_, oa_, ob_ = S(tt); zm_ = 0.5 * (zb_ + zt_); zc = zb_ + fr * (zt_ - zb_) + hz * math.sin(a8)
                rr = (oa_ + ob_ * (zc - zm_)) if side == "out" else (ia_ + ib_ * (zc - zm_))
                pts_.append(bm.verts.new((c[0] + rr * math.cos(tt), c[1] + rr * math.sin(tt), zc)))
            return pts_
        EO, EI = ell("out"), ell("in")
        # outer face cell corners: A2 (tA, low), B2 (tB, low), B3 (tB, high), A3 (tA, high); ellipse e0 at +theta (B side)
        for cell, E, ftp in (((A[2], B[2], B[3], A[3]), EO, 2), ((A[7], B[7], B[6], A[6]), EI, 4)):
            cBL, cBR, cTR, cTL = cell
            for quad in ((cBR, cTR, E[1], E[0], E[7]), (cTR, cTL, E[3], E[2], E[1]), (cTL, cBL, E[5], E[4], E[3]), (cBL, cBR, E[7], E[6], E[5])):
                bm.faces.new(quad)[FT] = ftp
        for k8 in range(8):                                               # tunnel: twisted short tube, left to the unwrap
            j8 = (k8 + 1) % 8; bm.faces.new((EO[k8], EO[j8], EI[j8], EI[k8]))
        holes_geo.append((EO, EI))
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
def seam(bmx, a_, b_):
    e_ = bmx.edges.get((a_, b_))
    if e_ is not None: e_.seam = True
cut_idx = sorted({int(np.argmin([abs(np.angle(np.exp(1j * (t - math.radians(cd))))) for t in angles])) for cd in P["uv_cuts_deg"]})
for i in range(NS):
    A, B = ring[i], ring[(i + 1) % NS]
    for kk in (0, 1, 4, 5): seam(bm, A[kk], B[kk])                      # outer face | edges | inner face strips
    pass
for i in cut_idx:
    for kk in range(8): seam(bm, ring[i][kk], ring[i][(kk + 1) % 8])
for EO, EI in holes_geo:                                                  # each hole tunnel: own small island
    for k8 in range(8):
        seam(bm, EO[k8], EO[(k8 + 1) % 8]); seam(bm, EI[k8], EI[(k8 + 1) % 8])
    seam(bm, EO[6], EI[6])
# UV by construction: every band strip unrolled by arc length along the ring (outer, inner or mid radius) against the
# height (outer/inner faces) or the radius (top/bottom faces). The automatic unwrap folded a long thin strip with holes
# at a hole edge (aniso p90 8, flips) once the band got thinner; the unrolled (theta, z) map cannot fold.
th0 = angles[cut_idx[0]]; GT = np.linspace(0, 2 * np.pi, 7201)
SG = np.array([S(th0 + g) for g in GT])
def arc_len(rr_):
    xy = np.stack([rr_ * np.cos(th0 + GT), rr_ * np.sin(th0 + GT)], 1)
    return np.r_[0, np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))]
ARC = {1: arc_len(0.5 * (SG[:, 2] + SG[:, 4])), 2: arc_len(SG[:, 4]), 3: arc_len(0.5 * (SG[:, 2] + SG[:, 4])), 4: arc_len(SG[:, 2])}
wrap_pi = lambda a_: (a_ + math.pi) % (2 * math.pi) - math.pi
cuts_u = sorted((angles[i] - th0) % (2 * math.pi) for i in cut_idx)    # segments between the cuts become separate islands
for f_ in bm.faces:
    ft_ = f_[FT]
    if ft_ not in ARC: continue
    cc_ = f_.calc_center_median(); tc_ = math.atan2(cc_.y - c[1], cc_.x - c[0]); tcu = (tc_ - th0) % (2 * math.pi)
    seg_ = int(np.searchsorted(cuts_u, tcu)) * 0.5                       # offset each segment in v: no shared UV across a cut
    for l_ in f_.loops:
        v_ = l_.vert.co; tu = tcu + wrap_pi(math.atan2(v_.y - c[1], v_.x - c[0]) - tc_)
        l_[UVL].uv = (float(np.interp(tu, GT, ARC[ft_])), seg_ + (v_.z if ft_ in (2, 4) else math.hypot(v_.x - c[0], v_.y - c[1])))
for ft_ in (1, 2, 3, 4):                                                  # keep every strip type front-facing in UV
    fs_ = [f_ for f_ in bm.faces if f_[FT] == ft_]; sa_ = 0.0
    for f_ in fs_:
        q_ = [l_[UVL].uv.copy() for l_ in f_.loops]
        sa_ += sum(q_[k].x * q_[(k + 1) % len(q_)].y - q_[(k + 1) % len(q_)].x * q_[k].y for k in range(len(q_)))
    if sa_ < 0:
        for f_ in fs_:
            for l_ in f_.loops: l_[UVL].uv.x = -l_[UVL].uv.x
for f_ in bm.faces: f_.material_index = 0
bme = bpy.data.meshes.new("band"); bm.to_mesh(bme)
band = bpy.data.objects.new("band", bme); sc.collection.objects.link(band)
btree = BVHTree.FromBMesh(bm)
print("BAND", json.dumps({"sections": NS, "faces": len(bme.polygons), "hole_cells": len(hole_cells)}))

# 5b. overlapping strap end: strip over the band from inside the buckle to the V tip, outer face height measured
ST = P["strap"]
t0, t1, ttip = np.radians(ST["theta_start"]), np.radians(ST["theta_tip_base"]), np.radians(ST["theta_tip"])
ang_s = list(np.linspace(t0, t1, ST["sections"]))
no = []
for t in ang_s:
    near = np.abs(np.angle(np.exp(1j * (sth - t)))) < np.radians(0.8)
    m = near & (nr > 0.7) & (sn_off > ST["n_min"]) & (sn_off < ST["n_max"])
    no.append(np.percentile(sn_off[m], 90) if m.sum() > 10 else np.nan)
no = np.array(no)
# smooth outer height of the strap: polynomial over clean ranges (keeper/frame/prong would pull it outward)
fit_t, fit_n = [], []
for lo_, hi_ in ST["fit_ranges_deg"]:
    for t in np.radians(np.arange(lo_, hi_, 0.5)):
        near = np.abs(np.angle(np.exp(1j * (sth - t)))) < np.radians(0.4)
        m = near & (nr > 0.7) & (nS > ST["n_min"]) & (nS < ST["n_max"]) & (np.abs(sz - ST["prong_z"]) > 0.006)
        if m.sum() > 10: fit_t.append(t); fit_n.append(np.percentile(nS[m], 90))
fit_t, fit_n = np.array(fit_t), np.array(fit_n); o_ = np.argsort(fit_t); fit_t, fit_n = fit_t[o_], fit_n[o_]
fit_n = np.convolve(np.r_[fit_n[:1], fit_n, fit_n[-1:]], np.ones(3) / 3, mode="same")[1:-1]
nofn = lambda tt: np.interp(tt, fit_t, fit_n)                               # piecewise from the measurements (no extrapolation)
no = nofn(np.array(ang_s))
sb = bmesh.new(); srings = []
def rin_at(t, zz):
    zb, zt, ia, ib, oa, ob = S(t); return ia + ib * (zz - 0.5 * (zb + zt))
# strap edges measured per section from the high (top/bottom-facing samples of the strap layer), relative to the band
# edges; frame and keeper zones interpolated; never within 0.25 mm of a band edge (coplanar faces would z-fight). A fixed
# inset left a band strip that the high's strap covers: the bake cage started inside the strap and baked it black.
lay_s = (nS > tmed + 0.0012) & (nS < ST["n_max"])
skip_e = [tuple(np.radians(v)) for v in ST.get("edge_skip_deg", [[-108.0, -86.0], [-84.0, -74.0]])]
EZ = np.full((len(ang_s), 2), np.nan)
for i, t in enumerate(ang_s):
    if any(lo <= t <= hi for lo, hi in skip_e): continue
    near = np.abs(np.angle(np.exp(1j * (sth - t)))) < np.radians(0.4)
    dn_, up_ = near & lay_s & (nz < -0.5), near & lay_s & (nz > 0.5)
    if dn_.sum() > 15: EZ[i, 0] = np.percentile(sz[dn_], 5) - S(t)[0]
    if up_.sum() > 15: EZ[i, 1] = np.percentile(sz[up_], 95) - S(t)[1]
for j in range(2):
    okj = np.isfinite(EZ[:, j])
    EZ[:, j] = np.interp(np.array(ang_s), np.array(ang_s)[okj], EZ[okj, j]) if okj.any() else (ST["edge_inset_bottom"], -ST["edge_inset_top"])[j]
    EZ[:, j] = np.convolve(np.r_[EZ[:1, j], EZ[:, j], EZ[-1:, j]], np.ones(3) / 3, mode="same")[1:-1]
EZ = np.where(np.abs(EZ) < 0.00025, np.where(EZ < 0, -0.00025, 0.00025), EZ)
ezb = lambda tt: float(np.interp(tt, ang_s, EZ[:, 0])); ezt = lambda tt: float(np.interp(tt, ang_s, EZ[:, 1]))
def underside(t, half_deg=0.5):                                          # lifted strap: inward-facing samples above the band
    near = np.abs(np.angle(np.exp(1j * (sth - t)))) < np.radians(half_deg)
    m = near & (nr < -0.3) & (nS > tmed + 0.0004) & (nS < ST["n_max"])
    return float(np.percentile(nS[m], 5)) - 0.0001 if m.sum() > 10 else None
def strap_ring(t, zb, zt, nn, ni=None, inset=0.0):                        # inset: inner edge narrower (rounded nub)
    u = np.array([math.cos(t), math.sin(t)]); d_ = min(inset, 0.3 * (zt - zb))
    if ni is None: ni = min(nn - ST["thickness"], tmed - ST.get("rest_overlap", 0.0006))
    prof = [(rin_at(t, zb + d_) + ni, zb + d_), (rin_at(t, zb) + nn, zb), (rin_at(t, zt) + nn, zt), (rin_at(t, zt - d_) + ni, zt - d_)]
    return [sb.verts.new((c[0] + rr * u[0], c[1] + rr * u[1], zz)) for rr, zz in prof]
for t, nn in zip(ang_s, no):
    srings.append(strap_ring(t, S(t)[0] + ezb(t), S(t)[1] + ezt(t), nn))
# tip: outline of the high's strap layer (largest theta per height) -> sections with shrinking height to the point; a
# straight V sat up to 1.3 deg inside the high's convex tip and the band next to it baked black
mt = lay_s & (nr > 0.3) & (sth > t1 - np.radians(4)) & (sth < ttip + np.radians(3))
zb1, zt1 = S(t1)[0] + ezb(t1), S(t1)[1] + ezt(t1)
zbins = np.arange(zb1, zt1 + 1e-9, 0.0005); tmax = np.full(len(zbins), np.nan)
for k, zz in enumerate(zbins):
    mm_ = mt & (np.abs(sz - zz) < 0.0004)
    if mm_.sum() > 10: tmax[k] = np.percentile(sth[mm_], 99.5)
okt = np.isfinite(tmax); tmax = np.interp(zbins, zbins[okt], tmax[okt]); tmax = np.convolve(np.r_[tmax[:1], tmax, tmax[-1:]], np.ones(3) / 3, mode="same")[1:-1]
kp = int(np.argmax(tmax)); ttip = float(tmax[kp]); zmid = float(zbins[kp])
lo_t, lo_z = np.maximum.accumulate(tmax[:kp + 1]), zbins[:kp + 1]                 # lower edge: theta grows with z
hi_t, hi_z = np.maximum.accumulate(tmax[kp:][::-1]), zbins[kp:][::-1]             # upper edge: theta grows as z falls
NT = ST.get("tip_sections", 5)
def nub_z(t, half_deg=0.25):                     # top/bottom surfaces of the high's tip at this angle (the outer side ends
    near = np.abs(np.angle(np.exp(1j * (sth - t)))) < np.radians(half_deg)       # lower: the outline under-measured them)
    up_, dn_ = near & lay_s & (nz > 0.5), near & lay_s & (nz < -0.5)
    return (float(np.percentile(sz[dn_], 3)) if dn_.sum() > 15 else None, float(np.percentile(sz[up_], 97)) if up_.sum() > 15 else None)
for t in np.linspace(t1, ttip, NT + 2)[1:-1]:
    zl_, zh_ = nub_z(t)
    zl_ = max(zl_ if zl_ is not None else float(np.interp(t, lo_t, lo_z)), zb1 - 0.0005)
    zh_ = min(zh_ if zh_ is not None else float(np.interp(t, hi_t, hi_z)), zt1 + 0.0005)
    srings.append(strap_ring(t, zl_, zh_, float(nofn(t)), underside(t)))      # lifted nub, measured top and bottom
for i in range(len(srings) - 1):
    A, B = srings[i], srings[i + 1]
    for kk in range(4): sb.faces.new((A[kk], A[(kk + 1) % 4], B[(kk + 1) % 4], B[kk]))
sb.faces.new(srings[0][::-1])                                             # start cap (hidden inside the buckle)
u = np.array([math.cos(ttip), math.sin(ttip)])
ntip = float(ST["tip_n"]) if "tip_n" in ST else float(nofn(ttip))
tip_o = sb.verts.new((c[0] + (rin_at(ttip, zmid) + ntip) * u[0], c[1] + (rin_at(ttip, zmid) + ntip) * u[1], zmid))
ntip_i = underside(ttip, 1.0) or min(ntip - ST["thickness"], tmed - ST.get("rest_overlap", 0.0006))
tip_i = sb.verts.new((c[0] + (rin_at(ttip, zmid) + ntip_i) * u[0], c[1] + (rin_at(ttip, zmid) + ntip_i) * u[1], zmid))
L = srings[-1]                                                            # 0 inner bot, 1 outer bot, 2 outer top, 3 inner top
sb.faces.new((L[1], tip_o, L[2])); sb.faces.new((L[0], L[3], tip_i))
sb.faces.new((L[2], tip_o, tip_i, L[3])); sb.faces.new((L[0], tip_i, tip_o, L[1]))
bmesh.ops.recalc_face_normals(sb, faces=sb.faces)
for i in range(len(srings) - 1):
    for kk in range(4): seam(sb, srings[i][kk], srings[i + 1][kk])
for kk in range(4): seam(sb, srings[0][kk], srings[0][(kk + 1) % 4])
for a_, b_ in ((L[1], tip_o), (L[2], tip_o), (L[3], tip_i), (L[0], tip_i)): seam(sb, a_, b_)
for f_ in sb.faces: f_.material_index = 0
sme = bpy.data.meshes.new("strap"); sb.to_mesh(sme)
strap_obj = bpy.data.objects.new("strap", sme); sc.collection.objects.link(strap_obj)
stree = BVHTree.FromBMesh(sb)
print("STRAP", json.dumps({"sections": len(srings), "faces": len(sme.polygons), "n_outer_mm": [round(float(no.min()) * 1000, 2), round(float(no.max()) * 1000, 2)]}))

# 5c. keeper: rectangular loop with chamfered corners around band + strap, swept across its width
K_ = P["keeper"]
KPROF = np.array(measure_keeper(*K_["measure_theta"]), float)   # outer loop of the keeper in (n, z) measured from the high
print("KEEPER_PROFILE", json.dumps([[round(a_ * 1000, 2), round(b_, 4)] for a_, b_ in KPROF]))
def offset_poly(pts, d):                                     # inward offset of a closed CCW polygon
    out_ = []; m_ = len(pts)
    for i_ in range(m_):
        p0, p1, p2 = pts[i_ - 1], pts[i_], pts[(i_ + 1) % m_]
        e1 = p1 - p0; e2 = p2 - p1
        n1 = np.array([-e1[1], e1[0]]) / (np.linalg.norm(e1) + 1e-12); n2 = np.array([-e2[1], e2[0]]) / (np.linalg.norm(e2) + 1e-12)
        nn_ = n1 + n2; nn_ /= (np.linalg.norm(nn_) + 1e-12)
        out_.append(p1 + nn_ * d / max(0.5, float(np.dot(nn_, n1))))
    return np.array(out_)
area = 0.5 * np.sum(KPROF[:, 0] * np.roll(KPROF[:, 1], -1) - np.roll(KPROF[:, 0], -1) * KPROF[:, 1])
if area < 0: KPROF = KPROF[::-1]
KIN = offset_poly(KPROF, K_["thickness"])
def keeper_ring(t, inner):
    zb, zt, ia, ib, oa, ob = S(t); zm = 0.5 * (zb + zt); u = np.array([math.cos(t), math.sin(t)])
    prof = KIN if inner else KPROF
    return [(c[0] + (ia + ib * (zz - zm) + nn) * u[0], c[1] + (ia + ib * (zz - zm) + nn) * u[1], zz) for nn, zz in prof]
kb = bmesh.new(); ta, tb = np.radians(K_["theta"][0]), np.radians(K_["theta"][1])
Ao = [kb.verts.new(p_) for p_ in keeper_ring(ta, False)]; Bo = [kb.verts.new(p_) for p_ in keeper_ring(tb, False)]
Ai = [kb.verts.new(p_) for p_ in keeper_ring(ta, True)]; Bi = [kb.verts.new(p_) for p_ in keeper_ring(tb, True)]
NK = len(KPROF)
for k8 in range(NK):
    j8 = (k8 + 1) % NK
    kb.faces.new((Ao[k8], Ao[j8], Bo[j8], Bo[k8]))            # outside of the loop
    kb.faces.new((Ai[j8], Ai[k8], Bi[k8], Bi[j8]))            # inside of the loop
    kb.faces.new((Ao[j8], Ao[k8], Ai[k8], Ai[j8]))            # side annulus at theta a
    kb.faces.new((Bo[k8], Bo[j8], Bi[j8], Bi[k8]))            # side annulus at theta b
bmesh.ops.recalc_face_normals(kb, faces=kb.faces)
for ringv in (Ao, Bo, Ai, Bi):
    for k8 in range(NK): seam(kb, ringv[k8], ringv[(k8 + 1) % NK])
kc = int(np.argmin(KPROF[:, 0]))                                        # cut the loop at its back (against the body)
for a_, b_ in ((Ao[kc], Bo[kc]), (Ai[kc], Bi[kc]), (Ao[kc], Ai[kc]), (Bo[kc], Bi[kc])): seam(kb, a_, b_)
for f_ in kb.faces: f_.material_index = 0
kme = bpy.data.meshes.new("keeper"); kb.to_mesh(kme); kb.free()
keeper_obj = bpy.data.objects.new("keeper", kme); sc.collection.objects.link(keeper_obj)
print("KEEPER", len(kme.polygons), "faces")

# 5d. buckle frame (picture frame with chamfered outer corners, following the band) and prong (bar resting on the strap)
F_ = P["frame"]
# frame depth: planes n(theta, z) fitted to the front (p98) and back (p3) of the top and bottom bars, outside the band
# and strap heights. The Meshy frame is tilted (left bar proud, right bar tucked under the strap end); a uniform depth
# put the right bar in front of the strap.
tcen, zcen = 0.5 * sum(F_["outer_theta"]), 0.5 * sum(F_["outer_z"])
rows_f, rows_b = [], []
for zl_, zh_ in ((F_["outer_z"][1] - F_["bar_probe"], F_["outer_z"][1] + 0.001), (F_["outer_z"][0] - 0.001, F_["outer_z"][0] + F_["bar_probe"])):
    for tdeg in np.arange(F_["outer_theta"][0] + 0.75, F_["outer_theta"][1], 1.5):
        m = (np.abs(np.degrees(sth) - tdeg) < 0.75) & (sz > zl_) & (sz < zh_)
        if m.sum() < 40: continue
        rows_f.append((tdeg - tcen, 0.5 * (zl_ + zh_) - zcen, np.percentile(nS[m], 98))); rows_b.append((tdeg - tcen, 0.5 * (zl_ + zh_) - zcen, np.percentile(nS[m], 3)))
def plane_fit(rows):
    R_ = np.array(rows); keep_ = np.ones(len(R_), bool)
    for _ in range(3):                                                    # robust: drop bins polluted by the strap or band
        A_ = np.c_[np.ones(keep_.sum()), R_[keep_, 0], R_[keep_, 1]]; co_ = np.linalg.lstsq(A_, R_[keep_, 2], rcond=None)[0]
        res_ = np.abs(np.c_[np.ones(len(R_)), R_[:, 0], R_[:, 1]] @ co_ - R_[:, 2]); keep_ = res_ < max(0.0012, 2.5 * np.median(res_))
    return co_
PFf, PFb = plane_fit(rows_f), plane_fit(rows_b)
nfront = lambda t_, z_: float(PFf[0] + PFf[1] * (t_ - tcen) + PFf[2] * (z_ - zcen))
nback = lambda t_, z_: float(PFb[0] + PFb[1] * (t_ - tcen) + PFb[2] * (z_ - zcen))
F_["n_back"], F_["n_front"] = nback(tcen, zcen), nfront(tcen, zcen)
print("FRAME_PLANES_MM", json.dumps({"front_left_right": [round(nfront(F_["outer_theta"][0], zcen) * 1000, 2), round(nfront(F_["outer_theta"][1], zcen) * 1000, 2)],
      "back_left_right": [round(nback(F_["outer_theta"][0], zcen) * 1000, 2), round(nback(F_["outer_theta"][1], zcen) * 1000, 2)], "dz_front_mm_per_cm": round(PFf[2] * 10, 3)}))
PRm = (np.degrees(sth) > P["prong"]["theta"][0]) & (np.degrees(sth) < P["prong"]["theta"][1]) & (sz > P["prong"]["z"][0]) & (sz < P["prong"]["z"][1])
P["prong"]["n"] = [float(np.percentile(nS[PRm], 60)), float(np.percentile(nS[PRm], 99))]
print("FRAME_DEPTH_MM", round(F_["n_back"] * 1000, 2), round(F_["n_front"] * 1000, 2), "PRONG_N_MM", [round(v * 1000, 2) for v in P["prong"]["n"]])
def uw(tdeg, zz, nn):                       # unrolled (theta deg, z, offset from the band inner face) -> world
    t = math.radians(tdeg); zb, zt, ia, ib, oa, ob = S(t); rr = ia + ib * (zz - 0.5 * (zb + zt)) + nn
    return (c[0] + rr * math.cos(t), c[1] + rr * math.sin(t), zz)
fb = bmesh.new()
tl, tr, zb0, zt0 = F_["outer_theta"][0], F_["outer_theta"][1], F_["outer_z"][0], F_["outer_z"][1]
il, ir, ib0, it0 = F_["inner_theta"][0], F_["inner_theta"][1], F_["inner_z"][0], F_["inner_z"][1]
Rd, Rz, NA = F_["corner_deg"], F_["corner_z"], F_.get("corner_segments", 3)
bz = F_["bevel_z"]; bd = F_["bevel_deg"]
def outer_ring(inset_d, inset_z):
    x0, x1, z0_, z1_ = tl + inset_d, tr - inset_d, zb0 + inset_z, zt0 - inset_z
    rd, rz = max(Rd - inset_d, 0.3), max(Rz - inset_z, 0.0006)
    cs = [(x0 + rd, z0_ + rz, 180), (x1 - rd, z0_ + rz, 270), (x1 - rd, z1_ - rz, 0), (x0 + rd, z1_ - rz, 90)]
    return [[(cx + rd * math.cos(math.radians(a0_ + 90 * k / NA)), cz + rz * math.sin(math.radians(a0_ + 90 * k / NA))) for k in range(NA + 1)] for cx, cz, a0_ in cs]
def inner_ring(out_d, out_z):
    return [(il - out_d, ib0 - out_z), (ir + out_d, ib0 - out_z), (ir + out_d, it0 + out_z), (il - out_d, it0 + out_z)]
nmid = lambda t_, z_: 0.5 * (nfront(t_, z_) + nback(t_, z_))
layers = [(nback, bd, bz), (nmid, 0.0, 0.0), (nfront, bd, bz)]                       # back, middle, front
OR = [[[fb.verts.new(uw(t_, z_, nf_(t_, z_))) for t_, z_ in arc] for arc in outer_ring(dd, zz)] for nf_, dd, zz in layers]
IR = [[fb.verts.new(uw(t_, z_, nf_(t_, z_))) for t_, z_ in inner_ring(dd, zz)] for nf_, dd, zz in layers]
flat = lambda arcs: [v for arc in arcs for v in arc]
for li in range(2):                                                                     # outer and inner side walls
    A1, B1 = flat(OR[li]), flat(OR[li + 1])
    for k in range(len(A1)):
        j = (k + 1) % len(A1); fb.faces.new((A1[k], A1[j], B1[j], B1[k]))
    for k in range(4):
        j = (k + 1) % 4; fb.faces.new((IR[li][j], IR[li][k], IR[li + 1][k], IR[li + 1][j]))
for li, rev in ((0, True), (2, False)):                                                 # back and front faces
    AF, IF_ = OR[li], IR[li]
    for k in range(4):
        j = (k + 1) % 4
        f1 = AF[k] + [IF_[k]]; f2 = [AF[k][-1], AF[j][0], IF_[j], IF_[k]]
        fb.faces.new(f1[::-1] if rev else f1); fb.faces.new(f2[::-1] if rev else f2)
# prong: a box from the left bar over the strap
PR = P["prong"]
pts = [(PR["theta"][0], PR["z"][0]), (PR["theta"][1], PR["z"][0]), (PR["theta"][1], PR["z"][1]), (PR["theta"][0], PR["z"][1])]
pf = [fb.verts.new(uw(t_, z_, PR["n"][1])) for t_, z_ in pts]; pk = [fb.verts.new(uw(t_, z_, PR["n"][0])) for t_, z_ in pts]
fb.faces.new(pf); fb.faces.new(pk[::-1])
for k4 in range(4):
    j4 = (k4 + 1) % 4; fb.faces.new((pf[j4], pf[k4], pk[k4], pk[j4]))
bmesh.ops.recalc_face_normals(fb, faces=fb.faces)
for li in (0, 2):
    rv = flat(OR[li])
    for k in range(len(rv)): seam(fb, rv[k], rv[(k + 1) % len(rv)])
    for k in range(4): seam(fb, IR[li][k], IR[li][(k + 1) % 4])
for li in range(2):                                     # walls cut at every corner: bevelled loops would not flatten
    for k in range(4): seam(fb, OR[li][k][0], OR[li + 1][k][0]); seam(fb, IR[li][k], IR[li + 1][k])
for e_ in fb.edges:
    if any(v_ in pf or v_ in pk for v_ in e_.verts): e_.seam = True
for f_ in fb.faces: f_.material_index = 1
fme = bpy.data.meshes.new("buckle"); fb.to_mesh(fme); fb.free()
buckle_obj = bpy.data.objects.new("buckle", fme); sc.collection.objects.link(buckle_obj)
print("BUCKLE", len(fme.polygons), "faces")

parts = None
sb.free()
for o in bpy.context.view_layer.objects: o.select_set(o in (band, strap_obj, keeper_obj, buckle_obj))
mats = [bpy.data.materials.get(nm_) or bpy.data.materials.new(nm_) for nm_ in ("23-Cinto-Couro", "23-Cinto-Metal")]
for ob_ in (band, strap_obj, keeper_obj, buckle_obj):
    ob_.data.materials.clear(); ob_.data.materials.append(mats[0]); ob_.data.materials.append(mats[1])
for p_ in buckle_obj.data.polygons: p_.material_index = 1                  # after the slots exist (to_mesh clamps to 0)
bpy.context.view_layer.objects.active = band
bpy.ops.object.join()
band.name = band.data.name = P["low"]
bpy.context.tool_settings.mesh_select_mode = (False, False, True)
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='DESELECT')
eb_ = bmesh.from_edit_mesh(band.data); ftl_ = eb_.faces.layers.int.get("ftype")
for f_ in eb_.faces:
    if f_[ftl_] == 0: f_.select_set(True)                                # band keeps its constructed UV; parts unwrapped
bmesh.update_edit_mesh(band.data)
bpy.ops.uv.unwrap(method='MINIMUM_STRETCH', margin=0.002, fill_holes=True); bpy.ops.object.mode_set(mode='OBJECT')
band.data.attributes.remove(band.data.attributes["ftype"])
tri = band.modifiers.new("t", 'TRIANGULATE'); tri.quad_method = 'BEAUTY'; tri.ngon_method = 'BEAUTY'; bpy.ops.object.modifier_apply(modifier="t")
for p in band.data.polygons: p.use_smooth = True
band.data.set_sharp_from_angle(angle=math.radians(P.get('sharp_deg', 55)))
lb = bmesh.new(); lb.from_mesh(band.data); lt = BVHTree.FromBMesh(lb)
hb.verts.ensure_lookup_table(); idx = np.random.default_rng(0).choice(len(hb.verts), 30000, replace=False)
d_hl = np.array([lt.find_nearest(hb.verts[i].co)[3] for i in idx]); d_lh = np.array([tree.find_nearest(v.co)[3] for v in lb.verts])
print("BELT_LOW", json.dumps({"tris": len(band.data.polygons), "holes": len(holes),
      "hl_mm": np.percentile(d_hl * 1000, [50, 95, 99, 100]).round(2).tolist(), "lh_mm": np.percentile(d_lh * 1000, [50, 95, 99, 100]).round(2).tolist()}))
bpy.ops.wm.save_as_mainfile(filepath=out, copy=True)
