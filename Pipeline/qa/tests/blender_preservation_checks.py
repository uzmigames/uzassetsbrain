"""Private Blender integration checks; pass an explicit writable fixture directory.

blender -b --factory-startup --python-exit-code 2 --python THIS -- OUTDIR
"""
from pathlib import Path
import copy
import json
import sys
import unittest

import bpy
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from gate_preservation import file_hash, load_mesh, make_bvh, run_gate, segment_hits
from preservation_core import aabb_candidates, intersection_audit
from test_preservation import cylinder

OUT = Path(sys.argv[sys.argv.index('--')+1]).resolve()
OUT.mkdir(parents=True, exist_ok=True)


class BlenderPreservationTests(unittest.TestCase):
    def test_covered_cap_end_to_end_and_attribute_export(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        for name, cap in [('high', True), ('low', False)]:
            vertices, triangles = cylinder(cap)
            data = bpy.data.meshes.new(name)
            data.from_pydata((vertices/1000).tolist(), [], triangles.tolist())
            obj = bpy.data.objects.new(name, data)
            bpy.context.scene.collection.objects.link(obj)
            label = data.attributes.new('region', 'INT', 'FACE')
            for face in data.polygons:
                label.data[face.index].value = int(cap and face.index >= 32)
            group = obj.vertex_groups.new(name='cap')
            group.add([i for i, v in enumerate(vertices) if v[2] == 2], 1, 'REPLACE')
            if name == 'low':
                data.uv_layers.new(name='UVMap')
                for face in data.polygons:
                    for loop, uv in zip(face.loop_indices, ((.1, .1), (.9, .1), (.1, .9))):
                        data.uv_layers.active.data[loop].uv = uv
                data.materials.append(bpy.data.materials.new('cloth'))
                data.materials.append(bpy.data.materials.new('lining'))
                for face in data.polygons:
                    face.material_index = face.index % 2
        path = OUT/'g2-cap.blend'
        bpy.context.preferences.filepaths.save_version = 0
        bpy.context.preferences.filepaths.file_preview_type = 'NONE'
        bpy.ops.wm.save_as_mainfile(filepath=str(path))
        import prepaint_blender
        exported = OUT/'g2-export'
        exported.mkdir(parents=True, exist_ok=True)
        prepaint_blender.export_mesh(bpy.data.objects['low'], exported)
        prepaint_blender.export_mesh(bpy.data.objects['high'], exported, geometry_only=True, filename='high-mesh.npz')
        with np.load(exported/'mesh.npz') as archive:
            self.assertEqual(set(archive['material_slots']), {0, 1})
            self.assertEqual(len(archive['vg_cap']), 32)
        with np.load(exported/'high-mesh.npz') as archive:
            self.assertEqual(int((archive['attr_region'] == 1).sum()), 16)
            self.assertNotIn('uv', archive.files)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        original = load_mesh(dict(file=path.name, objects=['high']), OUT, 1)
        self.assertEqual(int((original['attr_region'] == 1).sum()), 16)
        self.assertEqual(int((original['vg_cap'] == 1).sum()), 17)
        spec = dict(schema='preservation/1', piece='synthetic covered cap', root='.',
            high=dict(file=path.name, objects=['high']), low=dict(file=path.name, objects=['low']),
            units=dict(meters_per_unit=1, coordinate_space='Blender world Z-up'),
            features=dict(openings=[], layers=[], thin_parts=[], protected_neighbors=[],
                          landmarks=[dict(id='cap', position_mm=[0, 0, 2], high_anchor_tolerance_mm=.001, tolerance_mm=.001)]),
            tolerances=dict(distance={k:.001 for k in ['p50_mm','p95_mm','p99_mm','max_mm']},
                non_manifold_edges=0, inconsistent_winding_edges=0, multi_fan_vertices=0,
                zero_area_faces=0, flipped_faces=0, self_intersection_pairs=0, zero_area_mm2=1e-10,
                flipped_normal_dot=-.25, intersection_epsilon_mm=.0001, silhouette_difference_over_union=0),
            intersections=dict(exact_verifier=True),
            sampling=dict(barycentric=[[1/3, 1/3, 1/3]], ray_epsilon_mm=.0001),
            review=dict(views=[dict(id='front', direction=[0, -1, 0], up=[0, 0, 1], target_mm=[0, 0, 1], ortho_scale_mm=4)],
                        color_max_mm=1, resolution=[32, 32], threads=2, diagnostic_samples=1, ref_match_clay=False))
        for declared in (False, True):
            candidate = copy.deepcopy(spec)
            if declared:
                candidate['covered_regions'] = [dict(id='cap', covering_piece='head', region=dict(label=dict(attribute='region', values=[1])))]
            spec_path = OUT/f'g2-cap-{declared}-spec.json'
            spec_path.write_text(json.dumps(candidate))
            output = OUT/f'g2-cap-{declared}-review'
            self.assertEqual(run_gate(spec_path, output), 0 if declared else 1)
            verdict = json.loads((output/'verdict.json').read_text())
            self.assertEqual(verdict['covered_regions']['excluded_triangles'], 16 if declared else 0)
            self.assertTrue(verdict['sources_unchanged'])

    def test_complete_gate_pass_on_two_separate_closed_shells(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        names=[]
        for i,x in enumerate([-.003,.003]):
            bpy.ops.mesh.primitive_cube_add(size=.002,location=(x,0,0))
            ob=bpy.context.object
            ob.name=f'closed-shell-{i}'
            names.append(ob.name)
        path=OUT/'full-gate-fixture.blend'
        bpy.context.preferences.filepaths.save_version=0
        bpy.context.preferences.filepaths.file_preview_type='NONE'
        bpy.ops.wm.save_as_mainfile(filepath=str(path))
        bpy.ops.wm.read_factory_settings(use_empty=True)
        src=dict(file=path.name,objects=names)
        original=load_mesh(src,OUT,1)
        spec=dict(schema='preservation/1',piece='synthetic two shells',root='.',
            high=copy.deepcopy(src),low=copy.deepcopy(src),
            units=dict(meters_per_unit=1,coordinate_space='Blender world Z-up'),
            features=dict(
                openings=[dict(id='gap',mode='aperture',segments_mm=[[[0,0,-2],[0,0,2]]])],
                layers=[dict(id='two-shells',seeds_mm=[[-3,0,1],[3,0,1]],seed_tolerance_mm=.001)],
                thin_parts=[dict(id='cube-thickness',segments_mm=[[[3,0,-2],[3,0,2]]],min_thickness_mm=1.9,max_thickness_mm=2.1)],
                landmarks=[dict(id='top',position_mm=[3,0,1],high_anchor_tolerance_mm=.001,tolerance_mm=.001)],
                protected_neighbors=[dict(id='unchanged',**copy.deepcopy(src),local_vertex_sha256=original['local_vertex_sha256'],file_sha256=file_hash(path))]),
            tolerances=dict(distance={k:.001 for k in ['p50_mm','p95_mm','p99_mm','max_mm']},
                non_manifold_edges=0,inconsistent_winding_edges=0,multi_fan_vertices=0,
                zero_area_faces=0,flipped_faces=0,self_intersection_pairs=0,zero_area_mm2=1e-10,
                flipped_normal_dot=-.25,intersection_epsilon_mm=.0001,silhouette_difference_over_union=0),
            sampling=dict(barycentric=[[1/3,1/3,1/3]],ray_epsilon_mm=.0001),
            review=dict(views=[dict(id=n,direction=d,up=[0,0,1],target_mm=[0,0,0],ortho_scale_mm=12)
                for n,d in [('front',[0,-1,0]),('back',[0,1,0]),('left',[-1,0,0]),('right',[1,0,0]),('three-quarter',[1,-1,.4])]],
                color_max_mm=1,resolution=[64,64],threads=2,diagnostic_samples=4,ref_match_clay=False))
        spec_path=OUT/'full-gate-spec.json'
        spec_path.write_text(json.dumps(spec))
        before=file_hash(spec_path)
        self.assertEqual(run_gate(spec_path,OUT/'full-gate-output'),0)
        result=json.loads((OUT/'full-gate-output/verdict.json').read_text())
        self.assertEqual(result['status'],'pass')
        self.assertTrue(result['sources_unchanged'])
        self.assertEqual(before,file_hash(spec_path))

    def test_aperture_sealed_copy(self):
        start, end = [0, 0, 1], [0, 0, 3]
        for cap, count in [(False, 0), (True, 1)]:
            v, t = cylinder(cap)
            tree = make_bvh(dict(vertices=v, triangles=t))
            self.assertEqual(len(segment_hits(tree, start, end, .00001)), count)

    def test_thickness_two_intersections(self):
        v = np.array([[-2,-2,0],[2,-2,0],[0,2,0],[-2,-2,3],[2,-2,3],[0,2,3]], float)
        tree = make_bvh(dict(vertices=v, triangles=np.array([[0,1,2],[3,5,4]])))
        hits = segment_hits(tree, [0,0,-1], [0,0,4], .00001)
        self.assertEqual(len(hits), 2)
        self.assertAlmostEqual(hits[1]['distance_mm']-hits[0]['distance_mm'], 3, places=5)

    def test_coplanar_inclusive_broad_phase(self):
        v=np.array([[0,0,0],[2,0,0],[0,2,0],[.2,.2,0],[2.2,.2,0],[.2,2.2,0]],float)
        t=np.array([[0,1,2],[3,4,5]])
        result=intersection_audit(v,t,aabb_candidates(v,t,.0001),.0001)
        self.assertEqual(result['coplanar_pairs'],1)

    def test_library_load_is_repeatable_and_spec_is_immutable(self):
        for ob in list(bpy.data.objects):
            bpy.data.objects.remove(ob, do_unlink=True)
        v,t=cylinder()
        me=bpy.data.meshes.new('fixture')
        me.from_pydata((v/1000).tolist(),[],t.tolist())
        ob=bpy.data.objects.new('fixture',me)
        bpy.context.scene.collection.objects.link(ob)
        path=OUT/'read-only-fixture.blend'
        bpy.context.preferences.filepaths.save_version=0
        bpy.context.preferences.filepaths.file_preview_type='NONE'
        bpy.ops.wm.save_as_mainfile(filepath=str(path))
        bpy.ops.wm.read_factory_settings(use_empty=True)
        before=file_hash(path)
        source=dict(file=path.name,objects=['fixture'])
        saved=copy.deepcopy(source)
        first=load_mesh(source,OUT,1)
        second=load_mesh(source,OUT,1)
        self.assertEqual(source,saved)
        self.assertEqual(first['local_vertex_sha256'],second['local_vertex_sha256'])
        self.assertEqual(before,file_hash(path))
        np.testing.assert_allclose(first['vertices'],v,atol=1e-6)


suite=unittest.defaultTestLoader.loadTestsFromTestCase(BlenderPreservationTests)
result=unittest.TextTestRunner(verbosity=2).run(suite)
if not result.wasSuccessful():
    raise RuntimeError('Blender preservation integration tests failed')
