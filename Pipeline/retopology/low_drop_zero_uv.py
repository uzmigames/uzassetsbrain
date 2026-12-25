"""Headless Blender: remove the zero-UV-area slivers a collapse decimation leaves on a finished low/UV.

blender -b LOW.blend --python Pipeline/retopology/low_drop_zero_uv.py -- --object NAME --out OUT.blend
        [--dissolve-mm 0.1] [--drop-mm2 0.1] [--loose-mm2 1.0]

Edges shorter than --dissolve-mm are dissolved (dissolve_degenerate), n-gons re-triangulated; triangles that still
have zero UV area and less than --drop-mm2 of surface lose their shortest edge (collapse, no hole). Every
surviving face keeps its UV. Prints one JSON line (ZERO_UV_CLEAN) with the counts; fails (exit 1) when a zero-UV
triangle larger than --drop-mm2 remains, because that one is visible and needs a real UV fix.
Proven on the stylized knight head: voxel 1.5 mm + collapse to 20,000 triangles left 60 zero-UV triangles of
0.14 mm2 in total; after this step validate_uv_mesh.py passes with 0 overlap and 0 flips.
"""
import argparse
import json
import sys

import bmesh
import bpy

p = argparse.ArgumentParser()
p.add_argument('--object', required=True)
p.add_argument('--out', required=True)
p.add_argument('--dissolve-mm', type=float, default=0.1)
p.add_argument('--drop-mm2', type=float, default=0.1)
p.add_argument('--loose-mm2', type=float, default=1.0)
a = p.parse_args(sys.argv[sys.argv.index('--') + 1:])
ob = bpy.data.objects[a.object]
bm = bmesh.new()
bm.from_mesh(ob.data)
uv = bm.loops.layers.uv.active


def uv_area(f):
    p0, p1, p2 = (l[uv].uv for l in f.loops[:3])
    return abs((p1 - p0).cross(p2 - p0)) / 2


before = len(bm.faces)
zero_before = sum(1 for f in bm.faces if uv_area(f) < 1e-12)
bmesh.ops.dissolve_degenerate(bm, dist=a.dissolve_mm / 1000, edges=bm.edges[:])
bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
left = [f for f in bm.faces if uv_area(f) < 1e-12]
drop = [f for f in left if f.calc_area() * 1e6 < a.drop_mm2]
for f in drop:              # collapse the shortest edge: the sliver goes without opening a hole in a closed surface
    if f.is_valid:
        bmesh.ops.collapse(bm, edges=[min(f.edges, key=lambda e: e.calc_length())], uvs=True)
bmesh.ops.delete(bm, geom=[e for e in bm.edges if not e.link_faces], context='EDGES')
bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
# loose flecks (connected pieces under --loose-mm2) the voxel remesh and collapse leave floating beside the surface
seen, flecks = set(), []
for start in bm.faces:
    if start in seen:
        continue
    piece, stack = [], [start]
    seen.add(start)
    while stack:
        f = stack.pop()
        piece.append(f)
        for e in f.edges:
            for g in e.link_faces:
                if g not in seen:
                    seen.add(g)
                    stack.append(g)
    if sum(f.calc_area() for f in piece) * 1e6 < a.loose_mm2:
        flecks += piece
bmesh.ops.delete(bm, geom=flecks, context='FACES')
remaining = [round(f.calc_area() * 1e6, 4) for f in bm.faces if uv_area(f) < 1e-12]
result = {'faces_before': before, 'faces_after': len(bm.faces), 'zero_uv_before': zero_before,
          'dropped': len(drop), 'loose_flecks_removed': len(flecks), 'zero_uv_after_mm2': remaining}
bm.to_mesh(ob.data)
bm.free()
ob.data.update()
print('ZERO_UV_CLEAN', json.dumps(result))
if remaining:
    sys.exit(1)
bpy.ops.wm.save_as_mainfile(filepath=a.out, copy=True)
