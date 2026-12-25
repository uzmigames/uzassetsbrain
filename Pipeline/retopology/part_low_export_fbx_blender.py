"""Inside Blender (headless, --factory-startup): export a part low as the paint-ready FBX, one material per set.

blender -b --factory-startup --python Pipeline/retopology/part_low_export_fbx_blender.py -- --low DIR/low.blend --out DIR/low.fbx

Metres, Y-up forward -Z as UzPainter expects from Blender, the low only (no high, cameras or lights), smoothing by face so
the tangent basis matches the Blender bake, the UV map and the material slots kept: each material is one texture set.
Never saves the input file.
"""
import argparse
import sys
from pathlib import Path

import bpy


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--low', required=True)
    p.add_argument('--out', required=True)
    a = p.parse_args(sys.argv[sys.argv.index('--') + 1:])
    bpy.ops.wm.open_mainfile(filepath=str(Path(a.low).resolve()), load_ui=False)
    low = next(o for o in bpy.data.objects if o.type == 'MESH' and o.name.endswith('_Low'))
    for o in bpy.context.view_layer.objects:
        o.select_set(o is low)
    bpy.context.view_layer.objects.active = low
    out = Path(a.out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.fbx(filepath=str(out), use_selection=True, object_types={'MESH'}, global_scale=1.0,
                             apply_unit_scale=True, apply_scale_options='FBX_SCALE_UNITS', axis_forward='-Z', axis_up='Y',
                             mesh_smooth_type='FACE', use_mesh_modifiers=False, use_tspace=True, add_leaf_bones=False,
                             bake_anim=False, path_mode='STRIP')
    print('FBX', out, [m.name for m in low.data.materials], flush=True)


main()
