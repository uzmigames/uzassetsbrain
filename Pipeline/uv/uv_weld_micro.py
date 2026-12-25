"""Weld micro UV islands into a neighbour island when the merged island unwraps without folds. Blender background.

  blender -b IN.blend --python uv_weld_micro.py -- --object LOW --output OUT.blend [--max-tris 3] [--max-p90 1.35]
      [--slim-iterations 100] [--report weld.json]

Fold repair and Smart UV fallbacks leave islands of 1-3 triangles: each is a seam loop in the bake and a fragment in
painting (skill professional-uv, micro-island criterion). For every micro island (by UV connectivity), the
neighbour islands are tried in order of shared mesh-edge length: seams between the two are cleared, the selection
is unwrapped ANGLE_BASED + SLIM (no flips), and the merge is kept only if the new island has no flipped triangle,
no self-overlap (exact triangle clipping inside the island, shared edges excluded) and an area-weighted anisotropy
p90 <= --max-p90 (or not worse than the neighbour before). Otherwise UVs and seams are restored. Normalization,
packing and validation follow as usual. Geometry is never edited.
"""
import argparse, json, sys
import bmesh, bpy
import numpy as np


def args_():
    p = argparse.ArgumentParser(); p.add_argument('--object', required=True); p.add_argument('--output', required=True)
    p.add_argument('--max-tris', type=int, default=3); p.add_argument('--max-p90', type=float, default=1.35)
    p.add_argument('--slim-iterations', type=int, default=100); p.add_argument('--report')
    return p.parse_args(sys.argv[sys.argv.index('--') + 1:])


