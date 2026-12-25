"""Blender fixture for uv_crease_regions.py / uv_region_unwrap.py (run by test_uv_region_tools.py).
  blender -b --factory-startup --python blender_region_uv_fixture.py -- build OUT.blend
  blender -b --factory-startup OUT.blend --python blender_region_uv_fixture.py -- check
build: object 'Fix_Low', a 10 cm sphere (a 'skull') with three extruded spikes on its top half ('locks'); each spike
meets the sphere at a concave step, the crease the regions are cut on. Triangulated, world metres.
check: prints FIXTURE {json}: per-face attributes present, regions, materials, the number of UV islands per region and
per texture set, flipped UV triangles, UV outside 0-1 and the material slot names."""
import json
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector

argv = sys.argv[sys.argv.index('--') + 1:]

if argv[0] == 'build':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=5, radius=0.1)
    for direction in (Vector((0, 0, 1)), Vector((0.7, 0, 0.7)), Vector((-0.7, 0.2, 0.7))):
        d = direction.normalized()
        faces = [f for f in bm.faces if f.calc_center_median().normalized().dot(d) > 0.985]
        ext = bmesh.ops.extrude_face_region(bm, geom=faces)
        bmesh.ops.delete(bm, geom=faces, context='FACES')       # the cap moves out; the sphere opens under it
        verts = [e for e in ext['geom'] if isinstance(e, bmesh.types.BMVert)]
        centre = sum((v.co for v in verts), Vector()) / len(verts)
        for v in verts:
            v.co = centre + (v.co - centre) * 0.35 + d * 0.06
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new('Fix_Low')
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new('Fix_Low', me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.ops.wm.save_as_mainfile(filepath=argv[1])
    print('FIXTURE built', len(me.polygons))

elif argv[0] == 'check':
    ob = bpy.data.objects['Fix_Low']
    me = ob.data
    out = {'attributes': sorted(a.name for a in me.attributes if a.domain == 'FACE')}
    get = lambda n: (lambda a: (me.attributes[n].data.foreach_get('value', a), a)[1])(np.zeros(len(me.polygons), np.int32))
    region, material = get('UV_region'), get('Material_ID')
    out['regions'] = int(len(np.unique(region)))
    out['materials'] = sorted(set(material.tolist()))
    out['slots'] = [m.name for m in me.materials] if me.materials else []
    if me.uv_layers:
        uv = me.uv_layers.active.data
        parent = list(range(len(me.polygons)))

        def find(a):
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a

        owner = {}
        for p in me.polygons:
            for li, vi in zip(p.loop_indices, p.vertices):
                key = (vi, round(uv[li].uv[0], 6), round(uv[li].uv[1], 6))
                if key in owner:
                    parent[find(p.index)] = find(owner[key])
                else:
                    owner[key] = p.index
        island = np.array([find(i) for i in range(len(me.polygons))])
        out['islands_per_region_max'] = int(max(len(np.unique(island[region == r])) for r in np.unique(region)))
        out['regions_per_island_max'] = int(max(len(np.unique(region[island == k])) for k in np.unique(island)))
        flips, outside = 0, 0
        me.calc_loop_triangles()
        for t in me.loop_triangles:
            a, b, c = (uv[i].uv for i in t.loops)
            flips += int((b - a).cross(c - a) < 0)
            outside += int(any(q < 0 or q > 1 for p in (a, b, c) for q in p))
        out['flipped'] = flips
        out['outside'] = outside
    print('FIXTURE ' + json.dumps(out))
