"""Blender fixture for uv_local_floor_blender.py (run by test_uv_local_floor.py).
  blender -b --factory-startup --python blender_local_floor_fixture.py -- build OUT.blend [--full] [--cm]
  blender -b --factory-startup OUT.blend --python blender_local_floor_fixture.py -- check SRC.blend
build: one triangulated low 'Fix_Low' (materials Bone, Other) in UDIM tile 1001 at 4096 px:
 A, a 0.4 m square at 33 px/cm (healthy, two triangles sharing their diagonal UV);
 B, a 0.2 m square at 25 px/cm (a compressed island);
 C, a 0.1 m square at 33 px/cm whose two triangles share the diagonal UV (one connected chart) and whose second triangle's
    own corner is pulled onto the diagonal (a concentrated low triangle inside a healthy chart);
 O, a 0.1 m square on material Other (never touched).
 --full builds only F, a 1.173 m square at 33 px/cm filling the tile, and a compressed corner island, so the scaled
 island must go to a new tile. --cm builds in centimetres with scene unit scale 0.01 (the same metres).
check: prints FIXTURE {json}: geometry, normals, transform, material indices and the UV of A and O compared with SRC,
the minimum Bone density, whether C's triangles started in one island and ended apart, and the UDIM tiles used."""
import json
import math
import sys

import bpy
import bmesh
import numpy as np

argv = sys.argv[sys.argv.index('--') + 1:]
RES = 4096


if argv[0] == 'build':
    full, cm = '--full' in argv, '--cm' in argv
    unit = 100.0 if cm else 1.0
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.scale_length = 1.0 / unit
    me = bpy.data.meshes.new('Fix_Low')
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new('UVMap')

    def quad(x0, size, px_cm, origin, mat=0, squash=False):
        v = [bm.verts.new(((x0 + dx) * unit, dy * unit, 0.0)) for dx, dy in ((0, 0), (size, 0), (size, size), (0, size))]
        for tri in ((0, 1, 2), (0, 2, 3)):
            f = bm.faces.new([v[i] for i in tri])
            f.material_index = mat
            for loop, i in zip(f.loops, tri):
                p = ((loop.vert.co.x / unit - x0), loop.vert.co.y / unit)
                u = (origin[0] + p[0] * 100 * px_cm / RES, origin[1] + p[1] * 100 * px_cm / RES)
                if squash and i == 3:                     # the second triangle's own corner, pulled onto the diagonal
                    a = origin
                    c = (origin[0] + size * 100 * px_cm / RES, origin[1] + size * 100 * px_cm / RES)
                    mid = ((a[0] + c[0]) / 2, (a[1] + c[1]) / 2)
                    u = (mid[0] + (u[0] - mid[0]) * 0.04, mid[1] + (u[1] - mid[1]) * 0.04)
                loop[uvl].uv = u
    if full:
        quad(3.0, 1.173, 33.0, (0.03, 0.03))              # F fills the tile (UV 0.03-0.975)
        quad(0.0, 0.04, 25.0, (0.003, 0.003))             # a compressed island in the 3 % corner strip: scaled, it no longer fits
    else:
        quad(0.0, 0.4, 33.0, (0.05, 0.05))                # A
        quad(1.0, 0.2, 25.0, (0.55, 0.05))                # B
        quad(2.0, 0.1, 33.0, (0.05, 0.55), squash=True)   # C
        quad(4.0, 0.1, 10.0, (0.7, 0.7), mat=1)           # O, material Other, under the floor but not the target
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new('Fix_Low', me)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = (0.5, 0.0, 0.0)
    me.materials.append(bpy.data.materials.new('Bone'))
    me.materials.append(bpy.data.materials.new('Other'))
    bpy.ops.wm.save_as_mainfile(filepath=argv[1])
else:
    ob = bpy.data.objects['Fix_Low']
    out = ob.data
    with bpy.data.libraries.load(argv[1]) as (data_from, data_to):
        data_to.meshes = ['Fix_Low']
    ref = data_to.meshes[0]
    unit = bpy.context.scene.unit_settings.scale_length
    uv_o, uv_r = out.uv_layers[0].data, ref.uv_layers[0].data
    same_geo = [tuple(v.co) for v in out.vertices] == [tuple(v.co) for v in ref.vertices] and \
               [tuple(p.vertices) for p in out.polygons] == [tuple(p.vertices) for p in ref.polygons]
    same_normals = [tuple(round(c, 6) for c in n.vector) for n in out.corner_normals] == \
                   [tuple(round(c, 6) for c in n.vector) for n in ref.corner_normals]
    same_mats = [p.material_index for p in out.polygons] == [p.material_index for p in ref.polygons]
    untouched = [p.index for p in out.polygons if p.material_index == 1 or p.index < 2]       # O, and A or F
    same_untouched_uv = all(tuple(uv_o[li].uv) == tuple(uv_r[li].uv) for i in untouched for li in out.polygons[i].loop_indices)
    dens, tiles = [], set()
    for p in out.polygons:
        if p.material_index != 0:
            continue
        co = np.array([out.vertices[v].co[:] for v in p.vertices]) * unit
        q = np.array([uv_o[li].uv[:] for li in p.loop_indices])
        tiles.add(int(1001 + np.floor(q.mean(0)[0]) + 10 * np.floor(q.mean(0)[1])))
        q = q * RES
        a3 = np.linalg.norm(np.cross(co[1] - co[0], co[2] - co[0])) / 2 * 1e4
        dens.append(math.sqrt(abs(np.cross(q[1] - q[0], q[2] - q[0])) / 2 / a3))

    def shares_diagonal(mesh, uvs, f1, f2):
        a, b = mesh.polygons[f1], mesh.polygons[f2]
        common = set(a.vertices) & set(b.vertices)
        ua = {mesh.loops[li].vertex_index: tuple(uvs[li].uv) for li in a.loop_indices}
        ub = {mesh.loops[li].vertex_index: tuple(uvs[li].uv) for li in b.loop_indices}
        return len(common) == 2 and all(ua[v] == ub[v] for v in common)
    c_pair = (4, 5) if len(out.polygons) >= 8 else None
    print('FIXTURE ' + json.dumps({
        'same_geometry': same_geo, 'same_normals': same_normals, 'same_material_indices': same_mats,
        'same_transform': [list(r) for r in ob.matrix_world] == [[1, 0, 0, 0.5], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]],
        'untouched_uv_unchanged': same_untouched_uv, 'untouched_faces': len(untouched),
        'source_in_tile': all(0.0 < c < 1.0 for d in uv_r for c in d.uv), 'min_density': min(dens), 'tiles': sorted(tiles),
        'c_connected_before': shares_diagonal(ref, uv_r, *c_pair) if c_pair else None,
        'c_connected_after': shares_diagonal(out, uv_o, *c_pair) if c_pair else None}))
