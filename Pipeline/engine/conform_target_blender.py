"""Inside Blender (headless, --factory-startup): make the Mesh to MetaHuman target from a piece's high: a decimated
copy of the object `High`, exported as FBX in centimetres with the project's axis conventions. Launched by
Pipeline/engine/mh_conform_low.py:
  blender -b HIGH.blend --factory-startup --python Pipeline/engine/conform_target_blender.py -- --out TARGET.fbx [--max-tris 250000] [--report R.json]
The high is opened read-only (never saved). The decimated copy keeps the high's position (soles at z 0, hip centre at
the origin, face to -Y in Blender, which the export maps to +Y in Unreal, where the MetaHuman faces). Export as
Pipeline/engine/export_skm_blender.py: scene unit scale 0.01 with the object scaled x100 and applied, FBX_SCALE_UNITS.
"""
import argparse
import json
import sys

import bpy


def args():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    parser.add_argument('--object', default='High')
    parser.add_argument('--max-tris', type=int, default=250000)
    parser.add_argument('--report')
    return parser.parse_args(argv)


def main():
    a = args()
    source = bpy.data.objects[a.object]
    bpy.ops.object.select_all(action='DESELECT')
    copy = source.copy()
    copy.data = source.data.copy()
    copy.name = 'Target'
    bpy.context.scene.collection.objects.link(copy)
    copy.select_set(True)
    bpy.context.view_layer.objects.active = copy
    tris_before = sum(len(p.vertices) - 2 for p in copy.data.polygons)
    if tris_before > a.max_tris:
        modifier = copy.modifiers.new('Decimate', 'DECIMATE')
        modifier.ratio = a.max_tris / tris_before
        modifier.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier='Decimate')
    tris_after = sum(len(p.vertices) - 2 for p in copy.data.polygons)
    bpy.context.scene.unit_settings.scale_length = 0.01
    copy.scale = (100, 100, 100)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.export_scene.fbx(filepath=a.out, use_selection=True, object_types={'MESH'}, apply_scale_options='FBX_SCALE_UNITS',
                             mesh_smooth_type='FACE', use_tspace=False, use_mesh_modifiers=False, path_mode='STRIP',
                             embed_textures=False, bake_anim=False)
    report = {'source_object': a.object, 'triangles_before': tris_before, 'triangles_after': tris_after, 'fbx': a.out,
              'units': 'centimetres (scene unit scale 0.01, object x100 applied, FBX_SCALE_UNITS)'}
    if a.report:
        open(a.report, 'w', encoding='utf8').write(json.dumps(report, indent=1))
    print('TARGET', json.dumps(report))


main()
