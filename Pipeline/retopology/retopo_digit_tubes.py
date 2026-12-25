"""Rebuild the low's fingers/toes as ring tubes that follow the high (Blender background).

  blender -b WORK.blend --python Pipeline/retopology/retopo_digit_tubes.py -- CONFIG.json
CONFIG: {"high": OBJ, "low": OBJ, "hv": "high_positions.npy" | null, "lv": "low_positions.npy" | null,
         "material_index": 2, "output": "OUT.blend", "report": "OUT.json",
         "digits": [{"name": "MaoD-0", "tip": [x, y, z], "ring": 8, "max_len": 0.12, "min_len": 0.10,
                     "max_gap": 0.0085, "min_gap": 0.0035, "smooth_k": 4, "inflections": true, "cut_ahead": 0.004,
                     "seam_dir": [1, 0, 0], "uv_segment": 0.032, "centreline": "traces.json" (optional)}, ...]}
Why (00-Corpo v6, 08/10/2026): the voxel/collapse low (retopo_voxel_low.py, 22k tris for the whole skeleton) left
3-4 vertices around each finger/toe: blade-like sections, chisel tips and no joint rhythm, which no normal map can
restore in the outline. Per digit:
- centre line: a slice tracker walks in from the tip (24 rays on the high per slice, re-centred each step; stops at
  the web/palm when the longest ray exceeds stop_ratio x the median, or on the old low with low_stop_ratio, never
  before min_len), or a given "centreline" (e.g. traced before a radial profile edit of the high);
- rings at the radius extrema (joint heads, shaft waists) and, with "inflections", at the shoulders between them,
  gaps filled to <= max_gap; every ring vertex lies ON the high (ray from the smoothed centre line);
- tip dome from rays at 55/25 degrees plus the apex ray (no chisel/pointed tips);
- the old low digit is bisected `cut_ahead` behind the tube base (near-plane vertices snapped, ngons triangulated with
  BEAUTY), the old digit faces distal of the cut are deleted, the cut loop is put radially on the high and zipped to
  the base ring; old faces just behind the cut are blended onto the high (no step). Everything else is untouched.
- UV seams are marked (one longitudinal line toward seam_dir, apex/zipper spokes, the cut loop and a ring every
  uv_segment) for Pipeline/uv/uv_pack_new_islands.py; new faces get the FACE INT attribute "digit".
Report: per digit trace length and stop reason, rings, tube triangles, removed old faces, cut loops; global
non-manifold edges and winding consistency. Cost on the body v6: an 8-vertex ring is ~16 triangles.
"""
import json, math, sys, time
import bmesh, bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def perp_frame(d, ref=None):
    d = d.normalized()
    a = ref if ref is not None else (Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((1, 0, 0)))
    u = (a - d * a.dot(d))
    if u.length < 1e-6:
        a = Vector((1, 0, 0)); u = a - d * a.dot(d)
    u.normalize(); v = d.cross(u)
    return u, v


def cast_in(bvh, o, dirn, maxd):
    loc, nor, idx, dist = bvh.ray_cast(o, dirn, maxd)
    if loc is None:
        return None
    return loc, nor, dist


def section(bvh, c, d, u, n=24, maxd=0.03):
    pts, ds, ok = [], [], True
    for k in range(n):
        th = 2 * math.pi * k / n
        r = u * math.cos(th) + d.cross(u) * math.sin(th)
        h = cast_in(bvh, c, r, maxd)
        if h is None or h[1].dot(r) <= 0:     # miss, or hit a front face: centre outside the digit
            ok = False; pts.append(None); ds.append(maxd); continue
        pts.append(h[0]); ds.append(h[2])
    return pts, np.array(ds), ok


