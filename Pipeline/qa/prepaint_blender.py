"""Private Blender adapter for gate_prepaint.py; reads copies, never saves a blend.

blender -b --factory-startup --python prepaint_blender.py -- jobs.json
jobs.json: list of {blend, low, output, maps:[{name, path|image, scalar?}], probe?}.
Probe uses bake_normal_pair.py unchanged; all output must be in a private work dir.
"""
import importlib.util
import json
import sys
from pathlib import Path

import bpy
import numpy as np
sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).parent))
# Do not import gate_prepaint: Blender need not have scipy/Pillow installed.
module_spec = importlib.util.spec_from_file_location('shared_baker', ROOT / 'Pipeline/painting/bake_normal_pair.py')
baker = importlib.util.module_from_spec(module_spec)
module_spec.loader.exec_module(baker)


def export_mesh(obj, out, geometry_only=False, filename='mesh.npz'):
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = evaluated.to_mesh()
    try:
        mesh.calc_loop_triangles()
        if not geometry_only:
            mesh.calc_tangents(uvmap=mesh.uv_layers.active.name)
        scale = bpy.context.scene.unit_settings.scale_length
        matrix = np.array(obj.matrix_world.to_3x3())
        normal_matrix = np.linalg.inv(matrix).T
        indices = np.array([t.vertices[:] for t in mesh.loop_triangles], np.int32)
        loops = np.array([t.loops[:] for t in mesh.loop_triangles], np.int32)
        polygons = np.array([t.polygon_index for t in mesh.loop_triangles], np.int32)
        vertices = np.array([obj.matrix_world @ v.co for v in mesh.vertices], np.float64) * scale
        arrays = dict(vertices=vertices, indices=indices, object=np.array(obj.name), polygon_indices=polygons,
                      material_slots=np.array([p.material_index for p in mesh.polygons], np.int32)[polygons])
        if not geometry_only:
            uv = np.array([x.uv[:] for x in mesh.uv_layers.active.data], np.float64)[loops]
            normals = np.array([x.vector[:] for x in mesh.corner_normals], np.float64)[loops] @ normal_matrix.T
            normals /= np.maximum(np.linalg.norm(normals, axis=-1, keepdims=True), 1e-30)
            tangents = np.array([x.tangent[:] for x in mesh.loops], np.float64)[loops] @ matrix.T
            tangents -= normals * np.sum(normals * tangents, axis=-1, keepdims=True)
            tangents /= np.maximum(np.linalg.norm(tangents, axis=-1, keepdims=True), 1e-30)
            signs = np.array([x.bitangent_sign for x in mesh.loops], np.float64)[loops] * np.sign(np.linalg.det(matrix))
            arrays.update(uv=uv, normals=normals, tangents=tangents, bitangent_sign=signs, basis=np.array('MikkTSpace'))
        for group in obj.vertex_groups:
            weights = np.zeros(len(vertices))
            for vertex in mesh.vertices:
                for member in vertex.groups:
                    if member.group == group.index:
                        weights[vertex.index] = member.weight
            arrays['vg_' + group.name] = weights
        for attribute in mesh.attributes:
            if attribute.data_type in ['INT', 'FLOAT', 'BOOLEAN'] and not attribute.name.startswith('.'):
                values = np.array([d.value for d in attribute.data])
                if attribute.domain == 'FACE':
                    arrays['attr_' + attribute.name] = values[polygons]
                elif attribute.domain == 'POINT':
                    arrays['attr_' + attribute.name] = values[indices].mean(axis=1)
        np.savez_compressed(out / filename, **arrays)
        state = baker.geometry_state(obj, not geometry_only)
        state['unit_scale_m'] = scale
        (out / (Path(filename).stem + '-state.json')).write_text(json.dumps(state, indent=2))
    finally:
        evaluated.to_mesh_clear()


def export_image(record, out):
    image = bpy.data.images[record['image']] if 'image' in record else bpy.data.images.load(record['path'], check_existing=False)
    image.colorspace_settings.name = 'Non-Color'
    w, h = image.size
    if not w or not h:
        raise ValueError('Image has no pixels: ' + image.name)
    px = np.empty(w * h * image.channels, np.float32)
    image.pixels.foreach_get(px)
    px = px.reshape(h, w, image.channels)
    np.save(out / (record['name'] + '.npy'), px[..., 0] if record.get('scalar') else px[..., :3])
    print('MAP_EXPORTED', record['name'], w, h, flush=True)


def main():
    jobs = json.loads(Path(sys.argv[sys.argv.index('--') + 1]).read_text(encoding='utf8'))
    for job in jobs:
        out = Path(job['output'])
        out.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.open_mainfile(filepath=job['blend'])
        export_mesh(bpy.data.objects[job['low']], out)
        if job.get('high_mesh'):
            export_mesh(bpy.data.objects[job['high_mesh']], out, geometry_only=True, filename='high-mesh.npz')
        print('MESH_EXPORTED', job['low'], flush=True)
        for image in job.get('maps', []):
            export_image(image, out)
        if job.get('probe'):
            probe = job['probe']
            output = out / 'probe' / 'normal.png'
            output.parent.mkdir(parents=True, exist_ok=True)
            sys.argv = ['bake_normal_pair.py', '--', '--low', job['low'], '--high', probe['high'],
                        '--output', str(output), '--resolution', str(probe['resolution']),
                        '--ray-distance', str(probe['ray']), '--cage-extrusion', str(probe['cage']),
                        '--margin', '1', '--report', str(output.parent / 'report.json')]
            baker.main()
            export_image({'path': str(output.with_name('normal_coverage.png')), 'name': 'probe-coverage'}, out)
        print('JOB_DONE', job['low'], flush=True)


if __name__ == '__main__':
    main()