def islands(bm, uvl):
    """Face islands: faces joined through an edge whose two loops have the same UVs on both faces."""
    parent = list(range(len(bm.faces)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]; i = parent[i]
        return i
    for e in bm.edges:
        lf = e.link_faces
        if len(lf) != 2 or e.seam:
            continue
        f0, f1 = lf
        ok = True
        for v in e.verts:
            u0 = next(l[uvl].uv for l in f0.loops if l.vert == v); u1 = next(l[uvl].uv for l in f1.loops if l.vert == v)
            if (u0 - u1).length > 1e-6:
                ok = False
        if ok:
            parent[root(f0.index)] = root(f1.index)
    lab = np.array([root(i) for i in range(len(bm.faces))])
    _, lab = np.unique(lab, return_inverse=True)
    return lab


def tri_metrics(bm, uvl, faces):
    """area-weighted p90 anisotropy, flipped count, self-overlap pair count (non-adjacent clipping) for these faces."""
    tris = []; an = []; ar = []; flips = 0
    for f in faces:
        ls = f.loops
        for k in range(1, len(ls) - 1):
            L = [ls[0], ls[k], ls[k + 1]]
            x = np.array([l.vert.co[:] for l in L]); u = np.array([l[uvl].uv[:] for l in L])
            e1, e2 = x[1] - x[0], x[2] - x[0]; Ln = np.linalg.norm(e1)
            cx = e1 @ e2 / max(Ln, 1e-15); cy = np.sqrt(max(e2 @ e2 - cx * cx, 0))
            a2 = 0.5 * ((u[1, 0] - u[0, 0]) * (u[2, 1] - u[0, 1]) - (u[1, 1] - u[0, 1]) * (u[2, 0] - u[0, 0]))
            a3 = 0.5 * Ln * cy
            if a2 <= 0:
                flips += 1
            if a3 > 1e-14 and abs(a2) > 1e-16:
                B = np.array([[Ln, cx], [0, cy]]); D = np.stack([u[1] - u[0], u[2] - u[0]], 1)
                s = np.linalg.svd(D @ np.linalg.inv(B), compute_uv=False); an.append(s[0] / s[1]); ar.append(a3)
            tris.append((u, {l.vert.index for l in L}))
    an = np.array(an); ar = np.array(ar)
    p90 = float(np.interp(0.9 * ar.sum(), np.cumsum(ar[np.argsort(an)]), np.sort(an))) if len(an) else 0.0
    over = 0
    n = len(tris)
    if n > 1:
        # the same all-pairs candidate set with the identical rejections, the bbox tests vectorized in chunks:
        # separated[i, j] is True exactly when the pair fails (ti.max(0) <= tj.min(0)).any() or
        # (tj.max(0) <= ti.min(0)).any(); only the surviving pairs reach the vertex and clip_area checks, as before
        lo = np.array([t.min(0) for t, _ in tris])
        hi = np.array([t.max(0) for t, _ in tris])
        for start in range(0, n - 1, 1024):
            stop = min(start + 1024, n - 1)
            separated = ((hi[start:stop, None, :] <= lo[None, :, :]).any(-1)
                         | (hi[None, :, :] <= lo[start:stop, None, :]).any(-1))
            rows, cols = np.nonzero(~separated)
            for i, j in zip(rows + start, cols):
                if j <= i:
                    continue
                (ti, vi), (tj, vj) = tris[i], tris[j]
                if len(vi & vj) >= 2:      # edge neighbours cannot overlap without a flip (flips are counted apart)
                    continue
                if clip_area(ti, tj) > 1e-12:
                    over += 1
    return p90, flips, over


def clip_area(a, b):
    def ccw(t):
        return t if (t[1][0] - t[0][0]) * (t[2][1] - t[0][1]) - (t[1][1] - t[0][1]) * (t[2][0] - t[0][0]) > 0 else t[[0, 2, 1]]
    poly = [tuple(p) for p in ccw(a)]; cl = [tuple(p) for p in ccw(b)]
    for i in range(3):
        A, B = cl[i], cl[(i + 1) % 3]; out = []
        def inside(p):
            return (B[0] - A[0]) * (p[1] - A[1]) - (B[1] - A[1]) * (p[0] - A[0]) > 0
        for k in range(len(poly)):
            P, Q = poly[k], poly[(k + 1) % len(poly)]
            if inside(Q):
                if not inside(P):
                    out.append(inter(P, Q, A, B))
                out.append(Q)
            elif inside(P):
                out.append(inter(P, Q, A, B))
        poly = out
        if not poly:
            return 0.0
    return 0.5 * abs(sum(poly[k][0] * poly[(k + 1) % len(poly)][1] - poly[(k + 1) % len(poly)][0] * poly[k][1] for k in range(len(poly))))


def inter(P, Q, A, B):
    d1 = (Q[0] - P[0], Q[1] - P[1]); d2 = (B[0] - A[0], B[1] - A[1])
    den = d1[0] * d2[1] - d1[1] * d2[0]
    if abs(den) < 1e-18:
        return Q
    t = ((A[0] - P[0]) * d2[1] - (A[1] - P[1]) * d2[0]) / den
    return (P[0] + t * d1[0], P[1] + t * d1[1])


def main():
    a = args_()
    bpy.context.preferences.filepaths.save_version = 0; bpy.context.preferences.filepaths.file_preview_type = 'NONE'
    obj = bpy.data.objects[a.object]
    vl = bpy.context.view_layer
    for o in vl.objects:
        o.select_set(False)
    vl.objects.active = obj; obj.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bm = bmesh.from_edit_mesh(obj.data); bm.faces.ensure_lookup_table(); bm.edges.ensure_lookup_table()
    uvl = bm.loops.layers.uv.active
    lab = islands(bm, uvl)
    sizes = np.bincount(lab)
    micro = [int(i) for i in np.flatnonzero(sizes <= a.max_tris)]
    merged = 0; tried_fail = set()
    p90_cache = {}                         # neighbour faces -> their p90: tri_metrics is deterministic on the same
                                           # faces and UVs (failed attempts restore both exactly), so reuse it
    # simpler, robust pass: iterate until no merge happens
    changed = True; rounds = 0
    while changed and rounds < 2000:
        changed = False; rounds += 1
        lab = islands(bm, uvl); sizes = np.bincount(lab)
        for isl in np.flatnonzero(sizes <= a.max_tris):
            faces = [f for f in bm.faces if lab[f.index] == isl]
            key = tuple(sorted(f.index for f in faces))
            if not faces or len(faces) > a.max_tris or key in tried_fail:
                continue
            shared = {}
            for f in faces:
                for e in f.edges:
                    for g in e.link_faces:
                        if lab[g.index] != isl:
                            shared.setdefault(int(lab[g.index]), []).append(e)
            for nb in sorted(shared, key=lambda k: -sum(e.calc_length() for e in shared[k])):
                nf = [f for f in bm.faces if lab[f.index] == nb]
                sel = faces + nf
                old_uv = {l.index: l[uvl].uv.copy() for f in sel for l in f.loops}
                old_seam = {e.index: e.seam for e in shared[nb]}
                nf_key = tuple(sorted(f.index for f in nf))
                if nf_key not in p90_cache:
                    p90_cache[nf_key] = tri_metrics(bm, uvl, nf)[0]
                p90_before = p90_cache[nf_key]
                for e in shared[nb]:
                    e.seam = False
                for f in bm.faces:
                    f.select_set(False)
                for f in sel:
                    f.select_set(True)
                bmesh.update_edit_mesh(obj.data)
                bpy.ops.uv.unwrap(method='ANGLE_BASED', margin=0.001)
                bpy.ops.uv.unwrap(method='MINIMUM_STRETCH', margin=0.001, no_flip=True, iterations=a.slim_iterations)
                bm = bmesh.from_edit_mesh(obj.data); bm.faces.ensure_lookup_table(); bm.edges.ensure_lookup_table()
                uvl = bm.loops.layers.uv.active
                sel = [bm.faces[f.index] for f in sel]
                p90, flips, over = tri_metrics(bm, uvl, sel)
                if flips == 0 and over == 0 and p90 <= max(a.max_p90, p90_before * 1.02):
                    merged += 1; changed = True
                    break
                for f in sel:
                    for l in f.loops:
                        l[uvl].uv = old_uv[l.index]
                for ei, s in old_seam.items():
                    bm.edges[ei].seam = s
                bmesh.update_edit_mesh(obj.data)
            if changed:
                break               # labels are stale after a merge: recompute
            tried_fail.add(key)
    lab = islands(bm, uvl); sizes = np.bincount(lab)
    for f in bm.faces:
        f.select_set(True)
    bmesh.update_edit_mesh(obj.data)
    bpy.ops.object.mode_set(mode='OBJECT')
    rep = {'micro_islands_before': len(micro), 'merges': merged, 'islands_after': int(len(sizes)),
           'micro_islands_after': int((sizes <= a.max_tris).sum())}
    bpy.ops.wm.save_as_mainfile(filepath=a.output)
    if a.report:
        json.dump(rep, open(a.report, 'w'), indent=1)
    print('UV_WELD_DONE', json.dumps(rep))


if __name__ == '__main__':
    main()