def trace(bvh, tip, cfg, lbvh=None):
    step = cfg.get('step', 0.0005); maxl = cfg.get('max_len', 0.12)
    loc, nor, idx, dist = bvh.find_nearest(Vector(tip))
    d = -nor.normalized()                                       # into the digit
    c = loc + d * 0.0015
    samples = []
    u, _ = perp_frame(d)
    s = 0.0
    skipped = 0
    while s < maxl:
        pts, ds, ok = section(bvh, c, d, u)
        tries = 0
        while not ok and tries < 3:
            # nudge toward the centroid of the valid hits
            good = [p for p in pts if p is not None]
            if len(good) < 12: break
            c = sum(good, Vector()) / len(good); tries += 1
            pts, ds, ok = section(bvh, c, d, u)
        if not ok:
            if samples and s < cfg.get('min_len', 0.0) and skipped < 8:
                skipped += 1; c = samples[-1]['c'] + d * (step * (skipped + 1)); s += step; continue
            good = [p for p in pts if p is not None]
            cfg['_stop'] = f'centre outside / misses {24 - len(good)}/24 at s={s:.4f}'; break
        skipped = 0
        med = float(np.median(ds))
        if samples and s > max(0.006, cfg.get('min_len', 0.0)) and ds.max() > cfg.get('stop_ratio', 1.9) * max(med, 1e-4) and ds.max() > 0.0035:
            cfg['_stop'] = f'high section ratio {ds.max() / med:.2f} at s={s:.4f}'; break
        if lbvh is not None and s > max(0.006, cfg.get('min_len', 0.0)):
            lp, lds, lok = section(lbvh, c, d, u, maxd=0.05)
            lmed = float(np.median(lds))
            if not lok or lds.max() > cfg.get('low_stop_ratio', 2.2) * max(lmed, 1e-4):
                cfg['_stop'] = f'low section ({"outside" if not lok else "ratio"}) at s={s:.4f}'; break
        cen = sum(pts, Vector()) / len(pts)
        samples.append({'s': s, 'c': cen.copy(), 'd': d.copy(), 'r': ds.copy()})
        if len(samples) >= 3:
            nd = (samples[-1]['c'] - samples[-3]['c'])
            if nd.length > 1e-6:
                d = (d * 0.6 + nd.normalized() * 0.4).normalized()
        u = (u - d * u.dot(d)).normalized()
        c = cen + d * step
        s += step
    return samples, loc, nor


def smooth_centres(samples, w=7):
    C = np.array([list(x['c']) for x in samples])
    out = C.copy()
    for i in range(len(C)):
        a, b = max(0, i - w), min(len(C), i + w + 1)
        out[i] = C[a:b].mean(0)
    out[0] = C[0]
    return out


