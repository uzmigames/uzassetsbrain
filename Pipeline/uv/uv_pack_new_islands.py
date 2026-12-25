"""UV for the faces rebuilt in v6 (digit tubes): unwrap only them, normalize to the set density, pack them into the
set's existing tile with every old island locked (bit-identical), copy back. Blender background.

blender -b LOW.blend --python Pipeline/uv/uv_pack_new_islands.py -- CONFIG.json
CONFIG: {"low": "00-Corpo-Low", "flag": "digit", "set_index": 2, "resolution": 4096, "density_px_cm": 33.739,
         "margin_px": 7.0, "output": "OUT.blend", "report": "OUT.json"}
optional "keep_shape_flag": V -> faces whose flag value is V keep their current UV shape (pinned during the unwrap) and
         are only rescaled to the density and packed as islands (e.g. a piece of an old island split off by a cut)
"""
import json, sys, time
import bmesh, bpy
import numpy as np


def islands(bm, uv, faces):
    parent = {f: f for f in faces}
    def find(f):
        while parent[f] is not f:
            parent[f] = parent[parent[f]]; f = parent[f]
        return f
    fs = set(faces)
    for f in faces:
        for l in f.loops:
            e = l.edge
            for g in e.link_faces:
                if g is f or g not in fs: continue
                # same island if the shared edge has the same UVs on both sides
                l2 = [x for x in g.loops if x.edge is e][0]
                a1, b1 = l[uv].uv, l.link_loop_next[uv].uv
                a2, b2 = l2.link_loop_next[uv].uv, l2[uv].uv
                if (a1 - a2).length < 1e-7 and (b1 - b2).length < 1e-7:
                    ra, rb = find(f), find(g)
                    if ra is not rb: parent[ra] = rb
    groups = {}
    for f in faces: groups.setdefault(find(f), []).append(f)
    return list(groups.values())


