"""Construction counts of a high or a low, inside Blender.

blender -b --factory-startup --python Pipeline/qa/construction_counts_blender.py -- --blend FILE.blend --out OUT.json

Counts every mesh of the file, read only: connected parts, and the separate sections each horizontal slice cuts at
fractions of the height (fingers, toes, legs, clumps), each with its perimeter (mm) and centre x (m). Sections under
3 mm of perimeter are crumbs and dropped. Also importable: construction_counts(meshes) (used by the part high import).
"""
import json
import sys

import bpy

COUNT_FRACTIONS = (0.03, 0.06, 0.1, 0.14, 0.18, 0.22, 0.26, 0.3, 0.35, 0.4, 0.5, 0.6, 0.75, 0.9)


def construction_counts(meshes):
    import bmesh
    bm = bmesh.new()
    for ob in meshes:
        tmp = bmesh.new()
        tmp.from_mesh(ob.data)
        tmp.transform(ob.matrix_world)
        mesh = bpy.data.meshes.new('count_tmp')
        tmp.to_mesh(mesh)
        bm.from_mesh(mesh)
        bpy.data.meshes.remove(mesh)
        tmp.free()
    bm.verts.index_update()                          # each from_mesh restarts at 0: a second object reused the indices
    bm.verts.ensure_lookup_table()
    seen, parts = set(), 0
    for v in bm.verts:
        if v.index in seen:
            continue
        parts += 1
        stack = [v]
        seen.add(v.index)
        while stack:
            cur = stack.pop()
            for e in cur.link_edges:
                o = e.other_vert(cur)
                if o.index not in seen:
                    seen.add(o.index)
                    stack.append(o)
    zs = [v.co.z for v in bm.verts]
    zmin, zmax = min(zs), max(zs)
    slices = []
    for f in COUNT_FRACTIONS:
        z = zmin + f * (zmax - zmin)
        work = bm.copy()
        cut = [g for g in bmesh.ops.bisect_plane(work, geom=work.verts[:] + work.edges[:] + work.faces[:],
                                                 plane_co=(0, 0, z), plane_no=(0, 0, 1))['geom_cut']
               if isinstance(g, bmesh.types.BMEdge)]
        work.verts.index_update()                    # vertices made by the bisect carry stale indices until refreshed
        parent = {}

        def find(i):
            while parent.setdefault(i, i) != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i
        for e in cut:
            parent[find(e.verts[0].index)] = find(e.verts[1].index)
        groups = {}
        for e in cut:
            groups.setdefault(find(e.verts[0].index), []).append(e)
        sections = sorted(((sum(e.calc_length() for e in es) * 1000, sum(e.verts[0].co.x for e in es) / len(es))
                           for es in groups.values()), key=lambda s: s[1])
        sections = [s for s in sections if s[0] > 3]
        slices.append({'fraction': f, 'z_m': round(z, 4), 'sections': len(sections),
                       'perimeters_mm': [round(s[0], 1) for s in sections], 'centres_x_m': [round(s[1], 4) for s in sections]})
        work.free()
    bm.free()
    return {'method': 'bmesh bisect per horizontal slice + connected parts; read only',
            'connected_parts': parts, 'slices': slices}


def main():
    args = sys.argv[sys.argv.index('--') + 1:]
    blend, out = args[args.index('--blend') + 1], args[args.index('--out') + 1]
    bpy.ops.wm.open_mainfile(filepath=blend)
    meshes = [ob for ob in bpy.data.objects if ob.type == 'MESH' and len(ob.data.vertices)]
    for ob in meshes:
        if not ob.users_scene:                       # a fit placed.blend may keep its object outside any scene
            bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.update()
    counts = construction_counts(meshes)
    counts.update({'blend': blend, 'objects': {ob.name: len(ob.data.polygons) for ob in meshes}})
    with open(out, 'w', encoding='utf-8') as stream:
        json.dump(counts, stream, indent=1)
    print('CONSTRUCTION_COUNTS', json.dumps({'parts': counts['connected_parts'],
                                             'sections': [(s['fraction'], s['sections']) for s in counts['slices']]}))


if __name__ == '__main__':
    main()
