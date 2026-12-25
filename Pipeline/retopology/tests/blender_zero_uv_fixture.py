"""Blender fixture for low_drop_zero_uv.py.

build OUT.blend [--big]: object Low, a 10 x 10 cm grid of 200 triangles with a planar UV, plus one sliver triangle
(0.05 mm2) whose three UVs coincide; --big adds a 1 cm2 triangle with collapsed UV instead (must make the tool fail).
check SRC.blend (run on the tool output): prints FIXTURE {json} with the zero-UV count, the face count and whether the
grid triangles kept their UVs exactly."""
import json
import sys

import bmesh
import bpy

args = sys.argv[sys.argv.index('--') + 1:]
mode, path = args[0], args[1]


def grid_uvs(ob):
    """UV tuples of the grid faces, keyed by their sorted rounded vertex positions."""
    me = ob.data
    uv = me.uv_layers.active.data
    out = {}
    for poly in me.polygons:
        key = tuple(sorted(tuple(round(c, 6) for c in me.vertices[v].co) for v in poly.vertices))
        if all(0.0 <= c[0] <= 0.1 + 1e-9 and c[2] == 0 for c in key):
            out[key] = sorted(tuple(round(x, 6) for x in uv[i].uv) for i in poly.loop_indices)
    return out


if mode == 'build':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new('UVMap')
    n = 10
    verts = [[bm.verts.new((i * 0.01, j * 0.01, 0.0)) for j in range(n + 1)] for i in range(n + 1)]
    for i in range(n):
        for j in range(n):
            for tri in ((verts[i][j], verts[i + 1][j], verts[i + 1][j + 1]),
                        (verts[i][j], verts[i + 1][j + 1], verts[i][j + 1])):
                f = bm.faces.new(tri)
                for loop in f.loops:
                    loop[uv].uv = (loop.vert.co.x * 9, loop.vert.co.y * 9)
    if '--big' in args:
        tri = (bm.verts.new((0.2, 0, 0.01)), bm.verts.new((0.21, 0, 0.01)), bm.verts.new((0.2, 0.02, 0.01)))
    else:
        tri = (bm.verts.new((0.2, 0, 0.01)), bm.verts.new((0.2005, 0, 0.01)), bm.verts.new((0.2, 0.0002, 0.01)))
    f = bm.faces.new(tri)
    for loop in f.loops:
        loop[uv].uv = (0.95, 0.95)
    # a loose fleck with a valid UV (0.5 mm2), floating beside the surface: removed as a loose piece
    fleck = bm.faces.new((bm.verts.new((0.3, 0, 0)), bm.verts.new((0.301, 0, 0)), bm.verts.new((0.3, 0.001, 0))))
    for loop, co in zip(fleck.loops, ((0.9, 0.1), (0.92, 0.1), (0.9, 0.12))):
        loop[uv].uv = co
    me = bpy.data.meshes.new('Low')
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new('Low', me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.ops.wm.save_as_mainfile(filepath=path)
else:
    ob = bpy.data.objects['Low']
    with bpy.data.libraries.load(path) as (src, dst):
        dst.objects = ['Low']
    before = grid_uvs(dst.objects[0])
    after = grid_uvs(ob)
    me = ob.data
    uvd = me.uv_layers.active.data
    zero = 0
    for poly in me.polygons:
        a, b, c = (uvd[i].uv for i in poly.loop_indices[:3])
        zero += abs((b - a).cross(c - a)) < 1e-12
    print('FIXTURE ' + json.dumps({'faces': len(me.polygons), 'zero_uv': zero, 'grid_faces': len(after),
                                   'grid_uv_unchanged': before == after}))