def main():
    cfg = json.loads(open(sys.argv[sys.argv.index('--') + 1]).read())
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.file_preview_type = 'NONE'
    t0 = time.time()
    high, low = bpy.data.objects[cfg['high']], bpy.data.objects[cfg['low']]
    if cfg.get('hv'):
        co = np.load(cfg['hv']).astype(np.float32); high.data.vertices.foreach_set('co', co.ravel()); high.data.update()
    if cfg.get('lv'):
        co = np.load(cfg['lv']).astype(np.float32); low.data.vertices.foreach_set('co', co.ravel()); low.data.update()
    hb = bmesh.new(); hb.from_mesh(high.data); hb.transform(high.matrix_world)
    bvh = BVHTree.FromBMesh(hb)
    bm = bmesh.new(); bm.from_mesh(low.data)
    lbm = bm.copy(); lbvh = BVHTree.FromBMesh(lbm)
    orig = [v.co.copy() for v in bm.verts]
    rep = {'digits': []}
    dg = bm.faces.layers.int.get('digit') or bm.faces.layers.int.new('digit')
    for f in bm.faces: f[dg] = 0
    for di, D in enumerate(cfg['digits']):
        M = D.get('ring', 8)
        if D.get('centreline'):
            # fixed centre line (traced on the previous high; the profile edit is radial about it)
            T_ = json.load(open(D['centreline']))[D['name']]
            Cg = np.array(T_['c']); Sg = np.array(T_['s'])
            Tg_ = np.gradient(Cg, axis=0); Tg_ /= np.linalg.norm(Tg_, axis=1, keepdims=True)
            samples = []; u_ = None; rprev = None
            for k_ in range(len(Sg)):
                c_ = Vector(Cg[k_]); d_ = Vector(Tg_[k_])
                u_ = perp_frame(d_)[0] if u_ is None else (u_ - d_ * u_.dot(d_)).normalized()
                pts_, ds_, ok_ = section(bvh, c_, d_, u_)
                if ok_: rprev = ds_
                elif rprev is None: continue
                samples.append({'s': float(Sg[k_]), 'c': c_, 'd': d_, 'r': ds_ if ok_ else rprev})
            loc_, nor_, _, _ = bvh.find_nearest(Vector(D['tip'])); apex, apex_n = loc_, nor_
        else:
            samples, apex, apex_n = trace(bvh, D['tip'], D, lbvh)
        info = {'name': D['name'], 'samples': len(samples), 'stop': D.pop('_stop', 'max_len')}
        if len(samples) < 20:
            info['error'] = 'trace too short'; rep['digits'].append(info); continue
        C = smooth_centres(samples)
        S = np.array([x['s'] for x in samples])
        # tangents (toward the base)
        Cs = smooth_centres([{'c': Vector(x)} for x in C], w=12)
        Tg = np.gradient(Cs, axis=0); Tg /= np.linalg.norm(Tg, axis=1, keepdims=True)
        nb = Cs[-1] - Cs[max(0, len(Cs) - 24)]; nb = Vector(nb / np.linalg.norm(nb))   # stable base axis (last ~12 mm)
        rmean = np.array([float(np.mean(x['r'])) for x in samples])
        L = S[-1]
        base_s = L - D.get('base_back', 0.003)
        cut_s = base_s + D.get('cut_ahead', 0.0025)
        # ring positions: extrema of the smoothed mean radius, spacing limits
        k = D.get('smooth_k', 8); rs = np.convolve(np.pad(rmean, k, mode='edge'), np.ones(2 * k + 1) / (2 * k + 1), mode='valid')
        cap_s = max(0.8 * rs[min(len(rs) - 1, int(0.004 / (S[1] - S[0])))], 0.0018)
        ext = [cap_s]
        for i in range(1, len(rs) - 1):
            if S[i] <= cap_s + 0.002 or S[i] >= base_s - 0.002:
                continue
            if (rs[i] >= rs[i - 1] and rs[i] > rs[i + 1]) or (rs[i] <= rs[i - 1] and rs[i] < rs[i + 1]):
                ext.append(S[i])
        if D.get('inflections', False):                         # shoulders between joint ends and shafts
            d2 = np.gradient(np.gradient(rs))
            for i in range(1, len(rs) - 1):
                if S[i] <= cap_s + 0.002 or S[i] >= base_s - 0.002: continue
                if d2[i - 1] * d2[i] < 0: ext.append(S[i])
        ext.append(base_s)
        ext = sorted(ext)
        sel = [ext[0]]
        for s_ in ext[1:]:
            if s_ - sel[-1] >= D.get('min_gap', 0.0022):
                sel.append(s_)
        if base_s - sel[-1] < D.get('min_gap', 0.0022) * 0.6:
            sel[-1] = base_s
        elif sel[-1] != base_s:
            sel.append(base_s)
        filled = [sel[0]]
        for s_ in sel[1:]:
            start = filled[-1]; gap = s_ - start; n_ = int(math.ceil(gap / D.get('max_gap', 0.005)))
            for j in range(1, n_):
                filled.append(start + gap * j / n_)
            filled.append(s_)
        ring_s = filled
        info['ring_s_mm'] = [round(x * 1000, 1) for x in ring_s]

        def at(sv):
            i = int(np.clip(np.searchsorted(S, sv), 1, len(S) - 1))
            t = (sv - S[i - 1]) / max(S[i] - S[i - 1], 1e-9)
            c = Vector(C[i - 1] * (1 - t) + C[i] * t); d = Vector(Tg[i - 1] * (1 - t) + Tg[i] * t).normalized()
            return c, d
        # transported frame
        c0, d0 = at(ring_s[0])
        u0, _ = perp_frame(d0)
        if D.get('seam_dir'):
            sd = Vector(D['seam_dir']); sd = sd - d0 * sd.dot(d0)
            if sd.length > 1e-3: u0 = sd.normalized()
        rings = []; frames = []
        u = u0
        for sv in ring_s:
            c, d = at(sv)
            if sv >= base_s - 0.004:
                d = nb
            u = (u - d * u.dot(d)).normalized()
            vs = []
            for j in range(M):
                th = 2 * math.pi * j / M
                r = u * math.cos(th) + d.cross(u) * math.sin(th)
                h = cast_in(bvh, c, r, 0.03)
                vs.append(h[0] if h is not None else c + r * float(rs[min(len(rs) - 1, int(sv / (S[1] - S[0])))]))
            rings.append(vs); frames.append((c, d, u))
        # dome: rays from the first ring centre tilted toward the tip
        c, d, u = frames[0]
        tipdir = -d
        dome = []
        for phi in D.get('dome_deg', [55, 25]):
            ph = math.radians(phi); vs = []
            for j in range(M):
                th = 2 * math.pi * j / M + (math.pi / M if len(dome) % 2 == 0 else 0)
                th = 2 * math.pi * j / M
                r = (tipdir * math.cos(ph) + (u * math.cos(th) + d.cross(u) * math.sin(th)) * math.sin(ph)).normalized()
                h = cast_in(bvh, c, r, 0.03)
                vs.append(h[0] if h is not None else c + r * 0.002)
            dome.append(vs)
        h = cast_in(bvh, c, tipdir, 0.03)
        apex_p = h[0] if h is not None else apex
        dr = [(v - c).length for ring in dome for v in ring]
        info['apex_mm'] = round((apex_p - c).length * 1000, 2); info['dome_mm'] = round(float(np.mean(dr)) * 1000, 2)
        if (apex_p - c).length > 1.5 * float(np.mean(dr)) or (apex_p - c).length < 0.5 * float(np.mean(dr)):
            apex_p = c + tipdir * float(np.mean(dr)); info['apex_fallback'] = True
        # --- cut the old low digit ---
        cc, cd = at(cut_s); cd = nb
        pn = -cd                                   # plane normal pointing toward the tip
        rmax = float(rs.max())
        rbase = float(rs[min(len(rs) - 1, int(cut_s / (S[1] - S[0])))])
        near = [f for f in bm.faces if (f.calc_center_median() - cc).length < D.get('cut_r', 1.8) * rbase + 0.003]
        geom = list({e for f in near for e in f.edges} | set(near) | {v for f in near for v in f.verts})
        res = bmesh.ops.bisect_plane(bm, geom=geom, dist=D.get('bisect_snap', 3e-4), plane_co=cc, plane_no=pn, clear_inner=False, clear_outer=False)
        cutv = {g for g in res['geom_cut'] if isinstance(g, bmesh.types.BMVert)}
        # seed: old face nearest to the apex, flood fill on the tip side without crossing the plane
        def side(p): return (p - cc).dot(pn)
        seed = min(bm.faces, key=lambda f: (f.calc_center_median() - Vector(apex_p)).length)
        from mathutils.kdtree import KDTree
        kdax = KDTree(len(C))
        for i_, q in enumerate(C): kdax.insert(Vector(q), i_)
        kdax.balance()
        def near_digit(f):
            p = f.calc_center_median()
            _, i_, dd_ = kdax.find(p)
            return dd_ < D.get('del_r', 1.7) * float(rs[min(i_, len(rs) - 1)]) + 0.002
        todo = [seed]; dist_f = set([seed])
        while todo:
            f = todo.pop()
            for e in f.edges:
                for g in e.link_faces:
                    if g in dist_f: continue
                    if side(g.calc_center_median()) > 0 and near_digit(g):
                        dist_f.add(g); todo.append(g)
        info['old_faces_removed'] = len(dist_f)
        info['old_faces_left_in_digit'] = sum(1 for f in bm.faces if f not in dist_f and side(f.calc_center_median()) > 0.0005
                                              and kdax.find(f.calc_center_median())[2] < 1.5 * rmax)
        bmesh.ops.delete(bm, geom=list(dist_f), context='FACES')
        # open loop left by the deletion near the cut plane: walk boundary edges lying on the plane
        bu, bv = perp_frame(cd, frames[-1][2])
        def ang(p): q = p - cc; return math.atan2(q.dot(bv), q.dot(bu))
        onp = lambda v: abs(side(v.co)) < D.get('bisect_snap', 3e-4) + 1e-5 and (v.co - cc).length < D.get('cut_r', 1.8) * rbase + 0.003
        bed = [e for e in bm.edges if e.is_boundary and onp(e.verts[0]) and onp(e.verts[1])]
        adj = {}
        for e in bed:
            a_, b_ = e.verts
            adj.setdefault(a_, []).append(b_); adj.setdefault(b_, []).append(a_)
        loops, seen = [], set()
        for v0 in adj:
            if v0 in seen: continue
            lp = [v0]; seen.add(v0); prev = None; cur = v0
            while True:
                nxt = [w for w in adj[cur] if w is not prev and w not in seen]
                if not nxt: break
                prev, cur = cur, nxt[0]; lp.append(cur); seen.add(cur)
            loops.append(lp)
        loops.sort(key=len, reverse=True)
        A = loops[0] if loops else []
        info['cut_loops'] = [len(l) for l in loops]
        if A:
            # orientation: angle must increase along the loop
            tot = sum(math.remainder(ang(A[(i + 1) % len(A)].co) - ang(A[i].co), 2 * math.pi) for i in range(len(A)))
            if tot < 0: A = A[::-1]
            # put A on the high radially inside the cut plane (no axial sliding)
            for v in A:
                r_ = v.co - cc; r_ = (r_ - pn * r_.dot(pn))
                if r_.length < 1e-6: continue
                h = cast_in(bvh, cc, r_.normalized(), 0.03)
                if h is not None and h[1].dot(r_) > 0: v.co = h[0]
        info['cut_loop_verts'] = len(A)
        # --- build the tube ---
        new_rings = [[bm.verts.new(p) for p in ring] for ring in rings]
        new_dome = [[bm.verts.new(p) for p in ring] for ring in dome]
        apex_v = bm.verts.new(apex_p)
        faces = []
        chain = list(reversed(new_dome)) + new_rings      # from tip to base, all with M verts
        for ra, rb in zip(chain[:-1], chain[1:]):
            for j in range(M):
                a1, a2, b1, b2 = ra[j], ra[(j + 1) % M], rb[j], rb[(j + 1) % M]
                faces.append(bm.faces.new((a1, b1, b2))); faces.append(bm.faces.new((a1, b2, a2)))
        for j in range(M):
            faces.append(bm.faces.new((apex_v, chain[0][j], chain[0][(j + 1) % M])))
        # zipper: base ring (M) to the cut loop (len(A)), both ordered by angle about the same frame
        B = sorted(new_rings[-1], key=lambda v: ang(v.co))
        if len(A) >= 3:
            ia = ib = 0; na, nb = len(A), len(B)
            # rotate A so that A[0] is the closest in angle to B[0]
            a0 = min(range(na), key=lambda i: abs(math.remainder(ang(A[i].co) - ang(B[0].co), 2 * math.pi)))
            A = A[a0:] + A[:a0]
            def unwrap(lst):
                base = ang(lst[0].co); out = []
                for v in lst:
                    x = math.remainder(ang(v.co) - base, 2 * math.pi)
                    out.append(x if not out or x >= out[-1] - 1e-9 else x + 2 * math.pi)
                return out
            ta, tb = unwrap(A) + [2 * math.pi], unwrap(B) + [2 * math.pi]
            while ia < na or ib < nb:
                if ib >= nb or (ia < na and ta[ia + 1] <= tb[ib + 1]):
                    faces.append(bm.faces.new((A[ia % na], A[(ia + 1) % na], B[ib % nb]))); ia += 1
                else:
                    faces.append(bm.faces.new((A[ia % na], B[(ib + 1) % nb], B[ib % nb]))); ib += 1
        else:
            info['error'] = 'no cut loop'
        for f in faces:
            f[dg] = di + 1; f.material_index = cfg.get('material_index', 2)
        # UV seams: one longitudinal line (j = 0, on the seam_dir side), the apex spoke, the zipper spoke and the cut loop
        sv_ = [r_[0] for r_ in chain] + [apex_v]
        for a_, b_ in zip(sv_[:-1], sv_[1:]):
            e_ = bm.edges.get((a_, b_))
            if e_: e_.seam = True
        e_ = bm.edges.get((apex_v, chain[0][0]))
        if e_: e_.seam = True
        seg = D.get('uv_segment', 0.0)
        if seg > 0:
            last = ring_s[0]
            for k_, sv in enumerate(ring_s[1:-1], start=1):
                if sv - last >= seg and ring_s[-1] - sv >= 0.6 * seg:
                    rk = new_rings[k_]
                    for j in range(M):
                        e_ = bm.edges.get((rk[j], rk[(j + 1) % M]))
                        if e_: e_.seam = True
                    last = sv
        Aset = set(A)
        z_ = [e for e in new_rings[-1][0].link_edges if e.other_vert(new_rings[-1][0]) in Aset]
        if z_: z_[0].seam = True
        for i_ in range(len(A)):
            e_ = bm.edges.get((A[i_], A[(i_ + 1) % len(A)]))
            if e_: e_.seam = True
        # blend the old low next to the cut onto the high so the joint has no step
        band = D.get('blend_band', 0.008); moved = 0
        newset = set(v for r_ in new_rings for v in r_)
        for v in bm.verts:
            if v in newset: continue
            q = v.co - cc; h_ = q.dot(pn)
            if h_ > -1e-4 or h_ < -band: continue
            if (q - pn * h_).length > 1.6 * rbase + 0.002: continue
            hit = bvh.find_nearest(v.co)
            if hit[0] is None: continue
            w = 1.0 - (-h_) / band
            v.co = v.co.lerp(hit[0], w); moved += 1
        info['old_verts_blended'] = moved
        info.update(rings=len(rings), dome=len(dome), tube_faces=len(faces), length_mm=round(L * 1000, 1),
                    r_mean_mm=[round(float(x) * 1000, 2) for x in rs[::8]])
        rep['digits'].append(info)
    bnd = [e for e in bm.edges if e.is_boundary]
    rep['boundary_edges_before_fill'] = len(bnd)
    if bnd:
        r_ = bmesh.ops.holes_fill(bm, edges=bnd, sides=16)
        rep['holes_filled_faces'] = len(r_['faces'])
        tri = bmesh.ops.triangulate(bm, faces=r_['faces'])
        for f in tri['faces']:
            f[dg] = 99; f.material_index = cfg.get('material_index', 2)
    ngons = [f for f in bm.faces if len(f.verts) > 3]
    rep['bisect_ngons_triangulated'] = len(ngons)
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons, quad_method='BEAUTY', ngon_method='BEAUTY')
    newfaces = [f for f in bm.faces if f[dg] > 0]
    bmesh.ops.recalc_face_normals(bm, faces=newfaces)
    # winding consistency across every edge (two faces must traverse a shared edge in opposite directions)
    bad_w = 0
    for e in bm.edges:
        if len(e.link_loops) == 2:
            l1, l2 = e.link_loops
            if l1.vert is l2.vert: bad_w += 1
    rep['inconsistent_winding_edges'] = bad_w
    nonman = sum(1 for e in bm.edges if not e.is_manifold)
    bm.to_mesh(low.data); bm.free(); low.data.update()
    for p in low.data.polygons: p.use_smooth = True
    rep.update(faces_total=len(low.data.polygons), non_manifold_edges=nonman, seconds=round(time.time() - t0, 1))
    print('RESULT digit_tubes', json.dumps(rep))
    json.dump(rep, open(cfg['report'], 'w'), indent=1)
    bpy.ops.wm.save_as_mainfile(filepath=cfg['output'], compress=False)


if __name__ == '__main__':
    main()