def main():
    cfg = json.load(open(sys.argv[sys.argv.index('--') + 1]))
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.file_preview_type = 'NONE'
    t0 = time.time()
    low = bpy.data.objects[cfg['low']]
    R = cfg['resolution']
    # working copy with only this set's faces; remember source face indices
    me = low.data
    src = me.attributes.get('v6_src_face') or me.attributes.new('v6_src_face', 'INT', 'FACE')
    src.data.foreach_set('value', np.arange(len(me.polygons), dtype=np.int32))
    w = low.copy(); w.data = me.copy(); w.name = w.data.name = 'UVW'
    bpy.context.scene.collection.objects.link(w)
    bm = bmesh.new(); bm.from_mesh(w.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index != cfg['set_index']], context='FACES')
    uv = bm.loops.layers.uv.active
    flag = bm.faces.layers.int.get(cfg['flag'])
    for xf in cfg.get('extra_flags', []):                       # e.g. rr_region: rebuilt plate faces are new too
        xl = bm.faces.layers.int.get(xf)
        if xl:
            for f in bm.faces:
                if f[xl] > 0 and f[flag] == 0: f[flag] = 97
    # old islands that lost faces to a digit cut (or were split by it) are re-unwrapped with the new faces
    uv0 = bm.loops.layers.uv.active
    oldf = [f for f in bm.faces if f[flag] == 0]
    touched = 0
    for g in islands(bm, uv0, oldf):
        gs = set(g)
        if cfg.get('reunwrap_touched', False) and any(h[flag] > 0 for f in g for e in f.edges for h in e.link_faces if h not in gs):
            for f in g: f[flag] = 98
            touched += 1
    # rebuilt plate faces: split into dorsal / palmar charts by the face normal against the hand's lateral axis
    bm.normal_update()
    def side(f):
        c = f.calc_center_median(); sg = 1.0 if c.x > 0 else -1.0
        return 1 if f.normal.x * sg > 0 else 0
    # each (hand, side) chart is further split into k compact charts by k-means on face centres (fits free space)
    lab = {}
    pf = [f for f in bm.faces if f[flag] == 97]
    groups = {}
    for f in pf:
        groups.setdefault((f.calc_center_median().x > 0, side(f)), []).append(f)
    K = cfg.get('plate_charts', 4)
    rng = np.random.default_rng(0)
    for gk, fs in groups.items():
        P = np.array([f.calc_center_median()[:] for f in fs]); k = min(K, len(fs))
        cen = P[rng.choice(len(P), k, replace=False)]
        for _ in range(30):
            a_ = np.argmin(((P[:, None] - cen[None]) ** 2).sum(2), 1)
            cen = np.array([P[a_ == j].mean(0) if (a_ == j).any() else cen[j] for j in range(k)])
        for f, j in zip(fs, a_): lab[f] = (gk, int(j))
    nseam = 0
    for e in bm.edges:
        lf = e.link_faces
        if len(lf) == 2 and lf[0][flag] == 97 and lf[1][flag] == 97:
            e.seam = lab[lf[0]] != lab[lf[1]]; nseam += int(e.seam)
    new = [f for f in bm.faces if f[flag] > 0]
    old = [f for f in bm.faces if f[flag] == 0]
    old_uv = {(f.index, i): l[uv].uv.copy() for f in old for i, l in enumerate(f.loops)}
    for f in bm.faces:
        f.select = f in set(new)
        for l in f.loops:
            l[uv].pin_uv = f[flag] == 0 or f[flag] == cfg.get('keep_shape_flag', -1)
    bm.to_mesh(w.data); bm.free()
    vl = bpy.context.view_layer
    for o in vl.objects: o.select_set(False)
    vl.objects.active = w; w.select_set(True); low.hide_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_mode(type='FACE')
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.unwrap(method='ANGLE_BASED', fill_holes=True, correct_aspect=True, margin=0.001)
    bpy.ops.uv.unwrap(method='MINIMUM_STRETCH', fill_holes=True, correct_aspect=True, no_flip=True, iterations=100, margin=0.001)
    bpy.ops.object.mode_set(mode='OBJECT')
    # normalize the new islands to the set density (scale about each island centroid)
    bm = bmesh.new(); bm.from_mesh(w.data); uv = bm.loops.layers.uv.active; flag = bm.faces.layers.int.get(cfg['flag'])
    newf = [f for f in bm.faces if f[flag] > 0]
    isl = islands(bm, uv, newf)
    dens = []
    flipped = 0
    for g in isl:
        a3 = sum(f.calc_area() for f in g)
        a2 = 0.0; cen = np.zeros(2)
        for f in g:
            p = [l[uv].uv for l in f.loops]
            s2 = 0.0
            for i in range(1, len(p) - 1):
                s2 += 0.5 * ((p[i].x - p[0].x) * (p[i + 1].y - p[0].y) - (p[i + 1].x - p[0].x) * (p[i].y - p[0].y))
            if s2 < 0: flipped += 1
            a2 += abs(s2); cen += np.array([sum(q.x for q in p) / len(p), sum(q.y for q in p) / len(p)]) * abs(s2)
        cen /= max(a2, 1e-20)
        k = (cfg['density_px_cm'] * 100 / R) * np.sqrt(a3 / max(a2, 1e-20))
        for f in g:
            for l in f.loops:
                l[uv].uv.x = cen[0] + (l[uv].uv.x - cen[0]) * k
                l[uv].uv.y = cen[1] + (l[uv].uv.y - cen[1]) * k
        dens.append(float(k))
    bm.to_mesh(w.data); bm.free()
    # free-space placement with the old islands locked (uvpack_free.py, system python)
    import subprocess, os
    bm = bmesh.new(); bm.from_mesh(w.data); uv = bm.loops.layers.uv.active; flag = bm.faces.layers.int.get(cfg['flag'])
    bm.faces.ensure_lookup_table()
    newf = [f for f in bm.faces if f[flag] > 0]
    isl = islands(bm, uv, newf)
    fid = {}
    for k_, g in enumerate(isl):
        for f in g: fid[f.index] = k_
    def tris(f):
        p = [l[uv].uv[:] for l in f.loops]
        return [[p[0], p[i], p[i + 1]] for i in range(1, len(p) - 1)]
    old_t = [t for f in bm.faces if f[flag] == 0 for t in tris(f)]
    new_t, new_i = [], []
    for f in newf:
        for t in tris(f): new_t.append(t); new_i.append(fid[f.index])
    npz = cfg['report'].replace('.json', '_pack.npz'); pj = cfg['report'].replace('.json', '_pack.json')
    np.savez(npz, old_tris=np.array(old_t), new_tris=np.array(new_t), new_island=np.array(new_i))
    r = subprocess.run(['python', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'uv_free_space_pack.py'), npz, pj,
                        '--res', str(R), '--gap', str(cfg.get('gap_px', 18)), '--border', str(cfg.get('border_px', 10))],
                       capture_output=True, text=True)
    print(r.stdout[-2000:], r.stderr[-2000:])
    P = json.load(open(pj))
    for k_, g in enumerate(isl):
        t = P[str(k_)]; rr = np.radians(t['deg']); c_, s_ = np.cos(rr), np.sin(rr)
        for f in g:
            for l in f.loops:
                x, y = l[uv].uv
                xr, yr = x * c_ - y * s_, x * s_ + y * c_
                l[uv].uv = (xr - t['lo'][0] + t['offset'][0], yr - t['lo'][1] + t['offset'][1])
    for (fi, i), v in old_uv.items():
        bm.faces[fi].loops[i][uv].uv = v                       # old islands written back bit for bit
    bm.to_mesh(w.data); bm.free()
    # verify old islands untouched, new ones inside the tile
    bm = bmesh.new(); bm.from_mesh(w.data); uv = bm.loops.layers.uv.active; flag = bm.faces.layers.int.get(cfg['flag'])
    bm.faces.ensure_lookup_table()
    moved = max(((bm.faces[fi].loops[i][uv].uv - v).length for (fi, i), v in old_uv.items()), default=0.0)
    allu = np.array([l[uv].uv[:] for f in bm.faces for l in f.loops])
    outside = int(((allu < 0) | (allu > 1)).any(1).sum())
    # copy back to the full low through the source face index
    srcl = bm.faces.layers.int.get('v6_src_face')
    luv = me.uv_layers.active.data
    n_new = 0
    for f in bm.faces:
        if f[flag] == 0: continue
        p = me.polygons[f[srcl]]
        assert p.loop_total == len(f.loops)
        for i, l in enumerate(f.loops):
            luv[p.loop_start + i].uv = l[uv].uv
        n_new += 1
    bm.free()
    bpy.data.objects.remove(w)
    low.hide_set(False)
    me.attributes.remove(me.attributes['v6_src_face'])
    rep = dict(plate_split_seam_edges=nseam, old_islands_reunwrapped=touched, new_faces=n_new, new_islands=len(isl), new_island_scale_factors_p50=float(np.median(dens)) if dens else None,
               flipped_after_unwrap=flipped, old_uv_max_shift=float(moved), loops_outside_tile=outside,
               margin_px=cfg['margin_px'], density_px_cm=cfg['density_px_cm'], seconds=round(time.time() - t0, 1))
    print('RESULT uv_v6', json.dumps(rep))
    json.dump(rep, open(cfg['report'], 'w'), indent=1)
    bpy.ops.wm.save_as_mainfile(filepath=cfg['output'], compress=False)


if __name__ == '__main__':
    main()
