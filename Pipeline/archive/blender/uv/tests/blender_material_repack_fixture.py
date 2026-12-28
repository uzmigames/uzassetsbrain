"""Headless synthetic integration proof; never opens creature assets.

blender -b --factory-startup --python-exit-code 2 --python THIS_FILE
"""
import hashlib
import importlib.util
import json
from pathlib import Path
import runpy
import sys
import tempfile

import bpy

ROOT = Path(__file__).resolve().parents[3]
UV = ROOT / 'Pipeline/uv'
spec = importlib.util.spec_from_file_location('material_pack_fixture_target', UV / 'uv_fold_repair_pack.py')
pack = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pack)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    scratch = ROOT / '_tmp'
    scratch.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='uv-material-fixture-', dir=scratch) as temporary:
        folder = Path(temporary)
        vertices, faces = [], []
        for index in range(16):
            first = len(vertices)
            vertices += [(index * 2, 0, 0), (index * 2 + 1, 0, 0), (index * 2, 1, 0)]
            faces.append((first, first + 1, first + 2))
        mesh = bpy.data.meshes.new('FixtureMesh')
        mesh.from_pydata(vertices, [], faces)
        obj = bpy.data.objects.new('Fixture_Low', mesh)
        bpy.context.scene.collection.objects.link(obj)
        mesh.materials.append(bpy.data.materials.new('Bone'))
        mesh.materials.append(bpy.data.materials.new('Mane'))
        uv = mesh.uv_layers.new(name='UVMap')
        extra = mesh.uv_layers.new(name='PreservedUV')
        mesh.uv_layers.active_index = 0
        for face in mesh.polygons:
            face.material_index = int(face.index >= 14)
            tu, tv = (face.index % 10, face.index // 10) if face.index < 14 else (0, 0)
            for li, (u, v) in zip(face.loop_indices, ((.1, .1), (.8, .1), (.1, .8))):
                uv.data[li].uv = (tu + u, tv + v)
                extra.data[li].uv = (.2, .3)
        group = obj.vertex_groups.new(name='deform')
        for face in mesh.polygons:
            if face.material_index == 1:
                uv.data[face.loop_indices[-1]].uv.y = 1.0
        group.add(list(range(len(vertices))), 1.0, 'REPLACE')
        mesh.normals_split_custom_set([(0, 0, 1)] * len(mesh.loops))
        original = folder / 'original.blend'
        output = folder / 'packed.blend'
        report = folder / 'preservation.json'
        bpy.context.preferences.filepaths.save_version = 0
        bpy.context.preferences.filepaths.file_preview_type = 'NONE'
        bpy.ops.wm.save_as_mainfile(filepath=str(original))
        original_sha = sha(original)
        selected = set(li for p in mesh.polygons if p.material_index == 0 for li in p.loop_indices)
        baseline = pack.preserved_state(obj, selected)
        old_hair = [tuple(uv.data[li].uv) for p in mesh.polygons if p.material_index == 1 for li in p.loop_indices]
        sys.argv = ['pack', '--', '--object', obj.name, '--output', str(output), '--mode', 'pack',
                    '--material', 'Bone', '--resolution', '4096', '--margin-px', '8.1', '--report', str(report)]
        pack.main()
        saved_report = json.loads(report.read_text())
        assert saved_report['uv_tiles_count'] == 1, 'Hair upper border counted as extra tile'
        assert saved_report['material_count'] == 2
        assert sha(original) == original_sha, 'source file changed'
        bpy.ops.wm.open_mainfile(filepath=str(output), load_ui=False)
        obj = bpy.data.objects['Fixture_Low']
        assert pack.preserved_state(obj, selected) == baseline, 'saved geometry/corners/normals/weights/other UV changed'
        hair = [tuple(obj.data.uv_layers.active.data[li].uv) for p in obj.data.polygons
                if p.material_index == 1 for li in p.loop_indices]
        assert hair == old_hair, 'Mane atlas changed'
        sys.argv = ['audit', '--', obj.name, '4096', '--material', 'Bone']
        runpy.run_path(str(UV / 'validate_uv_mesh.py'), run_name='__main__')
        metrics = json.loads((folder / 'report.json').read_text())['uv_validation']
        assert metrics['numerical_gate_pass'], metrics
        assert metrics['density_floor_px_cm'] is None, 'old density floor applied'
        assert metrics['triangles'] == 14, 'audit included Mane'
        assert metrics['uv_outside_unit_square_triangles'] == 0
        assert metrics['island_gap_min_px'] >= 16 and metrics['tile_border_min_px'] >= 8
        for resolution, padding in ((0, 8), (4096, 0), (4096, float('nan'))):
            try:
                pack.pack_material(obj, 'Bone', resolution, padding)
            except ValueError:
                pass
            else:
                raise AssertionError('invalid dimensions accepted')
        sys.argv = ['pack', '--', '--object', obj.name, '--output', str(output), '--mode', 'pack']
        try:
            pack.main()
        except ValueError:
            pass
        else:
            raise AssertionError('source overwrite accepted')
        print('MATERIAL_REPACK_FIXTURE_PASS', json.dumps({k: metrics[k] for k in (
            'triangles', 'uv_islands', 'exact_overlap_pairs', 'uv_flipped_triangles', 'island_gap_min_px',
            'tile_border_min_px', 'anisotropy_area_weighted_p50_p90_p95_p99', 'density_floor_px_cm')}))


if __name__ == '__main__':
    main()
