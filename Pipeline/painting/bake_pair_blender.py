"""Inside Blender (headless, --factory-startup): assemble the working file of one bake pair, or the joined low for the
prepaint extraction. Launched by Pipeline/painting/bake_stage.py.
  blender -b --factory-startup --python Pipeline/painting/bake_pair_blender.py -- pair --high HIGH.blend --high-object High
          --low LOW.blend --low-object Body__Upper --output WORK.blend
      appends the high and the posed low set object into a new file (object names kept; transforms applied; no modifiers)
  blender -b --factory-startup --python Pipeline/painting/bake_pair_blender.py -- joined --low LOW.blend --objects A B C
          --output JOINED.blend [--fbx OUT.fbx]
      joins copies of the set objects into one mesh `LowAll` with one material slot per set (slot i = objects[i]), for
      prepaint_blender.py; with --fbx also exports the separate set objects as the paint-ready FBX (metres, one
      material per set, named after the objects' materials)
Never saves the input files.
"""
import argparse
import sys

import bpy


def args():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=['pair', 'joined'])
    parser.add_argument('--high')
    parser.add_argument('--high-object', default='High')
    parser.add_argument('--low', required=True)
    parser.add_argument('--low-object')
    parser.add_argument('--objects', nargs='*', default=[])
    parser.add_argument('--output', required=True)
    parser.add_argument('--fbx')
    return parser.parse_args(argv)


def append(path, names):
    with bpy.data.libraries.load(path) as (src, dst):
        missing = [n for n in names if n not in src.objects]
        if missing:
            raise ValueError(f'{path} has no objects {missing}')
        dst.objects = list(names)
    out = []
    for ob in dst.objects:
        bpy.context.scene.collection.objects.link(ob)
        out.append(ob)
    return out


def freeze(objects):
    bpy.ops.object.select_all(action='DESELECT')
    for ob in objects:
        ob.modifiers.clear()
        ob.parent = None
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)


def pair(a):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    high = append(a.high, [a.high_object])
    low = append(a.low, [a.low_object])
    freeze(high + low)
    bpy.ops.wm.save_as_mainfile(filepath=a.output, compress=True)
    print('PAIR', {'high': high[0].name, 'low': low[0].name, 'low_tris': sum(len(p.vertices) - 2 for p in low[0].data.polygons)})


def joined(a):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    objects = append(a.low, a.objects)
    freeze(objects)
    if a.fbx:
        bpy.ops.object.select_all(action='DESELECT')
        for ob in objects:
            ob.select_set(True)
        bpy.ops.export_scene.fbx(filepath=a.fbx, use_selection=True, object_types={'MESH'}, mesh_smooth_type='OFF', use_tspace=True,
                                 path_mode='STRIP', bake_anim=False, add_leaf_bones=False)
    copies = []
    for ob in objects:
        copy = ob.copy()
        copy.data = ob.data.copy()
        bpy.context.scene.collection.objects.link(copy)
        copies.append(copy)
    materials = [c.data.materials[0] for c in copies]
    for copy, material in zip(copies, materials):
        copy.data.materials.clear()
        for m in materials:
            copy.data.materials.append(m)
        index = materials.index(material)
        for p in copy.data.polygons:
            p.material_index = index
    bpy.ops.object.select_all(action='DESELECT')
    for copy in copies:
        copy.select_set(True)
    bpy.context.view_layer.objects.active = copies[0]
    bpy.ops.object.join()
    whole = bpy.context.view_layer.objects.active
    whole.name = whole.data.name = 'LowAll'
    region = whole.data.attributes.new('set_region', 'INT', 'FACE')     # the prepaint gate's named regions: one per set
    region.data.foreach_set('value', [p.material_index for p in whole.data.polygons])
    bpy.ops.wm.save_as_mainfile(filepath=a.output, compress=True)
    print('JOINED', {'objects': a.objects, 'slots': [m.name for m in whole.data.materials], 'tris': sum(len(p.vertices) - 2 for p in whole.data.polygons)})


def main():
    a = args()
    bpy.context.preferences.filepaths.save_version = 0
    {'pair': pair, 'joined': joined}[a.command](a)


main()
